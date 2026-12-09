import { BarChart3, BookOpen, CalendarClock, CalendarDays, ListChecks, Menu, Target, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import dashboardShot from "@/assets/shot-dashboard.webp";
import analyticsShot from "@/assets/shot-analytics.webp";
import calendarShot from "@/assets/shot-calendar.webp";
import subjectsShot from "@/assets/shot-subjects.webp";
import tasksShot from "@/assets/shot-tasks.webp";
import { Brand, TAGLINE } from "@/components/brand";

const NAV = [["Home", "home"], ["Features", "features"], ["How It Works", "how-it-works"], ["About", "about"], ["Contact", "contact"]] as const;

const FEATURES = [
  { icon: ListChecks, title: "Task management", text: "Set due dates, priorities and categories, then search and filter your tasks." },
  { icon: CalendarClock, title: "Study planning", text: "Plan study sessions and work towards a daily study goal." },
  { icon: BookOpen, title: "Subject organization", text: "Group tasks and study time by course or topic." },
  { icon: CalendarDays, title: "Deadline tracking", text: "See what is due, with month and week calendar views." },
  { icon: BarChart3, title: "Analytics", text: "Review study time, completion rate and progress by subject." },
  { icon: Target, title: "Daily momentum", text: "Follow today’s work and keep your study streak going." },
];

const STEPS = [
  ["Organize your subjects", "Create a space for each course or topic."],
  ["Create and manage study tasks", "Add due dates and priorities, and plan time to study."],
  ["Track deadlines and stay productive", "Check off work and see how you are progressing."],
];

const primary = "inline-flex items-center justify-center rounded-lg bg-[#fbbf24] px-5 py-2.5 text-sm font-semibold text-[#141a45] hover:bg-[#f59e0b]";
const secondary = "inline-flex items-center justify-center rounded-lg border border-white/40 px-5 py-2.5 text-sm font-medium text-white hover:bg-white/10";
const container = "mx-auto max-w-5xl px-5";
const section = `${container} scroll-mt-16 py-20`;
const heading = "text-2xl font-semibold tracking-tight sm:text-3xl";

const CSS = `
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
  .reveal > :not(svg) { opacity: 0; transform: translateY(24px); transition: opacity .7s ease, transform .7s ease; }
  .reveal.shown > :not(svg) { opacity: 1; transform: none; }
  .reveal.shown > :nth-child(2) { transition-delay: .12s; }
  .reveal.shown > :nth-child(3) { transition-delay: .24s; }
  .reveal.shown > :nth-child(n+4) { transition-delay: .36s; }
  .float { animation: float 6s ease-in-out infinite alternate; }
}
@keyframes float { to { translate: 0 -14px; } }`;

// Fades each section in the first time it scrolls into view.
function useReveal() {
  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add("shown");
        observer.unobserve(entry.target);
      }
    }, { threshold: 0.08 });
    document.querySelectorAll("[data-reveal]").forEach((el) => {
      el.classList.add("reveal");
      observer.observe(el);
    });
    return () => observer.disconnect();
  }, []);
}

const ART: Record<string, ReactNode> = {
  books: <><rect x="14" y="76" width="92" height="18" rx="4" /><rect x="22" y="58" width="80" height="18" rx="4" /><rect x="18" y="40" width="76" height="18" rx="4" /><path d="M30 40v18M36 58v18M28 76v18" /></>,
  calendar: <><rect x="16" y="24" width="88" height="80" rx="10" /><path d="M16 46h88M38 14v20M82 14v20M36 68l8 8 14-16M70 70h18M36 90h52" /></>,
  clock: <><circle cx="60" cy="60" r="44" /><path d="M60 34v26l18 12M60 16v8M60 96v8M16 60h8M96 60h8" /></>,
  cap: <><path d="M8 46l52-24 52 24-52 24z" /><path d="M32 58v26c14 14 42 14 56 0V58M104 50v36" /></>,
};

function Art({ name, className }: { name: string; className: string }) {
  return (
    <svg viewBox="0 0 120 120" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"
      className={`float pointer-events-none absolute -z-10 size-20 text-primary opacity-15 sm:size-32 ${className}`}>
      {ART[name]}
    </svg>
  );
}

