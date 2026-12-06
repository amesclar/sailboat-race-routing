import { afterEach, describe, expect, it, vi } from "vitest";

import {
  DEFAULT_SETTINGS,
  convertLength,
  inMetres,
  inUnits,
  lengthUnit,
  loadSettings,
  saveSettings,
} from "./settings";

const KEY = "sailboat-race-routing.settings";

afterEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe("settings", () => {
  it("reads metres until a choice is stored", () => {
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);
  });

  it("keeps the choice a reload would read", () => {
    saveSettings({ units: "imperial" });
    expect(window.localStorage.getItem(KEY)).toBe('{"units":"imperial"}');
    expect(loadSettings()).toEqual({ units: "imperial" });
  });

  it("falls back to metres for a stored value it cannot read", () => {
    window.localStorage.setItem(KEY, "not json");
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);

    window.localStorage.setItem(KEY, '{"units":"fathoms"}');
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);
  });

  it("keeps the page working when the browser blocks storage", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);

    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(() => saveSettings({ units: "imperial" })).not.toThrow();
  });

  it("reads a hull length in the chosen unit and posts metres", () => {
    expect(lengthUnit("metric")).toBe("m");
    expect(lengthUnit("imperial")).toBe("ft");
    expect(inUnits(12.09, "metric")).toBeCloseTo(12.09, 6);
    expect(inUnits(12.09, "imperial")).toBeCloseTo(39.6653543, 6);
    expect(inMetres(39.6653543, "imperial")).toBeCloseTo(12.09, 6);
  });

  it("moves a typed length between the units at the two decimals the form shows", () => {
    expect(convertLength("12.09", "metric", "imperial")).toBe("39.67");
    expect(convertLength("39.67", "imperial", "metric")).toBe("12.09");
    expect(convertLength("", "metric", "imperial")).toBe("");
    expect(convertLength("nope", "metric", "imperial")).toBe("nope");
  });
});
