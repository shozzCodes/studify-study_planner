import { Trash2 } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { useConfirm, Modal } from "@/components/ui/dialog";
import { Field, Input, Segmented, Select, Textarea } from "@/components/ui/form";
import { ColorDot } from "@/components/chips";
import { CATEGORIES, COLORS, DURATION_PRESETS, PRIORITIES } from "@/lib/constants";
import { addDaysISO, todayISO } from "@/lib/dates";
import { ApiError } from "@/lib/api";
import {
  useCreateSession, useCreateSubject, useCreateTask, useDeleteSession, useDeleteSubject, useMe,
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

/* ================================================================== session */

export interface SessionDefaults { subject_id?: number | null; session_date?: string }

function defaultStart(date: string) {
  if (date !== todayISO()) return "09:00";
  const hour = Math.min(new Date().getHours() + 1, 23);
  return `${String(hour).padStart(2, "0")}:00`;
}

function SessionForm({ session, defaults, onClose }: { session?: StudySession; defaults?: SessionDefaults; onClose: () => void }) {
  const me = useMe();
  const subjects = useSubjects();
  const create = useCreateSession();
  const update = useUpdateSession();
  const remove = useDeleteSession();
  const confirm = useConfirm();
  const { errors, busy, submit } = useSubmit(onClose);

  const initialDate = session?.session_date ?? defaults?.session_date ?? todayISO();
  const [subjectId, setSubjectId] = React.useState(String(session?.subject_id ?? defaults?.subject_id ?? ""));
  const [objective, setObjective] = React.useState(session?.objective ?? "");
  const [date, setDate] = React.useState(initialDate);
  const [start, setStart] = React.useState(session?.start_time ?? defaultStart(initialDate));
  const [duration, setDuration] = React.useState(String(session?.duration_minutes ?? me.data?.settings.default_session_minutes ?? 45));
  const [actual, setActual] = React.useState(String(session?.actual_minutes ?? ""));

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    const payload = {
      subject_id: subjectId ? Number(subjectId) : null,
      objective, session_date: date, start_time: start,
      duration_minutes: Number(duration),
    };
    const extra = session?.status === "completed" && actual ? { actual_minutes: Number(actual) } : {};
    void submit(
      () => (session ? update.mutateAsync({ id: session.id, ...payload, ...extra }) : create.mutateAsync(payload)),
      session ? "Session updated" : "Session planned",
    );
  }

  async function onDelete() {
    if (!session) return;
    const ok = await confirm({ title: "Delete this session?", description: "This cannot be undone.", confirmLabel: "Delete", destructive: true });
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
        <Field label="Subject" htmlFor="session-subject" error={errors.subject_id}>
          <Select id="session-subject" value={subjectId} onChange={(e) => setSubjectId(e.target.value)} autoFocus>
            <option value="">No subject</option>
            {subjects.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
        </Field>
        <Field label="Objective" htmlFor="session-objective" error={errors.objective} hint="What do you want to get done?">
          <Input id="session-objective" value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="e.g. Finish chapter 4 exercises" maxLength={300} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Date" htmlFor="session-date" error={errors.session_date}>
            <Input id="session-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-invalid={!!errors.session_date} />
          </Field>
          <Field label="Start time" htmlFor="session-start" error={errors.start_time}>
            <Input id="session-start" type="time" value={start} onChange={(e) => setStart(e.target.value)} aria-invalid={!!errors.start_time} />
          </Field>
        </div>
        <Field label="Duration (minutes)" htmlFor="session-duration" error={errors.duration_minutes}>
          <Input id="session-duration" type="number" min={5} max={480} step={5} value={duration} onChange={(e) => setDuration(e.target.value)} aria-invalid={!!errors.duration_minutes} />
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {DURATION_PRESETS.map((minutes) => (
              <Button key={minutes} size="sm" variant={Number(duration) === minutes ? "default" : "secondary"} onClick={() => setDuration(String(minutes))}>
                {minutes}m
              </Button>
            ))}
          </div>
        </Field>
        {session?.status === "completed" && (
          <Field label="Time actually studied (minutes)" htmlFor="session-actual" error={errors.actual_minutes}>
            <Input id="session-actual" type="number" min={5} max={480} value={actual} onChange={(e) => setActual(e.target.value)} />
          </Field>
        )}
      </div>
      <Footer busy={busy} label={session ? "Save changes" : "Plan session"} onCancel={onClose} onDelete={session ? onDelete : undefined} />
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
    const { total_tasks, sessions_completed, sessions_planned } = subject.stats;
    const sessions = sessions_completed + sessions_planned;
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
  | { kind: "session"; session?: StudySession; defaults?: SessionDefaults }
  | { kind: "subject"; subject?: Subject };

interface Dialogs {
  newTask: (defaults?: TaskDefaults) => void;
  editTask: (task: Task) => void;
  newSession: (defaults?: SessionDefaults) => void;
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
    newSession: (defaults) => setOpen({ kind: "session", defaults }),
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
      <Modal open={open?.kind === "session"} onOpenChange={(o) => !o && close()} title={open?.kind === "session" && open.session ? "Edit study session" : "Plan a study session"}>
        {open?.kind === "session" && <SessionForm key={open.session?.id ?? "new"} session={open.session} defaults={open.defaults} onClose={close} />}
      </Modal>
      <Modal open={open?.kind === "subject"} onOpenChange={(o) => !o && close()} title={open?.kind === "subject" && open.subject ? "Edit subject" : "New subject"}>
        {open?.kind === "subject" && <SubjectForm key={open.subject?.id ?? "new"} subject={open.subject} onClose={close} />}
      </Modal>
    </DialogsContext.Provider>
  );
}
