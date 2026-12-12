import { describe, expect, it } from "vitest";

import { viewportReport } from "./viewport";

/** The window facts a report reads, set outright: jsdom has no layout and a fixed screen. */
function viewport(
  inner: [number, number],
  ratio: number | undefined,
  screen: [number, number] | null,
) {
  Object.defineProperty(window, "innerWidth", { configurable: true, value: inner[0] });
  Object.defineProperty(window, "innerHeight", { configurable: true, value: inner[1] });
  Object.defineProperty(window, "devicePixelRatio", { configurable: true, value: ratio });
  Object.defineProperty(window, "screen", {
    configurable: true,
    value: screen === null ? undefined : { width: screen[0], height: screen[1] },
  });
}

describe("the viewport a report carries (SCRUM-1047)", () => {
  it("states the window's size, its density and the screen it sat on", () => {
    viewport([1491, 1012], 1.25, [1920, 1080]);

    expect(viewportReport()).toBe("1491x1012 @1.25, screen 1920x1080");
  });

  it("gives @1 rather than a gap when the browser reports no ratio", () => {
    viewport([1024, 768], undefined, [1024, 768]);

    expect(viewportReport()).toBe("1024x768 @1, screen 1024x768");
  });

  it("gives @1 for a ratio of zero", () => {
    viewport([1024, 768], 0, [1024, 768]);

    expect(viewportReport()).toBe("1024x768 @1, screen 1024x768");
  });

  it("says the screen is unknown rather than leaving it out", () => {
    viewport([1491, 1012], 1, null);

    expect(viewportReport()).toBe("1491x1012 @1, screen unknown");
  });
});
