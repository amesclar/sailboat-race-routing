import { describe, expect, it } from "vitest";

import type { ConditionsReport, Plan } from "./api";
import {
  boatAt,
  instantOf,
  readingAt,
  ribbonAt,
  timelineOf,
  trackOf,
  trackPoint,
  waveHeightAt,
} from "./timeline";
import { distanceNm, sampleCourse } from "./waypoints";

const COURSE = sampleCourse();
/** The sample course's own lengths, so the boat's position is measured against the real track. */
const LEG_ONE = distanceNm(COURSE[0], COURSE[1]);
const LEG_TWO = distanceNm(COURSE[1], COURSE[2]);

/** Two legs off Tacoma, 10:00 → 10:45 → 11:16:40, with the drawn track's own distances. */
function planOf(legOne = LEG_ONE, legTwo = LEG_TWO): Plan {
  return {
    course_kind: "verified",
    distance_nm: legOne + legTwo,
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
        distance_nm: legOne,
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
        distance_nm: legTwo,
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
}

const PLAN = planOf();

const REPORT = {
  waves: {
    samples: [
      { at: "2026-11-07T10:00:00Z", height_m: 0.6, period_s: null, direction_deg: null },
      { at: "2026-11-07T12:00:00Z", height_m: 1, period_s: null, direction_deg: null },
    ],
  },
} as unknown as ConditionsReport;

describe("the plan's clock", () => {
  it("walks the boat from the first mark to the last along the drawn track", () => {
    const readings = timelineOf(PLAN, COURSE);

    const start = boatAt(COURSE, readings, 0);
    expect(start?.latitude).toBeCloseTo(COURSE[0].latitude, 6);
    expect(start?.longitude).toBeCloseTo(COURSE[0].longitude, 6);

    const finish = boatAt(COURSE, readings, PLAN.duration_seconds);
    expect(finish?.latitude).toBeCloseTo(COURSE[2].latitude, 6);
    expect(finish?.longitude).toBeCloseTo(COURSE[2].longitude, 6);
  });

  it("puts the boat halfway down a leg at half its minutes, pointing where the track runs", () => {
    const readings = timelineOf(PLAN, COURSE);

    const halfway = boatAt(COURSE, readings, 1350);

    expect(halfway?.reading.index).toBe(1);
    expect(distanceNm(COURSE[0], halfway!)).toBeCloseTo(LEG_ONE / 2, 2);
    expect(halfway?.headingDeg).toBeCloseTo(trackPoint(COURSE, LEG_ONE / 2)!.headingDeg, 6);
  });

  it("reads each leg's own samples, so a readout cannot drift from the schedule", () => {
    const readings = timelineOf(PLAN, COURSE);

    const first = readingAt(readings, 60);
    expect(first).toMatchObject({ index: 1, sail: "Spinnaker light", windFromDeg: 205 });
    expect(first?.windKnots).toBe(12);
    expect(first?.currentDriftKnots).toBe(0.58);

    // The mark between the legs belongs to the leg that starts there, the way the schedule reads it.
    const second = readingAt(readings, 2700);
    expect(second).toMatchObject({ index: 2, sail: "Genoa 2", windFromDeg: 212 });
    expect(second?.currentSetDeg).toBe(20);

    expect(readingAt(readings, 999_999)?.index).toBe(2);
    expect(readingAt([], 0)).toBeNull();
  });

  it("keeps the last few readings behind the boat and none ahead of it", () => {
    const readings = timelineOf(PLAN, COURSE);

    expect(ribbonAt(readings, 100)).toHaveLength(1);
    expect(ribbonAt(readings, 3000)).toHaveLength(2);
    // Behind the boat means at its own mark or earlier; the reading ahead is not drawn.
    expect(ribbonAt(readings, 0)[0]).toMatchObject({ latitude: COURSE[0].latitude });
  });

  it("names the wall clock the cursor is on, and the wave height at it", () => {
    expect(instantOf(PLAN, 0)).toBe("2026-11-07T10:00:00.000Z");
    expect(instantOf(PLAN, 2700)).toBe("2026-11-07T10:45:00.000Z");
    expect(instantOf({ ...PLAN, legs: [] }, 0)).toBeNull();

    // Walked between the fetched samples, held at either end of the window.
    expect(waveHeightAt(REPORT, instantOf(PLAN, 3600))).toBeCloseTo(0.8, 6);
    expect(waveHeightAt(REPORT, "2026-11-07T08:00:00Z")).toBe(0.6);
    expect(waveHeightAt(REPORT, "2026-11-07T20:00:00Z")).toBe(1);
    expect(waveHeightAt(null, instantOf(PLAN, 0))).toBeNull();
  });

  it("walks the line the router solved when the plan carries one (SCRUM-921)", () => {
    // A routed leg's points bend away from the chord, so a boat on the chord is on the wrong line.
    const routed = planOf();
    const bend = {
      latitude: COURSE[0].latitude + 0.05,
      longitude: COURSE[0].longitude + 0.02,
    };
    routed.legs[0].points = [
      {
        latitude: COURSE[0].latitude,
        longitude: COURSE[0].longitude,
        arrived_at: "2026-11-07T10:00:00Z",
      },
      { ...bend, arrived_at: "2026-11-07T10:20:00Z" },
      {
        latitude: COURSE[1].latitude,
        longitude: COURSE[1].longitude,
        arrived_at: "2026-11-07T10:45:00Z",
      },
    ];

    const track = trackOf(COURSE, routed.legs);
    expect(track).toHaveLength(3);

    const readings = timelineOf(routed, COURSE);
    const boat = boatAt(track, readings, 1350)!;
    const chordMiddle = {
      latitude: (COURSE[0].latitude + COURSE[1].latitude) / 2,
      longitude: (COURSE[0].longitude + COURSE[1].longitude) / 2,
    };
    // Halfway down the leg the boat is on the solved line, not on the chord between the marks.
    expect(distanceNm(boat, bend)).toBeLessThan(distanceNm(boat, chordMiddle));
  });

  it("draws the marks when the plan walked them", () => {
    expect(trackOf(COURSE, PLAN.legs)).toEqual(
      COURSE.map(({ latitude, longitude }) => ({ latitude, longitude })),
    );
  });

  it("holds the boat on the drawn line when the plan is longer than the marks", () => {
    // A routed plan measures its legs along the route; the chart draws the marks.
    const routed = planOf(LEG_ONE * 3, LEG_TWO * 3);
    const readings = timelineOf(routed, COURSE);
    const finish = boatAt(COURSE, readings, routed.duration_seconds);

    expect(finish?.latitude).toBeCloseTo(COURSE[2].latitude, 6);
    expect(trackPoint([], 3)).toBeNull();
    expect(trackPoint([COURSE[0]], 3)).toMatchObject({
      latitude: COURSE[0].latitude,
      headingDeg: 0,
    });
  });
});
