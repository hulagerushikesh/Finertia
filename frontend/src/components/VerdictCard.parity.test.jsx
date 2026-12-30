// AC25 (brief 2026-12-30-rule-scorecard): the Validation tab, the scorecard job
// and the course count the same checks the same way. The backend's
// scorecard.verdict_card is tested against this same fixture in
// backend/tests/test_scorecard.py.
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import fixture from "../../../backend/tests/fixtures/verdict_cases.json";
import VerdictCard, { readChecks } from "./VerdictCard";

describe("VerdictCard matches the shared verdict fixture", () => {
  it("has the cases the brief asks for", () => {
    expect(fixture.cases.length).toBeGreaterThanOrEqual(4);
  });

  for (const c of fixture.cases) {
    it(c.name, () => {
      const checks = readChecks(c.payload);
      const tones = Object.fromEntries(checks.map((k) => [k.name, k.tone]));
      expect(tones).toEqual(c.expected.checks);

      render(<VerdictCard data={c.payload} />);
      expect(screen.getByText(c.expected.badge)).toBeInTheDocument();
      if (c.expected.counted > 0) {
        expect(
          screen.getByRole("heading", {
            name: `${c.expected.passed} of ${c.expected.counted} checks passed.`,
          }),
        ).toBeInTheDocument();
      }
    });
  }
});
