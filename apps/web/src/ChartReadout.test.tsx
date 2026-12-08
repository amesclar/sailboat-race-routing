import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ChartReadout } from "./ChartReadout";
import { chartReading, waveNotice } from "./chartConditions";
import { RECORDED_CONDITIONS } from "./conditionsFixture";
import { PRESET_UNITS } from "./settings";

const AT = "2026-11-07T10:00:00.000Z";
const READING = chartReading(RECORDED_CONDITIONS, AT);
const UNITS = PRESET_UNITS.nautical;

describe("ChartReadout", () => {
  it("shows the four values, the place and the hour with no plan anywhere", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={READING}
        at={AT}
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        waveNote={waveNotice(RECORDED_CONDITIONS)}
        units={UNITS}
      />,
    );

    const readout = screen.getByTestId("chart-readout");
    expect(readout).toHaveAccessibleName("Chart conditions");
    expect(screen.getByTestId("readout-place")).toHaveTextContent(
      "Chart centre · 48.530° N, 122.950° W",
    );
    expect(screen.getByTestId("readout-wind")).toHaveTextContent("15.4 kn from 212°");
    expect(screen.getByTestId("readout-current")).toHaveTextContent("0.82 kn setting 020°");
    expect(screen.getByTestId("readout-waves")).toHaveTextContent("0.60 m ref. only · 7.2 s");
    expect(screen.getByTestId("readout-tide")).toHaveTextContent("1.23 m at Friday Harbor (MLLW)");
    // Each value carries where it came from, how, and how old the copy is.
    expect(screen.getByTestId("readout-wind-source")).toHaveTextContent(
      /NOAA HRRR .* archived, 3 km .* 0 h old/,
    );
    expect(screen.getByTestId("readout-current-source")).toHaveTextContent(/prediction/);
    expect(screen.getByTestId("readout-tide-source")).toHaveTextContent(/Friday Harbor/);
    expect(screen.getByTestId("readout-waves-note")).toHaveTextContent(/reference only/);
  });

  it("reads the values in the page's units", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={READING}
        at={AT}
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={PRESET_UNITS.imperial}
      />,
    );

    expect(screen.getByTestId("readout-waves")).toHaveTextContent("1.97 ft");
    expect(screen.getByTestId("readout-tide")).toHaveTextContent("4.04 ft");
  });

  it("says a series is missing instead of drawing a zero", () => {
    const partial = chartReading(
      { ...RECORDED_CONDITIONS, tide: null, waves: null },
      AT,
    );
    if (partial === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={partial}
        at={AT}
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );

    expect(screen.getByTestId("readout-tide")).toHaveTextContent("not in this report");
    expect(screen.getByTestId("readout-tide-source")).toHaveTextContent("No tide station answered");
    expect(screen.getByTestId("readout-waves")).toHaveTextContent("not in this report");
    expect(screen.getByTestId("readout-wind")).toHaveTextContent("15.4 kn");
  });

  it("says why the fetch failed, and offers the same hour again", () => {
    const retry = vi.fn();
    render(
      <ChartReadout
        reading={null}
        at={AT}
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        error="Open-Meteo answered 502; try again in a minute."
        units={UNITS}
        onRetry={retry}
      />,
    );

    expect(screen.getByTestId("readout-error")).toHaveTextContent(/try again in a minute/);
    fireEvent.click(screen.getByTestId("readout-retry"));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("says it is reading while the first answer is out", () => {
    render(
      <ChartReadout
        reading={null}
        at={AT}
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );

    expect(screen.getByTestId("readout-busy")).toHaveTextContent(/reading the conditions/i);
    expect(screen.queryByTestId("readout-error")).toBeNull();
  });
});
