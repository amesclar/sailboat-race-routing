// The chart's weather grid: the request the top bar's model choice drives (SCRUM-1489), and the
// hook SCRUM-1269 mounts with the visible box and the chart hour. One place builds the URL, so the
// model choice, the box and the hour cannot disagree with what is drawn.

import { useEffect, useState } from "react";

import type { ForecastModel } from "./api";
import { request } from "./api";
import { currentTier } from "./vendor/chart-render/currentTiers";
import { waveTier } from "./vendor/chart-render/waveTiers";

/** A box on the chart, in degrees. */
export type GridBox = {
  west: number;
  south: number;
  east: number;
  north: number;
};

/** One weather point as the API returns it; null readings stay null. */
export type GridPoint = {
  latitude: number;
  longitude: number;
  [key: string]: unknown;
};

/** The grid over one box and hour: wind, current and waves, with the API's warnings. */
export type WeatherGrid = {
  hour: string;
  wind: { points: GridPoint[]; [key: string]: unknown };
  current: { points: GridPoint[]; stations: string[]; [key: string]: unknown };
  waves: { points: GridPoint[]; [key: string]: unknown };
  warnings: string[];
  [key: string]: unknown;
};

/**
 * The model the selector shows and the grid asks for: the stored choice while the list holds it,
 * the list's first model (the planner's best match) otherwise.
 */
export function chosenWeatherModel(models: ForecastModel[], stored: string | null): string {
  if (stored !== null && models.some((model) => model.id === stored)) {
    return stored;
  }
  return models[0]?.id ?? "";
}

/** The label the crew reads for a model id; the id itself while the list is not loaded. */
export function weatherModelLabel(models: ForecastModel[], id: string): string {
  return models.find((model) => model.id === id)?.label ?? id;
}

/** The `/api/v1/weather-grid` URL for a box, a whole hour and a model (empty leaves the chain). */
export function weatherGridUrl(
  box: GridBox,
  hour: string,
  model: string,
  boxKind: "chart" | "course" = "chart",
): string {
  const query = new URLSearchParams({
    west: String(box.west),
    south: String(box.south),
    east: String(box.east),
    north: String(box.north),
    hour,
    box: boxKind,
  });
  if (model !== "") {
    query.set("model", model);
  }
  return `/api/v1/weather-grid?${query.toString()}`;
}

/**
 * The grid for a box and hour under the chosen model. A change of model, box or hour asks the API
 * again; a cancelled ask (a newer choice, a closed page) leaves no answer on screen.
 */
export function useWeatherGrid({
  box,
  hour,
  model,
  boxKind = "chart",
}: {
  box: GridBox | null;
  hour: string | null;
  model: string;
  boxKind?: "chart" | "course";
}): { grid: WeatherGrid | null; error: string | null } {
  const key =
    box === null || hour === null ? null : weatherGridUrl(box, hour, model, boxKind);
  const [answer, setAnswer] = useState<{
    key: string;
    grid: WeatherGrid | null;
    error: string | null;
  } | null>(null);
  useEffect(() => {
    if (key === null) {
      return;
    }
    let live = true;
    request<WeatherGrid>(key)
      .then((body) => {
        if (live) {
          setAnswer({ key, grid: body, error: null });
        }
      })
      .catch((reason: unknown) => {
        if (live) {
          setAnswer({
            key,
            grid: null,
            error: reason instanceof Error ? reason.message : String(reason),
          });
        }
      });
    return () => {
      live = false;
    };
  }, [key]);
  // An answer for an older URL (another model, box or hour) is not shown under this one.
  if (key === null || answer === null || answer.key !== key) {
    return { grid: null, error: null };
  }
  return { grid: answer.grid, error: answer.error };
}

type Coordinate = { latitude: number; longitude: number };

/** The three weather layers on the chart, each with its own tick in Settings (SCRUM-1269). */
export type WeatherLayerId = "wind" | "current" | "waves";

/** Which weather layers the chart draws; all three start on (SCRUM-1269). */
export type WeatherLayers = Record<WeatherLayerId, boolean>;

export const DEFAULT_WEATHER_LAYERS: WeatherLayers = { wind: true, current: true, waves: true };

export const WEATHER_LAYER_IDS: readonly WeatherLayerId[] = ["wind", "current", "waves"];

export const WEATHER_LAYER_LABELS: Record<WeatherLayerId, string> = {
  wind: "Wind",
  current: "Current",
  waves: "Waves",
};

/** The active layers as the copied chart line names them, or `none`. */
export function weatherLayersLabel(layers: WeatherLayers): string {
  const on = WEATHER_LAYER_IDS.filter((id) => layers[id]);
  return on.length === 0 ? "none" : on.join(", ");
}

/** The box around a set of points, in degrees; null when the set is empty. */
export function gridBoxOf(points: readonly Coordinate[]): GridBox | null {
  if (points.length === 0) {
    return null;
  }
  const latitudes = points.map((point) => point.latitude);
  const longitudes = points.map((point) => point.longitude);
  let west = Math.min(...longitudes);
  let east = Math.max(...longitudes);
  let south = Math.min(...latitudes);
  let north = Math.max(...latitudes);
  // A box needs an area: one mark or a straight line opens to a small cell around it.
  if (east - west < 1e-4) {
    west -= 0.005;
    east += 0.005;
  }
  if (north - south < 1e-4) {
    south -= 0.005;
    north += 0.005;
  }
  return { west, south, east, north };
}

