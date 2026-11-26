import { expect, test } from "@playwright/test";

/**
 * End-to-end smoke of the spec §13 minimum flow, run against the real backend using
 * synthetic seeded data. Requires the backend on :8000 with an active seeded dataset.
 */

const ANALYST = { username: "analyst", password: "AnalystDemo123!" };
const ADMIN = { username: "admin", password: "AdminDemo123!" };

async function signInAs(
  page: import("@playwright/test").Page,
  user: { username: string; password: string },
) {
  await page.goto("/login");
  await page.getByLabel("Username").fill(user.username);
  await page.getByLabel("Password").fill(user.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
}

async function signIn(page: import("@playwright/test").Page) {
  await signInAs(page, ANALYST);
}

test.describe("access control", () => {
  test("unauthenticated visitors are redirected to the login page", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  });

  test("an analyst does not see the admin-only Audit Log nav item", async ({ page }) => {
    await signIn(page);
    await expect(page.getByRole("link", { name: "Audit Log" })).toHaveCount(0);
  });

  test("an analyst cannot see the admin CSV-import control", async ({ page }) => {
    await signIn(page);
    await page.goto("/datasets");
    await expect(page.getByRole("heading", { name: "Dataset" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Import CSV" })).toHaveCount(0);
    await expect(page.locator('input[type="file"]')).toHaveCount(0);
  });

  test("an admin sees the CSV-import control on the Dataset page", async ({ page }) => {
    await signInAs(page, ADMIN);
    await page.goto("/datasets");
    await expect(page.getByRole("heading", { name: "Import CSV" })).toBeVisible();
    await expect(page.locator('input[type="file"]')).toHaveCount(1);
    await expect(page.getByRole("button", { name: "Import CSV" })).toBeDisabled();
  });
});

test.describe("analyst review flow", () => {
  test("flag a transaction, start review, note, resolve, and verify history", async ({ page }) => {
    await signIn(page);

    // 3 + 4. Open the flags list and filter to open flags, then open the first one.
    await page.getByRole("link", { name: "Flags", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Flags" })).toBeVisible();
    await page.getByLabel("Review status").selectOption("OPEN");

    const firstRow = page.locator("table tbody tr").first();
    await expect(firstRow).toBeVisible();
    await firstRow.click();
    await expect(page).toHaveURL(/\/flags\//);
    await expect(page.getByRole("heading", { name: "Review actions" })).toBeVisible();
    // 5. Start the review.
    await page.getByRole("button", { name: "Start review" }).click();
    const startDialog = page.getByRole("dialog", { name: "Start review" });
    await expect(startDialog).toBeVisible();
    await startDialog.getByRole("button", { name: "Confirm" }).click();
    // IN_REVIEW now offers Resolve.
    await expect(page.getByRole("button", { name: "Resolve" })).toBeVisible();

    // 6. Add a note.
    const noteText = "E2E: reviewed the supporting documents.";
    await page.getByRole("button", { name: "Add note" }).click();
    const noteDialog = page.getByRole("dialog", { name: "Add note" });
    await noteDialog.getByLabel("Note / reason").fill(noteText);
    await noteDialog.getByRole("button", { name: "Confirm" }).click();
    await expect(page.getByText(noteText)).toBeVisible();

    // 7. Resolve with an outcome and reason.
    const reason = "E2E: matched a legitimate invoice, no action required.";
    await page.getByRole("button", { name: "Resolve" }).click();
    const resolveDialog = page.getByRole("dialog", { name: "Resolve" });
    await resolveDialog.getByLabel("Outcome").selectOption("EXPLANATION_RECORDED");
    await resolveDialog.getByLabel("Note / reason").fill(reason);
    await resolveDialog.getByRole("button", { name: "Confirm" }).click();

    // Resolved → no transitions remain for an analyst.
    await expect(
      page.getByText("No actions available for this flag in its current state", { exact: false }),
    ).toBeVisible();
    await expect(page.getByText("Explanation recorded").first()).toBeVisible();

    // 8. Verify the state persists across a reload.
    await page.reload();
    await expect(
      page.getByText("No actions available for this flag in its current state", { exact: false }),
    ).toBeVisible();
    await expect(page.getByText(reason)).toBeVisible();

    // 9. Sign out and confirm protected routes are unreachable.
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login$/);
    await page.goto("/flags");
    await expect(page).toHaveURL(/\/login$/);
  });
});
