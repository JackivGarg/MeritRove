import { describe, expect, it } from "vitest";
import { routeFromHash } from "./router";

describe("hash router", () => {
  it("keeps shareable query parameters out of route matching", () => {
    expect(routeFromHash("#/community?space=dsa&post=42")).toBe("community");
  });

  it("falls back safely for unknown routes", () => {
    expect(routeFromHash("#/unknown?post=42")).toBe("landing");
  });

  it("does not expose the former Proof Card as a dashboard route", () => {
    expect(routeFromHash("#/proof")).toBe("landing");
  });
});
