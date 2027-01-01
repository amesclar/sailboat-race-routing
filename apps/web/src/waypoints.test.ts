import { describe, expect, it } from "vitest";

import {
  addTrackWaypoint,
  addWaypoint,
  chartWaypoints,
  courseBounds,
  courseDistanceNm,
  depthPlansOf,
  distanceNm,
  dragWaypoints,
  hardWaypointsFor,
  labels,
  markIndexIn,
  moveWaypoint,
  nextUserWaypointId,
  nextWaypoint,
  nudgeOf,
  pendingWaypointIds,
  planWaypoints,
  progressAlongTrack,
  removeWaypoint,
  roleOf,
  sameCourse,
  sampleCourse,
  setWaypointUserMoved,
  toMarks,
  type PlanWaypoint,
  type Waypoint,
} from "./waypoints";

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 47.28, longitude: -122.44 },
  { name: "Peapod Rocks", latitude: 47.34, longitude: -122.51 },
  { name: "Finish", latitude: 47.3, longitude: -122.38 },
];

describe("waypoint labels", () => {
  it("pads to two digits and widens only when the count needs it", () => {
    expect(labels(1)).toEqual(["M01"]);
    expect(labels(9)).toEqual([
      "M01",
      "M02",
      "M03",
      "M04",
      "M05",
      "M06",
      "M07",
      "M08",
      "M09",
    ]);
    expect(labels(10).at(-1)).toBe("M10");
    expect(labels(100).at(-1)).toBe("M100");
    expect(labels(100)[0]).toBe("M001");
  });

  it("has no labels for an empty course", () => {
    expect(labels(0)).toEqual([]);
  });
});

describe("choosing a mark by its frame", () => {
  it("reads the frame a finding names as that mark's index", () => {
    expect(markIndexIn("M01", 3)).toBe(0);
    expect(markIndexIn("M03", 3)).toBe(2);
    // A saved finding from before SCRUM-1462 still names its mark with WPnn.
    expect(markIndexIn("WP03", 3)).toBe(2);
  });

  it("answers none for a frame the course does not hold", () => {
    expect(markIndexIn("M04", 3)).toBeNull();
    expect(markIndexIn("M00", 3)).toBeNull();
    expect(markIndexIn("", 3)).toBeNull();
    expect(markIndexIn("mark 2", 3)).toBeNull();
    expect(markIndexIn("M02", 0)).toBeNull();
  });
});

describe("nudging a mark with the arrow keys", () => {
  it("moves one step in the direction the key names", () => {
    expect(nudgeOf("ArrowUp")).toEqual({ latitude: 0.001, longitude: 0 });
    expect(nudgeOf("ArrowDown")).toEqual({ latitude: -0.001, longitude: 0 });
    expect(nudgeOf("ArrowLeft")).toEqual({ latitude: 0, longitude: -0.001 });
    expect(nudgeOf("ArrowRight")).toEqual({ latitude: 0, longitude: 0.001 });
  });

  it("moves nothing for another key", () => {
    expect(nudgeOf("Enter")).toBeNull();
    expect(nudgeOf("Escape")).toBeNull();
  });
});

