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
    topic: "Phase 5 BGMI Tactical Ridge Rotations",
  },
  {
    slug: "free-fire",
    gameLabel: "Free Fire India",
    expectedPatch: "1.134.1",
    topic: "Phase 5 Free Fire India Zone Spacing",
  },
  {
    slug: "valorant",
    gameLabel: "VALORANT",
    expectedPatch: "13.11",
    topic: "Phase 5 VALORANT Post Plant Hold",
  },
];

for (const c of GAME_CASES) {
  test(`phase 5 media production, video workspace, scene edit/regen, and asset library for ${c.gameLabel} (${c.expectedPatch})`, async ({
    page,
  }) => {
    test.setTimeout(90_000);

    // 1. Designer creates, plans, and generates a course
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
      .fill("Competitive ranked players refining utility and late-round spacing");
    await page.getByRole("button", { name: /Next: Level and region/i }).click();

    await page.getByRole("radio", { name: /Intermediate/i }).check();
    await page.getByRole("textbox", { name: /^Region/ }).fill("India");
    await page.getByRole("button", { name: /Next: Objectives/i }).click();

    await page
      .getByRole("textbox", { name: /^Objective 1/ })
      .fill("Establish disciplined rotation timing before zone close");
    await page.getByRole("button", { name: /Next: Check/i }).click();
    await page.getByRole("button", { name: "Continue to plan" }).click();

    await expect(page.getByText("The plan is ready")).toBeVisible({ timeout: 20_000 });
    await page.getByRole("link", { name: "Review plan" }).click();
    await page.getByLabel("Modules").fill("2");
    await page.getByLabel("Lessons per module").fill("1");
    await page.getByRole("button", { name: "Start generation" }).click();

    await expect(page.getByText("The course is generated")).toBeVisible({ timeout: 25_000 });
    await page.getByRole("link", { name: "Open course" }).click();
    await expect(page).toHaveURL(/\/courses\/crs_/);
    const courseIdMatch = /\/courses\/(crs_[A-Za-z0-9]+)/.exec(page.url());
    expect(courseIdMatch).not.toBeNull();
    const courseId = courseIdMatch?.[1] ?? "";

    // 2. Navigate to Videos workspace from Course sidebar, configure audio/preview, and generate media
    await page.getByRole("navigation", { name: "Course" }).getByRole("link", { name: "Videos" }).click();
    await expect(page).toHaveURL(/\/courses\/crs_.*\/lessons\/les_.*\/video$/);

    // Select an approved voice, enable background music ducking, and preview narration before MP4 generation
    await expect(page.getByLabel("Approved voice")).toBeVisible();
    await page.getByLabel("Approved voice").selectOption("hf_alpha");
    await page.getByLabel("Enable background music").check();
    const previewPromise = page.waitForResponse(
      (res) =>
        res.url().includes(`/courses/${courseId}/media/preview-narration`) &&
        res.request().method() === "POST" &&
        res.status() === 200,
    );
    await page.getByRole("button", { name: "Preview narration" }).click();
    await previewPromise;
    await expect(page.getByLabel("Narration voice preview")).toBeVisible();

    const mediaPromise = page.waitForResponse(
      (res) => res.url().includes(`/courses/${courseId}/media`) && res.request().method() === "POST" && res.status() === 200,
    );
    await page.getByRole("button", { name: "Generate media" }).first().click();
    await mediaPromise;

    await expect(page.getByText("Media produced locally")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText(/^Enabled(?: \(auto-ducked\))?$/)).toBeVisible();
    await expect(page.getByText("0 s ($0.00)")).toBeVisible();
    await expect(page.locator("video")).toHaveAttribute("src", /\/api\/v1\/assets\/ast_.*\/content/);
    await expect(page.locator("video track")).toHaveAttribute("src", /\/api\/v1\/assets\/ast_.*\/content/);
    await expect(page.getByLabel("WebVTT subtitles")).toContainText("WEBVTT");

    // 3. Edit scene 1 narration and save
    const line1 = page.getByLabel("Line 1");
    await line1.fill(`${c.gameLabel} edited narration line for clear timing.`);
    const saveScenePromise = page.waitForResponse(
      (res) => res.url().includes("/scenes/scn_") && res.request().method() === "PUT" && res.status() === 200,
    );
    await page.getByRole("button", { name: "Save scene" }).click();
    await saveScenePromise;
    await expect(page.getByText("Scene narration saved.")).toBeVisible();

    // 4. Trigger scene regeneration
    await page.getByRole("button", { name: "Regenerate scene" }).click();
    await page
      .getByRole("dialog")
      .getByRole("textbox", { name: /Instructions/i })
      .fill("Highlight flank watch checkpoints clearly.");
    const regenPromise = page.waitForResponse(
      (res) => res.url().includes(`/courses/${courseId}/regenerations`) && res.request().method() === "POST" && res.status() === 202,
    );
    await page.getByRole("dialog").getByRole("button", { name: "Regenerate scene" }).click();
    await regenPromise;
    await expect(page.getByText(/Scene regeneration completed/)).toBeVisible();
    await expectNoA11yViolations(page);

    // 5. Navigate via global Assets link, filter by Course + Type, and open preview modal
    await page.getByRole("link", { name: "Assets" }).first().click();
    await expect(page).toHaveURL(/\/assets$/);

    await page.getByLabel("Game", { exact: true }).selectOption(c.slug);
    await page.getByLabel("Course", { exact: true }).selectOption(courseId);
    await page.getByLabel("Type", { exact: true }).selectOption("diagram_svg");
    const previewSvgBtn = page.getByRole("button", { name: /^Preview / }).first();
    await expect(previewSvgBtn).toBeVisible({ timeout: 10_000 });
    await previewSvgBtn.click();
    const imgInDialog = page.getByRole("dialog").locator("img");
    await expect(imgInDialog).toBeVisible();
    await page.getByRole("dialog").getByRole("button", { name: "Close" }).click();

    await page.getByLabel("Type", { exact: true }).selectOption("subtitles_vtt");
    const previewVttBtn = page.getByRole("button", { name: /^Preview / }).first();
    await expect(previewVttBtn).toBeVisible({ timeout: 10_000 });
    await previewVttBtn.click();
    await expect(page.getByRole("dialog").locator("pre")).toContainText("WEBVTT");
    await page.getByRole("dialog").getByRole("button", { name: "Close" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expectNoA11yViolations(page);
  });
}