/**
 * The grid's dimensions for a chart of this size at `spacingPx`, capped at `cap` per axis
 * (SCRUM-1188, SCRUM-1269). The API uses the same rule, so 80 px spacing gives 20 x 20 at most.
 */
export function gridDimensions(
  widthPx: number,
  heightPx: number,
  spacingPx: number = 80,
  cap: number = 20,
): { cols: number; rows: number } {
  return {
    cols: Math.min(cap, Math.max(1, Math.floor(widthPx / spacingPx))),
    rows: Math.min(cap, Math.max(1, Math.floor(heightPx / spacingPx))),
  };
}

/**
 * Checkerboard thinning at the paper chart's native zoom: keep every other point so a coarse
 * view (SCRUM-1188) draws half the grid and stays readable.
 */
export function checkerboard<T extends Coordinate>(points: readonly T[], cols: number): T[] {
  if (cols < 2) {
    return [...points];
  }
  return points.filter((_point, index) => {
    const row = Math.floor(index / cols);
    const col = index % cols;
    return (row + col) % 2 === 0;
  });
}

/**
 * Drop points nearer than `gapPx` to a chart marker, in pixels, so a glyph never covers a mark
 * or a sail chip (SCRUM-1188, SCRUM-1269). `project` converts a point to the chart's pixels.
 */
export function clearOfMarkers<T extends Coordinate>(
  points: readonly T[],
  markers: readonly Coordinate[],
  gapPx: number,
  project: (latitude: number, longitude: number) => [number, number],
): T[] {
  if (markers.length === 0) {
    return [...points];
  }
  const kept = markers.map((marker) => project(marker.latitude, marker.longitude));
  return points.filter((point) => {
    const [x, y] = project(point.latitude, point.longitude);
    return kept.every(([mx, my]) => Math.hypot(x - mx, y - my) >= gapPx);
  });
}

/** The wind glyph image key: speed rounded to whole knots, 0 to 50 (SCRUM-1269). */
export function windImageKey(knots: number): string {
  const bucket = Math.min(50, Math.max(0, Math.round(Number.isFinite(knots) ? knots : 0)));
  return `weather-wind-${bucket}`;
}

/** The wind speed the image key draws, in knots. */
export function windBucketOf(knots: number): number {
  return Math.min(50, Math.max(0, Math.round(Number.isFinite(knots) ? knots : 0)));
}

/** The current chevron image key: one image per drift tier. */
export function currentImageKey(driftKnots: number): string {
  return `weather-current-${currentTier(driftKnots).id}`;
}

/** The wave arrow image key: one image per height tier. */
export function waveImageKey(heightM: number): string {
  return `weather-waves-${waveTier(heightM).id}`;
}

/** The wave arrow rotation: the API serves where waves come from, the arrow points where they go. */
export function waveRotate(directionDeg: number): number {
  return (directionDeg + 180) % 360;
}

/** A GeoJSON feature collection of the grid's points for the layers that are on. */
export function gridFeatures(
  grid: WeatherGrid | null,
  layers: WeatherLayers,
  options: {
    thin?: boolean;
    cols?: number;
    omit?: (point: Coordinate) => boolean;
  } = {},
): {
  type: "FeatureCollection";
  features: {
    type: "Feature";
    properties: { layer: WeatherLayerId; icon: string; rotate: number };
    geometry: { type: "Point"; coordinates: [number, number] };
  }[];
} {
  const features: {
    type: "Feature";
    properties: { layer: WeatherLayerId; icon: string; rotate: number };
    geometry: { type: "Point"; coordinates: [number, number] };
  }[] = [];
  if (grid === null) {
    return { type: "FeatureCollection", features };
  }
  const omit = options.omit;
  const prepare = <T extends Coordinate>(points: readonly T[]): T[] => {
    const visible = omit === undefined ? [...points] : points.filter((point) => !omit(point));
    if (options.thin === true && options.cols !== undefined) {
      return checkerboard(visible, options.cols);
    }
    return visible;
  };
  const add = (
    layer: WeatherLayerId,
    point: Coordinate,
    icon: string,
    rotate: number,
  ) => {
    features.push({
      type: "Feature",
      properties: { layer, icon, rotate },
      geometry: { type: "Point", coordinates: [point.longitude, point.latitude] },
    });
  };
  if (layers.wind) {
    for (const point of prepare(grid.wind.points)) {
      const knots = point.knots;
      const from = point.from_deg;
      if (typeof knots !== "number" || typeof from !== "number") {
        continue;
      }
      add("wind", point, windImageKey(knots), from);
    }
  }
  if (layers.current) {
    for (const point of prepare(grid.current.points)) {
      const drift = point.drift_knots;
      const set = point.set_deg;
      if (typeof drift !== "number" || typeof set !== "number") {
        continue;
      }
      add("current", point, currentImageKey(drift), set);
    }
  }
  if (layers.waves) {
    for (const point of prepare(grid.waves.points)) {
      const height = point.height_m;
      const direction = point.direction_deg;
      if (typeof height !== "number" || typeof direction !== "number") {
        continue;
      }
      add("waves", point, waveImageKey(height), waveRotate(direction));
    }
  }
  return { type: "FeatureCollection", features };
}

