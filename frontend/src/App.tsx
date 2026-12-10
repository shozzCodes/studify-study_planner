import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as React from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import { AppShell } from "@/components/app-shell";
import { FocusProvider } from "@/components/focus";
import { DialogsProvider } from "@/components/forms";
import { ConfirmProvider } from "@/components/ui/dialog";
import { Spinner } from "@/components/ui/card";
import { ApiError } from "@/lib/api";
import { useMe } from "@/lib/hooks";
import { applyTheme, resolveTheme, storedTheme } from "@/lib/theme";
import AnalyticsPage from "@/pages/analytics";
import AuthPage from "@/pages/auth";
import CalendarPage from "@/pages/calendar";
import DashboardPage from "@/pages/dashboard";
import FocusPage from "@/pages/focus";
import LandingPage from "@/pages/landing";
import SettingsPage from "@/pages/settings";
import SubjectDetailPage from "@/pages/subject-detail";
import SubjectsPage from "@/pages/subjects";
import TasksPage from "@/pages/tasks";

const queryClient: QueryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error) => {
      // A rejected session anywhere sends the user back to the login screen.
      if (error instanceof ApiError && error.status === 401) queryClient.setQueryData(["me"], null);
    },
  }),
  defaultOptions: { queries: { staleTime: 30_000, refetchOnWindowFocus: true, retry: 1 } },
});

function Gate() {
  const me = useMe();
  const { pathname } = useLocation();
  const theme = me.data?.settings.theme ?? storedTheme();

  React.useEffect(() => {
    applyTheme(theme);
    if (theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyTheme("system");
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [theme]);

  // Visitors see the landing page at once, without waiting for the server.
  if (pathname === "/" && !me.data) return <LandingPage />;

  if (me.isPending) {
    return <div className="flex min-h-screen items-center justify-center"><Spinner className="size-6" /></div>;
  }
  if (me.isError) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 p-6 text-center">
        <p className="text-sm font-medium">Cannot reach the server</p>
        <p className="text-[13px] text-muted-foreground">{me.error.message}</p>
        <button className="text-sm font-medium text-primary hover:underline" onClick={() => void me.refetch()}>Try again</button>
      </div>
    );
  }
  if (!me.data) return <AuthPage />;

  return (
    <ConfirmProvider>
      <DialogsProvider>
        <FocusProvider>
          <Routes>
            <Route element={<AppShell />}>
              <Route index element={<DashboardPage />} />
              <Route path="tasks" element={<TasksPage />} />
              <Route path="focus" element={<FocusPage />} />
              <Route path="planner" element={<Navigate to="/focus" replace />} />
              <Route path="calendar" element={<CalendarPage />} />
              <Route path="subjects" element={<SubjectsPage />} />
              <Route path="subjects/:id" element={<SubjectDetailPage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </FocusProvider>
      </DialogsProvider>
    </ConfirmProvider>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Gate />
        <ToasterThemed />
      </BrowserRouter>
    </QueryClientProvider>
  );
}

function ToasterThemed() {
  const me = useMe();
  const theme = me.data?.settings.theme ?? storedTheme();
  return <Toaster position="bottom-right" theme={resolveTheme(theme)} closeButton />;
}
