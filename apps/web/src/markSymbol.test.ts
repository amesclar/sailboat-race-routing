import { describe, expect, it } from "vitest";

import { SYMBOL_KEY, markSymbol, markTooltip, sidePlacement } from "./markSymbol";
import type { Waypoint } from "./waypoints";

const mark: Waypoint = { name: "Peapod Rocks", latitude: 47.3412, longitude: -122.5127 };

describe("markSymbol", () => {
  it("gives a plain mark a neutral circle", () => {
    expect(markSymbol(mark)).toEqual({
      flavour: "plain",
      shape: "circle",
      tone: "plain",
      side: "",
      meaning: "no constraint or comment",
    });
  });

  it("gives a constrained mark a diamond in the side's own colour, with the side on it", () => {
    expect(markSymbol({ ...mark, rounding: "port" })).toMatchObject({
      flavour: "constrained",
      shape: "diamond",
      tone: "port",
      side: "P",
    });
    expect(markSymbol({ ...mark, rounding: "starboard" })).toMatchObject({
      flavour: "constrained",
      shape: "diamond",
      tone: "starboard",
      side: "S",
    });
  });

  it("gives a commented mark a square", () => {
    expect(markSymbol({ ...mark, note: "tide rips here" })).toMatchObject({
      flavour: "commented",
      shape: "square",
      tone: "comment",
    });
  });

  it("lets the constraint win when a mark has both, and still counts an empty note as none", () => {
    expect(
      markSymbol({ ...mark, rounding: "port", note: "tide rips here" }),
    ).toMatchObject({ flavour: "constrained", shape: "diamond" });
    // A note that is only whitespace is no comment: the textarea's empties must not change a shape.
    expect(markSymbol({ ...mark, note: "   " })).toMatchObject({ flavour: "plain", shape: "circle" });
  });

  it("says on hover what the modal says: the mark, its side and its position (SCRUM-849)", () => {
    expect(markTooltip({ ...mark, rounding: "port" }, "WP02")).toEqual({
      heading: "WP02 Peapod Rocks",
      side: "keep to port",
      position: "47.3412, -122.5127",
    });
    // A plain mark says so rather than leaving the line out, so the tooltip keeps its shape.
    expect(markTooltip(mark, "WP01").side).toBe("no constraint or comment");
  });

  it("draws the side's letter on the side it names", () => {
    expect(sidePlacement("P")).toBe("left");
    expect(sidePlacement("S")).toBe("right");
    expect(sidePlacement("")).toBe("none");
  });

  it("keeps the three shapes distinct in the key", () => {
    expect(SYMBOL_KEY.map((entry) => entry.shape)).toEqual(["circle", "diamond", "square"]);
  });

  it("gives the key the same letter the chart's glyph carries (SCRUM-1017)", () => {
    expect(SYMBOL_KEY.map((entry) => entry.side)).toEqual(["", "P", ""]);
  });
});
