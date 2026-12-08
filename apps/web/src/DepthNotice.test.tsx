import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { DepthNotice } from "./DepthNotice";
import type { DepthReport } from "./depth";

const BAY = { name: "San Francisco Bay", west: -122.55, south: 37.75, east: -122.3, north: 37.9 };
const SOUND = { name: "San Juan Islands", west: -123.2, south: 48.35, east: -122.55, north: 48.85 };

const REPORT: DepthReport = {
  available: true,
  source: "NOAA ENC Depth_Area (DEPARE), 1 km cells, MLLW: San Francisco Bay, San Juan Islands",
  retrieved_at: "2026-12-08",
  cell_deg: 0.008333,
  boxes: [BAY, SOUND],
};

const NORTH_SEA = [
  { latitude: 56.0, longitude: 3.0 },
  { latitude: 56.1, longitude: 3.1 },
];

describe("the depth notice", () => {
  it("says nothing about a course the recorded water covers", () => {
    const { container } = render(
      <DepthNotice
        report={REPORT}
        points={[
          { latitude: 48.55, longitude: -122.95 },
          { latitude: 48.7, longitude: -122.7 },
        ]}
        courseName="Round the County 2026"
      />,
    );

    expect(container.firstChild).toBeNull();
  });

  it("names the recorded water when no mark of the course is inside it", () => {
    render(<DepthNotice report={REPORT} points={NORTH_SEA} courseName="North Sea race" />);

    expect(screen.getByTestId("depth-headline").textContent).toBe(
      "Water depth is not checked for this course.",
    );
    expect(screen.getByTestId("depth-notice").textContent).toContain(
      "The recorded depth covers San Francisco Bay and San Juan Islands only.",
    );
  });

  it("says part of the course was checked when only some marks are inside", () => {
    render(
      <DepthNotice
        report={REPORT}
        points={[NORTH_SEA[0], { latitude: 37.81, longitude: -122.45 }]}
        courseName="A mixed course"
      />,
    );

    expect(screen.getByTestId("depth-headline").textContent).toBe(
      "Water depth is checked for part of this course only.",
    );
  });

  it("says the grid could not be read when there is none", () => {
    render(
      <DepthNotice
        report={{
          available: false,
          source: null,
          retrieved_at: null,
          cell_deg: null,
          boxes: [],
        }}
        points={NORTH_SEA}
        courseName="North Sea race"
      />,
    );

    expect(screen.getByTestId("depth-headline").textContent).toBe(
      "Water depth is not checked: the recorded depth could not be read.",
    );
  });

  it("opens the steps, and copies the request they talk about", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });

    render(<DepthNotice report={REPORT} points={NORTH_SEA} courseName="North Sea race" />);
    expect(screen.queryByTestId("depth-steps")).toBeNull();

    fireEvent.click(screen.getByTestId("depth-help"));

    expect(screen.getByTestId("depth-steps").textContent).toContain(
      "scripts/build-depth-mask.py",
    );
    fireEvent.click(screen.getByTestId("depth-copy"));

    await waitFor(() => expect(screen.getByTestId("depth-copied")).toBeTruthy());
    expect(writeText).toHaveBeenCalledWith(
      expect.stringContaining("Please record water depth for North Sea race."),
    );
  });

  it("shows no steps when the browser has no clipboard to copy with", () => {
    vi.stubGlobal("navigator", {});

    render(<DepthNotice report={REPORT} points={NORTH_SEA} courseName="North Sea race" />);
    fireEvent.click(screen.getByTestId("depth-help"));
    fireEvent.click(screen.getByTestId("depth-copy"));

    expect(screen.queryByTestId("depth-copied")).toBeNull();
  });
});
