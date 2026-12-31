// The GPX course import (SCRUM-736): turn an organiser's file into the course the page draws.
//
// The rules here are `docs/gpx-import.md`, which the SCRUM-747 spike wrote against six files —
// the crew's own Navionics export, this planner's own export, a course built from a NOR/SI table,
// and three files written for the shapes nothing real covered. This module implements that decision
// and adds none of its own.
//
// It parses in the page: no file leaves the browser. And it is deliberately lenient — the crew's
// own export is not valid GPX 1.1 (it puts a `<time>` inside `<rte>`, carrying epoch seconds) and
// every routing app reads it, so the file is never checked against the schema.

import type { Rounding } from "./api";
import { type MarkRole, type Waypoint, distanceNm, labels, roleOf } from "./waypoints";

/** 2 MiB: a 20-point route is 2.5 kB and a dense track log is hundreds of kB. */
export const MAX_GPX_BYTES = 2 * 1024 * 1024;

/** The export's own limit, so a course that cannot go back to the plotter cannot come in. */
export const MAX_IMPORT_MARKS = 100;

/** Two marks are one leg; one point is not a course. */
export const MIN_IMPORT_MARKS = 2;

/** GPX 1.1, GPX 1.0 and a stripped namespace are all read; anything else is not GPX. */
const GPX_NAMESPACES: ReadonlySet<string> = new Set([
  "http://www.topografix.com/GPX/1/1",
  "http://www.topografix.com/GPX/1/0",
  "",
]);

/** A logger that wrote the same fix twice must not become a zero-length leg. */
const DUPLICATE_NM = 3 / 1852;

/** The column a mark's name is stored in (`marks.name`), and the note's own limit. */
const MAX_NAME = 120;
const MAX_NOTE = 200;

/** Our own export writes the label in `<name>` and the readable mark name in `<desc>`. */
const LABEL = /^WP\d+$/;

/** The metadata marker a saved plan export carries (SCRUM-1424). */
export const PLAN_EXPORT_MARKER = "plan export";

/** The exact refusal for a saved plan export in 0.2.7 (SCRUM-1424). */
export const PLAN_EXPORT_REFUSAL =
  "This file is a saved plan export. Uploading saved plans is not supported at this time.";

/** Which of the two objects a GPX file holds (SCRUM-1491): marks and/or track points. */
export type GpxContents = { marks: boolean; tracks: boolean };

/** Read what a file holds before an upload asks about the ignored part (SCRUM-1491). */
export function gpxContents(text: string): GpxContents {
  const parsed = new DOMParser().parseFromString(text, "application/xml");
  const root = parsed.documentElement;
  if (parsed.getElementsByTagName("parsererror")[0] || !root || root.localName !== "gpx") {
    return { marks: false, tracks: false };
  }
  const marks =
    children(root, "wpt").length > 0 ||
    descendants(root, "rte").some((route) => children(route, "rtept").length > 0);
  return { marks, tracks: descendants(root, "trkpt").length > 0 };
}

/**
 * How a note names the side to leave a mark on (SCRUM-895): a phrase, because a note is prose.
 *
 * "Keep to starboard", "leave Kellett Ledge to port" and "starboard rounding" all read; "starboard
 * side is shallow" does not, because nothing says to leave the mark that way.
 */
const SIDE_PHRASE = /\bto\s+(port|starboard)\b|\b(port|starboard)\s+rounding\b/gi;

/** Which container the positions came from. */
export type GpxShape = "route" | "waypoints" | "track";

export type ImportedCourse = {
  /** The marks in course order, each with the note the file carried, when it carried one. */
  waypoints: Waypoint[];
  shape: GpxShape;
  /** What was read and what was left out — a sentence for the person, not a warning. */
  summary: string;
  /** Things accepted that the crew should look at: joined segments, dropped repeats, cut text. */
  warnings: string[];
};

/** A file that cannot become a course, with the sentence the crew is shown. */
export class GpxImportError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "GpxImportError";
  }
}

/** UTF-8 bytes, because the size limit is about the file and not its characters. */
export function byteLength(text: string): number {
  return new TextEncoder().encode(text).length;
}

function children(parent: Element, name: string): Element[] {
  return Array.from(parent.children).filter((child) => child.localName === name);
}

function descendants(root: Element, name: string): Element[] {
  return Array.from(root.getElementsByTagNameNS("*", name));
}

function textOf(point: Element, name: string): string {
  const child = children(point, name)[0];
  return (child?.textContent ?? "").replace(/\s+/g, " ").trim();
}

function truncated(value: string, limit: number): { value: string; cut: boolean } {
  return value.length > limit ? { value: value.slice(0, limit), cut: true } : { value, cut: false };
}

type Position = { latitude: number; longitude: number };

