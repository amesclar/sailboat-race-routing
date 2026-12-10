import { describe, expect, it } from "vitest";

import { CLASS_BOAT, boatLabel, classFirst } from "./boats";

describe("the boat list", () => {
  it("names a boat by its hull and then its name", () => {
    expect(boatLabel({ id: 1, name: "Margaret II", type: "J/120" })).toBe("J/120 - Margaret II");
  });

  it("reads the class hull for a boat saved without a type", () => {
    expect(boatLabel({ id: 1, name: "Margaret II" })).toBe(`${CLASS_BOAT} - Margaret II`);
    expect(boatLabel({ id: 1, name: "Margaret II", type: "  " })).toBe(
      `${CLASS_BOAT} - Margaret II`,
    );
  });

  it("puts the class boat first, by its type rather than its name", () => {
    const ordered = classFirst([
      { id: 3, name: "Ariel", type: "J/105" },
      { id: 2, name: "Margaret II", type: "J/120" },
      { id: 1, name: "Aurora" },
    ]);

    expect(ordered.map((boat) => boat.name)).toEqual(["Aurora", "Margaret II", "Ariel"]);
  });
});
