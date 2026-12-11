import { expect, test } from "@playwright/test";

import { fitViewportToPage, loadStories, openStory, storyClip, viewportWidth } from "./stories";

// One screenshot per story (E15-S03). Baselines live in catalogue/__screenshots__/<platform>/;
// only linux/ is committed. Regenerate them with the "Visual baselines" workflow.
for (const story of loadStories().filter((entry) => !entry.tags.includes("no-visual"))) {
  test(`${story.title} / ${story.name}`, async ({ page }) => {
    await openStory(page, story);
    const name = `${story.id}.png`;
    if (story.tags.includes("screen") && !story.tags.includes("overlay")) {
      // Whole screens (Screens/*): the viewport grows to the page, so sticky and full-height
      // parts of the shell render as they do on a tall display.
      await fitViewportToPage(page);
      await expect(page).toHaveScreenshot(name);
    } else if (story.tags.includes("overlay") || story.tags.includes("tablet") || viewportWidth(story)) {
      await expect(page).toHaveScreenshot(name);
    } else {
      // fullPage, so stories taller than the 800 px viewport are captured whole.
      await expect(page).toHaveScreenshot(name, { clip: await storyClip(page), fullPage: true });
    }
  });
}
