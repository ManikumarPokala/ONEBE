import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function expectNoA11yViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
}

async function signInAs(page: Page, role: "designer" | "reviewer") {
  const signOutBtn = page.getByRole("button", { name: "Sign out" }).first();
  if ((await signOutBtn.count()) > 0 && (await signOutBtn.isVisible())) {
    await signOutBtn.click();
    await expect(page).toHaveURL(/\/sign-in$/);
    await page.evaluate(() => {
      window.history.replaceState(null, "", "/sign-in");
    });
  }
  await page.goto("/sign-in");
  await page.getByLabel("Role").selectOption(role);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/$/);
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
    topic: "Phase 4 BGMI Zone Control and Timing",
  },
  {
    slug: "free-fire",
    gameLabel: "Free Fire India",
    expectedPatch: "1.134.1",
    topic: "Phase 4 Free Fire India Utility Spacing",
  },
  {
    slug: "valorant",
    gameLabel: "VALORANT",
    expectedPatch: "13.11",
    topic: "Phase 4 VALORANT Default Map Control",
  },
];

for (const c of GAME_CASES) {
  test(`phase 4 create -> edit -> regenerate -> compare -> review -> approve -> export for ${c.gameLabel} (${c.expectedPatch})`, async ({
    page,
  }) => {
    test.setTimeout(150_000);

    // 1. Designer creates, plans, and generates the course
    await signInAs(page, "designer");
    await page
      .getByRole("link", { name: "New course" })
      .or(page.getByRole("button", { name: "New course" }))
      .first()
      .click();
    await expect(page).toHaveURL(/\/courses\/new$/);
    await page.getByRole("radio", { name: new RegExp(c.gameLabel) }).check();
    await page.getByRole("button", { name: /Next: Topic and audience/i }).click();

    await page.getByRole("textbox", { name: /^Topic/ }).fill(c.topic);
    await page
      .getByRole("textbox", { name: /^Target audience/ })
      .fill("Competitive ranked squads building consistent late-game comms");
    await page.getByRole("button", { name: /Next: Level and region/i }).click();

    await page.getByRole("radio", { name: /Intermediate/i }).check();
    await page.getByRole("textbox", { name: /^Region/ }).fill("India");
    await page.getByRole("button", { name: /Next: Objectives/i }).click();

    await page
      .getByRole("textbox", { name: /^Objective 1/ })
      .fill("Establish clean mid-round positioning before utility commits");
    await page.getByRole("button", { name: "Add objective" }).click();
    await page
      .getByRole("textbox", { name: /^Objective 2/ })
      .fill("Trade efficiently during post-plant and late-zone holds");
    await page.getByRole("button", { name: /Next: Check/i }).click();
    await page.getByRole("button", { name: "Continue to plan" }).click();

    await expect(page.getByText("The plan is ready")).toBeVisible({ timeout: 20_000 });
    await page.getByRole("link", { name: "Review plan" }).click();
    await page.getByLabel("Modules").fill("2");
    await page.getByLabel("Lessons per module").fill("2");
    await page.getByRole("button", { name: "Start generation" }).click();

    await expect(page.getByText("The course is generated")).toBeVisible({ timeout: 25_000 });
    await page.getByRole("link", { name: "Open course" }).click();
    await expect(page).toHaveURL(/\/courses\/crs_/);
    const courseUrl = page.url();

    // 2. Edit first lesson title & run targeted lesson regeneration
    await page.getByRole("navigation", { name: "Course" }).getByRole("link", { name: /curriculum/i }).click();
    await page.locator(".curriculum-lesson__main a").first().click();
    await expect(page).toHaveURL(/\/lessons\/les_/);

    await page.getByRole("button", { name: "Edit lesson content" }).click();
    const titleField = page.getByRole("textbox", { name: /^Lesson title/ });
    const updatedLessonTitle = `${c.gameLabel} Discipline Edited`;
    const savePromise = page.waitForResponse(
      (res) => res.url().includes("/lessons/") && res.request().method() === "PUT" && res.status() === 200,
    );
    await titleField.fill(updatedLessonTitle);
    await page.getByRole("button", { name: "Save now" }).click();
    await savePromise;
    await expect(page.getByRole("heading", { name: new RegExp(updatedLessonTitle) })).toBeVisible();
    await expect(page.getByText("Saved")).toBeVisible({ timeout: 10_000 });

    await page.getByRole("button", { name: "Regenerate lesson" }).click();
    await page
      .getByRole("dialog")
      .getByRole("textbox", { name: /Instructions/i })
      .fill("Focus drills on disciplined spacing under timer pressure.");
    const regenPromise = page.waitForResponse(
      (res) => res.url().includes("/regenerations") && res.request().method() === "POST" && res.status() === 202,
    );
    await page.getByRole("dialog").getByRole("button", { name: "Regenerate lesson" }).click();
    await regenPromise;
    await expect(page.getByRole("dialog")).toHaveCount(0);

    // 3. Inspect version history & compare diff
    await page.getByRole("navigation", { name: "Course" }).getByRole("link", { name: "History" }).click();
    await expect(page).toHaveURL(/\/courses\/crs_.*\/history$/);
    await expect(page.getByText(/regeneration/i).first()).toBeVisible({ timeout: 15_000 });
    await expect(page.getByRole("heading", { name: "Version history" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Compare versions" })).toBeVisible();
    await expectNoA11yViolations(page);

    // 4. Verify export gate blocks with 409 before Domain Reviewer approval & contains no SCORM copy
    await page.getByRole("navigation", { name: "Course" }).getByRole("link", { name: "Export" }).click();
    await expect(page).toHaveURL(/\/export$/);
    await expect(page.locator("body")).not.toContainText(/SCORM/i);
    await page.getByRole("button", { name: "Start export" }).click();
    await expect(page.getByText("Domain Reviewer approval required before export")).toBeVisible();
    await expectNoA11yViolations(page);

    // 5. Domain Reviewer opens /review queue -> opens course -> requests changes with lesson comment
    await signInAs(page, "reviewer");
    await page.getByRole("link", { name: "Review", exact: true }).first().click();
    await expect(page).toHaveURL(/\/review$/);
    await expect(page.getByText(new RegExp(c.topic)).first()).toBeVisible();
    await expectNoA11yViolations(page);

    await page.goto(`${courseUrl}/review`);
    await expect(page.getByRole("heading", { name: "QA and review" })).toBeVisible();
    await expectNoA11yViolations(page);

    await page.getByLabel("Lesson comment").fill("Add clearer callout timing.");
    await page.getByRole("button", { name: "Add lesson comment" }).click();
    await page.getByLabel("Comment", { exact: true }).fill("Clarify early timing before approval.");
    await page.getByRole("button", { name: "Request changes" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Request changes" }).click();
    await expect(page.getByText(/asked for changes/i)).toBeVisible();

    // 6. Designer submits back for review
    await signInAs(page, "designer");
    await page.goto(`${courseUrl}/review`);
    await page.getByRole("button", { name: "Submit for review" }).click();
    await expect(page.getByText("In review").first()).toBeVisible();

    // 7. Domain Reviewer checks Guardrail 3 box and approves
    await signInAs(page, "reviewer");
    await page.goto(`${courseUrl}/review`);
    await page
      .getByLabel(/I verified map\/spatial callouts, generic terminology, and verified claims/i)
      .check();
    await page.getByRole("button", { name: "Approve course" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Approve course" }).click();
    await expect(page.getByText(/Approved on/i)).toBeVisible();

    // 8. Designer starts export (202 -> packaged ZIP ready)
    await signInAs(page, "designer");
    await page.goto(`${courseUrl}/export`);
    await page.getByRole("button", { name: "Start export" }).click();
    await expect(page.getByText("Course export bundle ready")).toBeVisible({ timeout: 90_000 });
    await expectNoA11yViolations(page);
  });
}
