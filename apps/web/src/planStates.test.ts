import { describe, expect, it } from "vitest";

import type { PlannedLeg } from "./api";
import { LEG_STATES, LEG_STATE_STYLE, legPaths, legStateFeatures } from "./planStates";
import type { Waypoint } from "./waypoints";

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 48.0, longitude: -122.0 },
  { name: "North mark", latitude: 48.1, longitude: -122.0 },
  { name: "East finish", latitude: 48.1, longitude: -121.9 },
];

function leg(index: number, state?: "planned" | "gap" | "provisional"): PlannedLeg {
  return {
    index,
    from_waypoint: `WP0${index}`,
    to_waypoint: `WP0${index + 1}`,
    from_mark: COURSE[index - 1]?.name ?? "Start",
    to_mark: COURSE[index]?.name ?? "Finish",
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

describe("the plan's legs on the chart (SCRUM-1107)", () => {
  it("gives every state its own line, so the chart reads without colour", () => {
    // Three states: a solid line, short dashes and long dashes. Two shades alone would not do, on a
    // phone or in the sun.
    const planned = LEG_STATE_STYLE.planned;
    const gap = LEG_STATE_STYLE.gap;
    const provisional = LEG_STATE_STYLE.provisional;

    expect(planned.dash).toBeNull();
    expect(gap.dash).not.toBeNull();
    expect(provisional.dash).not.toBeNull();
    expect(gap.dash).not.toEqual(provisional.dash);
    // Each carries a word and a colour as well: the label is the third way to read it.
    expect(LEG_STATES.map((state) => LEG_STATE_STYLE[state].label)).toEqual([
      "Planned",
      "Gap",
      "Estimated",
    ]);
    for (const state of LEG_STATES) {
      expect(LEG_STATE_STYLE[state].colour).toMatch(/^#[0-9a-f]{6}$/i);
    }
  });

  it("keeps each leg's state and draws the routed line when the leg has one", () => {
    const routed = leg(2, "provisional");
    routed.points = [
      { latitude: 48.05, longitude: -121.95, arrived_at: "2026-11-07T16:30:00Z" },
      { latitude: 48.1, longitude: -121.9, arrived_at: "2026-11-07T17:00:00Z" },
    ];

    const paths = legPaths(COURSE, [leg(1, "gap"), routed]);

    expect(paths.map((path) => path.state)).toEqual(["gap", "provisional"]);
    expect(paths.map((path) => path.label)).toEqual(["Gap", "Estimated"]);
    // The routed leg follows its own line; the other follows the chord between its marks.
    expect(paths[1]?.points).toEqual([
      { latitude: 48.05, longitude: -121.95 },
      { latitude: 48.1, longitude: -121.9 },
    ]);
    expect(paths[0]?.points).toEqual([
      { latitude: 48.0, longitude: -122.0 },
      { latitude: 48.1, longitude: -122.0 },
    ]);
  });

  it("groups the legs by state, one feature each, with the state on the feature", () => {
    const grouped = legStateFeatures(legPaths(COURSE, [leg(1, "gap"), leg(2, "provisional")]));

    expect(grouped.planned).toEqual([]);
    expect(grouped.gap).toHaveLength(1);
    expect(grouped.provisional).toHaveLength(1);
    expect(grouped.gap[0]?.properties).toEqual({ state: "gap", label: "Gap", leg: 1 });
    expect(grouped.provisional[0]?.geometry.coordinates).toEqual([
      [-122.0, 48.1],
      [-121.9, 48.1],
    ]);
  });

  it("reads a plan saved before the states existed as planned", () => {
    const paths = legPaths(COURSE, [leg(1)]);

    expect(paths[0]?.state).toBe("planned");
    expect(legStateFeatures(paths).planned).toHaveLength(1);
  });

  it("leaves out a leg whose marks are not on the course", () => {
    const grouped = legStateFeatures(legPaths(COURSE, [leg(3, "planned")]));

    expect(grouped.planned).toEqual([]);
  });
});
