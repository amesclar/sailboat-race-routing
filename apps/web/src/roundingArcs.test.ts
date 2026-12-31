// The mark rounding drawn on the chart (SCRUM-1485): side, colour, minimum size and true path.

import { describe, expect, it } from "vitest";

import { ROUNDING_COLOURS, ROUNDING_MIN_PX, roundingArcs } from "./roundingArcs";
import type { Waypoint } from "./waypoints";

// 1000 px per degree, north up: y falls as latitude rises.
const project = (longitude: number, latitude: number) => ({
  x: (longitude + 122) * 1000,
  y: (48 - latitude) * 1000,
});
const unproject = (x: number, y: number) => ({
  longitude: x / 1000 - 122,
  latitude: 48 - y / 1000,
});

// The course runs north: Start at the south, the rounded mark in the middle, Finish in the north.
const COURSE: Waypoint[] = [
  { name: "Start", latitude: 47.9, longitude: -122 },
  { name: "Mark", latitude: 48, longitude: -122, rounding: "port" },
  { name: "Finish", latitude: 48.1, longitude: -122 },
];

function centreOf(coordinates: [number, number][]): { x: number; y: number } {
  const points = coordinates.map(([longitude, latitude]) => project(longitude, latitude));
  return {
    x: points.reduce((sum, point) => sum + point.x, 0) / points.length,
    y: points.reduce((sum, point) => sum + point.y, 0) / points.length,
  };
}

describe("the chart rounding arc (SCRUM-1485)", () => {
  it("draws the port arc in red on the right of the course and the starboard arc in green on the left", () => {
    // The straight course track passes through the mark, so the symbol is drawn.
    const track = COURSE.map((mark) => ({ latitude: mark.latitude, longitude: mark.longitude }));
    const port = roundingArcs(COURSE, track, project, unproject);
    expect(port).toHaveLength(1);
    expect(port[0]).toMatchObject({ side: "port", colour: ROUNDING_COLOURS.port });
    // Heading north on screen, right is east: the port arc's middle sits east of the mark.
    const markPx = project(-122, 48);
    expect(centreOf(port[0].coordinates).x).toBeGreaterThan(markPx.x);

    const starboardCourse: Waypoint[] = COURSE.map((mark, index) =>
      index === 1 ? { ...mark, rounding: "starboard" } : mark,
    );
    const starboard = roundingArcs(starboardCourse, track, project, unproject);
    expect(starboard[0]).toMatchObject({ side: "starboard", colour: ROUNDING_COLOURS.starboard });
    expect(centreOf(starboard[0].coordinates).x).toBeLessThan(markPx.x);
  });

  it("draws no arc for a mark with no side or for the start and finish", () => {
    const plain: Waypoint[] = COURSE.map((mark, index) =>
      index === 1 ? { ...mark, rounding: "none" } : mark,
    );
    expect(roundingArcs(plain, [], project, unproject)).toEqual([]);
    const start: Waypoint[] = [
      { name: "Start", latitude: 47.9, longitude: -122, rounding: "port" },
      { name: "Finish", latitude: 48.1, longitude: -122 },
    ];
    expect(roundingArcs(start, [], project, unproject)).toEqual([]);
  });

  it("keeps a minimum on-screen size when the real rounding is smaller", () => {
    // A track 3 px off the mark: smaller than the minimum, so the arc bulges to the minimum.
    const track = [
      { latitude: 48 - 40 / 1000, longitude: -122 + 3 / 1000 },
      { latitude: 48, longitude: -122 + 3 / 1000 },
      { latitude: 48 + 40 / 1000, longitude: -122 + 3 / 1000 },
    ];
    const [arc] = roundingArcs(COURSE, track, project, unproject);
    expect(arc).toBeDefined();
    const centre = centreOf(arc!.coordinates);
    const markPx = project(-122, 48);
    expect(Math.hypot(centre.x - markPx.x, centre.y - markPx.y)).toBeGreaterThan(10);
    // Every point is exactly the minimum radius from the mark.
    for (const [longitude, latitude] of arc!.coordinates) {
      const point = project(longitude, latitude);
      expect(Math.hypot(point.x - markPx.x, point.y - markPx.y)).toBeCloseTo(ROUNDING_MIN_PX, 3);
    }
  });

  it("colours the true track near the mark when the real rounding is larger than the minimum", () => {
    const track = [
      { latitude: 48 - 20 / 1000, longitude: -122 + 30 / 1000 },
      { latitude: 48, longitude: -122 + 30 / 1000 },
      { latitude: 48 + 20 / 1000, longitude: -122 + 30 / 1000 },
    ];
    const [arc] = roundingArcs(COURSE, track, project, unproject, 10);
    expect(arc?.coordinates[1]).toEqual([track[1].longitude, track[1].latitude]);
    for (const [longitude, latitude] of arc!.coordinates) {
      expect(project(longitude, latitude).x - project(-122, 48).x).toBeCloseTo(30, 3);
    }
  });
});
