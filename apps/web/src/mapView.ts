// When the chart may be moved (SCRUM-789, SCRUM-814). MapLibre accepts a camera move at any time,
// but one asked for while the style is still loading lands on a map that is not drawing yet: the
// crew sees an empty chart, and by the time the coastline arrives the view is wherever the map was
// constructed — the default centre. So the rule is "fit now if the chart has drawn its style,
// otherwise fit the moment it has". It lives here, away from WebGL, so a test can drive it.
//
// Readiness is the style's own `style.load`, not `isStyleLoaded()`: that one waits for every
// source to finish, so a chart whose external tiles are slow reports not-loaded for as long as they
// stream (SCRUM-789, second attempt — the first waited on an event that had already fired).

import { courseBounds, type CourseBounds, type Waypoint } from "./waypoints";

/**
 * Where the chart opens before a course gives it somewhere to look (SCRUM-738): the planner's own
 * water, and the point the conditions readout asks about until the view is moved.
 */
export const START_CENTRE: [number, number] = [-122.44, 47.28];

/** The room a fit keeps between the outermost marks and the chart's edge, in pixels. */
export const FIT_EDGE = 48;

/** Padding on each side of the chart, as MapLibre's `fitBounds` takes it. */
export type FitPadding = { top: number; bottom: number; left: number; right: number };

/**
 * What a fit asks for: the outermost marks stay clear of the edges, and a course that would fit
 * inside a few streets of water stops short of the maximum zoom instead of racing to it.
 */
export type FitOptions = {
  padding: number | FitPadding;
  maxZoom: number;
  duration: number;
};

export const FIT_OPTIONS: FitOptions = { padding: FIT_EDGE, maxZoom: 14, duration: 0 };

/**
 * The fit a panel asks for (SCRUM-1039): a drawer over the chart's right edge hides the last mark
 * of a course fitted to the whole chart. The drawer's own width, in pixels, is added to the right
 * edge so every mark stays on show; no panel keeps the plain fit, padding on all four sides.
 */
/**
 * Room kept for the page's chrome (SCRUM-1457): the top bar, the footer, the cards on the left and
 * the cards or panel on the right. Missing sides keep the plain FIT_EDGE.
 */
export type FitRoom = Partial<{ top: number; bottom: number; left: number; right: number }>;

export function fitOptions(panelInset = 0, room?: FitRoom): FitOptions {
  if (panelInset <= 0 && room === undefined) {
    return FIT_OPTIONS;
  }
  return {
    ...FIT_OPTIONS,
    padding: {
      top: room?.top ?? FIT_EDGE,
      bottom: room?.bottom ?? FIT_EDGE,
      left: room?.left ?? FIT_EDGE,
      right: (room?.right ?? FIT_EDGE) + panelInset,
    },
  };
}

/** The part of a MapLibre map a fit needs, so anything with the same shape can stand in for it. */
export interface FitTarget {
  /** True once the chart has drawn its style at least once: a camera move now is visible. */
  isReady(): boolean;
  fitBounds(bounds: CourseBounds, options: FitOptions): void;
  /** Call the listener when the style has loaded; not called again afterwards. */
  whenReady(listener: () => void): void;
}

/**
 * True when a click arrived from any chart marker's own element (SCRUM-824, SCRUM-1466).
 *
 * MapLibre builds its `click` from the canvas, but a browser can report the marker's element as the
 * target of the same gesture — and when a marker is dragged, its own click and the map's can both
 * arrive. Marks, waypoints, sail-change stars, findings, glyphs and the boat all carry
 * `data-map-marker` (MapLibre also adds the `maplibregl-marker` class), so the water handler tells
 * the two apart by what was hit: a click on any marker adds no waypoint and no mark.
 */
export function isMarkClick(target: EventTarget | null): boolean {
  return (
    target instanceof Element &&
    target.closest("[data-map-marker], [data-mark-index], [data-finding-index], .maplibregl-marker") !==
      null
  );
}

export interface CourseFitter {
  /**
   * Fit the chart to the whole course, now or as soon as the chart can take the move. A panel over
   * the chart's right edge leaves its width, in pixels, to keep clear (SCRUM-1039).
   */
  fit(course: Waypoint[], panelInset?: number, room?: FitRoom): void;
}

/**
 * One fitter per map. It holds at most one waiting fit: a second import before the chart is ready
 * replaces the first, because a fit is about the course that is drawn, and that is the later one.
 */
export function courseFitter(map: FitTarget): CourseFitter {
  // The fit waiting on the chart, with the room it was asked for: the panel's width is part of the
  // answer, and a chart that is still loading must not lose it.
  let pending: { bounds: CourseBounds; options: FitOptions } | null = null;
  let waiting = false;

  const apply = () => {
    const held = pending;
    pending = null;
    if (held !== null) {
      map.fitBounds(held.bounds, held.options);
    }
  };

  return {
    fit(course, panelInset = 0, room) {
      const bounds = courseBounds(course);
      if (bounds === null) {
        return;
      }
      const options = fitOptions(panelInset, room);
      if (map.isReady()) {
        map.fitBounds(bounds, options);
        return;
      }
      pending = { bounds, options };
      if (waiting) {
        return;
      }
      waiting = true;
      map.whenReady(() => {
        waiting = false;
        apply();
      });
    },
  };
}
