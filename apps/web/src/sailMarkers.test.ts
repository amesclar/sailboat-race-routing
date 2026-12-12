import { describe, expect, it } from "vitest";

import {
  SAIL_MARKER_GAP_CLASS,
  sailChipTitle,
  sailChipText,
  sailElement,
  sailMarkerElement,
} from "./sailMarkers";
import type { SailChange } from "./printing";

const CHANGE: SailChange = {
  waypoint: "M2",
  mark: "Point Wilson",
  sail: "Jib",
  from: 4_800,
  latitude: 48.1,
  longitude: -122.8,
};

describe("the chart's sail-change chip", () => {
  it("names the sail and the minute it goes up", () => {
    expect(sailChipText(CHANGE)).toBe("▾ Jib · 1 h 20 min");
  });

  it("says the change in full for a tooltip and a screen reader", () => {
    expect(sailChipTitle(CHANGE)).toBe(
      "Sail changes to Jib, 1 h 20 min after the start, at Point Wilson",
    );
  });

  it("draws the print chip's box, in the plan's own words", () => {
    const element = sailElement(CHANGE);

    expect(element.textContent).toBe("▾ Jib · 1 h 20 min");
    expect(element.dataset.sailChange).toBe("Jib");
    expect(element.title).toBe(sailChipTitle(CHANGE));
    expect(element.getAttribute("role")).toBe("img");
    expect(element.getAttribute("aria-label")).toBe(sailChipTitle(CHANGE));
    expect(element.className).toContain("border-black");
    expect(element.className).toContain("bg-white");
  });

  it("reads a change at the start as minutes, not an empty hour", () => {
    expect(sailChipText({ ...CHANGE, from: 0 })).toBe("▾ Jib · 0 min");
  });

  it("holds the chip above the point it marks, so the track stays unbroken (SCRUM-1025)", () => {
    const holder = sailMarkerElement(CHANGE);

    // The chart anchors the holder's bottom edge at the change's point; the holder's own padding is
    // the gap the chip sits above, and the chip keeps every word it had.
    expect(holder.className).toContain(SAIL_MARKER_GAP_CLASS);
    expect(holder.dataset.sailMarker).toBe("Jib");
    expect(holder.textContent).toBe(sailChipText(CHANGE));
    expect(holder.children).toHaveLength(1);
  });
});
