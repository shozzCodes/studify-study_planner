#!/usr/bin/env python3
"""
Adds the small Light/Dark theme switch to the Studify sidebar.

Run from the REPOSITORY ROOT (the folder that contains `frontend/`):

    python apply_theme_switch.py --check     # dry run: shows what would change, writes nothing
    python apply_theme_switch.py             # applies it

Safe to run more than once. It also upgrades the earlier 3-position slider if that is what you have.
It tolerates Windows (CRLF) line endings and does not touch the coordination/ notes.
"""
import re
import sys
from pathlib import Path


# ---------- file contents this script writes ----------
SLIDER = r'''import { Moon, Sun } from "lucide-react";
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
'''

TEST = r'''import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createThemeSaver } from "./theme";
import type { Theme } from "./types";

describe("createThemeSaver", () => {
  let shown: Theme | undefined;
  let persist: ReturnType<typeof vi.fn<(theme: Theme) => Promise<void>>>;
  let onFail: ReturnType<typeof vi.fn<(error: unknown) => void>>;
  let change: (theme: Theme) => void;

  beforeEach(() => {
    vi.useFakeTimers();
    shown = "light";
    persist = vi.fn(async () => {});
    onFail = vi.fn();
    change = createThemeSaver({ delayMs: 400, read: () => shown, write: (t) => { shown = t; }, persist, onFail });
  });
  afterEach(() => vi.useRealTimers());

  it("shows the new theme at once and saves it after the delay", async () => {
    change("dark");
    expect(shown).toBe("dark");
    expect(persist).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(400);
    expect(persist).toHaveBeenCalledOnce();
    expect(persist).toHaveBeenCalledWith("dark");
  });

  it("sends one save for a quick drag across the slider", async () => {
    change("system");
    await vi.advanceTimersByTimeAsync(100);
    change("dark");
    await vi.advanceTimersByTimeAsync(400);
    expect(persist).toHaveBeenCalledOnce();
    expect(persist).toHaveBeenCalledWith("dark");
  });

  it("sends nothing when the slider ends back where it started", async () => {
    change("dark");
    change("light");
    await vi.advanceTimersByTimeAsync(1000);
    expect(shown).toBe("light");
    expect(persist).not.toHaveBeenCalled();
  });

  it("ignores a change to the theme already shown", async () => {
    change("light");
    await vi.advanceTimersByTimeAsync(1000);
    expect(persist).not.toHaveBeenCalled();
  });

  it("ignores changes when nobody is signed in", async () => {
    shown = undefined;
    change("dark");
    await vi.advanceTimersByTimeAsync(1000);
    expect(shown).toBeUndefined();
    expect(persist).not.toHaveBeenCalled();
  });

  it("puts back the saved theme when the save fails, and reports it", async () => {
    const boom = new Error("Network down");
    persist.mockRejectedValueOnce(boom);
    change("system");
    change("dark");
    await vi.advanceTimersByTimeAsync(400);
    expect(shown).toBe("light");
    expect(onFail).toHaveBeenCalledWith(boom);
  });

  it("does not undo a newer choice when an older save fails", async () => {
    let fail: (e: Error) => void = () => {};
    persist.mockImplementationOnce(() => new Promise<void>((_, reject) => { fail = reject; }));
    change("dark");
    await vi.advanceTimersByTimeAsync(400);        // the save for "dark" is now in flight
    change("system");                               // the user moves on
    fail(new Error("late failure"));
    await vi.advanceTimersByTimeAsync(0);
    expect(shown).toBe("system");
    expect(onFail).toHaveBeenCalledOnce();
  });

  it("starts a fresh round after a save has finished", async () => {
    change("dark");
    await vi.advanceTimersByTimeAsync(400);
    change("light");
    await vi.advanceTimersByTimeAsync(400);
    expect(persist.mock.calls.map(([t]) => t)).toEqual(["dark", "light"]);
  });
});
'''

SAVER = r'''export interface ThemeSaverOptions {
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
'''

