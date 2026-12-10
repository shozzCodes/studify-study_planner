import { Clock, Timer } from "lucide-react";
import { SubjectChip } from "@/components/chips";
import { useDialogs } from "@/components/forms";
import { endTime, formatMinutes, formatTime } from "@/lib/dates";
import type { StudySession } from "@/lib/types";

/** One finished focus session. Click it to correct or delete it. */
export function SessionCard({ session, showDate = false }: { session: StudySession; showDate?: boolean }) {
  const { editSession } = useDialogs();

  return (
    <div className="group flex items-start gap-3 border-b px-4 py-3 last:border-b-0 hover:bg-muted/50">
      <span className="mt-0.5 flex size-[18px] shrink-0 items-center justify-center rounded-md bg-primary-soft text-primary" aria-hidden>
        <Timer className="size-3" />
      </span>
      <div className="min-w-0 flex-1">
        <button type="button" onClick={() => editSession(session)} className="block max-w-full text-left" aria-label={`Edit focus session: ${session.objective || session.subject?.name || "Focus session"}`}>
          <span className="block truncate text-sm font-medium">
            {session.objective || session.subject?.name || "Focus session"}
          </span>
        </button>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Clock className="size-3.5" aria-hidden />
            {showDate && `${session.session_date} · `}
            {formatTime(session.start_time)} – {formatTime(endTime(session.start_time, session.actual_minutes))}
          </span>
          <span>{formatMinutes(session.actual_minutes)}</span>
          {session.objective && <SubjectChip subject={session.subject} />}
        </div>
      </div>
    </div>
  );
}
