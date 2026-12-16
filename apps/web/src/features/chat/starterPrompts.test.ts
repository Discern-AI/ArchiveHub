import { describe, expect, it } from "vitest";
import { pick, SHOWN } from "./StarterPrompts";

const ALL = Array.from({ length: 17 }, (_, i) => i);

describe("picking the starter buttons", () => {
  it("shows eight different ones", () => {
    const shown = pick(ALL, 0.3);
    expect(shown).toHaveLength(SHOWN);
    expect(new Set(shown).size).toBe(SHOWN);
    expect(shown.every((n) => ALL.includes(n))).toBe(true);
  });

  it("keeps the order for the same chat and changes it for a new one", () => {
    expect(pick(ALL, 0.3)).toEqual(pick(ALL, 0.3));
    const orders = new Set([0.1, 0.3, 0.5, 0.7, 0.9].map((s) => pick(ALL, s).join(",")));
    expect(orders.size).toBeGreaterThan(3);
  });

  it("copes with fewer than eight", () => {
    expect(pick([1, 2, 3], 0.4).sort()).toEqual([1, 2, 3]);
  });
});
