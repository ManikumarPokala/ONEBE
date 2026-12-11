import { expect, test, type Page } from "@playwright/test";

import { openStory, type StoryEntry } from "./stories";

// Keyboard and pointer behaviour in a real browser (Chromium), over the static catalogue build.
// The unit tests (jsdom) cover the same components' logic; this covers what jsdom cannot: native
// <dialog> focus handling, real hover geometry and focus-visible (ADR 0013).

function story(id: string, tags: string[] = []): StoryEntry {
  return { id, title: id, name: id, tags };
}

async function focusedName(page: Page): Promise<string> {
  return page.evaluate(() => {
    const el = document.activeElement as HTMLElement | null;
    return el?.getAttribute("aria-label") ?? el?.textContent.trim() ?? "";
  });
}

test.describe("Dialog", () => {
  test("traps Tab, closes on Esc and returns focus to the trigger", async ({ page }) => {
    await openStory(page, story("feedback-dialog--interactive"));
    const trigger = page.getByRole("button", { name: "Delete item" });
    await trigger.click();
    const dialog = page.getByRole("dialog", { name: "Delete assessment item 3?" });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();

    // Six presses forward and back never leave the dialog.
    for (const key of ["Tab", "Tab", "Tab", "Shift+Tab", "Shift+Tab", "Shift+Tab"]) {
      await page.keyboard.press(key);
      const inside = await dialog.evaluate((node) => node.contains(document.activeElement));
      expect(inside, `focus stays in the dialog after ${key}`).toBe(true);
    }

    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();
  });

  test("returns focus to the trigger after Cancel", async ({ page }) => {
    await openStory(page, story("feedback-dialog--interactive"));
    const trigger = page.getByRole("button", { name: "Delete item" });
    await trigger.click();
    await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByRole("dialog")).toBeHidden();
    await expect(trigger).toBeFocused();
  });
});

test.describe("Navigation drawer", () => {
  test("opens on the current page link, traps Tab, closes on Esc and returns focus to Menu", async ({ page }) => {
    await openStory(page, story("layout-app-shell-and-navigation--tablet", ["tablet"]));
    const menu = page.getByRole("button", { name: "Menu" });
    await menu.click();
    const drawer = page.getByRole("dialog", { name: "Menu" });
    await expect(drawer).toBeVisible();
    const current = drawer.locator("[aria-current='page']");
    await expect(current).toBeFocused();

    for (let press = 0; press < 12; press += 1) {
      await page.keyboard.press(press % 3 === 2 ? "Shift+Tab" : "Tab");
      const inside = await drawer.evaluate((node) => node.contains(document.activeElement));
      expect(inside, `focus stays in the drawer after press ${String(press + 1)}`).toBe(true);
    }

    await page.keyboard.press("Escape");
    await expect(drawer).toBeHidden();
    await expect(menu).toBeFocused();
  });
});

test.describe("Tooltip", () => {
  test("stays while the pointer moves onto it, and Esc dismisses it (WCAG 1.4.13)", async ({ page }) => {
    await openStory(page, story("actions-icon-button--toolbar"));
    const button = page.getByRole("button", { name: "Regenerate lesson" });
    const tooltip = page.locator(".onebe-tooltip", { hasText: "Regenerate lesson" });

    await button.hover();
    await expect(tooltip).toBeVisible();

    // Move in small steps from the middle of the control to the middle of the tooltip.
    const from = await button.boundingBox();
    const to = await tooltip.boundingBox();
    if (!from || !to) throw new Error("control or tooltip has no box");
    await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
    await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
    await expect(tooltip).toBeVisible();

    // Hovering it for longer than the close delay keeps it open.
    await page.waitForTimeout(400);
    await expect(tooltip).toBeVisible();

    await page.keyboard.press("Escape");
    await expect(tooltip).toBeHidden();

    // Dismissed until the pointer leaves; after that, hovering shows it again and leaving closes it.
    await page.mouse.move(0, 0);
    await button.hover();
    await expect(tooltip).toBeVisible();
    await page.mouse.move(0, 0);
    await expect(tooltip).toBeHidden();
  });

  test("shows on keyboard focus and Esc dismisses it without moving focus", async ({ page }) => {
    await openStory(page, story("actions-icon-button--toolbar"));
    await page.keyboard.press("Tab");
    const button = page.getByRole("button", { name: "Edit lesson" });
    await expect(button).toBeFocused();
    const tooltip = page.locator(".onebe-tooltip", { hasText: "Edit lesson" });
    await expect(tooltip).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(tooltip).toBeHidden();
    await expect(button).toBeFocused();
  });

  test("stays inside the viewport at its edges", async ({ page }) => {
    await openStory(page, story("actions-icon-button--tooltips-at-viewport-edges"));
    const width = await page.evaluate(() => document.documentElement.clientWidth);
    for (const tip of await page.locator(".onebe-tooltip").all()) {
      const box = await tip.boundingBox();
      if (!box) throw new Error("tooltip has no box");
      // space.8 between the tooltip and the viewport edge.
      expect(box.x).toBeGreaterThanOrEqual(8);
      expect(box.x + box.width).toBeLessThanOrEqual(width - 8);
    }
  });
});

