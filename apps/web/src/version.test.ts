import { describe, expect, it } from "vitest";

import { APP_VERSION, buildTitle, unnamedBuild } from "./version";

describe("the build stamp the badge shows", () => {
  it("names the commit in this build", () => {
    // The suite runs in the repository, so Vite baked a real commit rather than `unknown`.
    expect(APP_VERSION).toMatch(/^\d+\.\d+\.\d+-[0-9a-f]{7,}(-dirty)?$/);
    expect(unnamedBuild(APP_VERSION)).toBe(false);
    expect(buildTitle(APP_VERSION)).toContain(`Build ${APP_VERSION}`);
  });

  it("spotlights a build that cannot name its commit", () => {
    expect(unnamedBuild("0.0.0-unknown")).toBe(true);
    expect(buildTitle("0.0.0-unknown")).toContain("cannot name its commit");
    expect(buildTitle("0.0.0-unknown")).toContain("./dev");
  });
});
