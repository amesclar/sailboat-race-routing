// What the printed plan reads (SCRUM-830): the sail changes the map marks, the per-mark list the
// screen gave up in SCRUM-819 and paper needs back, and the shape a captured chart takes. Kept out of
// the components so the rules — which leg is a change, what a constraint reads as — are tested
// directly, without a browser or a canvas.

import type { SymbolShape, SymbolTone } from "./markSymbol";
import type { PlannedLeg } from "./api";
import type { Reading } from "./timeline";
import {
  labels,
  type MarkRole,
  type PlanWaypoint,
  type PlanWaypointKind,
  roleOf,
  type Waypoint,
} from "./waypoints";

/** The warning the owner gave when the alternate depth plan is shown (SCRUM-1419, SCRUM-1424). */
export const ALTERNATE_DEPTH_WARNING =
  "The alternate plan touches areas not covered by existing reference data.";

/** One point on the printed picture, as a fraction of its own width and height. */
export type PicturePoint = { x: number; y: number };

/** A mark as the picture marks it: the frame it carries on the chart and its symbol's two halves. */
export type PictureMark = PicturePoint & {
  frame: string;
  name: string;
  shape: SymbolShape;
  tone: SymbolTone;
  side: "P" | "S" | "";
};

/** A weather glyph, already drawn: the chart's own SVG, placed on the picture. */
export type PictureGlyph = PicturePoint & { svg: string };

/** A sail change the plan proposes, placed where the leg it starts is. */
export type PictureSail = PicturePoint & { sail: string; waypoint: string };

/**
 * The chart as one picture. `image` is the canvas's own PNG; the rest is what the canvas does not
 * hold, because the marks and glyphs are DOM markers over it rather than layers in it.
 */
export type ChartPicture = {
  image: string;
  width: number;
  height: number;
  marks: PictureMark[];
  glyphs: PictureGlyph[];
  sails: PictureSail[];
};

/** A mark the camera left outside the picture: its place is off the canvas's own edges. */
export function marksOffSheet(marks: readonly PicturePoint[]): number {
  return marks.filter((mark) => mark.x < 0 || mark.x > 1 || mark.y < 0 || mark.y > 1).length;
}

/**
 * The count on screen, beside the print button (SCRUM-1098, SCRUM-1332): `2 of 4 marks are off the
 * chart and will not print. Adjust the view, or press Show all marks.`
 */
export function offSheetSentence(off: number, total: number): string {
  if (off === 1) {
    return `1 of ${total} marks is off the chart and will not print. Adjust the view, or press Show all marks.`;
  }
  return `${off} of ${total} marks are off the chart and will not print. Adjust the view, or press Show all marks.`;
}

/** The same count on paper (SCRUM-1332): there is no button on the sheet to press. */
export function offSheetPrintedSentence(off: number, total: number): string {
  if (off === 1) {
    return `1 of ${total} marks is off the chart and is not in the picture.`;
  }
  return `${off} of ${total} marks are off the chart and are not in the picture.`;
}

/**
 * The name a printed plan is saved under: the course as the plan names it, then the day it was
 * printed (SCRUM-869). A browser names a saved PDF after the page's title, so this is the title for
 * as long as the print dialog is up.
 *
 * The words are kept as typed, because a person reads this name in a folder; only the characters a
 * file system refuses become a dash. A course with no name prints as `plan` rather than as a date
 * alone.
 */
