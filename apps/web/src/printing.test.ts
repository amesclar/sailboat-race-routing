import { describe, expect, it } from "vitest";

import {
  ALTERNATE_DEPTH_WARNING,
  constraintLabel,
  depthWarning,
  markRows,
  marksOffSheet,
  offSheetPrintedSentence,
  offSheetSentence,
  planSailChanges,
  printFileName,
  projectWaypoints,
  sailChanges,
  waypointRows,
} from "./printing";
import { timelineOf } from "./timeline";
import { labels, sampleCourse, type PlanWaypoint, type Waypoint } from "./waypoints";

const COURSE = sampleCourse();

describe("the name a printed plan is saved under", () => {
  it("is the course and the day it was printed", () => {
    expect(printFileName("Round the County", new Date(2026, 11, 9))).toBe(
      "Round the County 2026-12-09",
    );
  });

  it("keeps a readable name when the course has none or has a file's own characters", () => {
    expect(printFileName("  ", new Date(2026, 0, 5))).toBe("plan 2026-01-05");
    expect(printFileName("SI/NOR: day one", new Date(2026, 0, 5))).toBe(
      "SI-NOR- day one 2026-01-05",
    );
  });
});

describe("the print when a mark is off the chart (SCRUM-1098, SCRUM-1332)", () => {
  const MARKS = [
    { x: 0.1, y: 0.2 },
    { x: 0.5, y: 0.4 },
    { x: 1.4, y: 0.5 },
  ];

  it("counts the marks the camera left out of the picture", () => {
    expect(marksOffSheet(MARKS)).toBe(1);
    expect(marksOffSheet(MARKS.slice(0, 2))).toBe(0);
  });

  it("says the count on screen, with the button to press, and no count without one", () => {
    expect(offSheetSentence(1, 12)).toBe(
      "1 of 12 marks is off the chart and will not print. Adjust the view, or press Show all marks.",
    );
    expect(offSheetSentence(2, 12)).toBe(
      "2 of 12 marks are off the chart and will not print. Adjust the view, or press Show all marks.",
    );
  });

  it("says the count on paper, where there is no button to press", () => {
    expect(offSheetPrintedSentence(1, 12)).toBe(
      "1 of 12 marks is off the chart and is not in the picture.",
    );
    expect(offSheetPrintedSentence(2, 12)).toBe(
      "2 of 12 marks are off the chart and are not in the picture.",
    );
  });
});

const PLAN = {
  course_kind: "verified",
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
    {
      index: 3,
      from_waypoint: "WP03",
      to_waypoint: "WP03",
      from_mark: "Finish",
      to_mark: "Finish",
      bearing_deg: 0,
      distance_nm: 0.1,
      twa_deg: 70,
      tws_knots: 12,
      wind_from_deg: 212,
      current_set_deg: 20,
      current_drift_knots: 0.82,
      boat_speed_knots: 6.9,
      ground_speed_knots: 7.1,
      sail: "Genoa 2",
      outside_range: false,
      started_at: "2026-11-07T11:16:40Z",
      arrived_at: "2026-11-07T11:20:00Z",
      warnings: [],
    },
  ],
};

