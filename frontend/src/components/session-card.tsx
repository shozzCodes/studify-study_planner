import { Check, Clock } from "lucide-react";
import { SubjectChip } from "@/components/chips";
import { FocusStartButton } from "@/components/focus";
import { useDialogs } from "@/components/forms";
import { Badge } from "@/components/ui/card";
import { endTime, formatMinutes, formatTime } from "@/lib/dates";
import { useSessionActions } from "@/lib/session-actions";
import type { StudySession } from "@/lib/types";
import { cn } from "@/lib/utils";

export function SessionCard({ session, today, showDate = false }: { session: StudySession; today: string; showDate?: boolean }) {
  const { editSession } = useDialogs();
  const { toggle } = useSessionActions();
  const done = session.status === "completed";
  const missed = !done && session.session_date < today;
  const minutes = done ? (session.actual_minutes ?? session.duration_minutes) : session.duration_minutes;

  return (
    <div className="group flex items-start gap-3 border-b px-4 py-3 last:border-b-0 hover:bg-muted/50">
      <button
        type="button"
        role="checkbox"
        aria-checked={done}
        aria-label={done ? "Mark session as planned" : "Mark session as completed"}
        onClick={() => toggle(session)}
        className={cn(
          "mt-0.5 flex size-[18px] shrink-0 items-center justify-center rounded-md border-[1.5px] transition-colors",
          done ? "border-success bg-success text-white" : "border-input hover:border-success",
        )}
      >
        {done && <Check className="size-3" strokeWidth={3} aria-hidden />}
      </button>
      <div className="min-w-0 flex-1">
        <button type="button" onClick={() => editSession(session)} className="block max-w-full text-left">
          <span className={cn("block truncate text-sm font-medium", done && "text-muted-foreground line-through")}>
            {session.objective || session.subject?.name || "Study session"}
          </span>
        </button>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Clock className="size-3.5" aria-hidden />
            {showDate && `${session.session_date} · `}
            {formatTime(session.start_time)} – {formatTime(endTime(session.start_time, session.duration_minutes))}
          </span>
          <span>{formatMinutes(minutes)}</span>
          {session.objective && <SubjectChip subject={session.subject} />}
          {missed && <Badge className="bg-destructive-soft text-destructive">Missed</Badge>}
        </div>
      </div>
      <div className="shrink-0 self-center"><FocusStartButton session={session} /></div>
    </div>
  );
}
