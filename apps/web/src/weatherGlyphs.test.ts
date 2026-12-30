import { describe, expect, it } from "vitest";

import type { PlannedLeg } from "./api";
import type { Waypoint } from "./waypoints";
import { glyphElement, glyphSvg, planGlyphs, pointAlong } from "./weatherGlyphs";

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 48, longitude: -122 },
  { name: "Finish", latitude: 49, longitude: -122 },
];

function leg(overrides: Partial<PlannedLeg> = {}): PlannedLeg {
  return {
    index: 0,
    from_waypoint: "WP01",
    to_waypoint: "WP02",
    from_mark: "Start",
    to_mark: "Finish",
    bearing_deg: 0,
    distance_nm: 0,
    twa_deg: 90,
    tws_knots: 12,
    wind_from_deg: 210,
    current_set_deg: 15,
    current_drift_knots: 0.6,
    boat_speed_knots: 6,
    ground_speed_knots: 6.2,
    sail: "J1",
    outside_range: false,
    started_at: "2026-11-07T10:00:00Z",
    arrived_at: "2026-11-07T10:10:00Z",
    ...overrides,
  };
}

describe("pointAlong", () => {
  it("walks the polyline in nautical miles and clamps to both ends", () => {
    expect(pointAlong(COURSE, -5)).toEqual({ latitude: 48, longitude: -122 });
    expect(pointAlong(COURSE, 30)).toEqual({ latitude: 48.5, longitude: -122 });
    expect(pointAlong(COURSE, 500)).toEqual({ latitude: 49, longitude: -122 });
  });

  it("has nothing to say about an empty course", () => {
    expect(pointAlong([], 0)).toBeNull();
  });
});

describe("planGlyphs", () => {
  it("puts one glyph at each leg's start, using the plan's own sampled reading", () => {
    const glyphs = planGlyphs(COURSE, [
      leg({ distance_nm: 30 }),
      leg({ index: 1, tws_knots: 25, wind_from_deg: 300, distance_nm: 30 }),
    ]);

    expect(glyphs).toHaveLength(2);
    expect(glyphs[0]).toMatchObject({ latitude: 48, longitude: -122, windKnots: 12 });
    expect(glyphs[1]).toMatchObject({ latitude: 48.5, longitude: -122, windFromDeg: 300 });
    expect(glyphs[1].feathers).toMatchObject({ fullBarbs: 2, halfBarbs: 1 });
    expect(glyphs[1].windKnots).toBe(25);
    expect(glyphs[1].current.id).toBe("moderate");
  });

  it("draws nothing before a course and a plan both exist", () => {
    expect(planGlyphs([], [leg()])).toEqual([]);
    expect(planGlyphs(COURSE, [])).toEqual([]);
  });

  it("keeps a routed plan's extra legs on the drawn course", () => {
    const glyphs = planGlyphs(COURSE, [
      leg({ distance_nm: 0 }),
      leg({ index: 1, distance_nm: 15 }),
      leg({ index: 2, distance_nm: 15 }),
      leg({ index: 3, distance_nm: 30 }),
    ]);

    expect(glyphs.map((glyph) => glyph.latitude)).toEqual([48, 48, 48.25, 48.5]);
  });
});

describe("glyphSvg", () => {
  it("turns the barb to where the wind comes from and the chevrons to where the water sets", () => {
    const svg = glyphSvg(planGlyphs(COURSE, [leg({ tws_knots: 65 })])[0]);

    expect(svg).toContain("rotate(210 24 24)");
    expect(svg).toContain("rotate(15 24 36)");
    expect(svg).toContain("L32 11"); // a pennant for each 50 kt
  });

  it("draws a calm circle below 2 kt", () => {
    const svg = glyphSvg(planGlyphs(COURSE, [leg({ tws_knots: 1 })])[0]);

    expect(svg).toContain("<circle");
    expect(svg).not.toContain("L32 9");
  });

  it("builds a chart marker whose click does not fall through to add a waypoint (SCRUM-1466)", () => {
    const element = glyphElement(planGlyphs(COURSE, [leg()])[0]);

    expect(element.getAttribute("aria-label")).toContain("12 kn of wind from 210°");
    expect(element.dataset.mapMarker).toBe("1");
  });
});
