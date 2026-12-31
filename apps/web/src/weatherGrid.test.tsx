// SCRUM-1489: the top bar's weather model choice drives the grid request, and the choice and the
// grid's URL cannot disagree.
import { render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ForecastModel } from "./api";
import {
  checkerboard,
  chosenWeatherModel,
  clearOfMarkers,
  currentImageKey,
  gridBoxOf,
  gridDimensions,
  gridFeatures,
  useWeatherGrid,
  waveImageKey,
  waveRotate,
  weatherGridUrl,
  weatherLayersLabel,
  weatherModelLabel,
  windImageKey,
} from "./weatherGrid";

const MODELS: ForecastModel[] = [
  {
    id: "hrrr",
    label: "HRRR (3 km)",
    resolution_km: 3,
    area: "US",
    update_hours: 1,
    forecast_horizon_hours: 48,
    archive_starts_on: "2020-01-01",
  },
  {
    id: "gfs",
    label: "GFS (13 km)",
    resolution_km: 13,
    area: "Global",
    update_hours: 6,
    forecast_horizon_hours: 240,
    archive_starts_on: "2020-01-01",
  },
];

const BOX = { west: -123.2, south: 47.4, east: -122.2, north: 48.2 };
const HOUR = "2026-12-31T12:00:00Z";

function GridProbe({ model }: { model: string }) {
  const { grid } = useWeatherGrid({ box: BOX, hour: HOUR, model });
  return <p data-testid="grid-hour">{grid === null ? "none" : grid.hour}</p>;
}

describe("weatherGrid (SCRUM-1489)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("opens on the planner's first model and keeps a stored choice the list holds", () => {
    expect(chosenWeatherModel(MODELS, null)).toBe("hrrr");
    expect(chosenWeatherModel(MODELS, "gfs")).toBe("gfs");
    expect(chosenWeatherModel(MODELS, "retired")).toBe("hrrr");
    expect(chosenWeatherModel([], null)).toBe("");
  });

  it("names a model by its label, or its id before the list loads", () => {
    expect(weatherModelLabel(MODELS, "gfs")).toBe("GFS (13 km)");
    expect(weatherModelLabel([], "gfs")).toBe("gfs");
  });

  it("puts the model, the box, the hour and the box kind into the grid URL", () => {
    const url = weatherGridUrl(BOX, HOUR, "gfs");
    expect(url.startsWith("/api/v1/weather-grid?")).toBe(true);
    const query = new URLSearchParams(url.split("?")[1]);
    expect(query.get("model")).toBe("gfs");
    expect(query.get("hour")).toBe(HOUR);
    expect(query.get("west")).toBe("-123.2");
    expect(query.get("north")).toBe("48.2");
    expect(query.get("box")).toBe("chart");
    expect(weatherGridUrl(BOX, HOUR, "gfs", "course")).toContain("box=course");
    // An empty model leaves the planner's own chain to answer.
    expect(new URLSearchParams(weatherGridUrl(BOX, HOUR, "").split("?")[1]).has("model")).toBe(
      false,
    );
  });

  it("asks the grid again under the new model when the choice changes", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        calls.push(url);
        const model = new URLSearchParams(url.split("?")[1]).get("model");
        return {
          ok: true,
          status: 200,
          json: async () => ({ hour: `${model}-${HOUR}` }),
        } as Response;
      }),
    );
    function Harness() {
      const [model, setModel] = useState("hrrr");
      return (
        <>
          <button type="button" onClick={() => setModel("gfs")}>
            change
          </button>
          <GridProbe model={model} />
        </>
      );
    }
    render(<Harness />);
    await waitFor(() => expect(screen.getByTestId("grid-hour").textContent).toBe(`hrrr-${HOUR}`));
    screen.getByText("change").click();
    await waitFor(() => expect(screen.getByTestId("grid-hour").textContent).toBe(`gfs-${HOUR}`));
    expect(calls.filter((url) => url.includes("/api/v1/weather-grid?"))).toHaveLength(2);
  });
});

describe("weather grid maths (SCRUM-1269)", () => {
  const GRID = {
    hour: HOUR,
    wind: {
      points: [
        { latitude: 48, longitude: -122, from_deg: 270, knots: 12 },
        { latitude: 48, longitude: -122.5, from_deg: null, knots: null },
      ],
    },
    current: {
      stations: ["PUG1703"],
      points: [
        { latitude: 48, longitude: -122, set_deg: 90, drift_knots: 0.8 },
        { latitude: 48, longitude: -122.5, set_deg: null, drift_knots: null },
      ],
    },
    waves: {
      points: [
        { latitude: 48, longitude: -122, height_m: 1.4, direction_deg: 200 },
        { latitude: 48, longitude: -122.5, height_m: null, direction_deg: null },
      ],
    },
    warnings: [],
  };
  const ALL = { wind: true, current: true, waves: true };

  it("puts the 80 px spacing on a 20 by 20 cap", () => {
    expect(gridDimensions(1440, 820)).toEqual({ cols: 18, rows: 10 });
    expect(gridDimensions(4000, 4000)).toEqual({ cols: 20, rows: 20 });
    expect(gridDimensions(40, 40)).toEqual({ cols: 1, rows: 1 });
  });

  it("thins by checkerboard and keeps clear of chart markers", () => {
    const points = Array.from({ length: 4 }, (_unused, index) => ({
      latitude: 48,
      longitude: -122 + index * 0.1,
    }));
    expect(checkerboard(points, 2)).toHaveLength(2);
    const project = (latitude: number, longitude: number): [number, number] => [
      (longitude + 122) * 1000,
      (latitude - 48) * 1000,
    ];
    const kept = clearOfMarkers(points, [points[0]], 30, project);
    expect(kept).toHaveLength(3);
    expect(kept).not.toContain(points[0]);
  });

  it("builds the box a set of marks needs and names the active layers", () => {
    expect(gridBoxOf([])).toBeNull();
    expect(gridBoxOf([{ latitude: 48, longitude: -122 }])).toEqual({
      west: -122.005,
      south: 47.995,
      east: -121.995,
      north: 48.005,
    });
    expect(weatherLayersLabel(ALL)).toBe("wind, current, waves");
    expect(weatherLayersLabel({ wind: false, current: false, waves: false })).toBe("none");
  });

  it("keys and turns each glyph by its layer's own table", () => {
    expect(windImageKey(12.4)).toBe("weather-wind-12");
    expect(windImageKey(80)).toBe("weather-wind-50");
    expect(currentImageKey(0.8)).toBe("weather-current-moderate");
    expect(waveImageKey(1.4)).toBe("weather-waves-moderate");
    expect(waveRotate(200)).toBe(20);
  });

  it("builds one point feature per reading and skips a missing reading", () => {
    const data = gridFeatures(GRID, ALL);
    expect(data.features).toHaveLength(3);
    expect(data.features[0].properties).toEqual({
      layer: "wind",
      icon: "weather-wind-12",
      rotate: 270,
    });
    expect(data.features[1].properties).toEqual({
      layer: "current",
      icon: "weather-current-moderate",
      rotate: 90,
    });
    expect(data.features[2].properties).toEqual({
      layer: "waves",
      icon: "weather-waves-moderate",
      rotate: 20,
    });
    expect(gridFeatures(GRID, { wind: false, current: false, waves: false }).features).toEqual([]);
    expect(gridFeatures(null, ALL).features).toEqual([]);
    expect(
      gridFeatures(GRID, ALL, { omit: (point) => point.longitude === -122 }).features,
    ).toEqual([]);
  });
});
