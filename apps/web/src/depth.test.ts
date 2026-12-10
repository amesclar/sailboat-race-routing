import { describe, expect, it } from "vitest";

import {
  type DepthPoint,
  type DepthReport,
  boundsText,
  boxNames,
  courseBounds,
  depthCoverage,
  stageText,
} from "./depth";

const BAY = { name: "San Francisco Bay", west: -122.55, south: 37.75, east: -122.3, north: 37.9 };
const SOUND = { name: "San Juan Islands", west: -123.2, south: 48.35, east: -122.55, north: 48.85 };

const REPORT: DepthReport = {
  available: true,
  source: "NOAA ENC Depth_Area (DEPARE), 1 km cells, MLLW: San Francisco Bay, San Juan Islands",
  retrieved_at: "2026-12-08",
  cell_deg: 0.008333,
  boxes: [BAY, SOUND],
};

const IN_THE_BAY: DepthPoint[] = [
  { latitude: 37.81, longitude: -122.45 },
  { latitude: 37.87, longitude: -122.4 },
];
const ROUND_THE_COUNTY: DepthPoint[] = [
  { latitude: 48.55, longitude: -122.95 },
  { latitude: 48.7, longitude: -122.7 },
];
const NORTH_SEA: DepthPoint[] = [
  { latitude: 56.0, longitude: 3.0 },
  { latitude: 56.1, longitude: 3.1 },
];

describe("what the depth report says about a course", () => {
  it("calls a course inside a recorded box checked", () => {
    expect(depthCoverage(REPORT, IN_THE_BAY)).toBe("checked");
    expect(depthCoverage(REPORT, ROUND_THE_COUNTY)).toBe("checked");
  });

  it("calls a course with no mark inside any box none, and one that straddles partial", () => {
    expect(depthCoverage(REPORT, NORTH_SEA)).toBe("none");
    expect(depthCoverage(REPORT, [IN_THE_BAY[0], NORTH_SEA[0]])).toBe("partial");
  });

  it("says nothing before the report arrives or before a mark is drawn", () => {
    expect(depthCoverage(null, IN_THE_BAY)).toBeNull();
    expect(depthCoverage(REPORT, [])).toBeNull();
  });

  it("never calls an unreadable grid checked", () => {
    const missing: DepthReport = {
      available: false,
      source: null,
      retrieved_at: null,
      cell_deg: null,
      boxes: [],
    };
    expect(depthCoverage(missing, IN_THE_BAY)).toBe("unavailable");
    expect(depthCoverage(missing, NORTH_SEA)).toBe("unavailable");
  });

  it("treats the edges of a box as the grid does: west and south inside, east and north out", () => {
    expect(depthCoverage(REPORT, [{ latitude: BAY.south, longitude: BAY.west }])).toBe("checked");
    expect(depthCoverage(REPORT, [{ latitude: BAY.north, longitude: BAY.west }])).toBe("none");
    expect(depthCoverage(REPORT, [{ latitude: BAY.south, longitude: BAY.east }])).toBe("none");
  });
});

describe("the notice's words", () => {
  it("names every recorded water in one sentence", () => {
    expect(boxNames(REPORT)).toBe("San Francisco Bay and San Juan Islands");
    expect(boxNames({ ...REPORT, boxes: [BAY] })).toBe("San Francisco Bay");
    expect(boxNames({ ...REPORT, boxes: [] })).toBe("");
  });

  it("takes the four edges of a course, and nothing from no marks", () => {
    expect(courseBounds(ROUND_THE_COUNTY)).toEqual({
      west: -122.95,
      south: 48.55,
      east: -122.7,
      north: 48.7,
    });
    expect(courseBounds([])).toBeNull();
  });

  it("names the box a recording covers, in the words the notice shows", () => {
    expect(
      boundsText({ west: -122.95, south: 48.55, east: -122.7, north: 48.7 }),
    ).toBe("Box: west -122.9500, south 48.5500, east -122.7000, north 48.7000.");
  });

  it("names each stage of a recording", () => {
    expect(stageText("queued")).toBe("queued");
    expect(stageText("fetching")).toBe("asking NOAA for this box's depth areas");
    expect(stageText("gridding")).toBe("building the 1 km grid");
    expect(stageText("done")).toBe("done");
  });
});
