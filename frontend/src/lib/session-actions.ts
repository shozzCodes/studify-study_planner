import { toast } from "sonner";
import { useUpdateSession } from "./hooks";
import { errorMessage } from "./task-actions";
import type { StudySession } from "./types";

export function useSessionActions() {
  const update = useUpdateSession();
  async function toggle(session: StudySession) {
    try {
      await update.mutateAsync({ id: session.id, status: session.status === "completed" ? "planned" : "completed" });
      if (session.status === "planned") toast.success("Session completed");
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }
  return { toggle };
}
