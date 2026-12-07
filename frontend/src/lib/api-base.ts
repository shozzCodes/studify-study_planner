/** Where the browser sends API requests.
 *
 * Default "/api": the same address as the page. This is what local development (Vite proxy) and
 * a Vercel rewrite use, and it keeps cookies first-party, so no CORS is needed.
 * Set VITE_API_BASE_URL only to call a backend on another address directly, for example
 * "https://api.example.com/api". That also requires CORS_ALLOWED_ORIGINS on the backend.
 *
 * VITE_ variables are baked into the public JavaScript bundle: never put secrets in them. */
export const DEFAULT_API_BASE = "/api";

export function resolveApiBase(raw: string | undefined | null): string {
  const value = (raw ?? "").trim();
  if (value === "") return DEFAULT_API_BASE;
  if (value.startsWith("/") && !value.startsWith("//")) {
    return value.replace(/\/+$/, "") || DEFAULT_API_BASE;     // "/" alone means "use the default"
  }
  const trimmed = value.replace(/\/+$/, "");
  let url: URL;
  try {
    url = new URL(trimmed);
  } catch {
    throw new Error(`VITE_API_BASE_URL must be a path like "/api" or a full URL like "https://api.example.com/api".`);
  }
  if (url.protocol !== "https:" && !(url.protocol === "http:" && ["localhost", "127.0.0.1"].includes(url.hostname))) {
    throw new Error("VITE_API_BASE_URL must use https (http is only allowed for localhost).");
  }
  if (url.search || url.hash) throw new Error("VITE_API_BASE_URL must not contain a query string or fragment.");
  return trimmed;
}

/** A full URL (another origin) means cookies must be sent explicitly with each request. */
export const isCrossOrigin = (base: string) => /^https?:\/\//.test(base);
