import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createThemeSaver, indexToTheme, THEME_LABELS, THEME_ORDER, themeToIndex } from "./theme";
import type { Theme } from "./types";

describe("slider positions", () => {
  it("runs light, system, dark from left to right", () => {
    expect([...THEME_ORDER]).toEqual(["light", "system", "dark"]);
    expect(THEME_ORDER.map(themeToIndex)).toEqual([0, 1, 2]);
  });

  it("round-trips every theme", () => {
    for (const theme of THEME_ORDER) expect(indexToTheme(themeToIndex(theme))).toBe(theme);
  });

  it("falls back to system for positions outside the slider", () => {
    expect(indexToTheme(-1)).toBe("system");
    expect(indexToTheme(3)).toBe("system");
    expect(indexToTheme(Number.NaN)).toBe("system");
  });

  it("has a label for every theme", () => {
    for (const theme of THEME_ORDER) expect(THEME_LABELS[theme].length).toBeGreaterThan(0);
  });
});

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
