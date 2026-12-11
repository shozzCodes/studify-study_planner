import { Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";
import { useTheme } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const DARK_QUERY = "(prefers-color-scheme: dark)";

function subscribeToSystemTheme(onChange: () => void) {
  const media = window.matchMedia(DARK_QUERY);
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}
const systemPrefersDark = () => window.matchMedia(DARK_QUERY).matches;

/** One tiny icon inside the thumb; the inactive one fades out while turning and shrinking. */
const iconClass = (active: boolean, turn: string) =>
  cn("col-start-1 row-start-1 size-2.5 transition-all duration-300 ease-out",
    active ? "rotate-0 scale-100 opacity-100" : `${turn} scale-50 opacity-0`);

/**
 * Compact Light/Dark switch for the sidebar. Only two choices here; "System" stays on the Settings page.
 * A user whose theme is "System" sees whichever mode their device is using now, and the first click sets
 * the opposite one explicitly.
 */
export function ThemeSlider({ className }: { className?: string }) {
  const { theme, setTheme } = useTheme();
  const systemDark = useSyncExternalStore(subscribeToSystemTheme, systemPrefersDark, () => false);
  const isDark = theme === "dark" || (theme === "system" && systemDark);

  return (
    <button
      type="button"
      role="switch"
      aria-checked={isDark}
      onClick={() => setTheme(isDark ? "light" : "dark")}
      className={cn(
        "group flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground",
        className,
      )}
    >
      Dark mode
      <span
        aria-hidden
        className={cn(
          "relative h-5 w-9 shrink-0 rounded-full border transition-colors duration-300",
          isDark ? "border-primary bg-primary" : "border-border bg-muted",
        )}
      >
        <span
          className={cn(
            "absolute left-0.5 top-0.5 grid size-3.5 place-items-center rounded-full bg-white shadow-sm",
            "transition-transform duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)] group-active:scale-90",
            isDark ? "translate-x-4" : "translate-x-0",
          )}
        >
          <Sun className={cn(iconClass(!isDark, "rotate-90"), "text-warning")} />
          <Moon className={cn(iconClass(isDark, "-rotate-90"), "text-primary")} />
        </span>
      </span>
    </button>
  );
}
