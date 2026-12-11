import {
  BarChart3, BookOpen, CalendarDays, LayoutDashboard, ListChecks,
  LogOut, Menu, Settings, Timer,
} from "lucide-react";
import * as React from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { Brand, APP_NAME, DEFAULT_TITLE } from "@/components/brand";
import { NewMenu } from "@/components/new-menu";
import { ThemeSlider } from "@/components/theme-slider";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { useAuth, useMe } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/tasks", label: "Tasks", icon: ListChecks },
  { to: "/focus", label: "Focus", icon: Timer },
  { to: "/calendar", label: "Calendar", icon: CalendarDays },
  { to: "/subjects", label: "Subjects", icon: BookOpen },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/settings", label: "Settings", icon: Settings },
];

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const me = useMe().data;
  const { logout } = useAuth();
  const name = me?.display_name ?? "";
  return (
    <div className="flex h-full flex-col gap-4 p-3">
      <div className="pt-1"><Brand /></div>
      <NewMenu className="w-full justify-start" />
      <nav aria-label="Main" className="flex-1 space-y-0.5">
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) => cn(
              "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors [&_svg]:size-4",
              isActive ? "bg-primary-soft text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            <Icon aria-hidden />{label}
          </NavLink>
        ))}
      </nav>
      <ThemeSlider />
      <div className="flex items-center gap-2.5 rounded-lg border bg-card p-2">
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary-soft text-[13px] font-semibold text-primary" aria-hidden>
          {name.charAt(0).toUpperCase()}
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate text-[13px] font-medium">{name}</div>
          <div className="truncate text-xs text-muted-foreground">@{me?.username}</div>
        </div>
        <Button variant="ghost" size="icon-sm" aria-label="Log out" onClick={() => logout.mutate()}><LogOut /></Button>
      </div>
    </div>
  );
}

const PAGE_TITLES: Record<string, string> = Object.fromEntries(
  [["", "Dashboard"], ...NAV.slice(1).map(({ to, label }) => [to.slice(1), label])],
);

export function AppShell() {
  const [drawer, setDrawer] = React.useState(false);
  const location = useLocation();
  React.useEffect(() => { window.scrollTo(0, 0); }, [location.pathname]);

  // Browser tab title: "Tasks · Studify" (subject pages count as "Subjects").
  React.useEffect(() => {
    const page = PAGE_TITLES[location.pathname.split("/")[1] ?? ""];
    document.title = page ? `${page} · ${APP_NAME}` : DEFAULT_TITLE;
    return () => { document.title = DEFAULT_TITLE; };
  }, [location.pathname]);

  return (
    <div className="min-h-screen md:grid md:grid-cols-[232px_1fr]">
      <aside className="sticky top-0 hidden h-screen border-r bg-sidebar md:block"><SidebarContent /></aside>
      <Drawer open={drawer} onOpenChange={setDrawer}><SidebarContent onNavigate={() => setDrawer(false)} /></Drawer>
      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex items-center gap-2 border-b bg-background/90 px-3 py-2 backdrop-blur md:hidden">
          <Button variant="ghost" size="icon" aria-label="Open menu" onClick={() => setDrawer(true)}><Menu /></Button>
          <div className="flex-1"><Brand /></div>
          <NewMenu iconOnly />
        </header>
        <main className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 md:py-8">
          <div key={location.pathname} className="animate-rise"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{title}</h1>
        {description && <p className="mt-0.5 text-[13px] text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
