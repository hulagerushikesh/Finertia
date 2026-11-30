import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import Alerts, { howToAdd } from "./Alerts";

// The real api module starts Firebase, which needs keys CI does not have.
vi.mock("../api", () => ({ saveAlert: vi.fn(), setAlertActive: vi.fn(), deleteAlert: vi.fn() }));

const empty = { alerts: [], max: 10, emails: false };

describe("Alerts", () => {
  it("is shown to a new member and says what is missing", () => {
    render(<Alerts state={empty} rule={null} list={null} hasRules={false} hasLists={false} onChange={() => {}} />);
    expect(screen.getByRole("region", { name: "Evening alerts" })).toBeTruthy();
    expect(screen.getByText(/needs a saved rule and a list/)).toBeTruthy();
  });

  it("names the one thing still missing", () => {
    expect(howToAdd(false, true)).toMatch(/needs a saved rule\./);
    expect(howToAdd(true, false)).toMatch(/needs a list of your own stocks/);
    expect(howToAdd(true, true)).toMatch(/choose a saved rule and one of your lists/);
  });
});
