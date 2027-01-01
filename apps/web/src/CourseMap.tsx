// The working map: the chart under it, the drawn track as a line, one draggable marker per mark,
// and a chart click to add a plan waypoint when a plan exists. The interaction is the point: jsdom has no
// WebGL, so click, drag and delete are checked by a person in a browser, while the editor beside it
// performs the same three edits from numbers, and those *are* tested.

import maplibregl from "maplibre-gl";
import type { StyleSpecification } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import "maplibre-gl/dist/maplibre-gl.css";

import {
  type ChartOverlayId,
  DEFAULT_CHART,
  DEFAULT_OVERLAYS,
  chartBase,
  chartCredits,
  chartStyle,
  overlayNotice,
} from "./chartSources";
import { ChartOverlayNotice, ChartTilesNotice } from "./ChartTilesNotice";
import { publishE2E } from "./e2eMap";
import { MapControls } from "./MapControls";
import { ChartCredit, MapMoving, MapPicking } from "./MapNotices";
import { MarkModalHost } from "./MarkModalHost";
import { WaypointDialog } from "./MarkModal";
import { flightTo, mapControlState } from "./mapCamera";
import { trace } from "./mapTrace";
import type { CourseFitter, FitRoom } from "./mapView";
import { mountCourseMap, requestGoogleTile, watchChartResize } from "./courseMount";
import { placeMarkerElement, waypointElement } from "./courseMarkDom";
import {
  useBoatMarker,
  useCourseMarkers,
  useFindingMarkers,
  useGlyphMarkers,
  useSailMarkers,
} from "./courseMarkers";
import {
  RIBBON_SOURCE,
  drawLegStates,
  drawRibbon,
  trackOfCourse,
  trailOf,
  updateCourseLine,
} from "./courseLayers";
import { planGlyphs } from "./weatherGlyphs";
import { DEFAULT_WEATHER_LAYERS, type WeatherGrid, type WeatherLayers } from "./weatherGrid";
import { drawWeatherGrid } from "./weatherGridLayer";
import { findingForMark } from "./validation";
import type { Boat } from "./timeline";
import { chartWaypoints, labels, type PlanWaypoint, type Position } from "./waypoints";
import { leaderElement, waypointOffsets } from "./markerLayout";
import type { SailChange } from "./printing";
import type { CourseMapProps } from "./courseMapProps";

const NO_SAIL_CHANGES: readonly SailChange[] = [];
const NO_WAYPOINTS: readonly PlanWaypoint[] = [];
const NO_PENDING: readonly string[] = [];

/** The waypoint interactions the plan adds on top of the course map's props (SCRUM-1422). */
type WaypointMapProps = {
  /** The pending waypoint ids: they are ringed on the chart until the crew presses Replan. */
  pendingWaypoints?: readonly string[];
  /** A drag of one or more waypoints, by the change from where each one was. */
  onWaypointDrag?: (ids: string[], dLatitude: number, dLongitude: number) => void;
  /** The waypoint dialog's checkbox: true locks it as a hard point, false releases the lock. */
  onWaypointLock?: (id: string, userMoved: boolean) => void;
  /** A click on the chart with a plan on screen: add a locked waypoint here (SCRUM-1466). */
  onChartClick?: (latitude: number, longitude: number) => void;
  /** Convert this waypoint into a course mark (SCRUM-1466). */
  onConvertWaypoint?: (waypoint: PlanWaypoint) => void;
  /** Remove this waypoint from the plan draft (SCRUM-1468). */
  onDeleteWaypoint?: (waypoint: PlanWaypoint) => void;
  /** A Move waypoint on a mark finding (SCRUM-1421): select the mark and move it on the next click. */
  moveMark?: { index: number; token: number } | null;
  /** A Move waypoint on a waypoint or leg finding (SCRUM-1421): select this waypoint on the chart. */
  chosenWaypoint?: { id: string; token: number } | null;
};

