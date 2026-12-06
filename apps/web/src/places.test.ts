import { describe, expect, it } from "vitest";

import type { Place } from "./api";
import { PLACE_KINDS, matchesName, precisionLabel } from "./places";

function place(overrides: Partial<Place> = {}): Place {
  return {
    id: 1,
    venue: "Southern Sound Series",
    name: "Allen Shoal",
    code: "ALLENSHO",
    latitude: 47.4,
    longitude: -122.5,
    kind: "buoy",
    status: "captured",
    method: "coordinate",
    zoom: null,
    precision_m: 6.5,
    needs_review: false,
    captured_by: "crew",
    captured_at: "2026-12-05T00:00:00Z",
    aliases: ["Allen Shoal mark"],
    coordinate_decimal: "47.40000, -122.50000",
    coordinate_minutes: "47° 24.0000′ N 122° 30.0000′ W",
    ...overrides,
  };
}

describe("places", () => {
  it("matches a name or an alias, ignoring case and surrounding space", () => {
    expect(matchesName(place(), "Allen Shoal")).toBe(true);
    expect(matchesName(place(), "  allen shoal ")).toBe(true);
    expect(matchesName(place(), "ALLEN SHOAL MARK")).toBe(true);
    expect(matchesName(place(), "Allen")).toBe(false);
  });

  it("never matches an empty name, so a blank row is not offered a place", () => {
    expect(matchesName(place({ aliases: [] }), "   ")).toBe(false);
  });

  it("labels the precision a capture implies, or says it is unknown", () => {
    expect(precisionLabel(place())).toBe("±7 m");
    expect(precisionLabel(place({ precision_m: null }))).toBe("precision unknown");
    expect(precisionLabel(place({ precision_m: 226.4 }))).toBe("±226 m");
  });

  it("offers the kinds the server accepts", () => {
    expect(PLACE_KINDS).toContain("buoy");
    expect(PLACE_KINDS).toContain("gate centre");
    expect(new Set(PLACE_KINDS).size).toBe(PLACE_KINDS.length);
  });
});
