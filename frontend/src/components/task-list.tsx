import { Check, Pencil, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DueLabel, PriorityBadge, SubjectChip } from "@/components/chips";
import { useDialogs } from "@/components/forms";
import { categoryLabel } from "@/lib/constants";
import { dueBucket } from "@/lib/dates";
import { useTaskActions } from "@/lib/task-actions";
import type { Task } from "@/lib/types";
import { cn } from "@/lib/utils";

interface RowProps {
  task: Task;
  today: string;
  showSubject: boolean;
  showDue: boolean;
  onToggle: (task: Task) => void;
  onEdit: (task: Task) => void;
  onDelete: (task: Task) => void;
}

function TaskRow({ task, today, showSubject, showDue, onToggle, onEdit, onDelete }: RowProps) {
  return (
    <li className="group flex items-start gap-3 border-b px-4 py-3 last:border-b-0 hover:bg-muted/50">
      <button
        type="button"
        role="checkbox"
        aria-checked={task.completed}
        aria-label={task.completed ? `Mark "${task.title}" as not done` : `Mark "${task.title}" as done`}
        onClick={() => onToggle(task)}
        className={cn(
          "mt-0.5 flex size-[18px] shrink-0 items-center justify-center rounded-full border-[1.5px] transition-colors",
          task.completed ? "border-primary bg-primary text-primary-foreground" : "border-input hover:border-primary",
        )}
      >
        {task.completed && <Check className="size-3" strokeWidth={3} aria-hidden />}
      </button>
      <div className="min-w-0 flex-1">
        <button type="button" onClick={() => onEdit(task)} className="block max-w-full text-left">
          <span className={cn("block truncate text-sm font-medium", task.completed && "text-muted-foreground line-through")}>{task.title}</span>
        </button>
        {task.description && <p className="mt-0.5 line-clamp-1 text-[13px] text-muted-foreground">{task.description}</p>}
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1">
          {showSubject && <SubjectChip subject={task.subject} />}
          <span className="text-xs text-muted-foreground">{categoryLabel(task.category)}</span>
          <PriorityBadge priority={task.priority} />
          {showDue && <DueLabel due={task.due_date} today={today} completed={task.completed} />}
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-0.5 opacity-100 transition-opacity md:opacity-0 md:group-focus-within:opacity-100 md:group-hover:opacity-100">
        <Button variant="ghost" size="icon-sm" aria-label={`Edit "${task.title}"`} onClick={() => onEdit(task)}><Pencil /></Button>
        <Button variant="ghost" size="icon-sm" aria-label={`Delete "${task.title}"`} onClick={() => onDelete(task)}><Trash2 /></Button>
      </div>
    </li>
  );
}

interface ListProps {
  tasks: Task[];
  today: string;
  groupByDue?: boolean;
  showSubject?: boolean;
  showDue?: boolean;
}

export function TaskList({ tasks, today, groupByDue = false, showSubject = true, showDue = true }: ListProps) {
  const { editTask } = useDialogs();
  const { toggle, destroy } = useTaskActions();
  const row = (task: Task) => (
    <TaskRow key={task.id} task={task} today={today} showSubject={showSubject} showDue={showDue && !groupByDue}
      onToggle={toggle} onEdit={editTask} onDelete={destroy} />
  );

  if (!groupByDue) return <ul>{tasks.map(row)}</ul>;

  const groups: { label: string; tasks: Task[] }[] = [];
  for (const task of tasks) {
    const label = dueBucket(task.due_date, today);
    const last = groups[groups.length - 1];
    if (last && last.label === label) last.tasks.push(task);
    else groups.push({ label, tasks: [task] });
  }
  return (
    <div>
      {groups.map((group) => (
        <section key={group.label}>
          <h3 className={cn("flex items-center gap-2 border-b bg-muted/40 px-4 py-1.5 text-xs font-medium uppercase tracking-wide", group.label === "Overdue" ? "text-destructive" : "text-muted-foreground")}>
            {group.label}<span className="font-normal normal-case tracking-normal">{group.tasks.length}</span>
          </h3>
          <ul>{group.tasks.map(row)}</ul>
        </section>
      ))}
    </div>
  );
}
