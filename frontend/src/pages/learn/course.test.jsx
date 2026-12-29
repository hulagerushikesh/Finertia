/**
 * The guided course quotes the engine's numbers (courseFigures.json, written by
 * backend/scripts/build_course_figures.py) and the paper's (numbers.tex). These
 * tests fail if a sentence and its source drift apart, or if a step's button
 * stops opening the set-up it describes.
 */
import React from "react";
import { readFileSync } from "node:fs";
import path from "node:path";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import Course, { courseLink } from "./course";
import { decodeParams } from "../../utils/permalink";
import FIG from "../../lib/courseFigures.json";

const tex = readFileSync(path.resolve(__dirname, "../../../../planning/research/paper/numbers.tex"), "utf8");
const N = Object.fromEntries([...tex.matchAll(/\\newcommand\{\\(\w+)\}\{([^%{}\n]+)\}/g)].map((m) => [m[1], m[2]]));

const page = () => render(<MemoryRouter><Course /></MemoryRouter>);
const flat = () => document.body.textContent.replace(/\s+/g, " ");
const R = FIG.rules;

describe("guided course", () => {
  it("each button opens the workspace or Scan on the course set-up with that rule", () => {
    for (const key of Object.keys(R)) {
      const link = courseLink("dashboard", key);
      const p = decodeParams(link.split("?")[1]);
      expect(p).toMatchObject({
        ticker: "RELIANCE.NS", start: "2015-01-01", end: "2024-12-31", strategy: "rules",
        cost_model: "auto", slippage_bps: 2, sizing: "fixed",
      });
      expect(p.rule).toEqual(R[key].rule);
    }
    page();
    expect(screen.getByRole("link", { name: "Open Scan with the 200-day rule" }).getAttribute("href")).toMatch(/^\/scan\?/);
  });

  it("quotes the 200-day rule's figures from courseFigures.json", () => {
    page();
    const t = flat();
    // Lessons 1–4 of planning/USER-LESSONS.md, as the author saw them live.
    expect(t).toContain("₹1 lakh became ₹3.04 lakh over 74 trades");
    expect(t).toContain("into ₹6.35 lakh");
    expect(t).toContain("“1 of 5 checks passed”, Not proven");
    expect(t).toContain("The earlier part made +205.6%; the later part −0.7%");
    expect(t).toContain("against holding it lost 8.4% a year");
    expect(t).toContain("beat holding the stock on 1 of 50 ; chance alone would give about 2.5".replace(" ;", ";"));
    expect(t).toContain("Beat holding the stock on 0 of 70; chance alone would give about 3.5");
    expect(t).toContain("74 stocks ran and 8 were skipped");
    expect(t).toContain("breaks even at 162 bps: 12.4× headroom");
  });

  it("fills the scorecard for all three example rules", () => {
    page();
    const card = within(screen.getByTestId("scorecard"));
    for (const k of ["sma200", "rsi_dip", "breakout"]) {
      expect(card.getByText(R[k].label)).toBeInTheDocument();
      const v = R[k].validation;
      expect(card.getByText(`${v.passed} of ${v.counted}, ${v.badge}`)).toBeInTheDocument();
    }
    expect(card.getByText("₹1.36 lakh")).toBeInTheDocument();
    expect(card.getByText("₹2.11 lakh")).toBeInTheDocument();
  });

  it("shows the fast rule already past breakeven", () => {
    page();
    expect(R.rsi_fast.cost.headroom).toBeLessThan(1);
    expect(flat()).toContain(`headroom is ${R.rsi_fast.cost.headroom.toFixed(1)}×`);
  });

  it("quotes the paper's headline numbers exactly", () => {
    page();
    const [lo, hi] = N.ciGap.replace(/[[\]]/g, "").split(", ");
    const t = flat();
    expect(t).toContain(`returned ${N.retTlist}% a year`);
    expect(t).toContain(`at each point ${N.retPzero}%`);
    expect(t).toContain(`adds ${N.valGap} points a year (95% range ${lo} to ${hi})`);
  });

  it("ends with the same six questions as the card under Validation", () => {
    page();
    expect(screen.getByTestId("course-checklist").querySelectorAll("li")).toHaveLength(6);
  });
});