describe("editing a course", () => {
  it("appends a mark and keeps the drawn order", () => {
    const extended = addWaypoint(COURSE, { name: "Extra", latitude: 47.4, longitude: -122.3 });
    expect(extended.map((mark) => mark.name)).toEqual([
      "Start",
      "Peapod Rocks",
      "Finish",
      "Extra",
    ]);
  });

  it("closes the gap when a mark is removed, so the labels re-index", () => {
    const trimmed = removeWaypoint(COURSE, 1);
    expect(trimmed.map((mark) => mark.name)).toEqual(["Start", "Finish"]);
    expect(labels(trimmed.length)).toEqual(["M01", "M02"]);
  });

  it("moves one mark and leaves the others untouched", () => {
    const moved = moveWaypoint(COURSE, 1, { latitude: 47.5 });
    expect(moved[1]).toEqual({ name: "Peapod Rocks", latitude: 47.5, longitude: -122.51 });
    expect(moved[0]).toBe(COURSE[0]);
    expect(moved[2]).toBe(COURSE[2]);
  });

  it("renames a mark without reordering", () => {
    const renamed = moveWaypoint(COURSE, 2, { name: "Committee boat" });
    expect(renamed.map((mark) => mark.name)).toEqual(["Start", "Peapod Rocks", "Committee boat"]);
  });

  it("sends marks in order and refuses to send a blank name", () => {
    const marks = toMarks([...COURSE, { name: "  ", latitude: 47.1, longitude: -122.1 }]);
    expect(marks.map((mark) => mark.name)).toEqual(["Start", "Peapod Rocks", "Finish", "Mark"]);
    expect(marks[1]).toEqual({
      name: "Peapod Rocks",
      latitude: 47.34,
      longitude: -122.51,
      rounding: null,
      note: null,
    });
  });

  it("carries a mark's note trimmed, and a blank note as null (SCRUM-758)", () => {
    const marks = toMarks([
      { ...COURSE[0], note: "  leave to port  " },
      { ...COURSE[1], note: "   " },
      COURSE[2],
    ]);
    expect(marks[0].note).toBe("leave to port");
    expect(marks[1].note).toBeNull();
    expect(marks[2].note).toBeNull();
  });

  it("carries a mark's routing constraint, and an unset one as null (SCRUM-745)", () => {
    const marks = toMarks([{ ...COURSE[0], rounding: "port" }, COURSE[1]]);
    expect(marks[0].rounding).toBe("port");
    expect(marks[1].rounding).toBeNull();
  });

  it("places a new mark clear of the last one", () => {
    const placed = nextWaypoint(COURSE);
    expect(placed.name).toBe("Mark 4");
    expect(placed.latitude).toBeGreaterThan(COURSE[2].latitude);
    expect(nextWaypoint([]).name).toBe("Start");
  });
});

describe("mark roles and plan waypoints (SCRUM-1420, SCRUM-1423)", () => {
  it("reads a role from the explicit field first, then from the name and comment", () => {
    expect(roleOf({ name: "Start - Deception Pass" })).toBe("start");
    expect(roleOf({ name: "Finish off Mosquito Pass" })).toBe("finish");
    expect(roleOf({ name: "Halfway", note: "This is a time to log" })).toBe("log");
    expect(roleOf({ name: "Peapod Rocks", rounding: "port" } as Waypoint)).toBe("round");
    expect(roleOf({ name: "Start", role: "round" })).toBe("round");
  });

  it("reads the plan's waypoints in order and skips malformed entries", () => {
    const waypoints = planWaypoints({
      waypoints: [
        { id: "wp2", latitude: 47.4, longitude: -122.5, kind: "tack", order: 2, user_moved: true },
        { id: "wp1", latitude: 47.3, longitude: -122.4, kind: "start", order: 1 },
        { id: "bad", latitude: "x", longitude: -122, kind: "tack" },
        { id: "bad-kind", latitude: 47, longitude: -122, kind: "other" },
      ],
    });

    expect(waypoints).toEqual([
      { id: "wp1", latitude: 47.3, longitude: -122.4, kind: "start", order: 1, user_moved: false },
      { id: "wp2", latitude: 47.4, longitude: -122.5, kind: "tack", order: 2, user_moved: true },
    ]);
    expect(planWaypoints(null)).toEqual([]);
    expect(planWaypoints({})).toEqual([]);
  });

  it("marks start, user and sail-change waypoints on the chart, never tacks or gybes (SCRUM-1514)", () => {
    const at = (kind: PlanWaypoint["kind"]): PlanWaypoint => ({
      id: `${kind}1`,
      latitude: 47.4,
      longitude: -122.5,
      kind,
      order: 0,
      user_moved: false,
    });
    const all = [at("start"), at("tack"), at("gybe"), at("sail_change"), at("user")];

    // Tacks and gybes are turns of the track: no marker, no WPnn label.
    expect(chartWaypoints(all, true).map((waypoint) => waypoint.kind)).toEqual([
      "start",
      "sail_change",
      "user",
    ]);
    // The Sail changes toggle hides only the sail-change star.
    expect(chartWaypoints(all, false).map((waypoint) => waypoint.kind)).toEqual(["start", "user"]);
  });
});

