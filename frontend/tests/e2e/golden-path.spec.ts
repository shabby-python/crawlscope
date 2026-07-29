import path from "path";
import { expect, test } from "@playwright/test";

const SAMPLE_DIR = path.resolve(__dirname, "../../../sample-data");

// CrawlScope has no sign-up/sign-in screen — it auto-authenticates a single
// local user on first load (see src/lib/auth-context.tsx and
// docs/known-limitations.md). Step 1 of the original spec ("user creates an
// account") happens invisibly the first time any page loads, so the test
// starts directly at organization creation.
test.describe.serial("CrawlScope golden path", () => {
  test("1. app opens directly with no sign-up/sign-in step", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/organizations/, { timeout: 15_000 });
  });

  test("2. user creates an organization", async ({ page }) => {
    await page.goto("/organizations");
    await page.getByLabel("Name").fill("E2E Test Org");
    await page.getByRole("button", { name: "Create" }).click();
    await expect(page.getByText("E2E Test Org")).toBeVisible();
    await page.getByText("E2E Test Org").click();
    await expect(page).toHaveURL(/\/organizations\/.+/);
  });

  test("3. user creates a project", async ({ page }) => {
    await page.goto("/organizations");
    await page.getByText("E2E Test Org").click();
    await page.getByLabel("Project name").fill("E2E Shop");
    await page.getByLabel("Website domain").fill("example-shop.test");
    await page.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByText("E2E Shop")).toBeVisible();
  });

  test("4-6. user uploads a .txt log, format is detected, and it's processed", async ({ page }) => {
    await page.goto("/organizations");
    await page.getByText("E2E Test Org").click();
    await page.getByText("E2E Shop").click();
    await page.getByRole("link", { name: "Upload logs" }).click();
    await expect(page).toHaveURL(/\/upload$/);

    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(path.join(SAMPLE_DIR, "apache-combined.txt"));

    // 5. format detection surfaces before processing starts
    await expect(page.getByText(/Detected format:/)).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText(/apache_combined/)).toBeVisible();

    await page.getByRole("button", { name: /Confirm format & start processing/ }).click();

    // 6. processing completes (poll up to 60s for a real 1200-line file)
    await expect(page.getByText(/Completed/)).toBeVisible({ timeout: 60_000 });
  });

  test("7. the dashboard displays real calculated data", async ({ page, context }) => {
    await page.goto("/organizations");
    await page.getByText("E2E Test Org").click();
    await page.getByText("E2E Shop").click();
    await page.getByRole("link", { name: "Dashboard" }).click();
    await expect(page).toHaveURL(/\/dashboard$/);

    await expect(page.getByText("Total requests")).toBeVisible();
    const totalRequestsValue = page.locator("text=Total requests").locator("..").locator(".text-2xl");
    await expect(totalRequestsValue).not.toHaveText("0");
  });

  test("8. the user filters to Googlebot (search-engine category)", async ({ page }) => {
    await page.goto("/organizations");
    await page.getByText("E2E Test Org").click();
    await page.getByText("E2E Shop").click();
    await page.getByRole("link", { name: "Crawlers" }).click();
    await expect(page.getByText("Googlebot Desktop")).toBeVisible();
  });

  test("9. the user opens a URL report", async ({ page }) => {
    await page.goto("/organizations");
    await page.getByText("E2E Test Org").click();
    await page.getByText("E2E Shop").click();
    await page.getByRole("link", { name: "URLs" }).click();
    await expect(page.getByRole("heading", { name: "URLs" })).toBeVisible();
    await expect(page.locator("table")).toBeVisible();
  });

  test("10-11. the user imports a sitemap and sees never-crawled URLs", async ({ page }) => {
    await page.goto("/organizations");
    await page.getByText("E2E Test Org").click();
    await page.getByText("E2E Shop").click();
    await page.getByRole("link", { name: "Sitemaps" }).click();

    const fileInput = page.locator('input[type="file"][accept=".xml"]');
    await fileInput.setInputFiles(path.join(SAMPLE_DIR, "sitemap.xml"));

    await expect(page.getByText("Sitemap URLs never crawled")).toBeVisible({ timeout: 15_000 });
    await expect(page.locator("text=/products/running-shoes/green-size-11")).toBeVisible();
  });

  test("12. the user exports a CSV report", async ({ page }) => {
    await page.goto("/organizations");
    await page.getByText("E2E Test Org").click();
    await page.getByText("E2E Shop").click();
    await page.getByRole("link", { name: "Exports" }).click();

    await page.getByRole("button", { name: "Generate export" }).click();
    await expect(page.getByText("Completed")).toBeVisible({ timeout: 20_000 });

    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download" }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/\.csv$/);
  });
});
