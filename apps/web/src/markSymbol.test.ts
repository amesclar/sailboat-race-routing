import { describe, expect, it } from "vitest";

import { SYMBOL_KEY, WAYPOINT_KEY, markSymbol, markTooltip, sidePlacement } from "./markSymbol";
import type { Waypoint } from "./waypoints";

const mark: Waypoint = { name: "Peapod Rocks", latitude: 47.3412, longitude: -122.5127 };

describe("markSymbol", () => {
  it("gives a round mark with no side a neutral circle", () => {
    expect(markSymbol(mark)).toMatchObject({
      role: "round",
      glyph: "circle",
      tone: "plain",
      comment: false,
      meaning: "no constraint or comment",
    });
  });

  it("gives round-to-port a red triangle and round-to-starboard a green square", () => {
    expect(markSymbol({ ...mark, rounding: "port" })).toMatchObject({
      role: "round",
      glyph: "triangle",
      tone: "port",
      meaning: "keep to port",
    });
    expect(markSymbol({ ...mark, rounding: "starboard" })).toMatchObject({
      role: "round",
      glyph: "square",
      tone: "starboard",
      meaning: "keep to starboard",
    });
  });

  it("adds a comment badge without changing the side's shape", () => {
    expect(markSymbol({ ...mark, note: "tide rips here" })).toMatchObject({
      glyph: "circle",
      comment: true,
      meaning: "has a comment",
    });
    expect(markSymbol({ ...mark, rounding: "port", note: "tide rips here" })).toMatchObject({
      glyph: "triangle",
      comment: true,
      meaning: "keep to port",
    });
    // A note that is only whitespace is no comment.
    expect(markSymbol({ ...mark, note: "   " })).toMatchObject({
      glyph: "circle",
      comment: false,
      meaning: "no constraint or comment",
    });
  });

  it("draws the start, finish and log roles with their own line symbols", () => {
    expect(markSymbol({ ...mark, role: "start", name: "Start - Deception Pass" })).toMatchObject({
      role: "start",
      glyph: "start",
      meaning: "start line",
    });
    expect(markSymbol({ ...mark, role: "finish", name: "Finish" })).toMatchObject({
      role: "finish",
      glyph: "finish",
      meaning: "finish line",
    });
    expect(markSymbol({ ...mark, role: "log", name: "Halfway line" })).toMatchObject({
      role: "log",
      glyph: "log",
      meaning: "log line",
    });
  });

  it("reads a role from the mark's name or comment when the field is absent", () => {
    expect(markSymbol({ ...mark, name: "Start - Lydia Shoal" })).toMatchObject({
      role: "start",
      glyph: "start",
    });
    expect(markSymbol({ ...mark, name: "Finish off Mosquito Pass" })).toMatchObject({
      role: "finish",
      glyph: "finish",
    });
    expect(markSymbol({ ...mark, note: "This is a time to log" })).toMatchObject({
      role: "log",
      glyph: "log",
    });
  });

  it("keeps the legacy print shape and side fields until T7", () => {
    expect(markSymbol({ ...mark, rounding: "port" })).toMatchObject({
      shape: "diamond",
      side: "P",
    });
    expect(markSymbol({ ...mark, rounding: "starboard" })).toMatchObject({
      shape: "diamond",
      side: "S",
    });
    expect(markSymbol({ ...mark, note: "tide rips here" })).toMatchObject({ shape: "square" });
  });

  it("says on hover what the modal says: the mark, its side and its position (SCRUM-849)", () => {
    expect(markTooltip({ ...mark, rounding: "port" }, "WP02")).toEqual({
      heading: "WP02 Peapod Rocks",
      side: "keep to port",
      position: "47.3412, -122.5127",
    });
    expect(markTooltip(mark, "WP01").side).toBe("no constraint or comment");
  });

  it("draws the side's letter on the side it names for the print", () => {
    expect(sidePlacement("P")).toBe("left");
    expect(sidePlacement("S")).toBe("right");
    expect(sidePlacement("")).toBe("none");
  });

  it("lists every mark symbol and plan waypoint symbol in the keys", () => {
    expect(SYMBOL_KEY.map((entry) => entry.glyph)).toEqual([
      "triangle",
      "square",
      "circle",
      "start",
      "finish",
      "log",
      "circle",
    ]);
    expect(SYMBOL_KEY.some((entry) => entry.comment === true)).toBe(true);
    expect(WAYPOINT_KEY.map((entry) => entry.kind)).toEqual(["waypoint", "sail_change", "lock"]);
  });
});
