import { fireEvent, render, screen, within } from "@testing-library/react";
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
  courseKind: "verified",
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
      "Polar table",
      "Course",
      "Start",
      "Weather model",
      "Sail-change margin",
      "Wind, current, waves",
    ]) {
      expect(within(list).getByText(label)).toBeInTheDocument();
    }
    expect(within(list).queryByText("Route")).toBeNull();
    expect(list).not.toHaveTextContent("Route along the water");
    expect(list).toHaveTextContent("J/120 generic · generic polar");
    expect(list).toHaveTextContent("Source: class seed");
    expect(list).toHaveTextContent("Day one · verified course · 3 marks");
    expect(list).toHaveTextContent("Automatic (HRRR, then GFS)");
    expect(list).toHaveTextContent("entered by hand for this plan.");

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
});
