// The chart's weather grid: the request the top bar's model choice drives (SCRUM-1489), and the
// hook SCRUM-1269 mounts with the visible box and the chart hour. One place builds the URL, so the
// model choice, the box and the hour cannot disagree with what is drawn.

import { useEffect, useState } from "react";

import type { ForecastModel } from "./api";
import { request } from "./api";

/** A box on the chart, in degrees. */
export type GridBox = {
  west: number;
  south: number;
  east: number;
  north: number;
};

/** One weather point as the API returns it; null readings stay null. */
export type GridPoint = {
  latitude: number;
  longitude: number;
  [key: string]: unknown;
};

/** The grid over one box and hour: wind, current and waves, with the API's warnings. */
export type WeatherGrid = {
  hour: string;
  wind: { points: GridPoint[]; [key: string]: unknown };
  current: { points: GridPoint[]; stations: string[]; [key: string]: unknown };
  waves: { points: GridPoint[]; [key: string]: unknown };
  warnings: string[];
  [key: string]: unknown;
};

/**
 * The model the selector shows and the grid asks for: the stored choice while the list holds it,
 * the list's first model (the planner's best match) otherwise.
 */
export function chosenWeatherModel(models: ForecastModel[], stored: string | null): string {
  if (stored !== null && models.some((model) => model.id === stored)) {
    return stored;
  }
  return models[0]?.id ?? "";
}

/** The label the crew reads for a model id; the id itself while the list is not loaded. */
export function weatherModelLabel(models: ForecastModel[], id: string): string {
  return models.find((model) => model.id === id)?.label ?? id;
}

/** The `/api/v1/weather-grid` URL for a box, a whole hour and a model (empty leaves the chain). */
export function weatherGridUrl(
  box: GridBox,
  hour: string,
  model: string,
  boxKind: "chart" | "course" = "chart",
): string {
  const query = new URLSearchParams({
    west: String(box.west),
    south: String(box.south),
    east: String(box.east),
    north: String(box.north),
    hour,
    box: boxKind,
  });
  if (model !== "") {
    query.set("model", model);
  }
  return `/api/v1/weather-grid?${query.toString()}`;
}

/**
 * The grid for a box and hour under the chosen model. A change of model, box or hour asks the API
 * again; a cancelled ask (a newer choice, a closed page) leaves no answer on screen.
 */
export function useWeatherGrid({
  box,
  hour,
  model,
  boxKind = "chart",
}: {
  box: GridBox | null;
  hour: string | null;
  model: string;
  boxKind?: "chart" | "course";
}): { grid: WeatherGrid | null; error: string | null } {
  const key =
    box === null || hour === null ? null : weatherGridUrl(box, hour, model, boxKind);
  const [answer, setAnswer] = useState<{
    key: string;
    grid: WeatherGrid | null;
    error: string | null;
  } | null>(null);
  useEffect(() => {
    if (key === null) {
      return;
    }
    let live = true;
    request<WeatherGrid>(key)
      .then((body) => {
        if (live) {
          setAnswer({ key, grid: body, error: null });
        }
      })
      .catch((reason: unknown) => {
        if (live) {
          setAnswer({
            key,
            grid: null,
            error: reason instanceof Error ? reason.message : String(reason),
          });
        }
      });
    return () => {
      live = false;
    };
  }, [key]);
  // An answer for an older URL (another model, box or hour) is not shown under this one.
  if (key === null || answer === null || answer.key !== key) {
    return { grid: null, error: null };
  }
  return { grid: answer.grid, error: answer.error };
}
