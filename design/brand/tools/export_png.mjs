// Rasterise the brand SVGs to PNG with Chromium (Playwright from apps/web, Apache-2.0).
// Run from the repository root after `pnpm install` and `playwright install chromium`:
//   node design/brand/tools/export_png.mjs && python3 design/brand/tools/make_ico.py
import { mkdir, readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const brand = join(dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(join(brand, "../../apps/web/package.json"));
const { chromium } = require("@playwright/test");

// [source svg, output png, size in px]
const jobs = [
  ["app-icon/onebe-app-icon.svg", "app-icon/png/onebe-app-icon-1024.png", 1024],
  ["app-icon/onebe-app-icon.svg", "app-icon/png/onebe-app-icon-512.png", 512],
  ["app-icon/onebe-app-icon.svg", "app-icon/png/onebe-app-icon-192.png", 192],
  ["app-icon/onebe-app-icon-square.svg", "app-icon/png/apple-touch-icon-180.png", 180],
  ["favicon/favicon.svg", "favicon/png/favicon-48.png", 48],
  ["favicon/favicon.svg", "favicon/png/favicon-32.png", 32],
  ["favicon/favicon.svg", "favicon/png/favicon-16.png", 16],
];

const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 1 });
for (const [source, output, size] of jobs) {
  const svg = await readFile(join(brand, source), "utf8");
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(
    `<style>html,body{margin:0;background:transparent}svg{display:block;width:${size}px;height:${size}px}</style>${svg}`,
  );
  await mkdir(dirname(join(brand, output)), { recursive: true });
  await page.screenshot({ path: join(brand, output), omitBackground: true });
  console.log(`${output} (${size}px)`);
}
// The brand board, a one-page preview of the identity for review.
await page.setViewportSize({ width: 1600, height: 1000 });
await page.goto(pathToFileURL(join(brand, "tools/brand_board.html")).href);
await page.evaluate(() => document.fonts.ready);
await mkdir(join(brand, "preview"), { recursive: true });
await page.screenshot({ path: join(brand, "preview/brand-board.png"), fullPage: true });
console.log("preview/brand-board.png");
await browser.close();
