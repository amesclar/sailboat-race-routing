// The course as the crew draws it, kept as plain data so the interesting rules — order, labels,
// distance — are testable without a map. MapLibre itself needs WebGL, which jsdom does not have,
// so click, drag and delete are verified by a person in a browser; everything they *change* is
// decided here and covered by tests.

import type { Mark, Rounding } from "./api";

/** What a course mark is for (SCRUM-1420): a rounding mark, or a line to cross or log. */
export type MarkRole = "round" | "start" | "finish" | "log";

/** The kinds of waypoint a plan carries (SCRUM-1420). */
export type PlanWaypointKind = "start" | "tack" | "gybe" | "sail_change" | "user";

/** One waypoint of a plan response: id, position, kind, order and whether the user moved it. */
export type PlanWaypoint = {
  id: string;
  latitude: number;
  longitude: number;
  kind: PlanWaypointKind;
  order: number;
  user_moved: boolean;
};

export type Waypoint = {
  /** The mark's own name, as the race documents give it. */
  name: string;
  latitude: number;
  longitude: number;
  /** The mark's role when the API or the dialog sets it (SCRUM-1420); read from the name/note otherwise. */
  role?: MarkRole;
  /**
   * The crew's own words about the mark — "leave to port", "tide rips here" (SCRUM-758). The GPX
   * import carries one when the file has it (SCRUM-736, `docs/gpx-import.md`); an import is not
   * allowed to drop it. Nothing reads it but a person.
   */
  note?: string;
  /**
   * The side to leave the mark on — the NOR's "must be kept to port" as a value the planner can
   * read (SCRUM-745). It is a constraint, not an annotation: a closed set rather than prose, so a
   * routing algorithm never has to parse a sentence. Unset means the mark is rounded normally.
   */
  rounding?: Rounding;
};

const MARK_ROLES: readonly MarkRole[] = ["round", "start", "finish", "log"];

/**
 * What role a mark plays (SCRUM-1420): its explicit role when one is set, otherwise read from the
 * name and comment the way the import rules name them (`Start - ...`, `Finish - ...`, "time to
 * log"). Older stored courses and drafts carry no role field yet, so the chart reads those too.
 */
export function roleOf(waypoint: Pick<Waypoint, "name" | "note" | "role">): MarkRole {
  if (waypoint.role !== undefined && MARK_ROLES.includes(waypoint.role)) {
    return waypoint.role;
  }
  const name = waypoint.name.trim().toLowerCase();
  if (/^start\b/.test(name)) {
    return "start";
  }
  if (/^finish\b/.test(name)) {
    return "finish";
  }
  if ((waypoint.note ?? "").toLowerCase().includes("time to log")) {
    return "log";
  }
  return "round";
}

/**
 * The waypoints a plan response holds (SCRUM-1420), in their own order. `Plan` in `api.ts` does not
 * declare the field yet, so the raw response is read structurally and bad entries are skipped.
 */
export function planWaypoints(plan: unknown): PlanWaypoint[] {
  const raw = (plan as { waypoints?: unknown } | null)?.waypoints;
  if (!Array.isArray(raw)) {
    return [];
  }
  const parsed: PlanWaypoint[] = [];
  for (const entry of raw) {
    if (typeof entry !== "object" || entry === null) {
      continue;
    }
    const value = entry as Record<string, unknown>;
    const kind = value.kind;
    if (
      typeof value.id !== "string" ||
      typeof value.latitude !== "number" ||
      typeof value.longitude !== "number" ||
      (kind !== "start" &&
        kind !== "tack" &&
        kind !== "gybe" &&
        kind !== "sail_change" &&
        kind !== "user")
    ) {
      continue;
    }
    parsed.push({
      id: value.id,
      latitude: value.latitude,
      longitude: value.longitude,
      kind,
      order: typeof value.order === "number" ? value.order : 0,
      user_moved: value.user_moved === true,
    });
  }
  return parsed.sort((left, right) => left.order - right.order);
}

const EARTH_RADIUS_NM = 3440.065;

/**
 * `WP01..WPn`, zero-padded to at least two digits and wider when the count needs it.
 *
 * This is the server's rule too (app/exports.py), and it has to stay that way: the acceptance
 * criterion is that the map, the GPX and the CSV name the same waypoint the same thing.
 */
export function labels(count: number): string[] {
  const width = Math.max(2, String(Math.max(count, 1)).length);
  return Array.from({ length: count }, (_, index) => `WP${String(index + 1).padStart(width, "0")}`);
}

/**
 * The mark a frame names, as its index in the course, or none (SCRUM-927). A finding carries the
 * frame of the point it is about (`WP03`), so the chart can select that mark and the crew can drag
 * or nudge it instead of looking for it.
 */
export function markIndexIn(frame: string, count: number): number | null {
  const named = /^WP(\d+)$/.exec(frame);
  if (named === null) {
    return null;
  }
  const index = Number(named[1]) - 1;
  return index >= 0 && index < count ? index : null;
}

/** One arrow key's step, in degrees of latitude and longitude (SCRUM-927). */
export const NUDGE_DEGREES = 0.001;

/**
 * Where one arrow key moves a mark, as a change to apply, or `null` for any other key. A nudge is
 * a fifth of a mark's written precision, a few hundred feet — enough to fix a finding's mark by
 * hand without the chart jumping away.
 */
