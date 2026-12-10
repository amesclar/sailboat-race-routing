import { beforeEach, describe, expect, it } from "vitest";

import {
  DEFAULT_WEATHER_LAYER,
  WEATHER_LAYER_KEY,
  WEATHER_LAYERS,
  loadWeatherLayer,
  saveWeatherLayer,
  weatherLayerOf,
} from "./weatherLayer";

beforeEach(() => {
  window.localStorage.clear();
});

describe("the bar's weather layer", () => {
  it("opens on wind", () => {
    expect(loadWeatherLayer()).toBe(DEFAULT_WEATHER_LAYER);
    expect(DEFAULT_WEATHER_LAYER).toBe("wind");
  });

  it("keeps the layer the crew chose", () => {
    saveWeatherLayer("waves");

    expect(window.localStorage.getItem(WEATHER_LAYER_KEY)).toBe("waves");
    expect(loadWeatherLayer()).toBe("waves");
  });

  it("ignores a stored value that is not a layer", () => {
    window.localStorage.setItem(WEATHER_LAYER_KEY, "north");

    expect(loadWeatherLayer()).toBe("wind");
  });

  it("opens on wind when the store cannot be read or written", () => {
    const refuse = () => {
      throw new Error("the store is blocked");
    };
    const held = Object.getOwnPropertyDescriptor(window, "localStorage");

    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: { getItem: refuse, setItem: refuse, clear: refuse },
    });
    try {
      expect(loadWeatherLayer()).toBe("wind");
      expect(() => saveWeatherLayer("current")).not.toThrow();
    } finally {
      if (held) {
        Object.defineProperty(window, "localStorage", held);
      }
    }
  });

  it("says what the chart draws, in words with no ticket key in them", () => {
    expect(WEATHER_LAYERS.map((layer) => layer.label)).toEqual(["Wind", "Current", "Waves"]);
    for (const layer of WEATHER_LAYERS) {
      // The picker changes nothing yet, so it says so and says what is drawn instead (SCRUM-740).
      expect(layer.notWired).toContain("this picker does not change");
      // A key in the words goes stale the moment the work lands, so none is there (SCRUM-740).
      expect(layer.notWired).not.toMatch(/SCRUM-\d+/);
    }
  });

  it("answers one layer's entry, and wind for a value it does not hold", () => {
    expect(weatherLayerOf("current").label).toBe("Current");
    expect(weatherLayerOf("spray" as never).label).toBe("Wind");
  });
});
