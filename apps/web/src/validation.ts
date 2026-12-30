// The route check's screen side (SCRUM-659). The API says what is wrong and where; this module says
// how the page shows it: the order of the findings, the one colour per level, the sentence that
// stands in for a check that could not be made, and the stretch of the drawn line each finding is
// about.
//
// It is pure on purpose. jsdom has no WebGL, so `CourseMap` never instantiates under test; what the
// chart draws is decided here and asserted here, and the canvas itself is a person's check
// (`docs/manual-checks.md`).

export type FindingLevel = "blocking" | "warning";

export type Position = { latitude: number; longitude: number };

/** What a finding sits on (SCRUM-1421): a mark, a plan waypoint or a leg, with its id. */
export type FindingAnchor = {
  kind: "mark" | "waypoint" | "leg";
  id: string;
};

/** One finding, at the chart position it is about: the API's `FindingOut`, mirrored. */
export type ValidationFinding = {
  level: FindingLevel;
  code: string;
  message: string;
  latitude: number;
  longitude: number;
  subject: string;
  /** The route point nearest the finding, as its frame (`WP03`), so a row names its mark. */
  waypoint: string;
  /** What the check looked at, kept behind the row's Why control (SCRUM-908). */
  evidence: string;
  /** The object the finding belongs to (SCRUM-1421); older answers carry none. */
  anchor?: FindingAnchor;
};

/**
 * The row's first words: the object the finding sits on (SCRUM-1421).
 *
 * `M03` for a mark's course frame, `WP04` for a waypoint's own id, `Leg 2` for a leg (SCRUM-1462).
 * An answer with no anchor falls back to the nearest route point, as rows read before the anchor
 * existed; an old numeric mark anchor still reads `Mark 3`.
 */
export function findingObject(finding: ValidationFinding): string {
  const anchor = finding.anchor;
  if (anchor === undefined) {
    return finding.waypoint;
  }
  if (anchor.kind === "mark") {
    return /^\d+$/.test(anchor.id) ? `Mark ${anchor.id}` : anchor.id;
  }
  if (anchor.kind === "leg") {
    return `Leg ${anchor.id}`;
  }
  return anchor.id;
}

/** What Move waypoint acts on (SCRUM-1421): a course mark, or a plan waypoint. */
export type MoveTarget =
  | { kind: "mark"; index: number }
  | { kind: "waypoint"; id: string };

/**
 * The finding the mark dialog shows for one mark (SCRUM-1408): the first finding on that mark in
 * `findingsOf` order, so a blocking finding comes before a warning on the same mark.
 *
 * An anchored finding names the mark by its frame (`M03`); an older answer with no anchor names the
 * nearest route point, which is the mark's frame (`M03`, or `WP03` before SCRUM-1462). `null` when
 * the mark has none.
 */
export function findingForMark(
  findings: readonly ValidationFinding[],
  markIndex: number,
  frame: string,
): ValidationFinding | null {
  for (const finding of findings) {
    const anchor = finding.anchor;
    if (anchor !== undefined) {
      const named = anchor.kind === "mark" ? /(\d+)$/.exec(anchor.id) : null;
      if (named !== null && Number(named[1]) - 1 === markIndex) {
        return finding;
      }
    } else if (finding.waypoint === frame) {
      return finding;
    }
  }
  return null;
}

/**
 * The object a finding's Move waypoint selects (SCRUM-1421).
 *
 * A mark finding selects that mark by its course frame. A waypoint finding selects that waypoint.
 * A leg finding selects the nearest waypoint on that leg, the closest waypoint to the leg's chord
 * between its marks. With no anchor, an old `WPnn` or `Mnn` row selects its mark as it did before.
 */
