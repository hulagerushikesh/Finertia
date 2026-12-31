/**
 * The guided course quotes the engine's numbers (courseFigures.json, written by
 * backend/scripts/build_course_figures.py) and the paper's (numbers.tex). These
 * tests fail if a sentence and its source drift apart, or if a step's button
 * stops opening the set-up it describes.
 */
import React from "react";
import { readFileSync } from "node:fs";
import path from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import Course, { courseLink } from "./course";
import { decodeParams } from "../../utils/permalink";
import FIG from "../../lib/courseFigures.json";
import { slug } from "../../lib/markdown";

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

  // Brief 2026-12-30-rule-scorecard, AC15: step 5 points to the workspace
  // button, and Lesson 5 in USER-LESSONS.md says the same.
  it("step 5 says the workspace button fills the scorecard, and links there", () => {
    page();
    const step5 = document.getElementById("step-5");
    expect(step5).toContainElement(screen.getByTestId("scorecard"));
    const note = screen.getByTestId("scorecard-button-note");
    expect(step5).toContainElement(note);
    expect(note.textContent).toContain("Scorecard for this rule");
    expect(note.textContent).toContain("uses 1 validation and 1 run");
    const link = within(note).getByRole("link", { name: "Open the 200-day rule in the workspace" });
    expect(link.getAttribute("href")).toBe(courseLink("dashboard", "sma200"));
    const lessons = readFileSync(path.resolve(__dirname, "../../../../planning/USER-LESSONS.md"), "utf8");
    const lesson5 = lessons.slice(lessons.indexOf("## Lesson 5"), lessons.indexOf("## Lesson 6"));
    expect(lesson5).toContain("**Scorecard for this rule**");
    expect(lesson5).toContain("1 validation and 1 run");
  });

  // Brief 2026-12-31-compare-two-rules, AC27.
  it("says in step 6 and Lesson 6 how to compare the 200-day and 2-day RSI rules, typing no new figure", () => {
    page();
    const note = screen.getByTestId("compare-note");
    expect(document.getElementById("step-6")).toContainElement(note);
    const t = note.textContent.replace(/\s+/g, " ");
    for (const s of ["compare the 200-day rule with the 2-day RSI rule", "Scorecard for this rule", "Keep to compare",
      "run the second rule and press Scorecard again", "one validation per card", "lost on a reload"]) {
      expect(t).toContain(s);
    }
    // No figure beyond the rules' own names.
    expect(t.replace(/200-day|2-day/g, "")).not.toMatch(/\d/);
    const lessons = readFileSync(path.resolve(__dirname, "../../../../planning/USER-LESSONS.md"), "utf8");
    const lesson6 = lessons.slice(lessons.indexOf("## Lesson 6"), lessons.indexOf("## Lesson 7")).replace(/\s+/g, " ");
    for (const s of ["compare the 200-day rule with the 2-day RSI rule", "**Keep to compare**", "one validation per card", "lost on a reload"]) {
      expect(lesson6).toContain(s);
    }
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

  describe("step 7", () => {
    const step7 = () => {
      page();
      return document.getElementById("step-7");
    };
    const text = (el) => el.textContent.replace(/\s+/g, " ");
    const range = (macro) => N[macro].replace(/[[\]]/g, "").split(", ");
    const s = R.sma200;

    it("compares the two step 4 scans of the 200-day rule from courseFigures.json", () => {
      const box = within(step7()).getByTestId("expect");
      const t = text(box);
      expect(t).toContain("The 200-day rule");
      expect(t).toContain(`${FIG.start.slice(0, 4)}–${FIG.end.slice(0, 4)}`);
      expect(t).toContain("2015–2024");
      const [today, members] = within(box).getByTestId("step7-compare").children;
      expect(text(today)).toContain("Today’s list");
      expect(text(today)).toContain(`Made money on ${s.today.made_money} of ${s.today.ran}`);
      expect(text(today)).toContain(`Median Sharpe ${s.today.median_sharpe.toFixed(2)}`);
      expect(text(members)).toContain("Members at the time");
      expect(text(members)).toContain(`Made money on ${s.members.made_money} of ${s.members.ran}`);
      expect(text(members)).toContain(`Median Sharpe ${s.members.median_sharpe.toFixed(2)}`);
      // Today's values, as the author saw them live.
      expect(text(today)).toContain("47 of 50");
      expect(text(today)).toContain("0.49");
      expect(text(members)).toContain("56 of 74");
      expect(text(members)).toContain("0.28");
    });

    it("says the comparison is a hint, why, and what the paper changes", () => {
      const caveat = text(within(step7()).getByTestId("step7-caveat"));
      expect(caveat).toContain("This is a hint, not the measurement.");
      expect(caveat).toContain("scored only while it was in the index, so the stocks cover different periods");
      expect(caveat).toContain("changes only the list");
    });

    it("splits the gap into its two mistakes from numbers.tex", () => {
      const t = text(step7());
      expect(t).toContain(`Companies that left the index are missing from today’s list: ${N.valSurv} points a year`);
      expect(t).toContain(`Companies are counted before they joined, often just after a strong run: ${N.valLook} points a year`);
    });

    it("prints each index figure with its own period from main.tex, both equal-weight", () => {
      const main = readFileSync(path.resolve(__dirname, "../../../../planning/research/paper/main.tex"), "utf8");
      const indices = main.slice(main.indexOf("\\label{sec:indices}"), main.indexOf("\\paragraph{Nifty Next 50"));
      // The Nifty 50 window is the section's common window; the Nifty 500 one its "full" window.
      const [, m1, y1, m2, y2] = indices.match(/compared over (\w+) (\d{4})--(\w+) (\d{4})/);
      const fiftyPeriod = `${m1.slice(0, 3)} ${y1} – ${m2.slice(0, 3)} ${y2}`;
      expect(fiftyPeriod).toBe("May 2016 – Dec 2025");
      const [, f1, f2] = indices.match(/full\s+(\d{4})--(\d{4}) window/);
      const fiveHundredPeriod = `${f1}–${f2}`;
      expect(fiveHundredPeriod).toBe("2015–2025");

      const [five, fifty] = within(step7()).getByTestId("step7-indices").querySelectorAll("li");
      const [lo, hi] = range("ciGap");
      expect(text(five)).toBe(`Nifty 500, equal-weight, ${fiveHundredPeriod}: ${N.valGap} points a year (95% range ${lo} to ${hi})`);
      const [flo, fhi] = range("ixGapCiFifty");
      expect(text(fifty)).toBe(`Nifty 50, equal-weight, ${fiftyPeriod}: ${N.ixGapFifty} points a year (95% range ${flo} to ${fhi})`);
      expect(N.ixGapFifty).toBe("7.1");
      expect([flo, fhi]).toEqual(["4.5", "10.2"]);
    });

    it("links to the paper page's section on other indices", () => {
      const summary = readFileSync(path.resolve(__dirname, "../../../../planning/research/paper-summary.md"), "utf8");
      const heading = summary.split("\n").find((l) => l === "## It is not just the Nifty 500");
      expect(heading).toBeDefined();
      const href = `/writeup/paper#${slug(heading.slice(3))}`;
      const links = within(step7()).getAllByRole("link").map((a) => a.getAttribute("href"));
      expect(links).toContain(href);
      expect(href).toBe("/writeup/paper#it-is-not-just-the-nifty-500");
    });

    it("keeps the closing question and hides one answer in a closed details", () => {
      const el = step7();
      expect(text(el)).toContain("a website shows a strategy tested on “the Nifty 50 stocks” over ten years");
      const details = within(el).getByTestId("step7-answer");
      expect(details.tagName).toBe("DETAILS");
      expect(details.hasAttribute("open")).toBe(false);
      expect(details.querySelector("summary")).not.toBeNull();
      expect(details.firstElementChild.tagName).toBe("SUMMARY");
      expect(text(details)).toContain(
        "Which list: the members today, or at the time? If today’s, how were companies that left handled?",
      );
    });

    it("renders step 7 into static HTML with the answer closed", () => {
      const html = renderToStaticMarkup(<MemoryRouter><Course /></MemoryRouter>);
      const at = html.indexOf('id="step-7"');
      const part = html.slice(at, html.indexOf('id="checklist"'));
      expect(part).toContain("This is a hint, not the measurement.");
      expect(part).toMatch(/<details[^>]*data-testid="step7-answer"[^>]*>/);
      expect(part.match(/<details[^>]*>/)[0]).not.toMatch(/\bopen\b/);
    });

    it("matches Lesson 7 in planning/USER-LESSONS.md", () => {
      const md = readFileSync(path.resolve(__dirname, "../../../../planning/USER-LESSONS.md"), "utf8");
      const lesson = md.slice(md.indexOf("## Lesson 7"), md.indexOf("## The checklist to keep")).replace(/\s+/g, " ");
      for (const v of [
        `${s.today.made_money} of ${s.today.ran}`, `${s.members.made_money} of ${s.members.ran}`,
        s.today.median_sharpe.toFixed(2), s.members.median_sharpe.toFixed(2),
        N.valSurv, N.valLook, N.ixGapFifty, N.valGap,
        "47 of 50", "56 of 74", "0.49", "0.28", "6.2", "4.6", "7.1", "10.8",
        "2015–2024", "2015–2025", "May 2016 – Dec 2025",
        "This is a hint, not the measurement.", "changes only the list",
        "https://finertia.hulage.in/writeup/paper#it-is-not-just-the-nifty-500",
        "Which list: the members today, or at the time? If today's, how were companies that left handled?",
      ]) {
        expect(lesson).toContain(v);
      }
    });
  });

  it("ends with the same six questions as the card under Validation", () => {
    page();
    expect(screen.getByTestId("course-checklist").querySelectorAll("li")).toHaveLength(6);
  });
});
