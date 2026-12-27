// What the printed plan reads (SCRUM-830): the sail changes the map marks, the per-mark list the
// screen gave up in SCRUM-819 and paper needs back, and the shape a captured chart takes. Kept out of
// the components so the rules — which leg is a change, what a constraint reads as — are tested
// directly, without a browser or a canvas.

import type { SymbolShape, SymbolTone } from "./markSymbol";
import type { PlannedLeg } from "./api";
import type { Reading } from "./timeline";
import { labels, type Waypoint } from "./waypoints";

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
  latitude: string;
  longitude: string;
  constraint: string;
  note: string;
};

/** What a mark's constraint reads as on paper, in the words the chart's key uses. */
export function constraintLabel(rounding: Waypoint["rounding"]): string {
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
  return course.map((mark, index) => ({
    frame: frames[index],
    name: mark.name,
    latitude: mark.latitude.toFixed(5),
    longitude: mark.longitude.toFixed(5),
    constraint: constraintLabel(mark.rounding),
    note: (mark.note ?? "").trim(),
  }));
}
