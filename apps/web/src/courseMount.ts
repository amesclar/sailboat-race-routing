// Building and wiring the MapLibre instance: the style, the controls, the printed picture's capture
// and every listener the page needs (SCRUM-992). A plain function, called once from one effect, so
// the component keeps only the state the events report to.

import maplibregl from "maplibre-gl";
import type { StyleSpecification } from "maplibre-gl";
import type { MutableRefObject } from "react";

import type { PlannedLeg } from "./api";
import {
  type ChartBaseId,
  type ChartOverlayId,
  chartStyle,
  isOverlaySource,
  overlayFailures,
} from "./chartSources";
import {
  drawCourse,
  drawFindings,
  drawLegStates,
  drawOverlays,
  drawRibbon,
  drawRoundingArcs,
  trailOf,
} from "./courseLayers";
import { mapControlState } from "./mapCamera";
import { cameraOf, nameMap, trace } from "./mapTrace";
import { START_CENTRE, courseFitter, type CourseFitter, isMarkClick } from "./mapView";
import { markSymbol } from "./markSymbol";
import { type CaptureChart, type SailChange, marksOffSheet } from "./printing";
import type { Boat } from "./timeline";
import type { ValidationFinding } from "./validation";
import { labels, type Position, type Waypoint } from "./waypoints";
import { glyphSvg, type WeatherGlyph } from "./weatherGlyphs";
import type { GridBox, WeatherGrid, WeatherLayers } from "./weatherGrid";
import { drawWeatherGrid, hideWeatherGrid, restoreWeatherGrid } from "./weatherGridLayer";

type MapView = ReturnType<typeof mapControlState>;

/**
 * The chart sits in a layer whose size follows the drawers, the panels and the window, and MapLibre
 * only listens to the last of those on its own (SCRUM-814).
 */
export function watchChartResize(element: HTMLDivElement, instance: maplibregl.Map): () => void {
  if (typeof ResizeObserver === "undefined") {
    return () => undefined;
  }
  const observer = new ResizeObserver(() => {
    instance.resize();
    trace("resize", { size: [element.clientWidth, element.clientHeight] });
  });
  observer.observe(element);
  return () => observer.disconnect();
}

/**
 * Ask for a Google session when that row is chosen, and only then: a deployment with no key answers
 * 503 and the row is already disabled, so nothing is requested for a chart nobody chose (SCRUM-822).
 */
export function requestGoogleTile(
  chart: ChartBaseId,
  googleTile: string | null,
  setGoogleTile: (url: string) => void,
): () => void {
  if (chart !== "google_satellite" || googleTile !== null) {
    return () => undefined;
  }
  let live = true;
  fetch("/api/v1/map/google-session")
    .then((response) => (response.ok ? response.json() : null))
    .then((body: { tile_url?: string } | null) => {
      if (live && body && typeof body.tile_url === "string") {
        setGoogleTile(body.tile_url);
      }
    })
    .catch(() => undefined);
  return () => {
    live = false;
  };
}

