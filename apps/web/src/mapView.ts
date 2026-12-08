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

/**
 * What a fit asks for: the outermost marks stay clear of the edges, and a course that would fit
 * inside a few streets of water stops short of the maximum zoom instead of racing to it.
 */
export const FIT_OPTIONS = { padding: 48, maxZoom: 14, duration: 0 } as const;

/** The part of a MapLibre map a fit needs, so anything with the same shape can stand in for it. */
export interface FitTarget {
  /** True once the chart has drawn its style at least once: a camera move now is visible. */
  isReady(): boolean;
  fitBounds(bounds: CourseBounds, options: typeof FIT_OPTIONS): void;
  /** Call the listener when the style has loaded; not called again afterwards. */
  whenReady(listener: () => void): void;
}

/**
 * True when a click arrived from a mark's own element (SCRUM-824).
 *
 * MapLibre builds its `click` from the canvas, but a browser can report the marker's element as the
 * target of the same gesture — and when a marker is dragged, its own click and the map's can both
 * arrive. The mark carries its index in `data-mark-index`, so the water handler tells the two apart
 * by what was hit rather than by how many milliseconds ago the mark was clicked.
 */
export function isMarkClick(target: EventTarget | null): boolean {
  return target instanceof Element && target.closest("[data-mark-index]") !== null;
}

export interface CourseFitter {
  /** Fit the chart to the whole course, now or as soon as the chart can take the move. */
  fit(course: Waypoint[]): void;
}

/**
 * One fitter per map. It holds at most one waiting fit: a second import before the chart is ready
 * replaces the first, because a fit is about the course that is drawn, and that is the later one.
 */
export function courseFitter(map: FitTarget): CourseFitter {
  let pending: CourseBounds | null = null;
  let waiting = false;

  const apply = () => {
    const bounds = pending;
    pending = null;
    if (bounds !== null) {
      map.fitBounds(bounds, FIT_OPTIONS);
    }
  };

  return {
    fit(course) {
      const bounds = courseBounds(course);
      if (bounds === null) {
        return;
      }
      if (map.isReady()) {
        map.fitBounds(bounds, FIT_OPTIONS);
        return;
      }
      pending = bounds;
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
