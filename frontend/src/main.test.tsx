import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { App } from "./main";

afterEach(() => {
  cleanup();
  history.replaceState(null, "", "/");
});

describe("registration form", () => {
  it("requires only a valid email and a 12-character password", () => {
    history.replaceState(null, "", "/register");
    render(<App />);
    const email = screen.getByLabelText("Email") as HTMLInputElement;
    const password = screen.getByLabelText("Password") as HTMLInputElement;
    expect(email.type).toBe("email");
    expect(email.validity.valueMissing).toBe(true);
    expect(screen.queryByLabelText("Organization")).toBeNull();
    expect(password.required).toBe(true);
    expect(password.minLength).toBe(12);
  });
});
