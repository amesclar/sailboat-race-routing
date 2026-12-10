import { describe, expect, it } from "vitest";

import { barbFeathers, bearingText, cardinalOf, spokenBearing } from "./bearings";

describe("bearings", () => {
  it("prints whole degrees zero-padded to three", () => {
    expect(bearingText(45, "degrees")).toBe("045°");
    expect(bearingText(7.4, "degrees")).toBe("007°");
    expect(bearingText(359.6, "degrees")).toBe("360°");
  });

  it("names the nearest compass point", () => {
    expect(cardinalOf(0)).toBe("N");
    expect(cardinalOf(44)).toBe("NE");
    expect(cardinalOf(202.5)).toBe("SSW");
    expect(cardinalOf(-90)).toBe("W");
    expect(cardinalOf(720)).toBe("N");
  });

  it("says a direction the chosen way", () => {
    expect(bearingText(202.5, "cardinal")).toBe("SSW");
    expect(bearingText(202.5, "barbs")).toBe("");
    expect(spokenBearing(202.5, "barbs")).toBe("203°, SSW");
  });

  it("counts a barb's feathers by speed, in fives", () => {
    expect(barbFeathers(2)).toEqual({ pennants: 0, full: 0, half: 0, calm: true });
    expect(barbFeathers(3)).toEqual({ pennants: 0, full: 0, half: 1, calm: false });
    expect(barbFeathers(12)).toEqual({ pennants: 0, full: 1, half: 0, calm: false });
    expect(barbFeathers(15)).toEqual({ pennants: 0, full: 1, half: 1, calm: false });
    expect(barbFeathers(55)).toEqual({ pennants: 1, full: 0, half: 1, calm: false });
    expect(barbFeathers(70)).toEqual({ pennants: 1, full: 2, half: 0, calm: false });
  });
});