describe("course length", () => {
  it("measures a mile of latitude as one nautical mile", () => {
    const one = distanceNm(
      { name: "a", latitude: 47, longitude: -122 },
      { name: "b", latitude: 47 + 1 / 60, longitude: -122 },
    );
    expect(one).toBeCloseTo(1, 2);
  });

  it("sums the legs of the sample course", () => {
    const sample = sampleCourse();
    expect(sample).toHaveLength(3);
    const total = courseDistanceNm(sample);
    expect(total).toBeGreaterThan(5);
    expect(total).toBeLessThan(25);
    // A single mark has nothing to sail, so its length is zero rather than NaN.
    expect(courseDistanceNm([sample[0]])).toBe(0);
  });
});

/** A corner that is never the answer, so a missing box fails on the assertion, not on a crash. */
const ZERO: [number, number] = [0, 0];

describe("course bounds", () => {
  it("has no box for an empty course", () => {
    expect(courseBounds([])).toBeNull();
  });

  it("takes the extremes of every mark, whatever order they were drawn in", () => {
    expect(courseBounds(COURSE)).toEqual([
      [-122.51, 47.28],
      [-122.38, 47.34],
    ]);
  });

  it("gives a lone mark a box around it rather than a single point", () => {
    const [southWest, northEast] = courseBounds([COURSE[0]], 0.01) ?? [ZERO, ZERO];
    expect(northEast[0] - southWest[0]).toBeCloseTo(0.02, 6);
    expect(northEast[1] - southWest[1]).toBeCloseTo(0.02, 6);
    expect((southWest[0] + northEast[0]) / 2).toBeCloseTo(COURSE[0].longitude, 6);
    expect((southWest[1] + northEast[1]) / 2).toBeCloseTo(COURSE[0].latitude, 6);
  });

  it("widens only the flat side of a course that runs north and south", () => {
    const line = [COURSE[0], { ...COURSE[0], latitude: 47.5 }];
    const [southWest, northEast] = courseBounds(line, 0.01) ?? [ZERO, ZERO];
    expect(southWest[1]).toBeCloseTo(47.28, 6);
    expect(northEast[1]).toBeCloseTo(47.5, 6);
    expect(northEast[0] - southWest[0]).toBeCloseTo(0.02, 6);
  });
});

describe("the same course twice (SCRUM-788)", () => {
  it("matches a stored course with the same marks in the same order", () => {
    const stored = COURSE.map((mark, position) => ({ ...mark, id: position + 1, position }));
    expect(sameCourse(COURSE, stored)).toBe(true);
  });

  it("ignores what a stored mark carries beyond being a mark", () => {
    const stored = COURSE.map((mark, position) => ({
      ...mark,
      id: position + 1,
      position,
      rounding: "port",
      source_quote: "WP02",
    }));
    expect(sameCourse(COURSE, stored)).toBe(true);
  });

  it("does not match a different count, order, name or a position past five decimals", () => {
    const stored = COURSE.map((mark, position) => ({ ...mark, position }));
    expect(sameCourse(COURSE, stored.slice(0, 2))).toBe(false);
    expect(sameCourse(COURSE, [stored[1], stored[0], stored[2]])).toBe(false);
    expect(sameCourse(COURSE, stored.map((mark, index) => (index === 1 ? { ...mark, name: "Peapod" } : mark)))).toBe(false);
    // Five decimals is the precision the page writes, so a smaller change is not a different course.
    expect(
      sameCourse(
        COURSE,
        stored.map((mark, index) =>
          index === 1 ? { ...mark, latitude: mark.latitude + 0.000001 } : mark,
        ),
      ),
    ).toBe(true);
    expect(
      sameCourse(
        COURSE,
        stored.map((mark, index) =>
          index === 1 ? { ...mark, latitude: mark.latitude + 0.0001 } : mark,
        ),
      ),
    ).toBe(false);
  });

  it("matches nothing against an empty list", () => {
    expect(sameCourse(COURSE, [])).toBe(false);
    expect(sameCourse([], [])).toBe(true);
  });
});

