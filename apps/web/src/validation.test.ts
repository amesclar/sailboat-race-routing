import { describe, expect, it } from "vitest";

import {
  FINDING_STYLE,
  NOT_CHECKED_SENTENCE,
  type ValidationFinding,
  type ValidationReport,
  findingsOf,
  gapFindings,
  gapsLine,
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
    waypoint: "WP02",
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
      "Route planning had insufficient data in WP01, WP03 along the course.",
    );
  });

  it("says nothing when no gap was found", () => {
    expect(gapFindings(report([]))).toEqual([]);
    expect(gapsLine(report([]))).toBeNull();
  });
});
