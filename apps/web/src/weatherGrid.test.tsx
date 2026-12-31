// SCRUM-1489: the top bar's weather model choice drives the grid request, and the choice and the
// grid's URL cannot disagree.
import { render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ForecastModel } from "./api";
import {
  chosenWeatherModel,
  useWeatherGrid,
  weatherGridUrl,
  weatherModelLabel,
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
