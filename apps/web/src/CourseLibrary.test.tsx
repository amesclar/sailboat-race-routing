// The stored-course list: what it reads, what it asks before it acts, and what it says when the
// server refuses (SCRUM-766).

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Course } from "./api";
import { CourseLibrary } from "./CourseLibrary";

function stored(id: number, overrides: Partial<Course> = {}): Course {
  return {
    id,
    leg_id: 5,
    version: 1,
    source_quote: null,
    created_at: "2026-12-07T10:00:00Z",
    marks: [
      { id: id * 10, name: "Start", latitude: 47.28, longitude: -122.44, position: 0, rounding: null },
      { id: id * 10 + 1, name: "Finish", latitude: 47.31, longitude: -122.51, position: 1, rounding: null },
    ],
    ...overrides,
  };
}

type Reply = { status?: number; body?: unknown };
type Handler = (method: string, url: string) => Reply;

function mockApi(handler: Handler) {
  const calls: { method: string; url: string }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const url = String(input);
    calls.push({ method, url });
    const { status = 200, body = null } = handler(method, url);
    return {
      ok: status < 400,
      status,
      json: async () => body,
      blob: async () => new Blob(),
    } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}

const LISTED: Handler = (method, url) => {
  if (method === "GET" && url === "/api/v1/legs/5/courses") {
    return { body: [stored(11), stored(12, { source_quote: "SI 7.1" })] };
  }
  if (method === "DELETE" && url === "/api/v1/courses/11") return { status: 204 };
  if (method === "DELETE" && url === "/api/v1/courses/12") {
    return { status: 409, body: { detail: 'course: the saved run "Sunday morning" still pins it' } };
  }
  return { status: 404, body: { detail: `no route for ${method} ${url}` } };
};

