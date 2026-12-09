import { addDays, addWeeks, format } from "date-fns";
import { CalendarClock, Check, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import * as React from "react";
import { QueryState } from "@/components/async";
import { PageHeader } from "@/components/app-shell";
import { SubjectChip } from "@/components/chips";
import { FocusStartButton } from "@/components/focus";
import { useDialogs } from "@/components/forms";
import { SessionCard } from "@/components/session-card";
import { TaskList } from "@/components/task-list";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, EmptyState, ProgressBar, Skeleton } from "@/components/ui/card";
import { Segmented } from "@/components/ui/form";
import { formatMinutes, formatTime, parseDay, toISO, weekDays } from "@/lib/dates";
import { useMe, useSessions, useTasks, useToday } from "@/lib/hooks";
import { useSessionActions } from "@/lib/session-actions";
import type { StudySession } from "@/lib/types";
import { cn } from "@/lib/utils";

const minutesOf = (s: StudySession) => (s.status === "completed" ? (s.actual_minutes ?? s.duration_minutes) : s.duration_minutes);

function WeekSession({ session, today }: { session: StudySession; today: string }) {
  const { editSession } = useDialogs();
  const { toggle } = useSessionActions();
  const done = session.status === "completed";
  const missed = !done && session.session_date < today;
  return (
    <div className={cn("rounded-lg border bg-card p-2.5 text-xs", done && "bg-muted/50", missed && "border-destructive/40")}>
      <div className="flex items-center justify-between gap-1.5">
        <span className="font-medium tabular-nums">{formatTime(session.start_time)}</span>
        <span className="flex items-center gap-1">
          <FocusStartButton session={session} iconOnly />
          <button type="button" role="checkbox" aria-checked={done} aria-label={done ? "Mark as planned" : "Mark as completed"} onClick={() => toggle(session)}
            className={cn("flex size-4 shrink-0 items-center justify-center rounded border-[1.5px]", done ? "border-success bg-success text-white" : "border-input hover:border-success")}>
            {done && <Check className="size-3" strokeWidth={3} aria-hidden />}
          </button>
        </span>
      </div>
      <button type="button" onClick={() => editSession(session)} className="mt-1 block w-full text-left">
        <span className={cn("line-clamp-2 text-[13px] leading-snug", done && "text-muted-foreground line-through")}>{session.objective || session.subject?.name || "Study session"}</span>
      </button>
      <div className="mt-1.5 flex items-center justify-between gap-2 text-muted-foreground">
        <SubjectChip subject={session.subject} className="min-w-0" />
        <span className="shrink-0">{formatMinutes(minutesOf(session))}</span>
      </div>
    </div>
  );
}

