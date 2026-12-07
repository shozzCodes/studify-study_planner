// Fails the Vercel build if the /api rewrite does not point at a real backend.
// Run by vercel.json's buildCommand; also usable by hand: node scripts/check-vercel-config.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export function checkVercelConfig(config) {
  const problems = [];
  const rewrites = config.rewrites ?? [];
  const apiIndex = rewrites.findIndex((r) => r.source.startsWith("/api/"));
  if (apiIndex === -1) {
    problems.push("there is no rewrite for /api/*, so the browser could not reach the backend");
    return problems;
  }
  const destination = rewrites[apiIndex].destination;
  if (/REPLACE/i.test(destination)) {
    problems.push("the /api rewrite still points at the placeholder: set its destination to your backend address");
  } else if (!/^https:\/\/[^/\s]+\/api\/:path\*$/.test(destination)) {
    problems.push(`the /api rewrite destination must look like https://your-backend.example.com/api/:path* (found "${destination}")`);
  }
  const fallbackIndex = rewrites.findIndex((r) => r.destination === "/index.html");
  if (fallbackIndex !== -1 && fallbackIndex < apiIndex) {
    problems.push("the page fallback must come after the /api rewrite, or it would swallow API requests");
  }
  return problems;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const config = JSON.parse(readFileSync(new URL("../vercel.json", import.meta.url), "utf8"));
  const problems = checkVercelConfig(config);
  if (problems.length > 0) {
    console.error("\nvercel.json is not ready to deploy:\n" + problems.map((p) => `  - ${p}`).join("\n") + "\n");
    process.exit(1);
  }
  console.log("vercel.json: /api rewrite looks good.");
}
