import { describe, expect, it, vi } from "vitest";

import { locateSentence, readFix } from "./geolocation";

function browser(behaviour: "fix" | "denied" | "unavailable" | "timeout") {
  const getCurrentPosition = vi.fn(
    (
      success: PositionCallback,
      failure: PositionErrorCallback | null | undefined,
    ) => {
      if (behaviour === "fix") {
        success({ coords: { latitude: 48.1, longitude: -122.7 } } as GeolocationPosition);
        return;
      }
      const code = behaviour === "denied" ? 1 : behaviour === "unavailable" ? 2 : 3;
      failure?.({ code, message: behaviour } as GeolocationPositionError);
    },
  );
  return { getCurrentPosition } as unknown as Geolocation;
}

describe("the crew's position", () => {
  it("resolves the fix the browser gave", async () => {
    await expect(readFix(browser("fix"))).resolves.toEqual({
      kind: "position",
      fix: { latitude: 48.1, longitude: -122.7 },
    });
  });

  it("resolves the reason instead of rejecting", async () => {
    await expect(readFix(browser("denied"))).resolves.toEqual({ kind: "denied" });
    await expect(readFix(browser("unavailable"))).resolves.toEqual({ kind: "unavailable" });
    await expect(readFix(browser("timeout"))).resolves.toEqual({ kind: "timeout" });
  });

  it("asks with a deadline, so the page is not left waiting", () => {
    const geolocation = browser("fix");
    void readFix(geolocation, 1234);
    expect(geolocation.getCurrentPosition).toHaveBeenCalledWith(
      expect.any(Function),
      expect.any(Function),
      expect.objectContaining({ timeout: 1234 }),
    );
  });

  it("says what went wrong and where the chart is instead", () => {
    expect(locateSentence("denied")).toContain("not allowed to share it");
    expect(locateSentence("unavailable")).toContain("no position to give");
    expect(locateSentence("timeout")).toContain("did not answer in time");
    for (const kind of ["denied", "unavailable", "timeout"] as const) {
      expect(locateSentence(kind)).toContain("The chart opens on Puget Sound");
    }
  });
});
