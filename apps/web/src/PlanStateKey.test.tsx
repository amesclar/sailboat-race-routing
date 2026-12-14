import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Plan, PlannedLeg } from "./api";
import { PlanStateKey } from "./PlanStateKey";

function leg(index: number, state?: PlannedLeg["state"]): PlannedLeg {
  return {
    index,
    from_waypoint: `WP0${index}`,
    to_waypoint: `WP0${index + 1}`,
    from_mark: "Start",
    to_mark: "Finish",
    bearing_deg: 0,
    distance_nm: 6,
    twa_deg: 90,
    tws_knots: 12,
    wind_from_deg: 90,
    current_set_deg: 0,
    current_drift_knots: 0,
    boat_speed_knots: 7,
    ground_speed_knots: 7,
    sail: "Mainsail",
    outside_range: false,
    started_at: "2026-11-07T16:00:00Z",
    arrived_at: "2026-11-07T17:00:00Z",
    state,
  };
}

const PLAN: Plan = {
  course_kind: "verified",
  distance_nm: 6,
  duration_seconds: 3600,
  arrived_at: "2026-11-07T17:00:00Z",
  warnings: [],
  legs: [leg(1, "gap"), leg(2, "provisional")],
};

describe("PlanStateKey", () => {
  it("names all three states, each with its own line sample (SCRUM-1107)", () => {
    render(<PlanStateKey plan={PLAN} />);

    const key = screen.getByTestId("plan-state-key");
    expect(key).toHaveTextContent("Planned");
    expect(key).toHaveTextContent("Gap");
    expect(key).toHaveTextContent("Estimated");

    // Each state is its own row, and the row carries whether this plan holds it.
    expect(within(key).getByTestId("plan-state-planned")).toHaveAttribute("data-present", "false");
    expect(within(key).getByTestId("plan-state-gap")).toHaveAttribute("data-present", "true");

    // The gap's sample is dashed and the planned one is not: the picture is on the key too.
    const gapLine = within(key).getByTestId("plan-state-gap").querySelector("line");
    const plannedLine = within(key).getByTestId("plan-state-planned").querySelector("line");
    expect(gapLine?.getAttribute("stroke-dasharray")).toBeTruthy();
    expect(plannedLine?.getAttribute("stroke-dasharray")).toBeNull();
  });
});
