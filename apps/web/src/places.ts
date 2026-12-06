// The place library on the client: the closed list of kinds, and the alias match that offers a
// saved place for a name the documents print.
//
// The parsing and the two coordinate notations are the server's job (`app/coordinates.py`), so
// nothing here turns text into numbers: a typed position is posted as typed and the place that
// comes back carries both notations it can show.

import type { Place, PlaceKind } from "./api";

/** The kinds a crew can choose; the server refuses anything outside the same list. */
export const PLACE_KINDS: readonly PlaceKind[] = [
  "buoy",
  "can",
  "light",
  "headland",
  "bridge",
  "dock",
  "gate centre",
  "start-line end",
  "finish-line end",
  "other",
];

type Named = Pick<Place, "name" | "aliases">;

/**
 * Whether a saved place answers to a name — by its own name or by one of its aliases.
 *
 * Case and surrounding space are ignored because the same buoy is "GREEN 3" in one race's SI and
 * "Green 3" in the next. A match is only ever *offered*: the crew clicks it, so a shared name
 * never places a mark on its own.
 */
export function matchesName(place: Named, name: string): boolean {
  const key = name.trim().toLowerCase();
  if (key === "") {
    return false;
  }
  return place.name.trim().toLowerCase() === key || place.aliases.some(
    (alias) => alias.trim().toLowerCase() === key,
  );
}

/** The precision sentence for a captured place, or the honest admission that none is known. */
export function precisionLabel(place: Place): string {
  if (place.precision_m === null) {
    return "precision unknown";
  }
  return `±${Math.round(place.precision_m)} m`;
}
