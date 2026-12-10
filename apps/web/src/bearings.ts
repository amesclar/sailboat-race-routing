// How a direction reads (SCRUM-874). A crew that steers by compass points, or reads a barb at a
// glance, should not be given padded numbers; one setting changes the words, never the value the
// plan was computed from.

export type Bearings = "degrees" | "cardinal" | "barbs";

export const BEARING_CHOICES: readonly { id: Bearings; label: string }[] = [
  { id: "degrees", label: "Degrees — 045°" },
  { id: "cardinal", label: "Cardinal — NE" },
  { id: "barbs", label: "Barbs — the direction as a wind barb" },
];

export const DEFAULT_BEARINGS: Bearings = "degrees";

/** The sixteen points a compass names, clockwise from north. */
const POINTS = [
  "N",
  "NNE",
  "NE",
  "ENE",
  "E",
  "ESE",
  "SE",
  "SSE",
  "S",
  "SSW",
  "SW",
  "WSW",
  "W",
  "WNW",
  "NW",
  "NNW",
] as const;

/** The nearest compass point to a bearing, with anything outside 0–360 folded back in. */
export function cardinalOf(degrees: number): string {
  const wrapped = ((degrees % 360) + 360) % 360;
  return POINTS[Math.round(wrapped / 22.5) % POINTS.length];
}

/**
 * A bearing as the readout says it: whole degrees zero-padded to three, the nearest compass point,
 * or nothing for barbs — the row draws the barb itself, and the words are for a screen reader.
 */
export function bearingText(degrees: number, mode: Bearings): string {
  if (mode === "cardinal") {
    return cardinalOf(degrees);
  }
  if (mode === "barbs") {
    return "";
  }
  return `${String(Math.round(degrees)).padStart(3, "0")}°`;
}

/**
 * The feathers a wind barb carries for a speed, in the same steps the chart's barbs use: a pennant
 * for 50 knots, a full barb for 10, a half barb for 5.
 */
export function barbFeathers(knots: number): { pennants: number; full: number; half: number; calm: boolean } {
  // Below three knots a barb is a ring: there is no direction to draw with feathers.
  if (knots < 3) {
    return { pennants: 0, full: 0, half: 0, calm: true };
  }
  const rounded = Math.round(knots / 5) * 5;
  const pennants = Math.floor(rounded / 50);
  const rest = rounded - pennants * 50;
  const full = Math.floor(rest / 10);
  const half = rest - full * 10 >= 5 ? 1 : 0;
  return { pennants, full, half, calm: false };
}

/** What a row with barbs still says out loud, so the glyph is not the only reading. */
export function spokenBearing(degrees: number, mode: Bearings): string {
  return mode === "barbs"
    ? `${String(Math.round(degrees)).padStart(3, "0")}°, ${cardinalOf(degrees)}`
    : bearingText(degrees, mode);
}
