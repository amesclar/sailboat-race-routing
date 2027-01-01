import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PlanInputsBlock } from "./PlanInputsBlock";
import { freshPlanInputs } from "./planInputs";

const INPUTS = freshPlanInputs({
  request: {
    course_id: 3,
    boat_id: 1,
    polar_set_id: 7,
    starts_at: "2026-11-07T15:00:00Z",
    change_margin: 0.02,
  },
  marks: 3,
  legName: "Day one",
  boatName: "J/120 - Generic",
  hull: "J/120",
  polarName: "J/120 generic",
  polarSource: "class seed",
  polarConfidence: "generic",
  modelLabel: null,
  timeZone: "America/Los_Angeles",
  conditionsNote: null,
  draftM: 2.13,
  classTable: "J/120 class table",
  sails: ["Main", "Genoa 1"],
  sailChangeSeconds: 90,
  tackGybeSeconds: 15,
});

describe("PlanInputsBlock", () => {
  it("starts closed as one Planned with line and opens on Show inputs (SCRUM-1262)", () => {
    render(<PlanInputsBlock inputs={INPUTS} />);

    const summary = screen.getByTestId("plan-inputs-summary");
    expect(summary).toHaveTextContent(/Planned with/);
    expect(summary).toHaveTextContent(/J\/120 - Generic/);
    expect(screen.queryByTestId("plan-inputs-list")).not.toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: /show inputs/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(toggle);

    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(toggle).toHaveTextContent("Hide inputs");
    const list = screen.getByTestId("plan-inputs-list");
    expect(list).toHaveTextContent("This plan was made with");
    for (const label of [
      "Boat",
      "Hull",
      "Draft",
      "Class table",
      "Sails on board",
      "Polar table",
      "Course",
      "Start",
      "Weather model",
      "Sail-change margin",
      "Crew sail-change time",
      "Tack/gybe time",
      "Wind, current, waves",
    ]) {
      expect(within(list).getByText(label)).toBeInTheDocument();
    }
    expect(within(list).queryByText("Route")).toBeNull();
    expect(list).not.toHaveTextContent("Route along the water");
    expect(list).toHaveTextContent("J/120 generic · generic polar");
    expect(list).toHaveTextContent("Source: class seed");
    expect(list).toHaveTextContent("Day one · 3 marks");
    expect(list).toHaveTextContent("Automatic (HRRR, then GFS)");
    expect(list).toHaveTextContent("no source recorded for this plan.");

    fireEvent.click(toggle);
    expect(screen.queryByTestId("plan-inputs-list")).not.toBeInTheDocument();
  });

  it("folds race, leg and Planned with into one header line with Show inputs at the end (SCRUM-1351)", () => {
    render(
      <PlanInputsBlock inputs={INPUTS} raceName="2026 Round Whidbey" legName="Leg 1" />,
    );

    const summary = screen.getByTestId("plan-inputs-summary");
    expect(summary).toHaveTextContent(/^2026 Round Whidbey, Leg 1 — Planned with /);
    // The toggle sits inside the line, so the header is one line of words (SCRUM-1312 part 2).
    expect(summary).toContainElement(screen.getByTestId("plan-inputs-toggle"));
  });

  it("copies the opened block as plain text from Copy plan inputs (SCRUM-1516)", async () => {
    const written: string[] = [];
    const original = Object.getOwnPropertyDescriptor(navigator, "clipboard");
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText: async (text: string) => {
          written.push(text);
        },
      },
    });
    try {
      render(<PlanInputsBlock inputs={INPUTS} />);
      fireEvent.click(screen.getByRole("button", { name: /show inputs/i }));
      fireEvent.click(screen.getByRole("button", { name: "Copy plan inputs" }));

      await waitFor(() =>
        expect(screen.getByRole("status")).toHaveTextContent("Plan inputs copied to clipboard"),
      );
      expect(written[0].split("\n")).toEqual([
        "This plan was made with",
        "Boat: J/120 - Generic",
        "  hull J/120",
        "Hull: J/120",
        "Draft: 2.13 m",
        "Class table: J/120 class table",
        "Sails on board: Main, Genoa 1",
        "Polar table: J/120 generic · generic polar",
        "  Source: class seed",
        "Course: Day one · 3 marks",
        expect.stringMatching(/^Start: Sat 7 Nov 2026 07:00 /),
        "  America/Los_Angeles",
        "Weather model: Automatic (HRRR, then GFS)",
        "Sail-change margin: 2%",
        "Crew sail-change time: 90 s",
        "Tack/gybe time: 15 s",
        "Wind, current, waves: no source recorded for this plan.",
      ]);
    } finally {
      if (original === undefined) {
        delete (navigator as { clipboard?: unknown }).clipboard;
      } else {
        Object.defineProperty(navigator, "clipboard", original);
      }
    }
  });
});
