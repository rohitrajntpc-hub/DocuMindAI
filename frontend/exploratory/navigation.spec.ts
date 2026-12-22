import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const url = process.env.DOCUMIND_WEB_URL ?? "http://127.0.0.1:15173";
const data = () => JSON.parse(readFileSync(resolve("../test_corpus/actors.json"), "utf8"));

async function login(page: Page, role: string) {
  const actor = data().actors[role];
  await page.goto(url);
  await page.getByLabel("Email").fill(actor.email);
  await page.getByLabel("Password").fill(actor.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
}

test("browser Back and Forward restore workspace navigation", async ({ page }) => {
  await login(page, "admin");
  for (const tab of ["Documents", "Analytics"]) {
    await page.getByRole("button", { name: tab, exact: true }).click();
    await expect(page.getByRole("heading", { name: tab, exact: true })).toBeVisible();
  }
  await page.goBack({ timeout: 8_000 });
  await expect(page.getByRole("heading", { name: "Documents", exact: true })).toBeVisible({
    timeout: 4_000,
  });
  await page.goForward({ timeout: 8_000 });
  await expect(page.getByRole("heading", { name: "Analytics", exact: true })).toBeVisible();
});

test("a document link reopens for the viewer and is denied to another workspace", async ({
  browser,
  page,
}) => {
  await login(page, "viewer");
  await page
    .getByRole("combobox", { name: "Organization" })
    .selectOption({ label: data().workspace });
  await page.getByRole("button", { name: "Documents", exact: true }).click();
  await page.getByRole("searchbox", { name: "Search documents" }).fill("B401.pdf");
  await page.getByRole("button", { name: "B401.pdf", exact: true }).click();
  await expect(page.getByRole("heading", { name: "B401.pdf", exact: true })).toBeVisible();
  const copied = page.url();
  expect(new URL(copied).searchParams.has("document")).toBe(true);
  for (const action of ["Approve", "Save corrections", "Browse files", "Delete document"]) {
    await expect(page.getByRole("button", { name: action, exact: true })).toHaveCount(0);
  }
  await page.reload();
  await expect(page.getByRole("heading", { name: "B401.pdf", exact: true })).toBeVisible();
  const context = await browser.newContext();
  try {
    const other = await context.newPage();
    await login(other, "foreign");
    await other.goto(copied);
    await expect(
      other.getByRole("alert").filter({ hasText: "access to this workspace" }),
    ).toBeVisible();
    await expect(other.getByRole("heading", { name: "B401.pdf", exact: true })).toHaveCount(0);
  } finally {
    await context.close();
  }
});