export function moveTarget(
  finding: ValidationFinding,
  marks: readonly Position[],
  waypoints: readonly { id: string; latitude: number; longitude: number }[],
): MoveTarget | null {
  const anchor = finding.anchor;
  if (anchor === undefined) {
    const named = /^(?:M|WP)(\d+)$/.exec(finding.waypoint);
    const index = named === null ? null : Number(named[1]) - 1;
    return index !== null && index >= 0 && index < marks.length ? { kind: "mark", index } : null;
  }
  if (anchor.kind === "mark") {
    const named = /(\d+)$/.exec(anchor.id);
    const index = named === null ? NaN : Number(named[1]) - 1;
    return Number.isInteger(index) && index >= 0 && index < marks.length
      ? { kind: "mark", index }
      : null;
  }
  if (anchor.kind === "waypoint") {
    return waypoints.some((waypoint) => waypoint.id === anchor.id)
      ? { kind: "waypoint", id: anchor.id }
      : null;
  }
  const leg = Number(anchor.id);
  const start = marks[leg - 1];
  const end = marks[leg];
  const candidates = waypoints.filter((waypoint) => waypoint.id !== "");
  if (candidates.length === 0) {
    return null;
  }
  const distance = (waypoint: { latitude: number; longitude: number }): number =>
    start !== undefined && end !== undefined
      ? segmentDistance(start, end, waypoint)
      : Math.hypot(waypoint.latitude - finding.latitude, waypoint.longitude - finding.longitude);
  const nearest = candidates.reduce((best, waypoint) =>
    distance(waypoint) < distance(best) ? waypoint : best,
  );
  return { kind: "waypoint", id: nearest.id };
}

/** What the check ran against. `null` on the report is "nothing was checked", not "clear". */
export type CheckedAgainst = { source: string; retrieved_at: string };

/** The API's answer to `POST /v1/legs/<leg>/validation`, as the page reads it. */
export type ValidationReport = {
  course_id: number;
  ok: boolean;
  positions: number;
  blocking: ValidationFinding[];
  warnings: ValidationFinding[];
  checked_against: CheckedAgainst | null;
};

/**
 * One treatment per level, and the one place either colour is written down.
 *
 * `line` is a map paint colour and so a literal: MapLibre cannot read a Tailwind utility. The marker
 * and the list row take the tokens the rest of the page uses, so a blocking finding is the alert
 * pair on the chart and in the list, and a warning is the warn pair in both.
 */
export const FINDING_STYLE: Record<FindingLevel, { label: string; marker: string; line: string }> = {
  blocking: {
    label: "Blocking",
    marker: "border-alert-edge bg-alert-bg text-alert-ink",
    line: "#d9534f",
  },
  warning: {
    label: "Warning",
    marker: "border-warn-edge bg-warn-bg text-warn-ink",
    line: "#d98b3a",
  },
};

/**
 * The API's sentence for a check it could not run against land, word for word.
 *
 * The server sends this as a `land_not_checked` warning with a null `checked_against`; this copy is
 * only used if a report carries the null without that warning, so the page still never prints "the
 * water is clear" for a check it did not make.
 */
export const NOT_CHECKED_SENTENCE =
  "land and shoal boundaries were not checked: no obstacle file is configured " +
  "(CONSTRAINTS_PATH) and the land grid could not be read. This route was only checked against " +
  "the course and its lines";

/**
 * The findings in the order the screen shows them: every blocking one before any warning.
 *
 * The server already sends the two lists apart; this is the one place their order is decided, so the
 * list, the markers and the selected index cannot disagree.
 */
export function findingsOf(report: ValidationReport): ValidationFinding[] {
  return [...report.blocking, ...report.warnings];
}

/** The finding code the pre-flight uses for a leg a source does not cover (SCRUM-944). */
export const GAP_CODE = "depth_gap";

/** The warnings that say a source had no data along the course: the pre-flight's gaps. */
export function gapFindings(report: ValidationReport): ValidationFinding[] {
  return report.warnings.filter((finding) => finding.code === GAP_CODE);
}

/**
 * The one sentence the pre-flight shows: which places the course had no data in.
 *
 * It names the marks rather than counting the legs, because a crew fixes a gap by moving a
 * waypoint. `null` when there is no gap, so the page prints nothing rather than "no gaps".
 */
export function gapsLine(report: ValidationReport): string | null {
  const places = [...new Set(gapFindings(report).map((finding) => finding.waypoint))];
  if (places.length === 0) {
    return null;
  }
  return `The plan had insufficient data in ${places.join(", ")} along the course.`;
}

/** The API's own sentence when the check did not include land, or `null` when it did. */
export function uncheckedNote(report: ValidationReport): string | null {
  if (report.checked_against !== null) {
    return null;
  }
  const named = report.warnings.find((finding) => finding.code === "land_not_checked");
  return named?.message ?? NOT_CHECKED_SENTENCE;
}

/**
 * The one-word answer: `blocked`, `clear` or `not checked`.
 *
 * A blocking finding outranks the null `checked_against` — both are shown, and the route is still
 * blocked by what was found. "Not checked" outranks "clear" because a check that did not include
 * land must never read as a clean one.
 */
