import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Documents } from "./Documents";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("workspace access state", () => {
  it("shows an empty state for an account without memberships", () => {
    render(<Documents organizations={[]} token="test" />);
    expect(screen.getByText("Your account has no organization memberships.")).toBeTruthy();
    expect(screen.queryByLabelText(/drop a pdf/i)).toBeNull();
  });
});

it("discards a preview response after the user selects another document", async () => {
  const first = { id: "first", title: "First invoice.pdf", status: "approved" };
  const second = { id: "second", title: "Second invoice.pdf", status: "approved" };
  const createObjectURL = vi.fn(() => "blob:old-preview");
  vi.stubGlobal(
    "URL",
    class extends URL {
      static createObjectURL = createObjectURL;
      static revokeObjectURL = vi.fn();
    },
  );
  let completePreview!: (response: Response) => void;
  const preview = new Promise<Response>((resolve) => {
    completePreview = resolve;
  });
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith("/download-ticket")) return Response.json({ ticket: "preview-ticket" });
    if (url.includes("/content?")) return preview;
    if (url.includes("/documents?")) return Response.json({ items: [first, second], total: 2 });
    if (url.endsWith("/first/versions")) {
      return Response.json([{ number: 1, mime_type: "application/pdf", size: 100 }]);
    }
    if (url.endsWith("/second/versions")) return Response.json([]);
    if (url.endsWith("/extraction")) return Response.json({ status: "processing" });
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal("fetch", fetch);

  render(
    <Documents organizations={[{ id: "org", name: "Test Org", role: "viewer" }]} token="test" />,
  );
  fireEvent.click(await screen.findByRole("button", { name: first.title }));
  fireEvent.click(await screen.findByRole("button", { name: "Preview" }));
  await waitFor(() => {
    expect(fetch.mock.calls.some(([url]) => url.includes("/first/versions/1/content?"))).toBe(true);
  });

  fireEvent.click(screen.getByRole("button", { name: second.title }));
  await screen.findByRole("heading", { name: second.title });
  await act(async () => completePreview(new Response("first invoice bytes")));
  expect(createObjectURL).not.toHaveBeenCalled();
  expect(screen.queryByTitle(second.title)).toBeNull();
});