export function printFileName(course: string, at: Date = new Date()): string {
  const name = course.trim().replace(/[\\/:*?"<>|]+/g, "-") || "plan";
  const day = `${at.getFullYear()}-${String(at.getMonth() + 1).padStart(2, "0")}-${String(
    at.getDate(),
  ).padStart(2, "0")}`;
  return `${name} ${day}`;
}

/** A chart that can hand the page its picture, or nothing when it has not drawn yet. */
export type CaptureChart = () => ChartPicture | null;

export type SailChange = {
  waypoint: string;
  mark: string;
  sail: string;
  /** Seconds from the plan's start, the same clock the schedule prints. */
  from: number;
  latitude: number;
  longitude: number;
};

/**
 * The legs where the sail differs from the one before: the plan's first leg is the sail it starts
 * with, not a change, and a leg that repeats the last sail is not one either.
 */
export function sailChanges(readings: readonly Reading[]): SailChange[] {
  const changes: SailChange[] = [];
  for (let index = 1; index < readings.length; index += 1) {
    const reading = readings[index];
    const previous = readings[index - 1];
    if (reading.sail !== previous.sail) {
      changes.push({
        waypoint: reading.fromWaypoint,
        mark: reading.fromMark,
        sail: reading.sail,
        from: reading.from,
        latitude: reading.latitude,
        longitude: reading.longitude,
      });
    }
  }
  return changes;
}

/**
 * Every sail change the plan makes, in the order they happen (SCRUM-1104): the legs that start on
 * a different sail from the one before, and the changes each leg makes after it starts. One list
 * for the chart's chips and the printed table, so a change drawn on the water is a change on paper.
 */
export function planSailChanges(plan: { legs: readonly PlannedLeg[] }, readings: readonly Reading[]): SailChange[] {
  const changes = [...sailChanges(readings)];
  plan.legs.forEach((leg, position) => {
    const reading = readings[position];
    if (reading === undefined) {
      return;
    }
    for (const change of leg.sail_changes ?? []) {
      changes.push({
        waypoint: leg.from_waypoint,
        mark: `${leg.from_mark} +${change.distance_nm.toFixed(1)} nm`,
        sail: change.sail,
        from: Math.round(reading.from + change.from_seconds),
        latitude: change.latitude,
        longitude: change.longitude,
      });
    }
  });
  return changes.sort((left, right) => left.from - right.from);
}

export type MarkRow = {
  frame: string;
  name: string;
  role: MarkRole;
  latitude: string;
  longitude: string;
  constraint: string;
  note: string;
};

/** What a mark's constraint reads as on paper, in the words the chart's key uses. */
export function constraintLabel(
  rounding: Waypoint["rounding"],
  role: MarkRole = "round",
): string {
  if (role === "start") {
    return "Start";
  }
  if (role === "finish") {
    return "Finish";
  }
  if (role === "log") {
    return "Log";
  }
  if (rounding === "port") {
    return "Keep to port";
  }
  if (rounding === "starboard") {
    return "Keep to starboard";
  }
  return "—";
}

/**
 * The per-mark list a print carries: the frame, the name, the position at the page's five decimals,
 * the constraint and the crew's comment. It is the list SCRUM-819 removed from the screen — a print
 * is the one place it is right, because it can be read without the map.
 */
export function markRows(course: readonly Waypoint[]): MarkRow[] {
  const frames = labels(course.length);
  return course.map((mark, index) => {
    const role = roleOf(mark);
    return {
      frame: frames[index],
      name: mark.name,
      role,
      latitude: mark.latitude.toFixed(5),
      longitude: mark.longitude.toFixed(5),
      constraint: constraintLabel(mark.rounding, role),
      note: (mark.note ?? "").trim(),
    };
  });
}

/** The warning while the alternate depth plan is shown, read from the plan response. */
export function depthWarning(plan: unknown): string | null {
  const depth = (plan as { depth_plans?: unknown } | null)?.depth_plans;
  if (typeof depth !== "object" || depth === null) {
    return null;
  }
  const value = depth as Record<string, unknown>;
  if (value.shown !== "alternate") {
    return null;
  }
  const alternate = value.alternate;
  if (typeof alternate !== "object" || alternate === null) {
    return null;
  }
  const planValue = alternate as Record<string, unknown>;
  if (planValue.warning !== true) {
    return null;
  }
  const message = typeof planValue.message === "string" ? planValue.message.trim() : "";
  return message || ALTERNATE_DEPTH_WARNING;
}

/** The kind's words on paper, with the circle or star the chart uses. */
export function waypointKindLabel(kind: PlanWaypointKind): string {
  switch (kind) {
    case "start":
      return "Start";
    case "tack":
      return "Tack";
    case "gybe":
      return "Gybe";
    case "sail_change":
      return "Sail change";
    case "user":
      return "User waypoint";
  }
}

export type WaypointRow = {
  id: string;
  kind: PlanWaypointKind;
  label: string;
  symbol: "circle" | "star";
  latitude: string;
  longitude: string;
  lock: boolean;
};

/** One row per plan waypoint, in order, with its symbol and user-moved lock. */
export function waypointRows(waypoints: readonly PlanWaypoint[]): WaypointRow[] {
  return [...waypoints]
    .sort((left, right) => left.order - right.order)
    .map((waypoint) => ({
      id: waypoint.id,
      kind: waypoint.kind,
      label: waypointKindLabel(waypoint.kind),
      symbol: waypoint.kind === "sail_change" ? "star" : "circle",
      latitude: waypoint.latitude.toFixed(5),
      longitude: waypoint.longitude.toFixed(5),
      lock: waypoint.user_moved,
    }));
}

export type PlottedWaypoint = PlanWaypoint & PicturePoint;

/**
 * Place the plan waypoints over the captured picture from the marks' own projection.
 *
 * The chart snapshot carries the marks' positions as picture fractions; fitting the course
 * bounds to those marks gives each waypoint its place on the paper without a live map.
 */
export function projectWaypoints(
  picture: ChartPicture,
  course: readonly Waypoint[],
  waypoints: readonly PlanWaypoint[],
): PlottedWaypoint[] {
  const byFrame = new Map(labels(course.length).map((frame, index) => [frame, course[index]]));
  const pairs = picture.marks.flatMap((mark) => {
    const waypoint = byFrame.get(mark.frame);
    return waypoint === undefined ? [] : [{ mark, waypoint }];
  });
  if (pairs.length === 0) {
    return [];
  }
  const latitudes = pairs.map((pair) => pair.waypoint.latitude);
  const longitudes = pairs.map((pair) => pair.waypoint.longitude);
  const xs = pairs.map((pair) => pair.mark.x);
  const ys = pairs.map((pair) => pair.mark.y);
  const south = Math.min(...latitudes);
  const north = Math.max(...latitudes);
  const west = Math.min(...longitudes);
  const east = Math.max(...longitudes);
  const left = Math.min(...xs);
  const right = Math.max(...xs);
  const top = Math.min(...ys);
  const bottom = Math.max(...ys);
  const place = (longitude: number, latitude: number): PicturePoint => ({
    x:
      east === west || right === left
        ? (left + right) / 2
        : left + ((longitude - west) / (east - west)) * (right - left),
    y:
      north === south || bottom === top
        ? (top + bottom) / 2
        : top + ((north - latitude) / (north - south)) * (bottom - top),
  });
  return [...waypoints]
    .sort((leftWaypoint, rightWaypoint) => leftWaypoint.order - rightWaypoint.order)
    .map((waypoint) => ({
      ...waypoint,
      ...place(waypoint.longitude, waypoint.latitude),
    }));
}
