// SCRUM-1480: one expandable legend covers marks, waypoints and sail changes, the track states and
// the weather glyphs.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Plan } from "./api";
import { MapLegend } from "./MapLegend";

const PLAN: Plan = {
  distance_nm: 6.2,
  duration_seconds: 3750,
  arrived_at: "2026-11-07T11:02:30Z",
  warnings: [],
  legs: [
    {
      index: 1,
      from_waypoint: "WP01",
      to_waypoint: "WP02",
      from_mark: "Start",
      to_mark: "Finish",
      bearing_deg: 34,
      distance_nm: 6.2,
      twa_deg: 90,
      tws_knots: 12,
      wind_from_deg: 124,
      current_set_deg: 15,
      current_drift_knots: 0.5,
      boat_speed_knots: 6.4,
      ground_speed_knots: 6.1,
      sail: "Genoa 2",
      outside_range: false,
      started_at: "2026-11-07T10:00:00Z",
      arrived_at: "2026-11-07T11:02:30Z",
      warnings: [],
      points: [],
    },
  ],
};

describe("MapLegend (SCRUM-1480)", () => {
  it("stays closed until opened and then names every symbol the chart draws", () => {
    render(<MapLegend plan={PLAN} weatherSource="HRRR; current from Port Townsend" />);
    const legend = screen.getByTestId("map-legend");
    expect(legend.tagName).toBe("DETAILS");
    expect((legend as HTMLDetailsElement).open).toBe(false);

    fireEvent.click(within(legend).getByText("Legend"));
    expect((legend as HTMLDetailsElement).open).toBe(true);
    expect(legend).toHaveTextContent("Marks");
    expect(legend).toHaveTextContent("M01..Mnn");
    expect(legend).toHaveTextContent("Waypoints and sail changes");
    expect(legend).toHaveTextContent("Tacks 0 · Gybes 0");
    expect(legend).toHaveTextContent("Track");
    expect(legend).toHaveTextContent(/Planned — solid line point to point/);
    expect(legend).toHaveTextContent(/through each tack and gybe/);
    expect(legend).toHaveTextContent(/Gap — broken track/);
    expect(legend).toHaveTextContent(/Estimated — dashed track/);
    expect(legend).toHaveTextContent("Weather glyphs");
    expect(legend).toHaveTextContent(/Wind barb — wind speed and direction/);
    expect(legend).toHaveTextContent(/Current chevron — current set and drift/);
    expect(legend).toHaveTextContent(/Wave arrow — wave height and direction/);
    expect(legend).toHaveTextContent("Wind and current: HRRR; current from Port Townsend.");
  });
});
