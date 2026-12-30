/**
 * The paper page scrolls to the heading a link's #hash names, once the page is
 * in place: on a direct load and when a link inside the app opens it. Without a
 * hash it leaves the scroll alone.
 */
import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import WriteupPage from "./WriteupPage";
import Course from "./learn/course";

const ID = "it-is-not-just-the-nifty-500";
let scrolled;

beforeEach(() => {
  scrolled = [];
  Element.prototype.scrollIntoView = vi.fn(function scrollIntoView() {
    scrolled.push(this.id);
  });
});

afterEach(() => {
  delete Element.prototype.scrollIntoView;
});

const app = (entry) =>
  render(
    <MemoryRouter initialEntries={[entry]}>
      <Routes>
        <Route path="/learn/judge-a-trading-rule" element={<Course />} />
        <Route path="/writeup/paper" element={<WriteupPage name="writeup-paper" />} />
      </Routes>
    </MemoryRouter>,
  );

describe("paper page #section links", () => {
  it("scrolls to the heading on a direct load with a hash", async () => {
    app(`/writeup/paper#${ID}`);
    expect(document.getElementById(ID)?.tagName).toBe("H2");
    await waitFor(() => expect(scrolled).toEqual([ID]));
  });

  it("scrolls to the heading when step 7's link is followed inside the app", async () => {
    app("/learn/judge-a-trading-rule");
    fireEvent.click(screen.getByRole("link", { name: "It is not just the Nifty 500" }));
    await screen.findByRole("heading", { level: 2, name: "It is not just the Nifty 500" });
    await waitFor(() => expect(scrolled).toEqual([ID]));
  });

  it("does not scroll without a hash", async () => {
    app("/writeup/paper");
    await new Promise((r) => requestAnimationFrame(r));
    await new Promise((r) => setTimeout(r, 20));
    expect(scrolled).toEqual([]);
  });

  it("ignores a hash that names no heading", async () => {
    app("/writeup/paper#no-such-section");
    await new Promise((r) => setTimeout(r, 20));
    expect(scrolled).toEqual([]);
  });
});
