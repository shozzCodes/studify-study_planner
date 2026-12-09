import { format } from "date-fns";
import { Check, Pause, Play, Timer, Trash2 } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";
import { ColorDot } from "@/components/chips";
import { Button } from "@/components/ui/button";
import { Modal, useConfirm } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/form";
import { ApiError } from "@/lib/api";
import { playChime } from "@/lib/chime";
import { todayISO, formatMinutes } from "@/lib/dates";
import {
  begin, elapsedMs, formatClock, loggedMinutes, MAX_LOG_MINUTES, MIN_LOG_MINUTES, parseStored, pause,
  progress, remainingMs, resume, serialize, statusOf, STORAGE_KEY, type FocusState,
} from "@/lib/focus";
import {
  useCreateSession, useDeleteSession, useMe, useSubjects, useUpdateSession,
} from "@/lib/hooks";
import { errorMessage } from "@/lib/task-actions";
import type { ColorKey, StudySession } from "@/lib/types";
import { cn } from "@/lib/utils";

/* ---------- context ---------- */

export interface QuickStart {
  subject_id: number | null;
  objective: string;
  minutes: number;
}

interface FocusApi {
  /** The running or paused timer, or null. Only one can exist at a time. */
  active: FocusState | null;
  /** Start timing a planned session. */
  startSession: (session: StudySession) => void;
  /** Create a session for today and start timing it at once. */
  startQuick: (input: QuickStart) => Promise<void>;
  /** Open the "Start focus" form (or the timer, if one is already running). */
  openQuickStart: () => void;
  /** Open the full-size timer. */
  openTimer: () => void;
}

const FocusContext = React.createContext<FocusApi | null>(null);

export function useFocus(): FocusApi {
  const value = React.useContext(FocusContext);
  if (!value) throw new Error("useFocus must be used inside FocusProvider");
  return value;
}

/* ---------- storage (survives reloads; synced between tabs) ---------- */