function waypoint(overrides: Partial<PlanWaypoint> & { id: string }): PlanWaypoint {
  return {
    latitude: 47.28,
    longitude: -122.44,
    kind: "user",
    order: 0,
    user_moved: false,
    ...overrides,
  };
}

describe("depthPlansOf", () => {
  it("reads no depth plans from a plan that carries none or a bad one", () => {
    expect(depthPlansOf(null)).toEqual({ baseline: null, alternate: null, shown: null });
    expect(depthPlansOf({ legs: [] })).toEqual({ baseline: null, alternate: null, shown: null });
    expect(depthPlansOf({ depth_plans: "no" })).toEqual({
      baseline: null,
      alternate: null,
      shown: null,
    });
  });

  it("keeps the baseline shown by default", () => {
    const plans = depthPlansOf({
      depth_plans: {
        shown: "baseline",
        baseline: { elapsed_seconds: 3600, track: [{ latitude: 1, longitude: 2 }], message: null, warning: false },
        alternate: null,
      },
    });
    expect(plans.shown).toBe("baseline");
    expect(plans.baseline).toEqual({
      elapsed_seconds: 3600,
      track: [{ latitude: 1, longitude: 2 }],
      message: null,
      warning: false,
    });
    expect(plans.alternate).toBeNull();
  });

  it("keeps the faster alternate with its message and warning", () => {
    const plans = depthPlansOf({
      depth_plans: {
        shown: "baseline",
        baseline: { elapsed_seconds: 3600, track: [] },
        alternate: {
          elapsed_seconds: 3000,
          track: [{ latitude: 1, longitude: 2, arrived_at: "x" }, { bad: true }],
          message: "The course could be finished 05:00 sooner, but the track touches areas not covered by existing reference data.",
          warning: true,
        },
      },
    });
    expect(plans.alternate?.elapsed_seconds).toBe(3000);
    expect(plans.alternate?.track).toEqual([{ latitude: 1, longitude: 2 }]);
    expect(plans.alternate?.warning).toBe(true);
    expect(plans.alternate?.message).toContain("05:00 sooner");
  });

  it("reads shown alternate when there is no baseline", () => {
    const plans = depthPlansOf({
      depth_plans: {
        shown: "alternate",
        baseline: null,
        alternate: { elapsed_seconds: 3000, warning: true },
      },
    });
    expect(plans.shown).toBe("alternate");
    expect(plans.baseline).toBeNull();
    expect(plans.alternate?.track).toEqual([]);
    expect(plans.alternate?.message).toBeNull();
  });
});

