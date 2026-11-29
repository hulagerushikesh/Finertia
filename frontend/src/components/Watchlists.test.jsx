import { describe, it, expect } from "vitest";
import { parseTickers } from "./Watchlists";

describe("parseTickers", () => {
  it("splits on commas, spaces, semicolons and lines, upper-cases, and drops repeats", () => {
    expect(parseTickers(" aapl, msft;nvda\nreliance.ns  AAPL ,, ")).toEqual(["AAPL", "MSFT", "NVDA", "RELIANCE.NS"]);
    expect(parseTickers("   ")).toEqual([]);
  });
});
