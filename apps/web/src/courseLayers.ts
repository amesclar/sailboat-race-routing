// The sources and layers the course map draws: the course line, the boat's ribbon, the route
// check's painted stretches and the chart overlays (SCRUM-992). Every function takes the map and
// the data, so the component keeps only the events.

import type maplibregl from "maplibre-gl";

import type { PlannedLeg } from "./api";
import { type ChartOverlayId, overlayRow, rasterSourceFor } from "./chartSources";
import {
  LEG_STATES,
  LEG_STATE_STYLE,
  legPaths,
  legStateFeatures,
} from "./planStates";
import { roundingArcs } from "./roundingArcs";
import type { Boat } from "./timeline";
import { FINDING_STYLE, type ValidationFinding, segmentsByLevel } from "./validation";
import type { Position, Waypoint } from "./waypoints";

export const LINE_SOURCE = "course";
export const RIBBON_SOURCE = "boat-ribbon";
const ROUNDING_SOURCE = "rounding-arcs";
const SAMPLES_SOURCE = "boat-ribbon-samples";
// The route check's own layers, above the course line (SCRUM-659).
const BLOCKED_SOURCE = "validation-blocked";
const WARNING_SOURCE = "validation-warning";

/** The two-point segments a paint colour covers, as the one FeatureCollection a source takes. */
function segmentsFeature(
  segments: ReadonlyArray<ReadonlyArray<{ latitude: number; longitude: number }>>,
) {
  return {
    type: "FeatureCollection" as const,
    features: segments.map((segment) => ({
      type: "Feature" as const,
      properties: {},
      geometry: {
        type: "LineString" as const,
        coordinates: segment.map((point) => [point.longitude, point.latitude]),
      },
    })),
  };
}

/**
 * The route line where the check found something: red over the blocked stretches, amber over the
 * warned ones, so the line itself says what the list says (SCRUM-659). `setStyle` drops sources and
 * layers, so this also runs on every `style.load`.
 */
export function drawFindings(
  instance: maplibregl.Map,
  positions: Waypoint[],
  findings: readonly ValidationFinding[],
) {
  const { blocking, warning } = segmentsByLevel(positions, findings);
  const painted = [
    { source: BLOCKED_SOURCE, segments: blocking, colour: FINDING_STYLE.blocking.line },
    { source: WARNING_SOURCE, segments: warning, colour: FINDING_STYLE.warning.line },
  ];
  for (const part of painted) {
    const data = segmentsFeature(part.segments);
    const drawn = instance.getSource(part.source);
    if (drawn && "setData" in drawn) {
      (drawn as maplibregl.GeoJSONSource).setData(data);
      continue;
    }
    instance.addSource(part.source, { type: "geojson", data });
    instance.addLayer({
      id: `${part.source}-line`,
      type: "line",
      source: part.source,
      layout: { "line-cap": "round" },
      paint: { "line-color": part.colour, "line-width": 5, "line-opacity": 0.85 },
    });
  }
}

export function lineFeature(track: readonly Position[]) {
  return {
    type: "Feature" as const,
    properties: {},
    geometry: {
      type: "LineString" as const,
      coordinates: track.map((point) => [point.longitude, point.latitude]),
    },
  };
}

/**
 * The last few readings behind the boat, as a faint line, with a dot at each sample it passes
 * (SCRUM-843). It is drawn from the plan alone, so scrubbing redraws it without asking for data.
 * `setStyle` drops sources and layers, so this also runs on every `style.load`.
 */
export function drawRibbon(
  instance: maplibregl.Map,
  trail: readonly Position[],
  samples: readonly Position[],
) {
  const line = {
    type: "Feature" as const,
    properties: {},
    geometry: {
      type: "LineString" as const,
      coordinates: trail.map((point) => [point.longitude, point.latitude]),
    },
  };
  const dots = {
    type: "FeatureCollection" as const,
    features: samples.map((point) => ({
      type: "Feature" as const,
      properties: {},
      geometry: { type: "Point" as const, coordinates: [point.longitude, point.latitude] },
    })),
  };
  const drawn = instance.getSource(RIBBON_SOURCE);
  if (drawn && "setData" in drawn) {
    (drawn as maplibregl.GeoJSONSource).setData(line);
    const dotsDrawn = instance.getSource(SAMPLES_SOURCE);
    if (dotsDrawn && "setData" in dotsDrawn) {
      (dotsDrawn as maplibregl.GeoJSONSource).setData(dots);
    }
    return;
  }
  instance.addSource(RIBBON_SOURCE, { type: "geojson", data: line });
  instance.addLayer({
    id: "boat-ribbon-line",
    type: "line",
    source: RIBBON_SOURCE,
    paint: {
      "line-color": "#f4a259",
      "line-width": 2,
      "line-opacity": 0.35,
      "line-dasharray": [1.5, 1.5],
    },
  });
  instance.addSource(SAMPLES_SOURCE, { type: "geojson", data: dots });
  instance.addLayer({
    id: "boat-ribbon-samples",
    type: "circle",
    source: SAMPLES_SOURCE,
    paint: {
      "circle-radius": 3,
      "circle-color": "#f4a259",
      "circle-opacity": 0.35,
      "circle-stroke-color": "#0b1220",
      "circle-stroke-opacity": 0.2,
      "circle-stroke-width": 1,
    },
  });
}

