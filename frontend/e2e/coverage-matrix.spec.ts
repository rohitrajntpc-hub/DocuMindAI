import { readFileSync } from "node:fs";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const payload = readFileSync(new URL("../../samples/demo-invoice.pdf", import.meta.url));
const password = "Synthetic browser workflow password";
const mail = process.env.DOCUMIND_MAIL_URL ?? "http://127.0.0.1:8025";

async function account(request: APIRequestContext, label: string) {
  const email = `matrix-${label}-${crypto.randomUUID()}@example.com`;
  const signUp = await request.post("/api/auth/register", {
    data: { email, password, organization: `Fixture ${label}` },
  });
  expect(await signUp.json()).toEqual({ status: "accepted" });
  let token = "";
  await expect
    .poll(
      async () => {
        const inbox = await request.get(
          `${mail}/api/v2/search?kind=to&query=${encodeURIComponent(email)}`,
        );
        if (!inbox.ok()) return "";
        const result = (await inbox.json()) as {
          items?: { Content?: { Body?: string }; Raw?: { Data?: string } }[];
        };
        const body = String(result.items?.[0]?.Content?.Body ?? result.items?.[0]?.Raw?.Data ?? "")
          .replace(/=\r?\n/g, "")
          .replaceAll("=3D", "=");
        token = body.match(/#token=([\w-]+)/)?.[1] ?? "";
        return token;
      },
      { timeout: 20_000 },
    )
    .not.toBe("");
  const verification = await request.post("/api/auth/verify-email", { data: { token } });
  expect(await verification.json()).toEqual({ status: "verified" });
  const login = await request.post("/api/auth/login", { data: { email, password } });
  expect(login.ok()).toBe(true);
  const headers = { Authorization: `Bearer ${(await login.json()).access_token}` };
  const me = await request.get("/api/auth/me", { headers });
  const profile = (await me.json()) as { organizations: { id: string }[] };
  const org = profile.organizations[0].id;
  return { email, headers, org, path: `/api/organizations/${org}` };
}

type Account = Awaited<ReturnType<typeof account>>;

async function addMember(
  request: APIRequestContext,
  owner: Account,
  member: Account,
  role: string,
) {
  const response = await request.put(`${owner.path}/members`, {
    headers: owner.headers,
    data: { email: member.email, role },
  });
  expect(await response.json()).toMatchObject({ role });
}

async function readyDocument(request: APIRequestContext, owner: Account, name: string) {
  const upload = await request.post(`${owner.path}/documents`, {
    headers: owner.headers,
    multipart: { file: { name, mimeType: "application/pdf", buffer: payload } },
  });
  expect(upload.status()).toBe(201);
  const doc = (await upload.json()) as { id: string };
  const path = `${owner.path}/documents/${doc.id}`;
  await expect
    .poll(
      async () => {
        const response = await request.get(`${path}/extraction`, { headers: owner.headers });
        return response.ok() ? (await response.json()).status : "unavailable";
      },
      { timeout: 70_000 },
    )
    .toBe("needs_review");
  return { id: doc.id, path };
}

async function browserLogin(page: Page, actor: Account, org = actor.org) {
  await page.goto("/");
  await page.getByLabel("Email").fill(actor.email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await page
    .getByRole("combobox", { name: "Organization", exact: true })
    .selectOption(org, { timeout: 10_000 });
  await page.getByRole("button", { name: "Documents", exact: true }).click();
}

test("test_e2e_review_rejection_requires_reason_and_records_it", async ({ request, page }) => {
  const owner = await account(request, "reject");
  await readyDocument(request, owner, "reject-fixture.pdf");
  await browserLogin(page, owner);
  await page.getByRole("button", { name: "reject-fixture.pdf", exact: true }).click();
  const reject = page.getByRole("button", { name: "Reject", exact: true });
  await expect(reject).toBeDisabled();
  await page
    .getByLabel(/Comment or decision reason/)
    .fill("Invoice line differs from goods received");
  await reject.click();
  await expect(page.getByText("Status · rejected")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Review history" })).toBeVisible();
  await expect(page.getByText(/rejected.*Invoice line differs from goods received/)).toBeVisible();
});

test("test_e2e_duplicate_upload_shows_distinct_document_and_exact_warning", async ({
  request,
  page,
}) => {
  const owner = await account(request, "duplicate");
  const original = await readyDocument(request, owner, "original-fixture.pdf");
  const copy = await readyDocument(request, owner, "renamed-fixture.pdf");
  expect(copy.id).not.toBe(original.id);
  await browserLogin(page, owner);
  await page.getByRole("button", { name: "renamed-fixture.pdf", exact: true }).click();
  await expect(page.getByText(/Duplicate warning.*Identical document content/)).toBeVisible();
  await expect(page.getByText("Status · needs review")).toBeVisible();
});

test("test_e2e_viewer_opens_confirmed_document_without_approval_controls", async ({
  request,
  page,
}) => {
  const owner = await account(request, "viewer-owner");
  const viewer = await account(request, "viewer");
  await addMember(request, owner, viewer, "viewer");
  const doc = await readyDocument(request, owner, "viewer-fixture.pdf");
  const confirmation = await request.post(`${doc.path}/review/confirm`, { headers: owner.headers });
  expect(await confirmation.json()).toMatchObject({ status: "confirmed" });
  await browserLogin(page, viewer, owner.org);
  await page.getByRole("button", { name: "viewer-fixture.pdf", exact: true }).click();
  await expect(page.getByText("Status · confirmed")).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Delete document" })).toHaveCount(0);
});

test("test_e2e_foreign_document_address_rejects_authenticated_other_tenant", async ({
  request,
  page,
}) => {
  const owner = await account(request, "private");
  const outsider = await account(request, "outsider");
  const doc = await readyDocument(request, owner, "private-fixture.pdf");
  await browserLogin(page, outsider);
  await expect(page.getByText("No documents found.")).toBeVisible();
  const blocked = await page.request.get(doc.path, { headers: outsider.headers });
  expect(blocked.status()).toBe(403);
  expect(await blocked.json()).toEqual({ detail: "Permission denied" });
  const disguised = await page.request.get(`${outsider.path}/documents/${doc.id}`, {
    headers: outsider.headers,
  });
  expect(disguised.status()).toBe(404);
});

test("test_e2e_finance_manager_can_finalize_above_threshold_after_accountant_submits", async ({
  request,
  page,
}) => {
  const owner = await account(request, "threshold-owner");
  const accountant = await account(request, "accountant");
  const finance = await account(request, "finance");
  await addMember(request, owner, accountant, "accountant");
  await addMember(request, owner, finance, "finance_manager");
  const configured = await request.put(`${owner.path}/settings`, {
    headers: owner.headers,
    data: {
      name: "Threshold fixture",
      validation_locale: "IN",
      external_ai_enabled: false,
      approval_threshold: "1.00",
      approval_currency: "INR",
    },
  });
  expect(await configured.json()).toMatchObject({ approval_threshold: "1.00" });
  const doc = await readyDocument(request, owner, "threshold-fixture.pdf");
  const submitted = await request.post(`${doc.path}/review/confirm`, {
    headers: accountant.headers,
  });
  expect(await submitted.json()).toMatchObject({
    requires_finance_approval: true,
    status: "confirmed",
  });
  const denied = await request.post(`${doc.path}/review/decision`, {
    headers: owner.headers,
    data: { action: "approve" },
  });
  expect(denied.status()).toBe(403);
  await browserLogin(page, finance, owner.org);
  await page.getByRole("button", { name: "Approval Center" }).click();
  await page.getByRole("button", { name: "threshold-fixture.pdf", exact: true }).click();
  await expect(page.getByText("Finance Manager approval required.")).toBeVisible();
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(page.getByText("Status · approved")).toBeVisible();
});
