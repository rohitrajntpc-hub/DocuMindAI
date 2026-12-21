import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Documents } from "./Documents";
import { Metrics } from "./Metrics";
import { Purchasing } from "./Purchasing";
import { Settings } from "./Settings";
import { App } from "./main";

const org = { id: "audit-org", name: "Audit organization", role: "org_admin" };
const doc = {
  id: "invoice",
  title: "Audit invoice.pdf",
  status: "confirmed",
  risk_level: "high",
  created_at: "2026-01-01",
};
const stats = {
  statuses: { approved: 1 },
  total_uploaded: 3,
  processed: 2,
  duplicate_warnings: 1,
  total_by_currency: { INR: "100.25" },
  processing_seconds: 1.5,
  monthly: [],
};

function fixtureFetch() {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  return vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url.endsWith("/auth/refresh")) return new Response("{}", { status: 401 });
      if (url.includes("/documents?")) return Response.json({ items: [doc], total: 1 });
      if (url.includes("/invoices?"))
        return Response.json({
          items: [
            {
              document_id: doc.id,
              title: doc.title,
              status: doc.status,
              number: "INV-021",
              vendor: "Example Supplies",
              invoice_date: null,
              total: "14.25",
              currency: "INR",
            },
          ],
          has_more: false,
        });
      if (url.endsWith("/versions")) return Response.json([]);
      if (url.endsWith("/extraction"))
        return Response.json({ status: "confirmed", document_type: "invoice" });
      if (url.endsWith("/review"))
        return Response.json({
          status: "confirmed",
          risk_level: "high",
          fields: { total: { value: "100.25" } },
          history: [],
        });
      if (url.endsWith("/findings"))
        return Response.json({
          issues: [{ code: "tax", field: "tax_amount", reason: "Tax mismatch", severity: "error" }],
          duplicates: [],
          risk: { level: "high", reasons: ["Invoice amounts do not reconcile."] },
        });
      if (url.endsWith("/analytics")) return Response.json(stats);
      if (url.includes("/audit?"))
        return Response.json([
          {
            actor_id: "actor",
            target_id: null,
            action: "review.approved",
            created_at: "2026-01-01",
          },
        ]);
      if (url.endsWith("/vendors"))
        return Response.json([{ id: "v1", name: "Supplier A", gstin: null }]);
      if (url.endsWith("/orders"))
        return Response.json([
          { id: "p1", number: "PO-540", currency: "INR", order_date: "2026-01-01", items: [] },
        ]);
      if (url.endsWith("/notifications")) return Response.json([]);
      if (url.endsWith("/preferences")) return Response.json({ email_notifications: false });
      if (url.endsWith("/settings"))
        return Response.json({
          name: "Audit organization",
          validation_locale: "IN",
          external_ai_enabled: false,
        });
      if (url.endsWith("/members"))
        return Response.json([{ email: "member@example.com", role: "viewer" }]);
      return new Response("{}", { status: 404 });
    }),
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

