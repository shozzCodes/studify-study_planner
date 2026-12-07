import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { checkVercelConfig } from "./check-vercel-config.mjs";

const api = (destination) => ({ source: "/api/:path*", destination });
const spa = { source: "/((?!api/|assets/).*)", destination: "/index.html" };
const config = (...rewrites) => ({ rewrites });
const real = JSON.parse(readFileSync(new URL("../vercel.json", import.meta.url), "utf8"));

describe("checkVercelConfig", () => {
  it("accepts a real https backend", () => {
    expect(checkVercelConfig(config(api("https://studify-api.onrender.com/api/:path*"), spa))).toEqual([]);
  });

  it("refuses the placeholder", () => {
    const problems = checkVercelConfig(config(api("https://REPLACE-WITH-YOUR-BACKEND-HOST/api/:path*"), spa));
    expect(problems).toHaveLength(1);
    expect(problems[0]).toMatch(/placeholder/);
  });

  it("refuses http, a missing /api path, or a trailing mistake", () => {
    for (const bad of ["http://api.example.com/api/:path*", "https://api.example.com/:path*", "https://api.example.com/api/", "api.example.com/api/:path*"]) {
      expect(checkVercelConfig(config(api(bad), spa)), bad).toHaveLength(1);
    }
  });

  it("refuses a config with no /api rewrite or with the fallback first", () => {
    expect(checkVercelConfig(config(spa))[0]).toMatch(/no rewrite for \/api/);
    expect(checkVercelConfig(config(spa, api("https://x.example.com/api/:path*")))[0]).toMatch(/fallback must come after/);
  });
});

describe("the real vercel.json", () => {
  it("has a valid structure (the backend address itself is checked at deploy time)", () => {
    const problems = checkVercelConfig(real).filter((p) => !/placeholder/.test(p));
    expect(problems).toEqual([]);
  });

  it("sends API calls to the backend and every page to the app, but never assets or API calls to the fallback", () => {
    const fallback = new RegExp("^" + real.rewrites.find((r) => r.destination === "/index.html").source + "$");
    for (const page of ["/", "/tasks", "/subjects/12", "/settings"]) expect(fallback.test(page), page).toBe(true);
    for (const other of ["/api/tasks", "/api/auth/me", "/assets/index-abc.js"]) expect(fallback.test(other), other).toBe(false);
    expect(real.rewrites[0].source).toBe("/api/:path*");
  });

  it("sends the security headers the backend sends for pages", () => {
    const headers = Object.fromEntries(real.headers[0].headers.map((h) => [h.key, h.value]));
    expect(headers["X-Content-Type-Options"]).toBe("nosniff");
    expect(headers["X-Frame-Options"]).toBe("DENY");
    expect(headers["Referrer-Policy"]).toBe("same-origin");
    expect(headers["Strict-Transport-Security"]).toMatch(/max-age=\d+/);
    const csp = headers["Content-Security-Policy"];
    for (const directive of ["default-src 'self'", "script-src 'self'", "frame-ancestors 'none'", "base-uri 'none'"]) expect(csp).toContain(directive);
    expect(csp).not.toMatch(/unsafe-eval|script-src[^;]*unsafe-inline/);
  });

  it("caches hashed assets for a year and nothing else", () => {
    const assets = real.headers.find((h) => h.source === "/assets/(.*)");
    expect(assets.headers[0].value).toMatch(/immutable/);
    expect(real.headers).toHaveLength(2);
  });

  it("runs the deploy check before building", () => {
    expect(real.buildCommand).toMatch(/^node scripts\/check-vercel-config\.mjs && npm run build$/);
  });
});