function position(point: Element, index: number, shape: GpxShape): Position {
  const where = `the point at position ${index + 1} of the ${shape}`;
  const latitude = point.getAttribute("lat");
  const longitude = point.getAttribute("lon");
  if (latitude === null || longitude === null) {
    throw new GpxImportError(`${where} has no latitude or longitude`);
  }
  const values = [Number(latitude), Number(longitude)];
  if (!Number.isFinite(values[0]) || !Number.isFinite(values[1])) {
    throw new GpxImportError(
      `${where} is not a number: lat ${JSON.stringify(latitude)}, lon ${JSON.stringify(longitude)}`,
    );
  }
  const [north, east] = values as [number, number];
  if (Math.abs(north) > 90 || Math.abs(east) > 180) {
    throw new GpxImportError(
      `${where} is outside the world: lat ${north}, lon ${east} (latitude ±90, longitude ±180)`,
    );
  }
  return { latitude: north, longitude: east };
}

/** The mark's name and note, by the four naming cases the contract settled. */
function naming(
  point: Element,
  shape: GpxShape,
  label: string,
): { name: string; note: string; cutName: boolean; cutNote: boolean } {
  const name = textOf(point, "name");
  const description = textOf(point, "desc");
  const comment = textOf(point, "cmt");
  // A description supplies the name only where a name belongs: a route or waypoint is a named
  // thing, and a track point is not — what a log writes there is what the crew wrote, a note.
  const fromDescription = (!name || LABEL.test(name)) && description !== "" && shape !== "track";
  const rawName = name !== "" && !LABEL.test(name) ? name : fromDescription ? description : label;
  const rawNote = comment !== "" ? comment : description !== "" && !fromDescription ? description : "";
  const named = truncated(rawName, MAX_NAME);
  const noted = truncated(rawNote, MAX_NOTE);
  return { name: named.value, note: noted.value, cutName: named.cut, cutNote: noted.cut };
}

/**
 * The side a mark's note names, when it names one (SCRUM-895).
 *
 * The note stays the mark's comment; this only reads it. A note that names both sides is ambiguous,
 * so it sets none and the caller reports which mark it was rather than guessing.
 */
export function roundingFromNote(note: string): Rounding | "both" | undefined {
  const sides = new Set<string>();
  for (const match of note.matchAll(SIDE_PHRASE)) {
    sides.add((match[1] ?? match[2] ?? "").toLowerCase());
  }
  if (sides.size === 0) {
    return undefined;
  }
  return sides.size > 1 ? "both" : sides.has("port") ? "port" : "starboard";
}

/** The mark's role, read from its name and comment as the contract's import rule says. */
function importedRole(name: string, note: string): MarkRole {
  const role = roleOf({ name, note });
  if (role !== "round") {
    return role;
  }
  // The real course files say "Log the time" or "time to log", not only the role field.
  if (/\blog\b[^.]*\btime\b|\btime\b[^.]*\blog\b/i.test(note)) {
    return "log";
  }
  return "round";
}

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

/**
 * Read a GPX file into a course, or refuse it with the sentence a person can act on.
 *
 * Every refusal imports nothing: the caller replaces the course only with a file read whole.
 */
