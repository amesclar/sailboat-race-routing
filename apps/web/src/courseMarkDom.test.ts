import { describe, expect, it } from "vitest";

import {
  findingElement,
  markElement,
  placeMarkerElement,
  waypointElement,
} from "./courseMarkDom";
import type { PlanWaypoint } from "./waypoints";
import type { ValidationFinding } from "./validation";

const mark = {
  name: "Peapod Rocks",
  latitude: 47.34125,
  longitude: -122.51275,
  rounding: "port" as const,
};

const blocking: ValidationFinding = {
  level: "blocking",
  code: "crosses_land",
  message: "the route crosses land",
  latitude: 48.4,
  longitude: -122.6,
  subject: "the leg from WP01 to WP02",
  waypoint: "WP02",
  evidence: "the land grid, 1 km",
};

describe("markElement", () => {
  it("says the mark's frame, name, side and position in one accessible name", () => {
    const element = markElement(mark, "WP02", false);

    expect(element.tagName).toBe("BUTTON");
    expect(element.getAttribute("aria-label")).toBe(
      "WP02 Peapod Rocks — keep to port, 47.34125, -122.51275",
    );
    expect(element.textContent).toContain("WP02");
    expect(element.textContent).toContain("keep to port");
    expect(element.textContent).toContain("47.34125, -122.51275");
  });

  it("draws a red triangle for port, a green square for starboard and a circle with no side", () => {
    const port = markElement(mark, "WP02", false);
    const starboard = markElement({ ...mark, rounding: "starboard" }, "WP03", false);
    const neutral = markElement({ ...mark, rounding: "none" }, "WP04", false);

    expect(port.dataset.glyph).toBe("triangle");
    expect(port.querySelector('[data-glyph="triangle"]')?.className).toContain("bg-[#d64545]");
    expect(starboard.dataset.glyph).toBe("square");
    expect(starboard.querySelector('[data-glyph="square"]')?.className).toContain("bg-good");
    expect(neutral.dataset.glyph).toBe("circle");
    // The side is the shape now; no P/S side badge is drawn on the chart.
    expect(port.querySelector("[data-side]")).toBeNull();
  });

  // SCRUM-1391: the full leading-zero frame shows inside every round shape, not a clipped prefix.
  it("shows the full leading-zero frame on every round shape", () => {
    for (const [rounding, frame] of [
      ["port", "WP01"],
      ["starboard", "WP12"],
      ["none", "WP03"],
    ] as const) {
      const element = markElement({ ...mark, rounding }, frame, false);
      const shape = element.querySelector(`[data-glyph="${rounding === "port" ? "triangle" : rounding === "starboard" ? "square" : "circle"}"]`);
      expect(shape?.textContent).toBe(frame);
    }
  });

  it("draws the start, finish and log roles as line symbols", () => {
    const start = markElement({ ...mark, name: "Start - Deception Pass" }, "M01", false);
    const finish = markElement({ ...mark, name: "Finish line" }, "M05", false);
    const log = markElement({ ...mark, name: "Halfway", note: "This is a time to log" }, "M06", false);

    expect(start.dataset.glyph).toBe("start");
    expect(start.textContent).toContain("⚑");
    expect(start.textContent).toContain("Start");
    expect(start.textContent).toContain("M01");
    expect(finish.dataset.glyph).toBe("finish");
    expect(finish.textContent).toContain("🏁");
    expect(finish.textContent).toContain("Finish");
    expect(log.dataset.glyph).toBe("log");
    expect(log.textContent).toContain("◷");
    expect(log.textContent).toContain("Halfway");
  });

  it("adds an amber comment badge beside a commented mark without changing its shape", () => {
    const element = markElement({ ...mark, note: "tide rips here" }, "WP02", false);

    expect(element.dataset.glyph).toBe("triangle");
    const badge = element.querySelector('[data-comment-badge="true"]');
    expect(badge).not.toBeNull();
    expect(badge?.className).toContain("bg-warn-edge");
  });

  it("draws marker labels at the readable 0.72rem size (SCRUM-1461)", () => {
    const port = markElement(mark, "M02", false);
    const start = markElement({ ...mark, name: "Start" }, "M01", false);
    expect(port.querySelector('[data-glyph="triangle"]')?.className).toContain("text-[0.72rem]");
    expect(start.querySelector('[data-glyph="start"]')?.innerHTML).toContain("text-[0.72rem]");
  });

  it("rings only the mark the crew has selected", () => {
    expect(markElement(mark, "WP02", true).innerHTML).toContain("ring-2");
    expect(markElement(mark, "WP02", false).innerHTML).not.toContain("ring-2");
  });
});

describe("waypointElement", () => {
  const base: PlanWaypoint = {
    id: "wp1",
    latitude: 48.3,
    longitude: -122.4,
    kind: "tack",
    order: 1,
    user_moved: false,
  };

  it("draws a small circle with the waypoint's id for start, tack, gybe and user", () => {
    for (const kind of ["start", "tack", "gybe", "user"] as const) {
      const element = waypointElement({ ...base, kind });
      expect(element.dataset.waypointKind).toBe(kind);
      expect(element.textContent).toContain("wp1");
      expect(element.querySelector('[data-glyph="waypoint-circle"]')).not.toBeNull();
      expect(element.getAttribute("aria-label")).toContain("wp1");
    }
  });

  it("draws a star with the waypoint's id for a sail change", () => {
    const element = waypointElement({ ...base, id: "sc2", kind: "sail_change" });

    expect(element.dataset.waypointKind).toBe("sail_change");
    expect(element.textContent).toContain("★");
    expect(element.textContent).toContain("sc2");
  });

  it("draws the waypoint circle and sail-change star at the readable 0.72rem size (SCRUM-1461)", () => {
    const circle = waypointElement({ ...base, kind: "start" });
    const star = waypointElement({ ...base, id: "sc2", kind: "sail_change" });
    const locked = waypointElement({ ...base, kind: "user", user_moved: true });

    expect(circle.querySelector('[data-glyph="waypoint-circle"]')?.className).toContain(
      "text-[0.72rem]",
    );
    expect(star.firstElementChild?.className).toContain("text-[0.72rem]");
    expect(locked.querySelector('[data-lock-badge="true"]')?.className).toContain(
      "text-[0.65rem]",
    );
  });

  it("adds the lock glyph badge to a user-moved waypoint", () => {
    const element = waypointElement({ ...base, kind: "user", user_moved: true });

    expect(element.dataset.userMoved).toBe("true");
    expect(element.querySelector('[data-lock-badge="true"]')?.textContent).toContain("🔒");
    expect(element.getAttribute("aria-label")).toContain("locked");
  });
});

describe("findingElement", () => {
  it("names a blocking finding with the level's own mark and the evidence behind its title", () => {
    const element = findingElement(blocking, false);

    expect(element.textContent).toBe("×");
    expect(element.title).toContain("the route crosses land");
    expect(element.title).toContain("crosses_land");
    expect(element.getAttribute("aria-label")).toBe(element.title);
  });

  it("marks a warning apart from a blocking finding", () => {
    const element = findingElement({ ...blocking, level: "warning", code: "land_not_checked" }, true);

    expect(element.textContent).toBe("!");
    expect(element.title).toContain("land_not_checked");
    expect(element.className).toContain("ring-2");
  });
});

describe("placeMarkerElement", () => {
  it("shows the searched place's name over the precision its capture earned", () => {
    const element = placeMarkerElement("Bellingham", "about 12 m");

    expect(element.dataset.testid).toBe("place-marker");
    expect(element.textContent).toContain("Bellingham");
    expect(element.textContent).toContain("about 12 m");
  });
});
