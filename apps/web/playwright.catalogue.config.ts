import { defineConfig, devices } from "@playwright/test";

const port = 6007;
// Local design reviews can write screenshots outside the repository (for example a scratch folder).
const snapshotDir = process.env.CATALOGUE_SNAPSHOT_DIR ?? "{testDir}/__screenshots__";

// Catalogue checks (ADR 0013): axe and one screenshot per story, against the static Storybook
// build (`pnpm build-storybook` first). Baselines are per platform; only the Linux ones are
// committed, because CI runs on ubuntu-24.04 and font rendering differs between systems.
export default defineConfig({
  testDir: "./catalogue",
  snapshotPathTemplate: `${snapshotDir}/{platform}/{arg}{ext}`,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never", outputFolder: "playwright-report-catalogue" }]] : "list",
  outputDir: "test-results-catalogue",
  // A missing baseline is written and that test passes (Playwright 1.65). CI therefore fails in a
  // separate step when new files appear under __screenshots__/linux/, and uploads them for review
  // (.github/workflows/ci.yml, "Visual regression").
  updateSnapshots: "missing",
  expect: {
    toHaveScreenshot: { animations: "disabled", caret: "hide", scale: "css" },
  },
  use: {
    baseURL: `http://localhost:${String(port)}`,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1280, height: 800 },
        deviceScaleFactor: 1,
        colorScheme: "light",
        reducedMotion: "reduce",
        locale: "en-IN",
        timezoneId: "Asia/Kolkata",
      },
    },
  ],
  webServer: {
    command: `pnpm exec vite preview --outDir storybook-static --port ${String(port)} --strictPort`,
    url: `http://localhost:${String(port)}/index.json`,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
