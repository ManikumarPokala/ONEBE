import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function expectNoA11yViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
}

test("sign in, reach the authenticated home page, sign out", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(page.getByRole("heading", { name: "Sign in to ONEBE" })).toBeVisible();
  await expectNoA11yViolations(page);

  await page.getByLabel("Role").selectOption("reviewer");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Courses", exact: true })).toBeVisible();
  await expect(page.getByText("Dev Reviewer")).toBeVisible();
  await expect(page.getByRole("banner").getByText("Domain Reviewer")).toBeVisible();
  await expectNoA11yViolations(page);

  // The session survives a reload: it is a server-side session, not client state.
  await page.reload();
  await expect(page.getByRole("heading", { name: "Courses", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/sign-in$/);

  // Signed out on the server too: home sends us back to sign-in.
  await page.goto("/");
  await expect(page).toHaveURL(/\/sign-in$/);
});

test("the API refuses the session endpoint without a cookie", async ({ request }) => {
  const response = await request.get("/api/v1/auth/session");
  expect(response.status()).toBe(401);
  expect(response.headers()["content-type"]).toContain("application/problem+json");
});

test("unknown pages offer a way home", async ({ page }) => {
  await page.goto("/does-not-exist");
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
  await expectNoA11yViolations(page);
  await page.getByRole("link", { name: "Go to home" }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
});
