import { describe, expect, it } from "vitest";

import {
  CLASS_BOAT,
  ORC_SEARCH_URL,
  boatLabel,
  boatLabels,
  classFirst,
  orcSearchNote,
  orcSearchTerms,
} from "./boats";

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

  it("sends a crew to ORC with the hull and the boat to search", () => {
    const boat = { id: 2, name: "Margaret II", type: "J/120" };
    expect(ORC_SEARCH_URL).toBe("https://sas.orc.org/");
    expect(orcSearchTerms(boat)).toEqual(["J/120", "Margaret II"]);
    const note = orcSearchNote(boat);
    expect(note).toContain("search J/120 and Margaret II");
    expect(note).toContain("import it with Import a table");
    // A boat saved without a hull still gives the class boat's name to search.
    expect(orcSearchTerms({ id: 3, name: "Aurora" })).toEqual([CLASS_BOAT, "Aurora"]);
  });
});
describe("two boats that would read the same (SCRUM-966)", () => {
  it("keeps every other row short and dates the pair", () => {
    const boats = [
      { id: 1, name: "Margaret II", type: "J/120", created_at: "2026-12-01T10:00:00Z" },
      { id: 2, name: "Margaret II", type: "J/120", created_at: "2026-12-09T10:00:00Z" },
      { id: 3, name: "Selkie", type: "Olson 25" },
    ];
    expect(boatLabels(boats)).toEqual([
      "J/120 - Margaret II — saved 2026-12-01",
      "J/120 - Margaret II — saved 2026-12-09",
      "Olson 25 - Selkie",
    ]);
  });

  it("leaves a lone boat alone, and one with no date is not given one", () => {
    expect(boatLabels([{ id: 1, name: "Margaret II", type: "J/120" }])).toEqual([
      "J/120 - Margaret II",
    ]);
    expect(
      boatLabels([
        { id: 1, name: "Margaret II", type: "J/120" },
        { id: 2, name: "Margaret II", type: "J/120" },
      ]),
    ).toEqual(["J/120 - Margaret II", "J/120 - Margaret II"]);
  });
});
