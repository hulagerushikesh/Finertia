import { describe, it, expect, vi } from "vitest";

// The component imports the API layer, which would initialise Firebase; CI has
// no Firebase key, and parsing needs none.
vi.mock("../firebase", () => ({ auth: { currentUser: null } }));

import { parseTickers } from "./Watchlists";

describe("parseTickers", () => {
  it("splits on commas, spaces, semicolons and lines, upper-cases, and drops repeats", () => {
    expect(parseTickers(" aapl, msft;nvda\nreliance.ns  AAPL ,, ")).toEqual(["AAPL", "MSFT", "NVDA", "RELIANCE.NS"]);
    expect(parseTickers("   ")).toEqual([]);
  });
});
