import { addMonths, addWeeks, format } from "date-fns";
import { CalendarDays, ChevronLeft, ChevronRight, Clock, Plus } from "lucide-react";
import * as React from "react";
import { PageHeader } from "@/components/app-shell";
import { useDialogs } from "@/components/forms";
import { SessionCard } from "@/components/session-card";
import { TaskList } from "@/components/task-list";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, EmptyState } from "@/components/ui/card";
import { Segmented } from "@/components/ui/form";
import { colorHex } from "@/lib/constants";
import { formatTime, monthGrid, parseDay, toISO, weekDays, weekdayLabels } from "@/lib/dates";
import { useMe, useSessions, useTasks, useToday } from "@/lib/hooks";
import type { StudySession, Task } from "@/lib/types";
import { cn } from "@/lib/utils";

interface DayItems { tasks: Task[]; sessions: StudySession[] }
const EMPTY: DayItems = { tasks: [], sessions: [] };

function TaskPill({ task, onOpen }: { task: Task; onOpen: (task: Task) => void }) {
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); onOpen(task); }} title={task.title}
      className={cn("flex w-full items-center truncate rounded-[4px] py-0.5 pl-1.5 pr-1 text-left text-[11px] leading-4 hover:brightness-95", task.completed && "text-muted-foreground line-through")}
      style={{ borderLeft: `3px solid ${colorHex(task.subject?.color)}`, background: `${colorHex(task.subject?.color)}1f` }}>
      <span className="truncate">{task.title}</span>
    </button>
  );
}

function SessionPill({ session, onOpen }: { session: StudySession; onOpen: (s: StudySession) => void }) {
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); onOpen(session); }}
      title={session.objective || session.subject?.name || "Study session"}
      className={cn("flex w-full items-center gap-1 truncate rounded-[4px] bg-primary-soft px-1.5 py-0.5 text-left text-[11px] leading-4 text-primary hover:brightness-95", session.status === "completed" && "opacity-60")}>
      <Clock className="size-3 shrink-0" aria-hidden />
      <span className="truncate">{formatTime(session.start_time)} {session.objective || session.subject?.name || "Study"}</span>
    </button>
  );
}

