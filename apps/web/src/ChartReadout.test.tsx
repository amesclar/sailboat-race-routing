import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { bearingText, spokenBearing } from "./bearings";
import { ChartReadout } from "./ChartReadout";
import { chartReading, stepLine, waveNotice } from "./chartConditions";
import { clock, weekdayDate } from "./format";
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
        start={AT}
        step="Now"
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
    expect(screen.getByTestId("readout-waves-note")).toHaveTextContent(/reference only/);
    // The source lines are out of sight until the i button is pressed (SCRUM-1288).
    expect(screen.queryByTestId("readout-wind-source")).toBeNull();
    expect(screen.getByTestId("readout-info")).toHaveAttribute("aria-expanded", "false");
  });

  // SCRUM-1288: the i button beside the hour opens the four source lines and closes them again.
  it("puts the source and age lines behind the info button", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={READING}
        at={AT}
        start={AT}
        step="Now"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        waveNote={waveNotice(RECORDED_CONDITIONS)}
        units={UNITS}
      />,
    );

    const info = screen.getByTestId("readout-info");
    expect(info).toHaveAccessibleName("Where the conditions come from");
    expect(info).toHaveAttribute("aria-controls", "readout-source-note");
    expect(screen.queryByTestId("readout-source-note")).toBeNull();

    fireEvent.click(info);
    expect(info).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByTestId("readout-wind-source")).toHaveTextContent(
      /^Wind: NOAA HRRR .* archived, 3 km .* 0 h old/,
    );
    expect(screen.getByTestId("readout-current-source")).toHaveTextContent(/^Current: .*prediction/);
    expect(screen.getByTestId("readout-waves-source")).toHaveTextContent(/^Waves: /);
    expect(screen.getByTestId("readout-tide-source")).toHaveTextContent(
      /^Tide: .*Friday Harbor/,
    );
    // The review note stays beside its value, not in the note.
    expect(screen.getByTestId("readout-waves-note")).toHaveTextContent(/reference only/);

    fireEvent.click(info);
    expect(info).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("readout-source-note")).toBeNull();
    expect(screen.queryByTestId("readout-wind-source")).toBeNull();
  });

  it("reads the values in the page's units", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={READING}
        at={AT}
        start={AT}
        step="Now"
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
        start={AT}
        step="Now"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );

    expect(screen.getByTestId("readout-tide")).toHaveTextContent("not in this report");
    expect(screen.getByTestId("readout-waves")).toHaveTextContent("not in this report");
    expect(screen.getByTestId("readout-wind")).toHaveTextContent("15.4 kn");
    fireEvent.click(screen.getByTestId("readout-info"));
    expect(screen.getByTestId("readout-tide-source")).toHaveTextContent(
      /^Tide: No tide station answered/,
    );
    expect(screen.getByTestId("readout-waves-source")).toHaveTextContent(
      /^Waves: No wave series for this window/,
    );
  });

  it("names the source it asks again for, and says what the retry is doing (SCRUM-952)", () => {
    const retry = vi.fn();
    const props = {
      reading: null,
      at: AT,
      start: AT,
      step: "Now",
      latitude: 48.53,
      longitude: -122.95,
      place: "Chart centre",
      error: "Open-Meteo answered 502; try again in a minute.",
      units: UNITS,
      onRetry: retry,
    };
    const { rerender } = render(<ChartReadout {...props} />);

    expect(screen.getByTestId("readout-error")).toHaveTextContent(/try again in a minute/);
    // The control names the source it asks again for.
    expect(screen.getByTestId("readout-retry")).toHaveTextContent("Retry the wind");
    expect(screen.getByTestId("readout-help")).toHaveTextContent(/move the hour or the place/);

    fireEvent.click(screen.getByTestId("readout-retry"));
    expect(retry).toHaveBeenCalledTimes(1);

    // While it runs, the area says what it is doing and how long it should take.
    rerender(<ChartReadout {...props} retrying />);
    expect(screen.getByTestId("readout-retrying")).toHaveTextContent(
      "Retrying the wind. Retrieving data should take approximately a minute.",
    );
    expect(screen.getByTestId("readout-retry")).toBeDisabled();
  });

  it("says it is reading while the first answer is out", () => {
    render(
      <ChartReadout
        reading={null}
        at={AT}
        start={AT}
        step="Now"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );

    expect(screen.getByTestId("readout-busy")).toHaveTextContent(
      "Required data not currently available. Retrieving data should take approximately a minute.",
    );
    // One live region says it, once: the busy line is the only status in this state.
    expect(screen.getAllByRole("status")).toHaveLength(1);
    expect(screen.queryByTestId("readout-error")).toBeNull();
  });

  // SCRUM-893: the panel says which step its hour comes from, and the hour it counts from.
  it("says the step it shows and the hour it counts from, at Now", () => {
    render(
      <ChartReadout
        reading={null}
        at={AT}
        start={AT}
        step="Now"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );

    expect(screen.getByTestId("readout-step")).toHaveTextContent(`Start ${clock(AT)} · now`);
  });

  it("names a later step on the same day without a date", () => {
    // Built on the reader's own clock, so the two hours are two apart on whatever zone runs this.
    const start = new Date(2026, 10, 7, 8, 0, 0).toISOString();
    const at = new Date(2026, 10, 7, 10, 0, 0).toISOString();
    render(
      <ChartReadout
        reading={null}
        at={at}
        start={start}
        step="+2h"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );

    expect(screen.getByTestId("readout-step")).toHaveTextContent(`Start ${clock(start)} · +2h`);
    expect(screen.getByTestId("readout-step")).not.toHaveTextContent(/\d{4}/);
  });

  it("names the day when the shown hour falls on a later day", () => {
    // An evening start and the furthest step: ten hours on is the next morning, in every zone.
    const start = new Date(2026, 10, 7, 21, 0, 0).toISOString();
    const later = new Date(new Date(start).getTime() + 10 * 3_600_000).toISOString();
    const line = stepLine(later, start, "+10h");
    render(
      <ChartReadout
        reading={null}
        at={later}
        start={start}
        step="+10h"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );

    expect(screen.getByTestId("readout-step")).toHaveTextContent(
      `${weekdayDate(later)} · start ${clock(start)} · +10h`,
    );
    expect(line).toBe(`${weekdayDate(later)} · start ${clock(start)} · +10h`);
  });

  it("draws the wind and the current beside their numbers", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={READING}
        at={AT}
        start={AT}
        step="Now"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
      />,
    );
    expect(screen.getByTestId("readout-wind-barb")).toBeInTheDocument();
    expect(screen.getByTestId("readout-current-chevron")).toBeInTheDocument();
  });

  it("reads directions as compass points when the setting asks for them", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={READING}
        at={AT}
        start={AT}
        step="Now"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
        bearings="cardinal"
      />,
    );
    expect(screen.getByTestId("readout-wind")).toHaveTextContent(
      `15.4 kn from ${bearingText(READING.wind.fromDeg, "cardinal")}`,
    );
    expect(screen.getByTestId("readout-current")).toHaveTextContent(
      `0.82 kn setting ${bearingText(READING.current.setDeg, "cardinal")}`,
    );
    expect(screen.getByTestId("readout-wind")).not.toHaveTextContent(/\d{3}°/);
  });

  it("moves below the Replan bar while one is pending (SCRUM-1500)", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    const props = {
      reading: READING,
      at: AT,
      start: AT,
      step: "Now",
      latitude: 48.53,
      longitude: -122.95,
      place: "Chart centre",
      units: UNITS,
    };
    const { rerender } = render(<ChartReadout {...props} />);
    expect(screen.getByTestId("chart-readout")).toHaveStyle({ top: "54.4px" });
    rerender(<ChartReadout {...props} belowReplanBar />);
    expect(screen.getByTestId("chart-readout")).toHaveStyle({ top: "102.4px" });
  });

  it("keeps the barb as the reading and the words for a screen reader", () => {
    if (READING === null) {
      throw new Error("the recorded report must read");
    }
    render(
      <ChartReadout
        reading={READING}
        at={AT}
        start={AT}
        step="Now"
        latitude={48.53}
        longitude={-122.95}
        place="Chart centre"
        units={UNITS}
        bearings="barbs"
      />,
    );
    // The number stays, the direction becomes the glyph, and the words are still there to read out.
    expect(screen.getByTestId("readout-wind")).toHaveTextContent("15.4 kn from");
    expect(screen.getByTestId("readout-wind")).toHaveTextContent(
      spokenBearing(READING.wind.fromDeg, "barbs"),
    );
    // The label carries the glyph; the value keeps the speed and the spoken direction, and the
    // screen reader reads the same words the degrees setting would have shown.
    expect(screen.getByTestId("readout-wind-barb")).toBeInTheDocument();
  });
});
