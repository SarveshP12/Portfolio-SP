// Waits for the seeded e2e backend, builds the production frontend against it (into .next-e2e),
// then serves it. Used by playwright.config.ts; not part of the application.
import { spawn } from "node:child_process";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8765";
const port = process.env.E2E_PORT ?? "3100";

async function waitFor(url, ms) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`timed out waiting for ${url}`);
}

function run(args) {
  return new Promise((resolve, reject) => {
    const child = spawn("npx", args, { stdio: "inherit", shell: true, env: process.env });
    child.on("exit", (code) => (code === 0 ? resolve() : reject(new Error(`npx ${args.join(" ")} exited ${code}`))));
  });
}

await waitFor(`${backend}/health`, 120_000);
if (!process.env.E2E_SKIP_BUILD) await run(["next", "build"]);
await run(["next", "start", "-p", port]);
