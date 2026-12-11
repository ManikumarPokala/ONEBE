import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import { loadStories, openStory } from "./stories";

// axe over every story in the catalogue, with the same WCAG tags as the end-to-end journeys
// (e2e/sign-in.spec.ts). Zero violations is the gate (DESIGN_SYSTEM.md section 5).
for (const story of loadStories()) {
  test(`${story.title} / ${story.name}`, async ({ page }) => {
    await openStory(page, story);
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(results.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.map((n) => n.target.join(" ")).join(", ")})`)).toEqual(
      [],
    );
  });
}
