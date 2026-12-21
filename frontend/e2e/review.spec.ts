import { expect, test } from "@playwright/test";

function invoicePdf(): Buffer {
  const text = [
    "INVOICE",
    "Vendor: Browser Test Vendor",
    "Invoice Number: E2E-100",
    "Invoice Date: 2026-01-01",
    "Description | Qty | Unit Price | Amount",
    "Paper | 2 | 50.00 | 100.00",
    "Subtotal: 100.00",
    "Tax Amount: 18.00",
    "Total: 118.00",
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

test("register, verify, upload, review and approve an invoice", async ({ page, request }) => {
  const email = `browser-${Date.now()}-${Math.random().toString(36).slice(2)}@example.com`;
  const password = "Browser workflow integration password";
  const mailUrl = process.env.DOCUMIND_MAIL_URL ?? "http://127.0.0.1:8025";
  await page.goto("/");
  await page.getByRole("link", { name: "Create an account" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Organization").fill("Browser test organization");
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create an account" }).click();
  await expect(page.getByText("Check your inbox for a verification link.")).toBeVisible();

  let token = "";
  await expect
    .poll(
      async () => {
        const response = await request.get(
          `${mailUrl}/api/v2/search?kind=to&query=${encodeURIComponent(email)}`,
        );
        if (!response.ok()) return "";
        const data = await response.json();
        const body = String(data.items?.[0]?.Content?.Body ?? data.items?.[0]?.Raw?.Data ?? "")
          .replace(/=\r?\n/g, "")
          .replaceAll("=3D", "=");
        token = body.match(/#token=([\w-]+)/)?.[1] ?? "";
        return token;
      },
      { timeout: 15_000 },
    )
    .not.toBe("");
  await page.goto(`/verify-email#token=${token}`);
  await page.getByRole("button", { name: "Verify your email" }).click();
  await expect(page.getByText("Email verified. You can sign in.")).toBeVisible();

  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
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
  await expect(page.getByText("Document uploaded.")).toBeVisible();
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
});
