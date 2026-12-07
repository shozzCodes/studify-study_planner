import { describe, expect, it } from "vitest";
import { isCrossOrigin, resolveApiBase } from "./api-base";

describe("resolveApiBase", () => {
  it("defaults to /api when unset or blank", () => {
    for (const raw of [undefined, null, "", "   "]) expect(resolveApiBase(raw)).toBe("/api");
  });

  it("accepts a same-origin path and trims trailing slashes", () => {
    expect(resolveApiBase("/api")).toBe("/api");
    expect(resolveApiBase("/backend/api///")).toBe("/backend/api");
    expect(resolveApiBase("/")).toBe("/api");
  });

  it("accepts full https URLs", () => {
    expect(resolveApiBase("https://api.example.com/api")).toBe("https://api.example.com/api");
    expect(resolveApiBase(" https://api.example.com/api/ ")).toBe("https://api.example.com/api");
  });

  it("allows http only for localhost", () => {
    expect(resolveApiBase("http://localhost:8000/api")).toBe("http://localhost:8000/api");
    expect(resolveApiBase("http://127.0.0.1:8000/api")).toBe("http://127.0.0.1:8000/api");
    expect(() => resolveApiBase("http://api.example.com/api")).toThrow(/https/);
  });

  it("rejects values that are not a path or a URL", () => {
    for (const bad of ["api.example.com/api", "//evil.example.com/api", "ftp://x.example.com", "https://x.example.com/api?a=1", "https://x.example.com/api#top"]) {
      expect(() => resolveApiBase(bad), bad).toThrow();
    }
  });

  it("knows when cookies need credentials: include", () => {
    expect(isCrossOrigin("/api")).toBe(false);
    expect(isCrossOrigin("https://api.example.com/api")).toBe(true);
  });
});