export function parseCourseGpx(text: string): ImportedCourse {
  const bytes = byteLength(text);
  if (bytes > MAX_GPX_BYTES) {
    throw new GpxImportError(
      `a GPX upload carries at most ${MAX_GPX_BYTES / 1024 / 1024} MB and this file is ` +
        `${(bytes / 1024 / 1024).toFixed(1)} MB`,
    );
  }

  const parsed = new DOMParser().parseFromString(text, "application/xml");
  const failure = parsed.getElementsByTagName("parsererror")[0];
  if (failure) {
    const reason = (failure.textContent ?? "").replace(/\s+/g, " ").trim();
    // Browsers say "error on line 4 at column 7"; jsdom says "5:8: unexpected close tag". Both
    // name a line, and the crew can find the file's fault from either.
    const line = /line[ :]+(\d+)/i.exec(reason)?.[1] ?? /^(\d+):\d+:/.exec(reason)?.[1];
    throw new GpxImportError(
      `this file is not readable as XML${line ? ` (line ${line})` : ""}: ${reason || "no reason given"}`,
    );
  }

  const root = parsed.documentElement;
  if (!root || root.localName !== "gpx") {
    throw new GpxImportError(
      `the root element is <${root?.localName ?? "none"}>, and a GPX file's root is <gpx>`,
    );
  }
  const namespace = root.namespaceURI ?? "";
  if (!GPX_NAMESPACES.has(namespace)) {
    throw new GpxImportError(
      `the root element is in the ${namespace} namespace, which is not a GPX namespace`,
    );
  }

  const marked = descendants(root, "metadata").some((metadata) =>
    children(metadata, "desc").some((desc) =>
      (desc.textContent ?? "").replace(/\s+/g, " ").includes(PLAN_EXPORT_MARKER),
    ),
  );
  if (marked) {
    throw new GpxImportError(PLAN_EXPORT_REFUSAL);
  }

  const routes = descendants(root, "rte").filter((route) => children(route, "rtept").length > 0);
  const waypoints = children(root, "wpt");
  const segments = descendants(root, "trk").flatMap((track) => children(track, "trkseg"));
  const trackPoints = segments.flatMap((segment) => children(segment, "trkpt"));

  let shape: GpxShape;
  let points: Element[];
  let containers: number;
  if (routes.length > 0) {
    shape = "route";
    containers = routes.length;
    points = routes.flatMap((route) => children(route, "rtept"));
  } else if (waypoints.length >= MIN_IMPORT_MARKS) {
    shape = "waypoints";
    containers = 1;
    points = waypoints;
  } else if (trackPoints.length > 0) {
    shape = "track";
    containers = segments.length;
    points = trackPoints;
  } else {
    throw new GpxImportError(
      "the file has no course in it: no route points, fewer than two waypoints and no track points",
    );
  }

  const warnings: string[] = [];
  if (containers > 1) {
    warnings.push(
      shape === "route"
        ? `${plural(containers, "route", "routes")} were joined in file order; each join is a straight line`
        : `${plural(containers, "track segment", "track segments")} were joined in file order; each join is a straight line`,
    );
  }

  const read = points.map((point, index) => ({ ...position(point, index, shape), point }));

  // Consecutive repeats collapse; a mark the course visits twice stays, because a start and finish
  // at the same buoy is a course and not a duplicate.
  const kept: typeof read = [];
  let dropped = 0;
  for (const candidate of read) {
    const previous = kept[kept.length - 1];
    if (previous && distanceNm(previous, candidate) < DUPLICATE_NM) {
      dropped += 1;
      continue;
    }
    kept.push(candidate);
  }
  if (dropped > 0) {
    warnings.push(`${plural(dropped, "repeated position in a row was", "repeated positions in a row were")} dropped`);
  }

  if (kept.length < MIN_IMPORT_MARKS) {
    throw new GpxImportError(
      `a course needs at least ${MIN_IMPORT_MARKS} marks and this file has ${kept.length}`,
    );
  }
  if (kept.length > MAX_IMPORT_MARKS) {
    throw new GpxImportError(
      `a course carries at most ${MAX_IMPORT_MARKS} marks and this file has ${kept.length}`,
    );
  }

  const frames = labels(kept.length);
  let cutNames = 0;
  let cutNotes = 0;
  let tookSide = 0;
  const ambiguous: string[] = [];
  const imported = kept.map((entry, index) => {
    const named = naming(entry.point, shape, frames[index]);
    if (named.cutName) {
      cutNames += 1;
    }
    if (named.cutNote) {
      cutNotes += 1;
    }
    const role = importedRole(named.name, named.note);
    // The rounding side the file's own words name, if it names one: the constraint a crew would
    // otherwise set again, mark by mark, on the chart. A non-round mark carries no side.
    const side = role !== "round" || named.note === "" ? undefined : roundingFromNote(named.note);
    if (side === "both") {
      ambiguous.push(frames[index]);
    } else if (side !== undefined) {
      tookSide += 1;
    }
    return {
      name: named.name,
      latitude: entry.latitude,
      longitude: entry.longitude,
      role,
      ...(named.note === "" ? {} : { note: named.note }),
      ...(side === "port" || side === "starboard" ? { rounding: side } : {}),
    };
  });
  if (cutNames > 0) {
    warnings.push(`${plural(cutNames, "mark name was", "mark names were")} cut to ${MAX_NAME} characters`);
  }
  if (cutNotes > 0) {
    warnings.push(`${plural(cutNotes, "note was", "notes were")} cut to ${MAX_NOTE} characters`);
  }
  if (tookSide > 0) {
    warnings.push(
      tookSide === 1
        ? "1 mark took its rounding side from its note; check it on the chart"
        : `${tookSide} marks took their rounding side from their note; check them on the chart`,
    );
  }
  if (ambiguous.length > 0) {
    warnings.push(
      `${plural(ambiguous.length, "mark names", "marks name")} both port and starboard, so no ` +
        `rounding side was set: ${ambiguous.join(", ")}`,
    );
  }

  const ignored: string[] = [];
  if (shape !== "route" && routes.length > 0) {
    ignored.push(`${plural(routes.length, "route", "routes")}`);
  }
  if (shape !== "waypoints" && waypoints.length > 0) {
    ignored.push(plural(waypoints.length, "waypoint", "waypoints"));
  }
  if (shape !== "track" && trackPoints.length > 0) {
    ignored.push(plural(trackPoints.length, "track point", "track points"));
  }

  const source =
    shape === "route"
      ? containers === 1
        ? "the route"
        : `${containers} routes`
      : shape === "waypoints"
        ? "the waypoints"
        : containers === 1
          ? "the track"
          : `${containers} track segments`;
  const summary =
    `Read ${plural(imported.length, "mark", "marks")} from ${source}` +
    (ignored.length > 0 ? `; the file's ${ignored.join(" and ")} were ignored.` : ".");

  return { waypoints: imported, shape, summary, warnings };
}
