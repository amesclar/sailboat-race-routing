// The page's own display choices, kept in the browser rather than on the server: the app has no
// accounts, and a unit is a way of reading a number, not a fact the plan needs.
//
// One choice sets all four numbers — lengths, speeds, distances and depths (SCRUM-708) — so a crew
// that reads a hull in feet reads the speeds and distances beside it in the units that go with it
// and converts nothing by hand. The request body stays in API units (metres, knots, nautical miles)
// whichever is chosen: only the display converts.
//
// The presets are the systems wind-map offers, metric and imperial, plus the nautical reading a
// sailor already gets from the API. Imperial keeps knots and nautical miles on purpose: for a boat,
// feet go with knots, not with the speed on a road sign.

import { DEFAULT_BEARINGS, type Bearings } from "./bearings";
import type { ChartOverlayId } from "./chartSources";
import type { Units } from "./units";
import { DEFAULT_WEATHER_LAYERS, type WeatherLayers } from "./weatherGrid";

export type UnitPreset = "nautical" | "metric" | "imperial";

export const PRESET_UNITS: Record<UnitPreset, Units> = {
  nautical: { length: "m", speed: "kn", distance: "nm", depth: "m" },
  metric: { length: "m", speed: "km/h", distance: "km", depth: "m" },
  imperial: { length: "ft", speed: "kn", distance: "nm", depth: "ft" },
};

/** What the dialog offers, in the order it offers it, and the units each choice sets. */
export const PRESET_LABELS: Record<UnitPreset, string> = {
  nautical: "Nautical — metres, knots, nautical miles",
  metric: "Metric — metres, km/h, kilometres",
  imperial: "Imperial — feet, knots, nautical miles",
};

export type Settings = {
  units: Units;
  /**
   * How a direction reads (SCRUM-874): whole degrees, the nearest compass point, or a barb drawn in
   * the row. It changes the words and the glyph, never the value the plan was computed from.
   */
  bearings: Bearings;
  /**
   * The Plan Results panel width in pixels, set by its drag handle (SCRUM-1350); null opens at the
   * default for the window size. It is clamped when read, so a width from a wider window stays on
   * screen and leaves the chart usable.
   */
  panelWidth: number | null;
  /** The depth and seamark layers drawn over the chart (SCRUM-1457); both start on. */
  overlays: readonly ChartOverlayId[];
  /**
   * The weather grid layers the chart draws (SCRUM-1269): Wind, Current and Waves. All three
   * start on; the choice is kept in the browser.
   */
  weatherLayers: WeatherLayers;
  /**
   * The weather grid model the crew chose in the top bar (SCRUM-1489); null is the planner's own
   * first model (best match). Kept in the browser, and not used while a saved plan is open.
   */
  weatherModel: string | null;
};

/** Today's rendering exactly: metres, knots, nautical miles, metres, and bearings in degrees. */
export const DEFAULT_SETTINGS: Settings = {
  units: PRESET_UNITS.nautical,
  bearings: DEFAULT_BEARINGS,
  panelWidth: null,
  overlays: ["depth", "seamarks"],
  weatherLayers: DEFAULT_WEATHER_LAYERS,
  weatherModel: null,
};

/** One key, so a later setting joins the same object instead of a second key. */
const STORAGE_KEY = "sailboat-race-routing.settings";

/**
 * Bumped when the stored shape changed: v1 was `{ units: "metric" | "imperial" }`, v2 added the
 * four-part units record, v3 added the bearings choice (SCRUM-874), v4 adds the Plan Results
 * panel width (SCRUM-1350), v5 adds the chart's overlays and the Weather glyphs tick (SCRUM-1457),
 * v6 added the weather grid model choice (SCRUM-1489), and v7 replaces the Weather glyphs tick
 * with the Wind, Current and Waves layer ticks (SCRUM-1269). An older record opens at the
 * defaults for the fields it does not carry.
 */
const STORAGE_VERSION = 7;

const PRESETS = Object.keys(PRESET_UNITS) as UnitPreset[];

function sameUnits(left: Units, right: Partial<Units>): boolean {
  return (
    left.length === right.length &&
    left.speed === right.speed &&
    left.distance === right.distance &&
    left.depth === right.depth
  );
}

