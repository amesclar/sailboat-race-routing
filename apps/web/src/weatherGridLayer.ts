// The weather grid on the chart as one MapLibre GeoJSON symbol layer (SCRUM-1188, SCRUM-1269).
//
// Wind barbs, current chevrons and wave arrows are SVG glyph images from the vendored chart-render
// tables. Each image is registered once with `addImage` and each feature turns its image with
// `icon-rotate`. The layer sits above the base and overlays and below the course line, and it is
// hidden while the print captures the canvas.

import type maplibregl from "maplibre-gl";

import { CURRENT_TIERS, currentTier } from "./vendor/chart-render/currentTiers";
import { WAVE_TIERS, waveTier } from "./vendor/chart-render/waveTiers";
import { barbFeatures } from "./vendor/chart-render/windBarb";
import { windSpeedToColor } from "./vendor/chart-render/windColorScale";
import { chevronSvg, featherSvg } from "./weatherGlyphs";
import {
  gridFeatures,
  type WeatherGrid,
  type WeatherLayerId,
  type WeatherLayers,
  windBucketOf,
  windImageKey,
} from "./weatherGrid";

export const WEATHER_GRID_SOURCE = "weather-grid";
const LAYER_IDS: Record<WeatherLayerId, string> = {
  wind: "weather-grid-wind",
  current: "weather-grid-current",
  waves: "weather-grid-waves",
};
const COURSE_LINE_ID = "course-line";
const GLYPH_SIZE = 0.75;

/** One glyph image the grid needs: its id, its layer and the SVG string. */
export type GridImage = { id: string; layer: WeatherLayerId; svg: string };

function svgDocument(body: string): string {
  // 96 px at pixelRatio 2: a 48 CSS px glyph stays sharp on a Retina screen.
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="96" height="96">' +
    body +
    "</svg>"
  );
}

/** The wind barb for one speed bucket: the same barbs the plan glyphs draw, in the speed colour. */
export function windImageSvg(bucket: number): string {
  const [red, green, blue] = windSpeedToColor(bucket);
  const colour = `rgb(${red} ${green} ${blue})`;
  const feathers = barbFeatures(bucket);
  return svgDocument(
    `<path d="M24 30 L24 8" stroke="${colour}" stroke-width="1.8" stroke-linecap="round"/>` +
      featherSvg(feathers, colour),
  );
}

/** The current chevrons for one drift tier, pointing up before rotation. */
export function currentImageSvg(tierId: string): string {
  const tier = CURRENT_TIERS.find((candidate) => candidate.id === tierId) ?? currentTier(0);
  return svgDocument(chevronSvg(tier));
}

/** The wave arrow for one height tier: wavy lines in the tier colour, pointing up. */
export function waveImageSvg(tierId: string): string {
  const tier = WAVE_TIERS.find((candidate) => candidate.id === tierId) ?? waveTier(0);
  const width = tier.bold ? 3 : 2.2;
  const lines = Array.from({ length: tier.lines }, (_unused, index) => {
    const y = 34 - index * 5;
    return (
      `<path d="M16 ${y} Q20 ${y - 4} 24 ${y} T32 ${y}" fill="none" ` +
      `stroke="${tier.color}" stroke-width="${width}" stroke-linecap="round"/>`
    );
  }).join("");
  const arrow =
    `<path d="M24 10 L31 20 L26 20 L26 22 L22 22 L22 20 L17 20 Z" ` +
    `fill="${tier.color}" stroke="#0b1220" stroke-width="1.2"/>`;
  return svgDocument(arrow + lines);
}

/** The wind images for the speeds a grid holds, one per rounded knot bucket. */
export function windImagesFor(grid: WeatherGrid): GridImage[] {
  const buckets = new Set<number>();
  for (const point of grid.wind.points) {
    if (typeof point.knots === "number") {
      buckets.add(windBucketOf(point.knots));
    }
  }
  return [...buckets].map((bucket) => ({
    id: windImageKey(bucket),
    layer: "wind" as const,
    svg: windImageSvg(bucket),
  }));
}

/** The current and wave images for the tiers a grid holds. */
export function tierImagesFor(grid: WeatherGrid): GridImage[] {
  const current = new Set<string>();
  for (const point of grid.current.points) {
    if (typeof point.drift_knots === "number") {
      current.add(currentTier(point.drift_knots).id);
    }
  }
  const waves = new Set<string>();
  for (const point of grid.waves.points) {
    if (typeof point.height_m === "number") {
      waves.add(waveTier(point.height_m).id);
    }
  }
  return [
    ...[...current].map((id) => ({
      id: `weather-current-${id}`,
      layer: "current" as const,
      svg: currentImageSvg(id),
    })),
    ...[...waves].map((id) => ({
      id: `weather-waves-${id}`,
      layer: "waves" as const,
      svg: waveImageSvg(id),
    })),
  ];
}