test.describe("Tabs", () => {
  test("arrow keys move between tabs, skip the disabled one and wrap; Home and End jump", async ({ page }) => {
    await openStory(page, story("navigation-tabs--with-disabled-tab"));
    const tab = (name: string) => page.getByRole("tab", { name });
    await page.keyboard.press("Tab");
    await expect(tab("Lesson")).toBeFocused();

    await page.keyboard.press("ArrowRight");
    await expect(tab("Assessment")).toBeFocused();
    await expect(tab("Assessment")).toHaveAttribute("aria-selected", "true");

    await page.keyboard.press("ArrowRight"); // Video is disabled: wraps to Lesson.
    await expect(tab("Lesson")).toBeFocused();

    await page.keyboard.press("ArrowLeft"); // Wraps back, skipping Video.
    await expect(tab("Assessment")).toBeFocused();

    await page.keyboard.press("Home");
    await expect(tab("Lesson")).toBeFocused();
    await page.keyboard.press("End");
    await expect(tab("Assessment")).toBeFocused();
    await expect(page.getByRole("tabpanel")).toContainText("Questions mapped to objectives.");
  });
});

test.describe("Toast", () => {
  test("pauses on hover and focus, and keyboard dismissal keeps focus off the page body", async ({ page }) => {
    await page.clock.install();
    await openStory(page, story("feedback-toast--interactive"));
    const trigger = page.getByRole("button", { name: "Approve course" });
    const toasts = page.getByRole("region", { name: "Notifications" }).getByRole("listitem");

    // Runs out after 6 s when left alone.
    await trigger.click();
    await expect(toasts).toHaveCount(1);
    await page.clock.runFor(6100);
    await expect(toasts).toHaveCount(0);

    // Paused while hovered.
    await trigger.click();
    await toasts.first().hover();
    await page.clock.runFor(20_000);
    await expect(toasts).toHaveCount(1);
    await page.mouse.move(0, 0);
    await page.clock.runFor(6100);
    await expect(toasts).toHaveCount(0);

    // Paused while focus is inside; dismissing moves focus to the next toast, then back.
    await trigger.click();
    await trigger.click();
    await expect(toasts).toHaveCount(2);
    await trigger.focus();
    await page.keyboard.press("Tab");
    await expect(toasts.first().getByRole("button", { name: "Dismiss notification" })).toBeFocused();

    await page.keyboard.press("Enter");
    await expect(toasts).toHaveCount(1);
    await expect(toasts.first().getByRole("button", { name: "Dismiss notification" })).toBeFocused();
    await page.clock.runFor(20_000);
    await expect(toasts).toHaveCount(1);

    await page.keyboard.press("Enter");
    await expect(toasts).toHaveCount(0);
    await expect(trigger).toBeFocused();
    expect(await focusedName(page)).toBe("Approve course");
  });
});

