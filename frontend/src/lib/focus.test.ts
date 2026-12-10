import { describe, expect, it } from "vitest";
import {
  begin, elapsedMs, formatClock, isOvertime, loggedMinutes, parseStored, pause, progress,
  remainingMs, resume, serialize, statusOf, type FocusState,
} from "./focus";

const MIN = 60_000;
const T0 = 1_700_000_000_000;

const fresh = (overrides: Partial<FocusState> = {}): FocusState => ({
  ...begin({
    userId: 7, label: "Chapter 4", objective: "Chapter 4", subjectId: 3,
    subject: { name: "Physics", color: "blue" }, targetMinutes: 25, startedDay: "2026-12-09",
    startedTime: "14:30",
  }, T0),
  ...overrides,
});

describe("elapsed time", () => {
  it("counts from the moment it starts", () => {
    expect(elapsedMs(fresh(), T0 + 90_000)).toBe(90_000);
  });

  it("stops counting while paused and carries on after resume", () => {
    let s = fresh();
    s = pause(s, T0 + 10 * MIN);
    expect(statusOf(s)).toBe("paused");
    expect(elapsedMs(s, T0 + 60 * MIN)).toBe(10 * MIN);     // an hour later, still 10 minutes
    s = resume(s, T0 + 60 * MIN);
    expect(statusOf(s)).toBe("running");
    expect(elapsedMs(s, T0 + 65 * MIN)).toBe(15 * MIN);
  });

  it("ignores a repeated pause or resume", () => {
    const paused = pause(fresh(), T0 + MIN);
    expect(pause(paused, T0 + 5 * MIN)).toBe(paused);
    const running = fresh();
    expect(resume(running, T0 + 5 * MIN)).toBe(running);
  });

  it("never goes negative if the clock moves backwards", () => {
    expect(elapsedMs(fresh(), T0 - 5000)).toBe(0);
  });
});

describe("countdown and overtime", () => {
  it("counts down towards the target", () => {
    expect(remainingMs(fresh(), T0 + 5 * MIN)).toBe(20 * MIN);
    expect(isOvertime(fresh(), T0 + 5 * MIN)).toBe(false);
  });

  it("is exactly zero, not overtime, at the target", () => {
    expect(remainingMs(fresh(), T0 + 25 * MIN)).toBe(0);
    expect(isOvertime(fresh(), T0 + 25 * MIN)).toBe(false);
  });

  it("goes negative after the target", () => {
    expect(remainingMs(fresh(), T0 + 27 * MIN)).toBe(-2 * MIN);
    expect(isOvertime(fresh(), T0 + 27 * MIN)).toBe(true);
  });

  it("caps ring progress at 1", () => {
    expect(progress(fresh(), T0)).toBe(0);
    expect(progress(fresh(), T0 + 12.5 * MIN)).toBeCloseTo(0.5);
    expect(progress(fresh(), T0 + 90 * MIN)).toBe(1);
  });
});

describe("loggedMinutes", () => {
  it("rounds to the nearest minute", () => {
    expect(loggedMinutes(25 * MIN)).toBe(25);
    expect(loggedMinutes(25 * MIN + 29_000)).toBe(25);
    expect(loggedMinutes(25 * MIN + 31_000)).toBe(26);
  });

  it("refuses work the API would reject (under 5 minutes)", () => {
    expect(loggedMinutes(0)).toBeNull();
    expect(loggedMinutes(4 * MIN + 29_000)).toBeNull();
    expect(loggedMinutes(4 * MIN + 31_000)).toBe(5);
    expect(loggedMinutes(5 * MIN)).toBe(5);
  });

  it("caps at the 480 minute API limit", () => {
    expect(loggedMinutes(480 * MIN)).toBe(480);
    expect(loggedMinutes(700 * MIN)).toBe(480);
  });
});

describe("formatClock", () => {
  it("formats minutes and seconds", () => {
    expect(formatClock(25 * MIN)).toBe("25:00");
    expect(formatClock(65_000)).toBe("01:05");
  });

  it("adds hours only when needed", () => {
    expect(formatClock(59 * MIN + 59_000)).toBe("59:59");
    expect(formatClock(3_600_000)).toBe("1:00:00");
    expect(formatClock(3_725_000)).toBe("1:02:05");
  });

  it("rounds a partial second up so a countdown never shows 00:00 early", () => {
    expect(formatClock(400)).toBe("00:01");
    expect(formatClock(0)).toBe("00:00");
  });

  it("shows the absolute value (callers add the overtime sign)", () => {
    expect(formatClock(-90_000)).toBe("01:30");
  });
});

describe("persistence", () => {
  it("round-trips a running timer", () => {
    const s = fresh();
    expect(parseStored(serialize(s), 7)).toEqual(s);
  });

  it("round-trips a paused timer with no subject", () => {
    const s = pause(fresh({ subject: null, subjectId: null, objective: "" }), T0 + 3 * MIN);
    expect(parseStored(serialize(s), 7)).toEqual(s);
  });

  it("drops a timer saved before sessions were created on finish (old format)", () => {
    const old = { userId: 7, sessionId: 12, ephemeral: false, label: "Old", subject: null, targetMinutes: 25,
      startedDay: "2026-12-09", bankedMs: 0, runningSince: T0 };
    expect(parseStored(JSON.stringify(old), 7)).toBeNull();
  });

  it("starts a run whose id is its start time", () => {
    expect(fresh().runId).toBe(T0);
  });

  it("rejects a timer saved by a different user", () => {
    expect(parseStored(serialize(fresh()), 8)).toBeNull();
  });

  it("rejects missing, empty, and malformed input without throwing", () => {
    expect(parseStored(null, 7)).toBeNull();
    expect(parseStored("", 7)).toBeNull();
    expect(parseStored("{not json", 7)).toBeNull();
    expect(parseStored("null", 7)).toBeNull();
    expect(parseStored("42", 7)).toBeNull();
    expect(parseStored("[]", 7)).toBeNull();
  });

  it("rejects entries with wrong or out-of-range fields", () => {
    const base = JSON.parse(serialize(fresh())) as Record<string, unknown>;
    const bad = (patch: Record<string, unknown>) => parseStored(JSON.stringify({ ...base, ...patch }), 7);
    expect(bad({ runId: "12" })).toBeNull();
    expect(bad({ runId: 1.5 })).toBeNull();
    expect(bad({ subjectId: "3" })).toBeNull();
    expect(bad({ objective: 5 })).toBeNull();
    expect(bad({ startedTime: "9:05" })).toBeNull();
    expect(bad({ startedTime: "24:00" })).toBeNull();
    expect(bad({ targetMinutes: 2 })).toBeNull();
    expect(bad({ targetMinutes: 9999 })).toBeNull();
    expect(bad({ bankedMs: -1 })).toBeNull();
    expect(bad({ bankedMs: "0" })).toBeNull();
    expect(bad({ runningSince: "now" })).toBeNull();
    expect(bad({ startedDay: "yesterday" })).toBeNull();
    expect(bad({ subject: { name: 5, color: "blue" } })).toBeNull();
    expect(bad({ label: undefined })).toBeNull();
  });
});
