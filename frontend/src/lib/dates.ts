import {
  addDays, addMonths, endOfMonth, format, isSameDay, parseISO, startOfMonth, startOfWeek,
} from "date-fns";
import type { WeekStart } from "./types";

export const ISO = "yyyy-MM-dd";

export const toISO = (date: Date) => format(date, ISO);
export const todayISO = () => toISO(new Date());
/** Parse a YYYY-MM-DD string as a local date (no time-zone shift). */
export const parseDay = (iso: string) => parseISO(iso);
export const addDaysISO = (iso: string, days: number) => toISO(addDays(parseDay(iso), days));

const weekOptions = (weekStartsOn: WeekStart) => ({ weekStartsOn: (weekStartsOn === "sunday" ? 0 : 1) as 0 | 1 });

export function weekDays(anchor: Date, weekStartsOn: WeekStart): Date[] {
  const first = startOfWeek(anchor, weekOptions(weekStartsOn));
  return Array.from({ length: 7 }, (_, i) => addDays(first, i));
}

/** Every day shown in a month grid: whole weeks covering the month. */
export function monthGrid(anchor: Date, weekStartsOn: WeekStart): Date[] {
  const first = startOfWeek(startOfMonth(anchor), weekOptions(weekStartsOn));
  const last = startOfWeek(endOfMonth(anchor), weekOptions(weekStartsOn));
  const weeks = Math.round((last.getTime() - first.getTime()) / (7 * 86_400_000)) + 1;
  return Array.from({ length: weeks * 7 }, (_, i) => addDays(first, i));
}

export const shiftMonth = (anchor: Date, by: number) => addMonths(anchor, by);
export const sameDay = isSameDay;

export function weekdayLabels(weekStartsOn: WeekStart): string[] {
  return weekDays(new Date(2026, 0, 7), weekStartsOn).map((d) => format(d, "EEE"));
}

/** "Today", "Tomorrow", "Yesterday", otherwise "Mon, Dec 7" (with the year when it differs). */
export function formatDue(iso: string, today: string): string {
  if (iso === today) return "Today";
  if (iso === addDaysISO(today, 1)) return "Tomorrow";
  if (iso === addDaysISO(today, -1)) return "Yesterday";
  const date = parseDay(iso);
  return format(date, date.getFullYear() === parseDay(today).getFullYear() ? "EEE, MMM d" : "MMM d, yyyy");
}

export const formatLongDate = (date: Date) => format(date, "EEEE, MMMM d");

export function formatTime(value: string): string {
  const [h, m] = value.split(":").map(Number);
  return format(new Date(2000, 0, 1, h, m), "h:mm a");
}

export function endTime(start: string, minutes: number): string {
  const [h, m] = start.split(":").map(Number);
  const total = h * 60 + m + minutes;
  const hh = Math.floor(total / 60) % 24;
  return `${String(hh).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

export function formatMinutes(minutes: number): string {
  if (minutes <= 0) return "0m";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m}m`;
  return m === 0 ? `${h}h` : `${h}h ${m}m`;
}

export const toHours = (minutes: number) => Math.round((minutes / 60) * 10) / 10;

export function greeting(hour: number): string {
  if (hour < 5) return "Working late";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

/** Bucket a due date for grouped task lists. */
export function dueBucket(due: string | null, today: string): string {
  if (!due) return "No due date";
  if (due < today) return "Overdue";
  if (due === today) return "Today";
  if (due === addDaysISO(today, 1)) return "Tomorrow";
  if (due <= addDaysISO(today, 7)) return "Next 7 days";
  return "Later";
}
