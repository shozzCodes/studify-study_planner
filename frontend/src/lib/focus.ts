/**
 * Focus timer logic. Pure functions only: no React, no timers, no storage access, so everything
 * here can be unit tested in plain Node.
 *
 * The timer never counts ticks. It stores *when* it started running and how much time was
 * banked before, and derives the elapsed time from the clock. That keeps it correct when the
 * browser throttles a background tab, when the laptop sleeps, and across page reloads.
 */

/** The API rejects `actual_minutes` outside 5-480, so shorter work cannot be logged. */
export const MIN_LOG_MINUTES = 5;
export const MAX_LOG_MINUTES = 480;
export const STORAGE_KEY = "focus-timer";

export interface FocusState {
  userId: number;
  /**
   * Identifies this run (the epoch ms when it started). The server only learns about a run when
   * it is finished and logged, so nothing exists there while the timer is running.
   */
  runId: number;
  /** What the timer shows: the objective, or the subject name, or a default. */
  label: string;
  /** What the user typed for "What will you work on?" (may be empty). Saved with the session. */
  objective: string;
  subjectId: number | null;
  subject: { name: string; color: string } | null;
  targetMinutes: number;
  /** The user's local date when the timer was started (YYYY-MM-DD). */
  startedDay: string;
  /** The user's local time when the timer was started (HH:MM). */
  startedTime: string;
  /** Time banked from earlier runs, before the current one (ms). */
  bankedMs: number;
  /** Epoch ms when the current run began, or null while paused. */
  runningSince: number | null;
}

export type FocusStatus = "running" | "paused";

export function begin(
  init: Omit<FocusState, "runId" | "bankedMs" | "runningSince">,
  now: number,
): FocusState {
  return { ...init, runId: now, bankedMs: 0, runningSince: now };
}

export const statusOf = (s: FocusState): FocusStatus => (s.runningSince === null ? "paused" : "running");

export function elapsedMs(s: FocusState, now: number): number {
  // A clock set backwards must never produce negative time.
  return s.bankedMs + (s.runningSince === null ? 0 : Math.max(0, now - s.runningSince));
}

export function pause(s: FocusState, now: number): FocusState {
  if (s.runningSince === null) return s;
  return { ...s, bankedMs: elapsedMs(s, now), runningSince: null };
}

export function resume(s: FocusState, now: number): FocusState {
  if (s.runningSince !== null) return s;
  return { ...s, runningSince: now };
}

export const targetMs = (s: FocusState) => s.targetMinutes * 60_000;

/** Milliseconds left. Negative once the target has passed (overtime). */
export const remainingMs = (s: FocusState, now: number) => targetMs(s) - elapsedMs(s, now);

export const isOvertime = (s: FocusState, now: number) => remainingMs(s, now) < 0;

/** 0 to 1, for the progress ring. */
export function progress(s: FocusState, now: number): number {
  const total = targetMs(s);
  return total <= 0 ? 1 : Math.min(1, elapsedMs(s, now) / total);
}

/**
 * Whole minutes to record for the work done, or null when it is too short to log.
 * Rounds to the nearest minute and never exceeds the API limit.
 */
export function loggedMinutes(ms: number): number | null {
  const minutes = Math.round(ms / 60_000);
  if (minutes < MIN_LOG_MINUTES) return null;
  return Math.min(minutes, MAX_LOG_MINUTES);
}

/** "24:59", or "1:05:09" once past an hour. Always the absolute value; callers add any sign. */
export function formatClock(ms: number): string {
  // Round up so a countdown shows 00:01 until it truly reaches zero, never 00:00 early.
  const total = Math.max(0, Math.ceil(Math.abs(ms) / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(s).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

/* ---------- persistence ---------- */

export const serialize = (s: FocusState) => JSON.stringify(s);

const isInt = (v: unknown): v is number => typeof v === "number" && Number.isInteger(v);
const isFiniteNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/**
 * Read a saved timer. Returns null for anything missing, malformed, or saved by another user,
 * so a corrupted or stale entry can never crash the app or leak into someone else's account.
 */
export function parseStored(raw: string | null, userId: number): FocusState | null {
  if (!raw) return null;
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    return null;
  }
  if (typeof data !== "object" || data === null) return null;
  const d = data as Record<string, unknown>;
  const subject = d.subject;
  const validSubject =
    subject === null ||
    (typeof subject === "object" && subject !== null &&
      typeof (subject as Record<string, unknown>).name === "string" &&
      typeof (subject as Record<string, unknown>).color === "string");
  // A timer saved before the Focus Timer replaced session planning has no `runId`, so it is
  // dropped here. Its server-side session no longer exists either.
  if (
    d.userId !== userId || !isInt(d.runId) ||
    typeof d.label !== "string" || typeof d.objective !== "string" ||
    !(d.subjectId === null || isInt(d.subjectId)) || !validSubject ||
    typeof d.startedTime !== "string" || !/^([01]\d|2[0-3]):[0-5]\d$/.test(d.startedTime) ||
    !isInt(d.targetMinutes) || d.targetMinutes < MIN_LOG_MINUTES || d.targetMinutes > MAX_LOG_MINUTES ||
    typeof d.startedDay !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(d.startedDay) ||
    !isFiniteNumber(d.bankedMs) || d.bankedMs < 0 ||
    !(d.runningSince === null || isFiniteNumber(d.runningSince))
  ) {
    return null;
  }
  return d as unknown as FocusState;
}
