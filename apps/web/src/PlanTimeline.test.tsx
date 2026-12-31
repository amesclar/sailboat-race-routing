import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { ConditionsReport, Plan } from "./api";
import { clock } from "./format";
import { PlanTimeline } from "./PlanTimeline";
import { DEFAULT_SETTINGS } from "./settings";
import { timelineOf } from "./timeline";
import { sampleCourse } from "./waypoints";

const PLAN: Plan = {
  distance_nm: 12.4,
  duration_seconds: 4600,
  arrived_at: "2026-11-07T11:16:40Z",
  warnings: [],
  legs: [
    {
      index: 1,
      from_waypoint: "WP01",
      to_waypoint: "WP02",
      from_mark: "Start",
      to_mark: "Peapod Rocks",
      bearing_deg: 312,
      distance_nm: 6.2,
      twa_deg: 102,
      tws_knots: 12,
      wind_from_deg: 205,
      current_set_deg: 14,
      current_drift_knots: 0.58,
      boat_speed_knots: 7.9,
      ground_speed_knots: 8.2,
      sail: "Spinnaker light",
      outside_range: false,
      started_at: "2026-11-07T10:00:00Z",
      arrived_at: "2026-11-07T10:45:00Z",
      warnings: [],
    },
    {
      index: 2,
      from_waypoint: "WP02",
      to_waypoint: "WP03",
      from_mark: "Peapod Rocks",
      to_mark: "Finish",
      bearing_deg: 140,
      distance_nm: 6.2,
      twa_deg: 70,
      tws_knots: 12,
      wind_from_deg: 212,
      current_set_deg: 20,
      current_drift_knots: 0.82,
      boat_speed_knots: 6.9,
      ground_speed_knots: 7.1,
      sail: "Genoa 2",
      outside_range: false,
      started_at: "2026-11-07T10:45:00Z",
      arrived_at: "2026-11-07T11:16:40Z",
      warnings: [],
    },
  ],
};

const READINGS = timelineOf(PLAN, sampleCourse());

const REPORT = {
  waves: {
    samples: [
      { at: "2026-11-07T10:00:00Z", height_m: 0.6, period_s: null, direction_deg: null },
      { at: "2026-11-07T12:00:00Z", height_m: 1, period_s: null, direction_deg: null },
    ],
  },
} as unknown as ConditionsReport;

function show(seconds: number, report: ConditionsReport | null = null) {
  const onChange = vi.fn();
  render(
    <PlanTimeline
      plan={PLAN}
      readings={READINGS}
      seconds={seconds}
      onChange={onChange}
      report={report}
      units={DEFAULT_SETTINGS.units}
    />,
  );
  return onChange;
}