export function mountCourseMap({
  container,
  chart,
  overlays,
  googleTile,
  course,
  captureRef,
  add,
  edit,
  pick,
  placing,
  movingIndex,
  markerClickAt,
  drawn,
  trackNow,
  overlayIds,
  glyphsNow,
  sailsNow,
  weatherGridNow,
  weatherLayersNow,
  boundsAt,
  legsNow,
  findingsNow,
  boatNow,
  ribbonNow,
  centreAt,
  offViewAt,
  reportOff,
  setView,
  setMoving,
  setTilesDrawn,
  setTilesFailed,
  onOverlayFailed,
  hasDrawn,
  framed,
  applied,
  fitter,
  map,
}: {
  container: HTMLDivElement;
  chart: ChartBaseId;
  overlays: readonly ChartOverlayId[];
  googleTile: string | null;
  course: Waypoint[];
  captureRef?: MutableRefObject<CaptureChart | null>;
  add: MutableRefObject<(latitude: number, longitude: number) => void>;
  edit: MutableRefObject<(index: number, change: Partial<Waypoint>) => void>;
  pick: MutableRefObject<((latitude: number, longitude: number) => void) | undefined>;
  placing: MutableRefObject<boolean>;
  movingIndex: MutableRefObject<number | null>;
  markerClickAt: MutableRefObject<number>;
  drawn: MutableRefObject<Waypoint[]>;
  trackNow: MutableRefObject<readonly Position[]>;
  overlayIds: MutableRefObject<readonly ChartOverlayId[]>;
  glyphsNow: MutableRefObject<WeatherGlyph[]>;
  sailsNow: MutableRefObject<readonly SailChange[]>;
  /** The weather grid and its layer ticks (SCRUM-1269). */
  weatherGridNow: MutableRefObject<WeatherGrid | null>;
  weatherLayersNow: MutableRefObject<WeatherLayers>;
  /** Where the settled chart box is reported, so the page can fetch its grid (SCRUM-1269). */
  boundsAt: MutableRefObject<((box: GridBox) => void) | undefined>;
  /** The plan's legs, whose three states the chart draws (SCRUM-1107). */
  legsNow: MutableRefObject<readonly PlannedLeg[]>;
  findingsNow: MutableRefObject<readonly ValidationFinding[]>;
  boatNow: MutableRefObject<Boat | null>;
  ribbonNow: MutableRefObject<readonly Position[]>;
  centreAt: MutableRefObject<
    ((latitude: number, longitude: number, zoom: number) => void) | undefined
  >;
  /** Where the count of marks off the chart goes (SCRUM-1332). */
  offViewAt: MutableRefObject<((off: number, total: number) => void) | undefined>;
  /** Set to a function that recounts the marks off the chart, cleared after (SCRUM-1332). */
  reportOff: MutableRefObject<(() => void) | null>;
  setView: (view: MapView) => void;
  setMoving: (index: number | null) => void;
  setTilesDrawn: (drawn: boolean) => void;
  setTilesFailed: (failed: boolean) => void;
  /** Called once when an overlay's tiles fail again and again (SCRUM-1393). */
  onOverlayFailed?: (overlay: ChartOverlayId) => void;
  hasDrawn: MutableRefObject<boolean>;
  framed: MutableRefObject<boolean>;
  applied: MutableRefObject<string | null>;
  fitter: MutableRefObject<CourseFitter | null>;
  map: MutableRefObject<maplibregl.Map | null>;
}): () => void {
  const centre: [number, number] = course[0]
    ? [course[0].longitude, course[0].latitude]
    : START_CENTRE;
  const instance = new maplibregl.Map({
    container,
    style: chartStyle(chart, overlays, googleTile ?? undefined) as StyleSpecification | string,
    center: centre,
    zoom: 11,
    attributionControl: false,
    // The canvas keeps its last frame so the print can read it (SCRUM-830). Without it a capture
    // can come back as an empty image depending on when the browser clears the drawing buffer.
    canvasContextAttributes: { preserveDrawingBuffer: true },
  });
  map.current = instance;
  // `idle` is the map saying it has no work left, which on a cold load means the tiles are in —
  // unless a request failed first, in which case the water is blank and the notice stays.
  const failures = overlayFailures();
  instance.on("error", (event) => {
    // A failed overlay tile is the overlay's problem, not the base chart's (SCRUM-1392).
    const sourceId = (event as { sourceId?: string }).sourceId;
    if (!isOverlaySource(sourceId)) {
      setTilesFailed(true);
      return;
    }
    // A service that keeps answering 503 is named after its third failed tile (SCRUM-1393).
    const failed = failures.fail(sourceId);
    if (failed !== null) {
      onOverlayFailed?.(failed);
    }
  });
  instance.once("idle", () => setTilesDrawn(true));
  // `?debug-map=1` names the map and keeps a short log of every fit decision (SCRUM-815).
  trace("mount", {
    centre,
    chart,
    overlays,
    size: [container.clientWidth, container.clientHeight],
  });
  nameMap(instance);
  // The controls follow the camera (SCRUM-735): a wheel, a pinch, a right-drag or the compass's own
  // reset all report here, so the level and the two ends are never guessed from React state.
  const syncControls = () =>
    setView(
      mapControlState({
        zoom: instance.getZoom(),
        minZoom: instance.getMinZoom(),
        maxZoom: instance.getMaxZoom(),
        bearing: instance.getBearing(),
        pitch: instance.getPitch(),
      }),
    );
  syncControls();
  instance.on("zoom", () => {
    syncControls();
    // The rounding arc keeps its minimum on-screen size at every zoom (SCRUM-1485).
    drawRoundingArcs(instance, drawn.current, trackNow.current);
  });
  instance.on("rotate", syncControls);
  instance.on("pitch", syncControls);
  // The marks the camera has left off the chart (SCRUM-1332): the print warning beside the print
  // button counts them with the same projection the capture uses, but takes no picture.
  const reportOffView = () => {
    const canvas = instance.getCanvas();
    const width = canvas.clientWidth || canvas.width;
    const height = canvas.clientHeight || canvas.height;
    if (width === 0 || height === 0) {
      return;
    }
    const marks = drawn.current.map((waypoint) => {
      const point = instance.project([waypoint.longitude, waypoint.latitude]);
      return { x: point.x / width, y: point.y / height };
    });
    offViewAt.current?.(marksOffSheet(marks), marks.length);
  };
  reportOff.current = reportOffView;
  // The printed plan's picture: the canvas, plus what the canvas does not hold. The marks and the
  // weather glyphs are DOM markers over the map, so each is projected to the picture's own
  // fraction of its width and height and drawn over the image by the print (SCRUM-830).
  if (captureRef) {
    captureRef.current = () => {
      const canvas = instance.getCanvas();
      const width = canvas.clientWidth || canvas.width;
      const height = canvas.clientHeight || canvas.height;
      if (width === 0 || height === 0) {
        return null;
      }
      const place = (longitude: number, latitude: number) => {
        const point = instance.project([longitude, latitude]);
        return { x: point.x / width, y: point.y / height };
      };
      const marked = drawn.current;
      const markedFrames = labels(marked.length);
      // The grid is a canvas layer, so it is hidden for the capture and put back after (SCRUM-1188).
      hideWeatherGrid(instance);
      const image = canvas.toDataURL("image/png");
      restoreWeatherGrid(instance);
      return {
        image,
        width,
        height,
        marks: marked.map((waypoint, index) => {
          const symbol = markSymbol(waypoint);
          return {
            ...place(waypoint.longitude, waypoint.latitude),
            frame: markedFrames[index],
            name: waypoint.name,
            shape: symbol.shape,
            tone: symbol.tone,
            side: symbol.side,
          };
        }),
        glyphs: glyphsNow.current.map((glyph) => ({
          ...place(glyph.longitude, glyph.latitude),
          svg: glyphSvg(glyph),
        })),
        sails: sailsNow.current.map((change) => ({
          ...place(change.longitude, change.latitude),
          sail: change.sail,
          waypoint: change.waypoint,
        })),
      };
    };
  }
  // The chart's credit is drawn in the page, not in MapLibre's own control, so it is readable at
  // every size and the copy carries the same sentence as the bar (SCRUM-698).
  applied.current = `${chart}|${overlays.join(",")}`;
  // The fit waits for a chart that can take the move, so the adapter is made once with the map.
  // Readiness is the style load handled below rather than `isStyleLoaded()`, which stays false
  // while an external chart's tiles stream in and so held the fit indefinitely (SCRUM-789).
  fitter.current = courseFitter({
    isReady: () => hasDrawn.current,
    fitBounds: (bounds, options) => {
      const before = cameraOf(instance);
      instance.fitBounds(bounds, options);
      // The camera on either side of the move: a fit that is asked for and moves nothing shows
      // here as a camera that did not change (SCRUM-815).
      trace("fit:apply", { bounds, options, before, after: cameraOf(instance) });
    },
    whenReady: (listener) => {
      trace("fit:wait", { drawn: hasDrawn.current });
      instance.once("style.load", listener);
    },
  });

  instance.on("style.load", () => {
    hasDrawn.current = true;
    // A new style is a fresh set of overlay requests: an overlay that answers again is not named.
    failures.reset();
    trace("style.load", { framed: framed.current, marks: drawn.current.length });
    drawOverlays(instance, overlayIds.current);
    drawCourse(instance, trackNow.current);
    drawLegStates(instance, drawn.current, legsNow.current);
    drawFindings(instance, drawn.current, findingsNow.current);
    drawRoundingArcs(instance, drawn.current, trackNow.current, true);
    drawRibbon(instance, trailOf(boatNow.current, ribbonNow.current), ribbonNow.current);
    drawWeatherGrid(
      instance,
      weatherGridNow.current,
      weatherLayersNow.current,
      drawn.current,
    );
    // A course the page already holds is the reason the chart exists — a reload, or a stored
    // course the crew just chose — so it is framed once, as soon as the style can take the move
    // (SCRUM-789). Later imports ask for their own fit, and a chart change does not re-frame a
    // view the crew has since adjusted.
    if (!framed.current) {
      framed.current = true;
      fitter.current?.fit(drawn.current);
    }
  });

  // MapLibre reports a style it could not build here, which is one way a chart draws nothing.
  instance.on("error", (event) => trace("error", { message: event.error?.message ?? "" }));
  // A move the page did not ask for, logged so an applied fit that is later undone is visible.
  // The settled view is also what the conditions readout asks about (SCRUM-738), so the centre
  // is reported here rather than read from the map by the page: MapLibre owns the camera.
  const reportBounds = () => {
    const bounds = instance.getBounds();
    boundsAt.current?.({
      west: Number(bounds.getWest().toFixed(5)),
      south: Number(bounds.getSouth().toFixed(5)),
      east: Number(bounds.getEast().toFixed(5)),
      north: Number(bounds.getNorth().toFixed(5)),
    });
  };
  // The first settled box, so the grid loads before the crew moves the chart.
  reportBounds();
  instance.on("moveend", () => {
    trace("moveend", cameraOf(instance));
    reportBounds();
    const settled = instance.getCenter();
    // The zoom goes with it (SCRUM-680): a copied report names the view the crew was looking at.
    centreAt.current?.(settled.lat, settled.lng, instance.getZoom());
    // Every settled pan or zoom is a fresh count of marks off the chart (SCRUM-1332).
    reportOffView();
  });

  instance.on("click", (event) => {
    // A marker's own click selects it; that click must not also append a mark on the water. What
    // the gesture hit decides it (SCRUM-824), not only how recently the mark was clicked.
    if (isMarkClick(event.originalEvent?.target ?? null)) {
      return;
    }
    if (Date.now() - markerClickAt.current < 300) {
      return;
    }
    if (placing.current) {
      pick.current?.(event.lngLat.lat, event.lngLat.lng);
      return;
    }
    // "Move" in a mark's popover: the next click is that mark's new position (SCRUM-745).
    if (movingIndex.current !== null) {
      edit.current(movingIndex.current, {
        latitude: Number(event.lngLat.lat.toFixed(5)),
        longitude: Number(event.lngLat.lng.toFixed(5)),
      });
      setMoving(null);
      return;
    }
    add.current(event.lngLat.lat, event.lngLat.lng);
  });

  return () => {
    instance.remove();
    fitter.current = null;
    // The next map starts undrawn, or a re-mount would think a style it has never loaded was up.
    hasDrawn.current = false;
    map.current = null;
    if (captureRef) {
      captureRef.current = null;
    }
    reportOff.current = null;
  };
}
