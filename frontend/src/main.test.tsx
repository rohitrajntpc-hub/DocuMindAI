import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { App } from "./main";

afterEach(() => {
  cleanup();
  history.replaceState(null, "", "/");
});

describe("registration form", () => {
  it("requires a valid email, an organization and a 12-character password", () => {
    history.replaceState(null, "", "/register");
    render(<App />);
    const email = screen.getByLabelText("Email") as HTMLInputElement;
    const organization = screen.getByLabelText("Organization") as HTMLInputElement;
    const password = screen.getByLabelText("Password") as HTMLInputElement;
    expect(email.type).toBe("email");
    expect(email.validity.valueMissing).toBe(true);
    expect(organization.required).toBe(true);
    expect(password.required).toBe(true);
    expect(password.minLength).toBe(12);
  });
});
