// The top bar's one weather-layer control (SCRUM-709).
//
// The planner's bar mirrors wind-map's: the weather layers are chosen from one control, not from a
// Wind/Currents button pair. Wind-map's own layers are its settings dialog's per-layer toggles; here
// the same three layers are one picker, because a crew looks at one weather layer at a time on the
// chart. The choice is kept in the browser, so a reload shows the overlay that was showing.
//
// The chart already draws a plan's wind barbs and current chevrons together in one glyph, and the
// waves are only read, so this picker changes nothing on the chart yet. A control that changes
// nothing says so, in words a screen reader reads as well as a hover title, and this file is the one
// place those words live. No sentence here names a ticket key: a key reads as a promise about work
// that may already have landed (SCRUM-740).

export type WeatherLayerId = "wind" | "current" | "waves";

export type WeatherLayer = {
  id: WeatherLayerId;
  /** The picker's text. */
  label: string;
  /** Said under the picker: what the chart draws already, and that this picker does not change it. */
  notWired: string;
};

export const WEATHER_LAYERS: readonly WeatherLayer[] = [
  {
    id: "wind",
    label: "Wind",
    notWired: "Wind is drawn as barbs on the plan's legs, and this picker does not change it yet.",
  },
  {
    id: "current",
    label: "Current",
    notWired:
      "Current is drawn as chevrons on the plan's legs, and this picker does not change it yet.",
  },
  {
    id: "waves",
    label: "Waves",
    notWired:
      "Waves are read in the readout and not drawn on the chart, and this picker does not change that.",
  },
];

/** The key the choice is kept under. It names the app as well as the choice, like `settings.ts`. */
export const WEATHER_LAYER_KEY = "sailboat-race-routing.weather-overlay";

/** What the bar opens with: wind, the layer a crew asks about first. */
export const DEFAULT_WEATHER_LAYER: WeatherLayerId = "wind";

function isLayer(value: string | null): value is WeatherLayerId {
  return WEATHER_LAYERS.some((layer) => layer.id === value);
}

/** The layer this browser last chose, or wind when nothing was chosen or the store cannot be read. */
export function loadWeatherLayer(): WeatherLayerId {
  try {
    const held = window.localStorage.getItem(WEATHER_LAYER_KEY);
    return isLayer(held) ? held : DEFAULT_WEATHER_LAYER;
  } catch {
    return DEFAULT_WEATHER_LAYER;
  }
}

/** Keep the choice across a reload. A browser that refuses the store keeps the choice for this page. */
export function saveWeatherLayer(id: WeatherLayerId): void {
  try {
    window.localStorage.setItem(WEATHER_LAYER_KEY, id);
  } catch {
    // Private mode or a full store: the choice still holds until the page is reloaded.
  }
}

/** One layer's entry: its label and the reason it is not drawn yet. */
export function weatherLayerOf(id: WeatherLayerId): WeatherLayer {
  return WEATHER_LAYERS.find((layer) => layer.id === id) ?? WEATHER_LAYERS[0];
}
