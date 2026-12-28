import { describe, expect, it } from "vitest";

import {
  addWaypoint,
  courseBounds,
  courseDistanceNm,
  distanceNm,
  labels,
  markIndexIn,
  moveWaypoint,
  nextWaypoint,
  nudgeOf,
  planWaypoints,
  removeWaypoint,
  roleOf,
  sameCourse,
  sampleCourse,
  toMarks,
  type Waypoint,
} from "./waypoints";

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 47.28, longitude: -122.44 },
  { name: "Peapod Rocks", latitude: 47.34, longitude: -122.51 },
  { name: "Finish", latitude: 47.3, longitude: -122.38 },
];

describe("waypoint labels", () => {
  it("pads to two digits and widens only when the count needs it", () => {
    expect(labels(1)).toEqual(["WP01"]);
    expect(labels(9)).toEqual([
      "WP01",
      "WP02",
      "WP03",
      "WP04",
      "WP05",
      "WP06",
      "WP07",
      "WP08",
      "WP09",
    ]);
    expect(labels(10).at(-1)).toBe("WP10");
    expect(labels(100).at(-1)).toBe("WP100");
    expect(labels(100)[0]).toBe("WP001");
  });

  it("has no labels for an empty course", () => {
    expect(labels(0)).toEqual([]);
  });
});

describe("choosing a mark by its frame", () => {
  it("reads the frame a finding names as that mark's index", () => {
    expect(markIndexIn("WP01", 3)).toBe(0);
    expect(markIndexIn("WP03", 3)).toBe(2);
  });

  it("answers none for a frame the course does not hold", () => {
    expect(markIndexIn("WP04", 3)).toBeNull();
    expect(markIndexIn("WP00", 3)).toBeNull();
    expect(markIndexIn("", 3)).toBeNull();
    expect(markIndexIn("mark 2", 3)).toBeNull();
    expect(markIndexIn("WP02", 0)).toBeNull();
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
    expect(labels(trimmed.length)).toEqual(["WP01", "WP02"]);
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
    });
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
