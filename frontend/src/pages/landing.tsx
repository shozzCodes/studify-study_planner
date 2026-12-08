import { BarChart3, BookOpen, CalendarClock, CalendarDays, LayoutDashboard, ListChecks } from "lucide-react";
import { Link } from "react-router-dom";
import { Brand, TAGLINE } from "@/components/brand";

const FEATURES = [
  { icon: LayoutDashboard, title: "Dashboard", text: "See today’s work, upcoming deadlines and your study streak." },
  { icon: ListChecks, title: "Tasks", text: "Add tasks with due dates, priorities and categories, then search and filter them." },
  { icon: CalendarClock, title: "Planner", text: "Plan study sessions for the subjects that need your time." },
  { icon: CalendarDays, title: "Calendar", text: "View deadlines and study sessions by month or week." },
  { icon: BookOpen, title: "Subjects", text: "Group tasks and study time by course or topic." },
  { icon: BarChart3, title: "Analytics", text: "Track study time, completed tasks and progress by subject." },
];

const STEPS = [
  ["Add your subjects", "Create one for each course or topic."],
  ["Plan tasks and sessions", "Set due dates and schedule time to study."],
  ["Track your progress", "Check off work and see how your habits are going."],
];

const button = "inline-block rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-primary-foreground hover:bg-primary-hover";
const section = "mx-auto max-w-5xl px-5 py-16";
const heading = "text-2xl font-semibold tracking-tight";

const CSS = `
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
  .rise { animation: rise .7s ease-out both; }
  .grow { transform-origin: bottom; animation: grow .9s ease-out both; }
  .fill { transform-origin: left; animation: fill 1.2s .5s ease-out both; }
}
@keyframes rise { from { opacity: 0; transform: translateY(14px); } }
@keyframes grow { from { transform: scaleY(0); } }
@keyframes fill { from { transform: scaleX(0); } }`;

const TASKS = [["Revise sorting algorithms", "Today", true], ["Physics lab report", "Tomorrow", false], ["Statistics problem set", "Friday", false]] as const;
const WEEK = [["Mon", 45], ["Tue", 70], ["Wed", 35], ["Thu", 90], ["Fri", 60], ["Sat", 100], ["Sun", 50]] as const;
const SUBJECTS = [["Algorithms", 75, "#3b82f6"], ["Physics", 50, "#ec4899"], ["Statistics", 35, "#14b8a6"]] as const;
const panel = "rounded-xl border border-border bg-card p-5";

