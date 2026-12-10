import { Download, LogOut, Monitor, Moon, Sun } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input, Segmented, Select } from "@/components/ui/form";
import { DURATION_PRESETS } from "@/lib/constants";
import { ApiError, apiUrl } from "@/lib/api";
import { useAuth, useChangePassword, useMe, useUpdateSettings } from "@/lib/hooks";
import { errorMessage } from "@/lib/task-actions";
import type { Theme, WeekStart } from "@/lib/types";

function Section({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <Card className="grid gap-5 p-5 md:grid-cols-[220px_1fr] md:gap-8 md:p-6">
      <div><h2 className="text-sm font-semibold">{title}</h2><p className="mt-1 text-[13px] text-muted-foreground">{description}</p></div>
      <div>{children}</div>
    </Card>
  );
}

export default function SettingsPage() {
  const me = useMe().data!;
  const save = useUpdateSettings();
  const changePassword = useChangePassword();
  const { logout } = useAuth();

  const [name, setName] = React.useState(me.display_name);
  const [goalHours, setGoalHours] = React.useState(String(me.settings.daily_goal_minutes / 60));
  const [sessionMinutes, setSessionMinutes] = React.useState(String(me.settings.default_session_minutes));
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const [current, setCurrent] = React.useState("");
  const [next, setNext] = React.useState("");
  const [passwordErrors, setPasswordErrors] = React.useState<Record<string, string>>({});

  const instant = async (change: { theme?: Theme; week_starts_on?: WeekStart }, message: string) => {
    try {
      await save.mutateAsync(change);
      toast.success(message);
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  async function onSave(event: React.FormEvent) {
    event.preventDefault();
    setErrors({});
    const hours = parseFloat(goalHours);
    try {
      await save.mutateAsync({
        display_name: name,
        daily_goal_minutes: Number.isFinite(hours) ? Math.round(hours * 60) : 0,
        default_session_minutes: Number(sessionMinutes),
      });
      toast.success("Settings saved");
    } catch (error) {
      if (error instanceof ApiError && Object.keys(error.fields).length > 0) setErrors(error.fields);
      else toast.error(errorMessage(error));
    }
  }

  async function onPassword(event: React.FormEvent) {
    event.preventDefault();
    setPasswordErrors({});
    try {
      await changePassword.mutateAsync({ current_password: current, new_password: next });
      setCurrent("");
      setNext("");
      toast.success("Password changed. Your other devices were signed out.");
    } catch (error) {
      if (error instanceof ApiError && Object.keys(error.fields).length > 0) setPasswordErrors(error.fields);
      else toast.error(errorMessage(error));
    }
  }

  return (
    <>
      <PageHeader title="Settings" description="Make the planner work the way you do." />
      <div className="space-y-4">
        <Section title="Appearance" description="Choose how the app looks.">
          <Segmented<Theme> label="Theme" value={me.settings.theme} onChange={(theme) => void instant({ theme }, "Theme updated")}
            options={[{ value: "light", label: <span className="flex items-center gap-1.5"><Sun className="size-3.5" />Light</span> },
                      { value: "dark", label: <span className="flex items-center gap-1.5"><Moon className="size-3.5" />Dark</span> },
                      { value: "system", label: <span className="flex items-center gap-1.5"><Monitor className="size-3.5" />System</span> }]} />
        </Section>

        <Section title="Profile and planning" description="Your name and how your week and study goals are set up.">
          <form onSubmit={onSave} noValidate className="max-w-md space-y-4">
            <Field label="Display name" htmlFor="set-name" error={errors.display_name}>
              <Input id="set-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={60} aria-invalid={!!errors.display_name} />
            </Field>
            <Field label="Week starts on">
              <Segmented<WeekStart> label="Week starts on" value={me.settings.week_starts_on} onChange={(v) => void instant({ week_starts_on: v }, "Week start updated")}
                options={[{ value: "monday", label: "Monday" }, { value: "sunday", label: "Sunday" }]} />
            </Field>
            <Field label="Daily study goal (hours)" htmlFor="set-goal" error={errors.daily_goal_minutes} hint="Used for progress on the dashboard and the Focus page.">
              <Input id="set-goal" type="number" min={0.25} max={24} step={0.25} value={goalHours} onChange={(e) => setGoalHours(e.target.value)} aria-invalid={!!errors.daily_goal_minutes} />
            </Field>
            <Field label="Default focus length" htmlFor="set-session" error={errors.default_session_minutes}>
              <Select id="set-session" value={sessionMinutes} onChange={(e) => setSessionMinutes(e.target.value)}>
                {[...new Set([...DURATION_PRESETS, Number(sessionMinutes)])].sort((a, b) => a - b).map((m) => <option key={m} value={m}>{m} minutes</option>)}
              </Select>
            </Field>
            <Button type="submit" loading={save.isPending}>Save changes</Button>
          </form>
        </Section>

        <Section title="Password" description="Changing it signs you out everywhere else.">
          <form onSubmit={onPassword} noValidate className="max-w-md space-y-4">
            <Field label="Current password" htmlFor="set-current" error={passwordErrors.current_password}>
              <Input id="set-current" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} maxLength={128} aria-invalid={!!passwordErrors.current_password} />
            </Field>
            <Field label="New password" htmlFor="set-new" error={passwordErrors.new_password} hint="At least 8 characters.">
              <Input id="set-new" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} maxLength={128} aria-invalid={!!passwordErrors.new_password} />
            </Field>
            <Button type="submit" variant="outline" loading={changePassword.isPending} disabled={!current || !next}>Change password</Button>
          </form>
        </Section>

        <Section title="Your data" description="Download a copy of everything, or sign out of this device.">
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" asChild><a href={apiUrl("/export")} download><Download />Export data (JSON)</a></Button>
            <Button variant="outline" onClick={() => logout.mutate()}><LogOut />Log out</Button>
          </div>
        </Section>
      </div>
    </>
  );
}
