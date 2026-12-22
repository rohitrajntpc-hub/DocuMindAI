import { test, expect, type Page, type BrowserContext } from "@playwright/test";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve, dirname } from "node:path";

const url = process.env.DOCUMIND_WEB_URL ?? "http://127.0.0.1:15173";
const mail = process.env.DOCUMIND_MAIL_URL ?? "http://127.0.0.1:18025";
const corpus = resolve("../test_corpus");
const images = resolve("../docs/testing/human");
const scenarios = [
  "01-new-user",
  "02-accountant",
  "03-mistakes",
  "04-finance",
  "05-viewer",
  "06-tenant",
  "07-two-tabs",
  "08-keyboard",
  "09-mobile",
  "10-network",
  "11-preferences",
  "12-reports",
  "13-session",
];
type Entry = {
  scenario: string;
  step: string;
  expected: string;
  actual: string;
  status: string;
  screenshot?: string;
  issues: string[];
};
type Actor = { email: string; password: string };
const rows: Entry[] = [];
const id = Date.now().toString(36);
const actors = Object.fromEntries(
  ["admin", "accountant", "viewer", "finance", "foreign"].map((role) => [
    role,
    { email: "qa-" + role + "-" + id + "@example.com", password: "Synthetic UI testing " + id },
  ]),
) as Record<string, Actor>;
const workspace = "Rohit QA Workspace";
const file = (name: string) => resolve(corpus, "files", name);
const heading = (page: Page, name: string) => page.getByRole("heading", { name, exact: true });
const btn = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

function log(page: Page) {
  const events: string[] = [];
  const location = (address: string) => {
    const parsed = new URL(address, url);
    return parsed.pathname.replace(/\b[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}\b/gi, "<id>");
  };
  page.on("pageerror", (error) => events.push("pageerror " + error.message));
  page.on("console", (message) => {
    if (message.type() === "error") events.push("console " + message.text());
  });
  page.on("requestfailed", (request) =>
    events.push(
      "requestfailed " +
        request.method() +
        " " +
        location(request.url()) +
        " " +
        request.failure()?.errorText,
    ),
  );
  page.on("response", (response) => {
    if (response.status() >= 400)
      events.push(
        response.status() + " " + response.request().method() + " " + location(response.url()),
      );
  });
  return events;
}
const activity = new WeakMap<Page, string[]>();
function auditPage(page: Page) {
  if (!activity.has(page)) activity.set(page, log(page));
  return page;
}

async function step(
  page: Page,
  scenario: number,
  name: string,
  expected: string,
  action: () => Promise<string | void>,
) {
  const group = scenarios[scenario - 1];
  const key =
    (rows.filter((row) => row.scenario === group).length + 1).toString().padStart(2, "0") +
    "-" +
    name;
  const issues = activity.get(page) ?? [];
  const start = issues.length;
  let result: Entry;
  try {
    const actual = await action();
    result = {
      scenario: group,
      step: name,
      expected,
      actual: actual ?? "Observed expected UI",
      status: "PASS",
      issues: [],
    };
  } catch (error) {
    result = {
      scenario: group,
      step: name,
      expected,
      actual: String(error).split("\n").slice(0, 9).join(" ").slice(0, 550),
      status: "FAIL",
      issues: [],
    };
  }
  try {
    const screenshot = resolve(images, group, key + ".png");
    mkdirSync(dirname(screenshot), { recursive: true });
    await page.screenshot({ path: screenshot, timeout: 8_000 });
    result.screenshot = "human/" + group + "/" + key + ".png";
  } catch {
    result.actual += " (screenshot unavailable)";
  }
  result.issues = issues.slice(start);
  rows.push(result);
  writeFileSync(resolve(corpus, "human.json"), JSON.stringify(rows, null, 2));
  return result.status === "PASS";
}

async function nav(page: Page, name: string) {
  const navigation = page.getByRole("navigation", { name: "Workspace views" });
  if (!(await navigation.isVisible())) await btn(page, "Toggle navigation").click();
  await navigation.getByRole("button", { name, exact: true }).click();
  await expect(heading(page, name)).toBeVisible();
}

async function signIn(page: Page, actor: Actor) {
  await page.goto(url);
  await page.getByLabel("Email").fill(actor.email);
  await page.getByLabel("Password").fill(actor.password);
  await btn(page, "Sign in").click();
  await expect(heading(page, "Dashboard")).toBeVisible({ timeout: 25_000 });
}

