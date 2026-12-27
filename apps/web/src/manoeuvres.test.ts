import { describe, expect, it } from "vitest";

import type { Manoeuvre, PlannedLeg } from "./api";
import {
  MANOEUVRE_STYLE,
  manoeuvreCounts,
  manoeuvreMarkElement,
  planManoeuvres,
} from "./manoeuvres";

function leg(index: number, manoeuvres?: Manoeuvre[]): PlannedLeg {
  return {
    index,
    from_waypoint: `WP0${index}`,
    to_waypoint: `WP0${index + 1}`,
    from_mark: "Start",
    to_mark: "Finish",
    bearing_deg: 0,
    distance_nm: 6,
    twa_deg: 30,
    tws_knots: 12,
    wind_from_deg: 0,
    current_set_deg: 0,
    current_drift_knots: 0,
    boat_speed_knots: 6,
    ground_speed_knots: 6,
    sail: "Genoa 2",
    outside_range: false,
    started_at: "2026-11-07T16:00:00Z",
    arrived_at: "2026-11-07T17:00:00Z",
    manoeuvres,
  };
}

const TACK: Manoeuvre = {
  kind: "tack",
  latitude: 48.31,
  longitude: -122.4,
  arrived_at: "2026-11-07T16:20:00Z",
};

const GYBE: Manoeuvre = {
  kind: "gybe",
  latitude: 48.32,
  longitude: -122.41,
  arrived_at: "2026-11-07T16:35:00Z",
};

describe("planManoeuvres", () => {
  it("lists every tack and gybe in leg order and names its leg (SCRUM-1124)", () => {
    const marks = planManoeuvres([leg(1, [TACK]), leg(2, [TACK, GYBE]), leg(3)]);

    expect(marks.map((mark) => [mark.leg, mark.kind])).toEqual([
      [1, "tack"],
      [2, "tack"],
      [2, "gybe"],
    ]);
  });

  it("returns nothing for a walked plan or a plan saved before the marks existed", () => {
    expect(planManoeuvres([leg(1), leg(2)])).toEqual([]);
    expect(planManoeuvres([])).toEqual([]);
  });
});

describe("manoeuvreCounts", () => {
  it("counts the tacks and the gybes apart", () => {
    expect(manoeuvreCounts([TACK, TACK, GYBE])).toEqual({ tacks: 2, gybes: 1 });
    expect(manoeuvreCounts([])).toEqual({ tacks: 0, gybes: 0 });
  });
});

describe("manoeuvreMarkElement", () => {
  it("draws a distinct mark and name for a tack and for a gybe", () => {
    const tack = manoeuvreMarkElement(TACK);
    const gybe = manoeuvreMarkElement(GYBE);

    expect(tack.dataset.manoeuvre).toBe("tack");
    expect(gybe.dataset.manoeuvre).toBe("gybe");
    expect(tack.textContent).toBe("T");
    expect(gybe.textContent).toBe("G");
    // The shape tells them apart without colour: a square for a tack, a round badge for a gybe.
    expect(tack.className).toContain(MANOEUVRE_STYLE.tack.shape);
    expect(gybe.className).toContain(MANOEUVRE_STYLE.gybe.shape);
    expect(tack.className).not.toBe(gybe.className);
    // The tooltip and the screen reader's name say what the letter and the shape mean.
    expect(tack.title).toMatch(/^Tack at \d{2}:\d{2}$/);
    expect(gybe.title).toMatch(/^Gybe at \d{2}:\d{2}$/);
    expect(tack.getAttribute("role")).toBe("img");
    expect(tack.getAttribute("aria-label")).toBe(tack.title);
  });
});
