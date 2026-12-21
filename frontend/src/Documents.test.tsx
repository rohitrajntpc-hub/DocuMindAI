import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Documents } from "./Documents";

afterEach(cleanup);

describe("workspace access state", () => {
  it("shows an empty state for an account without memberships", () => {
    render(<Documents organizations={[]} token="test" />);
    expect(screen.getByText("Your account has no organization memberships.")).toBeTruthy();
    expect(screen.queryByLabelText(/drop a pdf/i)).toBeNull();
  });
});
