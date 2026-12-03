import { BarChart3, CheckCircle2, Clock, Percent, Timer } from "lucide-react";
import * as React from "react";
import { QueryState } from "@/components/async";
import { PageHeader } from "@/components/app-shell";
import { LazyDayBars as DayBars, LazySubjectDonut as SubjectDonut } from "@/components/charts-lazy";
import { ColorDot } from "@/components/chips";
import { Card, CardHeader, EmptyState, ProgressBar, Skeleton, StatCard } from "@/components/ui/card";
import { Segmented } from "@/components/ui/form";
import { colorHex } from "@/lib/constants";
import { formatMinutes } from "@/lib/dates";
import { useAnalytics, useToday } from "@/lib/hooks";
import type { Analytics } from "@/lib/types";

const percent = (value: number | null) => (value === null ? "–" : `${Math.round(value * 100)}%`);
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

function Content({ a }: { a: Analytics }) {
  const s = a.summary;
  const study = a.by_subject.filter((x) => x.study_minutes > 0).sort((x, y) => y.study_minutes - x.study_minutes);
  const progress = a.by_subject.filter((x) => x.total_tasks > 0).sort((x, y) => y.total_tasks - x.total_tasks);
  const totalStudy = study.reduce((sum, x) => sum + x.study_minutes, 0);
  const days = a.range.days;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Tasks completed" value={s.tasks_completed} icon={<CheckCircle2 />} hint={`Last ${days} days`} />
        <StatCard label="Study time" value={formatMinutes(s.study_minutes)} icon={<Clock />}
          hint={s.sessions_planned > 0 ? `${s.sessions_completed} of ${plural(s.sessions_planned, "session")} done` : "No sessions planned"} />
        <StatCard label="Completion rate" value={percent(s.completion_rate)} icon={<Percent />}
          hint={s.tasks_due > 0 ? `${s.tasks_due_completed} of ${plural(s.tasks_due, "task")} due` : "No tasks were due"} />
        <StatCard label="Finished on time" value={percent(s.on_time_rate)} icon={<Timer />} hint="Completed by the due date" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Study time per day" action={<span className="text-xs text-muted-foreground">{formatMinutes(s.study_minutes)} total</span>} />
          <div className="px-3 pb-3 pt-2">
            {s.study_minutes === 0
              ? <EmptyState icon={<Clock />} title="No completed sessions in this period" description="Mark study sessions as done to see them here." className="py-10" />
              : <DayBars data={a.daily} field="study_minutes" formatValue={formatMinutes} />}
          </div>
        </Card>
        <Card>
          <CardHeader title="Tasks completed per day" action={<span className="text-xs text-muted-foreground">{s.tasks_completed} total</span>} />
          <div className="px-3 pb-3 pt-2">
            {s.tasks_completed === 0
              ? <EmptyState icon={<CheckCircle2 />} title="No completed tasks in this period" description="Finish a task to start your chart." className="py-10" />
              : <DayBars data={a.daily} field="tasks_completed" formatValue={(v) => plural(v, "task")} />}
          </div>
        </Card>
        <Card>
          <CardHeader title="Study time by subject" />
          {study.length === 0 ? (
            <EmptyState icon={<BarChart3 />} title="Nothing to compare yet" description="Complete sessions that belong to a subject." className="py-10" />
          ) : (
            <div className="flex flex-col items-center gap-4 p-5 sm:flex-row">
              <SubjectDonut data={study.map((x) => ({ name: x.name, color: x.color, value: x.study_minutes }))} />
              <ul className="w-full min-w-0 flex-1 space-y-2.5">
                {study.map((x) => (
                  <li key={x.name} className="flex items-center justify-between gap-3 text-[13px]">
                    <span className="flex min-w-0 items-center gap-2"><ColorDot color={x.color} /><span className="truncate">{x.name}</span></span>
                    <span className="shrink-0 tabular-nums text-muted-foreground">{formatMinutes(x.study_minutes)} · {Math.round((x.study_minutes / totalStudy) * 100)}%</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Card>
        <Card>
          <CardHeader title="Subject progress" action={<span className="text-xs text-muted-foreground">All time</span>} />
          {progress.length === 0 ? (
            <EmptyState icon={<BarChart3 />} title="No subject tasks yet" description="Add tasks to your subjects to track progress." className="py-10" />
          ) : (
            <ul className="space-y-4 p-5">
              {progress.map((x) => (
                <li key={x.id ?? x.name}>
                  <div className="mb-1.5 flex items-center justify-between text-[13px]">
                    <span className="flex min-w-0 items-center gap-2"><ColorDot color={x.color} /><span className="truncate font-medium">{x.name}</span></span>
                    <span className="text-xs tabular-nums text-muted-foreground">{x.completed_tasks}/{x.total_tasks} · {Math.round((x.completed_tasks / x.total_tasks) * 100)}%</span>
                  </div>
                  <ProgressBar value={x.completed_tasks / x.total_tasks} color={colorHex(x.color)} label={`${x.name} progress`} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}

export default function AnalyticsPage() {
  const today = useToday();
  const [days, setDays] = React.useState(30);
  const query = useAnalytics(days, today);
  return (
    <>
      <PageHeader title="Analytics" description="How your study habits are going."
        actions={<Segmented<"7" | "30" | "90"> label="Time range" value={String(days) as "7" | "30" | "90"} onChange={(v) => setDays(Number(v))}
          options={[{ value: "7", label: "7 days" }, { value: "30", label: "30 days" }, { value: "90", label: "90 days" }]} />} />
      <QueryState query={query} loading={<div className="space-y-4"><div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}</div><div className="grid gap-4 lg:grid-cols-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-64" />)}</div></div>}>
        {(a) => <Content a={a} />}
      </QueryState>
    </>
  );
}
