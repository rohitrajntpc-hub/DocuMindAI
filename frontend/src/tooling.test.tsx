import { expect, it } from "vitest";
import manifest from "../package.json";

it("publishes the frontend typecheck command", () => {
  expect(manifest.scripts).toHaveProperty("typecheck");
});
