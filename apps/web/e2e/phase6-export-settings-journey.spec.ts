import AxeBuilder from "@axe-core/playwright";
import { expect, test, type APIResponse, type Page } from "@playwright/test";

test.describe.configure({ mode: "serial" });

async function expectNoA11yViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
}

async function readCsrfToken(page: Page): Promise<string> {
  const cookies = await page.context().cookies();
  return cookies.find((c) => c.name === "onebe_csrf")?.value ?? "";
}

async function apiPost(page: Page, path: string, body?: unknown): Promise<APIResponse> {
  const csrf = await readCsrfToken(page);
  return page.request.post(path, {
    headers: csrf ? { "X-CSRF-Token": csrf } : {},
    ...(body !== undefined ? { data: body } : {}),
  });
}

async function signInAs(page: Page, role: "designer" | "reviewer" | "admin") {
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

let seededCourseId = "";

test.describe("Phase 6 Export, Admin Settings, Access Screens & Route Crawler", () => {
  test("exports approved course ZIP, validates manifest.json & NOTICE.txt inside archive, and updates export history", async ({
    page,
  }) => {
    test.setTimeout(90_000);

    // 1. Seed a course and advance it through plan -> full -> approved via real API calls
    await signInAs(page, "designer");

    const createRes = await apiPost(page, "/api/v1/courses", {
      game: "bgmi",
      topic: "Phase 6 Export Package & Zone Timing",
      target_audience: "Squad IGLs preparing for tournament rotations",
      skill_level: "intermediate",
      region: "India",
      language: "en",
      learning_objectives: ["Time early edge rotations cleanly"],
    });
    expect(createRes.status()).toBe(201);
    const created = (await createRes.json()) as { id: string };
    seededCourseId = created.id;

    const planRes = await apiPost(page, `/api/v1/courses/${seededCourseId}/runs`, { stage: "plan" });
    expect(planRes.status()).toBe(202);
    const planRun = (await planRes.json()) as { id: string };
    await expect
      .poll(
        async () => {
          const r = await page.request.get(`/api/v1/runs/${planRun.id}`);
          return ((await r.json()) as { status: string }).status;
        },
        { timeout: 30_000 },
      )
      .toBe("succeeded");

    const planGet = await page.request.get(`/api/v1/courses/${seededCourseId}/plan`);
    expect(planGet.status()).toBe(200);
    const planDoc = (await planGet.json()) as Record<string, unknown>;
    const csrfPlan = await readCsrfToken(page);
    const planPut = await page.request.put(`/api/v1/courses/${seededCourseId}/plan`, {
      headers: csrfPlan ? { "X-CSRF-Token": csrfPlan } : {},
      data: {
        ...planDoc,
        duration_minutes: 30,
        module_count: 1,
        lessons_per_module: 1,
      },
    });
    expect(planPut.status()).toBe(200);

    const fullRes = await apiPost(page, `/api/v1/courses/${seededCourseId}/runs`, { stage: "full" });
    expect(fullRes.status()).toBe(202);
    const fullRun = (await fullRes.json()) as { id: string };
    await expect
      .poll(
        async () => {
          const r = await page.request.get(`/api/v1/runs/${fullRun.id}`);
          return ((await r.json()) as { status: string }).status;
        },
        { timeout: 45_000 },
      )
      .toBe("succeeded");

    // 2. Approval gate is visible before Domain Reviewer approves
    await page.goto(`/courses/${seededCourseId}/export`);
    await expect(page.getByText("Export unlocks after approval")).toBeVisible();
    await expectNoA11yViolations(page);

    // 3. Domain Reviewer approves the course
    await signInAs(page, "reviewer");
    const reviewRes = await apiPost(page, `/api/v1/courses/${seededCourseId}/reviews`, {
      decision: "approved",
      comment: "Verified spatial callouts and claims for Phase 6 export.",
    });
    expect(reviewRes.status()).toBe(201);

    // 4. Designer builds the export ZIP in UI and verifies authentic binary ZIP download + history
    await signInAs(page, "designer");
    await page.goto(`/courses/${seededCourseId}/export`);
    await expect(page.getByText("Manifest & trademark notice")).toBeVisible();
    await page.getByRole("button", { name: "Start export" }).click();
    await expect(page.getByText("Course export bundle ready").first()).toBeVisible({
      timeout: 45_000,
    });

    const downloadLink = page.getByRole("link", { name: "Download ZIP" }).first();
    const downloadHref = await downloadLink.getAttribute("href");
    expect(downloadHref).toMatch(/^\/api\/v1\/exports\/exp_.*\/download$/);

    const zipRes = await page.request.get(downloadHref ?? "");
    expect(zipRes.status()).toBe(200);
    expect(zipRes.headers()["content-type"]).toContain("application/zip");
    const zipBytes = await zipRes.body();
    expect(zipBytes.subarray(0, 4).equals(Buffer.from([0x50, 0x4b, 0x03, 0x04]))).toBe(true);
    expect(zipBytes.includes("manifest.json")).toBe(true);
    expect(zipBytes.includes("NOTICE.txt")).toBe(true);

    // History table shows the exported row even after reload
    await page.reload();
    await expect(page.getByRole("heading", { name: "Export history" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Download ZIP" }).first()).toBeVisible();
    await expectNoA11yViolations(page);
  });

  test("Admin manages users, audit log, game packs, and model settings with reload persistence", async ({
    page,
  }) => {
    test.setTimeout(60_000);
    const uniqueEmail = `coach-${String(Date.now())}@onebe.local`;

    await signInAs(page, "admin");
    await page.getByRole("link", { name: "Settings" }).first().click();
    await expect(page).toHaveURL(/\/settings/);
    await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
    await expectNoA11yViolations(page);

    // 1. Invite a new user & confirm dialog closes cleanly before axe check
    await page.getByRole("button", { name: "Invite user" }).click();
    const inviteDialog = page.getByRole("dialog");
    await inviteDialog.getByLabel(/Email/i).fill(uniqueEmail);
    await inviteDialog.getByLabel(/Display name/i).fill("Phase 6 Coach");
    await inviteDialog.getByRole("button", { name: "Send invite" }).click();
    await expect(inviteDialog).toBeHidden();
    await expect(page.getByText(uniqueEmail, { exact: true })).toBeVisible();

    // Update user active/name via Manage dialog
    const invitedRow = page.locator("tr", { hasText: uniqueEmail });
    await invitedRow.getByRole("button", { name: "Manage" }).click();
    const manageDialog = page.getByRole("dialog");
    const nameField = manageDialog.getByLabel(/Display name/i);
    await nameField.clear();
    await nameField.fill("Phase 6 Senior Coach");
    await manageDialog.getByRole("button", { name: "Save user" }).click();
    await expect(manageDialog).toBeHidden();
    await expect(page.getByText("Phase 6 Senior Coach", { exact: true })).toBeVisible();

    // Audit log records user.invited / user.updated
    await page.getByLabel("Filter by action").selectOption("user.invited");
    await expect(page.locator("code", { hasText: "user.invited" }).first()).toBeVisible();
    await expectNoA11yViolations(page);

    // 2. Game packs tab -> disable BGMI, verify reload persistence, then restore BGMI enabled
    await page.getByRole("tab", { name: /Game packs/i }).click();
    await expect(page).toHaveURL(/\/settings\/game-packs$/);
    const bgmiRow = page.locator("tr", { hasText: "BGMI" }).first();
    await expect(bgmiRow.getByText("Enabled")).toBeVisible();
    await expectNoA11yViolations(page);

    await bgmiRow.getByRole("button", { name: "Disable" }).click();
    await expect(bgmiRow.getByText("Disabled")).toBeVisible();
    await page.reload();
    await expect(page.locator("tr", { hasText: "BGMI" }).first().getByText("Disabled")).toBeVisible();

    await page.locator("tr", { hasText: "BGMI" }).first().getByRole("button", { name: "Enable" }).click();
    await expect(page.locator("tr", { hasText: "BGMI" }).first().getByText("Enabled")).toBeVisible();

    // 3. Models & cost tab -> inspect budget meter, update monthly budget, reload, and restore 500
    await page.getByRole("tab", { name: /Models & cost/i }).click();
    await expect(page).toHaveURL(/\/settings\/models$/);
    await expect(page.getByRole("heading", { name: "Monthly spend & budget" })).toBeVisible();
    await expectNoA11yViolations(page);

    const budgetInput = page.getByLabel(/Monthly budget \(USD\)/i);
    await budgetInput.clear();
    await budgetInput.fill("750");
    await page.getByRole("button", { name: "Save model settings" }).click();
    await expect(page.getByText(/750\.00 budget/i)).toBeVisible();
    await page.reload();
    await expect(page.getByText(/750\.00 budget/i)).toBeVisible();

    const restoredBudgetInput = page.getByLabel(/Monthly budget \(USD\)/i);
    await restoredBudgetInput.clear();
    await restoredBudgetInput.fill("500");
    await page.getByRole("button", { name: "Save model settings" }).click();
    await expect(page.getByText(/500\.00 budget/i)).toBeVisible();
  });

  test("enforces S22AccessDenied, S23AccountNotAllowed, and S21 NotFound routes cleanly", async ({ page }) => {
    await signInAs(page, "designer");
    await page.goto("/settings/users");
    await expect(page.getByRole("heading", { name: "Your role can't open this page" })).toBeVisible();
    await expectNoA11yViolations(page);

    await page.goto("/access-denied");
    await expect(page.getByRole("heading", { name: "Your role can't open this page" })).toBeVisible();
    await expectNoA11yViolations(page);

    await page.goto("/account-not-allowed?email=visitor@coaching.example");
    await expect(page.getByRole("heading", { name: "This account isn't invited" })).toBeVisible();
    await expect(page.getByText(/v\*\*\*@coaching\.example/)).toBeVisible();
    await expectNoA11yViolations(page);

    await page.goto("/route-that-does-not-exist");
    await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
    await expectNoA11yViolations(page);
  });

  test("crawls all reachable routes and internal links at desktop (1280x800) and tablet (768x1024) with zero dead ends or axe errors", async ({
    page,
  }) => {
    test.setTimeout(90_000);
    expect(seededCourseId).toBeTruthy();

    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    let expectingSignOut401 = false;
    page.on("console", (msg) => {
      if (msg.type() === "error") {
        if (expectingSignOut401 && msg.text().includes("401 (Unauthorized)")) {
          return;
        }
        consoleErrors.push(msg.text());
      }
    });
    page.on("pageerror", (err) => {
      pageErrors.push(err.message);
    });

    const signInClean = async (role: "designer" | "reviewer" | "admin") => {
      expectingSignOut401 = true;
      try {
        await signInAs(page, role);
      } finally {
        expectingSignOut401 = false;
      }
    };

    await signInClean("admin");
    // Ensure a multi-role user isn't assumed; crawl Admin routes plus Designer/Reviewer routes cleanly
    const adminRoutes = ["/", "/assets", "/history", "/settings/users", "/settings/game-packs", "/settings/models"];
    const courseRoutes = [
      "/courses/new",
      `/courses/${seededCourseId}`,
      `/courses/${seededCourseId}/curriculum`,
      `/courses/${seededCourseId}/lessons`,
      `/courses/${seededCourseId}/videos`,
      `/courses/${seededCourseId}/assessments`,
      `/courses/${seededCourseId}/review`,
      `/courses/${seededCourseId}/preview`,
      `/courses/${seededCourseId}/export`,
      `/courses/${seededCourseId}/history`,
    ];

    const viewports = [
      { width: 1280, height: 800 },
      { width: 768, height: 1024 },
    ];

    for (const vp of viewports) {
      await page.setViewportSize(vp);

      await signInClean("admin");
      const discovered = new Set<string>(adminRoutes);
      for (const route of adminRoutes) {
        await page.goto(route);
        await expect(page.locator("h1").first()).toBeVisible();
        expect(await page.getByRole("heading", { name: "Page not found" }).count()).toBe(0);
        const overflowInfo = await page.evaluate(() => {
          const vw = document.documentElement.clientWidth;
          const culprits = Array.from(document.querySelectorAll("*"))
            .map((el) => {
              const r = el.getBoundingClientRect();
              return { tag: el.tagName, cls: el.className, right: Math.round(r.right), width: Math.round(r.width) };
            })
            .filter((item) => item.right > vw + 2)
            .slice(0, 8);
          return { overflow: document.documentElement.scrollWidth - vw, culprits };
        });
        expect(
          overflowInfo.overflow,
          `${route} @ ${String(vp.width)}x${String(vp.height)} culprits=${JSON.stringify(overflowInfo.culprits)}`,
        ).toBeLessThanOrEqual(2);
        await expectNoA11yViolations(page);

        const hrefs = await page
          .locator("a[href^='/']")
          .evaluateAll((els) => els.map((el) => el.getAttribute("href") ?? "").filter(Boolean));
        for (const h of hrefs) {
          if (!h.startsWith("/api/") && !h.startsWith("/sign-in")) {
            discovered.add(h.split("#")[0] ?? h);
          }
        }
      }

      // Verify all links discovered in Admin views also resolve cleanly
      for (const h of discovered) {
        if (!adminRoutes.includes(h)) {
          await page.goto(h);
          expect(await page.getByRole("heading", { name: "Page not found" }).count()).toBe(0);
        }
      }

      // Sign in as Reviewer for the Review Queue
      await signInClean("reviewer");
      await page.goto("/review");
      await expect(page.locator("h1").first()).toBeVisible();
      expect(await page.getByRole("heading", { name: "Page not found" }).count()).toBe(0);
      await expectNoA11yViolations(page);

      // Sign in as Designer for course authoring, review, preview, export, and history routes
      await signInClean("designer");
      for (const route of courseRoutes) {
        await page.goto(route);
        await expect(page.locator("h1").first()).toBeVisible();
        expect(await page.getByRole("heading", { name: "Page not found" }).count()).toBe(0);
        const overflowInfo = await page.evaluate(() => {
          const vw = document.documentElement.clientWidth;
          const culprits = Array.from(document.querySelectorAll("*"))
            .map((el) => {
              const r = el.getBoundingClientRect();
              return { tag: el.tagName, cls: el.className, right: Math.round(r.right), width: Math.round(r.width) };
            })
            .filter((item) => item.right > vw + 2)
            .slice(0, 8);
          return { overflow: document.documentElement.scrollWidth - vw, culprits };
        });
        expect(
          overflowInfo.overflow,
          `${route} @ ${String(vp.width)}x${String(vp.height)} culprits=${JSON.stringify(overflowInfo.culprits)}`,
        ).toBeLessThanOrEqual(2);
        await expectNoA11yViolations(page);
      }
    }

    expect(consoleErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
  });
});
