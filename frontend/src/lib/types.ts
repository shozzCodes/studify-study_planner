export type Priority = "low" | "medium" | "high";
export type Category = "homework" | "assignment" | "project" | "exam" | "reading" | "revision" | "other";
export type ColorKey = "blue" | "green" | "violet" | "amber" | "rose" | "teal" | "orange" | "indigo" | "pink" | "slate";
export type Theme = "light" | "dark" | "system";
export type WeekStart = "monday" | "sunday";

export interface SubjectRef { id: number; name: string; color: ColorKey }

export interface Task {
  id: number;
  title: string;
  description: string;
  priority: Priority;
  category: Category;
  due_date: string | null;
  subject_id: number | null;
  subject: SubjectRef | null;
  completed: boolean;
  completed_on: string | null;
  created_at: string;
}

export interface StudySession {
  id: number;
  subject_id: number | null;
  subject: SubjectRef | null;
  objective: string;
  session_date: string;
  start_time: string;
  duration_minutes: number;
  status: "planned" | "completed";
  actual_minutes: number | null;
  created_at: string;
}

export interface SubjectStats {
  open_tasks: number;
  completed_tasks: number;
  total_tasks: number;
  progress: number;
  study_minutes: number;
  sessions_completed: number;
  sessions_planned: number;
}

export interface Subject {
  id: number;
  name: string;
  description: string;
  color: ColorKey;
  created_at: string;
  stats: SubjectStats;
}

export interface UserSettings {
  theme: Theme;
  week_starts_on: WeekStart;
  daily_goal_minutes: number;
  default_session_minutes: number;
}

export interface User {
  id: number;
  username: string;
  display_name: string;
  settings: UserSettings;
}

export interface DayPoint { date: string; study_minutes: number; tasks_completed: number }

export interface Dashboard {
  today: string;
  totals: { open_tasks: number; completed_tasks: number; overdue_tasks: number };
  today_tasks: Task[];
  overdue_tasks: Task[];
  upcoming_tasks: Task[];
  today_sessions: StudySession[];
  week: DayPoint[];
  completed_this_week: number;
  study_minutes_this_week: number;
  study_minutes_today: number;
  daily_goal_minutes: number;
  streak: number;
  subjects: { id: number; name: string; color: ColorKey; open_tasks: number; completed_tasks: number; total_tasks: number; progress: number; study_minutes: number }[];
}

export interface Analytics {
  range: { start: string; end: string; days: number };
  summary: {
    tasks_completed: number;
    tasks_due: number;
    tasks_due_completed: number;
    completion_rate: number | null;
    on_time_rate: number | null;
    study_minutes: number;
    sessions_planned: number;
    sessions_completed: number;
    streak: number;
  };
  daily: DayPoint[];
  by_subject: { id: number | null; name: string; color: ColorKey; study_minutes: number; tasks_completed: number; total_tasks: number; completed_tasks: number }[];
}

export interface TaskFilters {
  q?: string;
  status?: "all" | "open" | "completed" | "overdue";
  subject_id?: string;
  priority?: Priority | "";
  category?: Category | "";
  due_from?: string;
  due_to?: string;
  sort?: "due_date" | "priority" | "created" | "title";
  order?: "asc" | "desc";
  today?: string;
}
