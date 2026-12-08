import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MapControls } from "./MapControls";
import { mapControlState } from "./mapCamera";

function controls(overrides: Parameters<typeof mapControlState>[0] = { zoom: 11 }) {
  const onZoomIn = vi.fn();
  const onZoomOut = vi.fn();
  const onResetBearing = vi.fn();
  render(
    <MapControls
      view={mapControlState(overrides)}
      onZoomIn={onZoomIn}
      onZoomOut={onZoomOut}
      onResetBearing={onResetBearing}
    />,
  );
  return { onZoomIn, onZoomOut, onResetBearing };
}

describe("the chart's zoom and compass controls (SCRUM-735)", () => {
  it("shows the live level between zoom in and zoom out", () => {
    controls({ zoom: 12.4 });
    expect(screen.getByTestId("zoom-level")).toHaveTextContent("12");
    expect(screen.getByRole("group", { name: "Map zoom" })).toBeInTheDocument();
  });

  it("asks the map to zoom in and out", () => {
    const { onZoomIn, onZoomOut } = controls({ zoom: 11 });
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
    fireEvent.click(screen.getByRole("button", { name: "Zoom out" }));
    expect(onZoomIn).toHaveBeenCalledTimes(1);
    expect(onZoomOut).toHaveBeenCalledTimes(1);
  });

  it("disables the button at each end of the range", () => {
    controls({ zoom: 22, minZoom: 2, maxZoom: 22 });
    expect(screen.getByRole("button", { name: "Zoom in" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Zoom out" })).toBeEnabled();
  });

  it("has no compass while the chart is north-up", () => {
    controls({ zoom: 11 });
    expect(screen.queryByRole("button", { name: "Reset bearing to north" })).toBeNull();
  });

  it("shows the compass when turned, and resets the bearing", () => {
    const { onResetBearing } = controls({ zoom: 11, bearing: 40 });
    fireEvent.click(screen.getByRole("button", { name: "Reset bearing to north" }));
    expect(onResetBearing).toHaveBeenCalledTimes(1);
  });

  it("shows the compass when only the pitch is off north-up", () => {
    controls({ zoom: 11, pitch: 30 });
    expect(screen.getByRole("button", { name: "Reset bearing to north" })).toBeInTheDocument();
  });
});