function readStored(userId: number): FocusState | null {
  let raw: string | null = null;
  try {
    raw = localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
  const state = parseStored(raw, userId);
  if (raw && !state) {
    try { localStorage.removeItem(STORAGE_KEY); } catch { /* ignore */ }
  }
  return state;
}

function writeStored(state: FocusState | null) {
  try {
    if (state) localStorage.setItem(STORAGE_KEY, serialize(state));
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* storage can be unavailable; the timer still works until the page is closed */
  }
}

/* ---------- ticking ---------- */

/** The current time, refreshed twice a second while `running`. */
function useNow(running: boolean): number {
  const [now, setNow] = React.useState(() => Date.now());
  React.useEffect(() => {
    setNow(Date.now());
    if (!running) return;
    const tick = () => setNow(Date.now());
    const id = window.setInterval(tick, 500);
    document.addEventListener("visibilitychange", tick);   // catch up at once when the tab returns
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [running]);
  return now;
}

/* ---------- provider ---------- */

export function FocusProvider({ children }: { children: React.ReactNode }) {
  const userId = useMe().data!.id;
  const confirm = useConfirm();
  const update = useUpdateSession();
  const create = useCreateSession();
  const remove = useDeleteSession();

  const [state, setState] = React.useState<FocusState | null>(() => readStored(userId));
  const [expanded, setExpanded] = React.useState(false);
  const [quickOpen, setQuickOpen] = React.useState(false);
  const [busy, setBusy] = React.useState(false);

  React.useEffect(() => { writeStored(state); }, [state]);

  // Another tab started, paused or finished the timer.
  React.useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key !== STORAGE_KEY && event.key !== null) return;
      setState(parseStored(event.newValue, userId));
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [userId]);

  React.useEffect(() => { if (!state) setExpanded(false); }, [state]);

  const startSession = React.useCallback((session: StudySession) => {
    if (state) {
      toast.info("Finish or discard your current focus session first.");
      setExpanded(true);
      return;
    }
    if (session.status !== "planned") return;
    setState(begin({
      userId, sessionId: session.id, ephemeral: false,
      label: session.objective || session.subject?.name || "Study session",
      subject: session.subject ? { name: session.subject.name, color: session.subject.color } : null,
      targetMinutes: session.duration_minutes, startedDay: todayISO(),
    }, Date.now()));
    setExpanded(true);
  }, [state, userId]);

  const startQuick = React.useCallback(async (input: QuickStart) => {
    const created = await create.mutateAsync({
      subject_id: input.subject_id, objective: input.objective, session_date: todayISO(),
      start_time: format(new Date(), "HH:mm"), duration_minutes: input.minutes,
    });
    setState(begin({
      userId, sessionId: created.id, ephemeral: true,
      label: created.objective || created.subject?.name || "Focus session",
      subject: created.subject ? { name: created.subject.name, color: created.subject.color } : null,
      targetMinutes: created.duration_minutes, startedDay: created.session_date,
    }, Date.now()));
    setQuickOpen(false);
    setExpanded(true);
  }, [create, userId]);

  const toggle = React.useCallback(() => {
    setState((s) => (s ? (statusOf(s) === "running" ? pause(s, Date.now()) : resume(s, Date.now())) : s));
  }, []);

  async function removeEphemeral(s: FocusState): Promise<boolean> {
    if (!s.ephemeral) return true;
    try {
      await remove.mutateAsync(s.sessionId);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return true;   // already gone
      toast.error(errorMessage(error));
      return false;
    }
    return true;
  }

  async function discard() {
    const s = state;
    if (!s || busy) return;
    const ok = await confirm({
      title: "Discard this focus session?",
      description: s.ephemeral
        ? "The time won't be logged and the session will be removed."
        : "The time won't be logged. Your planned session stays in the planner.",
      confirmLabel: "Discard", destructive: true,
    });
    if (!ok) return;
    setBusy(true);
    try {
      if (await removeEphemeral(s)) setState(null);
    } finally {
      setBusy(false);
    }
  }

  async function finish() {
    const s = state;
    if (!s || busy) return;
    const minutes = loggedMinutes(elapsedMs(s, Date.now()));
    if (minutes === null) {
      const ok = await confirm({
        title: "Too short to log",
        description: `Study time under ${MIN_LOG_MINUTES} minutes can't be logged. Discard this timer?`,
        confirmLabel: "Discard", destructive: true,
      });
      if (!ok) return;
      setBusy(true);
      try {
        if (await removeEphemeral(s)) setState(null);
      } finally {
        setBusy(false);
      }
      return;
    }
    setBusy(true);
    try {
      // The work happened on the day the timer started, so the session moves there if needed.
      await update.mutateAsync({ id: s.sessionId, status: "completed", actual_minutes: minutes, session_date: s.startedDay });
      setState(null);
      toast.success(`Logged ${formatMinutes(minutes)}${s.subject ? ` of ${s.subject.name}` : ""}`);
    } catch (error) {
      toast.error(errorMessage(error));      // the timer stays, so nothing is lost; retry or discard
    } finally {
      setBusy(false);
    }
  }

  const api = React.useMemo<FocusApi>(() => ({
    active: state,
    startSession,
    startQuick,
    openQuickStart: () => (state ? setExpanded(true) : setQuickOpen(true)),
    openTimer: () => setExpanded(true),
  }), [state, startSession, startQuick]);

  return (
    <FocusContext.Provider value={api}>
      {children}
      {state && <div aria-hidden className="h-20" />}
      {state && (
        <FocusLive state={state} expanded={expanded} busy={busy} onExpandedChange={setExpanded}
          onToggle={toggle} onFinish={() => void finish()} onDiscard={() => void discard()} />
      )}
      <QuickStartDialog open={quickOpen} onOpenChange={setQuickOpen} />
    </FocusContext.Provider>
  );
}

/* ---------- the live timer: bar + dialog + side effects, driven by one clock ---------- */

interface LiveProps {
  state: FocusState;
  expanded: boolean;
  busy: boolean;
  onExpandedChange: (open: boolean) => void;
  onToggle: () => void;
  onFinish: () => void;
  onDiscard: () => void;
}

