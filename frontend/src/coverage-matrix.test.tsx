import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./main";
import { Documents } from "./Documents";
import { Invoices } from "./Invoices";
import { Metrics } from "./Metrics";
import { Purchasing } from "./Purchasing";
import { Review } from "./Review";
import { Settings } from "./Settings";

const org = { id: "synthetic-org", name: "Fixture organization", role: "org_admin" };
const doc = { id: "test-doc", title: "Synthetic invoice.pdf", status: "confirmed" };
const credential = { email: "fixture@example.com", password: "synthetic browser passphrase" };
const issues = { issues: [], duplicates: [] };
const review = { status: "needs_review", fields: { total: { value: "12.34" } }, history: [] };

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

function mockFetch(
  handler: (url: string, init?: RequestInit) => Response | Promise<Response> = () =>
    Response.json({}),
) {
  const stub = vi.fn((url: string, init?: RequestInit) => Promise.resolve(handler(url, init)));
  vi.stubGlobal("fetch", stub);
  return stub;
}

function failure(detail: string) {
  return Response.json({ detail }, { status: 503 });
}

function enterCredentials() {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: credential.email } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: credential.password } });
}

function showReview({
  canEdit = true,
  canApprove = true,
  actorRole = "org_admin",
  updated = vi.fn(),
} = {}) {
  render(
    <Review
      documentPath="/api/test"
      token="fixture"
      canEdit={canEdit}
      canApprove={canApprove}
      actorRole={actorRole}
      updated={updated}
    />,
  );
  return updated;
}

