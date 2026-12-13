import { afterEach, describe, expect, it } from "vitest";

import { bridgeOpen, publishE2E, resetE2E } from "./e2eMap";

// The hook is a deliberate opening in the page, so the page without it is what these tests guard
// (SCRUM-1062): no flag, no `window.__e2e`, whatever the page has published into the bridge.

afterEach(() => {
  resetE2E();
});

describe("the browser suite's map bridge", () => {
  it("publishes nothing on the page nobody asked to debug", () => {
    publishE2E({ course: [{ latitude: 48.5, longitude: -122.9 }], hour: "2026-11-07T12:00:00Z" }, "");

    expect(bridgeOpen("")).toBe(false);
    expect(window.__e2e).toBeUndefined();
  });

  it("publishes the course and the hour when the flag is there", () => {
    publishE2E({ course: [{ latitude: 48.5, longitude: -122.9 }] }, "?debug-map=1");
    publishE2E({ hour: "2026-11-07T12:00:00Z" }, "?debug-map=1");

    expect(window.__e2e?.course).toEqual([{ latitude: 48.5, longitude: -122.9 }]);
    expect(window.__e2e?.hour).toBe("2026-11-07T12:00:00Z");
    expect(window.__e2e?.selected).toBeNull();
  });

  it("takes the bare flag as well as a value", () => {
    expect(bridgeOpen("?debug-map")).toBe(true);
    expect(bridgeOpen("?other=1")).toBe(false);
  });

  it("removes what it published when the page resets", () => {
    publishE2E({ course: [{ latitude: 48.5, longitude: -122.9 }] }, "?debug-map=1");
    resetE2E();

    expect(window.__e2e).toBeUndefined();
  });
});
