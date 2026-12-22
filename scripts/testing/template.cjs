const { readFileSync, writeFileSync } = require("node:fs");
const { createHash } = require("node:crypto");
const { resolve } = require("node:path");
const { chromium } = require(resolve("frontend/node_modules/playwright"));
const root = resolve("test_corpus");

async function main() {
  const license = readFileSync(resolve(root, "sparksuite-license.txt"), "utf8");
  if (!license.includes("MIT License")) throw new Error("Expected the upstream MIT notice");
  const original = readFileSync(resolve(root, "sparksuite-template.html"), "utf8");
  const css = original.match(/<style>[\s\S]*?<\/style>/)?.[0];
  const start = original.indexOf('<div class="invoice-box">');
  const end = original.indexOf("</body>");
  if (!css || start < 0 || end <= start) throw new Error("Unexpected template markup");
  const sample = original
    .slice(start, end)
    .replace(/<img[^>]*>/g, "INVOICE")
    .replace("Sparksuite, Inc.", "Vendor: Fictitious Template Supply")
    .replace("12345 Sunny Road", "Training Address")
    .replace("Sunnyville, TX 12345", "Synthetic only")
    .replace("Acme Corp.", "Fictitious Buyer")
    .replace("John Doe", "Training Account")
    .replace("john@example.com", "buyer@example.com");
  const browser = await chromium.launch({
    headless: true, executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  });
  try {
    const page = await browser.newPage({ offline: true });
    await page.setContent("<html><head>" + css + "</head><body>" + sample + "</body></html>");
    const file = "files/github-template.pdf";
    await page.pdf({ path: resolve(root, file), format: "A4" });
    const record = {
      id: "github-template", file, source: "Sparksuite MIT template", kind: "invoice",
      mode: "digital", language: "English",
      sha256: createHash("sha256").update(readFileSync(resolve(root, file))).digest("hex"),
      ground_truth: {
        vendor_name: "Fictitious Template Supply", invoice_number: "123",
        invoice_date: "2023-01-01", due_date: "2023-02-01", total: "385.00",
        line_item_count: 3, line_item_totals: ["300.00","75.00","10.00"],
      },
    };
    writeFileSync(resolve(root, "supplement.json"), JSON.stringify([record], null, 2));
  } finally {
    await browser.close();
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1; });
