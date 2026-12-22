import { test, expect, type Page } from "@playwright/test";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { resolve } from "node:path";

const root = resolve("../test_corpus");
const url = process.env.DOCUMIND_WEB_URL ?? "http://127.0.0.1:15173";
const account = () => JSON.parse(readFileSync(resolve(root, "actors.json"), "utf8")).actors.foreign;
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const expectedTitle = (page: Page, name: string) =>
  page.getByRole("heading", { name, exact: true });

test("exploratory safeguards with network interruption, tab close, and simulated idle", async ({
  page,
  context,
}) => {
  const cases: object[] = [];
  const folder = resolve("../docs/testing/human/follow-up");
  mkdirSync(folder, { recursive: true });
  const actor = account();
  const failures: string[] = [];
  const watch = (tab: Page) => {
    tab.on("requestfailed", (request) =>
      failures.push(
        request.method() +
          " " +
          new URL(request.url()).pathname +
          " " +
          request.failure()?.errorText,
      ),
    );
    tab.on("pageerror", (error) => failures.push(error.message));
    tab.on("response", (response) => {
      if (response.status() >= 400)
        failures.push(response.status() + " " + new URL(response.url()).pathname);
    });
  };
  watch(page);
  const step = async (tab: Page, name: string, expected: string, action: () => Promise<string>) => {
    const start = failures.length;
    let pass = true;
    let actual = "";
    try {
      actual = await action();
    } catch (error) {
      pass = false;
      actual = String(error).slice(0, 550);
    }
    const screenshot = name + ".png";
    await tab.screenshot({ path: resolve(folder, screenshot), timeout: 8_000 }).catch(() => null);
    cases.push({
      name,
      expected,
      pass,
      actual,
      screenshot: "human/follow-up/" + screenshot,
      issues: failures.slice(start),
    });
    writeFileSync(resolve(root, "human-follow-up.json"), JSON.stringify(cases, null, 2));
  };
  async function signIn() {
    await page.goto(url);
    await page.getByLabel("Email").fill(actor.email);
    await page.getByLabel("Password").fill(actor.password);
    await button(page, "Sign in").click();
    await expect(expectedTitle(page, "Dashboard")).toBeVisible();
  }
  async function choose(tab: Page, path: string) {
    const selection = tab.waitForEvent("filechooser");
    await button(tab, "Browse files").click();
    await (await selection).setFiles(resolve(root, "files", path));
  }
  await signIn();
  await button(page, "Documents").click();
  await step(page, "empty-file", "A zero-byte PDF shows a size error", async () => {
    await choose(page, "empty.pdf");
    await expect(page.getByRole("alert")).toContainText(/non-empty/i);
    return "Empty PDF blocked by the visible chooser workflow.";
  });
  for (const close of [false, true]) {
    const tab = await context.newPage();
    watch(tab);
    await tab.goto(url);
    await button(tab, "Documents").click();
    const session = await context.newCDPSession(tab);
    await session.send("Network.enable");
    await session.send("Network.emulateNetworkConditions", {
      offline: false,
      latency: 400,
      downloadThroughput: 400_000 / 8,
      uploadThroughput: 400_000 / 8,
      connectionType: "cellular3g",
    });
    await step(
      page,
      close ? "close-during-upload" : "refresh-during-upload",
      "Leaving mid-transfer preserves the session and offers another upload",
      async () => {
        await choose(tab, "slow-transfer.pdf");
        await expect(tab.getByRole("progressbar", { name: "Upload progress" })).toBeVisible();
        const address = tab.url();
        if (close) await tab.close();
        else await tab.reload();
        if (!close) await expect(button(tab, "Browse files")).toBeVisible();
        await page.goto(address);
        await expect(button(page, "Browse files")).toBeVisible();
        await page.getByRole("searchbox", { name: "Search documents" }).fill("slow-transfer.pdf");
        await expect(page.getByText("No documents found.")).toBeVisible();
        return "Slow 3G transfer showed progress before interruption. No matching completed upload was visible after reopening.";
      },
    );
    await tab.close().catch(() => null);
  }
  await step(
    page,
    "simulated-idle",
    "Browser timer refresh preserves the workspace after simulated idle",
    async () => {
      await page.clock.install();
      await page.goto(url);
      await expect(expectedTitle(page, "Dashboard")).toBeVisible();
      const refresh = page.waitForResponse(
        (response) => new URL(response.url()).pathname === "/api/auth/refresh" && response.ok(),
      );
      await page.clock.fastForward(15 * 60_000);
      await refresh;
      await button(page, "Settings").click();
      await expect(expectedTitle(page, "Settings")).toBeVisible();
      return "Fifteen browser-clock minutes triggered a successful refresh. Server-side token expiry was not advanced.";
    },
  );
  await step(
    page,
    "five-confirm-clicks",
    "Rapid repeat clicks record one confirmation",
    async () => {
      await button(page, "Documents").click();
      await choose(page, "human-repeat-original.pdf");
      const confirm = button(page, "Confirm");
      await expect(confirm).toBeEnabled({ timeout: 60_000 });
      await confirm.scrollIntoViewIfNeeded();
      const position = await confirm.boundingBox();
      if (!position) throw new Error("Confirm button is outside the viewport");
      const session = await context.newCDPSession(page);
      const x = position.x + position.width / 2;
      const y = position.y + position.height / 2;
      for (let click = 0; click < 5; click++) {
        await session.send("Input.dispatchMouseEvent", {
          type: "mousePressed",
          x,
          y,
          button: "left",
          clickCount: 1,
        });
        await session.send("Input.dispatchMouseEvent", {
          type: "mouseReleased",
          x,
          y,
          button: "left",
          clickCount: 1,
        });
      }
      await session.detach();
      await expect(page.getByText("Status · confirmed")).toBeVisible();
      await expect(page.getByRole("listitem").filter({ hasText: /^confirmed ·/i })).toHaveCount(1);
      return "Five browser mouse clicks yielded one confirmation entry.";
    },
  );
  await step(
    page,
    "same-bytes-different-name",
    "Renaming a file still results in a duplicate warning",
    async () => {
      await button(page, "Documents").click();
      await choose(page, "human-repeat-alias.pdf");
      await expect(
        page.getByText(/Duplicate warning.*Identical document content/i).first(),
      ).toBeVisible({ timeout: 65_000 });
      return "The Review panel reported identical content for the differently named file.";
    },
  );
});
