import { describe, expect, it } from "vitest";

import {
  FINDING_STYLE,
  NOT_CHECKED_SENTENCE,
  type ValidationFinding,
  type ValidationReport,
  findingsOf,
  findingForMark,
  findingObject,
  gapFindings,
  gapsLine,
  moveTarget,
  nearestSegment,
  segmentsByLevel,
  uncheckedNote,
  verdictLine,
  verdictOf,
} from "./validation";

function finding(level: "blocking" | "warning", code: string, point = "P"): ValidationFinding {
  return {
    level,
    code,
    message: `${code} at ${point}`,
    latitude: 37.81,
    longitude: -122.4,
    subject: point,
    waypoint: "M02",
    evidence: "",
  };
}

const REPORT: ValidationReport = {
  course_id: 11,
  ok: false,
  positions: 3,
  blocking: [
    {
      level: "blocking",
      code: "land",
      message: "the route crosses Alcatraz Island",
      latitude: 37.8267,
      longitude: -122.423,
      subject: "Alcatraz Island",
      waypoint: "WP02",
      evidence: "",
    },
  ],
  warnings: [finding("warning", "shoal")],
  checked_against: { source: "the recorded San Francisco Bay chart", retrieved_at: "2026-12-02T00:00:00Z" },
};

// A course running north along -122.40 and then east along 37.82, with a blocked and a warned leg.
const COURSE = [
  { latitude: 37.8, longitude: -122.4 },
  { latitude: 37.82, longitude: -122.4 },
  { latitude: 37.82, longitude: -122.38 },
];
const BLOCKED = finding("blocking", "land");
const BLOCKED_FINDING: ValidationFinding = { ...BLOCKED, latitude: 37.81, longitude: -122.4 };
const WARNED: ValidationFinding = { ...finding("warning", "shoal"), latitude: 37.82, longitude: -122.39 };

describe("the route check's findings", () => {
  it("puts every blocking finding before any warning", () => {
    expect(findingsOf(REPORT).map((entry) => entry.level)).toEqual(["blocking", "warning"]);

    const warningFirst: ValidationReport = {
      ...REPORT,
      blocking: [finding("blocking", "land", "Alcatraz")],
      warnings: [finding("warning", "shoal", "Raccoon Strait"), finding("warning", "mark", "Blossom")],
    };
    expect(findingsOf(warningFirst).map((entry) => entry.code)).toEqual(["land", "shoal", "mark"]);
  });

  it("gives the two levels different labels and different line colours", () => {
    expect(FINDING_STYLE.blocking.label).toBe("Blocking");
    expect(FINDING_STYLE.warning.label).toBe("Warning");
    expect(FINDING_STYLE.blocking.marker).not.toBe(FINDING_STYLE.warning.marker);
    expect(FINDING_STYLE.blocking.line).not.toBe(FINDING_STYLE.warning.line);
  });
});

describe("the check's verdict", () => {
  it("is blocked by a blocking finding and clear only when land was checked", () => {
    expect(verdictOf(REPORT)).toBe("blocked");
    expect(verdictLine(REPORT)).toBe("1 blocking finding, 1 warning");

    expect(verdictOf({ ...REPORT, blocking: [], warnings: [] })).toBe("clear");
    expect(verdictLine({ ...REPORT, blocking: [], warnings: [] })).toBe("No blocking findings");
  });

  it("never reads a check that skipped land as clear", () => {
    const unchecked: ValidationReport = {
      ...REPORT,
      ok: true,
      blocking: [],
      checked_against: null,
      warnings: [
        {
          ...finding("warning", "land_not_checked"),
          message: NOT_CHECKED_SENTENCE,
        },
      ],
    };
    expect(verdictOf(unchecked)).toBe("not checked");
    expect(verdictLine(unchecked)).toBe("Not checked against land");
    expect(uncheckedNote(unchecked)).toBe(NOT_CHECKED_SENTENCE);
  });

  it("still says blocked when a check with no land also found a blocking thing", () => {
    const unchecked: ValidationReport = {
      ...REPORT,
      checked_against: null,
      warnings: [{ ...finding("warning", "land_not_checked"), message: NOT_CHECKED_SENTENCE }],
    };
    expect(verdictOf(unchecked)).toBe("blocked");
    expect(uncheckedNote(unchecked)).toBe(NOT_CHECKED_SENTENCE);
  });

  it("prints the API's sentence word for word and none of its own", () => {
    const sent = "land and shoal boundaries were not checked: no obstacle file is configured";
    const unchecked: ValidationReport = {
      ...REPORT,
      blocking: [],
      checked_against: null,
      warnings: [{ ...finding("warning", "land_not_checked"), message: sent }],
    };
    expect(uncheckedNote(unchecked)).toBe(sent);

    // The null without the warning still gets the API's sentence, not a blank line.
    expect(uncheckedNote({ ...unchecked, warnings: [] })).toBe(NOT_CHECKED_SENTENCE);
    expect(uncheckedNote(REPORT)).toBeNull();
  });
});

