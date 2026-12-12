// Where the weather glyphs go and what they draw: pure maths plus the one SVG string, so the
// placement and the feather counts are proved in jsdom while the map itself stays a browser check.
//
// The plan already carries the wind and current it sampled at each leg's start, so nothing here
// fetches: a leg's distance places its glyph along the drawn course, and the values on that leg
// colour it. Shapes come from the vendored chart-render package, the same tables wind-map draws.

import type { PlannedLeg } from "./api";
import type { Waypoint } from "./waypoints";
import { type CurrentTier, currentTier } from "./vendor/chart-render/currentTiers";
import { type BarbFeatures, barbFeatures } from "./vendor/chart-render/windBarb";
import { windSpeedToColor } from "./vendor/chart-render/windColorScale";

/** One degree of latitude is 60 nm; the legs and the course are both measured in nautical miles. */
const NM_PER_DEGREE = 60;

export type WeatherGlyph = {
  index: number;
  latitude: number;
  longitude: number;
  windFromDeg: number;
  windKnots: number;
  currentSetDeg: number;
  currentDriftKnots: number;
  feathers: BarbFeatures;
  current: CurrentTier;
};

/** The length of one course segment, with the longitude scaled by the mean latitude. */
function segmentNm(from: Waypoint, to: Waypoint): number {
  const meanLat = ((from.latitude + to.latitude) / 2) * (Math.PI / 180);
  const east = (to.longitude - from.longitude) * Math.cos(meanLat);
  const north = to.latitude - from.latitude;
  return Math.hypot(east, north) * NM_PER_DEGREE;
}

/** The point `nm` along the course polyline, clamped to its ends. */
export function pointAlong(
  course: Waypoint[],
  nm: number,
): { latitude: number; longitude: number } | null {
  if (course.length === 0) {
    return null;
  }
  if (course.length === 1) {
    return { latitude: course[0].latitude, longitude: course[0].longitude };
  }
  const segments = course.slice(1).map((mark, index) => ({ mark, nm: segmentNm(course[index], mark) }));
  const total = segments.reduce((sum, segment) => sum + segment.nm, 0);
  if (total === 0) {
    return { latitude: course[0].latitude, longitude: course[0].longitude };
  }
  let remaining = Math.min(Math.max(nm, 0), total);
  for (const [index, segment] of segments.entries()) {
    if (remaining <= segment.nm) {
      const from = course[index];
      const share = segment.nm === 0 ? 0 : remaining / segment.nm;
      return {
        latitude: from.latitude + (segment.mark.latitude - from.latitude) * share,
        longitude: from.longitude + (segment.mark.longitude - from.longitude) * share,
      };
    }
    remaining -= segment.nm;
  }
  return { latitude: course[course.length - 1].latitude, longitude: course[course.length - 1].longitude };
}

/**
 * One glyph per planned leg, at the point that leg starts from.
 *
 * A routed plan has more legs than marks, and a leg's own `distance_nm` is what tells the two
 * apart, so the distance before it walks the drawn course rather than the mark count. Values are
 * the plan's own sampled reading: no second request, no interpolated wind.
 */
export function planGlyphs(course: Waypoint[], legs: readonly PlannedLeg[]): WeatherGlyph[] {
  if (course.length < 2 || legs.length === 0) {
    return [];
  }
  const glyphs: WeatherGlyph[] = [];
  let sailed = 0;
  for (const [index, leg] of legs.entries()) {
    const point = pointAlong(course, sailed);
    if (!point) {
      break;
    }
    glyphs.push({
      index,
      latitude: Number(point.latitude.toFixed(5)),
      longitude: Number(point.longitude.toFixed(5)),
      windFromDeg: leg.wind_from_deg,
      windKnots: leg.tws_knots,
      currentSetDeg: leg.current_set_deg,
      currentDriftKnots: leg.current_drift_knots,
      feathers: barbFeatures(leg.tws_knots),
      current: currentTier(leg.current_drift_knots),
    });
    sailed += Math.max(leg.distance_nm, 0);
  }
  return glyphs;
}

/** The feathers, stacked down the staff from its tip, in the speed's colour. */
function featherSvg(feathers: BarbFeatures, colour: string): string {
  if (feathers.calm) {
    return `<circle cx="24" cy="11" r="3.2" fill="none" stroke="${colour}" stroke-width="1.8"/>`;
  }
  const parts: string[] = [];
  let y = 8;
  for (let index = 0; index < feathers.pennants; index += 1) {
    parts.push(`<path d="M24 ${y} L24 ${y + 6} L32 ${y + 3} Z" fill="${colour}"/>`);
    y += 5.5;
  }
  for (let index = 0; index < feathers.fullBarbs; index += 1) {
    parts.push(
      `<path d="M24 ${y} L32 ${y + 2}" stroke="${colour}" stroke-width="2" stroke-linecap="round"/>`,
    );
    y += 4.5;
  }
  if (feathers.halfBarbs > 0) {
    parts.push(
      `<path d="M24 ${y} L28.5 ${y + 1.5}" stroke="${colour}" stroke-width="1.6" stroke-linecap="round"/>`,
    );
  }
  return parts.join("");
}

/** The tier's chevrons, pointing where the water sets, with the package's dark rim underneath. */
function chevronSvg(tier: CurrentTier): string {
  const width = tier.bold ? 3 : 2.2;
  const tops = tier.chevrons === 2 ? [29, 36] : [36];
  const rim = tops
    .map((top) => `<path d="M18 ${top + 6} L24 ${top} L30 ${top + 6}" fill="none" stroke="#0b1220" stroke-width="${width + 2.4}" stroke-linecap="round" stroke-linejoin="round"/>`)
    .join("");
  const fill = tops
    .map((top) => `<path d="M18 ${top + 6} L24 ${top} L30 ${top + 6}" fill="none" stroke="${tier.color}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"/>`)
    .join("");
  return rim + fill;
}

/** One glyph as SVG: the wind barb turns to where the wind comes from, the chevrons to its set. */
export function glyphSvg(glyph: WeatherGlyph): string {
  const [red, green, blue] = windSpeedToColor(glyph.windKnots);
  const colour = `rgb(${red} ${green} ${blue})`;
  return [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">',
    `<g transform="rotate(${Math.round(glyph.windFromDeg)} 24 24)">`,
    `<path d="M24 30 L24 8" stroke="${colour}" stroke-width="1.8" stroke-linecap="round"/>`,
    featherSvg(glyph.feathers, colour),
    "</g>",
    `<g transform="rotate(${Math.round(glyph.currentSetDeg)} 24 36)">`,
    chevronSvg(glyph.current),
    "</g>",
    "</svg>",
  ].join("");
}

/** The marker's element: the SVG and the reading it draws, read out for a pointer or a screen reader. */
export function glyphElement(glyph: WeatherGlyph): HTMLDivElement {
  const element = document.createElement("div");
  element.className = "weather-glyph";
  // A glyph is information over the chart, not another thing to click: marks are still placed
  // through the map's own click handler underneath it.
  element.style.pointerEvents = "none";
  element.innerHTML = glyphSvg(glyph);
  element.setAttribute(
    "aria-label",
    `${glyph.feathers.rounded} kn of wind from ${Math.round(glyph.windFromDeg)}°, ` +
      `${glyph.currentDriftKnots.toFixed(1)} kn of current setting ${Math.round(glyph.currentSetDeg)}°`,
  );
  return element;
}
