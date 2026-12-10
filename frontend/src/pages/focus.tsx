import { addDays, addWeeks, format } from "date-fns";
import { ChevronLeft, ChevronRight, Timer } from "lucide-react";
import * as React from "react";
import { QueryState } from "@/components/async";
import { PageHeader } from "@/components/app-shell";
import { SubjectChip } from "@/components/chips";
import { StartFocusButton } from "@/components/focus";
import { useDialogs } from "@/components/forms";
import { SessionCard } from "@/components/session-card";
import { TaskList } from "@/components/task-list";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, EmptyState, ProgressBar, Skeleton } from "@/components/ui/card";
import { Segmented } from "@/components/ui/form";
import { formatMinutes, formatTime, parseDay, toISO, weekDays } from "@/lib/dates";
import { useMe, useSessions, useTasks, useToday } from "@/lib/hooks";
import type { StudySession } from "@/lib/types";
import { cn } from "@/lib/utils";

function WeekEntry({ session }: { session: StudySession }) {
  const { editSession } = useDialogs();
  return (
    <button type="button" onClick={() => editSession(session)} className="block w-full rounded-lg border bg-card p-2.5 text-left text-xs hover:bg-muted/50">
      <span className="font-medium tabular-nums">{formatTime(session.start_time)}</span>
      <span className="mt-1 line-clamp-2 block text-[13px] leading-snug">{session.objective || session.subject?.name || "Focus session"}</span>
      <span className="mt-1.5 flex items-center justify-between gap-2 text-muted-foreground">
        <SubjectChip subject={session.subject} className="min-w-0" />
        <span className="shrink-0">{formatMinutes(session.actual_minutes)}</span>
      </span>
    </button>
  );
}

export default function FocusPage() {
  const me = useMe().data!;
  const today = useToday();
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
      <PageHeader title="Focus" description="Time your study sessions and see what you have logged."
        actions={<StartFocusButton />} />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button variant="outline" size="icon" aria-label={view === "day" ? "Previous day" : "Previous week"} onClick={() => step(-1)}><ChevronLeft /></Button>
        <Button variant="outline" size="icon" aria-label={view === "day" ? "Next day" : "Next week"} onClick={() => step(1)}><ChevronRight /></Button>
        <Button variant="outline" onClick={() => setAnchor(today)}>Today</Button>
        <h2 className="ml-1 text-sm font-semibold" aria-live="polite">{label}</h2>
        <Segmented<"day" | "week"> className="ml-auto" label="View" value={view} onChange={setView} options={[{ value: "day", label: "Day" }, { value: "week", label: "Week" }]} />
      </div>

      <QueryState query={sessions} loading={<Skeleton className="h-80" />}>
        {(list) => {
          const done = list.reduce((sum, s) => sum + s.actual_minutes, 0);
          const goal = me.settings.daily_goal_minutes * (view === "day" ? 1 : 7);
          const summary = (
            <Card className="mb-4 p-4">
              <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 text-[13px]">
                <span><span className="font-semibold tabular-nums">{formatMinutes(done)}</span> <span className="text-muted-foreground">focused</span></span>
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
                    const total = items.reduce((sum, s) => sum + s.actual_minutes, 0);
                    const isToday = iso === today;
                    return (
                      <div key={iso} className={cn("flex min-h-40 flex-col rounded-xl border bg-card/50 p-2", isToday && "border-primary/50 bg-primary-soft/40")}>
                        <div className="mb-2 px-1">
                          <button type="button" className="text-left" onClick={() => { setAnchor(iso); setView("day"); }} aria-label={`Open ${format(parseDay(iso), "EEEE, MMMM d")}`}>
                            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{format(parseDay(iso), "EEE")}</div>
                            <div className={cn("text-lg font-semibold leading-tight", isToday && "text-primary")}>{format(parseDay(iso), "d")}</div>
                          </button>
                        </div>
                        <div className="flex-1 space-y-2">{items.map((s) => <WeekEntry key={s.id} session={s} />)}</div>
                        {total > 0 && <div className="mt-2 px-1 text-xs text-muted-foreground">{formatMinutes(total)} focused</div>}
                      </div>
                    );
                  })}
                </div>
                {list.length === 0 && <p className="mt-4 text-center text-[13px] text-muted-foreground">No focus sessions this week. Start the timer to log your first one.</p>}
              </>
            );
          }

          return (
            <>
              {summary}
              <div className="grid gap-4 lg:grid-cols-5">
                <Card className="overflow-hidden lg:col-span-3">
                  <CardHeader title="Focus sessions" className="pb-3" />
                  {list.length === 0 ? (
                    <EmptyState icon={<Timer />} title="No focus sessions" description={anchor === today ? "Start the timer to log time as you study." : "Nothing was logged on this day."}
                      action={anchor === today ? <StartFocusButton /> : undefined} />
                  ) : <div className="border-t">{list.map((s) => <SessionCard key={s.id} session={s} />)}</div>}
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
