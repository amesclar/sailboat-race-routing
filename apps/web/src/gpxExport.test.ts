// The course and waypoint GPX files built in the page (SCRUM-1491).

import { describe, expect, it } from "vitest";

import { gpxContents } from "./gpx";
import {
  fileDate,
  gpxFileName,
  marksAndWaypointsGpx,
  marksGpx,
  marksNameRoundingSide,
  waypointsGpx,
} from "./gpxExport";
import type { PlanWaypoint, Waypoint } from "./waypoints";

const MARKS: Waypoint[] = [
  { name: "Start", latitude: 47.2805, longitude: -122.4415 },
  { name: "Peapod Rocks", latitude: 47.3412, longitude: -122.5127, rounding: "port" },
  { name: "Finish", latitude: 47.3098, longitude: -122.3872 },
];

const WAYPOINTS: PlanWaypoint[] = [
  { id: "WP02", latitude: 47.3, longitude: -122.5, kind: "tack", order: 2, user_moved: false },
  { id: "WP01", latitude: 47.29, longitude: -122.47, kind: "start", order: 1, user_moved: false },
];

describe("the GPX files built in the page (SCRUM-1491)", () => {
  it("writes marks only, with their labels, roles and sides and no track", () => {
    const text = marksGpx(MARKS);

    expect(text).toContain("<name>M01</name>");
    expect(text).toContain("<desc>Start</desc>");
    expect(text).toContain("role: start; side: none");
    expect(text).toContain("role: round; side: port");
    expect(text).not.toContain("<trk>");
    expect(text).not.toContain("plan export");
  });

  it("writes waypoints for a track as one track named by kind and id, with no wpt", () => {
    const text = waypointsGpx(WAYPOINTS, "Day one");

    expect(text).toContain("<trk>");
    expect(text).not.toContain("<wpt");
    expect(text).not.toContain("plan export");
    expect(text.indexOf("start WP01")).toBeLessThan(text.indexOf("tack WP02"));
    expect(text).toContain("<name>tack WP02</name>");
  });

  it("writes marks and waypoints together and names their file", () => {
    const text = marksAndWaypointsGpx(MARKS, WAYPOINTS, "Day one");
    expect(text).toContain("<wpt");
    expect(text).toContain("<name>M02</name>");
    expect(text).toContain("<name>tack WP02</name>");
    expect(text).not.toContain("plan export");

    const day = new Date(2026, 11, 31);
    expect(gpxFileName("Day one", "marks", day)).toBe("day-one-marks-2026-12-31.gpx");
    expect(gpxFileName("Day one", "waypoints", day)).toBe("day-one-waypoints-2026-12-31.gpx");
    expect(gpxFileName("Day one", "marks-waypoints", day)).toBe(
      "day-one-marks-waypoints-2026-12-31.gpx",
    );
    expect(gpxFileName("Day one", "planned-route", day)).toBe(
      "day-one-planned-route-2026-12-31.gpx",
    );
  });

  it("says whether a mark names a rounding side", () => {
    expect(marksNameRoundingSide(MARKS)).toBe(true);
    expect(marksNameRoundingSide(MARKS.filter((mark) => mark.rounding === undefined))).toBe(false);
  });

  it("reads the marks and tracks a file holds before an upload asks", () => {
    const gpx = (body: string) =>
      `<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1" creator="t">${body}</gpx>`;
    const marks = '<wpt lat="47.2" lon="-122.4"><name>Start</name></wpt>';
    const tracks = "<trk><trkseg><trkpt lat=\"47.2\" lon=\"-122.4\"/></trkseg></trk>";

    expect(gpxContents(gpx(marks))).toEqual({ marks: true, tracks: false });
    expect(gpxContents(gpx(tracks))).toEqual({ marks: false, tracks: true });
    expect(gpxContents(gpx(marks + tracks))).toEqual({ marks: true, tracks: true });
    expect(gpxContents("not xml")).toEqual({ marks: false, tracks: false });
    expect(fileDate(new Date(2026, 0, 5))).toBe("2026-01-05");
  });
});
