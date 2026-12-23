import { expect, type Page, test } from "@playwright/test";
import { join } from "node:path";

function invoicePdf(unclassified = false): Buffer {
  const text = [
    unclassified ? "BILLING SUMMARY" : "INVOICE",
    "Vendor: Browser Test Vendor",
    unclassified ? "Reference: E2E-100" : "Invoice Number: E2E-100",
    "Invoice Date: 2026-01-01",
    "Description | Qty | Unit Price | Amount",
    "Paper | 2 | 50.00 | 100.00",
    "Subtotal: 100.00",
    "Tax Amount: 18.00",
    unclassified ? "Total: 119.00" : "Total: 118.00",
    "Currency: INR",
  ];
  const stream =
    "BT /F1 13 Tf 70 730 Td " +
    text.map((line, index) => `${index ? "0 -20 Td " : ""}(${line}) Tj`).join(" ") +
    " ET";
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`,
  ];
  let pdf = "%PDF-1.4\n";
  const offsets = objects.map((object, i) => {
    const offset = Buffer.byteLength(pdf);
    pdf += `${i + 1} 0 obj\n${object}\nendobj\n`;
    return String(offset).padStart(10, "0") + " 00000 n \n";
  });
  const xref = Buffer.byteLength(pdf);
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.join("")}`;
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf);
}

async function signUpAndSignBackIn(page: Page): Promise<string> {
  const email = `browser-${Date.now()}-${Math.random().toString(36).slice(2)}@example.com`;
  const password = "Browser workflow integration password";
  await page.goto("/");
  await page.getByRole("link", { name: "Create an account" }).click();
  await expect(page.getByLabel("Organization")).toHaveCount(0);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create an account" }).click();
  const workspace = page.getByRole("heading", { name: "Dashboard" });
  await expect(workspace).toBeVisible();

  await page.getByLabel("Account menu").click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(workspace).toBeVisible();
  await page.getByLabel("Account menu").click();
  await expect(page.getByText(email, { exact: true })).toBeVisible();
  await page.getByLabel("Account menu").click();
  return email;
}

test("sign up and sign back in using email and password", async ({ page }) => {
  await signUpAndSignBackIn(page);
});

test("sign up, sign in, upload, review and approve an invoice", async ({ page, request }) => {
  const email = await signUpAndSignBackIn(page);
  const mailUrl = process.env.DOCUMIND_MAIL_URL ?? "http://127.0.0.1:8025";
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  const emailAlerts = page.getByRole("checkbox", { name: /Email me when a document/ });
  await emailAlerts.click();
  await expect(page.getByText("Saved.", { exact: true })).toBeVisible();
  await expect(emailAlerts).toBeChecked();
  await page.getByRole("button", { name: "Documents", exact: true }).click();
  await page.locator('input[type="file"]').first().setInputFiles({
    name: "browser-test-invoice.pdf",
    mimeType: "application/pdf",
    buffer: invoicePdf(),
  });
  await expect(page.getByText("Document uploaded. Processing pending.")).toBeVisible();
  const edit = page.getByRole("button", { name: "Confirm", exact: true });
  await expect(edit).toBeVisible({ timeout: 65_000 });
  await edit.click();
  await page.getByRole("button", { name: "Approval Center" }).click();
  await page.getByRole("button", { name: "browser-test-invoice.pdf" }).click();
  const approve = page.getByRole("button", { name: "Approve", exact: true });
  await expect(approve).toBeEnabled({ timeout: 25_000 });
  await approve.click({ timeout: 15_000 });
  await expect(page.getByText("Status · approved")).toBeVisible();
  const register = page.waitForResponse((response) => response.url().includes("/invoices?"));
  await page.getByRole("button", { name: "Invoices", exact: true }).click();
  const registerResponse = await register;
  const items = (await registerResponse.json()) as {
    items: { document_id: string; number: string }[];
  };
  const invoice = items.items.find((item) => item.number === "E2E-100");
  expect(invoice).toBeDefined();
  const linesUrl = new URL(registerResponse.url());
  linesUrl.pathname += `/${invoice?.document_id}/lines`;
  linesUrl.search = "";
  const authorization = await registerResponse.request().headerValue("authorization");
  const lines = await request.get(linesUrl.toString(), {
    headers: { Authorization: authorization ?? "" },
  });
  expect(lines.ok()).toBe(true);
  expect(await lines.json()).toMatchObject([
    { description: "Paper", unit_price: "50.00", line_total: "100.00" },
  ]);
  const record = page.getByRole("row").filter({ hasText: "browser-test-invoice.pdf" });
  await expect(record).toContainText("E2E-100");
  await expect(record).toContainText("INR 118.00");
  await expect(record).toContainText("approved");
  await expect
    .poll(
      async () => {
        const response = await request.get(
          `${mailUrl}/api/v2/search?kind=to&query=${encodeURIComponent(email)}`,
        );
        if (!response.ok()) return false;
        const mailbox = (await response.json()) as {
          items: { Content: { Headers: { Subject?: string[] }; Body: string } }[];
        };
        return mailbox.items.some(
          ({ Content }) =>
            Content.Headers.Subject?.includes("DocuMind document decision") &&
            Content.Body.includes("was approved"),
        );
      },
      { timeout: 50_000 },
    )
    .toBe(true);
  await page.getByRole("button", { name: "Dashboard", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Local extraction reasons" })).toBeVisible();
  await expect(page.getByText("opt in off", { exact: true })).toBeVisible();

  const screenshotDir = process.env.DOCUMIND_SCREENSHOTS;
  if (screenshotDir) {
    await expect(page.getByRole("heading", { name: "Recent documents" })).toBeVisible();
    await expect(page.getByRole("button", { name: "browser-test-invoice.pdf" })).toBeVisible();
    await page.getByRole("combobox", { name: "Color theme" }).selectOption("light");
    for (const [width, height] of [
      [360, 900],
      [768, 1000],
      [1280, 900],
    ]) {
      await page.setViewportSize({ width, height });
      await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
      if (width === 360) {
        const menu = page.getByRole("button", { name: "Toggle navigation" });
        await expect(menu).toHaveAttribute("aria-expanded", "false");
        await menu.click();
        await expect(page.getByRole("navigation", { name: "Workspace views" })).toBeVisible();
        await menu.click();
      }
      const fits = await page.evaluate(
        () => document.documentElement.scrollWidth === window.innerWidth,
      );
      expect(fits).toBe(true);
      await page.screenshot({
        path: join(screenshotDir, "dashboard-" + width + ".png"),
        fullPage: true,
        animations: "disabled",
      });
    }
  }
});

test("unclassified upload remains in review with arithmetic findings", async ({ page }) => {
  await signUpAndSignBackIn(page);
  await page.getByRole("button", { name: "Documents", exact: true }).click();
  await page.locator('input[type="file"]').first().setInputFiles({
    name: "unclassified-billing.pdf",
    mimeType: "application/pdf",
    buffer: invoicePdf(true),
  });
  await expect(page.getByText("Unclassified, needs human review.", { exact: true })).toBeVisible({
    timeout: 65_000,
  });
  await expect(page.getByText("Subtotal plus tax differs from the invoice total.")).toBeVisible();
  await page.getByLabel("Queue", { exact: true }).selectOption("needs_review");
  await expect(page.getByRole("row").filter({ hasText: "unclassified-billing.pdf" })).toBeVisible();
  await page.getByRole("button", { name: "Invoices", exact: true }).click();
  await expect(page.getByRole("row").filter({ hasText: "unclassified-billing.pdf" })).toHaveCount(0);
});
