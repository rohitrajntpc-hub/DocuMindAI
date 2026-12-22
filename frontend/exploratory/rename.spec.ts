import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

test("a saved organization rename updates the switcher immediately", async ({ page }) => {
  const data = JSON.parse(readFileSync(resolve("../test_corpus/actors.json"), "utf8"));
  const actor = data.actors.foreign;
  await page.goto(process.env.DOCUMIND_WEB_URL ?? "http://127.0.0.1:15173");
  await page.getByLabel("Email").fill(actor.email);
  await page.getByLabel("Password").fill(actor.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  const newName = "QA Renamed " + Date.now();
  await page.getByLabel("Name", { exact: true }).fill(newName);
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect(page.getByText("Saved.", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("combobox", { name: "Organization" }).locator("option:checked"),
  ).toHaveText(newName, { timeout: 3_000 });
});
