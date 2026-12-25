import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { PAGE_META } from "./pageMeta";

// The paper page (/writeup/paper) is planning/research/paper-summary.md. Its
// figures must be the paper's own, which backend/scripts/paper_numbers.py
// writes into numbers.tex; this test fails if either side moves alone.
const research = path.resolve(__dirname, "../../../planning/research");
const summary = readFileSync(path.join(research, "paper-summary.md"), "utf8");
const tex = readFileSync(path.join(research, "paper", "numbers.tex"), "utf8");

/** \newcommand{\name}{value} for the single-value macros. */
const N = Object.fromEntries([...tex.matchAll(/\\newcommand\{\\(\w+)\}\{([^%{}\n]+)\}/g)].map((m) => [m[1], m[2]]));
const flat = summary.replace(/\s+/g, " ");
const minus = (v) => v.replace(/^-/, "−");
const body = flat.replace(/^.*?_ /, ""); // drop the title and the italic meta line

// One table row of a row macro, by its leading cells.
const row = (macro, ...lead) => {
  const block = tex.slice(tex.indexOf(`\\newcommand{\\${macro}}`));
  const line = block.split("\n").find((l) => lead.every((c, i) => l.split(" & ")[i]?.trim() === c));
  return line.split(" & ").map((c) => c.trim());
};

describe("paper page figures match numbers.tex", () => {
  it("headline returns, gap and interval", () => {
    const [lo, hi] = N.ciGap.replace(/[[\]]/g, "").split(", ");
    expect(flat).toContain(`returned ${N.retTlist}% a year`);
    expect(flat).toContain(`returned ${N.retPzero}% a year`);
    expect(flat).toContain(`adds ${N.valGap} percentage points a year, with a 95% range of ${lo} to ${hi} points`);
  });

  it("wealth and Sharpe", () => {
    expect(flat).toContain(`growing ${N.wealthPzero} times and growing ${N.wealthTlist} times`);
    expect(flat).toContain(`from ${N.shzPzero} to ${N.shzTlist}`);
  });

  it("survivorship and look-ahead split", () => {
    expect(flat).toContain(`Survivorship: ${N.valSurv} points a year.`);
    expect(flat).toContain(`Look-ahead: ${N.valLook} points a year.`);
    expect(flat).toContain(`Of ${N.nCompanies} companies that were ever members, ${N.nLeavers} are not`);
    expect(flat).toContain(`median of ${N.medJB}%`);
    // "Most of these did not go bust": demoted-but-trading outweighs stopped.
    expect(Number(N.valStill)).toBeGreaterThan(Number(N.valStopped));
  });

  it("other indices and the US", () => {
    expect(flat).toContain(`Nifty 50 by ${N.ixGapFifty} points a year, the Midcap 150 by ${N.ixGapMid} and the Smallcap 250 by ${N.ixGapSmall}`);
    expect(flat).toContain(`smaller gap of ${N.faGapRawUs} points a year`);
  });

  it("factor share", () => {
    expect(flat).toContain(`explain only ${N.faGapShareIn}% of the Nifty 500 gap`);
  });

  it("low-volatility flip, and only low volatility flips in each market", () => {
    const lv = row("stratrows", "India", "Low volatility");
    expect(flat).toContain(`spread is ${lv[2].split(" ")[0]} points a year`);
    expect(flat).toContain(`it is ${minus(lv[3].split(" ")[0])} points a year`);
    for (const market of ["India", "US"]) {
      const flipped = ["Momentum (12--1)", "Short-term reversal", "Low volatility", "52-week high"].filter(
        (s) => row("stratrows", market, s)[5].includes("yes"),
      );
      expect(flipped, market).toEqual(["Low volatility"]);
    }
  });

  it("traded-value weighting", () => {
    expect(flat).toContain(`Nifty 500 gap shrinks to ${N.tvFullGap} points a year`);
    expect(row("tvrows", "Midcap 150")[8]).toContain("not shown");
    expect(row("tvrows", "Smallcap 250")[8]).toContain("not shown");
    expect(flat).toContain(`headline ${N.valGap} points`);
  });

  it("every decimal figure on the page is one of the paper's numbers", () => {
    const known = new Set([...tex.matchAll(/-?\d[\d,]*\.\d+/g)].map((m) => m[0].replace(/^-/, "")));
    for (const [d] of body.matchAll(/\d+\.\d+/g)) expect(known.has(d), d).toBe(true);
  });

  it("the page is registered with its title and path", () => {
    expect(PAGE_META["writeup-paper"].path).toBe("/writeup/paper");
  });

  it("links the repository the paper names, so readers can check it", () => {
    const main = readFileSync(path.join(research, "paper", "main.tex"), "utf8");
    const repo = main.match(/\\url\{(https:\/\/github\.com\/[^}]+)\}/)[1];
    expect(summary).toContain(`](${repo})`);
  });
});
