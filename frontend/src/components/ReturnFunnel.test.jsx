import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";

const api = vi.hoisted(() => ({ getAdminFunnel: vi.fn() }));
vi.mock("../api", () => api);

import ReturnFunnel, { share, windowShare } from "./ReturnFunnel";

describe("ReturnFunnel", () => {
  it("formats shares, and says 'not yet' for a week nobody has had", () => {
    expect(share(3, 5)).toBe("3 of 5 (60%)");
    expect(share(0, 0)).toBe("—");
    expect(windowShare({ eligible: 0, returned: 0 })).toBe("not yet");
    expect(windowShare({ eligible: 4, returned: 1 })).toBe("1 of 4 (25%)");
  });

  it("shows a row per sign-up week and a total", async () => {
    const w = (eligible, returned) => ({ eligible, returned });
    api.getAdminFunnel.mockResolvedValue({
      weeks: [
        { week: "2026-11-23", signed_up: 2, ran: 1, came_back: 1, week2: w(2, 1), week4: w(0, 0) },
        { week: "2026-11-02", signed_up: 4, ran: 3, came_back: 2, week2: w(4, 2), week4: w(4, 1) },
      ],
      total: { signed_up: 6, ran: 4, came_back: 3, week2: w(6, 3), week4: w(4, 1) },
      as_of: "2026-12-30",
    });
    render(<ReturnFunnel />);
    const rows = await screen.findAllByTestId("funnel-row");
    expect(rows).toHaveLength(3);
    expect(rows[0]).toHaveTextContent("23 Nov");
    expect(rows[0]).toHaveTextContent("not yet");
    expect(rows[1]).toHaveTextContent("1 of 4 (25%)");
    expect(rows[2]).toHaveTextContent("All 12 weeks");
    expect(rows[2]).toHaveTextContent("4 of 6 (67%)");
  });
});