export function CourseMap({
  pendingWaypoints = NO_PENDING,
  onWaypointDrag,
  onWaypointLock,
  onChartClick,
  onConvertWaypoint,
  onDeleteWaypoint,
  moveMark = null,
  chosenWaypoint = null,
  course,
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
  fitToken = 0,
  fitRoom,
  planFitToken = null,
  panelInset = 0,
  boat = null,
  ribbon = [],
  captureRef,
  showSails = true,
  sailChanges = [],
  waypoints = NO_WAYPOINTS,
  onCentre,
  onOffView,
  findings = [],
  selectedFinding = null,
  staleFindings = false,
  onSelectFinding,
  focus = null,
  panelOpen = false,
  weatherGrid = null,
  weatherLayers = DEFAULT_WEATHER_LAYERS,
  onBounds,
}: CourseMapProps &
  WaypointMapProps & {
    /** Whether the chart draws the plan's sail-change chips (SCRUM-1351): the page owns the switch. */
    showSails?: boolean;
    /** Room the page's cards and bars leave for the fit (SCRUM-1457). */
    fitRoom?: FitRoom;
    /** Changes when a plan arrives or opens, so the chart fits the plan's track (SCRUM-1457). */
    planFitToken?: unknown;
  }) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  // The saved place the top bar's search picked, if any: one pill, replaced on each pick.
  const placeMarker = useRef<maplibregl.Marker | null>(null);
  // The Weather glyphs tick lives in Settings (SCRUM-1457); the chart reads it as a prop.
  // The sail-change switch is held by the page (SCRUM-1351): the Plan Results panel draws its tick
  // box, and the chart reads the same value, on by default.
  // Whether the map has finished its first load, tiles and all (SCRUM-890). The line over the water
  // says the tiles are coming until this is true.
  const [tilesDrawn, setTilesDrawn] = useState(false);
  // A tile request that failed is not the same as tiles that arrived: MapLibre settles and reports
  // idle either way, so the failure is what keeps the sentence on screen (SCRUM-907).
  const [tilesFailed, setTilesFailed] = useState(false);
  // An overlay whose tiles failed again and again is named over the chart (SCRUM-1393).
  const [failedOverlays, setFailedOverlays] = useState<ChartOverlayId[]>([]);
  // Google's tiles exist only inside a session the server opens (SCRUM-822): the row carries no
  // template of its own, so the chart asks for one and draws when it arrives.
  const [googleTile, setGoogleTile] = useState<string | null>(null);
  // What the chart's own controls draw (SCRUM-735): the level and the compass are the camera MapLibre
  // owns, reported to React below, so a wheel or a pinch moves them too.
  const [view, setView] = useState(() => mapControlState({ zoom: 11 }));
  const glyphs = useMemo(() => planGlyphs(course, legs), [course, legs]);
  // The weather grid draws the forecast across the chart (SCRUM-1269), not one glyph per leg;
  // the old per-leg glyph markers are kept off.
  const showGlyphs = false;
  const weatherGridNow = useRef<WeatherGrid | null>(weatherGrid);
  const weatherLayersNow = useRef<WeatherLayers>(weatherLayers);
  const boundsAt = useRef(onBounds);
  // The track is the plan's routed points when it has them (through every tack and gybe), else
  // the course point to point from mark to mark (SCRUM-1480).
  const track = useMemo(() => trackOfCourse(course, legs), [course, legs]);
  // A plan waypoint of kind sail_change is the star symbol; the old leg chips stand in only when
  // the plan response carries no waypoints yet.
  const hasSailWaypoints = waypoints.some((waypoint) => waypoint.kind === "sail_change");
  // Tacks and gybes draw no waypoint marker: the track turns at the point (SCRUM-1514).
  const visibleWaypoints = useMemo(() => chartWaypoints(waypoints, showSails), [waypoints, showSails]);
  const visibleSailChanges = hasSailWaypoints ? NO_SAIL_CHANGES : sailChanges;
  // The click handler is registered once; these keep it pointing at the current course and chart
  // without tearing the map down on every edit.
  const add = useRef<(latitude: number, longitude: number) => void>(() => undefined);
  const move = useRef(onMove);
  const edit = useRef(onEdit);
  const drop = useRef(onDelete);
  const choose = useRef(onSelect);
  const openMark = useRef(onEditMark);
  /** True while an arrow key is moving the selected mark, so its rebuilt marker takes the focus. */
  const nudged = useRef(false);
  const pick = useRef(onPick);
  const dragWaypointsAt = useRef(onWaypointDrag);
  const lockWaypointAt = useRef(onWaypointLock);
  const chartClickAt = useRef(onChartClick);
  const convertWaypointAt = useRef(onConvertWaypoint);
  const deleteWaypointAt = useRef(onDeleteWaypoint);
  const placing = useRef(picking);
  // The waypoint the dialog edits, and the waypoints selected for a multi-drag (SCRUM-1422).
  const [editingWaypoint, setEditingWaypoint] = useState<string | null>(null);
  const [selectedWaypoints, setSelectedWaypoints] = useState<string[]>([]);
  // Which mark a click on the water is repositioning (the popover's Move), if any.
  const movingIndex = useRef<number | null>(null);
  const [movingState, setMoving] = useState<number | null>(null);
  // A Move waypoint on a mark finding (SCRUM-1421) holds the mark in move mode until the next
  // click moves it; the page clears `moveMark` when the click arrives. No effect is needed.
  const moving = moveMark !== null && course[moveMark.index] ? moveMark.index : movingState;
  // When a marker was last clicked, so the click the marker handled is not also read as "add a mark
  // here" by the map underneath it.
  const markerClickAt = useRef(0);
  // The mark whose modal was last open, so focus goes back to its marker when the modal closes.
  const lastSelected = useRef<number | null>(null);
  const drawn = useRef(course);
  /** The plan waypoint markers, drawn by the effect below (SCRUM-1422). */
  const waypointMarkers = useRef<maplibregl.Marker[]>([]);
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
  // The plan's legs, for the three states the chart draws (SCRUM-1107). The style handler reads this
  // rather than the prop, so a chart change draws the plan the page holds now.
  const legsNow = useRef(legs);
  const findingsNow = useRef(findings);
  const selectFinding = useRef(onSelectFinding);
  const centreAt = useRef(onCentre);
  const offViewAt = useRef(onOffView);
  // Recounts the marks off the chart when the course changes without a camera move (SCRUM-1332).
  const reportOff = useRef<(() => void) | null>(null);
  const frames = labels(course.length);

  useEffect(() => {
    // A click on the chart adds a plan waypoint when a plan exists (SCRUM-1466): one locked user
    // waypoint with the next free WPnn, whether the click is on the track line or on the water.
    // With no plan there is nothing to add it to, and a bare click no longer adds a course mark;
    // marks come from GPX import, Convert to Mark and the course editor.
    add.current = (latitude: number, longitude: number) => {
      chartClickAt.current?.(latitude, longitude);
    };
    move.current = onMove;
    edit.current = onEdit;
    drop.current = onDelete;
    choose.current = onSelect;
    openMark.current = onEditMark;
    pick.current = onPick;
    dragWaypointsAt.current = onWaypointDrag;
    lockWaypointAt.current = onWaypointLock;
    chartClickAt.current = onChartClick;
    convertWaypointAt.current = onConvertWaypoint;
    deleteWaypointAt.current = onDeleteWaypoint;
    placing.current = picking;
    movingIndex.current = moving;
    drawn.current = course;
    trackNow.current = track;
    overlayIds.current = overlays;
    boatNow.current = boat;
    ribbonNow.current = ribbon;
    glyphsNow.current = glyphs;
    sailsNow.current = sailChanges;
    legsNow.current = legs;
    weatherGridNow.current = weatherGrid;
    weatherLayersNow.current = weatherLayers;
    boundsAt.current = onBounds;
    findingsNow.current = findings;
    selectFinding.current = onSelectFinding;
    centreAt.current = onCentre;
    offViewAt.current = onOffView;
  });

  useEffect(() => {
    reportOff.current?.();
  }, [course]);


  // The browser suite's read path (SCRUM-1062): the marks the chart draws and the one the crew
  // selected. Nothing is published unless the page was opened with `?debug-map=1`, and nothing
  // reads a value back from it.
  useEffect(() => {
    publishE2E({
      course: course.map(({ latitude, longitude }) => ({ latitude, longitude })),
      selected:
        selected !== null && course[selected]
          ? { latitude: course[selected].latitude, longitude: course[selected].longitude }
          : null,
    });
  }, [course, selected]);

  useEffect(() => {
    if (!container.current || import.meta.env.MODE === "test") {
      return;
    }
    return mountCourseMap({
      container: container.current,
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
      onOverlayFailed: (overlay) =>
        setFailedOverlays((previous) =>
          previous.includes(overlay) ? previous : [...previous, overlay],
        ),
      hasDrawn,
      framed,
      applied,
      fitter,
      map,
    });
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
    // A new chart or overlay set clears the last tile failure (SCRUM-1392, SCRUM-1393).
    setTilesFailed(false);
    setFailedOverlays([]);
    instance.setStyle(
      chartStyle(chart, overlays, googleTile ?? undefined) as StyleSpecification | string,
    );
  }, [chart, overlays, googleTile]);

  // Ask for a Google session when that row is chosen, and only then (SCRUM-822).
  useEffect(() => requestGoogleTile(chart, googleTile, setGoogleTile), [chart, googleTile]);

  useCourseMarkers({
    instance: map,
    container,
    course,
    selected,
    choose: (index) => choose.current(index),
    move: (index, latitude, longitude) => move.current(index, latitude, longitude),
    openMark: (index) => openMark.current(index),
    noteMarkerClick: () => {
      markerClickAt.current = Date.now();
    },
    noteNudge: () => {
      nudged.current = true;
    },
    consumeNudge: () => {
      if (!nudged.current) {
        return false;
      }
      nudged.current = false;
      return true;
    },
  });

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

  useFindingMarkers({
    instance: map,
    findings,
    selectedFinding,
    onSelectFinding: (index) => selectFinding.current?.(index),
    noteMarkerClick: () => {
      markerClickAt.current = Date.now();
    },
  });

  useGlyphMarkers({ instance: map, glyphs, show: showGlyphs });

  // The weather grid layer: a new grid, a layer tick or a new course redraws it; the chart's
  // `style.load` handler draws it again after a chart change, from the refs above.
  useEffect(() => {
    const instance = map.current;
    if (!instance) {
      return;
    }
    drawWeatherGrid(instance, weatherGrid, weatherLayers, course);
  }, [weatherGrid, weatherLayers, course]);

  useSailMarkers({ instance: map, sailChanges: visibleSailChanges, show: showSails });

  // The plan's waypoints are draggable circles and stars (SCRUM-1422): a click selects one, Shift or
  // Cmd/Ctrl adds to the selection, a drag moves the selection and locks it, and a right click opens
  // the waypoint dialog. They are rebuilt with the waypoints, so the page's draft is the one shown.
  useEffect(() => {
    const instance = map.current;
    for (const marker of waypointMarkers.current) {
      marker.remove();
    }
    waypointMarkers.current = [];
    if (!instance) {
      return;
    }
    const pending = new Set(pendingWaypoints);
    const chosen = new Set(selectedWaypoints);
    // A Move waypoint on a waypoint or leg finding rings that waypoint until the crew picks
    // another one on the chart (SCRUM-1421).
    if (chosen.size === 0 && chosenWaypoint !== null) {
      chosen.add(chosenWaypoint.id);
    }
    const frames = labels(course.length);
    const offsets = waypointOffsets(
      course.map((mark, index) => ({
        id: frames[index] ?? String(index),
        latitude: mark.latitude,
        longitude: mark.longitude,
      })),
      visibleWaypoints,
    );
    waypointMarkers.current = visibleWaypoints.map((waypoint) => {
      const element = waypointElement(waypoint);
      const offset = offsets.get(waypoint.id) ?? [0, 0];
      if (chosen.has(waypoint.id)) {
        element.classList.add("rounded-full", "ring-2", "ring-accent");
      } else if (pending.has(waypoint.id)) {
        element.classList.add("rounded-full", "ring-2", "ring-warn-edge");
      }
      element.dataset.pending = String(pending.has(waypoint.id));
      const draggable = waypoint.kind !== "sail_change";
      if (draggable) {
        element.style.cursor = "grab";
        element.addEventListener("click", (event) => {
          event.stopPropagation();
          markerClickAt.current = Date.now();
          const mouse = event as MouseEvent;
          const multi = mouse.shiftKey || mouse.metaKey || mouse.ctrlKey;
          setSelectedWaypoints((current) => {
            if (!multi) {
              return [waypoint.id];
            }
            return current.includes(waypoint.id)
              ? current.filter((id) => id !== waypoint.id)
              : [...current, waypoint.id];
          });
        });
        element.addEventListener("contextmenu", (event) => {
          event.preventDefault();
          event.stopPropagation();
          markerClickAt.current = Date.now();
          setSelectedWaypoints([waypoint.id]);
          setEditingWaypoint(waypoint.id);
        });
      }
      if (offset[0] !== 0 || offset[1] !== 0) {
        element.append(leaderElement(offset));
      }
      const marker = new maplibregl.Marker({
        element,
        anchor: "center",
        draggable,
        offset: [offset[0], offset[1]],
      })
        .setLngLat([waypoint.longitude, waypoint.latitude])
        .addTo(instance);
      if (draggable) {
        marker.on("dragend", () => {
          const position = marker.getLngLat();
          const dLatitude = position.lat - waypoint.latitude;
          const dLongitude = position.lng - waypoint.longitude;
          if (Math.abs(dLatitude) < 1e-9 && Math.abs(dLongitude) < 1e-9) {
            return;
          }
          const ids = selectedWaypoints.includes(waypoint.id)
            ? selectedWaypoints
            : [waypoint.id];
          dragWaypointsAt.current?.(ids, dLatitude, dLongitude);
        });
      }
      return marker;
    });
  }, [course, visibleWaypoints, pendingWaypoints, selectedWaypoints, chosenWaypoint]);

  useBoatMarker({ instance: map, boat });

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
    if (instance) {
      // The style has loaded once the `style.load` handler drew it; a chart whose tiles still stream
      // reports `isStyleLoaded()` false, so a plan that arrives then still draws its track and legs
      // (SCRUM-1465).
      const ready = hasDrawn.current || instance.isStyleLoaded() === true;
      updateCourseLine(instance, course, track, findings, ready);
      // The plan's legs carry their own three states (SCRUM-1107), so a new plan redraws them.
      drawLegStates(instance, course, legs, ready);
    }
  }, [course, track, findings, legs]);

  // A row in the check's list flies the chart to its finding, and the top bar's search flies it to
  // a saved place. The token is what makes a second click on the same row a fresh reason to move,
  // as the import's fit token does (SCRUM-754). A place that carries a name is marked as well, so
  // the crew sees the place and its precision, not only a moved view (SCRUM-737). Clearing the
  // place takes its marker off the chart and returns the chart to the view it had before the search
  // (SCRUM-1095), so the course's marks come back on screen.
  const viewBeforePlace = useRef<{ center: [number, number]; zoom: number } | null>(null);
  useEffect(() => {
    const instance = map.current;
    placeMarker.current?.remove();
    placeMarker.current = null;
    if (!instance) {
      return;
    }
    if (focus === null) {
      const back = viewBeforePlace.current;
      viewBeforePlace.current = null;
      if (back !== null) {
        instance.flyTo({ center: back.center, zoom: back.zoom });
      }
      return;
    }
    if (focus.label && viewBeforePlace.current === null) {
      const center = instance.getCenter();
      viewBeforePlace.current = { center: [center.lng, center.lat], zoom: instance.getZoom() };
    }
    instance.flyTo(
      flightTo({
        latitude: focus.latitude,
        longitude: focus.longitude,
        zoom: instance.getZoom(),
      }),
    );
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
  //
  // A drawer over the chart's right edge is room the fit must leave free, or the last mark of a
  // course fitted to the whole chart opens under the panel (SCRUM-1039). The width is read when a
  // fit runs, so a fit asked for as the drawer opens keeps the marks in view.
  const panelInsetNow = useRef(panelInset);
  useEffect(() => {
    panelInsetNow.current = panelInset;
  }, [panelInset]);
  const fitRoomNow = useRef(fitRoom);
  useEffect(() => {
    fitRoomNow.current = fitRoom;
  }, [fitRoom]);

  // The marks and the plan's routed track are one frame (SCRUM-1457).
  const fitFrame = () => [
    ...drawn.current,
    ...trackNow.current.map((point) => ({
      name: "",
      latitude: point.latitude,
      longitude: point.longitude,
    })),
  ];

  useEffect(() => {
    if (fitToken === 0) {
      return;
    }
    trace("fit:request", {
      token: fitToken,
      marks: drawn.current.length,
      fitter: fitter.current !== null,
      drawn: hasDrawn.current,
      panelInset: panelInsetNow.current,
    });
    fitter.current?.fit(fitFrame(), panelInsetNow.current, fitRoomNow.current);
    // `fitFrame` reads the refs, and the token is the whole reason to fit.
  }, [fitToken]);

  // A plan that arrives, opens from the saved list or is replanned gets a fit of its own, so the
  // track and every mark stay clear of the cards (SCRUM-1457).
  const lastPlanFit = useRef(planFitToken);
  useEffect(() => {
    if (planFitToken === null || planFitToken === lastPlanFit.current) {
      lastPlanFit.current = planFitToken;
      return;
    }
    lastPlanFit.current = planFitToken;
    fitter.current?.fit(fitFrame(), panelInsetNow.current, fitRoomNow.current);
  }, [planFitToken]);

  // Opening Plan Results shrinks the visible map; the fit runs again with the panel's width.
  const panelWasOpen = useRef(panelOpen);
  useEffect(() => {
    if (panelOpen && !panelWasOpen.current) {
      fitter.current?.fit(fitFrame(), panelInsetNow.current, fitRoomNow.current);
    }
    panelWasOpen.current = panelOpen;
  }, [panelOpen]);

  // The chart sits in a layer whose size follows the drawers, the panels and the window, and
  // MapLibre only listens to the last of those on its own (SCRUM-814).
  useEffect(() => {
    const element = container.current;
    const instance = map.current;
    if (!element || !instance) {
      return;
    }
    return watchChartResize(element, instance);
  }, []);

  const editedWaypoint =
    editingWaypoint === null
      ? null
      : (visibleWaypoints.find((waypoint) => waypoint.id === editingWaypoint) ?? null);

  // The map only ever renders inside `RunPage`'s fixed chart layer, so the height that layer used
  // to force through a descendant selector is the height written here.
  return (
    <div className="flex h-full flex-col gap-2">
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
        <ChartTilesNotice
          drawn={tilesDrawn}
          failed={tilesFailed}
          hasCourse={course.length > 0}
          source={chartBase(chart).label}
        />
      )}
      {failedOverlays
        .filter((overlay) => overlays.includes(overlay))
        .map((overlay) => (
          <ChartOverlayNotice key={overlay} message={overlayNotice(overlay)} />
        ))}
      <MapControls
        view={view}
        onZoomIn={() => map.current?.zoomIn()}
        onZoomOut={() => map.current?.zoomOut()}
        onResetBearing={() => map.current?.resetNorthPitch()}
        panelOpen={panelOpen}
        panelWidth={panelInset}
      />
      <MapPicking picking={picking} />
      {editing !== null && course[editing] ? (
        <MarkModalHost
          index={editing}
          frame={frames[editing]}
          waypoint={course[editing]}
          finding={staleFindings ? null : findingForMark(findings, editing, frames[editing])}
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
      <MapMoving frame={moving === null ? null : frames[moving]} />
      {editedWaypoint === null ? null : (
        <WaypointDialog
          waypoint={editedWaypoint}
          onSave={(moved) => {
            lockWaypointAt.current?.(editedWaypoint.id, moved);
            setEditingWaypoint(null);
          }}
          onConvert={() => {
            convertWaypointAt.current?.(editedWaypoint);
            setEditingWaypoint(null);
          }}
          onDelete={() => {
            deleteWaypointAt.current?.(editedWaypoint);
            setEditingWaypoint(null);
          }}
          onCancel={() => setEditingWaypoint(null)}
        />
      )}
      <ChartCredit
        credits={chartCredits(chart, overlays)}
        panelOpen={panelOpen}
        panelWidth={panelInset}
      />
      {/* No list of the marks floats over the chart (SCRUM-812), and the course panel no longer
          renders one either (SCRUM-819): the marks are on the chart, numbered, with a symbol that
          says what each one carries, and a click opens the one modal that edits a mark. */}
    </div>
  );
}
