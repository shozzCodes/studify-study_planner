import { BookOpen, Pencil, Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { QueryState } from "@/components/async";
import { PageHeader } from "@/components/app-shell";
import { ColorDot } from "@/components/chips";
import { useDialogs } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ProgressBar, Skeleton } from "@/components/ui/card";
import { colorHex } from "@/lib/constants";
import { formatMinutes } from "@/lib/dates";
import { useSubjects } from "@/lib/hooks";

export default function SubjectsPage() {
  const query = useSubjects();
  const { newSubject, editSubject } = useDialogs();

  return (
    <>
      <PageHeader title="Subjects" description="Group tasks and study time by course or topic."
        actions={<Button onClick={newSubject}><Plus />New subject</Button>} />
      <QueryState query={query} loading={<div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-40" />)}</div>}>
        {(subjects) => subjects.length === 0 ? (
          <Card><EmptyState icon={<BookOpen />} title="Add your first subject" description="Subjects keep your tasks, study sessions and progress organised."
            action={<Button onClick={newSubject}><Plus />New subject</Button>} /></Card>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {subjects.map((s) => (
              <Card key={s.id} className="group relative transition-shadow hover:shadow-sm">
                <Link to={`/subjects/${s.id}`} className="block rounded-xl p-5" aria-label={`Open ${s.name}`}>
                  <div className="flex items-center gap-2.5 pr-8">
                    <ColorDot color={s.color} className="size-3" />
                    <h2 className="truncate text-[15px] font-semibold">{s.name}</h2>
                  </div>
                  <p className="mt-1.5 line-clamp-2 min-h-10 text-[13px] text-muted-foreground">{s.description || "No description"}</p>
                  <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground">
                    <span>{s.stats.open_tasks} open · {s.stats.completed_tasks} done</span>
                    <span>{formatMinutes(s.stats.study_minutes)} studied</span>
                  </div>
                  <ProgressBar className="mt-2" value={s.stats.progress} color={colorHex(s.color)} label={`${s.name} task progress`} />
                </Link>
                <Button variant="ghost" size="icon-sm" className="absolute right-3 top-3" aria-label={`Edit ${s.name}`} onClick={() => editSubject(s)}><Pencil /></Button>
              </Card>
            ))}
          </div>
        )}
      </QueryState>
    </>
  );
}
