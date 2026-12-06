import { describe, expect, it } from "vitest";

import { CLASS_BOAT, classFirst } from "./boats";

const J120 = { id: 1, name: "J/120" };
const MARGARET = { id: 2, name: "Margaret II" };
const SMALL = { id: 3, name: "J/111" };

describe("boats", () => {
  it("leads with the class boat even when the API answered it last", () => {
    expect(classFirst([MARGARET, SMALL, J120]).map((boat) => boat.name)).toEqual([
      CLASS_BOAT,
      "J/111",
      "Margaret II",
    ]);
  });

  it("orders the other boats by name and leaves the array it was given alone", () => {
    const given = [MARGARET, SMALL];
    expect(classFirst(given).map((boat) => boat.name)).toEqual(["J/111", "Margaret II"]);
    expect(given.map((boat) => boat.name)).toEqual(["Margaret II", "J/111"]);
  });

  it("keeps a name that only starts with the class boat ahead of the rest", () => {
    const named = { id: 4, name: "J/120 Margaret II" };
    expect(classFirst([MARGARET, named]).map((boat) => boat.id)).toEqual([4, 2]);
  });
});
