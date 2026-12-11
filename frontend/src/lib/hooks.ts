import { keepPreviousData, useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, ApiError, query } from "./api";
import { todayISO } from "./dates";
import { createThemeSaver, storedTheme } from "./theme";
import type {
  Analytics, Dashboard, StudySession, Subject, Task, TaskFilters, Theme, User, UserSettings,
} from "./types";

/* ---------- reading ---------- */

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      try {
        return await api.get<User>("/auth/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: Infinity,
    retry: false,
  });
}

export const useSubjects = () =>
  useQuery({ queryKey: ["subjects"], queryFn: () => api.get<Subject[]>("/subjects") });

export const useSubject = (id: number) =>
  useQuery({ queryKey: ["subject", id], queryFn: () => api.get<Subject>(`/subjects/${id}`), retry: false });

export const useTasks = (filters: TaskFilters, enabled = true) =>
  useQuery({
    queryKey: ["tasks", filters],
    queryFn: () => api.get<Task[]>(`/tasks${query({ ...filters })}`),
    placeholderData: keepPreviousData,
    enabled,
  });

export interface SessionFilters { date_from?: string; date_to?: string; subject_id?: string }

export const useSessions = (filters: SessionFilters, enabled = true) =>
  useQuery({
    queryKey: ["sessions", filters],
    queryFn: () => api.get<StudySession[]>(`/sessions${query({ ...filters })}`),
    placeholderData: keepPreviousData,
    enabled,
  });

export const useDashboard = (today: string) =>
  useQuery({ queryKey: ["dashboard", today], queryFn: () => api.get<Dashboard>(`/dashboard${query({ today })}`) });

export const useAnalytics = (days: number, today: string) =>
  useQuery({
    queryKey: ["analytics", days, today],
    queryFn: () => api.get<Analytics>(`/analytics${query({ days, today })}`),
    placeholderData: keepPreviousData,
  });

/** The user's local date; refreshes when midnight passes while the app is open. */
export function useToday() {
  const [today, setToday] = useState(todayISO);
  useEffect(() => {
    const id = setInterval(() => setToday(todayISO()), 60_000);
    return () => clearInterval(id);
  }, []);
  return today;
}

/* ---------- writing: every change refreshes all data views ---------- */

function useWrite<Vars, Result = unknown>(fn: (vars: Vars) => Promise<Result>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      void client.invalidateQueries({ predicate: (q) => q.queryKey[0] !== "me" });
    },
  });
}

export type TaskInput = Partial<Pick<Task, "title" | "description" | "priority" | "category" | "due_date" | "subject_id">>;

export const useCreateTask = () => useWrite((data: TaskInput) => api.post<Task>("/tasks", data));
export const useUpdateTask = () =>
  useWrite(({ id, ...data }: { id: number } & TaskInput & { completed?: boolean; completed_on?: string }) =>
    api.patch<Task>(`/tasks/${id}`, data));
export const useDeleteTask = () => useWrite((id: number) => api.del(`/tasks/${id}`));
export const useRestoreTask = () => useWrite((id: number) => api.post<Task>(`/tasks/${id}/restore`));

export interface SubjectInput { name?: string; description?: string; color?: string }
export const useCreateSubject = () => useWrite((data: SubjectInput) => api.post<Subject>("/subjects", data));
export const useUpdateSubject = () =>
  useWrite(({ id, ...data }: { id: number } & SubjectInput) => api.patch<Subject>(`/subjects/${id}`, data));
export const useDeleteSubject = () => useWrite((id: number) => api.del(`/subjects/${id}`));

/** A finished Focus Timer run, as sent when the timer is finished. */
export interface SessionCreate {
  subject_id: number | null;
  objective: string;
  session_date: string;
  start_time: string;
  duration_minutes: number;
  actual_minutes: number;
}
/** What can be corrected afterwards. */
export interface SessionEdit { subject_id?: number | null; objective?: string; actual_minutes?: number }
export const useCreateSession = () => useWrite((data: SessionCreate) => api.post<StudySession>("/sessions", data));
export const useUpdateSession = () =>
  useWrite(({ id, ...data }: { id: number } & SessionEdit) => api.patch<StudySession>(`/sessions/${id}`, data));
export const useDeleteSession = () => useWrite((id: number) => api.del(`/sessions/${id}`));

/* ---------- account ---------- */

export function useAuth() {
  const client = useQueryClient();
  const enter = (user: User) => client.setQueryData(["me"], user);
  const login = useMutation({
    mutationFn: (data: { username: string; password: string }) => api.post<User>("/auth/login", data),
    onSuccess: enter,
  });
  const register = useMutation({
    mutationFn: (data: { username: string; password: string; display_name?: string }) =>
      api.post<User>("/auth/register", data),
    onSuccess: enter,
  });
  const logout = useMutation({
    mutationFn: () => api.post<void>("/auth/logout"),
    onSettled: () => {
      client.setQueryData(["me"], null);
      client.removeQueries({ predicate: (q) => q.queryKey[0] !== "me" });
    },
  });
  return { login, register, logout };
}

export function useUpdateSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<UserSettings> & { display_name?: string }) => api.patch<User>("/settings", data),
    onSuccess: (user) => client.setQueryData(["me"], user),
  });
}

export const useChangePassword = () =>
  useMutation({
    mutationFn: (data: { current_password: string; new_password: string }) =>
      api.post<void>("/auth/change-password", data),
  });

/* ---------- theme (sidebar slider) ---------- */

const THEME_SAVE_DELAY_MS = 400;
const themeSavers = new WeakMap<QueryClient, (theme: Theme) => void>();

/** One saver per query client, kept outside React so a pending save still goes out if the sidebar unmounts. */
function themeSaverFor(client: QueryClient) {
  let saver = themeSavers.get(client);
  if (!saver) {
    const setThemeInCache = (theme: Theme) =>
      client.setQueryData<User | null>(["me"], (user) => (user ? { ...user, settings: { ...user.settings, theme } } : user));
    saver = createThemeSaver({
      delayMs: THEME_SAVE_DELAY_MS,
      read: () => client.getQueryData<User | null>(["me"])?.settings.theme,
      write: setThemeInCache,
      persist: async (theme) => { await api.patch<User>("/settings", { theme }); },
      onFail: (error) => {
        if (error instanceof ApiError && error.status === 401) client.setQueryData(["me"], null);
        else toast.error(error instanceof Error ? error.message : "Could not save the theme. Please try again.");
      },
    });
    themeSavers.set(client, saver);
  }
  return saver;
}

/** The signed-in user's theme and a setter that applies instantly and saves in the background. */
export function useTheme(): { theme: Theme; setTheme: (theme: Theme) => void } {
  const client = useQueryClient();
  const theme = useMe().data?.settings.theme ?? storedTheme();
  return { theme, setTheme: themeSaverFor(client) };
}
