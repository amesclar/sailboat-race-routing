import { describe, expect, it } from "vitest";

import { courseFitter, FIT_OPTIONS, type FitTarget, isMarkClick } from "./mapView";
import type { CourseBounds, Waypoint } from "./waypoints";

describe("a click tells the mark from the water (SCRUM-824)", () => {
  it("knows a mark's element and anything inside it", () => {
    const mark = document.createElement("span");
    mark.dataset.markIndex = "2";
    const label = document.createElement("b");
    mark.append(label);
    document.body.append(mark);

    expect(isMarkClick(label)).toBe(true);
    expect(isMarkClick(mark)).toBe(true);
    expect(isMarkClick(document.body)).toBe(false);
    expect(isMarkClick(null)).toBe(false);
    expect(isMarkClick(new EventTarget())).toBe(false);
    mark.remove();
  });

  it("knows every chart marker, including waypoints, stars, findings and glyphs (SCRUM-1466)", () => {
    const marker = document.createElement("div");
    marker.dataset.mapMarker = "1";
    const star = document.createElement("span");
    star.textContent = "★";
    marker.append(star);
    document.body.append(marker);

    expect(isMarkClick(star)).toBe(true);

    const plain = document.createElement("div");
    plain.className = "maplibregl-marker";
    const glyph = document.createElement("span");
    plain.append(glyph);
    document.body.append(plain);

    expect(isMarkClick(glyph)).toBe(true);
    marker.remove();
    plain.remove();
  });
});

const COURSE: Waypoint[] = [
  { name: "Start", latitude: 47.28, longitude: -122.44 },
  { name: "Peapod Rocks", latitude: 47.5, longitude: -122.7 },
];
/** The box those two marks span, written out so the assertion does not reuse the code under test. */
const COURSE_BOX: CourseBounds = [
  [-122.7, 47.28],
  [-122.44, 47.5],
];

/** A map that records the camera moves it was asked for, and reports whether it has drawn yet. */
function standIn(ready: boolean) {
  const fits: { bounds: CourseBounds; options: typeof FIT_OPTIONS }[] = [];
  const listeners: (() => void)[] = [];
  let drawn = ready;
  const target: FitTarget = {
    isReady: () => drawn,
    fitBounds: (bounds, options) => {
      fits.push({ bounds, options });
    },
    whenReady: (listener) => {
      // A map that has already drawn does not replay its load, which is what a naive
      // `once("load")` got wrong: the fit was held for an event that had already passed.
      if (!drawn) {
        listeners.push(listener);
      }
    },
  };
  return {
    target,
    fits,
    /** The chart has drawn its style: what MapLibre does to whoever is waiting for it. */
    styleLoads: () => {
      drawn = true;
      for (const listener of listeners.splice(0)) {
        listener();
      }
    },
    listeners,
  };
}

describe("fitting the chart to a course", () => {
  it("moves a chart that has drawn, straight away", () => {
    const map = standIn(true);
    courseFitter(map.target).fit(COURSE);
    expect(map.fits).toEqual([{ bounds: COURSE_BOX, options: FIT_OPTIONS }]);
    expect(map.listeners).toHaveLength(0);
  });

  it("waits for a chart that has not drawn, then fits the course unchanged", () => {
    const map = standIn(false);
    courseFitter(map.target).fit(COURSE);
    // The crew's chart is still empty: nothing has been asked of the camera yet.
    expect(map.fits).toHaveLength(0);
    map.styleLoads();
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
    map.styleLoads();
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

  it("keeps fitting the course afterwards, without waiting again", () => {
    const map = standIn(false);
    const fitter = courseFitter(map.target);
    fitter.fit(COURSE);
    map.styleLoads();
    fitter.fit(COURSE);
    expect(map.fits).toHaveLength(2);
  });

  it("keeps the panel's width free on the right, so no mark opens under it (SCRUM-1039)", () => {
    const map = standIn(true);
    courseFitter(map.target).fit(COURSE, 420);
    expect(map.fits).toEqual([
      {
        bounds: COURSE_BOX,
        options: {
          ...FIT_OPTIONS,
          padding: { top: 48, bottom: 48, left: 48, right: 468 },
        },
      },
    ]);
  });

  it("holds the panel's width until a chart that has not drawn can take the fit", () => {
    const map = standIn(false);
    courseFitter(map.target).fit(COURSE, 300);
    expect(map.fits).toHaveLength(0);
    map.styleLoads();
    expect(map.fits).toHaveLength(1);
    expect(map.fits[0].options.padding).toEqual({ top: 48, bottom: 48, left: 48, right: 348 });
  });

  it("keeps room for the top bar, footer, cards and panel together (SCRUM-1457)", () => {
    const map = standIn(true);
    courseFitter(map.target).fit(COURSE, 400, { top: 72, bottom: 160, left: 380, right: 340 });
    expect(map.fits[0].options.padding).toEqual({
      top: 72,
      bottom: 160,
      left: 380,
      right: 740,
    });
  });

  it("asks nothing of a chart for an empty course", () => {
    const map = standIn(false);
    courseFitter(map.target).fit([]);
    expect(map.fits).toHaveLength(0);
    expect(map.listeners).toHaveLength(0);
  });
});
