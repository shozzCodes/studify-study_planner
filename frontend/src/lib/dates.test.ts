import { describe, expect, it } from "vitest";
import {
  addDaysISO, dueBucket, endTime, formatDue, formatMinutes, formatTime, greeting, monthGrid,
  toHours, toISO, weekDays, weekdayLabels,
} from "./dates";

describe("dates", () => {
  it("shifts ISO dates across month and year ends", () => {
    expect(addDaysISO("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDaysISO("2026-03-01", -1)).toBe("2026-02-28");
  });

  it("labels due dates relative to today", () => {
    expect(formatDue("2026-12-02", "2026-12-02")).toBe("Today");
    expect(formatDue("2026-12-03", "2026-12-02")).toBe("Tomorrow");
    expect(formatDue("2026-12-01", "2026-12-02")).toBe("Yesterday");
    expect(formatDue("2026-12-09", "2026-12-02")).toBe("Wed, Dec 9");
    expect(formatDue("2027-01-09", "2026-12-02")).toBe("Jan 9, 2027");
  });

  it("buckets due dates", () => {
    const today = "2026-12-02";
    expect(dueBucket(null, today)).toBe("No due date");
    expect(dueBucket("2026-12-01", today)).toBe("Overdue");
    expect(dueBucket("2026-12-02", today)).toBe("Today");
    expect(dueBucket("2026-12-03", today)).toBe("Tomorrow");
    expect(dueBucket("2026-12-09", today)).toBe("Next 7 days");
    expect(dueBucket("2026-12-10", today)).toBe("Later");
  });

  it("formats minutes", () => {
    expect([0, 45, 60, 90, 125].map(formatMinutes)).toEqual(["0m", "45m", "1h", "1h 30m", "2h 5m"]);
    expect(toHours(90)).toBe(1.5);
  });

  it("formats times and end times", () => {
    expect(formatTime("09:05")).toBe("9:05 AM");
    expect(formatTime("14:30")).toBe("2:30 PM");
    expect(endTime("09:30", 45)).toBe("10:15");
    expect(endTime("23:30", 60)).toBe("00:30");
  });

  it("greets by the hour", () => {
    expect([2, 9, 14, 20].map(greeting)).toEqual(["Working late", "Good morning", "Good afternoon", "Good evening"]);
  });

  it("builds weeks that start on the chosen day", () => {
    const wednesday = new Date(2026, 11, 2);
    expect(weekDays(wednesday, "monday").map(toISO)[0]).toBe("2026-11-30");
    expect(weekDays(wednesday, "sunday").map(toISO)[0]).toBe("2026-11-29");
    expect(weekDays(wednesday, "monday")).toHaveLength(7);
    expect(weekdayLabels("monday")[0]).toBe("Mon");
    expect(weekdayLabels("sunday")[0]).toBe("Sun");
  });

  it("builds whole-week month grids", () => {
    const december = monthGrid(new Date(2026, 11, 15), "monday");
    expect(december).toHaveLength(35);
    expect(toISO(december[0])).toBe("2026-11-30");
    expect(toISO(december[34])).toBe("2027-01-03");
    const february = monthGrid(new Date(2027, 1, 10), "monday");   // 1 Feb 2027 is a Monday
    expect(february).toHaveLength(28);
    expect(monthGrid(new Date(2026, 7, 10), "monday")).toHaveLength(42);
  });
});
