import { Trash2 } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { useConfirm, Modal } from "@/components/ui/dialog";
import { Field, Input, Segmented, Select, Textarea } from "@/components/ui/form";
import { ColorDot } from "@/components/chips";
import { CATEGORIES, COLORS, PRIORITIES } from "@/lib/constants";
import { addDaysISO, formatTime, todayISO } from "@/lib/dates";
import { ApiError } from "@/lib/api";
import {
  useCreateSubject, useCreateTask, useDeleteSession, useDeleteSubject,
  useSubjects, useUpdateSession, useUpdateSubject, useUpdateTask,
} from "@/lib/hooks";
import { errorMessage, useTaskActions } from "@/lib/task-actions";
import type { Category, ColorKey, Priority, StudySession, Subject, Task } from "@/lib/types";
import { cn } from "@/lib/utils";

type FieldErrors = Record<string, string>;

/** Runs a save; shows field errors from the API inline and anything else as a toast. */
function useSubmit(onDone: () => void) {
  const [errors, setErrors] = React.useState<FieldErrors>({});
  const [busy, setBusy] = React.useState(false);
  async function submit(action: () => Promise<unknown>, success: string) {
    setBusy(true);
    setErrors({});
    try {
      await action();
      toast.success(success);
      onDone();
    } catch (error) {
      if (error instanceof ApiError && Object.keys(error.fields).length > 0) setErrors(error.fields);
      else toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }
  return { errors, busy, submit };
}

function Footer({ busy, label, onCancel, onDelete }: { busy: boolean; label: string; onCancel: () => void; onDelete?: () => void }) {
  return (
    <div className="mt-6 flex items-center gap-2">
      {onDelete && (
        <Button variant="ghost" className="text-destructive hover:bg-destructive-soft" onClick={onDelete}>
          <Trash2 /> Delete
        </Button>
      )}
      <div className="ml-auto flex gap-2">
        <Button variant="outline" onClick={onCancel}>Cancel</Button>
        <Button type="submit" loading={busy}>{label}</Button>
      </div>
    </div>
  );
}

/* ====================================================================== task */

export interface TaskDefaults { subject_id?: number | null; due_date?: string | null }

function TaskForm({ task, defaults, onClose }: { task?: Task; defaults?: TaskDefaults; onClose: () => void }) {
  const subjects = useSubjects();
  const create = useCreateTask();
  const update = useUpdateTask();
  const actions = useTaskActions();
  const confirm = useConfirm();
  const { errors, busy, submit } = useSubmit(onClose);
  const today = todayISO();

  const [title, setTitle] = React.useState(task?.title ?? "");
  const [description, setDescription] = React.useState(task?.description ?? "");
  const [subjectId, setSubjectId] = React.useState(String(task?.subject_id ?? defaults?.subject_id ?? ""));
  const [category, setCategory] = React.useState<Category>(task?.category ?? "homework");
  const [priority, setPriority] = React.useState<Priority>(task?.priority ?? "medium");
  const [due, setDue] = React.useState(task ? (task.due_date ?? "") : (defaults?.due_date ?? ""));

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    const payload = {
      title, description, category, priority,
      due_date: due || null,
      subject_id: subjectId ? Number(subjectId) : null,
    };
    void submit(
      () => (task ? update.mutateAsync({ id: task.id, ...payload }) : create.mutateAsync(payload)),
      task ? "Task updated" : "Task added",
    );
  }

  async function onDelete() {
    if (!task) return;
    const ok = await confirm({ title: "Delete this task?", description: "You can undo this right after.", confirmLabel: "Delete", destructive: true });
    if (ok) {
      onClose();
      await actions.destroy(task);
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate>
      <div className="space-y-4">
        <Field label="Title" htmlFor="task-title" error={errors.title}>
          <Input id="task-title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Finish lab report" autoFocus maxLength={200} aria-invalid={!!errors.title} />
        </Field>
        <Field label="Description" htmlFor="task-description" error={errors.description}>
          <Textarea id="task-description" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Optional notes" maxLength={2000} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Subject" htmlFor="task-subject" error={errors.subject_id}>
            <Select id="task-subject" value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
              <option value="">No subject</option>
              {subjects.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </Field>
          <Field label="Category" htmlFor="task-category" error={errors.category}>
            <Select id="task-category" value={category} onChange={(e) => setCategory(e.target.value as Category)}>
              {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
            </Select>
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Priority" error={errors.priority}>
            <Segmented label="Priority" value={priority} onChange={setPriority} options={PRIORITIES} className="w-full [&>button]:flex-1" />
          </Field>
          <Field label="Due date" htmlFor="task-due" error={errors.due_date}>
            <Input id="task-due" type="date" value={due} onChange={(e) => setDue(e.target.value)} aria-invalid={!!errors.due_date} />
            <div className="mt-1.5 flex gap-1.5">
              <Button size="sm" variant="secondary" onClick={() => setDue(today)}>Today</Button>
              <Button size="sm" variant="secondary" onClick={() => setDue(addDaysISO(today, 1))}>Tomorrow</Button>
              {due && <Button size="sm" variant="ghost" onClick={() => setDue("")}>Clear</Button>}
            </div>
          </Field>
        </div>
      </div>
      <Footer busy={busy} label={task ? "Save changes" : "Add task"} onCancel={onClose} onDelete={task ? onDelete : undefined} />
    </form>
  );
}

/* ================================================================== focus session */
// Focus sessions are created by the Focus Timer when it is finished. This dialog only
// corrects one afterwards (what it was for, how long it really was) or deletes it.

function SessionForm({ session, onClose }: { session: StudySession; onClose: () => void }) {
  const subjects = useSubjects();
  const update = useUpdateSession();
  const remove = useDeleteSession();
  const confirm = useConfirm();
  const { errors, busy, submit } = useSubmit(onClose);

  const [subjectId, setSubjectId] = React.useState(String(session.subject_id ?? ""));
  const [objective, setObjective] = React.useState(session.objective);
  const [actual, setActual] = React.useState(String(session.actual_minutes));

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    void submit(
      () => update.mutateAsync({
        id: session.id, subject_id: subjectId ? Number(subjectId) : null,
        objective, actual_minutes: Number(actual),
      }),
      "Session updated",
    );
  }

  async function onDelete() {
    const ok = await confirm({ title: "Delete this focus session?", description: "Its time will no longer count towards your totals. This cannot be undone.", confirmLabel: "Delete", destructive: true });
    if (!ok) return;
    try {
      await remove.mutateAsync(session.id);
      toast.success("Session deleted");
      onClose();
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate>
      <div className="space-y-4">
        <p className="text-[13px] text-muted-foreground">
          Started {session.session_date} at {formatTime(session.start_time)}
        </p>
        <Field label="What you worked on" htmlFor="session-objective" error={errors.objective}>
          <Input id="session-objective" value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="e.g. Chapter 4 practice problems" maxLength={300} autoFocus />
        </Field>
        <Field label="Subject" htmlFor="session-subject" error={errors.subject_id}>
          <Select id="session-subject" value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
            <option value="">No subject</option>
            {subjects.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
        </Field>
        <Field label="Time studied (minutes)" htmlFor="session-actual" error={errors.actual_minutes}>
          <Input id="session-actual" type="number" min={5} max={480} value={actual} onChange={(e) => setActual(e.target.value)} aria-invalid={!!errors.actual_minutes} />
        </Field>
      </div>
      <Footer busy={busy} label="Save changes" onCancel={onClose} onDelete={onDelete} />
    </form>
  );
}

/* ================================================================= subject */

function SubjectForm({ subject, onClose }: { subject?: Subject; onClose: () => void }) {
  const create = useCreateSubject();
  const update = useUpdateSubject();
  const remove = useDeleteSubject();
  const confirm = useConfirm();
  const { errors, busy, submit } = useSubmit(onClose);
  const [name, setName] = React.useState(subject?.name ?? "");
  const [description, setDescription] = React.useState(subject?.description ?? "");
  const [color, setColor] = React.useState<ColorKey>(subject?.color ?? "blue");

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    const payload = { name, description, color };
    void submit(
      () => (subject ? update.mutateAsync({ id: subject.id, ...payload }) : create.mutateAsync(payload)),
      subject ? "Subject updated" : "Subject added",
    );
  }

  async function onDelete() {
    if (!subject) return;
    const { total_tasks, sessions_completed: sessions } = subject.stats;
    const ok = await confirm({
      title: `Delete ${subject.name}?`,
      description: total_tasks + sessions > 0
        ? `Its ${total_tasks} task${total_tasks === 1 ? "" : "s"} and ${sessions} session${sessions === 1 ? "" : "s"} are kept, but will no longer belong to a subject.`
        : "This subject has no tasks or sessions.",
      confirmLabel: "Delete subject",
      destructive: true,
    });
    if (!ok) return;
    try {
      await remove.mutateAsync(subject.id);
      toast.success("Subject deleted");
      onClose();
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate>
      <div className="space-y-4">
        <Field label="Name" htmlFor="subject-name" error={errors.name}>
          <Input id="subject-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Data Structures" autoFocus maxLength={60} aria-invalid={!!errors.name} />
        </Field>
        <Field label="Description" htmlFor="subject-description" error={errors.description}>
          <Textarea id="subject-description" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Optional: course code, teacher, goals" maxLength={500} />
        </Field>
        <Field label="Colour" error={errors.color}>
          <div role="radiogroup" aria-label="Colour" className="flex flex-wrap gap-2">
            {(Object.keys(COLORS) as ColorKey[]).map((key) => (
              <button
                key={key}
                type="button"
                role="radio"
                aria-checked={color === key}
                aria-label={COLORS[key].label}
                onClick={() => setColor(key)}
                className={cn("flex size-8 items-center justify-center rounded-full border-2 transition", color === key ? "border-foreground" : "border-transparent hover:border-border")}
              >
                <ColorDot color={key} className="size-5" />
              </button>
            ))}
          </div>
        </Field>
      </div>
      <Footer busy={busy} label={subject ? "Save changes" : "Add subject"} onCancel={onClose} onDelete={subject ? onDelete : undefined} />
    </form>
  );
}

/* ================================================================ provider */

type Open =
  | { kind: "task"; task?: Task; defaults?: TaskDefaults }
  | { kind: "session"; session: StudySession }
  | { kind: "subject"; subject?: Subject };

interface Dialogs {
  newTask: (defaults?: TaskDefaults) => void;
  editTask: (task: Task) => void;
  editSession: (session: StudySession) => void;
  newSubject: () => void;
  editSubject: (subject: Subject) => void;
}

const DialogsContext = React.createContext<Dialogs | null>(null);

export function useDialogs() {
  const value = React.useContext(DialogsContext);
  if (!value) throw new Error("useDialogs must be used inside DialogsProvider");
  return value;
}

export function DialogsProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = React.useState<Open | null>(null);
  const close = () => setOpen(null);
  const api = React.useMemo<Dialogs>(() => ({
    newTask: (defaults) => setOpen({ kind: "task", defaults }),
    editTask: (task) => setOpen({ kind: "task", task }),
    editSession: (session) => setOpen({ kind: "session", session }),
    newSubject: () => setOpen({ kind: "subject" }),
    editSubject: (subject) => setOpen({ kind: "subject", subject }),
  }), []);

  return (
    <DialogsContext.Provider value={api}>
      {children}
      <Modal open={open?.kind === "task"} onOpenChange={(o) => !o && close()} title={open?.kind === "task" && open.task ? "Edit task" : "New task"}>
        {open?.kind === "task" && <TaskForm key={open.task?.id ?? "new"} task={open.task} defaults={open.defaults} onClose={close} />}
      </Modal>
      <Modal open={open?.kind === "session"} onOpenChange={(o) => !o && close()} title="Edit focus session">
        {open?.kind === "session" && <SessionForm key={open.session.id} session={open.session} onClose={close} />}
      </Modal>
      <Modal open={open?.kind === "subject"} onOpenChange={(o) => !o && close()} title={open?.kind === "subject" && open.subject ? "Edit subject" : "New subject"}>
        {open?.kind === "subject" && <SubjectForm key={open.subject?.id ?? "new"} subject={open.subject} onClose={close} />}
      </Modal>
    </DialogsContext.Provider>
  );
}
