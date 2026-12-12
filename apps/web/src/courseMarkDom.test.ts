import { describe, expect, it } from "vitest";

import { findingElement, markElement, placeMarkerElement } from "./courseMarkDom";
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

  it("draws the side's letter over the shape, so it is never hidden (SCRUM-1017)", () => {
    const element = markElement(mark, "WP02", false);
    const letter = [...element.querySelectorAll("span")].find(
      (span) => span.textContent === "P" && span.className.includes("absolute"),
    );

    expect(letter).toBeDefined();
    // The shape is painted first, so the letter is on top of it rather than behind it.
    const children = [...element.children];
    expect(children.indexOf(letter as Element)).toBeGreaterThan(
      children.findIndex((child) => child.className.includes("h-6")),
    );
    expect(markElement({ ...mark, rounding: "starboard" }, "WP03", false).textContent).toContain(
      "S",
    );
  });

  it("rings only the mark the crew has selected", () => {
    expect(markElement(mark, "WP02", true).innerHTML).toContain("ring-2");
    expect(markElement(mark, "WP02", false).innerHTML).not.toContain("ring-2");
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
