// The chart's zoom and compass, as state a test can read (SCRUM-735). MapLibre owns the camera and
// jsdom never gets a map, so the numbers behind the buttons are decided here and the component only
// draws them: which end of the range each button has reached, the whole level shown between them,
// and whether the chart has been turned far enough for a compass to have something to reset.

/** MapLibre's own defaults, used until the map reports the range it was built with. */
export const MIN_ZOOM = 0;
export const MAX_ZOOM = 22;

/** A tenth of a level is not a step, and a hundredth of a degree is not a turn. */
const EPSILON = 0.001;

export interface MapCamera {
  zoom: number;
  minZoom?: number;
  maxZoom?: number;
  /** The camera's bearing in degrees: 0 is north-up, 90 is east-up. */
  bearing?: number;
  /** The camera's pitch in degrees: 0 is straight down. */
  pitch?: number;
}

export interface MapControlState {
  /** The whole level shown between the buttons, as wind-map prints it. */
  zoom: number;
  canZoomIn: boolean;
  canZoomOut: boolean;
  /** The needle's heading, wrapped into 0–360 for the icon. */
  bearing: number;
  /** True when a compass is worth showing: the chart is not north-up and flat. */
  rotated: boolean;
}

/** A bearing of 360 is north, not a turn: the compass goes away again. */
function turned(bearing: number): boolean {
  return Math.abs(bearing % 360) > EPSILON;
}

/**
 * A flight to a focused point (SCRUM-986): the centre moves and the level the crew set stays. The
 * app used to close in to 12 whenever the view was wider, so accepting a location, or picking a
 * place from the search, threw away the scale the crew was reading the chart at.
 */
export function flightTo({
  latitude,
  longitude,
  zoom,
}: {
  latitude: number;
  longitude: number;
  zoom: number;
}): { center: [number, number]; zoom: number } {
  return { center: [longitude, latitude], zoom };
}

export function mapControlState({
  zoom,
  minZoom = MIN_ZOOM,
  maxZoom = MAX_ZOOM,
  bearing = 0,
  pitch = 0,
}: MapCamera): MapControlState {
  return {
    zoom: Math.round(zoom),
    canZoomIn: zoom < maxZoom - EPSILON,
    canZoomOut: zoom > minZoom + EPSILON,
    bearing: ((bearing % 360) + 360) % 360,
    rotated: turned(bearing) || Math.abs(pitch) > EPSILON,
  };
}
