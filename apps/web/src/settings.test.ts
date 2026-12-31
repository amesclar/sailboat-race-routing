import { afterEach, describe, expect, it, vi } from "vitest";

import {
  DEFAULT_SETTINGS,
  PRESET_UNITS,
  loadSettings,
  presetOf,
  saveSettings,
} from "./settings";

const KEY = "sailboat-race-routing.settings";

afterEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe("settings", () => {
  it("reads today's units until a choice is stored: metres, knots, nautical miles, metres", () => {
    expect(DEFAULT_SETTINGS).toEqual({
      units: { length: "m", speed: "kn", distance: "nm", depth: "m" },
      bearings: "degrees",
      panelWidth: null,
      overlays: ["depth", "seamarks"],
      weatherLayers: { wind: true, current: true, waves: true },
      weatherModel: null,
    });
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);
  });

  it("keeps the choice a reload would read, with the version that shaped it", () => {
    saveSettings({
      units: PRESET_UNITS.imperial,
      bearings: "cardinal",
      panelWidth: 604,
      overlays: ["seamarks"],
      weatherLayers: { wind: true, current: false, waves: true },
      weatherModel: "gfs_seamless",
    });
    expect(window.localStorage.getItem(KEY)).toBe(
      '{"version":7,"units":{"length":"ft","speed":"kn","distance":"nm","depth":"ft"},"bearings":"cardinal","panelWidth":604,"overlays":["seamarks"],"weatherLayers":{"wind":true,"current":false,"waves":true},"weatherModel":"gfs_seamless"}',
    );
    expect(loadSettings()).toEqual({
      units: PRESET_UNITS.imperial,
      bearings: "cardinal",
      panelWidth: 604,
      overlays: ["seamarks"],
      weatherLayers: { wind: true, current: false, waves: true },
      weatherModel: "gfs_seamless",
    });
  });

  it("opens a stored record from before the bearings choice in degrees", () => {
    window.localStorage.setItem(
      KEY,
      '{"version":2,"units":{"length":"ft","speed":"kn","distance":"nm","depth":"ft"}}',
    );
    expect(loadSettings()).toEqual({
      units: PRESET_UNITS.imperial,
      bearings: "degrees",
      panelWidth: null,
      overlays: ["depth", "seamarks"],
      weatherLayers: { wind: true, current: true, waves: true },
      weatherModel: null,
    });
  });

  it("opens a v6 record with Wind, Current and Waves all on", () => {
    window.localStorage.setItem(
      KEY,
      '{"version":6,"units":{"length":"m","speed":"kn","distance":"nm","depth":"m"},"bearings":"degrees","panelWidth":null,"overlays":["depth","seamarks"],"weatherGlyphs":false,"weatherModel":"gfs"}',
    );
    const settings = loadSettings();
    expect(settings.weatherLayers).toEqual({ wind: true, current: true, waves: true });
    expect(settings.weatherModel).toBe("gfs");
    expect(settings).not.toHaveProperty("weatherGlyphs");
  });

  it("falls back to degrees for a bearings value it does not know", () => {
    window.localStorage.setItem(
      KEY,
      '{"version":3,"units":{"length":"m","speed":"kn","distance":"nm","depth":"m"},"bearings":"rhumbs"}',
    );
    expect(loadSettings().bearings).toBe("degrees");
    expect(loadSettings().panelWidth).toBeNull();
  });

  it("opens a v1 imperial choice as feet and knots instead of resetting to metres", () => {
    window.localStorage.setItem(KEY, '{"units":"imperial"}');
    const settings = loadSettings();
    expect(settings.units).toEqual({ length: "ft", speed: "kn", distance: "nm", depth: "ft" });
    expect(presetOf(settings.units)).toBe("imperial");
  });

  it("opens a v1 metric choice as the nautical preset", () => {
    window.localStorage.setItem(KEY, '{"units":"metric"}');
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);
  });

  it("falls back to the default for a stored value it cannot read", () => {
    window.localStorage.setItem(KEY, "not json");
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);

    window.localStorage.setItem(KEY, '{"units":"fathoms"}');
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);

    window.localStorage.setItem(KEY, '{"version":2,"units":{"length":"fathoms"}}');
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);

    window.localStorage.setItem(
      KEY,
      '{"version":4,"units":{"length":"m","speed":"kn","distance":"nm","depth":"m"},"bearings":"degrees","panelWidth":"wide"}',
    );
    expect(loadSettings().panelWidth).toBeNull();
  });

  it("names the preset a record is, and none for a record that is no preset", () => {
    expect(presetOf(PRESET_UNITS.nautical)).toBe("nautical");
    expect(presetOf(PRESET_UNITS.metric)).toBe("metric");
    expect(presetOf(PRESET_UNITS.imperial)).toBe("imperial");
    expect(presetOf({ length: "ft", speed: "mph", distance: "mi", depth: "ft" })).toBeNull();
  });

  it("keeps the page working when the browser blocks storage", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);

    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(() =>
      saveSettings({ ...DEFAULT_SETTINGS, units: PRESET_UNITS.imperial }),
    ).not.toThrow();
  });
});
