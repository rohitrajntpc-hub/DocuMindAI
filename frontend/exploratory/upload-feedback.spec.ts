import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

test("distinguishes upload acceptance from failed PDF processing", async ({ page }) => {
  const root = resolve("../test_corpus");
  const { email, password } = JSON.parse(
    readFileSync(resolve(root, "actors.json"), "utf8"),
  ).actors.foreign;
  await page.goto(process.env.DOCUMIND_WEB_URL ?? "http://127.0.0.1:15173");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Documents", exact: true }).click();
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Browse files", exact: true }).click();
  await (await chooser).setFiles(resolve(root, "files/corrupt.pdf"));
  await expect(page.getByText("Document uploaded. Processing pending.", { exact: true })).toBeVisible();
  await expect(page.getByText("Status · failed", { exact: true })).toBeVisible({
    timeout: 50_000,
  });
});