const TONES = ["bg-[#3b5bdb]", "bg-[#b45309]", "bg-[#0f766e]", "bg-[#be185d]", "bg-[#6d28d9]", "bg-[#c2410c]"];

function StudyScene({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 400 300" role="img" aria-label="Illustration of a student working at a desk" className={`h-auto w-full ${className}`}>
      <circle cx="200" cy="150" r="140" fill="#3b5bdb" opacity=".18" />
      <rect x="40" y="40" width="92" height="80" rx="10" fill="#fff" /><rect x="40" y="40" width="92" height="22" rx="10" fill="#f59e0b" />
      <path d="M56 80h12M80 80h12M104 80h12M56 100h12M80 100l6 6 10-12" stroke="#3b5bdb" strokeWidth="6" fill="none" />
      <circle cx="320" cy="75" r="34" fill="#14b8a6" /><path d="M320 55v20l14 10" stroke="#fff" strokeWidth="6" fill="none" strokeLinecap="round" />
      <path d="M145 235c0-70 20-100 60-100s60 30 60 100z" fill="#ec4899" />
      <circle cx="205" cy="105" r="34" fill="#f2b48c" /><path d="M170 105c-4-55 78-55 70 0-18-4-34-12-42-24-6 14-16 22-28 24z" fill="#1f2455" />
      <path d="M150 235l14-62h82l14 62z" fill="#c7d2fe" /><circle cx="205" cy="204" r="9" fill="#3b5bdb" />
      <rect x="30" y="235" width="340" height="14" rx="7" fill="#f59e0b" />
      <rect x="55" y="219" width="64" height="16" rx="3" fill="#14b8a6" /><rect x="62" y="203" width="52" height="16" rx="3" fill="#6366f1" />
      <path d="M305 235v-30h34v30z" fill="#fff" /><path d="M322 205c-30-10-22-42 0-18 10-36 40-8 0 18z" fill="#22c55e" />
    </svg>
  );
}

const TOUR = [
  { img: dashboardShot, title: "Dashboard", text: "Your day at a glance as soon as you sign in.", points: ["Open and completed task counts", "Study time and day streak", "Weekly activity and subject progress"] },
  { img: tasksShot, title: "Tasks", text: "Everything you need to get done, in one list.", points: ["Search by task", "Filter by status, subject, priority and category", "Sort by due date"] },
  { img: calendarShot, title: "Calendar", text: "Deadlines and study sessions side by side.", points: ["Month and week views", "Upcoming deadlines panel", "Add tasks or plan sessions from the page"] },
  { img: subjectsShot, title: "Subjects", text: "A card for every course or topic.", points: ["Color coding", "Open and done task counts", "Time studied and progress"] },
  { img: analyticsShot, title: "Analytics", text: "Learn how your study habits are going.", points: ["7, 30 and 90 day ranges", "Completion and on-time rates", "Study time by subject"] },
];

