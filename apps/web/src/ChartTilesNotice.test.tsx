// The line over the water while the paper chart's tiles are on their way (SCRUM-890).

import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChartOverlayNotice, ChartTilesNotice } from "./ChartTilesNotice";

/** The component's own twenty seconds, restated here because the module keeps it private. */
const TILES_SLOW_AFTER_MS = 20_000;

afterEach(() => {
  vi.useRealTimers();
});

describe("the chart tiles notice", () => {
  it("says the tiles are loading while the chart has not drawn", () => {
    render(<ChartTilesNotice drawn={false} />);

    expect(screen.getByTestId("chart-tiles-notice")).toHaveTextContent("Loading chart tiles…");
  });

  it("says what to do when the chart has not drawn after twenty seconds", () => {
    vi.useFakeTimers();
    render(<ChartTilesNotice drawn={false} />);

    act(() => {
      vi.advanceTimersByTime(TILES_SLOW_AFTER_MS);
    });

    const line = screen.getByTestId("chart-tiles-notice");
    expect(line).toHaveTextContent(/come from NOAA over the internet/);
    expect(line).toHaveTextContent(/No chart/);
  });

  it("keeps the sentence when a tile request failed, even though the map reports idle (SCRUM-907)", () => {
    render(<ChartTilesNotice drawn failed hasCourse />);

    const line = screen.getByTestId("chart-tiles-notice");
    expect(line).toHaveTextContent(/come from NOAA over the internet/);
    expect(line).toHaveTextContent(/Choose No chart/);
    expect(line).toHaveTextContent(/draw the course without them/);
  });

  it("says No chart has nothing to draw yet when no course is open (SCRUM-907)", () => {
    render(<ChartTilesNotice drawn failed hasCourse={false} />);

    const line = screen.getByTestId("chart-tiles-notice");
    expect(line).toHaveTextContent(/No chart/);
    expect(line).toHaveTextContent(/nothing to draw until a course is open/);
  });

  // SCRUM-1392: the sentence names the chosen base chart, and a style change clears a failure.
  it("names the base chart in the offline sentence", () => {
    render(<ChartTilesNotice drawn failed hasCourse source="CHS" />);
    expect(screen.getByTestId("chart-tiles-notice")).toHaveTextContent(/come from CHS over the internet/);
  });

  it("clears the failure when the chart style changes", () => {
    const { rerender } = render(<ChartTilesNotice drawn failed hasCourse />);
    expect(screen.getByTestId("chart-tiles-notice")).toHaveTextContent(/come from NOAA/);
    rerender(<ChartTilesNotice drawn failed={false} hasCourse />);
    expect(screen.queryByTestId("chart-tiles-notice")).toBeNull();
  });

  it("goes when the chart reports it has drawn", () => {
    vi.useFakeTimers();
    const { rerender } = render(<ChartTilesNotice drawn={false} />);

    rerender(<ChartTilesNotice drawn />);

    expect(screen.queryByTestId("chart-tiles-notice")).toBeNull();
    // A chart that drew in time never reaches its slow sentence.
    act(() => {
      vi.advanceTimersByTime(TILES_SLOW_AFTER_MS * 2);
    });
    expect(screen.queryByTestId("chart-tiles-notice")).toBeNull();
  });
});

describe("the chart overlay notice (SCRUM-1393)", () => {
  it("names the overlay that is not answering and says the base still shows", () => {
    render(<ChartOverlayNotice message="The Depth overlay is not answering. The base chart still shows." />);

    const line = screen.getByTestId("chart-overlay-notice");
    expect(line.getAttribute("role")).toBe("status");
    expect(line.textContent).toContain("The Depth overlay is not answering.");
    expect(line.className).toContain("print:hidden");
  });
});
