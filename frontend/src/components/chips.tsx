import { AlertCircle, Calendar } from "lucide-react";
import { Badge } from "@/components/ui/card";
import { colorHex, PRIORITIES } from "@/lib/constants";
import { formatDue } from "@/lib/dates";
import type { ColorKey, Priority, SubjectRef } from "@/lib/types";
import { cn } from "@/lib/utils";

export function ColorDot({ color, className }: { color: ColorKey | undefined | null; className?: string }) {
  return <span className={cn("inline-block size-2.5 shrink-0 rounded-full", className)} style={{ background: colorHex(color) }} aria-hidden />;
}

export function SubjectChip({ subject, className }: { subject: SubjectRef | null; className?: string }) {
  if (!subject) return null;
  return (
    <span className={cn("inline-flex max-w-full items-center gap-1.5 text-xs text-muted-foreground", className)}>
      <ColorDot color={subject.color} />
      <span className="truncate">{subject.name}</span>
    </span>
  );
}

const PRIORITY_STYLE: Record<Priority, string> = {
  high: "bg-destructive-soft text-destructive",
  medium: "bg-warning-soft text-warning",
  low: "bg-muted text-muted-foreground",
};

export function PriorityBadge({ priority }: { priority: Priority }) {
  const label = PRIORITIES.find((p) => p.value === priority)?.label ?? priority;
  return <Badge className={PRIORITY_STYLE[priority]}>{label}</Badge>;
}

export function DueLabel({ due, today, completed }: { due: string | null; today: string; completed?: boolean }) {
  if (!due) return <span className="text-xs text-muted-foreground">No due date</span>;
  const overdue = !completed && due < today;
  return (
    <span className={cn("inline-flex items-center gap-1 whitespace-nowrap text-xs", overdue ? "font-medium text-destructive" : "text-muted-foreground")}>
      {overdue ? <AlertCircle className="size-3.5" aria-hidden /> : <Calendar className="size-3.5" aria-hidden />}
      {formatDue(due, today)}
      {overdue && <span className="sr-only"> (overdue)</span>}
    </span>
  );
}
