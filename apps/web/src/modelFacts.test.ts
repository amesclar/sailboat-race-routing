import { describe, expect, it } from "vitest";

import type { ConditionsReport, ForecastModel } from "./api";
import { RECORDED_CONDITIONS } from "./conditionsFixture";
import { clock } from "./format";
import { modelFactsOf } from "./modelFacts";

const REPORT: ConditionsReport = {
  ...RECORDED_CONDITIONS,
  wind: { ...RECORDED_CONDITIONS.wind, model_run_at: "2026-12-05T13:00:00Z" },
};

const MODELS: ForecastModel[] = [
  {
    id: "gfs_seamless",
    label: "NOAA GFS (11 km) via Open-Meteo",
    resolution_km: 11,
    area: "global",
    update_hours: 6,
    forecast_horizon_hours: 120,
    archive_starts_on: "2024-01-01",
  },
];

describe("modelFactsOf", () => {
  it("names the model's data time and its refresh cadence and next run", () => {
    const facts = modelFactsOf(REPORT, MODELS, "gfs_seamless");
    const tz = facts?.dataAsOf.split(" ").pop() ?? "";
    expect(facts?.dataAsOf).toMatch(/^Data as of \d\d:\d\d \S+$/);
    const next = new Date("2026-12-05T19:00:00Z").toISOString();
    expect(facts?.refresh).toBe(`Refresh info: every 6 h (next ${clock(next)} ${tz})`);
  });

  it("shows no facts without a published model run", () => {
    expect(modelFactsOf(null, MODELS, "")).toBeNull();
    expect(
      modelFactsOf({ ...REPORT, wind: { ...REPORT.wind, model_run_at: null } }, MODELS, ""),
    ).toBeNull();
  });

  it("says the cadence is not stated when the model is unknown", () => {
    const facts = modelFactsOf(REPORT, [], "");
    expect(facts?.refresh).toBe("Refresh info: not stated");
    expect(facts?.dataAsOf).toMatch(/^Data as of \d\d:\d\d \S+$/);
  });
});
