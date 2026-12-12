import { defineConfig, devices } from "@playwright/test";

const apiPort = Number(process.env.ONEBE_E2E_API_PORT ?? "8000");
const webPort = Number(process.env.ONEBE_E2E_WEB_PORT ?? "5173");

// Starts the real API (dev sign-in, test environment) and the Vite dev server, then drives the
// full journey in Chromium. CI runs the same command (.github/workflows/ci.yml).
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://localhost:${String(webPort)}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `uv run uvicorn onebe_api.main:app_factory --factory --port ${String(apiPort)}`,
      cwd: "../api",
      url: `http://localhost:${String(apiPort)}/health`,
      env: { ONEBE_ENV: "test", ONEBE_AUTH_MODE: "dev" },
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      command: `pnpm exec vite --port ${String(webPort)}`,
      url: `http://localhost:${String(webPort)}`,
      env: { ONEBE_API_PROXY: `http://localhost:${String(apiPort)}` },
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
});
