import { expect, test, type Page } from "@playwright/test";

async function login(page: Page) {
  await page.getByPlaceholder("Email").fill("demo@example.com");
  await page.getByPlaceholder("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByTestId("presence-indicator")).toContainText("127");
}

async function submit(page: Page) {
  await page.getByLabel("Share what's on your mind").click();
  await page.getByLabel("Share your thought").fill("Synthetic test entry");
  await page.getByLabel("Submit thought").click();
}

async function history(page: Page) {
  await page.getByLabel("Open menu").click();
  await page.getByText("Past thoughts").click();
  await expect(page.getByText("This data lives only on your device")).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/auth/login", (r) => r.fulfill({ json: { access_token: "test" } }));
  await page.route("**/api/v1/thoughts/aggregates", (r) =>
    r.fulfill({ json: [{ theme: "work_stress", count: 127 }] })
  );
  await page.route("**/api/v1/thoughts", (r) =>
    r.fulfill({
      json: {
        message_id: "entry",
        theme_category: "work_stress",
        match_count: 23,
        anonymised_text: "Sample",
        similar_thoughts: [
          {
            message_id: "peer",
            has_resolution: true,
            humanised_text: "Example match",
            theme_category: "work_stress",
          },
        ],
        search_after: [0.9, "peer"],
      },
    })
  );
  await page.route("**/api/v1/thoughts/similar?*", (r) =>
    r.fulfill({
      json: {
        thoughts: [
          {
            message_id: "second",
            has_resolution: false,
            humanised_text: "Second page",
            theme_category: "work_stress",
          },
        ],
        total: 23,
      },
    })
  );
  await page.route("**/api/v1/resolution/peer", (r) =>
    r.fulfill({ json: { resolution_text: "Peer advice, verbatim." } })
  );
  await page.route("**/api/v1/resolution", (r) => r.fulfill({ json: { success: true } }));
  await page.goto("/");
  await page.getByRole("button", { name: "Skip" }).click();
  await login(page);
});

test("breathing, count, pagination, advice and encrypted history", async ({ page, isMobile }) => {
  if (!isMobile) await expect(page.getByText("echo", { exact: true })).toBeVisible();
  await page.getByLabel("Share what's on your mind").click();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await submit(page);
  await expect(page.getByText("mapping connections...")).toBeVisible();
  await expect(page.getByLabel("23 similar thoughts shared")).toHaveText("23", {
    timeout: 9000,
  });
  await expect(page.getByText("Second page")).toBeVisible();
  await expect(page.getByTestId("safety-banner")).toHaveCount(0);
  await page.getByText("Example match").click();
  await expect(page.getByText("Peer advice, verbatim.")).toBeVisible();
  await page.getByTestId("save-anchor-button").click();
  await expect(page.getByTestId("save-anchor-button")).toBeDisabled();
  await page.keyboard.press("Escape");
  const encrypted = await page.evaluate(() => JSON.parse(localStorage.getItem("echo_thoughts")!));
  expect(encrypted.v).toBe(1);
  await page.reload();
  await login(page);
  await history(page);
  await expect(page.getByText("Synthetic test entry")).toBeVisible();
  await page.getByLabel("Mark as resolved").click();
  await page.getByPlaceholder("What helped you with this?").fill("Example advice");
  await page.getByText("Share what helped").click();
  await expect(page.getByTestId("future-letter-trigger")).toHaveCount(0);
  await page.getByLabel("Go back").click();
  await submit(page);
  // The banner appears after the count reveal, so allow for the animation.
  await expect(page.getByTestId("saved-anchors-banner")).toContainText("Peer advice, verbatim.", {
    timeout: 9000,
  });
});

test("failed submission keeps a draft without fabricating history", async ({ page }) => {
  await page.route("**/api/v1/thoughts", (r) => r.fulfill({ status: 503 }));
  await submit(page);
  await expect(page.getByRole("alert").filter({ hasText: "Your draft" })).toBeVisible();
  await expect(page.getByLabel("Share your thought")).toHaveValue("Synthetic test entry");
  expect(await page.evaluate(() => localStorage.getItem("echo_thoughts"))).toBeNull();
});

test("risk classification shows resources even with no matches", async ({ page }) => {
  await page.route("**/api/v1/thoughts", (r) =>
    r.fulfill({
      json: {
        theme_category: "crisis",
        message_id: "risk",
        match_count: 0,
        similar_thoughts: [],
      },
    })
  );
  await submit(page);
  await expect(page.getByTestId("safety-banner")).toBeVisible({ timeout: 9000 });
  await expect(page.getByText("No similar thoughts yet.")).toBeVisible();
});

test("a letter saved before retirement still resurfaces, and none can be written", async ({
  page,
}) => {
  test.skip(!!process.env.TEST_BUILD, "Seeds through the dev server's /src modules");
  // Store a letter exactly as the app did: AES-GCM blob { v: 1, d } under echo_future_letters.
  await page.evaluate(async () => {
    const cryptoModule = "/src/lib/crypto.ts";
    const { encrypt } = await import(/* @vite-ignore */ cryptoModule);
    const letters = [
      {
        message_id: "old",
        theme_category: "work_stress",
        letter_text: "Old local letter",
        timestamp: Date.now(),
      },
    ];
    const d = await encrypt(JSON.stringify(letters));
    localStorage.setItem("echo_future_letters", JSON.stringify({ v: 1, d }));
  });
  await page.reload();
  await login(page);
  await submit(page);
  await expect(page.getByTestId("future-you-banner")).toContainText("Old local letter", {
    timeout: 9000,
  });
  await history(page);
  await page.getByLabel("Mark as resolved").click();
  await page.getByPlaceholder("What helped you with this?").fill("Example advice");
  await page.getByText("Share what helped").click();
  await expect(page.getByTestId("future-letter-trigger")).toHaveCount(0);
});
