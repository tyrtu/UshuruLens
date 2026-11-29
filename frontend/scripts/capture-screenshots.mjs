/**
 * Capture documentation screenshots from a running, seeded instance.
 *
 * Usage (backend on :8000 with a seeded dataset, and the Vite dev server on :5173):
 *   node scripts/capture-screenshots.mjs
 *
 * Writes PNGs to ../docs/images/{laptop,phone}/. Every laptop shot is the same
 * 1440x900 viewport and every phone shot is the same 390x844 viewport (at 2x, so
 * 780x1688 pixels), which keeps the README grids tidy. Synthetic data only — safe
 * to commit.
 */
import { chromium } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const OUT = resolve(here, "../../docs/images");
const BASE = process.env.E2E_BASE_URL ?? "http://localhost:5173";
const ADMIN = { username: "admin", password: "AdminDemo123!" };

/** Same viewport for every laptop screenshot. */
const LAPTOP = { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 };
/** Same viewport for every phone screenshot (2x -> 780x1688 px). */
const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 };

const LAPTOP_PAGES = [
  ["dashboard", "/"],
  ["businesses", "/businesses"],
  ["transactions", "/transactions"],
  ["flags", "/flags"],
  ["review-queue", "/review-queue"],
  ["data-quality", "/data-quality"],
  ["reports", "/reports"],
  ["audit-log", "/audit-log"],
];

const PHONE_PAGES = [
  ["dashboard", "/"],
  ["flags", "/flags"],
  ["review-queue", "/review-queue"],
];

async function capture(browser, { label, device, pages }) {
  const outDir = resolve(OUT, label);
  await mkdir(outDir, { recursive: true });
  const context = await browser.newContext(device);
  const page = await context.newPage();

  // Login screen (logged out).
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Username").waitFor();
  await page.screenshot({ path: resolve(outDir, "login.png") });
  console.log(`captured ${label}/login.png`);

  // Sign in as admin so every screen (including Audit Log) is reachable.
  await page.getByLabel("Username").fill(ADMIN.username);
  await page.getByLabel("Password").fill(ADMIN.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("heading", { name: "Dashboard" }).waitFor();

  for (const [name, path] of pages) {
    await page.goto(`${BASE}${path}`);
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(500); // let charts settle
    await page.screenshot({ path: resolve(outDir, `${name}.png`) });
    console.log(`captured ${label}/${name}.png`);
  }

  // Flag detail: open the first flag from the list.
  await page.goto(`${BASE}/flags`);
  const firstRow = page.locator("table tbody tr").first();
  await firstRow.waitFor();
  await firstRow.click();
  await page.getByRole("heading", { name: "Review actions" }).waitFor();
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(outDir, "flag-detail.png") });
  console.log(`captured ${label}/flag-detail.png`);

  await context.close();
}

async function main() {
  // Use the full Chromium build (not the headless shell) so the script runs against the
  // browsers cached under `.cache/ms-playwright` in restricted environments (see docs/TESTING.md).
  const browser = await chromium.launch({ channel: "chromium" });
  await capture(browser, { label: "laptop", device: LAPTOP, pages: LAPTOP_PAGES });
  await capture(browser, { label: "phone", device: PHONE, pages: PHONE_PAGES });
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
