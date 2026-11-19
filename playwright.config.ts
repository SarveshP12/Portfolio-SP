import { defineConfig, devices } from "@playwright/test";

/**
 * Browser tests against the production build.
 *
 *   npm run test:e2e
 *
 * Starts (1) the backend test harness (backend/tests/e2e_server.py: throwaway SQLite database seeded
 * through the real API with a fake GitHub — no network, no credentials) and (2) the production
 * frontend built against it. Screenshots land in e2e/artifacts/screenshots, the HTML report in
 * playwright-report/.
 */
const PORT = 3100;
const BACKEND_PORT = 8765;
const python = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  outputDir: "./e2e/artifacts/test-results",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }], ["json", { outputFile: "e2e/artifacts/results.json" }]],
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    colorScheme: "dark",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "tablet", use: { ...devices["Desktop Chrome"], viewport: { width: 834, height: 1112 }, hasTouch: true } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    {
      command: `${python} -m tests.e2e_server --port ${BACKEND_PORT} --app-url http://localhost:${PORT} --out ../e2e/.state`,
      cwd: "./backend",
      url: `http://127.0.0.1:${BACKEND_PORT}/health`,
      timeout: 120_000,
      reuseExistingServer: false,
      stdout: "pipe",
    },
    {
      command: "node e2e/serve-frontend.mjs",
      url: `http://localhost:${PORT}`,
      timeout: 300_000,
      reuseExistingServer: false,
      env: {
        BACKEND_URL: `http://127.0.0.1:${BACKEND_PORT}`,
        PROXY_SHARED_SECRET: "e2e-proxy-secret", // same as backend/tests/e2e_server.py
        NEXT_DIST_DIR: ".next-e2e",
        E2E_PORT: String(PORT),
      },
    },
  ],
});
