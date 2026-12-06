import { afterEach, vi } from "vitest";

import { feedbackBody, feedbackHref, feedbackLink } from "./feedback";

const context = {
  stamp: "0.0.0-abc1234",
  page: "http://localhost:8080/",
  timezone: "America/Los_Angeles",
  browser: "Mozilla/5.0 (Macintosh)",
};

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("feedbackBody", () => {
  it("puts the build stamp first and leaves room to write", () => {
    const body = feedbackBody(context);
    const lines = body.split("\n");

    expect(lines[0]).toBe("Build: 0.0.0-abc1234");
    expect(lines[1]).toBe("Page: http://localhost:8080/");
    expect(lines[2]).toBe("Timezone: America/Los_Angeles");
    expect(lines[3]).toBe("Browser: Mozilla/5.0 (Macintosh)");
    expect(body.endsWith("\n\n")).toBe(true);
  });

  it("keeps the user agent short enough for a mail client", () => {
    const body = feedbackBody({ ...context, browser: "x".repeat(500) });
    expect(body.split("\n")[3]).toBe(`Browser: ${"x".repeat(200)}`);
  });
});

describe("feedbackHref", () => {
  it("addresses the configured address with the subject and the body encoded", () => {
    const href = feedbackHref("crew@example.test", context);

    expect(href).not.toBeNull();
    expect(href).toContain("mailto:crew@example.test?");
    expect(href).toContain(`subject=${encodeURIComponent("[sailboat-race-routing] feedback")}`);
    expect(href).toContain(encodeURIComponent("Build: 0.0.0-abc1234"));
  });

  it("has no href when no address is configured", () => {
    expect(feedbackHref("", context)).toBeNull();
    expect(feedbackHref("   ", context)).toBeNull();
  });
});

describe("feedbackLink", () => {
  it("is absent when the build has no address", () => {
    vi.stubEnv("VITE_FEEDBACK_EMAIL", "");
    expect(feedbackLink("0.0.0-abc1234")).toBeNull();
  });

  it("names the current page and the stamp when an address is set", () => {
    vi.stubEnv("VITE_FEEDBACK_EMAIL", "crew@example.test");
    const href = feedbackLink("0.0.0-abc1234");

    expect(href).toContain("mailto:crew@example.test?");
    expect(href).toContain(encodeURIComponent("Build: 0.0.0-abc1234"));
    expect(href).toContain(encodeURIComponent(window.location.href));
  });
});