// The section currently under the navbar.
function useActiveSection() {
  const [active, setActive] = useState<string>("home");
  useEffect(() => {
    const update = () => {
      let current = "home";
      for (const [, id] of NAV) {
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top <= 140) current = id;
      }
      // The last section may be too short to ever reach the top.
      if (window.scrollY > 0 && window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) current = "contact";
      setActive(current);
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, []);
  return active;
}

function Navbar() {
  const [open, setOpen] = useState(false);
  const active = useActiveSection();
  const nav = useRef<HTMLElement>(null);
  const [atTop, setAtTop] = useState(true);
  // Over the navy hero the bar uses white text; the open mobile menu stays light.
  const onHero = active === "home" && !open;
  const tone = !onHero ? "border-border/50 bg-background/70 backdrop-blur-lg"
    : atTop ? "border-transparent bg-transparent text-white" : "border-white/10 bg-[#141a45]/80 text-white backdrop-blur-lg";

  useEffect(() => {
    const update = () => setAtTop(window.scrollY < 10);
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);
  const [bar, setBar] = useState({ left: 0, width: 0 });

  useEffect(() => {
    const move = () => {
      const link = nav.current?.querySelector<HTMLElement>(`[href="#${active}"]`);
      if (link) setBar({ left: link.offsetLeft, width: link.offsetWidth });
    };
    move();
    void document.fonts?.ready.then(move);
    window.addEventListener("resize", move);
    return () => window.removeEventListener("resize", move);
  }, [active]);

  const links = NAV.map(([label, id]) => (
    <a key={id} href={`#${id}`} onClick={() => setOpen(false)} aria-current={active === id ? "location" : undefined}
      className={`py-2 text-sm font-medium transition-colors ${onHero ? "text-white/80 hover:text-white aria-[current]:text-white" : "text-muted-foreground hover:text-foreground aria-[current]:text-foreground"}`}>{label}</a>
  ));

  return (
    <header className={`sticky top-0 z-20 border-b transition-colors duration-300 ${tone}`} onKeyDown={(e) => e.key === "Escape" && setOpen(false)}>
      <div className={`${container} flex h-16 items-center justify-between gap-3`}>
        <Brand />
        <nav ref={nav} aria-label="Main" className="relative hidden gap-7 md:flex">
          {links}
          <span aria-hidden className="absolute bottom-0 h-0.5 rounded-full bg-[#fbbf24] motion-safe:transition-all motion-safe:duration-300" style={bar} />
        </nav>
        <div className="flex items-center gap-2">
          <Link to="/login" className={primary}>Get Started</Link>
          <button type="button" className="rounded-lg p-2 md:hidden" aria-label="Menu" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>
        </div>
      </div>
      {open && <nav aria-label="Mobile" className="flex flex-col border-t border-border px-5 py-2 md:hidden [&_[aria-current]]:underline [&_[aria-current]]:decoration-2 [&_[aria-current]]:underline-offset-8">{links}</nav>}
    </header>
  );
}

function Preview() {
  return (
    <figure className="mt-14 text-left">
      <div className="rounded-2xl border border-border bg-muted p-3 sm:p-5">
        <div className="grid grid-cols-3 gap-2 sm:gap-3">
          {[["Open tasks", "4"], ["Studied today", "1h 15m"], ["Day streak", "5 days"]].map(([label, value]) => (
            <div key={label} className="rounded-xl border border-border bg-card p-3 sm:p-4">
              <p className="text-xs text-muted-foreground">{label}</p>
              <p className="mt-1 font-semibold sm:text-2xl">{value}</p>
            </div>
          ))}
        </div>
        <div className="mt-3 rounded-xl border border-border bg-card p-4">
          <p className="text-sm font-medium">Today</p>
          {[["Revise sorting algorithms", "High"], ["Physics lab report", "Medium"], ["Statistics problem set", "Low"]].map(([task, level]) => (
            <div key={task} className="mt-3 flex items-center gap-3 text-sm">
              <span className="size-4 shrink-0 rounded-full border border-input" />
              <span>{task}</span>
              <span className="ml-auto text-xs text-muted-foreground">{level}</span>
            </div>
          ))}
        </div>
      </div>
      <figcaption className="mt-2 text-center text-xs text-muted-foreground">Product preview with sample data</figcaption>
    </figure>
  );
}

export default function LandingPage() {
  useReveal();
  return (
    <div className="min-h-screen bg-background text-foreground">
      <style>{CSS}</style>
      <Navbar />
      <main>
        <div className="-mt-[65px] pt-[65px] bg-[#141a45] bg-[radial-gradient(circle_at_15%_20%,#3b5bdb66,transparent_40%),radial-gradient(circle_at_85%_75%,#ec489944,transparent_40%),radial-gradient(#ffffff18_1px,transparent_1px)] bg-[length:100%_100%,100%_100%,22px_22px] text-white">
          <section id="home" data-reveal className={`${section} text-center`}>
            <div className="grid items-center gap-10 text-left md:grid-cols-2">
              <div>
                <p className="text-sm font-semibold text-[#fbbf24]">{TAGLINE}</p>
                <h1 className="mt-3 text-4xl font-bold tracking-tight sm:text-5xl">Your whole study life, <span className="text-[#fbbf24]">planned</span> in one place</h1>
                <p className="mt-5 text-[#c7cdf5]">Studify is a smart study planner for organizing subjects, managing tasks and staying ahead of deadlines.</p>
                <div className="mt-8 flex flex-wrap gap-3">
                  <Link to="/login" className={primary}>Get Started</Link>
                  <a href="#features" className={secondary}>Explore Features</a>
                </div>
              </div>
              <StudyScene />
            </div>
            <div className="text-foreground [&_figcaption]:text-[#c7cdf5]"><Preview /></div>
          </section>
        </div>

        <section id="features" data-reveal className={section}>
          <Art name="calendar" className="right-2 top-4" />
          <h2 className={heading}>Everything you need to stay on track</h2>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, text }, i) => (
              <article key={title} className="rounded-xl border border-border bg-card p-6">
                <span className={`flex size-11 items-center justify-center rounded-xl text-white ${TONES[i]}`}><Icon className="size-5" aria-hidden /></span>
                <h3 className="mt-4 font-medium">{title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{text}</p>
              </article>
            ))}
          </div>
        </section>

        <section id="how-it-works" className="scroll-mt-16 bg-primary-soft bg-[radial-gradient(#3b5bdb26_1px,transparent_1px)] bg-[length:22px_22px]">
          <div data-reveal className={`${container} relative isolate py-20`}>
            <Art name="cap" className="right-2 top-4" />
            <h2 className={heading}>How it works</h2>
            <ol className="mt-10 grid gap-8 md:grid-cols-3">
              {STEPS.map(([title, text], i) => (
                <li key={title} className="rounded-2xl border border-border bg-card p-6">
                  <span className={`flex size-9 items-center justify-center rounded-full text-sm font-medium text-white ${TONES[i]}`}>{i + 1}</span>
                  <h3 className="mt-4 font-medium">{title}</h3>
                  <p className="mt-2 text-sm text-muted-foreground">{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="about" className={section}>
          <div data-reveal><h2 className={`${heading} text-center`}>See Studify at work</h2></div>
          {TOUR.map(({ img, title, text, points }, i) => (
            <article key={title} data-reveal className="mt-16 grid items-center gap-8 md:grid-cols-5">
              <div className={`rounded-2xl p-2 shadow-lg sm:p-3 md:col-span-3 ${TONES[i]} ${i % 2 ? "md:order-2" : ""}`}>
                <a href={img} target="_blank" rel="noreferrer" aria-label={`Open the ${title} screenshot full size`}>
                  <img src={img} alt={`Studify ${title} screen`} className="h-auto w-full rounded-lg bg-white transition-transform duration-500 motion-safe:hover:scale-[1.02]" />
                </a>
              </div>
              <div className="md:col-span-2">
                <h3 className="text-xl font-semibold">{title}</h3>
                <p className="mt-2 text-muted-foreground">{text}</p>
                <ul className="mt-4 space-y-2 text-sm">{points.map((point) => <li key={point}><span className="mr-2 text-primary">✓</span>{point}</li>)}</ul>
              </div>
            </article>
          ))}
          <p className="mt-12 text-center text-sm text-muted-foreground">Your data is private to your account, and you can export it anytime.</p>
        </section>

        <section id="contact" data-reveal className={section}>
          <Art name="books" className="right-0 top-0" />
          <div className="rounded-3xl bg-[#141a45] px-6 py-14 text-center text-white">
            <h2 className={heading}>We’d love to hear from you</h2>
            <p className="mx-auto mt-3 max-w-md text-[#c7cdf5]">Have a question, some feedback or a suggestion? Send us a message.</p>
            <a href="mailto:shozabali31@gmail.com?subject=Studify%20feedback" className={`${primary} mt-6`}>Email us</a>
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div data-reveal className={`${container} flex flex-col gap-6 py-10 sm:flex-row sm:justify-between`}>
          <div>
            <Brand />
            <p className="mt-2 px-2 text-sm text-muted-foreground">A smart study planner for students.</p>
          </div>
          <nav aria-label="Footer" className="flex flex-wrap items-start gap-6 text-sm text-muted-foreground">
            {NAV.filter(([, id]) => id !== "how-it-works").map(([label, id]) => <a key={id} href={`#${id}`} className="hover:text-foreground">{label}</a>)}
          </nav>
        </div>
        <p className={`${container} pb-6 text-xs text-muted-foreground`}>© 2026 Studify</p>
      </footer>
    </div>
  );
}
