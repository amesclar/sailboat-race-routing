// The page's own display choices, kept in the browser rather than on the server: the app has no
// accounts, and "feet or metres" is a way of reading a number, not a fact the plan needs.
//
// Only hull lengths follow this setting. A distance in the course and the schedule stays in nautical
// miles: a leg measured in feet would be a number no one at the chart table uses.

export type Units = "metric" | "imperial";

export type Settings = { units: Units };

export const DEFAULT_SETTINGS: Settings = { units: "metric" };

/** One key, so a later setting joins the same object instead of a second key. */
const STORAGE_KEY = "sailboat-race-routing.settings";

const METRES_PER_FOOT = 0.3048;

/** The stored choice, or metres when there is none or it cannot be read. */
export function loadSettings(): Settings {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw === null) {
      return DEFAULT_SETTINGS;
    }
    const units = (JSON.parse(raw) as { units?: unknown }).units;
    return units === "imperial" || units === "metric" ? { units } : DEFAULT_SETTINGS;
  } catch {
    // A blocked store (private mode, a quota) is the default, not an error on the page.
    return DEFAULT_SETTINGS;
  }
}

export function saveSettings(settings: Settings): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
  } catch {
    // The choice still holds for this page; only a reload loses it.
  }
}

/** The unit a hull length is read in on the page: `m` or `ft`. */
export function lengthUnit(units: Units): string {
  return units === "imperial" ? "ft" : "m";
}

/** A hull length in metres, in the unit the page is reading. */
export function inUnits(metres: number, units: Units): number {
  return units === "imperial" ? metres / METRES_PER_FOOT : metres;
}

/** A hull length the person typed, in metres for the API. */
export function inMetres(length: number, units: Units): number {
  return units === "imperial" ? length * METRES_PER_FOOT : length;
}

/** One typed hull length moved from one unit to the other, at the two decimals the form shows. */
export function convertLength(value: string, from: Units, to: Units): string {
  if (value.trim() === "") {
    return value;
  }
  const typed = Number(value);
  if (!Number.isFinite(typed)) {
    return value;
  }
  return inUnits(inMetres(typed, from), to).toFixed(2);
}
