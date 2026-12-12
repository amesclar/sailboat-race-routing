import { describe, expect, it } from "vitest";

import { lineFeature, trailOf } from "./courseLayers";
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

describe("lineFeature", () => {
  it("writes every point as longitude then latitude, the order a source reads", () => {
    expect(lineFeature([first, second]).geometry.coordinates).toEqual([
      [first.longitude, first.latitude],
      [second.longitude, second.latitude],
    ]);
  });
});