export default function CalendarPage() {
  const me = useMe().data!;
  const today = useToday();
  const { newTask, newSession, editTask, editSession } = useDialogs();
  const weekStart = me.settings.week_starts_on;
  const [view, setView] = React.useState<"month" | "week">("month");
  const [anchor, setAnchor] = React.useState(() => parseDay(today));
  const [selected, setSelected] = React.useState(today);

  const days = (view === "month" ? monthGrid(anchor, weekStart) : weekDays(anchor, weekStart)).map(toISO);
  const from = days[0];
  const to = days[days.length - 1];
  const tasks = useTasks({ due_from: from, due_to: to, status: "all", today });
  const sessions = useSessions({ date_from: from, date_to: to });
  const upcoming = useTasks({ status: "open", due_from: today, sort: "due_date", today });

  const byDay = React.useMemo(() => {
    const map: Record<string, DayItems> = {};
    for (const t of tasks.data ?? []) if (t.due_date) (map[t.due_date] ??= { tasks: [], sessions: [] }).tasks.push(t);
    for (const s of sessions.data ?? []) (map[s.session_date] ??= { tasks: [], sessions: [] }).sessions.push(s);
    return map;
  }, [tasks.data, sessions.data]);

  const step = (by: 1 | -1) => setAnchor(view === "month" ? addMonths(anchor, by) : addWeeks(anchor, by));
  const goToday = () => { setAnchor(parseDay(today)); setSelected(today); };
  const label = view === "month" ? format(anchor, "MMMM yyyy") : `${format(parseDay(from), "MMM d")} – ${format(parseDay(to), "MMM d, yyyy")}`;
  const chosen = byDay[selected] ?? EMPTY;
  const loadFailed = tasks.isError || sessions.isError;

  function renderCell(iso: string) {
    const items = byDay[iso] ?? EMPTY;
    const pills = [
      ...items.sessions.map((s) => <SessionPill key={`s${s.id}`} session={s} onOpen={editSession} />),
      ...items.tasks.map((t) => <TaskPill key={`t${t.id}`} task={t} onOpen={editTask} />),
    ];
    const limit = view === "month" ? 3 : 20;
    const outside = view === "month" && parseDay(iso).getMonth() !== anchor.getMonth();
    const count = items.tasks.length + items.sessions.length;
    return (
      <div key={iso} onClick={() => setSelected(iso)}
        className={cn("flex cursor-pointer flex-col gap-1 border-b border-r p-1.5 transition-colors hover:bg-muted/40", view === "month" ? "min-h-[5.5rem] sm:min-h-28" : "min-h-72", selected === iso && "bg-primary-soft/50", outside && "bg-muted/30")}>
        <button type="button" onClick={() => setSelected(iso)} aria-label={`${format(parseDay(iso), "EEEE, MMMM d")}${count ? `, ${count} item${count === 1 ? "" : "s"}` : ""}`}
          className={cn("flex size-6 items-center justify-center self-start rounded-full text-xs font-medium", iso === today ? "bg-primary text-primary-foreground" : outside ? "text-muted-foreground/60" : "text-foreground", selected === iso && iso !== today && "ring-2 ring-primary/40")}>
          {format(parseDay(iso), "d")}
        </button>
        <div className="hidden flex-col gap-0.5 sm:flex">
          {pills.slice(0, limit)}
          {pills.length > limit && <span className="px-1 text-[11px] text-muted-foreground">+{pills.length - limit} more</span>}
        </div>
        {count > 0 && <div className="flex gap-0.5 sm:hidden" aria-hidden>{Array.from({ length: Math.min(count, 4) }, (_, i) => <span key={i} className="size-1.5 rounded-full bg-primary" />)}</div>}
      </div>
    );
  }

  return (
    <>
      <PageHeader title="Calendar" description="Deadlines and study sessions at a glance."
        actions={<>
          <Button variant="outline" onClick={() => newSession({ session_date: selected })}><Clock />Plan session</Button>
          <Button onClick={() => newTask({ due_date: selected })}><Plus />New task</Button>
        </>} />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button variant="outline" size="icon" aria-label={view === "month" ? "Previous month" : "Previous week"} onClick={() => step(-1)}><ChevronLeft /></Button>
        <Button variant="outline" size="icon" aria-label={view === "month" ? "Next month" : "Next week"} onClick={() => step(1)}><ChevronRight /></Button>
        <Button variant="outline" onClick={goToday}>Today</Button>
        <h2 className="ml-1 text-sm font-semibold" aria-live="polite">{label}</h2>
        <div className="ml-auto flex items-center gap-3">
          <span className="hidden items-center gap-3 text-xs text-muted-foreground sm:flex">
            <span className="flex items-center gap-1.5"><span className="h-3 w-1 rounded-sm bg-muted-foreground/60" />Task due</span>
            <span className="flex items-center gap-1.5"><Clock className="size-3 text-primary" />Study session</span>
          </span>
          <Segmented<"month" | "week"> label="View" value={view} onChange={setView} options={[{ value: "month", label: "Month" }, { value: "week", label: "Week" }]} />
        </div>
      </div>

      {loadFailed && <p className="mb-3 rounded-md bg-destructive-soft px-3 py-2 text-[13px] text-destructive" role="alert">Could not load some calendar items. Try refreshing.</p>}

      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <Card className="min-w-0 overflow-hidden">
          <div className="grid grid-cols-7 border-b bg-muted/40" role="row">
            {weekdayLabels(weekStart).map((name) => <div key={name} className="px-2 py-2 text-center text-xs font-medium uppercase tracking-wide text-muted-foreground" role="columnheader">{name}</div>)}
          </div>
          <div className="grid grid-cols-7 [&>div:nth-child(7n)]:border-r-0">
            {days.map((iso) => renderCell(iso))}
          </div>
        </Card>

        <div className="space-y-4">
          <Card className="overflow-hidden">
            <CardHeader title={format(parseDay(selected), "EEEE, MMMM d")} className="pb-3"
              action={<div className="flex gap-1"><Button variant="ghost" size="icon-sm" aria-label="Add task on this day" onClick={() => newTask({ due_date: selected })}><Plus /></Button></div>} />
            {chosen.sessions.length + chosen.tasks.length === 0 ? (
              <EmptyState icon={<CalendarDays />} title="Nothing on this day" description="Add a task or plan a study session."
                action={<div className="flex gap-2"><Button size="sm" onClick={() => newTask({ due_date: selected })}>Add task</Button><Button size="sm" variant="outline" onClick={() => newSession({ session_date: selected })}>Plan session</Button></div>} className="py-8" />
            ) : (
              <div className="border-t">
                {chosen.sessions.map((s) => <SessionCard key={s.id} session={s} today={today} />)}
                <TaskList tasks={chosen.tasks} today={today} showDue={false} />
              </div>
            )}
          </Card>
          <Card className="overflow-hidden">
            <CardHeader title="Upcoming deadlines" className="pb-3" />
            <div className="border-t">
              {(upcoming.data ?? []).length === 0
                ? <p className="px-5 py-6 text-center text-[13px] text-muted-foreground">{upcoming.isPending ? "Loading…" : "No upcoming deadlines."}</p>
                : <TaskList tasks={(upcoming.data ?? []).slice(0, 5)} today={today} />}
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
