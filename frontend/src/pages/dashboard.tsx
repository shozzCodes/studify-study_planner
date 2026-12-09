import { CalendarClock, CheckCircle2, Flame, ListChecks, Plus, Target, BookOpen, Timer } from "lucide-react";
import { Link } from "react-router-dom";
import { QueryState } from "@/components/async";
import { PageHeader } from "@/components/app-shell";
import { LazyDayBars as DayBars } from "@/components/charts-lazy";
import { ColorDot } from "@/components/chips";
import { useFocus } from "@/components/focus";
import { useDialogs } from "@/components/forms";
import { SessionCard } from "@/components/session-card";
import { TaskList } from "@/components/task-list";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, EmptyState, ProgressBar, Skeleton, StatCard } from "@/components/ui/card";
import { colorHex } from "@/lib/constants";
import { formatLongDate, formatMinutes, greeting, parseDay } from "@/lib/dates";
import { useDashboard, useMe, useToday } from "@/lib/hooks";
import type { Dashboard } from "@/lib/types";

function DashboardSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading dashboard">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}</div>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2"><Skeleton className="h-64" /><Skeleton className="h-48" /></div>
        <div className="space-y-4"><Skeleton className="h-56" /><Skeleton className="h-48" /></div>
      </div>
    </div>
  );
}

function DashboardContent({ d }: { d: Dashboard }) {
  const { newTask, newSession, newSubject } = useDialogs();
  const goal = d.daily_goal_minutes;
  const overdue = d.totals.overdue_tasks;
  const todayEmpty = d.today_tasks.length === 0 && d.today_sessions.length === 0;
  const deadlines = d.overdue_tasks.length + d.upcoming_tasks.length;
  const topSubjects = [...d.subjects].sort((a, b) => b.open_tasks - a.open_tasks || a.name.localeCompare(b.name)).slice(0, 6);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Open tasks" value={d.totals.open_tasks} icon={<ListChecks />}
          hint={overdue > 0 ? <span className="font-medium text-destructive">{overdue} overdue</span> : d.totals.open_tasks > 0 ? "Nothing overdue" : "All clear"} />
        <StatCard label="Done this week" value={d.completed_this_week} icon={<CheckCircle2 />} hint="Tasks, last 7 days" />
        <StatCard label="Studied today" value={formatMinutes(d.study_minutes_today)} icon={<Target />}
          hint={<><span>Goal {formatMinutes(goal)}</span><ProgressBar className="mt-2" value={d.study_minutes_today / goal} label="Daily study goal" /></>} />
        <StatCard label="Day streak" value={`${d.streak} ${d.streak === 1 ? "day" : "days"}`} icon={<Flame />}
          hint={d.streak > 0 ? "Keep it going" : "Finish a task or session"} tone={d.streak > 0 ? "success" : "default"} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card>
            <CardHeader title="Today" action={<Button variant="ghost" size="sm" asChild><Link to="/planner">Open planner</Link></Button>} className="pb-3" />
            {todayEmpty ? (
              <EmptyState icon={<CheckCircle2 />} title="Nothing scheduled for today" description="Add a task due today or plan a study session."
                action={<div className="flex gap-2"><Button onClick={() => newTask({ due_date: d.today })}><Plus />Add task</Button><Button variant="outline" onClick={() => newSession({ session_date: d.today })}>Plan session</Button></div>} />
            ) : (
              <div className="border-t">
                {d.today_sessions.length > 0 && <>
                  {d.today_tasks.length > 0 && <h3 className="border-b bg-muted/40 px-4 py-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">Study sessions</h3>}
                  {d.today_sessions.map((s) => <SessionCard key={s.id} session={s} today={d.today} />)}
                </>}
                {d.today_tasks.length > 0 && <>
                  {d.today_sessions.length > 0 && <h3 className="border-y bg-muted/40 px-4 py-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">Due today</h3>}
                  <TaskList tasks={d.today_tasks} today={d.today} showDue={false} />
                </>}
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title="Upcoming deadlines" action={<Button variant="ghost" size="sm" asChild><Link to="/tasks">All tasks</Link></Button>} className="pb-3" />
            {deadlines === 0 ? (
              <EmptyState icon={<ListChecks />} title="No deadlines in the next 7 days" description="Tasks with a due date will show up here."
                action={<Button variant="outline" onClick={() => newTask()}><Plus />New task</Button>} />
            ) : (
              <div className="border-t"><TaskList tasks={[...d.overdue_tasks, ...d.upcoming_tasks]} today={d.today} /></div>
            )}
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Weekly activity" action={<span className="text-xs text-muted-foreground">{formatMinutes(d.study_minutes_this_week)} studied</span>} />
            <div className="px-3 pb-3 pt-2">
              {d.study_minutes_this_week === 0 ? (
                <EmptyState icon={<CalendarClock />} title="No study time yet" description="Complete a study session to see your week."
                  action={<Button variant="outline" size="sm" onClick={() => newSession()}>Plan a session</Button>} className="py-6" />
              ) : (
                <DayBars data={d.week} field="study_minutes" formatValue={formatMinutes} height={170} />
              )}
            </div>
          </Card>

          <Card>
            <CardHeader title="Subject progress" action={<Button variant="ghost" size="sm" asChild><Link to="/subjects">Manage</Link></Button>} className="pb-2" />
            {topSubjects.length === 0 ? (
              <EmptyState icon={<BookOpen />} title="No subjects yet" description="Group your tasks and sessions by subject."
                action={<Button variant="outline" size="sm" onClick={newSubject}><Plus />Add subject</Button>} className="py-6" />
            ) : (
              <ul className="space-y-3.5 px-5 pb-5 pt-2">
                {topSubjects.map((s) => (
                  <li key={s.id}>
                    <Link to={`/subjects/${s.id}`} className="block rounded-md hover:opacity-80">
                      <div className="mb-1.5 flex items-center justify-between gap-2 text-[13px]">
                        <span className="flex min-w-0 items-center gap-2"><ColorDot color={s.color} /><span className="truncate font-medium">{s.name}</span></span>
                        <span className="shrink-0 text-xs text-muted-foreground tabular-nums">{s.completed_tasks}/{s.total_tasks} tasks</span>
                      </div>
                      <ProgressBar value={s.progress} color={colorHex(s.color)} label={`${s.name} progress`} />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const me = useMe().data!;
  const today = useToday();
  const query = useDashboard(today);
  const { newTask, newSession, newSubject } = useDialogs();
  const { active, openQuickStart } = useFocus();
  const first = me.display_name.split(" ")[0];

  return (
    <>
      <PageHeader
        title={`${greeting(new Date().getHours())}, ${first}`}
        description={formatLongDate(parseDay(today))}
        actions={<>
          <Button onClick={() => openQuickStart()}><Timer />{active ? "Open timer" : "Start focus"}</Button>
          <Button variant="outline" onClick={() => newTask()}><Plus />New task</Button>
          <Button variant="outline" onClick={() => newSession()}><CalendarClock />Plan session</Button>
          <Button variant="outline" onClick={newSubject}><BookOpen />New subject</Button>
        </>}
      />
      <QueryState query={query} loading={<DashboardSkeleton />}>{(d) => <DashboardContent d={d} />}</QueryState>
    </>
  );
}