function loadSvg(svg: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("the weather glyph image could not be read"));
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  });
}

type GridState = {
  grid: WeatherGrid | null;
  layers: WeatherLayers;
  markers: { latitude: number; longitude: number }[];
};

const pending = new WeakMap<maplibregl.Map, GridState>();
const loaded = new WeakSet<maplibregl.Map>();

function draw(instance: maplibregl.Map, state: GridState): void {
  const { grid, layers } = state;
  const project = (latitude: number, longitude: number): [number, number] => {
    const point = instance.project([longitude, latitude]);
    return [point.x, point.y];
  };
  const omit = (point: { latitude: number; longitude: number }): boolean => {
    if (state.markers.length === 0) {
      return false;
    }
    const [x, y] = project(point.latitude, point.longitude);
    return state.markers.some((marker) => {
      const [mx, my] = project(marker.latitude, marker.longitude);
      return Math.hypot(x - mx, y - my) < 30;
    });
  };
  const data = gridFeatures(grid, layers, { omit });
  const source = instance.getSource(WEATHER_GRID_SOURCE);
  if (source && "setData" in source) {
    (source as maplibregl.GeoJSONSource).setData(data);
  } else {
    instance.addSource(WEATHER_GRID_SOURCE, { type: "geojson", data });
  }
  for (const layer of ["wind", "current", "waves"] as const) {
    const id = LAYER_IDS[layer];
    if (!instance.getLayer(id)) {
      const before = instance.getLayer(COURSE_LINE_ID) ? COURSE_LINE_ID : undefined;
      instance.addLayer(
        {
          id,
          type: "symbol",
          source: WEATHER_GRID_SOURCE,
          filter: ["==", ["get", "layer"], layer],
          layout: {
            "icon-image": ["get", "icon"],
            "icon-rotate": ["get", "rotate"],
            "icon-rotation-alignment": "map",
            "icon-allow-overlap": true,
            "icon-ignore-placement": true,
            "icon-size": GLYPH_SIZE,
          },
        },
        before,
      );
    }
    instance.setLayoutProperty(id, "visibility", layers[layer] ? "visible" : "none");
  }
}

/**
 * Register the glyph images once and paint the grid. A later call updates the source and the
 * visibility; the image set only grows, so a new bucket or tier is added to what is registered.
 */
export function drawWeatherGrid(
  instance: maplibregl.Map,
  grid: WeatherGrid | null,
  layers: WeatherLayers,
  markers: readonly { latitude: number; longitude: number }[] = [],
): void {
  pending.set(instance, { grid, layers, markers: [...markers] });
  const images = grid === null ? [] : [...windImagesFor(grid), ...tierImagesFor(grid)];
  const missing = images.filter((image) => !instance.hasImage(image.id));
  if (loaded.has(instance) && missing.length === 0) {
    draw(instance, pending.get(instance)!);
    return;
  }
  void Promise.all(
    missing.map((image) =>
      loadSvg(image.svg).then((loadedImage) => {
        if (!instance.hasImage(image.id)) {
          instance.addImage(image.id, loadedImage, { pixelRatio: 2 });
        }
      }),
    ),
  )
    .catch(() => undefined)
    .then(() => {
      loaded.add(instance);
      const latest = pending.get(instance);
      if (latest) {
        draw(instance, latest);
      }
    });
}

/** Hide the grid layers for the print capture (SCRUM-1188 section 6). */
export function hideWeatherGrid(instance: maplibregl.Map): void {
  for (const id of Object.values(LAYER_IDS)) {
    if (instance.getLayer(id)) {
      instance.setLayoutProperty(id, "visibility", "none");
    }
  }
}

/** Put the grid layers back after the capture, as their Settings ticks say. */
export function restoreWeatherGrid(instance: maplibregl.Map): void {
  const state = pending.get(instance);
  const layers = state?.layers ?? { wind: true, current: true, waves: true };
  for (const layer of ["wind", "current", "waves"] as const) {
    const id = LAYER_IDS[layer];
    if (instance.getLayer(id)) {
      instance.setLayoutProperty(id, "visibility", layers[layer] ? "visible" : "none");
    }
  }
}
