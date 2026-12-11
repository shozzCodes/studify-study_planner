import type { Theme } from "./types";

export const resolveTheme = (theme: Theme): "light" | "dark" =>
  theme === "system" ? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light") : theme;

export function applyTheme(theme: Theme) {
  document.documentElement.classList.toggle("dark", resolveTheme(theme) === "dark");
  try {
    localStorage.setItem("theme", theme);
  } catch {
    /* storage can be unavailable; the theme still applies for this visit */
  }
}

export function storedTheme(): Theme {
  try {
    const value = localStorage.getItem("theme");
    if (value === "light" || value === "dark" || value === "system") return value;
  } catch {
    /* ignore */
  }
  return "light";
}

/** Left-to-right order on the sidebar slider: position 0, 1, 2. */
export const THEME_ORDER: readonly Theme[] = ["light", "system", "dark"];

export const THEME_LABELS: Record<Theme, string> = { light: "Light", system: "System", dark: "Dark" };

export const themeToIndex = (theme: Theme): number => THEME_ORDER.indexOf(theme);

/** Slider position -> theme. Anything out of range (or not a number) falls back to "system". */
export function indexToTheme(index: number): Theme {
  return THEME_ORDER[index] ?? "system";
}

export interface ThemeSaverOptions {
  /** Wait this long after the last change before saving, so a drag across the slider sends one request. */
  delayMs: number;
  /** The theme currently shown, or undefined when nobody is signed in. */
  read: () => Theme | undefined;
  /** Show a theme at once (the UI follows this value). */
  write: (theme: Theme) => void;
  /** Save a theme on the server. */
  persist: (theme: Theme) => Promise<void>;
  /** Called after a failed save, once the previous theme has been put back. */
  onFail: (error: unknown) => void;
}

/**
 * Optimistic, debounced theme changes: the new theme shows immediately, the save is sent once the
 * changes stop, and a failed save puts back the theme that was last known to be saved.
 */
export function createThemeSaver({ delayMs, read, write, persist, onFail }: ThemeSaverOptions) {
  let fallback: Theme | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;

  return function change(next: Theme): void {
    const current = read();
    if (current === undefined || current === next) return;
    if (fallback === null) fallback = current;
    write(next);
    clearTimeout(timer);

    if (next === fallback) {       // changed back to what the server already has: nothing to save
      fallback = null;
      return;
    }
    timer = setTimeout(async () => {
      const restore = fallback ?? current;
      fallback = null;
      try {
        await persist(next);
      } catch (error) {
        if (read() === next) write(restore);   // skip if the user has already moved on to another theme
        onFail(error);
      }
    }, delayMs);
  };
}
