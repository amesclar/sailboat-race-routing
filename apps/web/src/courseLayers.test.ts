import { describe, expect, it } from "vitest";

import type maplibregl from "maplibre-gl";

import { drawLegStates, lineFeature, trailOf } from "./courseLayers";
import { LEG_STATES } from "./planStates";
import type { Boat } from "./timeline";

const first = { latitude: 48.5, longitude: -122.9 };
const second = { latitude: 48.6, longitude: -122.8 };

describe("trailOf", () => {
  it("leaves the sampled readings alone when there is no boat", () => {
    expect(trailOf(null, [first, second])).toEqual([first, second]);
  });

  it("puts the boat at the end of the line it just sailed", () => {
    const boat: Boat = {
      seconds: 3600,
      latitude: 48.55,
      longitude: -122.85,
      headingDeg: 90,
      reading: {} as Boat["reading"],
    };

    expect(trailOf(boat, [first])).toEqual([
      first,
      { latitude: boat.latitude, longitude: boat.longitude },
    ]);
  });
});

describe("drawLegStates", () => {
  /** A map that throws the way MapLibre does when a layer is added to a style still loading. */
  const chart = (loaded: boolean, sources: string[] = []) => {
    const made: string[] = [];
    const instance = {
      isStyleLoaded: () => loaded,
      getSource: (id: string) => (sources.includes(id) ? { setData: () => undefined } : undefined),
      getLayer: () => undefined,
      addSource: (id: string) => {
        if (!loaded) {
          throw new Error("Style is not done loading.");
        }
        made.push(id);
      },
      addLayer: () => {
        if (!loaded) {
          throw new Error("Style is not done loading.");
        }
      },
    };
    return { instance: instance as unknown as maplibregl.Map, made };
  };

  it("adds nothing and throws nothing before the style is loaded (SCRUM-1115)", () => {
    const { instance, made } = chart(false);

    expect(() => drawLegStates(instance, [], [])).not.toThrow();
    expect(made).toEqual([]);
  });

  it("adds one source per state once the style can take them", () => {
    // The chart adds these on each style load, so it asks for all three even with no plan yet.
    const { instance, made } = chart(true);

    drawLegStates(instance, [], []);

    expect(made).toEqual(LEG_STATES.map((state) => `plan-legs-${state}`));
  });
});

describe("lineFeature", () => {
  it("writes every point as longitude then latitude, the order a source reads", () => {
    expect(lineFeature([first, second]).geometry.coordinates).toEqual([
      [first.longitude, first.latitude],
      [second.longitude, second.latitude],
    ]);
  });
});