HBLOCK = r'''/* ---------- theme (sidebar slider) ---------- */

const THEME_SAVE_DELAY_MS = 400;
const themeSavers = new WeakMap<QueryClient, (theme: Theme) => void>();

/** One saver per query client, kept outside React so a pending save still goes out if the sidebar unmounts. */
function themeSaverFor(client: QueryClient) {
  let saver = themeSavers.get(client);
  if (!saver) {
    const setThemeInCache = (theme: Theme) =>
      client.setQueryData<User | null>(["me"], (user) => (user ? { ...user, settings: { ...user.settings, theme } } : user));
    saver = createThemeSaver({
      delayMs: THEME_SAVE_DELAY_MS,
      read: () => client.getQueryData<User | null>(["me"])?.settings.theme,
      write: setThemeInCache,
      persist: async (theme) => { await api.patch<User>("/settings", { theme }); },
      onFail: (error) => {
        if (error instanceof ApiError && error.status === 401) client.setQueryData(["me"], null);
        else toast.error(error instanceof Error ? error.message : "Could not save the theme. Please try again.");
      },
    });
    themeSavers.set(client, saver);
  }
  return saver;
}

/** The signed-in user's theme and a setter that applies instantly and saves in the background. */
export function useTheme(): { theme: Theme; setTheme: (theme: Theme) => void } {
  const client = useQueryClient();
  const theme = useMe().data?.settings.theme ?? storedTheme();
  return { theme, setTheme: themeSaverFor(client) };
}
'''

CHECK = "--check" in sys.argv
problems = []
changed = []


def read(path: Path):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    return raw.replace("\r\n", "\n"), crlf


def write(path: Path, text: str, crlf: bool, what: str):
    changed.append(f"{path}  ({what})")
    if CHECK:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    out = text.replace("\n", "\r\n") if crlf else text
    path.write_bytes(out.encode("utf-8"))


def fail(path, msg):
    problems.append(f"{path}: {msg}")


