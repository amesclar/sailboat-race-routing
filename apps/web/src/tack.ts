// Which tack a leg is sailed on (SCRUM-1355): a display calculation from the wind direction and
// the leg's course. P when the wind comes from the left side of the course, S from the right. On a
// downwind leg P/S names the wind side; the plan stores no tack or gybe point, so nothing here
// changes a plan value.

/** P: wind from the left side of the course; S: wind from the right side. */
export type Tack = "P" | "S";

/** A leg with no wind reading shows a dash rather than a made-up side. */
export function tackOf(
  bearingDeg: number,
  windFromDeg: number | null | undefined,
): Tack | "—" {
  if (
    windFromDeg === null ||
    windFromDeg === undefined ||
    !Number.isFinite(bearingDeg) ||
    !Number.isFinite(windFromDeg)
  ) {
    return "—";
  }
  // How far the wind's source lies clockwise of the direction the boat sails: 0 is dead ahead,
  // 90 the right side, 180 dead astern and 270 the left side.
  const relative = (((windFromDeg - bearingDeg) % 360) + 360) % 360;
  return relative > 180 ? "P" : "S";
}
