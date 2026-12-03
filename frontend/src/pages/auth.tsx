import { GraduationCap } from "lucide-react";
import * as React from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input, Segmented } from "@/components/ui/form";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/hooks";

export default function AuthPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = React.useState<"login" | "register">("login");
  const [username, setUsername] = React.useState("");
  const [displayName, setDisplayName] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [fields, setFields] = React.useState<Record<string, string>>({});
  const [message, setMessage] = React.useState("");
  const busy = login.isPending || register.isPending;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setFields({});
    setMessage("");
    try {
      if (mode === "login") await login.mutateAsync({ username: username.trim(), password });
      else await register.mutateAsync({ username: username.trim(), password, ...(displayName.trim() && { display_name: displayName.trim() }) });
    } catch (error) {
      if (error instanceof ApiError && Object.keys(error.fields).length > 0) setFields(error.fields);
      else setMessage(error instanceof Error ? error.message : "Something went wrong.");
    }
  }

  const switchMode = (next: "login" | "register") => { setMode(next); setFields({}); setMessage(""); };

  return (
    <div className="flex min-h-screen items-center justify-center bg-muted/40 p-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex size-11 items-center justify-center rounded-xl bg-primary text-primary-foreground"><GraduationCap className="size-6" /></div>
          <h1 className="text-xl font-semibold tracking-tight">Study Planner</h1>
          <p className="mt-1 text-[13px] text-muted-foreground">Tasks, study sessions and subjects in one place.</p>
        </div>
        <Card className="p-6">
          <Segmented<"login" | "register"> label="Account" value={mode} onChange={switchMode} className="mb-5 w-full [&>button]:flex-1"
            options={[{ value: "login", label: "Log in" }, { value: "register", label: "Create account" }]} />
          <form onSubmit={submit} noValidate className="space-y-4">
            <Field label="Username" htmlFor="auth-username" error={fields.username} hint={mode === "register" ? "3 to 30 letters, numbers or underscores." : undefined}>
              <Input id="auth-username" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus maxLength={64} aria-invalid={!!fields.username} />
            </Field>
            {mode === "register" && (
              <Field label="Your name (optional)" htmlFor="auth-name" error={fields.display_name}>
                <Input id="auth-name" value={displayName} onChange={(e) => setDisplayName(e.target.value)} autoComplete="name" maxLength={60} />
              </Field>
            )}
            <Field label="Password" htmlFor="auth-password" error={fields.password} hint={mode === "register" ? "At least 8 characters." : undefined}>
              <Input id="auth-password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} maxLength={128} aria-invalid={!!fields.password} />
            </Field>
            {message && <p className="rounded-md bg-destructive-soft px-3 py-2 text-[13px] text-destructive" role="alert">{message}</p>}
            <Button type="submit" className="w-full" loading={busy}>{mode === "login" ? "Log in" : "Create account"}</Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