def main():
    root = Path.cwd()
    src = root / "frontend" / "src"
    if not src.is_dir():
        sys.exit("Run this from the repository root (the folder that contains frontend/). Nothing changed.")

    # ---- 1. new component (always the latest version)
    p = src / "components" / "theme-slider.tsx"
    old_crlf = read(p)[1] if p.exists() else False
    cur = read(p)[0] if p.exists() else None
    if cur != SLIDER:
        write(p, SLIDER, old_crlf, "new Light/Dark switch component")

    # ---- 2. unit tests for the saver
    p = src / "lib" / "theme.test.ts"
    cur, crlf = read(p) if p.exists() else (None, False)
    if cur != TEST:
        write(p, TEST, crlf, "unit tests")

    # ---- 3. lib/theme.ts: drop the old 3-position helpers, make sure the saver exists
    p = src / "lib" / "theme.ts"
    if not p.exists():
        fail(p, "file not found")
    else:
        text, crlf = read(p)
        new = text
        a = new.find("/** Left-to-right order on the sidebar slider")
        if a != -1:
            b = new.find("export interface ThemeSaverOptions", a)
            new = new[:a] + new[b:] if b != -1 else new[:a].rstrip("\n") + "\n"
        if "createThemeSaver" not in new:
            new = new.rstrip("\n") + "\n\n" + SAVER
        if new != text:
            write(p, new, crlf, "saver added / old slider helpers removed")

    # ---- 4. lib/hooks.ts: useTheme()
    p = src / "lib" / "hooks.ts"
    if not p.exists():
        fail(p, "file not found")
    else:
        text, crlf = read(p)
        new = text
        if "export function useTheme" not in new:
            old_imp = 'import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";'
            if old_imp in new:
                new = new.replace(old_imp, 'import { keepPreviousData, useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";', 1)
                extra = ['import { toast } from "sonner";', 'import { createThemeSaver, storedTheme } from "./theme";']
                anchor = 'import { useEffect, useState } from "react";'
                if anchor in new:
                    new = new.replace(anchor, anchor + "\n" + extra[0], 1)
                else:
                    new = extra[0] + "\n" + new
                anchor = 'import { todayISO } from "./dates";'
                if anchor in new:
                    new = new.replace(anchor, anchor + "\n" + extra[1], 1)
                else:
                    new = extra[1] + "\n" + new
                m = re.search(r"(Task, TaskFilters,) (User, UserSettings,)", new)
                if m:
                    new = new.replace(m.group(0), m.group(1) + " Theme, " + m.group(2), 1)
                else:
                    new = 'import type { Theme } from "./types";\n' + new
            else:  # imports look different: add separate import lines at the top (still valid)
                new = ('import { type QueryClient } from "@tanstack/react-query";\n'
                       'import { toast } from "sonner";\n'
                       'import { createThemeSaver, storedTheme } from "./theme";\n'
                       'import type { Theme } from "./types";\n') + new
            new = new.rstrip("\n") + "\n\n" + HBLOCK
        if new != text:
            write(p, new, crlf, "useTheme() hook")

    # ---- 5. sidebar: import + placement
    p = src / "components" / "app-shell.tsx"
    if not p.exists():
        fail(p, "file not found")
    else:
        text, crlf = read(p)
        new = text
        if "ThemeSlider" not in new:
            imp = 'import { ThemeSlider } from "@/components/theme-slider";'
            anchor = 'import { NewMenu } from "@/components/new-menu";'
            new = new.replace(anchor, anchor + "\n" + imp, 1) if anchor in new else imp + "\n" + new
        if "<ThemeSlider" not in new:
            pat = re.compile(r'(\n([ \t]*)</nav>\n)(?=[ \t]*<div className="flex items-center gap-2\.5 rounded-lg border bg-card p-2">)')
            m = pat.search(new)
            if m:
                new = new[:m.end(1)] + m.group(2) + "<ThemeSlider />\n" + new[m.end(1):]
            else:
                fail(p, 'could not find the place after </nav> and before the user card. Add <ThemeSlider /> there by hand.')
        if new != text:
            write(p, new, crlf, "slider placed in the sidebar")

    # ---- 6. index.css: remove the old range-input styles if the first version was applied
    p = src / "index.css"
    if p.exists():
        text, crlf = read(p)
        a = text.find("/* Sidebar theme slider: a native range input")
        if a != -1:
            b = text.find("@media (prefers-reduced-motion", a)
            if b == -1:
                fail(p, "old slider styles found but could not be removed automatically; delete the `.theme-slider` block by hand")
            else:
                write(p, text[:a] + text[b:], crlf, "old slider styles removed")

    # ---- 7. e2e runners (optional steps; skipped quietly if they are not there)
    for rel in ("e2e/run_e2e.py", "frontend/e2e/run_e2e.py"):
        p = root / rel
        if not p.exists():
            continue
        text, crlf = read(p)
        if "sidebar dark-mode switch" in text:
            continue
        lines = text.split("\n")
        start = next((i for i, l in enumerate(lines) if "# ---- sidebar theme slider" in l), None)
        if start is not None:
            end = next((i for i, l in enumerate(lines) if "sidebar slider: keyboard works" in l), None)
            if end is None:
                fail(p, "old slider test steps found but not replaced; edit by hand")
                continue
            if end + 1 < len(lines) and lines[end + 1].strip() == "page.wait_for_timeout(900)":
                end += 1
            lines[start:end + 1] = E2E.rstrip("\n").split("\n")
        else:
            at = next((i for i, l in enumerate(lines) if "22-dashboard-dark.png" in l), None)
            if at is None:
                problems.append(f"{p}: skipped (optional): could not find where to put the test steps")
                continue
            lines[at + 1:at + 1] = E2E.rstrip("\n").split("\n")
        write(p, "\n".join(lines), crlf, "browser test steps")

    print("DRY RUN, nothing written.\n" if CHECK else "")
    print("Changed:" if changed else "Nothing to change: it is already up to date.")
    for c in changed:
        print("  -", c)
    if problems:
        print("\nNeeds attention:")
        for q in problems:
            print("  !", q)
        sys.exit(1)
    if changed and not CHECK:
        print("\nDone. Next: cd frontend && npm run typecheck && npm test, then restart `npm run dev`.")


E2E = '''        # ---- sidebar dark-mode switch (Light/Dark only): instant, keyboard friendly, saved after a short pause
        toggle = page.get_by_role("switch", name="Dark mode")
        expect(toggle).to_have_attribute("aria-checked", "true")
        toggle.click()
        expect(page.locator("html")).not_to_have_class(re.compile("dark"))
        expect(toggle).to_have_attribute("aria-checked", "false"); step("sidebar switch: Light applies instantly")
        toggle.click()
        expect(page.locator("html")).to_have_class(re.compile("dark")); step("sidebar switch: Dark applies instantly")
        page.wait_for_timeout(900)          # the save is sent once the switch stops moving
        page.reload(); page.wait_for_load_state("networkidle")
        expect(page.get_by_role("switch", name="Dark mode")).to_have_attribute("aria-checked", "true"); step("sidebar switch: choice persists after reload")
        page.get_by_role("switch", name="Dark mode").focus(); page.keyboard.press("Space")
        expect(page.locator("html")).not_to_have_class(re.compile("dark")); step("sidebar switch: keyboard works")
        page.wait_for_timeout(900)
'''

if __name__ == "__main__":
    main()
