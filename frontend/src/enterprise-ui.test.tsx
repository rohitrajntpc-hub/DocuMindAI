import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Dashboard } from "./Dashboard";
import { Documents } from "./Documents";
import { Metrics } from "./Metrics";
import { ThemeControl } from "./ui";

const organization = { id: "org", name: "Test workspace", role: "org_admin" };

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.removeItem("documind.theme");
  delete document.documentElement.dataset.theme;
});

it("persists the selected theme across remounts", () => {
  const view = render(<ThemeControl />);
  fireEvent.change(screen.getByRole("combobox", { name: "Color theme" }), {
    target: { value: "dark" },
  });
  expect(document.documentElement.dataset.theme).toBe("dark");
  view.unmount();
  render(<ThemeControl />);
  expect((screen.getByRole("combobox", { name: "Color theme" }) as HTMLSelectElement).value).toBe(
    "dark",
  );
});

it("counts awaiting approvals and recent document risk from API values", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      url.endsWith("/analytics")
        ? Response.json({
            statuses: { confirmed: 7 },
            total_uploaded: 11,
            processed: 8,
            duplicate_warnings: 2,
            monthly: [],
          })
        : Response.json({
            items: [
              { id: "doc", title: "Risky invoice.pdf", status: "confirmed", risk_level: "high" },
            ],
          }),
    ),
  );
  const open = vi.fn();
  render(
    <Dashboard organization={organization.id} token="test" onOpen={open} onDocuments={vi.fn()} />,
  );
  const label = await screen.findByText("Awaiting approval");
  expect(label.nextElementSibling?.textContent).toBe("7");
  const row = screen.getByRole("row", { name: /Risky invoice/ });
  expect(within(row).getByText("Risk: high")).toBeTruthy();
  fireEvent.click(within(row).getByRole("button"));
  expect(open).toHaveBeenCalledWith(expect.objectContaining({ id: "doc" }));
});

it("rejects a dropped unsupported file before sending an upload", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json({ items: [], total: 0 })),
  );
  const send = vi.fn();
  vi.stubGlobal("XMLHttpRequest", send);
  render(<Documents organizations={[organization]} token="test" />);
  await screen.findByText("No documents found.");
  const zone = screen.getByRole("heading", { name: "Upload a document" }).closest("section")!;
  fireEvent.dragOver(zone);
  expect(zone.classList.contains("drag-active")).toBe(true);
  fireEvent.drop(zone, { dataTransfer: { files: [new File(["text"], "wrong.txt")] } });
  expect((await screen.findByRole("alert")).textContent).toContain("PDF, PNG, or JPEG");
  expect(send).not.toHaveBeenCalled();
});

it("uses readable audit identities and avoids exposing unknown UUIDs", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      url.includes("/documents/")
        ? Response.json({ id: "invoice", title: "January invoice.pdf" })
        : Response.json([
            {
              actor_id: "current",
              action: "review.approved",
              target_id: "invoice",
              created_at: "2026-01-15T00:00:00Z",
            },
            {
              actor_id: "other-uuid",
              action: "organization.created",
              target_id: null,
              created_at: "2025-12-10T00:00:00Z",
            },
          ]),
    ),
  );
  render(
    <Metrics
      organization={organization.id}
      token="test"
      section="audit"
      user={{ id: "current", email: "auditor@example.com" }}
    />,
  );
  expect(await screen.findByText("January invoice.pdf")).toBeTruthy();
  expect(screen.getByText("auditor@example.com")).toBeTruthy();
  expect(screen.queryByText("other-uuid")).toBeNull();
  fireEvent.change(screen.getByLabelText("From (UTC)"), { target: { value: "2026-01-01" } });
  await waitFor(() => expect(screen.queryByText("organization.created")).toBeNull());
  expect(await screen.findByText("review.approved")).toBeTruthy();
});
