import { describe, expect, it } from "vitest";

import {
  MEASURED_SECONDS,
  missingDataLine,
  retryBusyLine,
  retryHelp,
  retryLabel,
  waitText,
} from "./missingData";

describe("the missing-data copy", () => {
  it("says the data is not there, and how long the fetch takes, one sentence per source", () => {
    // The two weather series have no measurement, so they promise a minute; depth has one.
    expect(missingDataLine("wind")).toBe(
      "Required data not currently available. Retrieving data should take approximately a minute.",
    );
    expect(missingDataLine("current")).toBe(
      "Required data not currently available. Retrieving data should take approximately a minute.",
    );
    expect(missingDataLine("depth")).toBe(
      "Required data not currently available. Retrieving data should take approximately 2 minutes.",
    );
  });

  it("names the source in the control, not a bare Try again", () => {
    expect(retryLabel("wind")).toBe("Retry the wind");
    expect(retryLabel("current")).toBe("Retry the current");
    expect(retryLabel("depth")).toBe("Retry the depth");
    expect(retryLabel("wind")).not.toBe("Try again");
  });

  it("says what the retry is doing while it runs, and the wait", () => {
    expect(retryBusyLine("wind")).toBe(
      "Retrying the wind. Retrieving data should take approximately a minute.",
    );
    expect(retryBusyLine("depth")).toBe(
      "Retrying the depth. Retrieving data should take approximately 2 minutes.",
    );
  });

  it("names the next step when the source keeps refusing", () => {
    expect(retryHelp("wind")).toContain("move the hour or the place");
    expect(retryHelp("wind")).toContain("asked again for this hour");
  });

  it("reads a wait in seconds, minutes, or the default minute", () => {
    expect(waitText("wind")).toBe("a minute");
    // The depth measurement is 97 s: the page says two minutes rather than 97 seconds.
    expect(MEASURED_SECONDS.depth).toBe(97);
    expect(waitText("depth")).toBe("2 minutes");
  });
});
