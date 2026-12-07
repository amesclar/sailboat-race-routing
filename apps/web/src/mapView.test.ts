import { describe, expect, it } from "vitest";

import { courseFitter, FIT_OPTIONS, type FitTarget } from "./mapView";
import type { CourseBounds, Waypoint } from "./waypoints";

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 47.28, longitude: -122.44 },
  { name: "Peapod Rocks", latitude: 47.5, longitude: -122.7 },
];
/** The box those two marks span, written out so the assertion does not reuse the code under test. */
const COURSE_BOX: CourseBounds = [
  [-122.7, 47.28],
  [-122.44, 47.5],
];

/** A map that records the camera moves it was asked for, and reports whether it could take one. */
function standIn(styleLoaded: boolean) {
  const fits: { bounds: CourseBounds; options: typeof FIT_OPTIONS }[] = [];
  const listeners: (() => void)[] = [];
  let ready = styleLoaded;
  const target: FitTarget = {
    isStyleLoaded: () => ready,
    fitBounds: (bounds, options) => {
      fits.push({ bounds, options });
    },
    once: (_event, listener) => {
      listeners.push(listener);
    },
  };
  return {
    target,
    fits,
    /** The style has finished loading: what MapLibre does to whoever is waiting on `load`. */
    chartLoads: () => {
      ready = true;
      for (const listener of listeners.splice(0)) {
        listener();
      }
    },
    listeners,
  };
}

describe("fitting the chart to a course", () => {
  it("moves a chart that can take the move, straight away", () => {
    const map = standIn(true);
    courseFitter(map.target).fit(COURSE);
    expect(map.fits).toEqual([{ bounds: COURSE_BOX, options: FIT_OPTIONS }]);
    expect(map.listeners).toHaveLength(0);
  });

  it("waits for a chart that cannot, then fits the course unchanged", () => {
    const map = standIn(false);
    courseFitter(map.target).fit(COURSE);
    // The crew's chart is still empty: nothing has been asked of the camera yet.
    expect(map.fits).toHaveLength(0);
    map.chartLoads();
    expect(map.fits).toEqual([{ bounds: COURSE_BOX, options: FIT_OPTIONS }]);
  });

  it("fits the later course when a second import arrives before the chart is ready", () => {
    const map = standIn(false);
    const fitter = courseFitter(map.target);
    fitter.fit(COURSE);
    const further: Waypoint[] = [
      { name: "Start", latitude: 47.28, longitude: -122.44 },
      { name: "Anacortes", latitude: 48.51, longitude: -122.61 },
    ];
    fitter.fit(further);
    // One waiting fit, not two: the course on screen when the chart arrives is the second one.
    expect(map.listeners).toHaveLength(1);
    map.chartLoads();
    expect(map.fits).toEqual([
      {
        bounds: [
          [-122.61, 47.28],
          [-122.44, 48.51],
        ],
        options: FIT_OPTIONS,
      },
    ]);
  });

  it("asks nothing of a chart for an empty course", () => {
    const map = standIn(false);
    courseFitter(map.target).fit([]);
    expect(map.fits).toHaveLength(0);
    expect(map.listeners).toHaveLength(0);
  });
});
