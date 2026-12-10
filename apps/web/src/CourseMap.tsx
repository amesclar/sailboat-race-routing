// The working map: the chart under it, the drawn track as a line, one draggable marker per mark, and
// a click on the water to append a mark. The interaction is the point of the ticket, and it is the
// one part no unit test can hold: jsdom has no WebGL, so the map is not instantiated under test and
// click, drag, delete and the chart drawing are checked by a person in a browser. The editor beside
// it performs the same three edits from numbers, and those *are* tested.

import maplibregl from "maplibre-gl";
import type { StyleSpecification } from "maplibre-gl";
import { type MutableRefObject, useEffect, useMemo, useRef, useState } from "react";
import "maplibre-gl/dist/maplibre-gl.css";

import type { PlannedLeg } from "./api";
import {
  type ChartBaseId,
  type ChartOverlayId,
  DEFAULT_CHART,
  DEFAULT_OVERLAYS,
  chartCredits,
  chartStyle,
  overlayRow,
  rasterSourceFor,
} from "./chartSources";
import { ChartTilesNotice } from "./ChartTilesNotice";
import { MapControls } from "./MapControls";
import { mapControlState } from "./mapCamera";
import { MarkModal } from "./MarkModal";
import { SHAPE_CLASS, TONE_CLASS } from "./markStyle";
import { markSymbol, markTooltip, sidePlacement } from "./markSymbol";
import { cameraOf, nameMap, trace } from "./mapTrace";
import { START_CENTRE, courseFitter, type CourseFitter, isMarkClick } from "./mapView";
import { FINDING_STYLE, type ValidationFinding, segmentsByLevel } from "./validation";
import { WeatherLegend } from "./WeatherLegend";
import { sailElement } from "./sailMarkers";
import { glyphElement, glyphSvg, planGlyphs } from "./weatherGlyphs";
import type { CaptureChart, SailChange } from "./printing";
import { type Boat, trackOf } from "./timeline";
import { labels, nudgeOf, type Position, type Waypoint } from "./waypoints";

const LINE_SOURCE = "course";
const RIBBON_SOURCE = "boat-ribbon";
const SAMPLES_SOURCE = "boat-ribbon-samples";
// The route check's own layers, above the course line (SCRUM-659).
const BLOCKED_SOURCE = "validation-blocked";
const WARNING_SOURCE = "validation-warning";

// The three flavours as shapes (SCRUM-819), with the shape a separate element from the marker so a
// diamond's rotation never fights MapLibre's own transform on the marker element. The shape and the
// colour tables live in `markStyle.ts`, beside the key that shows the same three (SCRUM-883).

/** One mark on the chart: its frame, its symbol, and the side letter when it carries one. */
function markElement(waypoint: Waypoint, frame: string, selected: boolean): HTMLButtonElement {
  const symbol = markSymbol(waypoint);
  const element = document.createElement("button");
  element.type = "button";
  element.className =
    "group relative inline-flex cursor-pointer items-center justify-center border-0 bg-transparent p-0";
  const shape = document.createElement("span");
  shape.className = [
    // A thicker band, so the side's colour reads at chart size rather than as a hairline round the
    // frame (SCRUM-912).
    "relative inline-flex h-6 w-6 items-center justify-center border-2 text-[0.6rem] font-bold",
    SHAPE_CLASS[symbol.shape],
    TONE_CLASS[symbol.tone],
    selected ? "ring-2 ring-accent" : "",
  ]
    .filter(Boolean)
    .join(" ");
  const text = document.createElement("span");
  text.className = `relative ${symbol.shape === "diamond" ? "-rotate-45" : ""}`;
  text.textContent = frame;
  shape.append(text);
  // The letter sits on the side it names, and outside the rotated text so a diamond's turn never
  // tips it over (SCRUM-848).
  if (symbol.side !== "") {
    const badge = document.createElement("span");
    const edge = sidePlacement(symbol.side) === "left" ? "-left-[0.4rem]" : "-right-[0.4rem]";
    badge.className = `absolute top-1/2 -translate-y-1/2 rounded-full bg-sea px-[0.15rem] text-[0.55rem] font-bold leading-none text-ink ${edge}`;
    badge.textContent = symbol.side;
    element.append(badge);
  }
  element.append(shape);
  // The tooltip is anchored to this mark and reads the same as its modal (SCRUM-849); the native
  // title was drawn away from the mark and hid it instead of naming it.
  const tooltip = markTooltip(waypoint, frame);
  const tip = document.createElement("span");
  tip.className =
    "pointer-events-none absolute bottom-[calc(100%+0.3rem)] left-1/2 z-[1] hidden w-max max-w-[13rem] -translate-x-1/2 flex-col gap-[0.1rem] rounded-[0.35rem] border border-hairline bg-panel/95 px-[0.45rem] py-[0.25rem] text-left text-[0.68rem] leading-tight font-normal text-ink shadow-lg group-hover:flex group-focus-visible:flex";
  const heading = document.createElement("span");
  heading.className = "font-bold";
  heading.textContent = tooltip.heading;
  const sideText = document.createElement("span");
  sideText.className = "text-muted";
  sideText.textContent = tooltip.side;
  const place = document.createElement("span");
  place.className = "tabular-nums text-muted";
  place.textContent = tooltip.position;
  tip.append(heading, sideText, place);
  element.append(tip);
  // The accessible name is those three facts, so a screen reader hears what the tooltip shows.
  element.setAttribute("aria-label", `${tooltip.heading} — ${tooltip.side}, ${tooltip.position}`);
  return element;
}

