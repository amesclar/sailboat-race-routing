import { describe, expect, it } from "vitest";

import type { CourseImport } from "./api";
import { type Row, placed, placedRows, rowsFrom } from "./intakeRows";

const IMPORTED: CourseImport = {
  course: { id: 21, leg_id: 5, kind: "official", version: 1, marks: [] },
  marks: [
    {
      name: "Start",
      latitude: 47.28,
      longitude: -122.44,
      rounding: "port",
      source_quote: "SI 7.1.1.2: the start is between the committee boat and the pin.",
    },
    {
      name: "Allen Shoal",
      latitude: null,
      longitude: null,
      rounding: null,
      source_quote: "SI 7.1.1.4: leave Allen Shoal to starboard.",
    },
  ],
  unplaced: ["Allen Shoal"],
  checks: [],
};

function row(change: Partial<Row> = {}): Row {
  return {
    name: "Start",
    latitude: "47.28",
    longitude: "-122.44",
    rounding: "port",
    source: "SI 7.1.1.2",
    placeId: null,
    unplaceable: false,
    reason: "",
    ...change,
  };
}

describe("intakeRows", () => {
  it("turns an import's marks into the fields a crew edits, keeping each quote", () => {
    const rows = rowsFrom(IMPORTED);

    expect(rows[0]).toEqual({
      name: "Start",
      latitude: "47.28",
      longitude: "-122.44",
      rounding: "port",
      source: "SI 7.1.1.2: the start is between the committee boat and the pin.",
      placeId: null,
      unplaceable: false,
      reason: "",
    });
    expect(rows[1].latitude).toBe("");
    expect(rows[1].longitude).toBe("");
    expect(rows[1].rounding).toBe("");
  });

  it("reads a placed row as numbers, and a row with no printed position as nothing", () => {
    expect(placed(row())).toEqual({ name: "Start", latitude: 47.28, longitude: -122.44 });
    expect(placed(row({ latitude: "", longitude: "" }))).toBeNull();
    expect(placed(row({ latitude: "north", longitude: "-122.44" }))).toBeNull();
  });

  it("leaves out a row the crew says cannot be placed, whatever it holds", () => {
    expect(placed(row({ unplaceable: true }))).toBeNull();
    expect(placedRows([row({ unplaceable: true })])).toEqual([]);
  });

  it("makes the waypoint list from the placed rows, in their order", () => {
    expect(
      placedRows([
        row(),
        row({ name: "Allen Shoal", latitude: "", longitude: "" }),
        row({ name: "Finish", latitude: "47.4", longitude: "-122.5", rounding: "none" }),
      ]),
    ).toEqual([
      { name: "Start", latitude: 47.28, longitude: -122.44 },
      { name: "Finish", latitude: 47.4, longitude: -122.5 },
    ]);
  });
});
