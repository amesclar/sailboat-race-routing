// The top bar's one weather-layer control (SCRUM-709).
//
// The planner's bar mirrors wind-map's: the weather layers are chosen from one control, not from a
// Wind/Currents button pair. Wind-map's own layers are its settings dialog's per-layer toggles; here
// the same three layers are one picker, because a crew looks at one weather layer at a time on the
// chart. The choice is kept in the browser, so a reload shows the overlay that was showing.
//
// The layers are not drawn yet: SCRUM-693 brings the series and SCRUM-697 its glyphs. A control that
// changes nothing says so, in words a screen reader reads as well as a hover title, and this file is
// the one place those words live.

export type WeatherLayerId = "wind" | "current" | "waves";

export type WeatherLayer = {
  id: WeatherLayerId;
  /** The picker's text. */
  label: string;
  /** Said under the picker until the layer is drawn: what is missing, and which ticket brings it. */
  notWired: string;
};

export const WEATHER_LAYERS: readonly WeatherLayer[] = [
  {
    id: "wind",
    label: "Wind",
    notWired:
      "The chart does not draw wind yet: SCRUM-693 brings the series and SCRUM-697 its barbs.",
  },
  {
    id: "current",
    label: "Current",
    notWired:
      "The chart does not draw current yet: SCRUM-693 brings the series and SCRUM-697 its chevrons.",
  },
  {
    id: "waves",
    label: "Waves",
    notWired:
      "The chart does not draw waves yet: SCRUM-693 brings the series and SCRUM-697 its arrows.",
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
