// SCRUM-1489: the top bar model selector shows the plan's own model and is locked while a saved
// plan is open; with no plan it lists the weather grid's models and calls back with the choice.
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { ForecastModel } from "./api";
import { DEFAULT_CHART } from "./chartSources";
import { TopBar } from "./TopBar";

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

function bar(overrides: Partial<Parameters<typeof TopBar>[0]> = {}) {
  const onModel = vi.fn();
  render(
    <TopBar
      feedbackOpen={false}
      onFeedback={() => undefined}
      feedbackLinkRef={{ current: null }}
      onPickPlace={() => undefined}
      placeName={null}
      placeReset={0}
      onClearPlace={() => undefined}
      googleEnabled={false}
      chart={DEFAULT_CHART}
      onChart={() => undefined}
      models={MODELS}
      model="hrrr"
      modelLocked={false}
      onModel={onModel}
      onOpenPlanning={() => undefined}
      planningOpen={false}
      drawerOpen={false}
      onToggleResults={() => undefined}
      onOpenSettings={() => undefined}
      settingsOpen={false}
      {...overrides}
    />,
  );
  return onModel;
}

describe("TopBar hover text (SCRUM-1493)", () => {
  it("names what Plan Results holds and what the feedback press does", () => {
    bar();
    const results = screen.getByRole("button", { name: "Plan Results" });
    expect(results).toHaveAttribute("title", "Plan Results: the schedule and saved plans");
    expect(results).toHaveAccessibleName("Plan Results");
    const feedback = screen.getByRole("button", { name: "Send feedback" });
    expect(feedback).toHaveAttribute("title", "Send feedback");
    expect(feedback).toHaveAccessibleName("Send feedback");
  });
});

describe("TopBar weather model (SCRUM-1489)", () => {
  it("lists the models and reports a change", () => {
    const onModel = bar();
    const picker = screen.getByTestId("weather-model") as HTMLSelectElement;
    expect(picker).toBeEnabled();
    expect(picker.value).toBe("hrrr");
    expect(Array.from(picker.options).map((option) => option.textContent)).toEqual([
      "HRRR (3 km)",
      "GFS (13 km)",
    ]);
    fireEvent.change(picker, { target: { value: "gfs" } });
    expect(onModel).toHaveBeenCalledWith("gfs");
  });

  it("shows the plan model and does not change it while a saved plan is open", () => {
    const onModel = bar({ model: "gfs", modelLocked: true });
    const picker = screen.getByTestId("weather-model") as HTMLSelectElement;
    expect(picker.value).toBe("gfs");
    expect(picker).toBeDisabled();
    expect(picker.title).toContain("saved plan keeps its own weather model");
    fireEvent.change(picker, { target: { value: "hrrr" } });
    expect(onModel).not.toHaveBeenCalled();
  });
});