function Demo() {
  return (
    <figure className="rise mt-14 text-left" style={{ animationDelay: ".2s" }}>
      <div className="grid gap-3 rounded-2xl bg-muted p-3 sm:grid-cols-2">
        <div className={panel}>
          <p className="text-sm font-medium">Today’s plan</p>
          <ul className="mt-3 space-y-3">
            {TASKS.map(([name, due, done], i) => (
              <li key={name} className="rise flex items-center gap-3 text-sm" style={{ animationDelay: `${0.5 + i * 0.2}s` }}>
                <span className={`flex size-4 items-center justify-center rounded-full border text-[10px] ${done ? "border-primary bg-primary text-primary-foreground" : "border-input"}`}>{done && "✓"}</span>
                <span className={done ? "text-muted-foreground line-through" : ""}>{name}</span>
                <span className="ml-auto text-xs text-muted-foreground">{due}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className={panel}>
          <p className="text-sm font-medium">Weekly activity</p>
          <div className="mt-3 flex h-28 gap-2">
            {WEEK.map(([day, h], i) => (
              <div key={day} className="flex flex-1 flex-col items-center gap-1">
                <div className="flex w-full flex-1 items-end"><div className="grow w-full rounded-t bg-primary" style={{ height: `${h}%`, animationDelay: `${i * 0.08}s` }} /></div>
                <span className="text-[11px] text-muted-foreground">{day}</span>
              </div>
            ))}
          </div>
        </div>
        <div className={`${panel} sm:col-span-2`}>
          <p className="text-sm font-medium">Subject progress</p>
          {SUBJECTS.map(([name, value, color]) => (
            <div key={name} className="mt-3">
              <div className="flex justify-between text-xs"><span>{name}</span><span className="text-muted-foreground">{value}%</span></div>
              <div className="mt-1 h-1.5 rounded-full bg-muted"><div className="fill h-full rounded-full" style={{ width: `${value}%`, background: color }} /></div>
            </div>
          ))}
        </div>
      </div>
      <figcaption className="mt-2 text-center text-xs text-muted-foreground">Preview with sample data</figcaption>
    </figure>
  );
}

const SPOTLIGHTS = [
  { title: "Never lose track of a deadline", text: "Keep every assignment, quiz and project in one list, and see what needs attention first.",
    points: ["Due dates, priorities and categories", "Search and filter by subject or status", "Month and week calendar views"],
    rows: [["Algorithms quiz", "Today"], ["Physics lab report", "Tomorrow"], ["Statistics project", "Next week"]] },
  { title: "Turn intentions into study sessions", text: "Set aside time for each subject and work towards a daily study goal.",
    points: ["Plan sessions by subject", "Follow your daily goal", "Build a day streak"],
    rows: [["Algorithms revision", "4:00 PM"], ["Physics reading", "6:00 PM"], ["Daily goal", "2h"]] },
  { title: "Understand your study habits", text: "See where your time goes and decide what to focus on next.",
    points: ["7, 30 and 90 day views", "Study time by subject", "Completion and on-time rates"],
    rows: [["Study time", "12h 30m"], ["Tasks completed", "18"], ["Finished on time", "89%"]] },
];

const USES = [
  ["Exam season", "Spread revision across subjects and keep exam work visible."],
  ["Busy semesters", "Keep assignments, labs and quizzes from piling up unnoticed."],
  ["Self-study", "Group a topic’s tasks and time, then watch your progress."],
];

function Spotlights() {
  return (
    <>
      {SPOTLIGHTS.map((item, i) => (
        <section key={item.title} className={`${section} grid items-center gap-10 md:grid-cols-2`}>
          <div className={i % 2 ? "md:order-2" : ""}>
            <h2 className={heading}>{item.title}</h2>
            <p className="mt-3 text-muted-foreground">{item.text}</p>
            <ul className="mt-5 space-y-2 text-sm">
              {item.points.map((point) => <li key={point}><span className="mr-2 text-primary">✓</span>{point}</li>)}
            </ul>
          </div>
          <figure className="rounded-2xl bg-muted p-4">
            {item.rows.map(([label, value]) => (
              <div key={label} className="mb-2 flex justify-between rounded-lg border border-border bg-card p-4 text-sm transition-transform motion-safe:hover:translate-x-1">
                <span>{label}</span><span className="font-medium text-primary">{value}</span>
              </div>
            ))}
            <figcaption className="text-center text-xs text-muted-foreground">Sample data</figcaption>
          </figure>
        </section>
      ))}
      <section className={section}>
        <h2 className={heading}>Made for the way students work</h2>
        <div className="mt-8 grid gap-6 sm:grid-cols-3">
          {USES.map(([title, text]) => (
            <div key={title} className="rounded-xl bg-primary-soft p-5">
              <h3 className="font-medium">{title}</h3>
              <p className="mt-2 text-sm text-muted-foreground">{text}</p>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

function GetStarted() {
  return <Link to="/login" className={button}>Get started</Link>;
}

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <style>{CSS}</style>
      <header className="mx-auto flex max-w-5xl items-center justify-between px-3 py-4">
        <Brand />
        <GetStarted />
      </header>

      <main>
        <section className={`${section} text-center`}>
          <h1 className="rise text-4xl font-semibold tracking-tight sm:text-5xl">{TAGLINE}</h1>
          <p className="mx-auto mt-4 max-w-xl text-muted-foreground">
            Studify is a smart study planner that helps students manage tasks, deadlines and study time in one place.
          </p>
          <div className="mt-8 flex items-center justify-center gap-5">
            <GetStarted />
            <a href="#features" className="text-sm font-medium text-primary hover:underline">See features</a>
          </div>
          <Demo />
        </section>

        <section id="features" className={section}>
          <h2 className={heading}>What you can do</h2>
          <div className="mt-8 grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <article key={title} className="border-t border-border pt-5 transition-transform motion-safe:hover:-translate-y-1">
                <Icon className="size-5 text-primary" aria-hidden />
                <h3 className="mt-3 font-medium">{title}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{text}</p>
              </article>
            ))}
          </div>
        </section>

        <Spotlights />

        <section className={section}>
          <h2 className={heading}>How it works</h2>
          <ol className="mt-8 grid gap-6 sm:grid-cols-3">
            {STEPS.map(([title, text], i) => (
              <li key={title} className="border-l border-border pl-4">
                <h3 className="font-medium">{i + 1}. {title}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{text}</p>
              </li>
            ))}
          </ol>
          <p className="mt-8 text-sm text-muted-foreground">Your data is private to your own account, and you can export it anytime.</p>
        </section>

        <section className={`${section} text-center`}>
          <h2 className={`${heading} mb-6`}>Ready to study smarter?</h2>
          <GetStarted />
        </section>

        <section className={`${section} border-t border-border`}>
          <h2 className={heading}>Contact us</h2>
          <p className="mt-4 text-sm">Email: <a className="text-primary hover:underline" href="mailto:shozabali31@gmail.com">shozabali31@gmail.com</a></p>
          <p className="mt-2 text-sm">GitHub: <a className="text-primary hover:underline" href="https://github.com/shozzCodes" target="_blank" rel="noreferrer">github.com/shozzCodes</a></p>
        </section>
      </main>

      <footer className="border-t border-border py-6 text-center text-sm text-muted-foreground">© 2026 Studify</footer>
    </div>
  );
}
