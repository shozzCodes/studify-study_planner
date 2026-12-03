import { toast } from "sonner";
import { useDeleteTask, useRestoreTask, useUpdateTask } from "./hooks";
import { todayISO } from "./dates";
import type { Task } from "./types";

export const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong. Please try again.";

/** Complete / reopen / delete a task, with an Undo toast for deletes. */
export function useTaskActions() {
  const update = useUpdateTask();
  const remove = useDeleteTask();
  const restore = useRestoreTask();

  async function toggle(task: Task) {
    try {
      await update.mutateAsync({ id: task.id, completed: !task.completed, completed_on: todayISO() });
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }

  async function destroy(task: Task) {
    try {
      await remove.mutateAsync(task.id);
    } catch (error) {
      toast.error(errorMessage(error));
      return;
    }
    toast("Task deleted", {
      description: task.title,
      duration: 8000,
      action: {
        label: "Undo",
        onClick: async () => {
          try {
            await restore.mutateAsync(task.id);
            toast.success("Task restored");
          } catch (error) {
            toast.error(errorMessage(error));
          }
        },
      },
    });
  }

  return { toggle, destroy };
}