/** The line the ribbon draws: the sampled readings and, when there is one, the boat's own point. */
export function trailOf(boat: Boat | null, ribbon: readonly Position[]): Position[] {
  return boat === null
    ? [...ribbon]
    : [...ribbon, { latitude: boat.latitude, longitude: boat.longitude }];
}

/** The layers the track line sits below: the plan states and the route check's findings. */
const TRACK_UNDER = [
  `${BLOCKED_SOURCE}-line`,
  `${WARNING_SOURCE}-line`,
  ...LEG_STATES.map((state) => `plan-legs-${state}`),
];

/**
 * The plan's track, above whatever the chart style put there (SCRUM-1423). There is no line
 * between the course marks: a track with fewer than two points draws nothing. `setStyle` drops every
 * source and layer, so this runs again on each `style.load` and returns early when already drawn.
 * A plan that arrives after the chart loaded adds the source and layer here (SCRUM-1465).
 */
export function drawCourse(
  instance: maplibregl.Map,
  track: readonly Position[],
  ready: boolean = instance.isStyleLoaded() === true,
) {
  if (track.length < 2 || instance.getSource(LINE_SOURCE) || !ready) {
    return;
  }
  instance.addSource(LINE_SOURCE, { type: "geojson", data: lineFeature(track) });
  instance.addLayer(
    {
      id: "course-line",
      type: "line",
      source: LINE_SOURCE,
      paint: { "line-color": "#f4a259", "line-width": 2 },
    },
    TRACK_UNDER.find((id) => instance.getLayer(id)),
  );
}

/**
 * The plan's legs by state (SCRUM-1107): solid for planned, short dashes for a gap, long dashes for
 * the estimates after one. One source and one layer per state, so a style change can drop and
 * redraw them without touching the course line. The layers sit under the route check's findings.
 */
export function drawLegStates(
  instance: maplibregl.Map,
  course: readonly Waypoint[],
  legs: readonly PlannedLeg[],
  ready: boolean = instance.isStyleLoaded() === true,
) {
  // A map whose style is still loading cannot take a source, and MapLibre throws from `addSource`
  // when it is asked to (SCRUM-1115). The page calls this as the map is built, so the throw landed
  // in an effect and React took the whole page down. Nothing is lost by returning: the `style.load`
  // handler draws the legs the page holds once the chart is ready. The page passes `ready` once the
  // style has loaded, because a chart whose tiles still stream reports `isStyleLoaded()` false
  // (SCRUM-1465).
  if (!ready) {
    return;
  }
  // No chord between the marks (SCRUM-1423): a leg draws only its routed track. A leg without
  // routed points has no line of its own on the chart.
  const routedLegs = legs.filter((leg) => (leg.points ?? []).length >= 2);
  const features = legStateFeatures(legPaths(course, routedLegs));
  for (const state of LEG_STATES) {
    const style = LEG_STATE_STYLE[state];
    const id = `plan-legs-${state}`;
    const data = { type: "FeatureCollection" as const, features: features[state] };
    const drawn = instance.getSource(id);
    if (drawn && "setData" in drawn) {
      (drawn as maplibregl.GeoJSONSource).setData(data);
      continue;
    }
    instance.addSource(id, { type: "geojson", data });
    // The findings are drawn above the course; a plan's line belongs below them, so a blocking
    // stretch is never covered by the state it is checked against.
    const under = instance.getLayer(`${WARNING_SOURCE}-line`) ? `${WARNING_SOURCE}-line` : undefined;
    instance.addLayer(
      {
        id,
        type: "line",
        source: id,
        layout: { "line-cap": "butt" },
        paint: {
          "line-color": style.colour,
          "line-width": style.width,
          ...(style.dash === null ? {} : { "line-dasharray": style.dash }),
        },
      },
      under,
    );
  }
}