function FocusLive({ state, expanded, busy, onExpandedChange, onToggle, onFinish, onDiscard }: LiveProps) {
  const running = statusOf(state) === "running";
  const now = useNow(running);
  const remaining = remainingMs(state, now);
  const overtime = remaining < 0;
  const reached = remaining <= 0;
  const clock = `${overtime ? "+" : ""}${formatClock(remaining)}`;
  const done = loggedMinutes(elapsedMs(state, now));

  // "Time's up": once per session, and not again after a page reload that lands past zero.
  const alertedFor = React.useRef<number | null>(reached ? state.sessionId : null);
  React.useEffect(() => {
    if (!reached) { alertedFor.current = null; return; }
    if (alertedFor.current === state.sessionId) return;
    alertedFor.current = state.sessionId;
    toast.success("Time's up. Nice work!", { description: "Keep going, or finish to log your time.", duration: 12_000 });
    playChime();
  }, [reached, state.sessionId]);

  // Show the countdown in the browser tab, so it is visible from other tabs.
  const baseTitle = React.useRef(document.title);
  React.useEffect(() => {
    if (!document.title.startsWith("⏱")) baseTitle.current = document.title;
    document.title = `⏱ ${clock}${running ? "" : " (paused)"} · ${baseTitle.current}`;
  }, [clock, running]);
  React.useEffect(() => () => { document.title = baseTitle.current; }, []);

  const tone = overtime ? "text-success" : running ? "text-primary" : "text-muted-foreground";

  return (
    <>
      <div role="region" aria-label="Focus timer" className="fixed inset-x-3 bottom-3 z-40 sm:inset-x-auto sm:bottom-4 sm:right-4 sm:w-80">
        <div className="flex items-center gap-2 rounded-xl border bg-card p-2 pl-3 shadow-lg animate-rise">
          <button type="button" onClick={() => onExpandedChange(true)} aria-label="Open focus timer" className="flex min-w-0 flex-1 items-center gap-3 rounded-md text-left">
            <Ring size={36} stroke={4} value={progress(state, now)} className={tone}><Timer className="size-4" aria-hidden /></Ring>
            <span className="min-w-0">
              <span className="block truncate text-[13px] font-medium">{state.label}</span>
              <span className={cn("block text-xs tabular-nums", tone)}>{clock}{running ? "" : " · paused"}</span>
            </span>
          </button>
          <Button size="icon" variant={running ? "secondary" : "default"} onClick={onToggle} aria-label={running ? "Pause timer" : "Resume timer"}>
            {running ? <Pause /> : <Play />}
          </Button>
        </div>
      </div>

      <Modal open={expanded} onOpenChange={onExpandedChange} title="Focus" description="Closing this window keeps the timer running." className="max-w-sm">
        <div className="flex flex-col items-center text-center">
          <Ring size={216} stroke={10} value={progress(state, now)} className={tone}>
            <div className="flex flex-col items-center">
              <span role="timer" className="text-5xl font-semibold tabular-nums tracking-tight text-foreground">{clock}</span>
              <span className="mt-1 text-xs text-muted-foreground">
                {overtime ? "overtime" : running ? `of ${formatMinutes(state.targetMinutes)}` : "paused"}
              </span>
            </div>
          </Ring>
          <p className="mt-5 max-w-full truncate text-[15px] font-medium">{state.label}</p>
          {state.subject && (
            <p className="mt-1 inline-flex max-w-full items-center gap-1.5 text-xs text-muted-foreground">
              <ColorDot color={state.subject.color as ColorKey} /><span className="truncate">{state.subject.name}</span>
            </p>
          )}
          <Button className="mt-6 h-11 w-full" onClick={onToggle} variant={running ? "secondary" : "default"}>
            {running ? <><Pause />Pause</> : <><Play />Resume</>}
          </Button>
          <div className="mt-2 flex w-full gap-2">
            <Button className="flex-1" variant="outline" loading={busy} onClick={onFinish}>
              <Check />{done !== null ? `Finish · log ${formatMinutes(done)}` : "Finish"}
            </Button>
            <Button variant="ghost" disabled={busy} onClick={onDiscard} aria-label="Discard timer" className="text-destructive hover:bg-destructive-soft">
              <Trash2 />Discard
            </Button>
          </div>
        </div>
      </Modal>
    </>
  );
}

