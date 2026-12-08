import { describe, expect, it } from "vitest";

import { mapControlState, MAX_ZOOM, MIN_ZOOM } from "./mapCamera";

describe("the zoom buttons know the ends of the range (SCRUM-735)", () => {
  it("disables zoom in at the map's maximum and leaves zoom out live", () => {
    expect(mapControlState({ zoom: 22, minZoom: 2, maxZoom: 22 })).toMatchObject({
      canZoomIn: false,
      canZoomOut: true,
    });
  });

  it("disables zoom out at the map's minimum and leaves zoom in live", () => {
    expect(mapControlState({ zoom: 2, minZoom: 2, maxZoom: 22 })).toMatchObject({
      canZoomIn: true,
      canZoomOut: false,
    });
  });

  it("keeps both live between the ends, and defaults to MapLibre's own range", () => {
    expect(mapControlState({ zoom: 11 })).toMatchObject({
      canZoomIn: true,
      canZoomOut: true,
    });
    expect(mapControlState({ zoom: MIN_ZOOM })).toMatchObject({ canZoomOut: false });
    expect(mapControlState({ zoom: MAX_ZOOM })).toMatchObject({ canZoomIn: false });
  });

  it("does not call a rounding error a step", () => {
    expect(mapControlState({ zoom: 21.9995, maxZoom: 22 }).canZoomIn).toBe(false);
    expect(mapControlState({ zoom: 0.0005, minZoom: 0 }).canZoomOut).toBe(false);
  });
});

describe("the level between the buttons (SCRUM-735)", () => {
  it("prints the whole level wind-map prints, from a fractional camera", () => {
    expect(mapControlState({ zoom: 11.4 }).zoom).toBe(11);
    expect(mapControlState({ zoom: 11.6 }).zoom).toBe(12);
  });
});

describe("the compass appears only when there is a turn to reset (SCRUM-735)", () => {
  it("is hidden while the chart is north-up and flat", () => {
    expect(mapControlState({ zoom: 11 })).toMatchObject({ rotated: false, bearing: 0 });
  });

  it("appears on any bearing, and shows the needle's heading", () => {
    expect(mapControlState({ zoom: 11, bearing: 90 })).toMatchObject({
      rotated: true,
      bearing: 90,
    });
    expect(mapControlState({ zoom: 11, bearing: -30 }).bearing).toBe(330);
  });

  it("treats a full turn as north again", () => {
    expect(mapControlState({ zoom: 11, bearing: 360 }).rotated).toBe(false);
  });

  it("appears when the chart is pitched, even with no bearing", () => {
    expect(mapControlState({ zoom: 11, pitch: 35 })).toMatchObject({
      rotated: true,
      bearing: 0,
    });
  });
});