test.describe("Toast, mouse", () => {
  test("dismissing one toast with the mouse leaves focus alone, and the next toast still closes on its timer", async ({
    page,
  }) => {
    await page.clock.install();
    await openStory(page, story("feedback-toast--interactive"));
    const trigger = page.getByRole("button", { name: "Approve course" });
    const toasts = page.getByRole("region", { name: "Notifications" }).getByRole("listitem");
    await trigger.click();
    await page.clock.runFor(1000);
    await trigger.click();
    await expect(toasts).toHaveCount(2);

    await toasts.first().getByRole("button", { name: "Dismiss notification" }).click();
    await page.mouse.move(0, 0);
    await expect(toasts).toHaveCount(1);
    await expect(toasts.first()).not.toHaveAttribute("data-paused", "true");
    const focusInToasts = await page.evaluate(() => Boolean(document.activeElement?.closest(".onebe-toast")));
    expect(focusInToasts).toBe(false);

    await page.clock.runFor(6100);
    await expect(toasts).toHaveCount(0);
  });
});

test.describe("Icon button, pending", () => {
  test("the compact Sign out at 320 px stays focusable while pending and ignores activation", async ({ page }) => {
    await openStory(page, story("layout-app-shell-and-navigation--phone-320-sign-out-pending", ["vw-320"]));
    const signOut = page.getByRole("button", { name: "Sign out" });
    await expect(signOut).toBeVisible();
    await expect(signOut).toHaveAttribute("aria-busy", "true");
    await expect(signOut).toHaveAttribute("aria-disabled", "true");
    // Not the native disabled attribute (Playwright's toBeEnabled also counts aria-disabled).
    await expect(signOut).not.toHaveAttribute("disabled");
    await signOut.focus();
    await page.keyboard.press("Enter");
    await expect(signOut).toBeFocused();
  });
});

test.describe("Top bar", () => {
  const cases = [
    ["layout-app-shell-and-navigation--wide-1440-all-roles", 1440],
    ["layout-app-shell-and-navigation--tablet-768-all-roles", 768],
    ["layout-app-shell-and-navigation--tablet-768-no-primary", 768],
    ["layout-app-shell-and-navigation--phone-375-with-primary", 375],
    ["layout-app-shell-and-navigation--phone-320-with-primary", 320],
    ["layout-app-shell-and-navigation--phone-320-no-primary", 320],
  ] as const;
  for (const [id, width] of cases) {
    test(`stays 64 px tall, keeps the name visible and never scrolls sideways at ${String(width)} px (${id.split("--")[1] ?? id})`, async ({
      page,
    }) => {
      await openStory(page, story(id, [`vw-${String(width)}`]));
      const bar = page.locator(".onebe-topbar");
      expect((await bar.boundingBox())?.height).toBe(64);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBe(0);
      await expect(page.locator(".onebe-topbar__name")).toBeVisible();
      await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
      await expect(page.getByRole("button", { name: "Menu" }).or(page.getByRole("navigation", { name: "Main" }))).toBeVisible();
    });
  }

  test("at 320 px New course is an icon link whose tooltip and name say New course, and the drawer holds the full account", async ({
    page,
  }) => {
    await openStory(page, story("layout-app-shell-and-navigation--phone-320-with-primary", ["vw-320"]));
    const newCourse = page.getByRole("link", { name: "New course" }).first();
    await newCourse.hover();
    await expect(page.locator(".onebe-tooltip", { hasText: "New course" }).first()).toBeVisible();
    await page.getByRole("button", { name: "Menu" }).click();
    const drawer = page.getByRole("dialog", { name: "Menu" });
    await expect(drawer).toContainText("Dev Admin");
    await expect(drawer).toContainText("Admin, Domain Reviewer, Course Designer");
    await expect(drawer.getByRole("button", { name: "Sign out" })).toBeVisible();
  });

  for (const width of [820, 768] as const) {
    test(`keeps the account name legible with an active RunIndicator at ${String(width)} px`, async ({ page }) => {
      await openStory(page, story("screens-s02-dashboard--designer-tablet", [`vw-${String(width)}`]));
      const bar = page.locator(".onebe-topbar");
      expect((await bar.boundingBox())?.height).toBe(64);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBe(0);
      const nameBox = await page.locator(".onebe-topbar__name").boundingBox();
      expect(nameBox?.width ?? 0).toBeGreaterThanOrEqual(60);
      await expect(page.getByRole("link", { name: /Generating.*Step 5 of 9/ })).toBeVisible();
    });
  }
});
