import { describe, it, expect, beforeEach } from "vitest";
import { render as rtlRender, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import ValidationPanel from "./ValidationPanel";
import demoValidation from "../demoValidation.json";

// The checklist under the results links to the course, so the panel needs a router.
const render = (ui) => rtlRender(<MemoryRouter>{ui}</MemoryRouter>);

// The working opens with every section visible.
beforeEach(() => {
  try {
    localStorage.setItem("finertia-validation-working", "open");
  } catch {
    /* private mode: the test below still renders the verdict card */
  }
});

/** The demo payload reshaped into what the API returns for one rule. */
function ruleValidation() {
  const wf = demoValidation.walk_forward;
  return {
    ...demoValidation,
    strategy: "rules",
    walk_forward: {
      ...wf,
      combinations_tested: 1,
      best_params: {},
      deflated: { ...wf.deflated, n_trials: 1, expected_max_sharpe: 0, effective_trials: { computable: false } },
      overfitting: { computable: false, reason: "Only one parameter combination fits this period." },
      snooping: { ...wf.snooping, n_candidates: 1, best: { ...wf.snooping.best, params: {} }, cells: wf.snooping.cells.slice(0, 1) },
      user_params: null,
    },
    rolling_walk_forward: {
      ...demoValidation.rolling_walk_forward,
      strategy: "rules",
      folds: demoValidation.rolling_walk_forward.folds.map((f) => ({ ...f, best_params: {} })),
    },
  };
}

describe("ValidationPanel for a user's own rule", () => {
  it("describes one rule as written, not a search over a grid", () => {
    render(<ValidationPanel data={ruleValidation()} />);
    expect(screen.getByText("your rule as written, nothing tuned")).toBeInTheDocument();
    expect(screen.getByText("Earlier part")).toBeInTheDocument();
    expect(screen.getByText(/cannot see rules you tried before it/)).toBeInTheDocument();
    expect(screen.getByText("Sharpe ratio against zero")).toBeInTheDocument();
    expect(screen.getByText("Your rule against holding")).toBeInTheDocument();
    // The figures that only price a search are left out.
    for (const gone of ["Best parameters found", "Noise bar", "Reality Check", "Chosen parameters", /combinations tested/]) {
      expect(screen.queryByText(gone)).toBeNull();
    }
  });

  it("says nothing about choosing parameters in the gap note or the Sharpe label", () => {
    render(<ValidationPanel data={ruleValidation()} />);
    expect(screen.getByText(/the earlier part stops at/)).toBeInTheDocument();
    expect(screen.getByText(/would count in both parts/)).toBeInTheDocument();
    expect(screen.queryByText(/choosing these parameters/)).toBeNull();
    expect(screen.getByText("Earlier part's Sharpe")).toBeInTheDocument();
    expect(screen.queryByText("Selected Sharpe")).toBeNull();
  });

  it("explains why the two in-sample Sharpes differ", () => {
    render(<ValidationPanel data={ruleValidation()} />);
    expect(screen.getByTestId("dsr-sharpe-note")).toHaveTextContent(
      "Why 0.806 here and 0.748 in the earlier part card above"
    );
  });

  it("keeps the search wording for a built-in strategy", () => {
    render(<ValidationPanel data={demoValidation} />);
    expect(screen.getByText("Best parameters found")).toBeInTheDocument();
    expect(screen.getByText("Deflated Sharpe ratio")).toBeInTheDocument();
    expect(screen.queryByText("your rule as written, nothing tuned")).toBeNull();
    expect(screen.getByText(/choosing these parameters/)).toBeInTheDocument();
    expect(screen.getByText("Selected Sharpe")).toBeInTheDocument();
    expect(screen.getByTestId("dsr-sharpe-note")).toHaveTextContent("in the in-sample card above");
  });
});

describe("ValidationPanel — the checklist under the results", () => {
  it("shows the six questions even with the working closed, naming the checks that answer them", () => {
    localStorage.setItem("finertia-validation-working", "closed");
    render(<ValidationPanel data={ruleValidation()} />);
    const list = screen.getByTestId("trust-checklist");
    expect(list.querySelectorAll("li")).toHaveLength(6);
    expect(list).toHaveTextContent("Was the rule written down before the test");
    expect(list).toHaveTextContent("“Against holding” above.");
    expect(list).toHaveTextContent("members at the time");
    expect(list).toHaveTextContent("It is still not a forecast.");
  });

  it("names the grid check for a built-in strategy", () => {
    render(<ValidationPanel data={demoValidation} />);
    expect(screen.getByTestId("trust-checklist")).toHaveTextContent("“Whole grid” above.");
  });
});