export function nudgeOf(key: string): { latitude: number; longitude: number } | null {
  const step = NUDGE_DEGREES;
  switch (key) {
    case "ArrowUp":
      return { latitude: step, longitude: 0 };
    case "ArrowDown":
      return { latitude: -step, longitude: 0 };
    case "ArrowLeft":
      return { latitude: 0, longitude: -step };
    case "ArrowRight":
      return { latitude: 0, longitude: step };
    default:
      return null;
  }
}

export function addWaypoint(course: Waypoint[], waypoint: Waypoint): Waypoint[] {
  return [...course, waypoint];
}

export function moveWaypoint(course: Waypoint[], index: number, to: Partial<Waypoint>): Waypoint[] {
  return course.map((waypoint, position) =>
    position === index ? { ...waypoint, ...to } : waypoint,
  );
}

/** Removing a mark closes the gap: the marks after it move up and take the lower labels. */
export function removeWaypoint(course: Waypoint[], index: number): Waypoint[] {
  return course.filter((_, position) => position !== index);
}

/**
 * Whether two courses are the same course, mark for mark (SCRUM-788).
 *
 * The file on disk is already in the leg's list more often than the crew remembers, so an import
 * has to recognise it: same count, same order, same names and the same positions to five decimals —
 * the precision the page writes everywhere else, so a round trip through the API still matches. A
 * stored mark carries more than a `Waypoint`, which is why only the three things a course *is* are
 * compared.
 */
export function sameCourse(
  left: readonly Waypoint[],
  right: readonly { name: string; latitude: number; longitude: number }[],
): boolean {
  if (left.length !== right.length) {
    return false;
  }
  const toKey = (mark: { name: string; latitude: number; longitude: number }) =>
    [
      mark.name.trim(),
      Math.round(mark.latitude * 100_000),
      Math.round(mark.longitude * 100_000),
    ].join("|");
  return left.every((mark, index) => toKey(right[index]) === toKey(mark));
}

/** Marks are sent with their index as `position`, which is what preserves the drawn order. */
export function toMarks(course: Waypoint[]): Mark[] {
  return course.map((waypoint) => ({
    name: waypoint.name.trim() || "Mark",
    latitude: waypoint.latitude,
    longitude: waypoint.longitude,
    // The constraint travels with the mark: a course stored from the chart keeps what the crew set.
    rounding: waypoint.rounding ?? null,
  }));
}

/** A position, with or without the rest of a mark: the import measures points it has no name for. */
export type Position = { latitude: number; longitude: number };

/** Great-circle distance in nautical miles; a sphere is plenty for a course a few miles long. */
export function distanceNm(from: Position | Waypoint, to: Position | Waypoint): number {
  const lat1 = (from.latitude * Math.PI) / 180;
  const lat2 = (to.latitude * Math.PI) / 180;
  const dLat = lat2 - lat1;
  const dLon = ((to.longitude - from.longitude) * Math.PI) / 180;
  const haversine =
    Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_NM * Math.asin(Math.min(1, Math.sqrt(haversine)));
}

/** The length of the drawn track, the number the course editor shows under the table. */
export function courseDistanceNm(course: Waypoint[]): number {
  let total = 0;
  for (let index = 1; index < course.length; index += 1) {
    total += distanceNm(course[index - 1], course[index]);
  }
  return total;
}

/**
 * A real three-mark course off Tacoma: start, Peapod Rocks, finish. It exists so the page can be
 * tried without a chart, and it is labelled illustrative everywhere its numbers are used.
 */
export function sampleCourse(): Waypoint[] {
  return [
    { name: "Start", latitude: 47.2805, longitude: -122.4415 },
    { name: "Peapod Rocks", latitude: 47.3412, longitude: -122.5127 },
    { name: "Finish", latitude: 47.3098, longitude: -122.3872 },
  ];
}

/** A new mark placed a little north-east of the last one, for the button that is not the map. */
export function nextWaypoint(course: Waypoint[]): Waypoint {
  const last = course[course.length - 1];
  const base = last ?? { name: "Start", latitude: 47.2805, longitude: -122.4415 };
  return {
    name: last ? `Mark ${course.length + 1}` : "Start",
    latitude: last ? Number((base.latitude + 0.01).toFixed(5)) : base.latitude,
    longitude: last ? Number((base.longitude + 0.01).toFixed(5)) : base.longitude,
  };
}

/** A box on the water, as MapLibre's `fitBounds` takes it: the south-west and north-east corners. */
export type CourseBounds = [[number, number], [number, number]];

/**
 * The box the drawn course covers, so the chart can be fitted to it (SCRUM-754). It is measured from
 * the course the page holds, not from the file an import came out of: a de-duplicated import fits
 * what is actually on the map. An empty course has no box, and a course with no spread — one mark,
 * or marks in a line — is given `span` degrees on the flat side, because a zero-size box is not a
 * box a chart can fit: MapLibre would take it to its maximum zoom and show a single point of water.
 */
export function courseBounds(course: Waypoint[], span = 0.01): CourseBounds | null {
  if (course.length === 0) {
    return null;
  }
  const latitudes = course.map((mark) => mark.latitude);
  const longitudes = course.map((mark) => mark.longitude);
  const south = Math.min(...latitudes);
  const north = Math.max(...latitudes);
  const west = Math.min(...longitudes);
  const east = Math.max(...longitudes);
  const flatLatitude = south === north ? span : 0;
  const flatLongitude = west === east ? span : 0;
  return [
    [west - flatLongitude, south - flatLatitude],
    [east + flatLongitude, north + flatLatitude],
  ];
}
