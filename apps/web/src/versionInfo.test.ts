import { describe, expect, it } from "vitest";

import { versionBlock } from "./versionInfo";

// One fixed stamp, page, boat, zoom, timezone and browser: the block is text, so it is asserted as
// text (SCRUM-680). Anything the test does not pass is read from the browser, which jsdom has.
const FACTS = {
  page: "the run page",
  boat: "J/120 - Margaret II",
  zoom: 10,
  timezone: "America/Los_Angeles",
  userAgent: "Mozilla/5.0 (Macintosh) Chrome/138.0.0.0",
};

describe("versionBlock", () => {
  it("writes one line per field, the build first and no blank lines", () => {
    expect(versionBlock("0.1.22-fc5f81b", FACTS).split("\n")).toEqual([
      "Sailboat race routing: v0.1.22-fc5f81b",
      "Page: the run page, boat J/120 - Margaret II",
      "Map zoom: 10",
      "Timezone: America/Los_Angeles",
      "Browser: Mozilla/5.0 (Macintosh) Chrome/138.0.0.0",
    ]);
  });

  it("leaves the map line out while the chart has not settled", () => {
    const block = versionBlock("0.1.22-fc5f81b", { ...FACTS, zoom: null });

    expect(block).not.toContain("Map zoom");
    // The page line still names the screen and the boat, so nothing looks truncated.
    expect(block).toContain("Page: the run page, boat J/120 - Margaret II");
  });

  it("names the page alone when no boat is chosen", () => {
    const block = versionBlock("0.1.22-fc5f81b", { ...FACTS, boat: undefined });

    expect(block).toContain("Page: the run page\n");
  });

  it("clips the browser to the length a report accepts, and says unknown when it has none", () => {
    const long = "x".repeat(400);
    expect(versionBlock("0.1.22-fc5f81b", { ...FACTS, userAgent: long })).toContain(
      `Browser: ${"x".repeat(200)}`,
    );
    expect(versionBlock("0.1.22-fc5f81b", { ...FACTS, userAgent: "" })).toContain(
      "Browser: unknown",
    );
  });
});
