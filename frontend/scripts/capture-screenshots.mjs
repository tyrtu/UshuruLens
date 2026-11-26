/**
 * Capture documentation screenshots from a running, seeded instance.
 *
 * Usage (backend on :8000 with a seeded dataset, and the Vite dev server on :5173):
 *   node scripts/capture-screenshots.mjs
 *
 * Writes PNGs to ../docs/images/. Synthetic data only — safe to commit.
 */
import { chromium } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const OUT = resolve(here, "../../docs/images");
const BASE = process.env.E2E_BASE_URL ?? "http://localhost:5173";
const ADMIN = { username: "admin", password: "AdminDemo123!" };

const PAGES = [
  ["dashboard", "/"],
  ["transactions", "/transactions"],
  ["flags", "/flags"],
  ["review-queue", "/review-queue"],
  ["data-quality", "/data-quality"],
  ["reports", "/reports"],
  ["audit-log", "/audit-log"],
];

async function main() {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  // Login page (logged out).
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Username").waitFor();
  await page.screenshot({ path: resolve(OUT, "login.png") });

  // Sign in as admin so every screen (including Audit Log) is reachable.
  await page.getByLabel("Username").fill(ADMIN.username);
  await page.getByLabel("Password").fill(ADMIN.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("heading", { name: "Dashboard" }).waitFor();

  for (const [name, path] of PAGES) {
    await page.goto(`${BASE}${path}`);
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(500); // let charts settle
    await page.screenshot({ path: resolve(OUT, `${name}.png`) });
    console.log(`captured ${name}.png`);
  }

  // Flag detail: open the first flag from the list.
  await page.goto(`${BASE}/flags`);
  const firstRow = page.locator("table tbody tr").first();
  await firstRow.waitFor();
  await firstRow.click();
  await page.getByRole("heading", { name: "Review actions" }).waitFor();
  await page.waitForLoadState("networkidle");
  await page.screenshot({ path: resolve(OUT, "flag-detail.png"), fullPage: true });
  console.log("captured flag-detail.png");

  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