describe("frontend auth", () => {
  it("test_frontend_login_error_announced_and_retry_enabled", async () => {
    mockFetch(() => failure("Invalid credentials"));
    render(<App />);
    enterCredentials();
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Invalid credentials");
    expect((screen.getByRole("button", { name: "Sign in" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it("test_frontend_login_pending_disables_second_submission", async () => {
    const calls = mockFetch((url) =>
      url.endsWith("/login") ? new Promise<Response>(() => {}) : failure("No session"),
    );
    render(<App />);
    enterCredentials();
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    const pending = (await screen.findByRole("button", { name: "Working…" })) as HTMLButtonElement;
    expect(pending.disabled).toBe(true);
    expect(calls.mock.calls.filter(([url]) => url.endsWith("/login"))).toHaveLength(1);
  });

  it("test_frontend_registration_submits_account_fields_and_confirmation", async () => {
    history.replaceState(null, "", "/register");
    const mock = mockFetch(() => Response.json({ status: "accepted" }));
    render(<App />);
    enterCredentials();
    expect(screen.queryByLabelText("Organization")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Create an account" }));
    expect((await screen.findByRole("status")).textContent).toContain("Check your inbox");
    expect(JSON.parse(mock.mock.calls[0][1]?.body as string)).toEqual(credential);
  });

  it("test_frontend_simple_signup_opens_workspace_without_verification", async () => {
    history.replaceState(null, "", "/register");
    const mock = mockFetch((url) => {
      if (url.endsWith("/register")) return Response.json({ status: "ready" });
      if (url.endsWith("/login")) return Response.json({ access_token: "signup-session" });
      return Response.json({ email: credential.email, organizations: [] });
    });
    render(<App />);
    enterCredentials();
    fireEvent.click(screen.getByRole("button", { name: "Create an account" }));

    await screen.findByRole("heading", { name: "Dashboard" });
    expect(location.pathname).toBe("/");
    expect(screen.queryByText(/verification link/)).toBeNull();
    expect(mock.mock.calls.map(([url]) => url)).toEqual([
      "/api/auth/register",
      "/api/auth/login",
      "/api/auth/me",
    ]);
    expect(JSON.parse(mock.mock.calls[0][1]?.body as string)).toEqual(credential);
  });

  it("test_frontend_forgot_password_sends_only_email_and_generic_notice", async () => {
    history.replaceState(null, "", "/forgot-password");
    const mock = mockFetch();
    render(<App />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: credential.email } });
    expect(screen.queryByLabelText("Password")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Recover your account" }));
    expect((await screen.findByRole("status")).textContent).toContain("If the account exists");
    expect(JSON.parse(mock.mock.calls[0][1]?.body as string)).toEqual({ email: credential.email });
  });

  it("test_frontend_verify_without_token_omits_submission", () => {
    history.replaceState(null, "", "/verify-email");
    const mock = mockFetch();
    render(<App />);
    expect(screen.getByRole("alert").textContent).toContain("Open the link from your email");
    expect(screen.queryByRole("button", { name: "Verify your email" })).toBeNull();
    expect(mock).not.toHaveBeenCalled();
  });

  it("test_frontend_reset_token_removed_from_url_but_sent_to_api", async () => {
    history.replaceState(null, "", "/reset-password#token=synthetic-reset-proof");
    const mock = mockFetch();
    render(<App />);
    expect(location.hash).toBe("");
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: credential.password } });
    fireEvent.click(screen.getByRole("button", { name: "Set a new password" }));
    await screen.findByText(/Password updated/);
    expect(JSON.parse(mock.mock.calls[0][1]?.body as string)).toEqual({
      token: "synthetic-reset-proof",
      password: credential.password,
    });
  });
});

describe("frontend documents", () => {
  it("test_frontend_documents_pending_list_has_loading_state", () => {
    mockFetch(() => new Promise<Response>(() => {}));
    render(<Documents organizations={[org]} token="fixture" />);
    expect(screen.getByText("Loading documents…")).toBeTruthy();
    expect(screen.queryByText("No documents found.")).toBeNull();
  });

  it("test_frontend_documents_empty_response_replaces_loading_state", async () => {
    mockFetch(() => Response.json({ items: [], total: 0 }));
    render(<Documents organizations={[org]} token="fixture" />);
    expect(await screen.findByText("No documents found.")).toBeTruthy();
    expect(screen.queryByText("Loading documents…")).toBeNull();
  });

  it("test_frontend_documents_recovered_search_clears_previous_list_error", async () => {
    mockFetch((url) =>
      url.includes("q=synthetic")
        ? Response.json({ items: [doc], total: 1 })
        : failure("Temporary listing outage"),
    );
    render(<Documents organizations={[org]} token="fixture" />);
    expect((await screen.findByRole("alert")).textContent).toContain("Temporary listing outage");
    fireEvent.change(screen.getByLabelText("Search documents"), { target: { value: "synthetic" } });
    await screen.findByRole("button", { name: doc.title });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("test_frontend_documents_search_and_status_are_scoped_request_parameters", async () => {
    const mock = mockFetch(() => Response.json({ items: [], total: 0 }));
    render(<Documents organizations={[org]} token="fixture" />);
    await screen.findByText("No documents found.");
    fireEvent.change(screen.getByLabelText("Search documents"), {
      target: { value: "invoice & PO" },
    });
    fireEvent.change(screen.getByLabelText("Queue"), { target: { value: "rejected" } });
    await waitFor(() => {
      const path = mock.mock.calls.at(-1)?.[0] ?? "";
      const params = new URL(path, "http://fixture.invalid").searchParams;
      expect(path).toContain("/organizations/synthetic-org/documents");
      expect(params.get("q")).toBe("invoice & PO");
      expect(params.get("status")).toBe("rejected");
    });
  });

  it("test_frontend_documents_next_page_requests_offset_and_updates_records", async () => {
    mockFetch((url) =>
      Response.json({
        items: [
          {
            ...doc,
            title: url.includes("offset=25") ? "Second page invoice" : "First page invoice",
          },
        ],
        total: 30,
      }),
    );
    render(<Documents organizations={[org]} token="fixture" />);
    await screen.findByRole("button", { name: "First page invoice" });
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await screen.findByRole("button", { name: "Second page invoice" });
    expect((screen.getByRole("button", { name: "Previous" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it.each([
    ["viewer", false],
    ["accountant", true],
  ])("test_frontend_documents_%s_upload_visibility_matches_role", async (role, expected) => {
    mockFetch(() => Response.json({ items: [], total: 0 }));
    render(<Documents organizations={[{ ...org, role }]} token="fixture" />);
    await screen.findByText("No documents found.");
    expect(Boolean(screen.queryByLabelText("Choose document file"))).toBe(expected);
  });
});

describe("frontend review", () => {
  it("test_frontend_review_viewer_sees_readonly_fields", async () => {
    mockFetch((url) => Response.json(url.endsWith("/findings") ? issues : review));
    showReview({ canEdit: false, canApprove: false, actorRole: "viewer" });
    const amount = (await screen.findByLabelText("total")) as HTMLInputElement;
    expect(amount.value).toBe("12.34");
    expect(amount.readOnly).toBe(true);
    expect(screen.queryByRole("button", { name: "Save corrections" })).toBeNull();
  });

  it("test_frontend_review_correction_sends_trimmed_amount_only", async () => {
    const mock = mockFetch((url) => Response.json(url.endsWith("/findings") ? issues : review));
    const updated = showReview();
    fireEvent.change(await screen.findByLabelText("total"), { target: { value: " 13.14 " } });
    fireEvent.click(screen.getByRole("button", { name: "Save corrections" }));
    await waitFor(() => expect(updated).toHaveBeenCalledOnce());
    const request = mock.mock.calls.find(([url]) => url.endsWith("/fields"))?.[1];
    expect(request?.method).toBe("PUT");
    expect(JSON.parse(request?.body as string)).toEqual({ fields: { total: "13.14" } });
  });

  it("test_frontend_review_reject_requires_nonblank_reason", async () => {
    mockFetch((url) => Response.json(url.endsWith("/findings") ? issues : review));
    showReview();
    const deny = (await screen.findByRole("button", { name: "Reject" })) as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText(/comment or decision reason/i), {
      target: { value: " " },
    });
    expect(deny.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/comment or decision reason/i), {
      target: { value: "Wrong PO" },
    });
    expect(deny.disabled).toBe(false);
  });

  it.each([
    ["org_admin", false],
    ["finance_manager", true],
  ])("test_frontend_review_%s_finance_gate_controls_approval", async (role, allow) => {
    mockFetch((url) =>
      Response.json(
        url.endsWith("/findings")
          ? issues
          : {
              ...review,
              status: "confirmed",
              requires_finance_approval: true,
            },
      ),
    );
    showReview({ actorRole: role });
    expect(await screen.findByText("Finance Manager approval required.")).toBeTruthy();
    expect(Boolean(screen.queryByRole("button", { name: "Approve" }))).toBe(allow);
  });

  it("test_frontend_review_approval_posts_decision_and_shows_new_status", async () => {
    const mock = mockFetch((url) =>
      Response.json(
        url.endsWith("/findings")
          ? issues
          : {
              ...review,
              status: url.endsWith("/decision") ? "approved" : "confirmed",
            },
      ),
    );
    showReview();
    fireEvent.click(await screen.findByRole("button", { name: "Approve" }));
    await screen.findByText("Status · approved");
    expect(
      JSON.parse(mock.mock.calls.find(([url]) => url.endsWith("/decision"))?.[1]?.body as string),
    ).toEqual({ action: "approve", message: null });
  });
});

describe("frontend register and metrics", () => {
  it.each([
    ["empty", "No invoices found."],
    ["error", "Could not load invoices."],
  ])("test_frontend_invoice_register_%s_result_has_correct_feedback", async (mode, expected) => {
    mockFetch(() =>
      mode === "error" ? failure("DB unreachable") : Response.json({ items: [], has_more: false }),
    );
    render(<Invoices organization={org.id} token="fixture" onOpen={vi.fn()} />);
    expect(await screen.findByText(expected)).toBeTruthy();
    expect(screen.queryByText("Loading invoices…")).toBeNull();
  });

  it("test_frontend_invoice_register_paginates_and_stops_on_last_page", async () => {
    mockFetch((url) => {
      const first = url.endsWith("offset=0");
      return Response.json({
        has_more: first,
        items: [
          {
            document_id: doc.id,
            title: first ? "Invoice A" : "Invoice B",
            status: "approved",
            number: "INV-SYN",
            vendor: "Fixture",
            total: "12.34",
            currency: "USD",
            invoice_date: null,
          },
        ],
      });
    });
    render(<Invoices organization={org.id} token="fixture" onOpen={vi.fn()} />);
    await screen.findByRole("button", { name: "Invoice A" });
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await screen.findByRole("button", { name: "Invoice B" });
    expect((screen.getByRole("button", { name: "Next" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("test_frontend_analytics_pending_distinguishes_loading_from_error", () => {
    mockFetch(() => new Promise<Response>(() => {}));
    render(<Metrics section="analytics" organization={org.id} token="fixture" />);
    expect(screen.getByText("Loading analytics…")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("test_frontend_analytics_failure_announces_accessible_error", async () => {
    mockFetch(() => failure("Analytics down"));
    render(<Metrics section="analytics" organization={org.id} token="fixture" />);
    expect((await screen.findByRole("alert")).textContent).toContain("Unable to load this view.");
  });

  it("test_frontend_audit_empty_disables_pagination", async () => {
    mockFetch(() => Response.json([]));
    render(<Metrics section="audit" organization={org.id} token="fixture" />);
    await screen.findByText("No audit entries found.");
    expect((screen.getByRole("button", { name: "Next" }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole("button", { name: "Previous" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
  });
});

describe("frontend purchasing and settings", () => {
  it("test_frontend_purchasing_readonly_role_hides_all_writers", async () => {
    mockFetch(() => Response.json([]));
    render(<Purchasing organization={org.id} token="fixture" canManage={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Goods Receipts" }));
    expect(await screen.findByRole("heading", { name: "Goods receipts" })).toBeTruthy();
    for (const name of [
      "Add vendor",
      "Create purchase order",
      "Record receipt",
      "Import receipts",
    ]) {
      expect(screen.queryByRole("button", { name })).toBeNull();
    }
  });

  it("test_frontend_purchasing_vendor_api_error_is_displayed", async () => {
    mockFetch(() => failure("Vendor service unavailable"));
    render(<Purchasing organization={org.id} token="fixture" canManage />);
    expect((await screen.findByRole("alert")).textContent).toContain("Vendor service unavailable");
  });

  it("test_frontend_settings_unprivileged_role_hides_reports_and_member_controls", async () => {
    mockFetch((url) =>
      Response.json(url.endsWith("/preferences") ? { email_notifications: false } : []),
    );
    render(
      <Settings organization={org.id} token="fixture" canAdminister={false} canReport={false} />,
    );
    expect(await screen.findByRole("heading", { name: "Notifications" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Download CSV" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Save membership" })).toBeNull();
  });

  it("test_frontend_settings_email_preference_persists_and_announces_save", async () => {
    let optedIn = false;
    const mock = mockFetch((url, init) => {
      if (url.endsWith("/preferences")) {
        if (init?.method === "PUT") optedIn = JSON.parse(init.body as string).email_notifications;
        return Response.json({ email_notifications: optedIn });
      }
      return Response.json([]);
    });
    render(
      <Settings organization={org.id} token="fixture" canAdminister={false} canReport={false} />,
    );
    await waitFor(() => expect(screen.queryByText("Loading settings…")).toBeNull());
    const option = screen.getByRole("checkbox") as HTMLInputElement;
    fireEvent.click(option);
    expect((await screen.findByRole("status")).textContent).toContain("Saved.");
    await waitFor(() => expect(option.checked).toBe(true));
    expect(
      mock.mock.calls.some(([url, init]) => url.endsWith("/preferences") && init?.method === "PUT"),
    ).toBe(true);
  });

  it("test_frontend_settings_read_action_removes_notification_button", async () => {
    let read = false;
    const mock = mockFetch((url, init) => {
      if (url.endsWith("/preferences")) return Response.json({ email_notifications: false });
      if (url.endsWith("/read") && init?.method === "POST") {
        read = true;
        return Response.json({});
      }
      return Response.json([
        {
          id: "n1",
          action: "approved",
          created_at: "2026-01-01",
          read_at: read ? "2026-01-02" : null,
        },
      ]);
    });
    render(
      <Settings organization={org.id} token="fixture" canAdminister={false} canReport={false} />,
    );
    fireEvent.click(await screen.findByRole("button", { name: /mark.*read/i }));
    await waitFor(() => expect(screen.queryByRole("button", { name: /mark.*read/i })).toBeNull());
    expect(mock.mock.calls.some(([url]) => url.endsWith("/notifications/n1/read"))).toBe(true);
  });
});