/** One finding on the chart: its level's colour, and a mark that is not a level's twin. */
function findingElement(finding: ValidationFinding, selected: boolean): HTMLButtonElement {
  const style = FINDING_STYLE[finding.level];
  const element = document.createElement("button");
  element.type = "button";
  element.className =
    "inline-flex h-5 w-5 cursor-pointer items-center justify-center rounded-full border text-[0.7rem] font-bold" +
    ` ${style.marker}${selected ? " ring-2 ring-accent" : ""}`;
  element.textContent = finding.level === "blocking" ? "×" : "!";
  element.title = `${style.label}: ${finding.message} (${finding.code})`;
  element.setAttribute("aria-label", element.title);
  return element;
}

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
function drawFindings(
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

function lineFeature(track: readonly Position[]) {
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
function drawRibbon(instance: maplibregl.Map, trail: readonly Position[], samples: readonly Position[]) {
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
function trailOf(boat: Boat | null, ribbon: readonly Position[]): Position[] {
  return boat === null
    ? [...ribbon]
    : [...ribbon, { latitude: boat.latitude, longitude: boat.longitude }];
}

/**
 * The course, above whatever the chart style put there. `setStyle` drops every source and layer, so
 * this runs again on each `style.load` — the initial one and one per chart change — and returns
 * early when the course is already drawn.
 */
function drawCourse(instance: maplibregl.Map, track: readonly Position[]) {
  if (instance.getSource(LINE_SOURCE)) {
    return;
  }
  instance.addSource(LINE_SOURCE, { type: "geojson", data: lineFeature(track) });
  instance.addLayer({
    id: "course-line",
    type: "line",
    source: LINE_SOURCE,
    paint: { "line-color": "#f4a259", "line-width": 2 },
  });
}

/**
 * The overlays, above the base and below the course. A vector base is somebody else's style, so it
 * cannot carry them in its sources: they are added here, and the ones a raster base already built
 * into the style are left alone.
 */
function drawOverlays(instance: maplibregl.Map, overlays: readonly ChartOverlayId[]) {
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

/** A searched place on the water: its name over the precision its capture earned. */
function placeMarkerElement(label: string, detail: string): HTMLDivElement {
  const element = document.createElement("div");
  element.dataset.testid = "place-marker";
  element.className =
    "flex flex-col items-center gap-[0.1rem] rounded-[0.35rem] border border-hairline bg-panel/95 px-[0.45rem] py-[0.25rem] text-center text-[0.68rem] leading-tight text-ink shadow-lg";
  const name = document.createElement("span");
  name.className = "font-bold";
  name.textContent = label;
  const line = document.createElement("span");
  line.className = "tabular-nums text-[0.62rem] text-muted";
  line.textContent = detail;
  element.append(name, line);
  return element;
}

export function CourseMap({
  course,
  onAdd,
  onMove,
  onEdit,
  onDelete,
  selected = null,
  onSelect,
  editing = null,
  onEditMark,
  picking = false,
  onPick,
  chart = DEFAULT_CHART,
  overlays = DEFAULT_OVERLAYS,
  legs = [],
  glyphSource = "the plan's conditions",
  fitToken = 0,
  boat = null,
  ribbon = [],
  captureRef,
  sailChanges = [],
  onCentre,
  findings = [],
  selectedFinding = null,
  onSelectFinding,
  focus = null,
}: {
  course: Waypoint[];
  onAdd: (latitude: number, longitude: number) => void;
  onMove: (index: number, latitude: number, longitude: number) => void;
  /** Any change the popover makes to the selected mark (SCRUM-745). */
  onEdit: (index: number, change: Partial<Waypoint>) => void;
  onDelete: (index: number) => void;
  /** The mark the crew picked, or none: it is ringed, and a drag or an arrow key moves it (SCRUM-927). */
  selected?: number | null;
  onSelect: (index: number | null) => void;
  /** The mark whose modal is open, or none: a right click opens it, and a save or cancel closes it. */
  editing?: number | null;
  onEditMark: (index: number | null) => void;
  /** True while the crew is placing one named mark: a click reports a point instead of adding. */
  picking?: boolean;
  onPick?: (latitude: number, longitude: number) => void;
  /** The chart under the course, and the overlays over it (SCRUM-698). */
  chart?: ChartBaseId;
  overlays?: readonly ChartOverlayId[];
  /** The plan's legs: their sampled wind and current are what the glyphs draw (SCRUM-697). */
  legs?: readonly PlannedLeg[];
  /** Where those readings came from, named in the legend. */
  glyphSource?: string;
  /**
   * Bumped by the page when it wants the chart to show the whole course (SCRUM-754). It is a count,
   * not a flag, so two imports in a row each fit: the second one is a fresh reason to move the view.
   */
  fitToken?: number;
  /** Where the time cursor puts the boat on the drawn track (SCRUM-843), or nowhere. */
  boat?: Boat | null;
  /** The sampled readings just behind it, drawn faintly so the trend along the leg shows. */
  ribbon?: readonly Position[];
  /**
   * Set to the chart's capture while it is mounted, cleared after (SCRUM-830). The print asks for the
   * picture at the moment it prints, so the drawing is the one on screen.
   */
  captureRef?: MutableRefObject<CaptureChart | null>;
  /** Where the plan changes sail, marked on the printed picture (SCRUM-830). */
  sailChanges?: readonly SailChange[];
  /**
   * Where the chart is looking, reported when the map settles (SCRUM-738). The conditions readout
   * asks about this point when no course is drawn, so a crew that pans the chart reads the weather
   * where they are looking rather than where the page opened.
   */
  onCentre?: (latitude: number, longitude: number, zoom: number) => void;
  /** The route check's findings, blocking first, as `findingsOf` puts them (SCRUM-659). */
  findings?: readonly ValidationFinding[];
  /** The finding whose marker is ringed, or none: the page owns it so the list can move it. */
  selectedFinding?: number | null;
  /** A click on a finding's marker, so the list can follow it. */
  onSelectFinding?: (index: number) => void;
  /**
   * A point the page wants the chart to fly to, with a token so the same point can be asked twice.
   * A saved place carries its name and precision, and the chart rings it so the crew sees what the
   * search found rather than only a moved view (SCRUM-737).
   */
  focus?: {
    latitude: number;
    longitude: number;
    token: number;
    label?: string;
    detail?: string;
  } | null;
}) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const markers = useRef<maplibregl.Marker[]>([]);
  const glyphMarkers = useRef<maplibregl.Marker[]>([]);
  const sailMarkers = useRef<maplibregl.Marker[]>([]);
  const findingMarkers = useRef<maplibregl.Marker[]>([]);
  // The saved place the top bar's search picked, if any: one pill, replaced on each pick.
  const placeMarker = useRef<maplibregl.Marker | null>(null);
  // Off until the crew asks for it: the chart and the marks stay the first thing on the water.
  const [showGlyphs, setShowGlyphs] = useState(false);
  // On by default: a sail change is a decision the plan made, and the chart is where the water is.
  // The toggle is offered only while there is a change to show (SCRUM-840).
  const [showSails, setShowSails] = useState(true);
  // Whether the map has finished its first load, tiles and all (SCRUM-890). The line over the water
  // says the tiles are coming until this is true.
  const [tilesDrawn, setTilesDrawn] = useState(false);
  // A tile request that failed is not the same as tiles that arrived: MapLibre settles and reports
  // idle either way, so the failure is what keeps the sentence on screen (SCRUM-907).
  const [tilesFailed, setTilesFailed] = useState(false);
  // Google's tiles exist only inside a session the server opens (SCRUM-822): the row carries no
  // template of its own, so the chart asks for one and draws when it arrives.
  const [googleTile, setGoogleTile] = useState<string | null>(null);
  // What the chart's own controls draw (SCRUM-735): the level and the compass are the camera MapLibre
  // owns, reported to React below, so a wheel or a pinch moves them too.
  const [view, setView] = useState(() => mapControlState({ zoom: 11 }));
  const glyphs = useMemo(() => planGlyphs(course, legs), [course, legs]);
  // The line the chart draws (SCRUM-921): the route the plan solved when it has one, and the marks
  // themselves when it does not. The marks stay where they are either way.
  const track = useMemo(() => trackOf(course, legs), [course, legs]);
  // The click handler is registered once; these keep it pointing at the current course and chart
  // without tearing the map down on every edit.
  const add = useRef(onAdd);
  const move = useRef(onMove);
  const edit = useRef(onEdit);
  const drop = useRef(onDelete);
  const choose = useRef(onSelect);
  const openMark = useRef(onEditMark);
  /** True while an arrow key is moving the selected mark, so its rebuilt marker takes the focus. */
  const nudged = useRef(false);
  const pick = useRef(onPick);
  const placing = useRef(picking);
  // Which mark a click on the water is repositioning (the popover's Move), if any.
  const movingIndex = useRef<number | null>(null);
  const [moving, setMoving] = useState<number | null>(null);
  // When a marker was last clicked, so the click the marker handled is not also read as "add a mark
  // here" by the map underneath it.
  const markerClickAt = useRef(0);
  // The mark whose modal was last open, so focus goes back to its marker when the modal closes.
  const lastSelected = useRef<number | null>(null);
  const drawn = useRef(course);
  const trackNow = useRef<readonly Position[]>(track);
  const overlayIds = useRef(overlays);
  const applied = useRef<string | null>(null);
  const fitter = useRef<CourseFitter | null>(null);
  const framed = useRef(false);
  // True once the style has loaded once, which is when a camera move is visible on the canvas.
  const hasDrawn = useRef(false);
  // The cursor's boat and its ribbon are drawn by effects below; the style handler reads these so a
  // chart change draws what the cursor currently names, not what it named when the map was built.
  const boatNow = useRef<Boat | null>(null);
  const ribbonNow = useRef<readonly Position[]>([]);
  const glyphsNow = useRef(glyphs);
  const sailsNow = useRef(sailChanges);
  const findingsNow = useRef(findings);
  const selectFinding = useRef(onSelectFinding);
  const centreAt = useRef(onCentre);
  const boatMarker = useRef<{
    element: HTMLElement;
    arrow: HTMLElement;
    marker: maplibregl.Marker;
  } | null>(null);
  const frames = labels(course.length);

  useEffect(() => {
    add.current = onAdd;
    move.current = onMove;
    edit.current = onEdit;
    drop.current = onDelete;
    choose.current = onSelect;
    openMark.current = onEditMark;
    pick.current = onPick;
    placing.current = picking;
    movingIndex.current = moving;
    drawn.current = course;
    trackNow.current = track;
    overlayIds.current = overlays;
    boatNow.current = boat;
    ribbonNow.current = ribbon;
    glyphsNow.current = glyphs;
    sailsNow.current = sailChanges;
    findingsNow.current = findings;
    selectFinding.current = onSelectFinding;
    centreAt.current = onCentre;
  });

  useEffect(() => {
    if (!container.current || import.meta.env.MODE === "test") {
      return;
    }
    const centre: [number, number] = course[0]
      ? [course[0].longitude, course[0].latitude]
      : START_CENTRE;
    const instance = new maplibregl.Map({
      container: container.current,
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
    instance.on("error", () => setTilesFailed(true));
    instance.once("idle", () => setTilesDrawn(true));
    // `?debug-map=1` names the map and keeps a short log of every fit decision (SCRUM-815).
    trace("mount", {
      centre,
      chart,
      overlays,
      size: [container.current.clientWidth, container.current.clientHeight],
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
    instance.on("zoom", syncControls);
    instance.on("rotate", syncControls);
    instance.on("pitch", syncControls);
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
        return {
          image: canvas.toDataURL("image/png"),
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
      trace("style.load", { framed: framed.current, marks: drawn.current.length });
      drawOverlays(instance, overlayIds.current);
      drawCourse(instance, trackNow.current);
      drawFindings(instance, drawn.current, findingsNow.current);
      drawRibbon(instance, trailOf(boatNow.current, ribbonNow.current), ribbonNow.current);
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
    instance.on("moveend", () => {
      trace("moveend", cameraOf(instance));
      const settled = instance.getCenter();
      // The zoom goes with it (SCRUM-680): a copied report names the view the crew was looking at.
      centreAt.current?.(settled.lat, settled.lng, instance.getZoom());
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
      markers.current = [];
      glyphMarkers.current = [];
      sailMarkers.current = [];
      findingMarkers.current = [];
      boatMarker.current?.marker.remove();
      boatMarker.current = null;
      if (captureRef) {
        captureRef.current = null;
      }
    };
    // The map is built once; later edits and chart changes are drawn by the effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // A chart or overlay change replaces the whole style, which drops the course with it; the
  // `style.load` handler above draws both back. The first render is the mount effect's style. The
  // Google session is part of the key, so the style is applied again when its template arrives.
  useEffect(() => {
    const instance = map.current;
    const key = `${chart}|${overlays.join(",")}|${googleTile ?? ""}`;
    if (!instance || applied.current === null || applied.current === key) {
      return;
    }
    applied.current = key;
    instance.setStyle(
      chartStyle(chart, overlays, googleTile ?? undefined) as StyleSpecification | string,
    );
  }, [chart, overlays, googleTile]);

  // Ask for a Google session when that row is chosen, and only then: a deployment with no key
  // answers 503 and the row is already disabled, so nothing is requested for a chart nobody chose.
  useEffect(() => {
    if (chart !== "google_satellite" || googleTile !== null) {
      return;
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
  }, [chart, googleTile]);

  // Markers are cheap to rebuild and dragging one is rare, so the whole set is replaced whenever
  // the course changes. That also renumbers the labels after a delete, which is the requirement.
  useEffect(() => {
    const instance = map.current;
    if (!instance) {
      return;
    }
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = course.map((waypoint, index) => {
      // A button, because it is one: Enter and Space open the mark's modal, and a crew with a
      // keyboard can reach every mark on the chart without a list of them (SCRUM-819).
      const element = markElement(waypoint, frames[index], index === selected);
      element.dataset.markIndex = String(index);
      // A click selects; a drag moves; a right click opens the modal to edit (SCRUM-927, the owner's
      // first choice). MapLibre reports a drag as a `dragend` on the marker and the element's own
      // click only fires when the pointer went down and up on it.
      element.addEventListener("click", (event) => {
        event.stopPropagation();
        markerClickAt.current = Date.now();
        choose.current(index);
      });
      element.addEventListener("contextmenu", (event) => {
        // The chart's own menu would cover the mark at the moment the crew asks to edit it.
        event.preventDefault();
        event.stopPropagation();
        markerClickAt.current = Date.now();
        choose.current(index);
        openMark.current(index);
      });
      // The keyboard path (SCRUM-927): the mark has the focus when it is clicked, Tab reaches it
      // otherwise, the arrow keys nudge it, and Escape drops the selection.
      element.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
          choose.current(null);
          return;
        }
        const step = nudgeOf(event.key);
        if (step === null) {
          return;
        }
        event.preventDefault();
        choose.current(index);
        nudged.current = true;
        const latitude = Number((waypoint.latitude + step.latitude).toFixed(5));
        const longitude = Number((waypoint.longitude + step.longitude).toFixed(5));
        move.current(index, latitude, longitude);
      });
      const marker = new maplibregl.Marker({ element, draggable: true })
        .setLngLat([waypoint.longitude, waypoint.latitude])
        .addTo(instance);
      marker.on("dragend", () => {
        const position = marker.getLngLat();
        move.current(index, position.lat, position.lng);
      });
      return marker;
    });
    // A nudge rebuilds every marker, so the focused one is gone; it is the one the key moved.
    if (nudged.current && selected !== null) {
      nudged.current = false;
      container.current
        ?.querySelector<HTMLElement>(`[data-mark-index="${selected}"]`)
        ?.focus();
    }
  }, [course, frames, selected]);

  // Closing the modal puts focus back on the mark it was opened from, so the keyboard does not land
  // at the top of the page (SCRUM-819). A deleted mark is gone: the mark before it takes the focus,
  // and a course with nothing left hands it back to the chart's first marker if there is one. The
  // modal is the right click's child now (SCRUM-927), so it is `editing` that comes and goes.
  useEffect(() => {
    const previous = lastSelected.current;
    lastSelected.current = editing;
    const host = container.current;
    if (previous === null || editing !== null || !host) {
      return;
    }
    const at = (index: number) =>
      host.querySelector<HTMLElement>(`[data-mark-index="${index}"]`);
    (at(previous) ?? at(previous - 1) ?? host.querySelector<HTMLElement>("[data-mark-index]"))?.focus();
  }, [editing]);

  // The findings are DOM markers, like the marks, so a chart change does not drop them. A click
  // selects its row in the list; the list's own click flies the chart instead.
  useEffect(() => {
    const instance = map.current;
    for (const marker of findingMarkers.current) {
      marker.remove();
    }
    findingMarkers.current = [];
    if (!instance) {
      return;
    }
    findingMarkers.current = findings.map((finding, index) => {
      const element = findingElement(finding, index === selectedFinding);
      element.dataset.findingIndex = String(index);
      element.addEventListener("click", (event) => {
        event.stopPropagation();
        markerClickAt.current = Date.now();
        selectFinding.current?.(index);
      });
      return new maplibregl.Marker({ element, anchor: "center" })
        .setLngLat([finding.longitude, finding.latitude])
        .addTo(instance);
    });
  }, [findings, selectedFinding]);

  // The glyphs are DOM markers, like the marks, so a style change does not drop them. They are
  // replaced whenever the plan, the course or the toggle changes, and removed when it goes off.
  useEffect(() => {
    const instance = map.current;
    for (const marker of glyphMarkers.current) {
      marker.remove();
    }
    glyphMarkers.current = [];
    if (!instance || !showGlyphs) {
      return;
    }
    glyphMarkers.current = glyphs.map((glyph) =>
      new maplibregl.Marker({ element: glyphElement(glyph), anchor: "center" })
        .setLngLat([glyph.longitude, glyph.latitude])
        .addTo(instance),
    );
  }, [glyphs, showGlyphs]);

  // The sail changes are DOM markers too (SCRUM-840): rebuilt with the plan, removed with it, and
  // hidden by their own toggle. They vanish when no plan names one, so no empty box is left.
  useEffect(() => {
    const instance = map.current;
    for (const marker of sailMarkers.current) {
      marker.remove();
    }
    sailMarkers.current = [];
    if (!instance || !showSails) {
      return;
    }
    sailMarkers.current = sailChanges.map((change) =>
      new maplibregl.Marker({ element: sailElement(change), anchor: "center" })
        .setLngLat([change.longitude, change.latitude])
        .addTo(instance),
    );
  }, [sailChanges, showSails]);

  // The boat is a marker like a mark, so a chart change does not drop it and only the cursor moves it.
  // The arrow turns to the track's own bearing, which is what makes a corner at a mark visible.
  useEffect(() => {
    const instance = map.current;
    if (!instance) {
      return;
    }
    if (boat === null) {
      boatMarker.current?.marker.remove();
      boatMarker.current = null;
      return;
    }
    if (boatMarker.current === null) {
      const element = document.createElement("div");
      element.className = "flex flex-col items-center";
      element.dataset.boatCursor = "1";
      const arrow = document.createElement("span");
      arrow.className =
        "block h-0 w-0 border-x-[0.45rem] border-b-[1rem] border-x-transparent border-b-[#f4a259]";
      element.append(arrow);
      boatMarker.current = {
        element,
        arrow,
        marker: new maplibregl.Marker({ element, anchor: "center" })
          .setLngLat([boat.longitude, boat.latitude])
          .addTo(instance),
      };
    }
    const { element, arrow, marker } = boatMarker.current;
    marker.setLngLat([boat.longitude, boat.latitude]);
    arrow.style.transform = `rotate(${boat.headingDeg}deg)`;
    element.title = `Boat heading ${Math.round(boat.headingDeg)}°`;
    element.setAttribute("aria-label", element.title);
  }, [boat]);

  // The ribbon follows the boat. Before the first style load there is no source to write to; the
  // `style.load` handler above draws the ribbon the refs hold when the chart is ready.
  useEffect(() => {
    const instance = map.current;
    if (!instance || !instance.getSource(RIBBON_SOURCE)) {
      return;
    }
    drawRibbon(instance, trailOf(boat, ribbon), ribbon);
  }, [boat, ribbon]);

  useEffect(() => {
    const instance = map.current;
    const source = instance?.getSource(LINE_SOURCE);
    if (source && "setData" in source) {
      (source as maplibregl.GeoJSONSource).setData(lineFeature(track));
    }
    // Before the first style load there is no course source yet; the `style.load` handler draws
    // whatever the refs hold when the chart is ready.
    if (instance?.getSource(LINE_SOURCE)) {
      drawFindings(instance, course, findings);
    }
  }, [course, track, findings]);

  // A row in the check's list flies the chart to its finding, and the top bar's search flies it to
  // a saved place. The token is what makes a second click on the same row a fresh reason to move,
  // as the import's fit token does (SCRUM-754). A place that carries a name is marked as well, so
  // the crew sees the place and its precision, not only a moved view (SCRUM-737).
  useEffect(() => {
    const instance = map.current;
    placeMarker.current?.remove();
    placeMarker.current = null;
    if (!instance || focus === null) {
      return;
    }
    instance.flyTo({
      center: [focus.longitude, focus.latitude],
      zoom: Math.max(instance.getZoom(), 12),
    });
    if (focus.label) {
      placeMarker.current = new maplibregl.Marker({
        element: placeMarkerElement(focus.label, focus.detail ?? ""),
      })
        .setLngLat([focus.longitude, focus.latitude])
        .addTo(instance);
    }
  }, [focus]);

  // An import can put the whole course an ocean away from the view on screen, which reads as a
  // failed import (SCRUM-754). The page bumps `fitToken` after one that succeeded, and the chart
  // fits the course the page holds — not the file's own bounds, so a de-duplicated import fits what
  // is drawn. A refused import never bumps the token, so the view holds still.
  //
  // The fit goes through the fitter rather than straight to the map: on a cold page the chart is
  // still loading when the crew imports, and a camera move asked for then is invisible by the time
  // the chart draws (SCRUM-814). The fitter holds it until the map can take it.
  useEffect(() => {
    if (fitToken === 0) {
      return;
    }
    trace("fit:request", {
      token: fitToken,
      marks: drawn.current.length,
      fitter: fitter.current !== null,
      drawn: hasDrawn.current,
    });
    fitter.current?.fit(drawn.current);
  }, [fitToken]);

  // The chart sits in a layer whose size follows the drawers, the panels and the window, and
  // MapLibre only listens to the last of those on its own. A canvas drawn at one size stays that
  // size — or, mounted before its layer has a height, draws nothing at all — until something asks
  // it to resize (SCRUM-814).
  useEffect(() => {
    const element = container.current;
    const instance = map.current;
    if (!element || !instance || typeof ResizeObserver === "undefined") {
      return;
    }
    const observer = new ResizeObserver(() => {
      instance.resize();
      trace("resize", { size: [element.clientWidth, element.clientHeight] });
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  // The map only ever renders inside `RunPage`'s fixed chart layer, so the height that layer used
  // to force through a descendant selector is the height written here.
  return (
    <div className="flex h-full flex-col gap-2">
      <div className="absolute top-[0.9rem] left-[0.9rem] z-[1] flex w-[min(18rem,calc(100vw-1.8rem))] flex-col gap-[0.35rem] rounded-lg border border-hairline bg-chart-list px-[0.6rem] py-[0.35rem] text-[0.8rem] text-muted">
        <label className="flex items-center gap-[0.45rem]">
          <input
            type="checkbox"
            checked={showGlyphs}
            onChange={(event) => setShowGlyphs(event.target.checked)}
            data-testid="toggle-weather-glyphs"
          />
          Weather glyphs
        </label>
        {sailChanges.length > 0 ? (
          <label className="flex items-center gap-[0.45rem]">
            <input
              type="checkbox"
              checked={showSails}
              onChange={(event) => setShowSails(event.target.checked)}
              data-testid="toggle-sail-changes"
            />
            Sail changes
          </label>
        ) : null}
        {showGlyphs ?
          glyphs.length > 0 ? (
            <WeatherLegend source={glyphSource} />
          ) : (
            <p className="m-0 text-[0.72rem] text-muted">
              Plan a course to see the wind and current it sampled.
            </p>
          ) : null}
        {/* The key lives in the mark's modal from SCRUM-883, where a crew changes what a mark is. */}
      </div>
      <div
        className={
          picking
            ? "h-full min-h-0 cursor-crosshair overflow-hidden outline-2 outline-accent"
            : "h-full min-h-0 overflow-hidden"
        }
        ref={container}
        data-testid="course-map"
      />
      {/* The tiles are the last thing to arrive on a cold load (SCRUM-890). A chart with no tiles to
          load has nothing to say. */}
      {chart === "no_chart" ? null : (
        <ChartTilesNotice drawn={tilesDrawn} failed={tilesFailed} hasCourse={course.length > 0} />
      )}
      <MapControls
        view={view}
        onZoomIn={() => map.current?.zoomIn()}
        onZoomOut={() => map.current?.zoomOut()}
        onResetBearing={() => map.current?.resetNorthPitch()}
      />
      {picking ? (
        <p className="m-0 max-w-[60ch] text-sm text-muted" data-testid="map-picking">
          Click the chart position of the selected mark.
        </p>
      ) : null}
      {editing !== null && course[editing] ? (
        <MarkModal
          key={editing}
          frame={frames[editing]}
          waypoint={course[editing]}
          onSave={(change) => {
            edit.current(editing, change);
            openMark.current(null);
          }}
          onMove={() => {
            setMoving(editing);
            openMark.current(null);
          }}
          onDelete={() => {
            drop.current(editing);
            openMark.current(null);
          }}
          onCancel={() => openMark.current(null)}
        />
      ) : null}
      {moving === null ? null : (
        <p className="m-0 max-w-[60ch] text-sm text-muted" data-testid="map-moving">
          Click the chart position of {frames[moving]}.
        </p>
      )}
      <p
        className="absolute right-[0.9rem] bottom-[3.6rem] z-[1] m-0 max-w-[45vw] rounded-lg border border-hairline bg-chart-list px-[0.6rem] py-[0.35rem] text-[0.75rem] text-muted"
        data-testid="chart-attribution"
      >
        {chartCredits(chart, overlays)}
      </p>
      {/* No list of the marks floats over the chart (SCRUM-812), and the course panel no longer
          renders one either (SCRUM-819): the marks are on the chart, numbered, with a symbol that
          says what each one carries, and a click opens the one modal that edits a mark. */}
    </div>
  );
}
