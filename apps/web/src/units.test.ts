import { describe, expect, it } from "vitest";

import {
  convertLength,
  distanceValue,
  formatDepth,
  formatDistance,
  formatLength,
  formatSpeed,
  formatSpeedCompact,
  lengthInMetres,
  lengthLabel,
  lengthValue,
  speedValue,
} from "./units";

describe("units", () => {
  it("reads a length in metres or feet and posts metres", () => {
    expect(lengthLabel("m")).toBe("m");
    expect(lengthLabel("ft")).toBe("ft");
    expect(lengthValue(12.09, "m")).toBeCloseTo(12.09, 6);
    expect(lengthValue(12.09, "ft")).toBeCloseTo(39.6653543, 6);
    expect(lengthInMetres(39.6653543, "ft")).toBeCloseTo(12.09, 6);
    expect(formatLength(12.09, "m")).toBe("12.09 m");
    expect(formatLength(12.09, "ft")).toBe("39.67 ft");
    expect(formatDepth(2.13, "ft")).toBe("6.99 ft");
  });

  it("moves a typed length between the units at the two decimals the form shows", () => {
    expect(convertLength("12.09", "m", "ft")).toBe("39.67");
    expect(convertLength("39.67", "ft", "m")).toBe("12.09");
    expect(convertLength("", "m", "ft")).toBe("");
    expect(convertLength("nope", "m", "ft")).toBe("nope");
  });

  it("converts a speed out of knots with wind-map's factors", () => {
    expect(speedValue(10, "kn")).toBeCloseTo(10, 6);
    expect(speedValue(10, "km/h")).toBeCloseTo(18.52, 6);
    expect(speedValue(10, "mph")).toBeCloseTo(11.5078, 6);
    expect(speedValue(10, "m/s")).toBeCloseTo(5.14444, 6);
    expect(formatSpeed(12.84, "kn", 1)).toBe("12.8 kn");
    expect(formatSpeed(12.84, "km/h", 1)).toBe("23.8 km/h");
    expect(formatSpeed(7.4, "kn")).toBe("7.40 kn");
    // A label that showed the bare number keeps it: "12 kn", not "12.00 kn".
    expect(formatSpeedCompact(12, "kn")).toBe("12 kn");
    expect(formatSpeedCompact(12.5, "km/h")).toBe("23.15 km/h");
  });

  it("converts a distance out of nautical miles", () => {
    expect(distanceValue(1, "nm")).toBeCloseTo(1, 6);
    expect(distanceValue(1, "mi")).toBeCloseTo(1.1507794, 6);
    expect(distanceValue(1, "km")).toBeCloseTo(1.852, 6);
    expect(formatDistance(12.345, "nm")).toBe("12.35 nm");
    expect(formatDistance(12.345, "mi")).toBe("14.21 mi");
    expect(formatDistance(12.345, "km")).toBe("22.86 km");
  });
});
