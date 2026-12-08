// The recorded weekend's `/v1/conditions` answer, shaped as the page reads it (SCRUM-738). The
// chart's readout is tested against one copy of that report — the same hours the API's golden test
// keeps — so the values on screen are checked against what the service actually served.

import type { ConditionsReport } from "./api";

export const RECORDED_CONDITIONS: ConditionsReport = {
  latitude: 48.53,
  longitude: -122.95,
  start: "2026-11-07T10:00:00Z",
  end: "2026-11-07T16:00:00Z",
  wind: {
    source: "NOAA HRRR (3 km) via Open-Meteo",
    mode: "archived",
    detail: "an archived model forecast — a reconstruction, not an observation of the wind",
    resolution_km: 3,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    samples: [
      { at: "2026-11-07T10:00:00Z", from_deg: 212, knots: 15.4 },
      { at: "2026-11-07T12:00:00Z", from_deg: 218, knots: 13.1 },
    ],
  },
  current: {
    source: "Wasp Passage narrows, San Juan Channel, south entrance",
    mode: "prediction",
    detail: "harmonic current predictions from NOAA CO-OPS, not measurements",
    resolution_km: null,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    stations: ["Wasp Passage narrows", "San Juan Channel, south entrance"],
    samples: [
      { at: "2026-11-07T10:00:00Z", set_deg: 20, drift_knots: 0.82 },
      { at: "2026-11-07T12:00:00Z", set_deg: 26, drift_knots: 0.41 },
    ],
  },
  tide: {
    station: "9449880",
    station_name: "Friday Harbor",
    datum: "MLLW",
    provenance: {
      source: "NOAA CO-OPS tide predictions, Friday Harbor",
      mode: "prediction",
      detail: "harmonic tide predictions above mean lower low water, not a measured level",
      resolution_km: null,
      retrieved_at: "2026-12-05T21:30:00Z",
      model_run_at: null,
      age_hours: 0,
    },
    samples: [
      { at: "2026-11-07T10:00:00Z", height_m: 1.23, datum: "MLLW" },
      { at: "2026-11-07T11:00:00Z", height_m: 1.45, datum: "MLLW" },
    ],
  },
  waves: {
    source: "NOAA GFS Wave (0.25°) via Open-Meteo",
    mode: "archived",
    detail: "a model wave field on a 0.25° grid, not a measurement at this spot",
    resolution_km: 25,
    retrieved_at: "2026-12-05T21:30:00Z",
    model_run_at: null,
    age_hours: 0,
    samples: [{ at: "2026-11-07T10:00:00Z", height_m: 0.6, period_s: 7.2, direction_deg: 210 }],
  },
  warnings: ["waves are shown for reference only: the plan does not use them"],
};
