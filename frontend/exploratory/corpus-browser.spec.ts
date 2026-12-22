import { expect, test } from "@playwright/test";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

test("black-box corpus browser: ten separate document workflows", async ({ page }) => {
  const root = resolve("../test_corpus");
  const setup = JSON.parse(readFileSync(resolve(root, "actors.json"), "utf8"));
  const actor = setup.actors.foreign;
  const logs: string[] = [];
  const results: object[] = [];
  const screenshots = resolve("../docs/testing/screenshots");
  mkdirSync(screenshots, { recursive: true });
  page.on("pageerror", (error) => logs.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") logs.push(message.text());
  });
  page.on("requestfailed", (request) =>
    logs.push(
      request.method() + " " + new URL(request.url()).pathname + " " + request.failure()?.errorText,
    ),
  );
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  await page.goto(process.env.DOCUMIND_WEB_URL ?? "http://127.0.0.1:15173");
  await page.getByLabel("Email").fill(actor.email);
  await page.getByLabel("Password").fill(actor.password);
  await button("Sign in").click();
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  const count = page.getByText("Total documents", { exact: true }).locator("..").locator("dd");
  await expect(count).toHaveText(/^\d/);
  const before = Number((await count.innerText()).replaceAll(",", ""));
  let accepted = 0;
  for (const index of [401, 404, 405, 408, 409, 412, 413, 416, 417, 420]) {
    const name = "B" + index + ".pdf";
    const start = logs.length;
    let failure = "";
    let phase = "upload";
    try {
      await button("Documents").click();
      const chooser = page.waitForEvent("filechooser");
      await button("Browse files").click();
      await (await chooser).setFiles(resolve(root, "files", name));
      await expect(page.getByText("Document uploaded. Processing pending.", { exact: true })).toBeVisible({
        timeout: 20_000,
      });
      accepted++;
      phase = "review evidence";
      await expect(page.getByText(/page 1/i).first()).toBeVisible({ timeout: 55_000 });
      await expect(button("Confirm")).toBeVisible({ timeout: 50_000 });
      phase = "edit";
      const field = page
        .getByRole("region", { name: "Document review" })
        .locator("input:not([readonly])")
        .first();
      const previous = await field.inputValue();
      await field.fill(previous ? previous.slice(0, 225) + " QA" : "Fixture Supplies");
      await button("Save corrections").click();
      await expect(button("Confirm")).toBeEnabled();
      await button("Confirm").click();
      await expect(page.getByText("Status · confirmed")).toBeVisible();
      phase = "decision";
      if (index % 2) {
        await page.getByLabel("Comment or decision reason").fill("Synthetic QA decision");
        await button("Reject").click();
        await expect(page.getByText("Status · rejected")).toBeVisible();
      } else {
        await button("Approve").click();
        await expect(page.getByText("Status · approved")).toBeVisible();
      }
    } catch (error) {
      failure = String(error).split("\n").slice(0, 9).join(" ").slice(0, 480);
      await page
        .screenshot({ path: resolve(screenshots, "browser-" + index + ".png"), timeout: 7_000 })
        .catch(() => null);
    }
    results.push({ name, pass: !failure, phase, error: failure, console: logs.slice(start) });
    writeFileSync(resolve(root, "corpus-browser.json"), JSON.stringify(results, null, 2));
  }
  await button("Dashboard").click();
  await expect(count).toHaveText(/^\d/);
  const after = Number((await count.innerText()).replaceAll(",", ""));
  results.push({
    name: "Dashboard upload total",
    pass: after - before === accepted,
    before,
    after,
    accepted,
  });
  try {
    await button("Documents").click();
    const chooser = page.waitForEvent("filechooser");
    await button("Browse files").click();
    await (await chooser).setFiles(resolve(root, "files", "B401.pdf"));
    await expect(page.getByText("Document uploaded. Processing pending.", { exact: true })).toBeVisible({
      timeout: 20_000,
    });
    await expect(
      page
        .getByText(/duplicate/i)
        .filter({ hasText: /content|warning|match/i })
        .first(),
    ).toBeVisible({ timeout: 90_000 });
    results.push({ name: "Repeat exact invoice shows warning", pass: true });
  } catch (error) {
    await page
      .screenshot({ path: resolve(screenshots, "browser-duplicate.png") })
      .catch(() => null);
    results.push({
      name: "Repeat exact invoice shows warning",
      pass: false,
      error: String(error).slice(0, 300),
    });
  }
  writeFileSync(resolve(root, "corpus-browser.json"), JSON.stringify(results, null, 2));
});