/** The preset a units record is, or null when it is none of them. */
export function presetOf(units: Units): UnitPreset | null {
  return PRESETS.find((preset) => sameUnits(PRESET_UNITS[preset], units)) ?? null;
}

/**
 * The stored record in today's shape. v1 stored only a hull-length choice: `imperial` meant feet,
 * and opens as the imperial preset — feet and knots — rather than resetting to metres.
 */
/** A stored bearings choice, or degrees when it is missing or one this build does not know. */
function bearingsOf(value: unknown): Bearings {
  return value === "cardinal" || value === "barbs" || value === "degrees"
    ? value
    : DEFAULT_BEARINGS;
}

function panelWidthOf(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) && value > 0
    ? Math.round(value)
    : null;
}

function weatherModelOf(value: unknown): string | null {
  return typeof value === "string" && value !== "" ? value : null;
}

function weatherLayersOf(value: unknown): WeatherLayers {
  if (typeof value !== "object" || value === null) {
    return DEFAULT_WEATHER_LAYERS;
  }
  const candidate = value as Partial<Record<keyof WeatherLayers, unknown>>;
  if (
    typeof candidate.wind !== "boolean" ||
    typeof candidate.current !== "boolean" ||
    typeof candidate.waves !== "boolean"
  ) {
    return DEFAULT_WEATHER_LAYERS;
  }
  return { wind: candidate.wind, current: candidate.current, waves: candidate.waves };
}

function overlaysOf(value: unknown): readonly ChartOverlayId[] {
  if (!Array.isArray(value)) {
    return DEFAULT_SETTINGS.overlays;
  }
  const valid = value.filter(
    (entry): entry is ChartOverlayId => entry === "depth" || entry === "seamarks",
  );
  return valid.length > 0 || value.length === 0 ? valid : DEFAULT_SETTINGS.overlays;
}

function migrate(stored: {
  version?: unknown;
  units?: unknown;
  bearings?: unknown;
  panelWidth?: unknown;
  overlays?: unknown;
  weatherLayers?: unknown;
  weatherModel?: unknown;
}): Settings {
  const panelWidth = panelWidthOf(stored.panelWidth);
  const overlays = overlaysOf(stored.overlays);
  const weatherLayers = weatherLayersOf(stored.weatherLayers);
  const weatherModel = weatherModelOf(stored.weatherModel);
  if (typeof stored.units === "object" && stored.units !== null) {
    const candidate = stored.units as Partial<Units>;
    const preset = PRESETS.find((name) => sameUnits(PRESET_UNITS[name], candidate));
    return preset
      ? { units: PRESET_UNITS[preset], bearings: bearingsOf(stored.bearings), panelWidth, overlays, weatherLayers, weatherModel }
      : { ...DEFAULT_SETTINGS, panelWidth, overlays, weatherLayers, weatherModel };
  }
  if (stored.units === "metric") {
    return { units: PRESET_UNITS.nautical, bearings: DEFAULT_BEARINGS, panelWidth, overlays, weatherLayers, weatherModel };
  }
  if (stored.units === "imperial") {
    return { units: PRESET_UNITS.imperial, bearings: DEFAULT_BEARINGS, panelWidth, overlays, weatherLayers, weatherModel };
  }
  return { ...DEFAULT_SETTINGS, panelWidth, overlays, weatherLayers, weatherModel };
}

/** The stored choice, or the nautical preset when there is none or it cannot be read. */
export function loadSettings(): Settings {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw === null) {
      return DEFAULT_SETTINGS;
    }
    return migrate(
      JSON.parse(raw) as {
        version?: unknown;
        units?: unknown;
        bearings?: unknown;
        panelWidth?: unknown;
        overlays?: unknown;
        weatherLayers?: unknown;
        weatherModel?: unknown;
      },
    );
  } catch {
    // A blocked store (private mode, a quota) is the default, not an error on the page.
    return DEFAULT_SETTINGS;
  }
}

export function saveSettings(settings: Settings): void {
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        version: STORAGE_VERSION,
        units: settings.units,
        bearings: settings.bearings,
        panelWidth: settings.panelWidth,
        overlays: settings.overlays,
        weatherLayers: settings.weatherLayers,
        weatherModel: settings.weatherModel,
      }),
    );
  } catch {
    // The choice still holds for this page; only a reload loses it.
  }
}
