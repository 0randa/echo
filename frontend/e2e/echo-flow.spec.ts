import { test, expect } from "@playwright/test";

test.describe("Echo — Full UX Flow", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/");
    await page.evaluate(() => localStorage.clear());
    await page.reload();
  });

  test("renders onboarding on first visit", async ({ page }) => {
    await expect(page.getByText("You're not alone")).toBeVisible();
    await expect(page.getByText("Echo finds others who have felt exactly")).toBeVisible();
  });

  test("can navigate through onboarding steps", async ({ page }) => {
    await expect(page.getByText("You're not alone")).toBeVisible();

    await page.getByRole("button", { name: "Next", exact: true }).click();
    await expect(page.getByText("Your words")).toBeVisible();
    await expect(page.getByText("stay yours")).toBeVisible();

    await page.getByRole("button", { name: "Next", exact: true }).click();
    await expect(page.getByText("Sometimes it")).toBeVisible();

    await page.getByRole("button", { name: "Get started" }).click();
    await expect(page.getByPlaceholder("Email")).toBeVisible();
  });

  test("can skip onboarding", async ({ page }) => {
    await page.getByRole("button", { name: "Skip" }).click();
    await expect(page.getByPlaceholder("Email")).toBeVisible();
  });

  test("shows auth screen with email and password fields", async ({ page }) => {
    await page.getByRole("button", { name: "Skip" }).click();

    await expect(page.getByPlaceholder("Email")).toBeVisible();
    await expect(page.getByPlaceholder("Password")).toBeVisible();
    await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  });

  test("can toggle between login and signup", async ({ page }) => {
    await page.getByRole("button", { name: "Skip" }).click();

    await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();

    await page.getByRole("button", { name: "Sign up" }).click();
    await expect(page.getByRole("button", { name: "Create account" })).toBeVisible();

    await page.getByRole("button", { name: /Sign in/i }).click();
    await expect(page.getByRole("button", { name: "Sign in" }).first()).toBeVisible();
  });

  test("auth leads to home screen with breathing logo", async ({ page }) => {
    // Mock the login endpoint so this test works without a running backend
    await page.route("**/api/v1/auth/login", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          access_token: "mock-jwt-token",
          token_type: "bearer",
        }),
      })
    );

    await page.getByRole("button", { name: "Skip" }).click();

    await page.getByPlaceholder("Email").fill("test@test.com");
    await page.getByPlaceholder("Password").fill("password123");
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page.getByText("tap to share what's on your mind")).toBeVisible({ timeout: 5000 });
  });

  test("favicon is present", async ({ page }) => {
    await page.goto("/");

    const favicon = page.locator('link[rel="icon"][type="image/svg+xml"]');
    await expect(favicon).toHaveAttribute("href", /icon\.svg/);
  });
});
