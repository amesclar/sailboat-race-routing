import { describe, expect, it } from "vitest";

import type { ConditionsReport } from "./api";
import { RECORDED_CONDITIONS } from "./conditionsFixture";
import { dateTimeText } from "./format";
import { NO_WEATHER_SOURCE, liveModelFacts, savedModelFacts } from "./modelFacts";

const REPORT: ConditionsReport = {
  ...RECORDED_CONDITIONS,
  wind: {
    ...RECORDED_CONDITIONS.wind,
    mode: "forecast",
    model_run_at: "2026-12-05T13:00:00Z",
  },
};

describe("liveModelFacts (SCRUM-1496)", () => {
  it("reads the wind model, last update and retrieved time from the live report", () => {
    expect(liveModelFacts(REPORT)?.line).toBe(
      `Wind model: NOAA HRRR (3 km) via Open-Meteo · Last update: ${dateTimeText(
        "2026-12-05T13:00:00Z",
      )} · Retrieved: ${dateTimeText("2026-12-05T21:30:00Z")}`,
    );
  });

  it("says Last update: Not available when the report has no model run time", () => {
    const undated = {
      ...REPORT,
      wind: { ...REPORT.wind, model_run_at: null },
    };
    expect(liveModelFacts(undated)?.line).toBe(
      `Wind model: NOAA HRRR (3 km) via Open-Meteo · Last update: Not available · Retrieved: ${dateTimeText(
        "2026-12-05T21:30:00Z",
      )}`,
    );
  });

  it("shows no facts without a conditions report", () => {
    expect(liveModelFacts(null)).toBeNull();
    expect(liveModelFacts(undefined)).toBeNull();
  });
});

describe("savedModelFacts (SCRUM-1496)", () => {
  it("reads the saved conditions source only", () => {
    const saved = {
      source: "NOAA GFS (11 km) via Open-Meteo",
      mode: "forecast" as const,
      retrieved_at: "2026-12-05T09:30:00Z",
      model_run_at: "2026-12-05T06:00:00Z",
    };
    expect(savedModelFacts(saved).line).toBe(
      `Wind model: NOAA GFS (11 km) via Open-Meteo · Last update: ${dateTimeText(
        "2026-12-05T06:00:00Z",
      )} · Retrieved: ${dateTimeText("2026-12-05T09:30:00Z")}`,
    );
  });

  it("says the weather source is not recorded when the saved plan has no source", () => {
    expect(savedModelFacts(null)).toEqual({ line: NO_WEATHER_SOURCE });
    expect(savedModelFacts(undefined)).toEqual({ line: "Weather source not recorded" });
  });
});
