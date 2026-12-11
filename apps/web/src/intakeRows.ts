// The SI/NOR row mapping: what an import's marks become in the panel, and which of them are placed
// (SCRUM-1001). No React here: a row is the panel's own draft, and a placed row is the waypoint the
// page draws.

import type { CourseImport } from "./api";
import type { Waypoint } from "./waypoints";

export type Row = {
  name: string;
  latitude: string;
  longitude: string;
  rounding: string;
  source: string;
  /** The library place this row was placed from, when the crew saved or reused one. */
  placeId: number | null;
  /** True when the crew says the mark cannot be found on the chart, with the reason beside it. */
  unplaceable: boolean;
  reason: string;
};

export type Placed = { name: string; latitude: number; longitude: number };

export function rowsFrom(imported: CourseImport): Row[] {
  return imported.marks.map((mark) => ({
    name: mark.name,
    latitude: mark.latitude === null ? "" : String(mark.latitude),
    longitude: mark.longitude === null ? "" : String(mark.longitude),
    rounding: mark.rounding ?? "",
    source: mark.source_quote,
    placeId: null,
    unplaceable: false,
    reason: "",
  }));
}

export function placed(row: Row): Placed | null {
  if (row.unplaceable) {
    return null;
  }
  const latitude = Number(row.latitude);
  const longitude = Number(row.longitude);
  if (row.latitude.trim() === "" || row.longitude.trim() === "") {
    return null;
  }
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    return null;
  }
  return { name: row.name, latitude, longitude };
}

export function placedRows(rows: Row[]): Waypoint[] {
  return rows.flatMap((row) => {
    const mark = placed(row);
    return mark === null ? [] : [mark];
  });
}