describe("the line the findings colour", () => {
  it("puts a finding on the segment it is nearest to", () => {
    expect(nearestSegment(COURSE, { latitude: 37.81, longitude: -122.4 })).toBe(0);
    expect(nearestSegment(COURSE, { latitude: 37.82, longitude: -122.39 })).toBe(1);
    expect(nearestSegment([COURSE[0]], { latitude: 37.81, longitude: -122.4 })).toBeNull();
  });

  it("colours the blocked stretch, and the warned one too", () => {
    const segments = segmentsByLevel(COURSE, [BLOCKED_FINDING, WARNED]);
    expect(segments.blocking).toEqual([COURSE.slice(0, 2)]);
    expect(segments.warning).toEqual([COURSE.slice(1, 3)]);
  });

  it("lets blocking win a segment, without hiding a warning on another one", () => {
    const warningOnTheBlockedLeg: ValidationFinding = {
      ...finding("warning", "shoal"),
      latitude: 37.805,
      longitude: -122.4,
    };
    const segments = segmentsByLevel(COURSE, [warningOnTheBlockedLeg, BLOCKED_FINDING, WARNED]);
    expect(segments.blocking).toEqual([COURSE.slice(0, 2)]);
    expect(segments.warning).toEqual([COURSE.slice(1, 3)]);
  });

  it("draws nothing for a course with fewer than two points", () => {
    expect(segmentsByLevel([COURSE[0] ?? { latitude: 0, longitude: 0 }], [BLOCKED_FINDING])).toEqual({
      blocking: [],
      warning: [],
    });
  });
});

describe("the pre-flight's gaps (SCRUM-944)", () => {
  const GAP = {
    level: "warning" as const,
    code: "depth_gap",
    message: "The depth recording has no data along leg 1",
    latitude: 48.3,
    longitude: -123.5,
    subject: "depth",
    waypoint: "WP01",
    evidence: "",
  };

  const report = (warnings: (typeof GAP)[]): ValidationReport => ({
    course_id: 1,
    ok: true,
    positions: 3,
    blocking: [],
    warnings,
    checked_against: { source: "a recording", retrieved_at: "2026-12-10T00:00:00Z" },
  });

  it("names one place per gap, once, in the sentence the owner asked for", () => {
    expect(gapsLine(report([GAP, { ...GAP, waypoint: "WP03" }, { ...GAP, waypoint: "WP01" }]))).toBe(
      "The plan had insufficient data in WP01, WP03 along the course.",
    );
  });

  it("says nothing when no gap was found", () => {
    expect(gapFindings(report([]))).toEqual([]);
    expect(gapsLine(report([]))).toBeNull();
  });
});

