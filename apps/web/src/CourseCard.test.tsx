import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Leg } from "./api";
import { CourseCard } from "./CourseCard";
import { RACE, ROUTES, mockApi } from "./runTestKit";
import { DEFAULT_SETTINGS } from "./settings";
import { useAct } from "./useAct";
import { useCourse } from "./useCourse";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** The course card with the page's shared parts, and a readout of the marks it holds. */
function CourseHarness({ leg = RACE.legs[0] as Leg | undefined }: { leg?: Leg | null }) {
  const { busy, act } = useAct();
  const course = useCourse({ leg: leg ?? null, act });
  return (
    <>
      <CourseCard
        course={course}
        leg={leg ?? null}
        units={DEFAULT_SETTINGS.units}
        busy={busy}
      />
      <output data-testid="marks">{course.course.length}</output>
    </>
  );
}

/** The marks of a GPX file, as the browser's file field carries them. */
function gpxFile(names: string[]): File {
  const marks = names
    .map(
      (name, index) =>
        `<wpt lat="${47.28 + index / 100}" lon="${-122.44 + index / 100}"><name>${name}</name></wpt>`,
    )
    .join("");
  return new File(
    [`<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">${marks}</gpx>`],
    "course.gpx",
    { type: "application/gpx+xml" },
  );
}

/** Pick a file in the card's own field. */
function pick(file: File) {
  fireEvent.change(screen.getByLabelText("Import a GPX course"), { target: { files: [file] } });
}

describe("CourseCard", () => {
  it("asks before a file replaces the marks on the chart (SCRUM-892)", async () => {
    const { posted } = mockApi(ROUTES);
    render(<CourseHarness />);

    await screen.findByLabelText("Import a GPX course");
    pick(gpxFile(["Start", "Finish"]));
    await waitFor(() => expect(screen.getByTestId("marks")).toHaveTextContent("2"));

    // A second file over drawn marks asks once, and stores nothing while it waits.
    pick(gpxFile(["Start", "Buoy", "Finish"]));
    expect(await screen.findByLabelText("Replace the marks on the chart")).toHaveTextContent(
      "Replace the 2 marks on the chart?",
    );
    expect(posted.filter((call) => call.url === "/api/v1/legs/5/courses")).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Keep them" }));
    expect(screen.queryByLabelText("Replace the marks on the chart")).toBeNull();
    expect(screen.getByTestId("marks")).toHaveTextContent("2");
    expect(posted.filter((call) => call.url === "/api/v1/legs/5/courses")).toHaveLength(1);

    // The same file again, answered with Replace them, is the course on the chart.
    pick(gpxFile(["Start", "Buoy", "Finish"]));
    fireEvent.click(await screen.findByRole("button", { name: "Replace them" }));

    await waitFor(() => expect(screen.getByTestId("marks")).toHaveTextContent("3"));
    expect(posted.filter((call) => call.url === "/api/v1/legs/5/courses")).toHaveLength(2);
  });

  it("shows a stored course the leg holds when the crew picks its row (SCRUM-766)", async () => {
    const stored = {
      id: 21,
      leg_id: 5,
      kind: "verified",
      version: 1,
      source_quote: null,
      created_at: "2026-12-07T10:00:00Z",
      marks: [
        { id: 1, name: "Start", latitude: 48.5, longitude: -122.9, position: 0, rounding: null },
        { id: 2, name: "Finish", latitude: 48.6, longitude: -122.8, position: 1, rounding: null },
      ],
    };
    mockApi((method, url, body) =>
      method === "GET" && url === "/api/v1/legs/5/courses"
        ? { body: [stored] }
        : ROUTES(method, url, body),
    );
    render(<CourseHarness />);

    const library = await screen.findByLabelText("Available courses");
    fireEvent.click(await within(library).findByTestId("select-21"));

    await waitFor(() => expect(screen.getByTestId("marks")).toHaveTextContent("2"));
    expect(screen.getByTestId("select-21")).toHaveAttribute("aria-checked", "true");
  });
});
