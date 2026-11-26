import { defineConfig, devices } from "@playwright/test";

/**
 * Playwright configuration for the UshuruLens end-to-end flow.
 *
 * The backend must be running and seeded before this suite (see docs/RUNBOOK.md):
 *   cd backend && python -m uvicorn app.main:app --port 8000
 * The Vite dev server is started automatically below and proxies /api to :8000.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://localhost:5173",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
