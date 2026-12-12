// The place library on the client: the closed list of kinds, the alias match that offers a saved
// place for a name the documents print, and the top bar's lookup of any place by name (SCRUM-954).
//
// The lookup is the server's job (`app/geocode.py`), which asks OpenStreetMap's Nominatim with the
// policy it publishes. Nothing here turns text into numbers, and nothing here stores a place: the
// library keeps only what a crew captured for a course.

import type { Place, PlaceKind, PlaceLookup } from "./api";

export type { PlaceLookup };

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

/** How long the search waits after a keystroke before it asks: typing a name is not six lookups. */
export const PLACE_SEARCH_DEBOUNCE_MS = 250;

/** Below this many letters nothing is asked: one letter matches most of the world. */
export const PLACE_SEARCH_MIN_CHARS = 2;

/** The API's place lookup, with the words encoded: a name with a slash in it stays one term. */
export function placeLookupUrl(query: string): string {
  return `/api/v1/place-lookup?q=${encodeURIComponent(query.trim())}`;
}

/**
 * What a result reads: its name, then the region and country that tell two of the same name apart.
 * A place with no region in the source reads its country alone; one with neither reads its name.
 */
export function placeLookupLine(place: PlaceLookup): string {
  const where = [place.region, place.country].filter(Boolean).join(", ");
  return where ? `${place.name} · ${where}` : place.name;
}
