import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Manoeuvre, Plan, PlannedLeg } from "./api";
import { ManoeuvreKey } from "./ManoeuvreKey";

function leg(index: number, manoeuvres?: Manoeuvre[]): PlannedLeg {
  return {
    index,
    from_waypoint: `WP0${index}`,
    to_waypoint: `WP0${index + 1}`,
    from_mark: "Start",
    to_mark: "Finish",
    bearing_deg: 0,
    distance_nm: 6,
    twa_deg: 30,
    tws_knots: 12,
    wind_from_deg: 0,
    current_set_deg: 0,
    current_drift_knots: 0,
    boat_speed_knots: 6,
    ground_speed_knots: 6,
    sail: "Genoa 2",
    outside_range: false,
    started_at: "2026-11-07T16:00:00Z",
    arrived_at: "2026-11-07T17:00:00Z",
    manoeuvres,
  };
}

function plan(legs: PlannedLeg[]): Plan {
  return {
    course_kind: "verified",
    distance_nm: 6,
    duration_seconds: 3600,
    arrived_at: "2026-11-07T17:00:00Z",
    warnings: [],
    legs,
  };
}

const TACK: Manoeuvre = {
  kind: "tack",
  latitude: 48.31,
  longitude: -122.4,
  arrived_at: "2026-11-07T16:20:00Z",
};
const GYBE: Manoeuvre = {
  kind: "gybe",
  latitude: 48.32,
  longitude: -122.41,
  arrived_at: "2026-11-07T16:35:00Z",
};

describe("ManoeuvreKey", () => {
  it("shows the two counts and both marks for a routed plan with turns (SCRUM-1124)", () => {
    render(<ManoeuvreKey plan={plan([leg(1, [TACK, TACK]), leg(2, [GYBE])])} />);

    const key = screen.getByTestId("manoeuvre-key");
    expect(within(key).getByTestId("manoeuvre-counts")).toHaveTextContent("Tacks 2 · Gybes 1");
    expect(within(key).getByTestId("manoeuvre-tack")).toHaveAttribute("data-present", "true");
    expect(within(key).getByTestId("manoeuvre-gybe")).toHaveAttribute("data-present", "true");
    expect(within(key).getByTestId("manoeuvre-tack")).toHaveTextContent("T");
    expect(within(key).getByTestId("manoeuvre-tack")).toHaveTextContent("Tack");
    expect(within(key).getByTestId("manoeuvre-gybe")).toHaveTextContent("G");
    expect(within(key).getByTestId("manoeuvre-gybe")).toHaveTextContent("Gybe");
  });

  it("counts zero and names no mix for a walked plan (SCRUM-1124)", () => {
    render(<ManoeuvreKey plan={plan([leg(1)])} />);

    const key = screen.getByTestId("manoeuvre-key");
    expect(within(key).getByTestId("manoeuvre-counts")).toHaveTextContent("Tacks 0 · Gybes 0");
    expect(within(key).getByTestId("manoeuvre-tack")).toHaveAttribute("data-present", "false");
    expect(within(key).getByTestId("manoeuvre-gybe")).toHaveAttribute("data-present", "false");
  });
});