export default function PlannerPage() {
  const me = useMe().data!;
  const today = useToday();
  const { newSession } = useDialogs();
  const [view, setView] = React.useState<"day" | "week">("week");
  const [anchor, setAnchor] = React.useState(today);
  const weekStart = me.settings.week_starts_on;
  const days = weekDays(parseDay(anchor), weekStart).map(toISO);
  const range = view === "day" ? { from: anchor, to: anchor } : { from: days[0], to: days[6] };

  const sessions = useSessions({ date_from: range.from, date_to: range.to });
  const dayTasks = useTasks({ due_from: anchor, due_to: anchor, status: "all", today }, view === "day");

  const step = (direction: 1 | -1) => setAnchor(toISO(view === "day" ? addDays(parseDay(anchor), direction) : addWeeks(parseDay(anchor), direction)));
  const label = view === "day"
    ? format(parseDay(anchor), "EEEE, MMMM d")
    : `${format(parseDay(days[0]), "MMM d")} – ${format(parseDay(days[6]), "MMM d, yyyy")}`;

  return (
    <>
      <PageHeader title="Study planner" description="Plan your study time and track what you finish."
        actions={<Button onClick={() => newSession({ session_date: anchor })}><Plus />Plan session</Button>} />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button variant="outline" size="icon" aria-label={view === "day" ? "Previous day" : "Previous week"} onClick={() => step(-1)}><ChevronLeft /></Button>
        <Button variant="outline" size="icon" aria-label={view === "day" ? "Next day" : "Next week"} onClick={() => step(1)}><ChevronRight /></Button>
        <Button variant="outline" onClick={() => setAnchor(today)}>Today</Button>
        <h2 className="ml-1 text-sm font-semibold" aria-live="polite">{label}</h2>
        <Segmented<"day" | "week"> className="ml-auto" label="View" value={view} onChange={setView} options={[{ value: "day", label: "Day" }, { value: "week", label: "Week" }]} />
      </div>

      <QueryState query={sessions} loading={<Skeleton className="h-80" />}>
        {(list) => {
          const planned = list.reduce((sum, s) => sum + s.duration_minutes, 0);
          const done = list.filter((s) => s.status === "completed").reduce((sum, s) => sum + minutesOf(s), 0);
          const goal = me.settings.daily_goal_minutes * (view === "day" ? 1 : 7);
          const summary = (
            <Card className="mb-4 p-4">
              <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 text-[13px]">
                <span><span className="font-semibold tabular-nums">{formatMinutes(done)}</span> <span className="text-muted-foreground">completed of {formatMinutes(planned)} planned</span></span>
                <span className="text-muted-foreground">{view === "day" ? "Daily" : "Weekly"} goal {formatMinutes(goal)}</span>
              </div>
              <ProgressBar className="mt-2.5" value={done / goal} label="Study goal progress" />
            </Card>
          );

          if (view === "week") {
            return (
              <>
                {summary}
                <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-4 xl:grid-cols-7">
                  {days.map((iso) => {
                    const items = list.filter((s) => s.session_date === iso);
                    const total = items.reduce((sum, s) => sum + s.duration_minutes, 0);
                    const isToday = iso === today;
                    return (
                      <div key={iso} className={cn("flex min-h-40 flex-col rounded-xl border bg-card/50 p-2", isToday && "border-primary/50 bg-primary-soft/40")}>
                        <div className="mb-2 flex items-center justify-between px-1">
                          <button type="button" className="text-left" onClick={() => { setAnchor(iso); setView("day"); }} aria-label={`Open ${format(parseDay(iso), "EEEE, MMMM d")}`}>
                            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{format(parseDay(iso), "EEE")}</div>
                            <div className={cn("text-lg font-semibold leading-tight", isToday && "text-primary")}>{format(parseDay(iso), "d")}</div>
                          </button>
                          <Button variant="ghost" size="icon-sm" aria-label={`Plan session on ${iso}`} onClick={() => newSession({ session_date: iso })}><Plus /></Button>
                        </div>
                        <div className="flex-1 space-y-2">{items.map((s) => <WeekSession key={s.id} session={s} today={today} />)}</div>
                        {total > 0 && <div className="mt-2 px-1 text-xs text-muted-foreground">{formatMinutes(total)} planned</div>}
                      </div>
                    );
                  })}
                </div>
                {list.length === 0 && <p className="mt-4 text-center text-[13px] text-muted-foreground">No sessions this week. Use the + on any day to plan one.</p>}
              </>
            );
          }

          return (
            <>
              {summary}
              <div className="grid gap-4 lg:grid-cols-5">
                <Card className="overflow-hidden lg:col-span-3">
                  <CardHeader title="Study sessions" className="pb-3" />
                  {list.length === 0 ? (
                    <EmptyState icon={<CalendarClock />} title="No sessions planned" description="Block out time to study this day."
                      action={<Button onClick={() => newSession({ session_date: anchor })}><Plus />Plan session</Button>} />
                  ) : <div className="border-t">{list.map((s) => <SessionCard key={s.id} session={s} today={today} />)}</div>}
                </Card>
                <Card className="h-fit overflow-hidden lg:col-span-2">
                  <CardHeader title="Tasks due this day" className="pb-3" />
                  <div className="border-t">
                    <QueryState query={dayTasks} loading={<Skeleton className="m-4 h-16" />}>
                      {(tasks) => tasks.length === 0
                        ? <p className="px-5 py-6 text-center text-[13px] text-muted-foreground">No tasks due.</p>
                        : <TaskList tasks={tasks} today={today} showDue={false} />}
                    </QueryState>
                  </div>
                </Card>
              </div>
            </>
          );
        }}
      </QueryState>
    </>
  );
}
