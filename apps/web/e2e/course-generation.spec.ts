import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function expectNoA11yViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
}

interface GameCase {
  slug: string;
  gameLabel: string;
  expectedPatch: string;
  topic: string;
}

const GAME_CASES: readonly GameCase[] = [
  {
    slug: "bgmi",
    gameLabel: "BGMI",
    expectedPatch: "4.7.0",
    topic: "Erangel Zone Rotations and Squad Utility",
  },
  {
    slug: "free-fire",
    gameLabel: "Free Fire India",
    expectedPatch: "1.134.1",
    topic: "Free Fire India Clash Squad Economy and Cover",
  },
  {
    slug: "valorant",
    gameLabel: "VALORANT",
    expectedPatch: "13.11",
    topic: "VALORANT Ascent Execute Spacing and Post-Plant",
  },
];

for (const c of GAME_CASES) {
  test(`designer generates an end-to-end course for ${c.gameLabel} (${c.expectedPatch})`, async ({
    page,
  }) => {
    await page.goto("/sign-in");
    await page.getByLabel("Role").selectOption("designer");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/$/);

    // Open New course wizard via top bar action or empty state CTA.
    await page
      .getByRole("link", { name: "New course" })
      .or(page.getByRole("button", { name: "New course" }))
      .first()
      .click();
    await expect(page).toHaveURL(/\/courses\/new$/);
    await expect(page.getByRole("heading", { name: "New course" })).toBeVisible();
    await expect(page.getByText(new RegExp(`Patch ${c.expectedPatch}`))).toBeVisible();
    await expectNoA11yViolations(page);

    // Step 1: Game
    await page.getByRole("radio", { name: new RegExp(c.gameLabel) }).check();
    await page.getByRole("button", { name: /Next: Topic and audience/i }).click();

    // Step 2: Topic and audience
    await page.getByRole("textbox", { name: /^Topic/ }).fill(c.topic);
    await page
      .getByRole("textbox", { name: /^Target audience/ })
      .fill("Competitive ranked players looking to sharpen mid-game squad decisions");
    await page.getByRole("button", { name: /Next: Level and region/i }).click();

    // Step 3: Level and region
    await page.getByRole("radio", { name: /Intermediate/i }).check();
    await page.getByRole("textbox", { name: /^Region/ }).fill("India");
    await page.getByRole("button", { name: /Next: Objectives/i }).click();

    // Step 4: Learning objectives
    await page
      .getByRole("textbox", { name: /^Objective 1/ })
      .fill("Read early round cues and prioritize safe macro positioning");
    await page.getByRole("button", { name: "Add objective" }).click();
    await page
      .getByRole("textbox", { name: /^Objective 2/ })
      .fill("Coordinate utility timing and trade spacing cleanly with teammates");
    await page.getByRole("button", { name: /Next: Check/i }).click();

    // Step 5: Check and submit plan run
    await expectNoA11yViolations(page);
    await page.getByRole("button", { name: "Continue to plan" }).click();

    // Monitor planning run until plan is ready
    await expect(page).toHaveURL(/\/courses\/crs_.*\/runs\/run_/);
    await expect(page.getByText("The plan is ready")).toBeVisible({ timeout: 15_000 });
    await expectNoA11yViolations(page);

    // Edit inferred plan: set 2 modules x 2 lessons, then launch full generation
    await page.getByRole("link", { name: "Review plan" }).click();
    await expect(page).toHaveURL(/\/courses\/crs_.*\/plan$/);
    await expect(page.getByRole("heading", { name: "Review the plan" })).toBeVisible();
    await page.getByLabel("Modules").fill("2");
    await page.getByLabel("Lessons per module").fill("2");
    await expectNoA11yViolations(page);
    await page.getByRole("button", { name: "Start generation" }).click();

    // Monitor full generation run until finished
    await expect(page).toHaveURL(/\/courses\/crs_.*\/runs\/run_/);
    await expect(page.getByText("The course is generated")).toBeVisible({ timeout: 20_000 });
    await page.getByRole("link", { name: "Open course" }).click();

    // Verify course overview, real patch version, 2 modules x 4 lessons, QA unverified count
    await expect(page).toHaveURL(/\/courses\/crs_/);
    await expect(page.getByText(new RegExp(`patch ${c.expectedPatch}`, "i"))).toBeVisible();
    await expect(page.getByText(/2 modules · 4 lessons/)).toBeVisible();
    await expect(page.getByText(/unverified claims/i)).toBeVisible();
    await expectNoA11yViolations(page);

    // Inspect curriculum -> first lesson -> claims verification flags
    await page.getByRole("link", { name: /curriculum/i }).first().click();
    await expect(page).toHaveURL(/\/curriculum$/);
    await expect(page.getByRole("heading", { name: "Curriculum" })).toBeVisible();
    await expect(page.getByRole("heading", { name: /Module 1/ }).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: /Module 2/ }).first()).toBeVisible();

    await page.locator(".curriculum-lesson__main a").first().click();
    await expect(page).toHaveURL(/\/lessons\/les_/);
    await expect(page.getByRole("heading", { name: "Sources" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Claims" })).toBeVisible();
    await expect(page.getByText(/verified · .* unverified/)).toBeVisible();
    await expectNoA11yViolations(page);

    // Inspect assessments and QA report pages cleanly
    await page.getByRole("link", { name: "Assessments" }).first().click();
    await expect(page).toHaveURL(/\/assessments$/);
    await expect(page.getByRole("heading", { name: "Assessments" })).toBeVisible();
    await expectNoA11yViolations(page);

    await page.getByRole("link", { name: /QA & review/i }).first().click();
    await expect(page).toHaveURL(/\/review$/);
    await expect(page.getByText(/unverified claims/i).first()).toBeVisible();
    await expectNoA11yViolations(page);

    if (c.slug === "bgmi") {
      await page.getByRole("link", { name: "Preview" }).first().click();
      await expect(page).toHaveURL(/\/preview/);
      await expect(page.getByRole("heading", { name: "Preview" })).toBeVisible();
      await expectNoA11yViolations(page);

      await page.getByRole("link", { name: "History" }).first().click();
      await expect(page).toHaveURL(/\/history$/);
      await expect(page.getByRole("heading", { name: "History" })).toBeVisible();
      await expectNoA11yViolations(page);
    }
  });
}

test("viewer can read courses but cannot access the course creation wizard", async ({ page }) => {
  await page.goto("/sign-in");
  await page.getByLabel("Role").selectOption("viewer");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Courses", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "New course" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "New course" })).toHaveCount(0);

  await page.goto("/courses/new");
  await expect(page.getByRole("heading", { name: "Your role can't open this page" })).toBeVisible();
  await expectNoA11yViolations(page);
});
