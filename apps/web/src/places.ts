// The place library on the client: the closed list of kinds, the alias match that offers a saved
// place for a name the documents print, and the top bar's search over that library (SCRUM-737).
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

/** How long the search waits after a keystroke before it asks: typing a name is not six searches. */
export const PLACE_SEARCH_DEBOUNCE_MS = 250;

/** Below this many letters nothing is asked: one letter matches most of the library. */
export const PLACE_SEARCH_MIN_CHARS = 2;

/** The API's place search, with the words encoded: a name with a slash in it stays one term. */
export function placeSearchUrl(query: string): string {
  return `/api/v1/places?q=${encodeURIComponent(query.trim())}`;
}

/** What a result reads: its name, its handle and the venue it was captured at. */
export function placeLine(place: Place): string {
  return `${place.name} · ${place.code} · ${place.venue}`;
}

/**
 * How exact a search result is, in the words its capture earns: a document-supplied position and a
 * zoomed-out click are different claims, and the list says which one a result is (SCRUM-783).
 */
export function placeSearchPrecision(place: Place): string {
  const source =
    place.method === "document"
      ? "from the document"
      : `from a zoom ${place.zoom ?? "?"} capture`;
  const review = place.needs_review ? " · needs a second look" : "";
  return `${precisionLabel(place)}, ${source}${review}`;
}
