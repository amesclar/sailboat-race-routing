import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { postJson, request } from "./api";
import { DepthNotice } from "./DepthNotice";
import type { DepthRecording, DepthReport } from "./depth";

vi.mock("./api", () => ({ postJson: vi.fn(), request: vi.fn() }));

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

const STARTED: DepthRecording = {
  id: "abc123",
  state: "queued",
  name: "North Sea race",
  west: 2.95,
  south: 55.95,
  east: 3.15,
  north: 56.15,
  day: null,
  source: null,
  reason: null,
};

const DONE: DepthRecording = {
  ...STARTED,
  state: "done",
  day: "2026-12-10",
  source: "NOAA ENC Depth_Area (DEPARE), 1 km cells, MLLW: Course at 2.950, 55.950",
};

afterEach(() => {
  vi.mocked(postJson).mockReset();
  vi.mocked(request).mockReset();
});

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
    expect(screen.getByTestId("depth-record").textContent).toBe(
      "Record water depth for this course",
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

  it("says the grid could not be read when there is none, and offers no recording", () => {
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
    expect(screen.queryByTestId("depth-record")).toBeNull();
  });

  it("shows the box and the time before the press, then follows the job to its day", async () => {
    vi.mocked(postJson).mockResolvedValue(STARTED);
    vi.mocked(request).mockResolvedValue(DONE);
    const onRecorded = vi.fn();

    render(
      <DepthNotice
        report={REPORT}
        points={NORTH_SEA}
        courseName="North Sea race"
        onRecorded={onRecorded}
      />,
    );

    expect(screen.getByTestId("depth-bounds").textContent).toBe(
      "Box: west 3.0000, south 56.0000, east 3.1000, north 56.1000.",
    );
    // The missing value says what is being fetched and the measured wait (SCRUM-952).
    expect(screen.getByTestId("depth-missing").textContent).toBe(
      "Required data not currently available. Retrieving data should take approximately 2 minutes.",
    );
    expect(screen.getByTestId("depth-time").textContent).toBe(
      "You can close this page; the recording continues.",
    );

    fireEvent.click(screen.getByTestId("depth-record"));

    expect(postJson).toHaveBeenCalledWith("/api/v1/depth/recordings", {
      west: 3.0,
      south: 56.0,
      east: 3.1,
      north: 56.1,
      name: "North Sea race",
    });
    await waitFor(() => expect(screen.getByTestId("depth-stage").textContent).toContain("queued"));

    await waitFor(
      () =>
        expect(screen.getByTestId("depth-headline").textContent).toBe(
          "Water depth is now checked for this course (NOAA ENC DEPARE, 2026-12-10).",
        ),
      { timeout: 4000 },
    );
    expect(request).toHaveBeenCalledWith("/api/v1/depth/recordings/abc123");
    expect(onRecorded).toHaveBeenCalledTimes(1);
  });

  it("keeps the notice and says why in one sentence when the job fails", async () => {
    vi.mocked(postJson).mockResolvedValue({
      ...STARTED,
      state: "failed",
      reason: "the depth service answered 500",
    });

    render(<DepthNotice report={REPORT} points={NORTH_SEA} courseName="North Sea race" />);
    fireEvent.click(screen.getByTestId("depth-record"));

    await waitFor(() =>
      expect(screen.getByTestId("depth-failure").textContent).toBe(
        "the depth service answered 500",
      ),
    );
    expect(screen.getByTestId("depth-headline").textContent).toBe(
      "Water depth is not checked for this course.",
    );
  });

  it("says what the service answered when the press itself fails", async () => {
    vi.mocked(postJson).mockRejectedValue(
      new Error("this deployment has no place to keep a recording"),
    );

    render(<DepthNotice report={REPORT} points={NORTH_SEA} courseName="North Sea race" />);
    fireEvent.click(screen.getByTestId("depth-record"));

    await waitFor(() =>
      expect(screen.getByTestId("depth-failure").textContent).toBe(
        "this deployment has no place to keep a recording",
      ),
    );
  });
});
