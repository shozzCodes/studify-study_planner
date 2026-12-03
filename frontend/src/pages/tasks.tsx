import { ArrowDown, ArrowUp, ListChecks, Plus, Search, SearchX, X } from "lucide-react";
import * as React from "react";
import { QueryState } from "@/components/async";
import { PageHeader } from "@/components/app-shell";
import { useDialogs } from "@/components/forms";
import { TaskList } from "@/components/task-list";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, Skeleton } from "@/components/ui/card";
import { Input, Segmented, Select } from "@/components/ui/form";
import { CATEGORIES, PRIORITIES } from "@/lib/constants";
import { useSubjects, useTasks, useToday } from "@/lib/hooks";
import type { Category, Priority, TaskFilters } from "@/lib/types";
import { useDebounced } from "@/lib/use-debounced";

type Status = NonNullable<TaskFilters["status"]>;
type Sort = NonNullable<TaskFilters["sort"]>;

const SORTS: { value: Sort; label: string }[] = [
  { value: "due_date", label: "Due date" },
  { value: "priority", label: "Priority" },
  { value: "created", label: "Date added" },
  { value: "title", label: "Title" },
];

export default function TasksPage() {
  const today = useToday();
  const { newTask } = useDialogs();
  const subjects = useSubjects();
  const [search, setSearch] = React.useState("");
  const [status, setStatus] = React.useState<Status>("open");
  const [subject, setSubject] = React.useState("");
  const [priority, setPriority] = React.useState<Priority | "">("");
  const [category, setCategory] = React.useState<Category | "">("");
  const [sort, setSort] = React.useState<Sort>("due_date");
  const [order, setOrder] = React.useState<"asc" | "desc">("asc");
  const q = useDebounced(search.trim());

  const query = useTasks({ q: q || undefined, status, subject_id: subject || undefined, priority, category, sort, order, today });
  const filtered = Boolean(q || subject || priority || category || status !== "open");
  const clear = () => { setSearch(""); setStatus("open"); setSubject(""); setPriority(""); setCategory(""); };
  const grouped = sort === "due_date" && order === "asc" && status !== "completed";

  return (
    <>
      <PageHeader title="Tasks" description="Everything you need to get done."
        actions={<Button onClick={() => newTask()}><Plus />New task</Button>} />

      <div className="mb-4 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-52 flex-1 sm:max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search tasks" aria-label="Search tasks" className="pl-9" maxLength={100} />
          </div>
          <Segmented<Status> label="Status" value={status} onChange={setStatus}
            options={[{ value: "open", label: "Open" }, { value: "overdue", label: "Overdue" }, { value: "completed", label: "Done" }, { value: "all", label: "All" }]} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Select aria-label="Subject" value={subject} onChange={(e) => setSubject(e.target.value)} className="w-auto min-w-36">
            <option value="">All subjects</option>
            <option value="none">No subject</option>
            {subjects.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
          <Select aria-label="Priority" value={priority} onChange={(e) => setPriority(e.target.value as Priority | "")} className="w-auto min-w-32">
            <option value="">Any priority</option>
            {PRIORITIES.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
          </Select>
          <Select aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value as Category | "")} className="w-auto min-w-32">
            <option value="">Any category</option>
            {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </Select>
          {filtered && <Button variant="ghost" size="sm" onClick={clear}><X />Clear</Button>}
          <div className="ml-auto flex items-center gap-1.5">
            <Select aria-label="Sort by" value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="w-auto min-w-32">
              {SORTS.map((s) => <option key={s.value} value={s.value}>Sort: {s.label}</option>)}
            </Select>
            <Button variant="outline" size="icon" onClick={() => setOrder(order === "asc" ? "desc" : "asc")}
              aria-label={order === "asc" ? "Ascending. Switch to descending" : "Descending. Switch to ascending"}>
              {order === "asc" ? <ArrowUp /> : <ArrowDown />}
            </Button>
          </div>
        </div>
      </div>

      <Card className="overflow-hidden">
        <QueryState query={query} loading={<div className="space-y-px p-4" aria-busy="true">{[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="my-2 h-12" />)}</div>}>
          {(tasks) => tasks.length === 0 ? (
            filtered ? (
              <EmptyState icon={<SearchX />} title="No tasks match" description="Try a different search or clear the filters." action={<Button variant="outline" onClick={clear}>Clear filters</Button>} />
            ) : (
              <EmptyState icon={<ListChecks />} title="You're all caught up" description="No open tasks. Add one to start planning."
                action={<Button onClick={() => newTask()}><Plus />Add a task</Button>} />
            )
          ) : (
            <>
              <TaskList tasks={tasks} today={today} groupByDue={grouped} />
              <p className="border-t px-4 py-2 text-xs text-muted-foreground">{tasks.length} {tasks.length === 1 ? "task" : "tasks"}</p>
            </>
          )}
        </QueryState>
      </Card>
    </>
  );
}
