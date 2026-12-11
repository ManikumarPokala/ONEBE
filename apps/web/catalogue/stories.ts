import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { expect, type Locator, type Page } from "@playwright/test";

/**
 * Reads the stories from the static catalogue build and opens one the same way for the axe and
 * screenshot tests. Story tags (set in *.stories.tsx):
 * - `hover`: hover the first control before the check;
 * - `focus`: give the first control keyboard focus (focus-visible);
 * - `overlay`: capture the whole viewport (dialogs, toasts, the app shell);
 * - `tablet`: use an 820 px wide viewport;
 * - `vw-<width>` (for example `vw-320`): use that viewport width, captured whole like `overlay`;
 * - `screen`: a whole screen design (Screens/*), captured at the full height of the page;
 *   with `overlay` too (an open dialog), only the viewport is captured;
 * - `no-visual`: live demos with timers, checked by axe but not screenshotted.
 */
export interface StoryEntry {
  id: string;
  title: string;
  name: string;
  tags: string[];
}

const INDEX = fileURLToPath(new URL("../storybook-static/index.json", import.meta.url));

export function loadStories(): StoryEntry[] {
  if (!existsSync(INDEX)) {
    throw new Error("storybook-static/index.json is missing. Run `pnpm build-storybook` first.");
  }
  const index = JSON.parse(readFileSync(INDEX, "utf8")) as {
    entries: Record<string, StoryEntry & { type: string }>;
  };
  return Object.values(index.entries)
    .filter((entry) => entry.type === "story")
    .map(({ id, title, name, tags }) => ({ id, title, name, tags }));
}

const FOCUSABLE = "button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea, [tabindex='0']";

function firstControl(page: Page): Locator {
  return page.locator("#storybook-root").locator(FOCUSABLE).first();
}

/** The width from a `vw-<width>` tag, if the story has one. */
export function viewportWidth(story: StoryEntry): number | undefined {
  const tag = story.tags.find((t) => /^vw-\d+$/.test(t));
  return tag ? Number(tag.slice(3)) : undefined;
}

export async function openStory(page: Page, story: StoryEntry): Promise<void> {
  if (story.tags.includes("tablet")) await page.setViewportSize({ width: 820, height: 1000 });
  const width = viewportWidth(story);
  if (width) await page.setViewportSize({ width, height: 800 });
  await page.goto(`/iframe.html?id=${encodeURIComponent(story.id)}&viewMode=story`);

  // Wait until Storybook has rendered the story and run its play function, if any.
  await page.waitForFunction(() => {
    const preview = (window as unknown as { __STORYBOOK_PREVIEW__?: { currentRender?: { phase?: string } } })
      .__STORYBOOK_PREVIEW__;
    const phase = preview?.currentRender?.phase;
    return phase === "completed" || phase === "finished" || phase === "played";
  });
  await expect(page.locator("#storybook-root > *").first()).toBeAttached();

  // The bundled Archivo font, never a system fallback: screenshots must not depend on the OS fonts.
  // fonts.load() also covers stories with little or no text, where the browser has not
  // requested the font yet.
  await page.evaluate(async () => {
    await document.fonts.load('16px "Archivo Variable"');
    await document.fonts.ready;
  });
  const archivo = await page.evaluate(() => document.fonts.check('16px "Archivo Variable"'));
  expect(archivo, "Archivo Variable must be loaded from @fontsource").toBe(true);

  if (story.tags.includes("hover")) {
    await firstControl(page).hover();
  }
  if (story.tags.includes("focus")) {
    // A key press first, so the browser treats the following focus as keyboard focus.
    await page.keyboard.press("Shift");
    await firstControl(page).focus();
  }
}

/**
 * The area to capture, in page coordinates: everything the story drew, plus a margin for focus
 * rings and tooltips. Not limited to the viewport; take the screenshot with fullPage.
 */
export async function storyClip(page: Page) {
  return page.evaluate(() => {
    const margin = 16;
    const root = document.getElementById("storybook-root");
    if (!root) throw new Error("#storybook-root missing");
    const { scrollX, scrollY } = window;
    const boxes = [root, ...Array.from(root.querySelectorAll("*"))]
      .map((element) => {
        const box = element.getBoundingClientRect();
        return { left: box.left + scrollX, top: box.top + scrollY, right: box.right + scrollX, bottom: box.bottom + scrollY, width: box.width, height: box.height };
      })
      .filter((box) => box.width > 0 && box.height > 0);
    const left = Math.max(0, Math.min(...boxes.map((b) => b.left)) - margin);
    const top = Math.max(0, Math.min(...boxes.map((b) => b.top)) - margin);
    const right = Math.min(document.documentElement.scrollWidth, Math.max(...boxes.map((b) => b.right)) + margin);
    const bottom = Math.min(document.documentElement.scrollHeight, Math.max(...boxes.map((b) => b.bottom)) + margin);
    return {
      x: Math.floor(left),
      y: Math.floor(top),
      width: Math.ceil(right - left),
      height: Math.ceil(bottom - top),
    };
  });
}

/** Grows the viewport to the page's full height (at least 800 px), keeping its width. */
export async function fitViewportToPage(page: Page): Promise<void> {
  const width = page.viewportSize()?.width ?? 1280;
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  await page.setViewportSize({ width, height: Math.max(800, Math.ceil(height)) });
  // A second pass: the page can grow once the shell's 100vh parts follow the new height.
  const settled = await page.evaluate(() => document.documentElement.scrollHeight);
  if (settled > height) await page.setViewportSize({ width, height: Math.ceil(settled) });
}