describe("user waypoints and replan", () => {
  it("allocates the next free WPnn id, the highest number on screen plus one", () => {
    expect(nextUserWaypointId([])).toBe("WP01");
    expect(nextUserWaypointId([waypoint({ id: "WP01" }), waypoint({ id: "WP02" })])).toBe("WP03");
    expect(nextUserWaypointId([waypoint({ id: "WP01" }), waypoint({ id: "WP05" })])).toBe("WP06");
    // A deleted user waypoint keeps its id until Replan (SCRUM-1468).
    expect(nextUserWaypointId([waypoint({ id: "WP01" })], ["WP03"])).toBe("WP04");
  });

  it("adds a locked user waypoint on the track at five decimals", () => {
    const before = [waypoint({ id: "WP01", order: 0 })];
    const after = addTrackWaypoint(before, 47.281234, -122.441234);
    expect(after).toHaveLength(2);
    expect(after[1]).toMatchObject({
      id: "WP02",
      kind: "user",
      latitude: 47.28123,
      longitude: -122.44123,
      order: 1,
      user_moved: true,
    });
    expect(before).toHaveLength(1);
    expect(addTrackWaypoint(before, 47.281234, -122.441234, ["WP03"])[1].id).toBe("WP04");
  });

  it("drags and locks the selected waypoints only", () => {
    const list = [
      waypoint({ id: "U1", latitude: 47.28, longitude: -122.44, order: 0 }),
      waypoint({ id: "U2", latitude: 47.29, longitude: -122.45, order: 1 }),
      waypoint({ id: "WP03", latitude: 47.3, longitude: -122.46, order: 2 }),
    ];
    const moved = dragWaypoints(list, ["U1", "U2"], 0.001234, -0.002345);
    expect(moved[0]).toMatchObject({ latitude: 47.28123, longitude: -122.44235, user_moved: true });
    expect(moved[1]).toMatchObject({ latitude: 47.29123, longitude: -122.45235, user_moved: true });
    expect(moved[2]).toEqual(list[2]);
    // A generated waypoint dragged becomes a user-moved hard point too.
    expect(dragWaypoints(list, ["WP03"], 0.01, 0)[2].user_moved).toBe(true);
  });

  it("releases and sets a waypoint's lock", () => {
    const list = [waypoint({ id: "U1", user_moved: true }), waypoint({ id: "U2" })];
    expect(setWaypointUserMoved(list, "U1", false)[0].user_moved).toBe(false);
    expect(setWaypointUserMoved(list, "U2", true)[1].user_moved).toBe(true);
  });

  it("names the pending waypoints: added, moved or relocked since the plan", () => {
    const base = [
      waypoint({ id: "WP01", latitude: 47.28, longitude: -122.44, user_moved: false }),
      waypoint({ id: "WP02", latitude: 47.29, longitude: -122.45, user_moved: true }),
    ];
    expect(pendingWaypointIds(base, base)).toEqual([]);
    expect(pendingWaypointIds(base, dragWaypoints(base, ["WP01"], 0.001, 0))).toEqual(["WP01"]);
    expect(pendingWaypointIds(base, addTrackWaypoint(base, 47.3, -122.46))).toEqual(["WP03"]);
    expect(pendingWaypointIds(base, setWaypointUserMoved(base, "WP02", false))).toEqual([
      "WP02",
    ]);
    expect(pendingWaypointIds(base, [base[0]])).toEqual(["WP02"]);
  });

  it("sends the locked waypoints in track order, not in the plan's order", () => {
    const track = [
      { latitude: 47.0, longitude: -122.0 },
      { latitude: 47.0, longitude: -121.9 },
    ];
    const list = [
      waypoint({ id: "A", latitude: 47.0001, longitude: -121.93, order: 1, user_moved: true }),
      waypoint({ id: "B", latitude: 47.0001, longitude: -121.97, order: 2, user_moved: true }),
      waypoint({ id: "C", latitude: 47.0001, longitude: -121.95, order: 3, user_moved: false }),
    ];
    expect(hardWaypointsFor(list, track)).toEqual([
      { id: "B", latitude: 47.0001, longitude: -121.97 },
      { id: "A", latitude: 47.0001, longitude: -121.93 },
    ]);
    // With no track to measure along, the plan's own order stands.
    expect(hardWaypointsFor(list, []).map((entry) => entry.id)).toEqual(["A", "B"]);
  });

  it("projects a waypoint onto the track as a distance from its start", () => {
    const track = [
      { latitude: 47.0, longitude: -122.0 },
      { latitude: 47.0, longitude: -121.9 },
    ];
    expect(progressAlongTrack(track, { latitude: 47.01, longitude: -122.0 })).toBeCloseTo(0, 1);
    expect(progressAlongTrack(track, { latitude: 46.99, longitude: -121.9 })).toBeCloseTo(
      distanceNm(track[0], track[1]),
      1,
    );
    const middle = progressAlongTrack(track, { latitude: 47.0, longitude: -121.95 });
    expect(middle).toBeGreaterThan(2);
    expect(middle).toBeLessThan(5);
  });
});