function show(props: Partial<Parameters<typeof CourseLibrary>[0]> = {}) {
  const onSelect = vi.fn();
  const onClear = vi.fn();
  const onDeleted = vi.fn();
  render(
    <CourseLibrary
      legId={5}
      selectedId={null}
      marksOnScreen={0}
      unsaved={false}
      onSelect={onSelect}
      onClear={onClear}
      onDeleted={onDeleted}
      {...props}
    />,
  );
  return { onSelect, onClear, onDeleted };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the stored-course list", () => {
  it("shows each mark's note beside its frame in the row (SCRUM-758)", async () => {
    mockApi((method, url) =>
      method === "GET" && url === "/api/v1/legs/5/courses"
        ? {
            body: [
              stored(11, {
                marks: [
                  {
                    id: 110,
                    name: "Start",
                    latitude: 47.28,
                    longitude: -122.44,
                    position: 0,
                    rounding: null,
                    note: "start line, west end; leave to port",
                  },
                  {
                    id: 111,
                    name: "Finish",
                    latitude: 47.31,
                    longitude: -122.51,
                    position: 1,
                    rounding: null,
                    note: null,
                  },
                ],
              }),
            ],
          }
        : LISTED(method, url),
    );
    show();

    // SCRUM-1455: one inline comma-separated list; a mark without a note reads `no rounding`.
    expect(await screen.findByTestId("course-marks-11")).toHaveTextContent(
      "M01: start line, west end; leave to port, M02: no rounding",
    );
  });

  it("caps the mark list at one line's worth, names +N, and shows all on Show all (SCRUM-1455, SCRUM-1513)", async () => {
    const marks = [0, 1, 2, 3, 4, 5].map((position) => ({
      id: 200 + position,
      name: `M${position + 1}`,
      latitude: 47.2 + position * 0.01,
      longitude: -122.4 - position * 0.01,
      position,
      rounding: null,
      note: position === 0 ? "start" : position === 5 ? "finish" : null,
    }));
    mockApi((method, url) =>
      method === "GET" && url === "/api/v1/legs/5/courses"
        ? { body: [stored(11, { marks })] }
        : LISTED(method, url),
    );
    show();

    const list = await screen.findByTestId("course-marks-11");
    expect(list).toHaveTextContent("M01: start, M02: no rounding, +4");
    expect(list).not.toHaveTextContent("M03");
    const toggle = screen.getByRole("button", { name: "Show all" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(screen.getByTestId("course-marks-11")).toHaveTextContent(
      "M03: no rounding, M04: no rounding, M05: no rounding, M06: finish",
    );
    expect(screen.getByTestId("course-marks-11")).not.toHaveTextContent("+4");
    fireEvent.click(screen.getByRole("button", { name: "Show less" }));
    expect(screen.getByTestId("course-marks-11")).toHaveTextContent("M01: start, M02: no rounding, +4");
  });

  it("lists the leg's courses newest first, with the one in use marked", async () => {
    mockApi(LISTED);
    show({ selectedId: 11 });

    // A row names its marks, length, version and stored date, with no Official/Verified label
    // (SCRUM-1455); the source line or `Placed on the map` sits below it.
    expect(await screen.findByTestId("course-12")).toHaveTextContent(/2 marks · .* nm · v1/);
    expect(screen.queryByText(/Official course|Verified course/)).toBeNull();
    expect(screen.getByText("SI 7.1")).toBeInTheDocument();
    expect(screen.getByTestId("course-source-11")).toHaveTextContent("Placed on the map");
    expect(screen.getByTestId("course-11")).toHaveTextContent("in use");
    // The row carries a checkbox, ticked on the course in use, and it is still pressable (SCRUM-949).
    expect(screen.getByTestId("select-11")).toHaveAttribute("aria-checked", "true");
    expect(screen.getByTestId("select-11")).toBeEnabled();
    expect(screen.getByTestId("select-12")).toHaveAttribute("aria-checked", "false");
  });

  it("clears the chosen row, moves the choice, and ticks one row at a time (SCRUM-949)", async () => {
    mockApi(LISTED);
    const { onSelect, onClear } = show({ selectedId: 11 });

    fireEvent.click(await screen.findByTestId("select-11"));
    expect(onClear).toHaveBeenCalledTimes(1);
    expect(onSelect).not.toHaveBeenCalled();

    // A cleared row is a choice again, and picking another row does not ask: the marks it would
    // replace were the cleared course's own.
    fireEvent.click(screen.getByTestId("select-12"));
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect((onSelect.mock.calls[0] as [Course])[0].id).toBe(12);
    expect(onClear).toHaveBeenCalledTimes(1);
  });

  it("says so when the leg holds no course", async () => {
    mockApi(() => ({ body: [] }));
    show();

    expect(await screen.findByText(/No courses stored for this leg yet/)).toBeInTheDocument();
  });

  it("selects a course without asking when nothing is on screen", async () => {
    mockApi(LISTED);
    const { onSelect } = show();

    fireEvent.click(await screen.findByTestId("select-12"));

    expect(onSelect).toHaveBeenCalledTimes(1);
    expect((onSelect.mock.calls[0] as [Course])[0].id).toBe(12);
  });

  it("asks before a course replaces the marks on screen, and can keep them", async () => {
    mockApi(LISTED);
    const { onSelect } = show({ marksOnScreen: 3, unsaved: true });

    fireEvent.click(await screen.findByTestId("select-11"));
    expect(onSelect).not.toHaveBeenCalled();
    expect(screen.getByText(/Replace the 3 marks on screen/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Keep them" }));
    expect(onSelect).not.toHaveBeenCalled();
    expect(screen.queryByText(/Replace the 3 marks on screen/)).toBeNull();

    fireEvent.click(screen.getByTestId("select-11"));
    fireEvent.click(screen.getByRole("button", { name: "Replace them" }));
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect((onSelect.mock.calls[0] as [Course])[0].id).toBe(11);
  });

  it("deletes a course after asking, and drops the row", async () => {
    const calls = mockApi(LISTED);
    const { onDeleted } = show();

    fireEvent.click(await screen.findByTestId("delete-11"));
    expect(screen.getByText(/Delete this course from the leg\?/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Delete it" }));

    await waitFor(() =>
      expect(calls.some((call) => call.method === "DELETE" && call.url === "/api/v1/courses/11")).toBe(
        true,
      ),
    );
    await waitFor(() => expect(screen.queryByTestId("course-11")).toBeNull());
    expect(onDeleted).toHaveBeenCalledTimes(1);
  });

  it("shows the server's refusal and keeps the row", async () => {
    mockApi(LISTED);
    show();

    fireEvent.click(await screen.findByTestId("delete-12"));
    fireEvent.click(screen.getByRole("button", { name: "Delete it" }));

    expect((await screen.findByRole("alert")).textContent).toBe(
      'course: the saved run "Sunday morning" still pins it',
    );
    expect(screen.getByTestId("course-12")).toBeInTheDocument();
  });

  it("shows the failure when the list cannot be read", async () => {
    mockApi(() => ({ status: 500, body: { detail: "legs: no leg with that id" } }));
    show();

    expect((await screen.findByRole("alert")).textContent).toBe("legs: no leg with that id");
  });
});