function Ring({ size, stroke, value, className, children }: {
  size: number; stroke: number; value: number; className?: string; children?: React.ReactNode;
}) {
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  return (
    <div className={cn("relative shrink-0", className)} style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--muted)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="currentColor" strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={circumference} strokeDashoffset={circumference * (1 - value)}
          className="transition-[stroke-dashoffset] duration-500 ease-linear" />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center">{children}</div>
    </div>
  );
}

/* ---------- "Start focus" without a plan ---------- */

const PRESETS = [15, 25, 45, 60];

function QuickStartDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Modal open={open} onOpenChange={onOpenChange} title="Start focus" description="Start a timer now. Your time is logged as a study session when you finish.">
      {open && <QuickStartForm onClose={() => onOpenChange(false)} />}
    </Modal>
  );
}

function QuickStartForm({ onClose }: { onClose: () => void }) {
  const me = useMe().data!;
  const subjects = useSubjects();
  const { startQuick } = useFocus();
  const [subject, setSubject] = React.useState("");
  const [objective, setObjective] = React.useState("");
  const [minutes, setMinutes] = React.useState(String(me.settings.default_session_minutes));
  const [error, setError] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const value = Number(minutes);
    if (!Number.isInteger(value) || value < MIN_LOG_MINUTES || value > MAX_LOG_MINUTES) {
      setError(`Enter a whole number from ${MIN_LOG_MINUTES} to ${MAX_LOG_MINUTES}.`);
      return;
    }
    setError("");
    setBusy(true);
    try {
      await startQuick({ subject_id: subject ? Number(subject) : null, objective: objective.trim(), minutes: value });
      onClose();
    } catch (err) {
      toast.error(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="space-y-4">
      <Field label="What will you work on?" htmlFor="focus-objective">
        <Input id="focus-objective" value={objective} onChange={(e) => setObjective(e.target.value)} maxLength={300} placeholder="e.g. Chapter 4 practice problems" autoFocus />
      </Field>
      <Field label="Subject" htmlFor="focus-subject">
        <Select id="focus-subject" value={subject} onChange={(e) => setSubject(e.target.value)}>
          <option value="">No subject</option>
          {subjects.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
        </Select>
      </Field>
      <Field label="Length (minutes)" htmlFor="focus-minutes" error={error}>
        <div className="flex items-center gap-2">
          <Input id="focus-minutes" type="number" inputMode="numeric" min={MIN_LOG_MINUTES} max={MAX_LOG_MINUTES} value={minutes}
            onChange={(e) => setMinutes(e.target.value)} aria-invalid={error ? true : undefined} className="w-24" />
          {PRESETS.map((p) => (
            <Button key={p} type="button" size="sm" variant={Number(minutes) === p ? "default" : "outline"} onClick={() => setMinutes(String(p))}>{p}</Button>
          ))}
        </div>
      </Field>
      <div className="flex justify-end gap-2 pt-1">
        <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
        <Button type="submit" loading={busy}><Play />Start</Button>
      </div>
    </form>
  );
}

/* ---------- button for session rows ---------- */

export function FocusStartButton({ session, iconOnly = false }: { session: StudySession; iconOnly?: boolean }) {
  const { active, startSession, openTimer } = useFocus();
  if (session.status !== "planned") return null;
  const mine = active?.sessionId === session.id;
  if (mine) {
    return iconOnly
      ? <Button variant="secondary" size="icon-sm" onClick={openTimer} aria-label="Open focus timer"><Timer /></Button>
      : <Button variant="secondary" size="sm" onClick={openTimer}><Timer />In focus</Button>;
  }
  return iconOnly
    ? <Button variant="ghost" size="icon-sm" onClick={() => startSession(session)} aria-label="Start focus timer" title="Start focus timer"><Play /></Button>
    : <Button variant="outline" size="sm" onClick={() => startSession(session)} aria-label={`Start focus timer for ${session.objective || session.subject?.name || "study session"}`}><Play />Focus</Button>;
}