describe("PlanTimeline", () => {
  it("spans the plan's own minutes and reads the first leg at the start", () => {
    show(0);

    const slider = screen.getByTestId("time-cursor") as HTMLInputElement;
    expect(slider.min).toBe("0");
    // The plan runs 4600 s; the slider lands on whole minutes, so its last stop is 4560 s.
    expect(slider.max).toBe("4560");
    expect(slider.value).toBe("0");
    expect(screen.getByTestId("cursor-clock")).toHaveTextContent(
      clock("2026-11-07T10:00:00Z"),
    );
    expect(screen.getByTestId("cursor-elapsed")).toHaveTextContent("start");
    expect(screen.getByTestId("cursor-leg")).toHaveTextContent("WP01 → WP02");
    expect(screen.getByTestId("cursor-sail")).toHaveTextContent("Spinnaker light");
    expect(screen.getByTestId("cursor-wind")).toHaveTextContent("205° at 12.0 kn");
    expect(screen.getByTestId("cursor-current")).toHaveTextContent("014° at 0.58 kn");
    expect(screen.getByTestId("cursor-ground")).toHaveTextContent("8.20 kn");
    expect(screen.getByTestId("cursor-waves")).toHaveTextContent("not fetched");
  });

  it("asks the page for the minute the slider names", () => {
    const onChange = show(0);

    fireEvent.change(screen.getByTestId("time-cursor"), { target: { value: "2700" } });

    expect(onChange).toHaveBeenCalledWith(2700);
  });

  it("reads the second leg once the clock passes its mark", () => {
    show(2700);

    expect(screen.getByTestId("cursor-clock")).toHaveTextContent(
      clock("2026-11-07T10:45:00Z"),
    );
    expect(screen.getByTestId("cursor-sail")).toHaveTextContent("Genoa 2");
    expect(screen.getByTestId("cursor-wind")).toHaveTextContent("212° at 12.0 kn");
    expect(screen.getByTestId("cursor-current")).toHaveTextContent("020° at 0.82 kn");
  });

  it("steps ten minutes at a time and stops at the start", () => {
    const onChange = show(0);

    expect(screen.getByTestId("cursor-back")).toBeDisabled();
    fireEvent.click(screen.getByTestId("cursor-forward"));

    expect(onChange).toHaveBeenCalledWith(600);
  });

  it("stops the forward step at the finish, for a duration that is not whole minutes (SCRUM-876)", () => {
    const onChange = show(4560);

    // 4560 s is the last minute the slider can reach on a 4600 s plan, and the clock reads the
    // arrival minute there, so it is the finish: forward is off, back steps ten minutes.
    expect(screen.getByTestId("cursor-clock")).toHaveTextContent(clock("2026-11-07T11:16:00Z"));
    expect(screen.getByTestId("cursor-forward")).toBeDisabled();
    fireEvent.click(screen.getByTestId("cursor-back"));

    expect(onChange).toHaveBeenCalledWith(3960);
  });

  it("treats a page that names the exact duration as the finish too", () => {
    show(4600);

    expect((screen.getByTestId("time-cursor") as HTMLInputElement).value).toBe("4560");
    expect(screen.getByTestId("cursor-forward")).toBeDisabled();
  });

  it("shows the fetched wave series, walked to the cursor's minute", () => {
    show(0, REPORT);

    expect(screen.getByTestId("cursor-waves")).toHaveTextContent("0.60 m");
    expect(screen.getByTestId("cursor-waves")).toHaveTextContent("ref. only");
  });

  it("walks the wave height between its samples", () => {
    show(3600, REPORT);

    expect(screen.getByTestId("cursor-waves")).toHaveTextContent("0.80 m");
  });

  it("hides the weather rows and note while a saved plan is open, and restores them after (SCRUM-1498)", () => {
    const onChange = vi.fn();
    const common = {
      plan: PLAN,
      readings: READINGS,
      seconds: 0,
      onChange,
      report: REPORT,
      units: DEFAULT_SETTINGS.units,
    };
    const { rerender } = render(<PlanTimeline {...common} hideWeather />);

    // The slider row and the row under it stay.
    expect(screen.getByTestId("time-cursor")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-clock")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-elapsed")).toHaveTextContent("start");
    expect(screen.getByTestId("cursor-back")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-forward")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-leg")).toHaveTextContent("WP01 → WP02");
    expect(screen.getByTestId("cursor-sail")).toHaveTextContent("Spinnaker light");
    // No Wind, Current, Waves or Ground line and no note line.
    expect(screen.queryByTestId("cursor-wind")).toBeNull();
    expect(screen.queryByTestId("cursor-current")).toBeNull();
    expect(screen.queryByTestId("cursor-waves")).toBeNull();
    expect(screen.queryByTestId("cursor-ground")).toBeNull();
    expect(screen.queryByTestId("cursor-note")).toBeNull();

    // Closing the saved plan brings the full card back.
    rerender(<PlanTimeline {...common} />);
    expect(screen.getByTestId("cursor-wind")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-current")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-waves")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-ground")).toBeInTheDocument();
    expect(screen.getByTestId("cursor-note")).toBeInTheDocument();
  });

  it("words the fresh plan note as the card's own samples (SCRUM-1498)", () => {
    show(0);

    const note = screen.getByTestId("cursor-note");
    expect(note).toHaveTextContent(
      "The card shows the wind and current the plan read at the start of the leg the boat is on; the planner itself reads the weather along the track. Dragging fetches nothing. Waves come from the conditions fetch, at the start mark.",
    );
    expect(note).not.toHaveTextContent("hold from the mark it starts at");
  });

  it("reads speeds in the page's units", () => {
    render(
      <PlanTimeline
        plan={PLAN}
        readings={READINGS}
        seconds={0}
        onChange={() => undefined}
        units={{ ...DEFAULT_SETTINGS.units, speed: "km/h" }}
      />,
    );

    expect(screen.getByTestId("cursor-wind")).toHaveTextContent("22.2 km/h");
    expect(screen.getByTestId("cursor-ground")).toHaveTextContent("15.19 km/h");
  });
});