export type Verdict = "blocked" | "clear" | "not checked";

export function verdictOf(report: ValidationReport): Verdict {
  if (report.blocking.length > 0) {
    return "blocked";
  }
  return report.checked_against === null ? "not checked" : "clear";
}

/** The sentence under the panel's title: what was found, counted, or what was not checked. */
export function verdictLine(report: ValidationReport): string {
  const blocking = report.blocking.length;
  const warnings = report.warnings.length;
  const many = warnings === 1 ? "warning" : "warnings";
  if (blocking > 0) {
    const blockingText = `${blocking} blocking ${blocking === 1 ? "finding" : "findings"}`;
    return warnings === 0 ? blockingText : `${blockingText}, ${warnings} ${many}`;
  }
  if (verdictOf(report) === "not checked") {
    return "Not checked against land";
  }
  return warnings === 0 ? "No blocking findings" : `No blocking findings, ${warnings} ${many}`;
}

// One nautical mile as an angle on the earth, the scale the route is measured on.
const NM_PER_DEGREE = 60;

/**
 * How far `point` sits from the straight line between `start` and `end`, in nautical miles.
 *
 * A local flat plane is enough: the question is which drawn segment a finding is nearest to, and a
 * course is tens of miles long at most. Longitude is scaled by the latitude's cosine so the answer
 * does not favour the east-west segments.
 */
export function segmentDistance(start: Position, end: Position, point: Position): number {
  const scale = Math.cos((point.latitude * Math.PI) / 180);
  const east = (position: Position) => (position.longitude - point.longitude) * scale * NM_PER_DEGREE;
  const north = (position: Position) => (position.latitude - point.latitude) * NM_PER_DEGREE;
  const x = east(end) - east(start);
  const y = north(end) - north(start);
  const lengthSquared = x * x + y * y;
  const along =
    lengthSquared === 0
      ? 0
      : Math.max(0, Math.min(1, (-east(start) * x + -north(start) * y) / lengthSquared));
  const dx = east(start) + along * x;
  const dy = north(start) + along * y;
  return Math.sqrt(dx * dx + dy * dy);
}

/** The index of the drawn segment nearest `point`, or `null` when there is no segment to draw. */
export function nearestSegment(positions: readonly Position[], point: Position): number | null {
  let nearest: number | null = null;
  let shortest = Number.POSITIVE_INFINITY;
  for (let index = 0; index + 1 < positions.length; index += 1) {
    const start = positions[index];
    const end = positions[index + 1];
    if (start === undefined || end === undefined) {
      continue;
    }
    const distance = segmentDistance(start, end, point);
    if (distance < shortest) {
      shortest = distance;
      nearest = index;
    }
  }
  return nearest;
}

/** The stretches of the drawn line, split by the colour the chart paints them. */
export type FindingSegments = { blocking: Position[][]; warning: Position[][] };

/**
 * The drawn segments the findings are about: one two-point line per segment that carries a finding.
 *
 * A finding between two marks belongs to the segment it is nearest, and blocking wins where a
 * warning lands on the same segment — the line never paints a blocked leg as only a warning. A
 * warning on another segment still shows, so it cannot be hidden by the blocking one.
 */
export function segmentsByLevel(
  positions: readonly Position[],
  findings: readonly ValidationFinding[],
): FindingSegments {
  const levels = new Map<number, FindingLevel>();
  for (const finding of findings) {
    const index = nearestSegment(positions, finding);
    if (index === null) {
      continue;
    }
    if (finding.level === "blocking" || !levels.has(index)) {
      levels.set(index, finding.level);
    }
  }
  const blocking: Position[][] = [];
  const warning: Position[][] = [];
  for (const index of [...levels.keys()].sort((left, right) => left - right)) {
    const segment = positions.slice(index, index + 2);
    if (segment.length < 2) {
      continue;
    }
    (levels.get(index) === "blocking" ? blocking : warning).push(segment);
  }
  return { blocking, warning };
}

/**
 * The Route check's page-level missing series line (SCRUM-944, SCRUM-1464). With a plan on screen
 * the check reads the plan's own hour; the map hour's error is never reported as missing route-check
 * data. With no plan the map hour is the only hour there is.
 */
export function checkMissingLine(
  hasPlan: boolean,
  planHour: string | null,
  planError: string | null,
  mapError: string | null,
): string[] {
  const error = hasPlan && planHour !== null ? planError : mapError;
  return error === null ? [] : ["wind and current series"];
}
