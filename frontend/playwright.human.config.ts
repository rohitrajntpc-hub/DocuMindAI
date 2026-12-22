import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./exploratory",
  timeout: 45 * 60_000,
  expect: { timeout: 12_000 },
  workers: 1,
  use: {
    headless: false,
    actionTimeout: 9_000,
    navigationTimeout: 15_000,
    viewport: { width: 1280, height: 800 },
    launchOptions: { slowMo: 400, executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
  },
});
