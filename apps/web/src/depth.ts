// Whether the recorded depth grid covers the course on screen (SCRUM-880).
//
// The API knows the boxes; this file is the one place that decides what they mean for a course. A
// course wholly inside a box is "checked", a course with no mark inside any box is "none", and the
// rest is "partial". An unreadable grid is "unavailable" and is never turned into "checked".

export type DepthBox = {
  name: string;
  west: number;
  south: number;
  east: number;
  north: number;
};

export type DepthReport = {
  available: boolean;
  source: string | null;
  retrieved_at: string | null;
  cell_deg: number | null;
  boxes: DepthBox[];
};

/** A mark's position: the two numbers, in either the API's or the page's own shape. */
export type DepthPoint = { latitude: number; longitude: number };

export type DepthCoverage = "checked" | "partial" | "none" | "unavailable";

function holds(box: DepthBox, point: DepthPoint): boolean {
  return (
    point.longitude >= box.west &&
    point.longitude < box.east &&
    point.latitude >= box.south &&
    point.latitude < box.north
  );
}

/**
 * What the grid says about this course, or `null` when there is nothing to say: no report yet, or
 * no marks to ask about. A report that could not be read is "unavailable", not "checked".
 */
export function depthCoverage(
  report: DepthReport | null,
  points: readonly DepthPoint[],
): DepthCoverage | null {
  if (report === null || points.length === 0) {
    return null;
  }
  if (!report.available) {
    return "unavailable";
  }
  const inside = points.filter((point) => report.boxes.some((box) => holds(box, point))).length;
  if (inside === points.length) {
    return "checked";
  }
  return inside === 0 ? "none" : "partial";
}

/** The recorded waters, as a sentence names them: "San Francisco Bay and San Juan Islands". */
export function boxNames(report: DepthReport): string {
  const names = report.boxes.map((box) => box.name);
  if (names.length <= 1) {
    return names[0] ?? "";
  }
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

/** The four edges of a course, or `null` when there is no mark to take them from. */
export function courseBounds(
  points: readonly DepthPoint[],
): { west: number; south: number; east: number; north: number } | null {
  if (points.length === 0) {
    return null;
  }
  const latitudes = points.map((point) => point.latitude);
  const longitudes = points.map((point) => point.longitude);
  return {
    west: Math.min(...longitudes),
    south: Math.min(...latitudes),
    east: Math.max(...longitudes),
    north: Math.max(...latitudes),
  };
}

/**
 * One recording job the service runs for a course's box (SCRUM-917): the stage it has reached, and
 * the day and source when it is done.
 */
export type DepthRecording = {
  id: string;
  state: "queued" | "fetching" | "gridding" | "done" | "failed";
  name: string;
  west: number;
  south: number;
  east: number;
  north: number;
  day: string | null;
  source: string | null;
  reason: string | null;
};

/** The box a recording covers, in the words the notice shows above the time it takes. */
export function boundsText(bounds: {
  west: number;
  south: number;
  east: number;
  north: number;
}): string {
  return (
    `Box: west ${bounds.west.toFixed(4)}, south ${bounds.south.toFixed(4)},` +
    ` east ${bounds.east.toFixed(4)}, north ${bounds.north.toFixed(4)}.`
  );
}

/** What the job is doing, in words a crew waiting for it can act on. */
export function stageText(state: DepthRecording["state"]): string {
  switch (state) {
    case "queued":
      return "queued";
    case "fetching":
      return "asking NOAA for this box's depth areas";
    case "gridding":
      return "building the 1 km grid";
    case "done":
      return "done";
    case "failed":
      return "stopped";
  }
}
