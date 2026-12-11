import { Moon, Sun } from "lucide-react";
import { useTheme } from "@/lib/hooks";
import { indexToTheme, THEME_LABELS, THEME_ORDER, themeToIndex } from "@/lib/theme";
import { cn } from "@/lib/utils";

/** Three-step theme slider for the sidebar: Light, System, Dark. Changes apply instantly. */
export function ThemeSlider({ className }: { className?: string }) {
  const { theme, setTheme } = useTheme();
  const label = THEME_LABELS[theme];
  return (
    <div className={cn("rounded-lg border bg-card px-3 py-2", className)}>
      <div className="mb-1.5 flex items-center justify-between text-xs">
        <label htmlFor="theme-slider" className="font-medium text-muted-foreground">Theme</label>
        <span aria-hidden className="font-medium">{label}</span>
      </div>
      <div className="flex items-center gap-2 text-muted-foreground">
        <Sun className="size-3.5 shrink-0" aria-hidden />
        <input
          id="theme-slider"
          type="range"
          className="theme-slider min-w-0 flex-1"
          min={0}
          max={THEME_ORDER.length - 1}
          step={1}
          value={themeToIndex(theme)}
          aria-valuetext={label}
          onChange={(event) => setTheme(indexToTheme(Number(event.target.value)))}
        />
        <Moon className="size-3.5 shrink-0" aria-hidden />
      </div>
    </div>
  );
}
