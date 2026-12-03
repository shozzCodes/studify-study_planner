import type { Category, ColorKey, Priority } from "./types";

export const COLORS: Record<ColorKey, { hex: string; label: string }> = {
  blue: { hex: "#3b82f6", label: "Blue" },
  indigo: { hex: "#6366f1", label: "Indigo" },
  violet: { hex: "#8b5cf6", label: "Violet" },
  pink: { hex: "#ec4899", label: "Pink" },
  rose: { hex: "#f43f5e", label: "Rose" },
  orange: { hex: "#f97316", label: "Orange" },
  amber: { hex: "#eab308", label: "Amber" },
  green: { hex: "#22c55e", label: "Green" },
  teal: { hex: "#14b8a6", label: "Teal" },
  slate: { hex: "#64748b", label: "Slate" },
};

export const colorHex = (key: ColorKey | undefined | null) => COLORS[key ?? "slate"].hex;

export const PRIORITIES: { value: Priority; label: string }[] = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
];

export const CATEGORIES: { value: Category; label: string }[] = [
  { value: "homework", label: "Homework" },
  { value: "assignment", label: "Assignment" },
  { value: "project", label: "Project" },
  { value: "exam", label: "Exam prep" },
  { value: "reading", label: "Reading" },
  { value: "revision", label: "Revision" },
  { value: "other", label: "Other" },
];

export const categoryLabel = (value: Category) =>
  CATEGORIES.find((c) => c.value === value)?.label ?? value;

export const DURATION_PRESETS = [15, 25, 30, 45, 60, 90, 120];
