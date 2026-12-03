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
