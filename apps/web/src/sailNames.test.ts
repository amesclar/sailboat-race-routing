import { describe, expect, it } from "vitest";

import { KNOWN_SAILS, knownSail, nearestSail, sailNames, unknownSails } from "./sailNames";

describe("the sail names the plan can choose (SCRUM-1030)", () => {
  it("holds the crossover table's eight sails", () => {
    expect([...KNOWN_SAILS]).toEqual([
      "Mainsail",
      "Genoa 1",
      "Genoa 2",
      "Genoa 3",
      "Genoa 4",
      "Spinnaker light",
      "Spinnaker medium",
      "Spinnaker heavy",
    ]);
  });

  it("folds case and spacing, as the API's match does", () => {
    expect(knownSail("genoa1")).toBe("Genoa 1");
    expect(knownSail("  MAINSail ")).toBe("Mainsail");
    expect(knownSail("Genoa  4")).toBe("Genoa 4");
  });

  it("names the nearest sail for a crew's own word, and nothing when it is not close", () => {
    expect(nearestSail("J1")).toBe("Genoa 1");
    expect(nearestSail("j 3")).toBe("Genoa 3");
    expect(nearestSail("Genoa 2")).toBe("Genoa 2");
    expect(nearestSail("Code zero")).toBeNull();
  });

  it("reads an inventory as its names and names the ones the table lacks", () => {
    expect(sailNames(" Mainsail, J1, ,Spinnaker medium ")).toEqual([
      "Mainsail",
      "J1",
      "Spinnaker medium",
    ]);
    expect(unknownSails("Mainsail, J1, Code zero")).toEqual(["J1", "Code zero"]);
    expect(unknownSails("Mainsail, genoa 1")).toEqual([]);
  });
});
