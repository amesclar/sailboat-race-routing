// SCRUM-1269: the grid glyph images. jsdom cannot mount MapLibre, so the SVG shapes and the image
// keys the layer registers are checked here; the layer itself is a browser check.
import { describe, expect, it } from "vitest";

import type { WeatherGrid } from "./weatherGrid";
import { currentImageSvg, tierImagesFor, waveImageSvg, windImageSvg, windImagesFor } from "./weatherGridLayer";

const GRID: WeatherGrid = {
  hour: "2026-12-31T12:00:00Z",
  wind: {
    points: [
      { latitude: 48, longitude: -122, from_deg: 270, knots: 12 },
      { latitude: 48, longitude: -122.5, from_deg: 270, knots: 12.2 },
    ],
  },
  current: {
    stations: ["PUG1703"],
    points: [{ latitude: 48, longitude: -122, set_deg: 90, drift_knots: 0.8 }],
  },
  waves: {
    points: [{ latitude: 48, longitude: -122, height_m: 1.4, direction_deg: 200 }],
  },
  warnings: [],
};

describe("weatherGridLayer images (SCRUM-1269)", () => {
  it("draws the wind barb in the speed colour and the calm circle below 2 kn", () => {
    expect(windImageSvg(12)).toContain("<svg");
    expect(windImageSvg(12)).toContain("stroke-linecap");
    expect(windImageSvg(0)).toContain("<circle");
  });

  it("draws the current chevrons and the wave arrow with the tier colour", () => {
    expect(currentImageSvg("moderate")).toContain("#67e8f9");
    expect(waveImageSvg("moderate")).toContain("#38bdf8");
    expect(waveImageSvg("high")).toContain("#ef4444");
  });

  it("registers one wind image per speed bucket and one image per current and wave tier", () => {
    const wind = windImagesFor(GRID);
    expect(wind.map((image) => image.id)).toEqual(["weather-wind-12"]);
    expect(wind[0].layer).toBe("wind");
    const tiers = tierImagesFor(GRID);
    expect(tiers.map((image) => image.id)).toEqual([
      "weather-current-moderate",
      "weather-waves-moderate",
    ]);
    expect(tiers.map((image) => image.layer)).toEqual(["current", "waves"]);
  });
});
