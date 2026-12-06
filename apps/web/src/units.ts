// Every number the page prints in a unit is formatted here (SCRUM-708). One module, because two
// sites converting on their own is how a page ends up printing the same speed two ways.
//
// The request body never leaves API units: lengths are metres, speeds knots, distances nautical
// miles. Only what a reader sees converts, so a plan's numbers do not change because someone reads
// them in miles.
//
// The speed choices and their labels are wind-map's (`WindSpeedUnit`, `SPEED_UNIT_LABEL`), so the
// two apps read alike rather than this one inventing a second vocabulary.

/** A length unit, and the unit a depth is read in: a hull and a shoal are both measured. */
export type LengthUnit = "m" | "ft";

/** wind-map's four speed choices, in its labels: knots, km/h, mph, m/s. */
export type SpeedUnit = "kn" | "km/h" | "mph" | "m/s";

/** The units a course and a leg distance can be read in. */
export type DistanceUnit = "nm" | "mi" | "km";

/** The four numbers the page prints in a unit, each with the unit it is read in. */
export type Units = {
  length: LengthUnit;
  speed: SpeedUnit;
  distance: DistanceUnit;
  depth: LengthUnit;
};

export const METRES_PER_FOOT = 0.3048;

/** Metres in one of each distance unit: the nautical mile is exact at 1 852 m. */
const METRES_PER_DISTANCE: Record<DistanceUnit, number> = { nm: 1852, mi: 1609.344, km: 1000 };
const METRES_PER_NAUTICAL_MILE = METRES_PER_DISTANCE.nm;

/** Knots per one speed unit, wind-map's numbers: 1 kt = 1.852 km/h = 1.15078 mph = 0.514444 m/s. */
const KNOTS_PER_SPEED: Record<SpeedUnit, number> = {
  kn: 1,
  "km/h": 1.852,
  mph: 1.15078,
  "m/s": 0.514444,
};

/** A number as the page prints it, with the caller's decimals and no trailing zeros: a polar
 * label that said `12` still says `12`, and one that said `12.5` still says `12.5`. */
function shown(value: number): number {
  return Number(value.toFixed(2));
}

/** The unit a length is labelled with on the page: `m` or `ft`. */
export function lengthLabel(unit: LengthUnit): string {
  return unit;
}

/** A length in metres, in the unit the page is reading. */
export function lengthValue(metres: number, unit: LengthUnit): number {
  return unit === "ft" ? metres / METRES_PER_FOOT : metres;
}

/** A length as the page prints it, e.g. "12.09 m" or "39.67 ft". */
export function formatLength(metres: number, unit: LengthUnit, digits = 2): string {
  return `${lengthValue(metres, unit).toFixed(digits)} ${unit}`;
}

/** A depth as the page prints it: a length in the depth unit, read as a depth. */
export function formatDepth(metres: number, unit: LengthUnit, digits = 2): string {
  return formatLength(metres, unit, digits);
}

/** A length the person typed, in metres for the API. */
export function lengthInMetres(value: number, unit: LengthUnit): number {
  return unit === "ft" ? value * METRES_PER_FOOT : value;
}

/** One typed length moved from one unit to the other, at the two decimals the form shows. */
export function convertLength(value: string, from: LengthUnit, to: LengthUnit): string {
  if (value.trim() === "") {
    return value;
  }
  const typed = Number(value);
  if (!Number.isFinite(typed)) {
    return value;
  }
  return lengthValue(lengthInMetres(typed, from), to).toFixed(2);
}

/** The unit a speed is labelled with: `kn`, `km/h`, `mph` or `m/s`. */
export function speedLabel(unit: SpeedUnit): string {
  return unit;
}

/** A speed in knots, in the unit the page is reading. */
export function speedValue(knots: number, unit: SpeedUnit): number {
  return knots * KNOTS_PER_SPEED[unit];
}

/** A speed as the page prints it at the decimals the call site shows, e.g. "0.58 kn". */
export function formatSpeed(knots: number, unit: SpeedUnit, digits = 2): string {
  return `${speedValue(knots, unit).toFixed(digits)} ${unit}`;
}

/** A speed from a label that showed the bare number, e.g. a polar curve's "12 kn" or "12.5 kn". */
export function formatSpeedCompact(knots: number, unit: SpeedUnit): string {
  return `${shown(speedValue(knots, unit))} ${unit}`;
}

/** The unit a distance is labelled with: `nm`, `mi` or `km`. */
export function distanceLabel(unit: DistanceUnit): string {
  return unit;
}

/** A distance in nautical miles, in the unit the page is reading. */
export function distanceValue(nauticalMiles: number, unit: DistanceUnit): number {
  const metres = nauticalMiles * METRES_PER_NAUTICAL_MILE;
  return metres / METRES_PER_DISTANCE[unit];
}

/** A distance as the page prints it, e.g. "12.34 nm" or "14.20 mi". */
export function formatDistance(nauticalMiles: number, unit: DistanceUnit, digits = 2): string {
  return `${distanceValue(nauticalMiles, unit).toFixed(digits)} ${unit}`;
}
