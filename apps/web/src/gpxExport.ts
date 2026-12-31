// The GPX files a plan leaves as (SCRUM-1491): marks for a course, waypoints for a track, both,
// and the planned route from the server. Built in the page from what the chart shows, so the file
// and the screen name the same marks and waypoints.

import { type PlanWaypoint, type Waypoint, labels, roleOf } from "./waypoints";

/** The download choices in Plan Results (SCRUM-1491), plus the server PDF behind Print plan. */
export type DownloadFormat =
  | "csv"
  | "marks"
  | "waypoints"
  | "marks-waypoints"
  | "planned-route";
export type ExportFormat = DownloadFormat | "pdf";

/** The type word in a GPX file's name. */
const FILE_TYPES: Record<Exclude<DownloadFormat, "csv">, string> = {
  marks: "marks",
  waypoints: "waypoints",
  "marks-waypoints": "marks-waypoints",
  "planned-route": "planned-route",
};

const GPX_NS = "http://www.topografix.com/GPX/1/1";
const GPX_CREATOR = "sailboat-race-routing";

function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function coordinate(latitude: number, longitude: number): string {
  return `lat="${latitude.toFixed(6)}" lon="${longitude.toFixed(6)}"`;
}

/** The mark labels and role lines, matching the server's `gpx_document`. */
function waypointElements(marks: readonly Waypoint[]): string {
  const frames = labels(marks.length);
  return marks
    .map((mark, index) => {
      const role = roleOf(mark);
      const side =
        role === "round" && (mark.rounding === "port" || mark.rounding === "starboard")
          ? mark.rounding
          : "none";
      return [
        `  <wpt ${coordinate(mark.latitude, mark.longitude)}>`,
        `    <name>${escapeXml(frames[index])}</name>`,
        `    <cmt>role: ${role}; side: ${side}</cmt>`,
        `    <desc>${escapeXml(mark.name)}</desc>`,
        "  </wpt>",
      ].join("\n");
    })
    .join("\n");
}

/** One track whose points are the plan's waypoints, named by kind and id. */
function trackElement(waypoints: readonly PlanWaypoint[], name: string): string {
  const ordered = [...waypoints].sort((left, right) => left.order - right.order || left.id.localeCompare(right.id));
  const points = ordered
    .map((waypoint) =>
      [
        `      <trkpt ${coordinate(waypoint.latitude, waypoint.longitude)}>`,
        `        <name>${escapeXml(`${waypoint.kind} ${waypoint.id}`)}</name>`,
        "      </trkpt>",
      ].join("\n"),
    )
    .join("\n");
  return [
    "  <trk>",
    `    <name>${escapeXml(name)}</name>`,
    "    <trkseg>",
    points,
    "    </trkseg>",
    "  </trk>",
  ]
    .filter((line) => line !== "")
    .join("\n");
}

function documentOf(body: string): string {
  return (
    `<?xml version="1.0" encoding="UTF-8"?>\n` +
    `<gpx version="1.1" creator="${GPX_CREATOR}" xmlns="${GPX_NS}">\n` +
    `${body}\n</gpx>\n`
  );
}

/** Marks for a course: `wpt` marks only, no track and no plan export marker. */
export function marksGpx(marks: readonly Waypoint[]): string {
  return documentOf(waypointElements(marks));
}

/** Marks and waypoints: the `wpt` marks plus one track of the plan's waypoints. */
export function marksAndWaypointsGpx(
  marks: readonly Waypoint[],
  waypoints: readonly PlanWaypoint[],
  name: string,
): string {
  const parts = [waypointElements(marks), trackElement(waypoints, name)].filter(
    (part) => part !== "",
  );
  return documentOf(parts.join("\n"));
}

/** Waypoints for a track: one track of the waypoints only, no `wpt` and no track line. */
export function waypointsGpx(waypoints: readonly PlanWaypoint[], name: string): string {
  return documentOf(trackElement(waypoints, name));
}

/** Whether any mark on screen names a rounding side. */
export function marksNameRoundingSide(marks: readonly Waypoint[]): boolean {
  return marks.some(
    (mark) =>
      roleOf(mark) === "round" && (mark.rounding === "port" || mark.rounding === "starboard"),
  );
}

/** The local calendar date as `YYYY-MM-DD`. */
export function fileDate(date: Date = new Date()): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

/** The name a fresh plan's GPX file leaves as: `<name>-<type>-<YYYY-MM-DD>.gpx`. */
export function gpxFileName(
  name: string,
  type: Exclude<DownloadFormat, "csv">,
  date: Date = new Date(),
): string {
  const base = name.trim().replace(/\s+/g, "-").toLowerCase() || "plan";
  return `${base}-${FILE_TYPES[type]}-${fileDate(date)}.gpx`;
}

/** Save a text file from the page. */
export function saveTextFile(fileName: string, text: string, type: string): void {
  const href = URL.createObjectURL(new Blob([text], { type }));
  const link = document.createElement("a");
  link.href = href;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(href);
}
