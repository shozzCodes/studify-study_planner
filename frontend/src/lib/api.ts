export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

import { DEFAULT_API_BASE, isCrossOrigin, resolveApiBase } from "./api-base";

function configuredBase(): string {
  try {
    return resolveApiBase(import.meta.env.VITE_API_BASE_URL);
  } catch (error) {
    // A mistake in the setting should be loud in the console, but must not blank the app.
    console.error(error instanceof Error ? error.message : error);
    return DEFAULT_API_BASE;
  }
}

export const API_BASE = configuredBase();

/** Full address of an API path, for places that need a URL (such as a download link). */
export const apiUrl = (path: string) => `${API_BASE}${path}`;

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), {
      method,
      credentials: isCrossOrigin(API_BASE) ? "include" : "same-origin",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network", "Cannot reach the server. Check your connection and try again.");
  }
  if (response.status === 204) return undefined as T;
  let data: { error?: { code?: string; message?: string; fields?: Record<string, string> } } | null = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const error = data?.error;
    throw new ApiError(response.status, error?.code ?? "error", error?.message ?? `Request failed (${response.status})`, error?.fields ?? {});
  }
  return data as T;
}

export function query(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: (path: string) => request<void>("DELETE", path),
};