describe("what the printed plan reads", () => {
  it("lists a sail change at the leg that starts with the new sail, and only there", () => {
    const readings = timelineOf(PLAN, COURSE);
    const changes = sailChanges(readings);

    // The first leg's sail is what the plan starts with; the identical third leg is not a change.
    expect(changes).toHaveLength(1);
    expect(changes[0]).toMatchObject({
      waypoint: "WP02",
      mark: "Peapod Rocks",
      sail: "Genoa 2",
      from: 2700,
    });
    // The change is drawn where the leg it starts is drawn, on the plan's own mileage.
    expect(changes[0]?.latitude).toBeCloseTo(readings[1].latitude, 6);
    expect(changes[0]?.longitude).toBeCloseTo(readings[1].longitude, 6);
    expect(sailChanges([])).toEqual([]);
  });

  it("lists a change a leg makes after it starts, at the point it happens (SCRUM-1104)", () => {
    const readings = timelineOf(PLAN, COURSE);
    const plan = {
      ...PLAN,
      legs: PLAN.legs.map((leg, position) =>
        position === 1
          ? {
              ...leg,
              sail_changes: [
                {
                  sail: "Main + Spinnaker light",
                  distance_nm: 2.4,
                  from_seconds: 1200,
                  latitude: 48.11,
                  longitude: -122.79,
                },
              ],
            }
          : leg,
      ),
    };

    const changes = planSailChanges(plan, readings);

    // The leg's own change comes first, then the one inside the second leg: the list is the
    // order a crew meets them in.
    expect(changes.map((change) => change.sail)).toEqual([
      "Genoa 2",
      "Main + Spinnaker light",
    ]);
    expect(changes[1]).toMatchObject({
      waypoint: "WP02",
      mark: "Peapod Rocks +2.4 nm",
      from: readings[1].from + 1200,
      latitude: 48.11,
      longitude: -122.79,
    });
    // A plan whose legs carry no change still lists only the leg changes.
    expect(planSailChanges(PLAN, readings)).toHaveLength(changes.length - 1);
  });

  it("reads a constraint in the chart key's words", () => {
    expect(constraintLabel("port")).toBe("Keep to port");
    expect(constraintLabel("starboard")).toBe("Keep to starboard");
    expect(constraintLabel("none")).toBe("—");
    expect(constraintLabel(undefined)).toBe("—");
  });

  it("lists every mark with its frame, position, constraint and comment", () => {
    const course: Waypoint[] = [
      { name: "Start", latitude: 47.28, longitude: -122.44, rounding: "port" },
      { name: "Peapod Rocks", latitude: 47.34123, longitude: -122.51274, note: "  tide rips  " },
      { name: "Finish", latitude: 47.31, longitude: -122.39, rounding: "starboard", note: "gate" },
    ];

    expect(markRows(course)).toEqual([
      {
        frame: "WP01",
        name: "Start",
        role: "start",
        latitude: "47.28000",
        longitude: "-122.44000",
        constraint: "Start",
        note: "",
      },
      {
        frame: "WP02",
        name: "Peapod Rocks",
        role: "round",
        latitude: "47.34123",
        longitude: "-122.51274",
        constraint: "—",
        note: "tide rips",
      },
      {
        frame: "WP03",
        name: "Finish",
        role: "finish",
        latitude: "47.31000",
        longitude: "-122.39000",
        constraint: "Finish",
        note: "gate",
      },
    ]);
  });

  it("reads the depth warning only while the alternate is shown", () => {
    expect(depthWarning({})).toBeNull();
    expect(
      depthWarning({
        depth_plans: {
          shown: "baseline",
          alternate: { warning: true, message: "sooner" },
        },
      }),
    ).toBeNull();
    expect(
      depthWarning({
        depth_plans: {
          shown: "alternate",
          alternate: { warning: true, message: "The course could be finished 00:10 sooner." },
        },
      }),
    ).toBe("The course could be finished 00:10 sooner.");
    expect(
      depthWarning({
        depth_plans: { shown: "alternate", alternate: { warning: true, message: null } },
      }),
    ).toBe(ALTERNATE_DEPTH_WARNING);
  });

  it("lists waypoints in order with a circle or star and the user-moved lock", () => {
    const waypoints: PlanWaypoint[] = [
      { id: "U1", latitude: 47.3, longitude: -122.4, kind: "user", order: 2, user_moved: true },
      {
        id: "WP01",
        latitude: 47.28,
        longitude: -122.44,
        kind: "start",
        order: 0,
        user_moved: false,
      },
      {
        id: "WP04",
        latitude: 47.32,
        longitude: -122.42,
        kind: "sail_change",
        order: 1,
        user_moved: false,
      },
    ];

    expect(waypointRows(waypoints)).toEqual([
      {
        id: "WP01",
        kind: "start",
        label: "Start",
        symbol: "circle",
        latitude: "47.28000",
        longitude: "-122.44000",
        lock: false,
      },
      {
        id: "WP04",
        kind: "sail_change",
        label: "Sail change",
        symbol: "star",
        latitude: "47.32000",
        longitude: "-122.42000",
        lock: false,
      },
      {
        id: "U1",
        kind: "user",
        label: "User waypoint",
        symbol: "circle",
        latitude: "47.30000",
        longitude: "-122.40000",
        lock: true,
      },
    ]);
  });

  it("places plan waypoints over the picture from the marks' projection", () => {
    const course: Waypoint[] = [
      { name: "A", latitude: 0, longitude: 0 },
      { name: "B", latitude: 1, longitude: 1 },
      { name: "C", latitude: 0, longitude: 1 },
    ];
    const frames = labels(course.length);
    const picture = {
      image: "data:image/png;base64,AAAA",
      width: 100,
      height: 100,
      marks: course.map((mark, index) => ({
        frame: frames[index],
        name: mark.name,
        shape: "circle",
        tone: "plain" as const,
        side: "" as const,
        x: [0, 1, 1][index],
        y: [1, 0, 1][index],
      })),
      glyphs: [],
      sails: [],
    };
    const waypoint: PlanWaypoint = {
      id: "WP04",
      latitude: 0.5,
      longitude: 0.5,
      kind: "tack",
      order: 0,
      user_moved: false,
    };

    expect(projectWaypoints(picture, course, [waypoint])[0]).toMatchObject({
      id: "WP04",
      x: 0.5,
      y: 0.5,
    });
  });

  it("numbers the frames as the chart and the exports do", () => {
    const course = Array.from({ length: 20 }, (_, index) => ({
      name: `Mark ${index + 1}`,
      latitude: 47.28 + index / 1000,
      longitude: -122.44 - index / 1000,
    }));

    const rows = markRows(course);

    expect(rows).toHaveLength(20);
    expect(rows[0]?.frame).toBe("WP01");
    expect(rows[19]?.frame).toBe("WP20");
  });
});
