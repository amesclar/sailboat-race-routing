// When the chart may be moved (SCRUM-789, SCRUM-814). MapLibre accepts a camera move at any time,
// but one asked for while the style is still loading lands on a map that is not drawing yet: the
// crew sees an empty chart, and by the time the coastline arrives the view is wherever the map was
// constructed — the default centre. So the rule is "fit now if the map can take it, otherwise fit
// the moment it can". It lives here, away from WebGL, so a test can drive it.

import { courseBounds, type CourseBounds, type Waypoint } from "./waypoints";

/**
 * What a fit asks for: the outermost marks stay clear of the edges, and a course that would fit
 * inside a few streets of water stops short of the maximum zoom instead of racing to it.
 */
export const FIT_OPTIONS = { padding: 48, maxZoom: 14, duration: 0 } as const;

/** The part of a MapLibre map a fit needs, so anything with the same shape can stand in for it. */
export interface FitTarget {
  isStyleLoaded(): boolean;
  fitBounds(bounds: CourseBounds, options: typeof FIT_OPTIONS): void;
  once(event: "load", listener: () => void): void;
}

export interface CourseFitter {
  /** Fit the chart to the whole course, now or as soon as the map can take the move. */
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
      if (map.isStyleLoaded()) {
        map.fitBounds(bounds, FIT_OPTIONS);
        return;
      }
      pending = bounds;
      if (waiting) {
        return;
      }
      waiting = true;
      map.once("load", () => {
        waiting = false;
        apply();
      });
    },
  };
}