async function register(page: Page, inbox: Page, actor: Actor) {
  await page.goto(url);
  await page.getByRole("link", { name: "Create an account" }).click();
  await page.getByLabel("Email").fill(actor.email);
  await page.getByLabel("Password").fill(actor.password);
  await btn(page, "Create an account").click();
  await expect(page.getByText(/Check your inbox/)).toBeVisible();
  await inbox.goto(mail);
  const message = inbox.getByText(actor.email, { exact: false }).first();
  await expect(message).toBeVisible({ timeout: 20_000 });
  await message.click();
  const content = inbox.locator("body");
  await expect(content).toContainText(/verify-email/, { timeout: 15_000 });
  const visible = await content.innerText();
  const verification = visible.match(/https?:\/\/[^\s<>]+\/verify-email#token=[\w-]+/)?.[0];
  if (!verification || new URL(verification).origin !== new URL(url).origin)
    throw Error("No visible verification URL for the QA app");
  const link = inbox.getByRole("link", { name: verification });
  if (await link.count()) {
    await link.click();
    if (inbox.url() !== verification) await page.goto(verification);
    else {
      await btn(inbox, "Verify your email").click();
      await expect(inbox.getByText(/Email verified/)).toBeVisible();
      return;
    }
  } else {
    await page.goto(verification);
  }
  await btn(page, "Verify your email").click();
  await expect(page.getByText(/Email verified/)).toBeVisible();
}

async function choose(page: Page, name: string) {
  const picker = page.waitForEvent("filechooser");
  await btn(page, "Browse files").click();
  await (await picker).setFiles(file(name));
}
async function record(page: Page, name: string) {
  await btn(page, name).first().click();
  await expect(heading(page, name)).toBeVisible();
}
async function org(page: Page) {
  await page.getByRole("combobox", { name: "Organization" }).selectOption({ label: workspace });
}
async function newPage(context: BrowserContext) {
  return auditPage(await context.newPage());
}

test("human exploratory walkthrough via visible browser UI", async ({ browser }) => {
  const adminContext = await browser.newContext();
  const admin = await newPage(adminContext);
  const inbox = await newPage(adminContext);
  const others: Record<string, Page> = {};
  await step(
    admin,
    1,
    "malformed-email",
    "Invalid email and weak password have understandable validation",
    async () => {
      await admin.goto(url);
      await admin.getByRole("link", { name: "Create an account" }).click();
      await admin.getByLabel("Email").fill("not-an-email");
      await admin.getByLabel("Password").pressSequentially("short");
      await btn(admin, "Create an account").click();
      expect(
        await admin
          .getByLabel("Email")
          .evaluate((node: HTMLInputElement) => node.validity.typeMismatch),
      ).toBe(true);
      await admin.getByLabel("Email").fill(actors.admin.email);
      await btn(admin, "Create an account").click();
      expect(
        await admin
          .getByLabel("Password")
          .evaluate((node: HTMLInputElement) => node.validity.tooShort),
      ).toBe(true);
      return "Browser blocked both inputs.";
    },
  );
  const registered = await step(
    admin,
    1,
    "verify-email",
    "Signup email arrives and a visible MailHog link verifies account",
    async () => {
      await register(admin, inbox, actors.admin);
    },
  );
  if (!registered) return;
  await step(
    admin,
    1,
    "organize",
    "Verified admin logs in and can name the workspace in Settings",
    async () => {
      await signIn(admin, actors.admin);
      await nav(admin, "Settings");
      await admin.getByLabel("Name", { exact: true }).fill(workspace);
      await btn(admin, "Save settings").click();
      await expect(admin.getByText("Saved.", { exact: true })).toBeVisible();
    },
  );

  for (const role of ["accountant", "viewer", "finance", "foreign"]) {
    const context = await browser.newContext();
    const page = await newPage(context);
    others[role] = page;
    const ok = await step(
      page,
      1,
      "create-" + role,
      "New role holder can register and verify using MailHog UI",
      async () => register(page, inbox, actors[role]),
    );
    if (ok && role !== "foreign") {
      await admin.bringToFront();
      await step(
        admin,
        1,
        "assign-" + role,
        "Admin can assign a role to a previously verified account",
        async () => {
          await btn(admin, "Members").click();
          await admin.getByLabel("Verified account email").fill(actors[role].email);
          await admin
            .locator("select[name=role]")
            .selectOption(role === "finance" ? "finance_manager" : role);
          await btn(admin, "Save membership").click();
          await expect(admin.getByRole("cell", { name: actors[role].email })).toBeVisible();
          return "Role assigned after the other person created and verified an account.";
        },
      );
    }
  }
  writeFileSync(resolve(corpus, "actors.json"), JSON.stringify({ actors, workspace }, null, 2));
  const accountant = others.accountant,
    finance = others.finance,
    viewer = others.viewer,
    foreign = others.foreign;
  const opened = await step(
    accountant,
    2,
    "first-upload",
    "Accountant can switch workspace and upload through the file chooser",
    async () => {
      await signIn(accountant, actors.accountant);
      await org(accountant);
      await nav(accountant, "Documents");
      const started = Date.now();
      await choose(accountant, "B401.pdf");
      await expect(accountant.getByText("Document uploaded. Processing pending.", { exact: true })).toBeVisible({
        timeout: 30_000,
      });
      await expect(btn(accountant, "Confirm")).toBeVisible({ timeout: 70_000 });
      return (
        "Upload reached review in " +
        ((Date.now() - started) / 1000).toFixed(1) +
        " seconds; progress visibility during transfer was not measured."
      );
    },
  );
  if (opened)
    await step(
      accountant,
      2,
      "review-correction",
      "Review exposes evidence and an edited amount can be corrected before submitting",
      async () => {
        await expect(accountant.getByText(/page 1/i).first()).toBeVisible();
        const review = accountant.getByRole("region", { name: "Document review" });
        const field = review.getByLabel("total", { exact: false }).filter({ visible: true }).last();
        const prior = await field.inputValue();
        await field.fill("0.01");
        await field.fill(prior);
        await btn(accountant, "Save corrections").click();
        await expect(btn(accountant, "Confirm")).toBeEnabled();
        await btn(accountant, "Confirm").click();
        await expect(accountant.getByText("Status · confirmed")).toBeVisible();
      },
    );
  await step(
    accountant,
    2,
    "drop-upload",
    "Dropping a local PDF highlights the drop area and uploads it",
    async () => {
      await nav(accountant, "Documents");
      const data = await accountant.evaluateHandle(
        (bytes: number[]) => {
          const transfer = new DataTransfer();
          transfer.items.add(
            new File([new Uint8Array(bytes)], "drop-fixture.pdf", { type: "application/pdf" }),
          );
          return transfer;
        },
        Array.from(readFileSync(file("B404.pdf"))),
      );
      const zone = accountant.locator(".drop-zone");
      await zone.dispatchEvent("dragover", { dataTransfer: data });
      await expect(zone).toHaveClass(/drag-active/);
      await zone.dispatchEvent("drop", { dataTransfer: data });
      await expect(accountant.getByText("Document uploaded. Processing pending.", { exact: true })).toBeVisible();
      return "Browser DataTransfer drag/drop dispatched against the actual drop area.";
    },
  );

  for (const [name, expected] of [
    ["plain.txt", "type"],
    ["invalid-type.pdf", "type"],
    ["oversize.pdf", "size"],
    ["corrupt.pdf", "processing"],
    ["locked.pdf", "processing"],
  ]) {
    await step(
      accountant,
      3,
      "file-" + name.split(".")[0],
      "Invalid file gives clear " + expected + " feedback",
      async () => {
        await nav(accountant, "Documents");
        await choose(accountant, name);
        if (expected === "processing")
          await expect(accountant.getByText(/failed|encrypted|corrupted/i).last()).toBeVisible({
            timeout: 50_000,
          });
        else await expect(accountant.getByRole("alert").first()).toBeVisible();
      },
    );
  }
  await step(
    accountant,
    3,
    "history-navigation",
    "Browser Back restores the preceding workspace page",
    async () => {
      await nav(accountant, "Documents");
      await nav(accountant, "Analytics");
      await accountant.goBack({ timeout: 8_000 });
      await expect(heading(accountant, "Documents")).toBeVisible({ timeout: 4_000 });
    },
  );
  await step(
    finance,
    4,
    "review-decisions",
    "Finance can open the queue, sees rejection blocked without a reason, and can approve",
    async () => {
      await signIn(finance, actors.finance);
      await org(finance);
      await nav(finance, "Approval Center");
      await record(finance, "B401.pdf");
      await expect(btn(finance, "Reject")).toBeDisabled();
      await btn(finance, "Approve").click();
      await expect(finance.getByText("Status · approved")).toBeVisible();
    },
  );
  await step(
    viewer,
    5,
    "permissions",
    "Viewer can browse and lacks upload, approval and delete actions",
    async () => {
      await signIn(viewer, actors.viewer);
      await org(viewer);
      await expect(btn(viewer, "Approval Center")).toHaveCount(0);
      for (const tab of ["Documents", "Invoices", "Purchasing", "Analytics", "Settings"])
        await nav(viewer, tab);
      await nav(viewer, "Documents");
      await record(viewer, "B401.pdf");
      for (const button of ["Browse files", "Delete document", "Approve", "Save corrections"])
        await expect(btn(viewer, button)).toHaveCount(0);
    },
  );
  await step(
    foreign,
    6,
    "copy-document-location",
    "Another tenant entering the copied document URL gets a clear access message",
    async () => {
      await signIn(foreign, actors.foreign);
      const address = viewer.url();
      if (address === url + "/")
        throw Error(
          "Opening a document left the address at the app root. The UI provides no document deep link to copy.",
        );
      await foreign.goto(address);
      await expect(foreign.getByText(/permission denied|not found/i)).toBeVisible();
    },
  );
  await step(
    finance,
    7,
    "open-same-document-two-tabs",
    "A reviewer can open an already selected document in a second tab",
    async () => {
      const tab = await newPage(finance.context());
      await tab.goto(finance.url());
      await expect(heading(tab, "B401.pdf")).toBeVisible({ timeout: 5_000 });
    },
  );
  await step(
    admin,
    8,
    "tab-focus",
    "Keyboard Tab reaches the skip link with visible focus",
    async () => {
      await admin.reload();
      await expect(heading(admin, "Dashboard")).toBeVisible();
      await admin.keyboard.press("Tab");
      await expect(admin.getByRole("link", { name: "Skip to content" })).toBeFocused();
      await admin.keyboard.press("Enter");
      expect(await admin.evaluate(() => location.hash)).toBe("#workspace-content");
    },
  );
  for (const [width, height] of [
    [390, 844],
    [768, 1024],
  ]) {
    await step(
      admin,
      9,
      "viewport-" + width,
      "Mobile navigation and document list fit within viewport",
      async () => {
        await admin.setViewportSize({ width, height });
        await nav(admin, "Documents");
        expect(
          await admin.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
        ).toBe(true);
        if (await btn(admin, "B401.pdf").count()) await record(admin, "B401.pdf");
        expect(
          await admin.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
        ).toBe(true);
      },
    );
  }
  await admin.setViewportSize({ width: 1280, height: 800 });
  await step(
    admin,
    10,
    "offline-upload",
    "Offline upload shows a readable error and retry works online",
    async () => {
      await nav(admin, "Documents");
      await admin.context().setOffline(true);
      try {
        await choose(admin, "B408.pdf");
        await expect(admin.getByRole("alert")).toContainText(/interrupted|failed/i);
      } finally {
        await admin.context().setOffline(false);
      }
      await choose(admin, "B408.pdf");
      await expect(admin.getByText("Document uploaded. Processing pending.", { exact: true })).toBeVisible();
    },
  );
  await step(
    admin,
    11,
    "theme-and-saved-setting",
    "Dark theme and threshold persist across reload",
    async () => {
      const theme = admin.getByRole("combobox", { name: "Color theme" });
      await theme.selectOption("dark");
      await admin.reload();
      await expect(theme).toHaveValue("dark");
      await nav(admin, "Settings");
      await btn(admin, "Approvals").click();
      const threshold = admin.getByLabel("Invoice approval threshold");
      await threshold.fill("500.00");
      await btn(admin, "Save approval policy").click();
      await expect(admin.getByText("Saved.", { exact: true })).toBeVisible();
      await admin.reload();
      await nav(admin, "Settings");
      await btn(admin, "Approvals").click();
      await expect(threshold).toHaveValue("500.00");
      await theme.selectOption("light");
    },
  );
  await step(
    admin,
    12,
    "report-downloads",
    "CSV and PDF download via the Settings UI",
    async () => {
      await nav(admin, "Settings");
      await btn(admin, "Reports").click();
      for (const ext of ["CSV", "PDF"]) {
        const download = admin.waitForEvent("download");
        await btn(admin, "Download " + ext).click();
        const saved = await download;
        const p = resolve(corpus, "report." + ext.toLowerCase());
        await saved.saveAs(p);
        const bytes = readFileSync(p);
        expect(bytes.length).toBeGreaterThan(10);
        if (ext === "PDF") expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
        else expect(bytes.toString()).toMatch(/invoice|document/i);
      }
      await nav(admin, "Audit Log");
      await expect(admin.getByRole("table")).toBeVisible();
      return "Both artifacts downloaded and validated at the format level. Audit table visible.";
    },
  );
  await step(
    admin,
    13,
    "logout-back",
    "Back after logout does not display the authenticated dashboard",
    async () => {
      await admin.getByLabel("Account menu").click();
      await btn(admin, "Sign out").click();
      await expect(heading(admin, "Sign in")).toBeVisible();
      await admin.goBack({ timeout: 6_000 }).catch(() => null);
      await expect(heading(admin, "Dashboard")).toHaveCount(0);
    },
  );
});