describe("finding anchors and Move waypoint targets (SCRUM-1421)", () => {
  const marks = [
    { latitude: 37.8, longitude: -122.4 },
    { latitude: 37.82, longitude: -122.4 },
    { latitude: 37.82, longitude: -122.38 },
  ];
  const waypoints = [
    { id: "WP01", latitude: 37.81, longitude: -122.4, kind: "start" as const, order: 0, user_moved: false },
    { id: "WP04", latitude: 37.82, longitude: -122.395, kind: "user" as const, order: 1, user_moved: true },
  ];

  it("names the object of each anchor and falls back to the route point", () => {
    expect(findingObject({ ...finding("blocking", "land"), anchor: { kind: "mark", id: "M03" } })).toBe(
      "M03",
    );
    // An older numeric anchor still reads as it did before SCRUM-1462.
    expect(findingObject({ ...finding("blocking", "land"), anchor: { kind: "mark", id: "3" } })).toBe(
      "Mark 3",
    );
    expect(
      findingObject({ ...finding("blocking", "land"), anchor: { kind: "waypoint", id: "WP04" } }),
    ).toBe("WP04");
    expect(findingObject({ ...finding("blocking", "land"), anchor: { kind: "leg", id: "2" } })).toBe(
      "Leg 2",
    );
    expect(findingObject(finding("blocking", "land"))).toBe("M02");
  });

  it("sends a mark finding to its mark, a waypoint finding to its waypoint and a leg finding to the nearest waypoint on that leg", () => {
    expect(
      moveTarget({ ...finding("blocking", "land"), anchor: { kind: "mark", id: "M03" } }, marks, waypoints),
    ).toEqual({ kind: "mark", index: 2 });
    expect(
      moveTarget({ ...finding("blocking", "land"), anchor: { kind: "mark", id: "3" } }, marks, waypoints),
    ).toEqual({ kind: "mark", index: 2 });
    expect(
      moveTarget(
        { ...finding("warning", "enters_restricted_area"), anchor: { kind: "waypoint", id: "WP04" } },
        marks,
        waypoints,
      ),
    ).toEqual({ kind: "waypoint", id: "WP04" });
    // Leg 2 runs east along 37.82 from the middle mark; WP04 is closest to that chord.
    expect(
      moveTarget({ ...finding("blocking", "land"), anchor: { kind: "leg", id: "2" } }, marks, waypoints),
    ).toEqual({ kind: "waypoint", id: "WP04" });
    expect(
      moveTarget({ ...finding("blocking", "land"), anchor: { kind: "waypoint", id: "U9" } }, marks, waypoints),
    ).toBeNull();
  });

  it("keeps an old WPnn row and a new Mnn row pointing at its mark and returns null for no usable object", () => {
    expect(
      moveTarget({ ...finding("blocking", "land"), waypoint: "WP02" }, marks, waypoints),
    ).toEqual({ kind: "mark", index: 1 });
    expect(
      moveTarget({ ...finding("blocking", "land"), waypoint: "M02" }, marks, waypoints),
    ).toEqual({ kind: "mark", index: 1 });
    expect(moveTarget({ ...finding("blocking", "land"), waypoint: "Mark" }, marks, waypoints)).toBeNull();
  });
});

describe("findingForMark (SCRUM-1408)", () => {
  it("finds an anchored mark finding by its course number and ignores other marks", () => {
    const onMark2: ValidationFinding = {
      ...finding("blocking", "crosses_shoal"),
      anchor: { kind: "mark", id: "M02" },
    };
    expect(findingForMark([onMark2], 1, "M02")).toBe(onMark2);
    expect(findingForMark([onMark2], 2, "M03")).toBeNull();
  });

  it("puts a blocking finding before a warning on the same mark, as findingsOf orders them", () => {
    const blocking: ValidationFinding = {
      ...finding("blocking", "crosses_shoal"),
      anchor: { kind: "mark", id: "M02" },
    };
    const warning: ValidationFinding = {
      ...finding("warning", "rounding_side_mismatch"),
      anchor: { kind: "mark", id: "M02" },
    };
    const ordered = findingsOf({ ...REPORT, blocking: [blocking], warnings: [warning] });
    expect(findingForMark(ordered, 1, "M02")).toBe(blocking);
  });

  it("falls back to the nearest route point for an older answer with no anchor", () => {
    const old = finding("warning", "rounding_side_mismatch");
    expect(findingForMark([old], 1, "M02")).toBe(old);
    expect(findingForMark([old], 2, "M03")).toBeNull();
  });

  it("returns null for an empty list", () => {
    expect(findingForMark([], 0, "M01")).toBeNull();
  });
});