/** The course line and its findings, redrawn when the page's marks, track or findings change. */
/** One planned leg's routed points, as the API returns them. */
export type RoutedLeg = {
  points?: readonly { latitude: number; longitude: number }[] | null;
};

/**
 * The track the chart draws (SCRUM-1480): the plan's routed points when it has them, which run
 * through every tack and gybe; otherwise the course point to point from mark to mark, so a course
 * with no route drawn still shows its track.
 */
export function trackOfCourse(
  course: readonly { latitude: number; longitude: number }[],
  legs: readonly RoutedLeg[],
): { latitude: number; longitude: number }[] {
  const routed = legs.flatMap((leg) =>
    (leg.points ?? []).map((point) => ({
      latitude: point.latitude,
      longitude: point.longitude,
    })),
  );
  if (routed.length >= 2) {
    return routed;
  }
  return course.map((mark) => ({ latitude: mark.latitude, longitude: mark.longitude }));
}

export function updateCourseLine(
  instance: maplibregl.Map,
  course: Waypoint[],
  track: readonly Position[],
  findings: readonly ValidationFinding[],
  ready: boolean = instance.isStyleLoaded() === true,
) {
  const source = instance.getSource(LINE_SOURCE);
  if (source && "setData" in source) {
    const data =
      track.length >= 2
        ? lineFeature(track)
        : { type: "FeatureCollection" as const, features: [] };
    (source as maplibregl.GeoJSONSource).setData(data);
  } else {
    // A plan that arrives after the chart loaded has no track source yet (SCRUM-1465).
    drawCourse(instance, track, ready);
  }
  // Before the first style load there is no source yet; the `style.load` handler draws findings
  // directly. Once loaded, findings are redrawn even when there is no track line at all.
  if (ready) {
    drawFindings(instance, course, findings);
    drawRoundingArcs(instance, course, track, ready);
  }
}

/**
 * The rounding arcs around rounded marks (SCRUM-1485): one line per rounded mark in its side
 * colour, drawn above the track so the bulge shows, below the DOM markers so the mark symbol stays
 * above the track. The minimum on-screen size is a symbol; a larger real rounding follows the
 * track. `setStyle` drops the source, so this also runs on every `style.load`, and on zoom so the
 * pixel size stays the same.
 */
export function drawRoundingArcs(
  instance: maplibregl.Map,
  course: readonly Waypoint[],
  track: readonly Position[],
  ready: boolean = instance.isStyleLoaded() === true,
) {
  if (!ready || typeof instance.project !== "function" || typeof instance.unproject !== "function") {
    return;
  }
  const arcs = roundingArcs(
    course,
    track,
    (longitude, latitude) => {
      const point = instance.project([longitude, latitude]);
      return { x: point.x, y: point.y };
    },
    (x, y) => {
      const point = instance.unproject([x, y]);
      return { longitude: point.lng, latitude: point.lat };
    },
  );
  const data = {
    type: "FeatureCollection" as const,
    features: arcs.map((arc) => ({
      type: "Feature" as const,
      properties: { colour: arc.colour },
      geometry: { type: "LineString" as const, coordinates: arc.coordinates },
    })),
  };
  const drawn = instance.getSource(ROUNDING_SOURCE);
  if (drawn && "setData" in drawn) {
    (drawn as maplibregl.GeoJSONSource).setData(data);
    return;
  }
  instance.addSource(ROUNDING_SOURCE, { type: "geojson", data });
  // Above the track and the leg states, below the findings so a checked stretch is not hidden.
  const before = instance.getLayer(`${WARNING_SOURCE}-line`)
    ? `${WARNING_SOURCE}-line`
    : undefined;
  instance.addLayer(
    {
      id: "rounding-arcs-line",
      type: "line",
      source: ROUNDING_SOURCE,
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": ["get", "colour"], "line-width": 2.5 },
    },
    before,
  );
}

/**
 * The overlays, above the base and below the course. A vector base is somebody else's style, so it
 * cannot carry them in its sources: they are added here, and the ones a raster base already built
 * into the style are left alone.
 */
export function drawOverlays(instance: maplibregl.Map, overlays: readonly ChartOverlayId[]) {
  for (const overlay of overlays) {
    if (instance.getSource(overlay)) {
      continue;
    }
    const row = overlayRow(overlay);
    instance.addSource(overlay, rasterSourceFor(row.source));
    instance.addLayer({
      id: overlay,
      type: "raster",
      source: overlay,
      paint: row.source.opacity === undefined ? {} : { "raster-opacity": row.source.opacity },
    });
  }
}
