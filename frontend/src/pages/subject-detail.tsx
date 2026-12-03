import { ArrowLeft, ListChecks, Pencil, Plus } from "lucide-react";
import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { QueryState } from "@/components/async";
import { PageHeader } from "@/components/app-shell";
import { ColorDot } from "@/components/chips";
import { useDialogs } from "@/components/forms";
import { SessionCard } from "@/components/session-card";
import { TaskList } from "@/components/task-list";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, EmptyState, ProgressBar, Skeleton, StatCard } from "@/components/ui/card";
import { Segmented } from "@/components/ui/form";
import { colorHex } from "@/lib/constants";
import { formatMinutes } from "@/lib/dates";
import { useSessions, useSubject, useTasks, useToday } from "@/lib/hooks";
import { ApiError } from "@/lib/api";

export default function SubjectDetailPage() {
  const id = Number(useParams().id);
  const today = useToday();
  const { newTask, newSession, editSubject } = useDialogs();
  const [show, setShow] = React.useState<"open" | "all">("open");
  const subject = useSubject(id);
  const tasks = useTasks({ subject_id: String(id), status: show, sort: "due_date", today }, Number.isInteger(id));
  const sessions = useSessions({ subject_id: String(id), status: "planned", date_from: today }, Number.isInteger(id));

  if (subject.isError && subject.error instanceof ApiError && subject.error.status === 404) {
    return (
      <Card><EmptyState icon={<ListChecks />} title="Subject not found" description="It may have been deleted."
        action={<Button asChild variant="outline"><Link to="/subjects">Back to subjects</Link></Button>} /></Card>
    );
  }

  return (
    <QueryState query={subject} loading={<div className="space-y-4"><Skeleton className="h-10 w-64" /><Skeleton className="h-24" /><Skeleton className="h-64" /></div>}>
      {(s) => (
        <>
          <Link to="/subjects" className="mb-3 inline-flex items-center gap-1.5 text-[13px] text-muted-foreground hover:text-foreground"><ArrowLeft className="size-4" />Subjects</Link>
          <PageHeader
            title={s.name}
            description={s.description || undefined}
            actions={<>
              <Button variant="outline" onClick={() => editSubject(s)}><Pencil />Edit</Button>
              <Button onClick={() => newTask({ subject_id: s.id })}><Plus />Add task</Button>
              <Button variant="outline" onClick={() => newSession({ subject_id: s.id })}>Plan session</Button>
            </>}
          />
          <div className="mb-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Open tasks" value={s.stats.open_tasks} />
            <StatCard label="Completed" value={s.stats.completed_tasks} tone="success" />
            <StatCard label="Study time" value={formatMinutes(s.stats.study_minutes)} hint={`${s.stats.sessions_completed} sessions done`} />
            <StatCard label="Progress" value={`${Math.round(s.stats.progress * 100)}%`}
              hint={<ProgressBar className="mt-2" value={s.stats.progress} color={colorHex(s.color)} label="Task progress" />} />
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="overflow-hidden lg:col-span-2">
              <CardHeader title={<span className="flex items-center gap-2"><ColorDot color={s.color} />Tasks</span>} className="pb-3"
                action={<Segmented<"open" | "all"> size="sm" label="Show" value={show} onChange={setShow} options={[{ value: "open", label: "Open" }, { value: "all", label: "All" }]} />} />
              <div className="border-t">
                <QueryState query={tasks} loading={<Skeleton className="m-4 h-24" />}>
                  {(list) => list.length === 0 ? (
                    <EmptyState icon={<ListChecks />} title={show === "open" ? "No open tasks" : "No tasks yet"} description="Tasks you add to this subject appear here."
                      action={<Button onClick={() => newTask({ subject_id: s.id })}><Plus />Add task</Button>} />
                  ) : <TaskList tasks={list} today={today} showSubject={false} />}
                </QueryState>
              </div>
            </Card>
            <Card className="h-fit overflow-hidden">
              <CardHeader title="Upcoming sessions" className="pb-3" />
              <div className="border-t">
                <QueryState query={sessions} loading={<Skeleton className="m-4 h-16" />}>
                  {(list) => list.length === 0 ? (
                    <EmptyState icon={<ListChecks />} title="Nothing planned" description="Plan a study session for this subject."
                      action={<Button variant="outline" size="sm" onClick={() => newSession({ subject_id: s.id })}>Plan session</Button>} className="py-6" />
                  ) : list.slice(0, 6).map((x) => <SessionCard key={x.id} session={x} today={today} showDate />)}
                </QueryState>
              </div>
            </Card>
          </div>
        </>
      )}
    </QueryState>
  );
}