it("Login presents required account credentials", () => {
  fixtureFetch();
  render(<App />);
  expect(screen.getByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect((screen.getByLabelText("Password") as HTMLInputElement).required).toBe(true);
});

it("Forgot Password enforces the email input format", () => {
  fixtureFetch();
  history.replaceState(null, "", "/forgot-password");
  render(<App />);
  const email = screen.getByLabelText("Email") as HTMLInputElement;
  fireEvent.change(email, { target: { value: "invalid" } });
  expect(email.validity.typeMismatch).toBe(true);
});

it("Dashboard workspace opens Analytics and renders data from the response", async () => {
  fixtureFetch();
  render(<Documents organizations={[org]} token="fixture" />);
  fireEvent.click(screen.getByRole("button", { name: "Analytics" }));
  expect(await screen.findByRole("heading", { name: "Document analytics" })).toBeTruthy();
  expect(screen.getByText("100.25")).toBeTruthy();
});

it("Documents accepts the configured upload types and opens document details", async () => {
  fixtureFetch();
  render(<Documents organizations={[org]} token="fixture" />);
  expect((screen.getByLabelText("Choose document file") as HTMLInputElement).accept).toBe(
    ".pdf,.png,.jpg,.jpeg",
  );
  fireEvent.click(await screen.findByRole("button", { name: doc.title }));
  expect(await screen.findByRole("heading", { name: doc.title })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Purchase order match" })).toBeTruthy();
});

it("Extraction Review renders validation findings and the approval queue is filterable", async () => {
  fixtureFetch();
  render(<Documents organizations={[org]} token="fixture" />);
  fireEvent.change(screen.getByLabelText("Queue"), { target: { value: "confirmed" } });
  expect(screen.getByDisplayValue("Awaiting approval")).toBeTruthy();
  fireEvent.click(await screen.findByRole("button", { name: doc.title }));
  expect(await screen.findByText(/Tax mismatch/)).toBeTruthy();
  expect(screen.getByRole("button", { name: /^Approve$/ })).toBeTruthy();
});

it("Audit Logs render an action from the server response", async () => {
  fixtureFetch();
  render(<Metrics section="audit" organization={org.id} token="fixture" />);
  expect(await screen.findByRole("cell", { name: "review.approved" })).toBeTruthy();
});

it("Vendors and Purchase Orders show records and required editor fields", async () => {
  fixtureFetch();
  render(<Purchasing organization={org.id} token="fixture" canManage />);
  expect(screen.getByRole("heading", { name: "Vendors" })).toBeTruthy();
  expect((screen.getByLabelText("Vendor name") as HTMLInputElement).required).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "Purchase Orders" }));
  expect(await screen.findByText(/PO-540/)).toBeTruthy();
  expect((screen.getByLabelText("Order date") as HTMLInputElement).required).toBe(true);
});

it("Organization Settings and User Management render policy and membership data", async () => {
  fixtureFetch();
  render(<Settings organization={org.id} token="fixture" canAdminister canReport />);
  expect(await screen.findByDisplayValue("Audit organization")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Approvals" }));
  const threshold = screen.getByLabelText("Invoice approval threshold") as HTMLInputElement;
  fireEvent.change(threshold, { target: { value: "1.234" } });
  expect(threshold.validity.patternMismatch).toBe(true);
  fireEvent.change(threshold, { target: { value: "100.00" } });
  expect(threshold.validity.valid).toBe(true);
  expect(screen.getByLabelText("Threshold currency")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Members" }));
  expect(await screen.findByText(/member@example.com/)).toBeTruthy();
  expect((screen.getByLabelText("Verified account email") as HTMLInputElement).type).toBe("email");
  fireEvent.click(screen.getByRole("button", { name: "Reports" }));
  expect(screen.getByRole("button", { name: "Download CSV" })).toBeTruthy();
});

it("Approval Center loads confirmed documents and exposes finance approval", async () => {
  fixtureFetch();
  render(<Documents organizations={[{ ...org, role: "finance_manager" }]} token="fixture" />);
  fireEvent.click(screen.getByRole("button", { name: "Approval Center" }));
  expect(await screen.findByRole("heading", { name: "Approval Center" })).toBeTruthy();
  expect(await screen.findByText("Risk: high")).toBeTruthy();
  fireEvent.click(await screen.findByRole("button", { name: doc.title }));
  expect(await screen.findByRole("button", { name: /^Approve$/ })).toBeTruthy();
  expect(await screen.findByText("Invoice amounts do not reconcile.")).toBeTruthy();
  expect(
    vi.mocked(fetch).mock.calls.some(([url]) => String(url).includes("status=confirmed")),
  ).toBe(true);
  expect(screen.queryByLabelText("Queue")).toBeNull();
});

it("Viewer has no Approval Center navigation", () => {
  fixtureFetch();
  render(<Documents organizations={[{ ...org, role: "viewer" }]} token="fixture" />);
  expect(screen.queryByRole("button", { name: "Approval Center" })).toBeNull();
});

it("Invoices renders live-response fields and opens the source document", async () => {
  fixtureFetch();
  render(<Documents organizations={[org]} token="fixture" />);
  fireEvent.click(screen.getByRole("button", { name: "Invoices" }));
  expect(await screen.findByText("INV-021")).toBeTruthy();
  expect(screen.getByText("Example Supplies")).toBeTruthy();
  expect(screen.getByText("INR 14.25")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: doc.title }));
  expect(await screen.findByRole("heading", { name: doc.title })).toBeTruthy();
});
