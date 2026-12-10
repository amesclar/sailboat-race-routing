import { describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import type { Place } from "./api";
import { PlaceSearch } from "./PlaceSearch";
import { PLACE_SEARCH_DEBOUNCE_MS } from "./places";

const PEAPOD: Place = {
  id: 4,
  venue: "Southern Sound Series",
  name: "Peapod Rocks",
  code: "WP03",
  latitude: 48.44,
  longitude: -122.66,
  kind: "buoy",
  status: "confirmed",
  method: "capture",
  zoom: 14,
  precision_m: 3,
  needs_review: false,
  captured_by: "Fred",
  captured_at: "2026-12-01T10:00:00Z",
  aliases: ["Peapod"],
  coordinate_decimal: "48.4400, -122.6600",
  coordinate_minutes: "48°26.400' N, 122°39.600' W",
};

function answer(body: unknown, status = 200) {
  const fetchMock = vi.fn(async () => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("the place search", () => {
  it("asks the library once the typing pauses, and offers what matches", async () => {
    const fetchMock = answer([PEAPOD]);
    render(<PlaceSearch onPick={() => {}} />);
    const field = screen.getByLabelText("Location search");
    expect(field).toBeEnabled();
    fireEvent.change(field, { target: { value: "Peapod" } });
    await waitFor(() => expect(screen.getByRole("option")).toBeTruthy(), {
      timeout: PLACE_SEARCH_DEBOUNCE_MS + 1_000,
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/places?q=Peapod",
      expect.objectContaining({ signal: expect.anything() }),
    );
    expect(screen.getByRole("option").textContent).toContain("Peapod Rocks · WP03");
    expect(screen.getByRole("option").textContent).toContain("±3 m, from a zoom 14 capture");
  });

  it("says when nothing matches", async () => {
    answer([]);
    render(<PlaceSearch onPick={() => {}} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "Nowhere" } });
    await waitFor(() =>
      expect(screen.getByText(/No saved place matches “Nowhere”/)).toBeTruthy(),
    );
  });

  it("says when the request failed", async () => {
    answer({ detail: "database is away" }, 503);
    render(<PlaceSearch onPick={() => {}} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "Peapod" } });
    await waitFor(() => expect(screen.getByText(/The search failed: the search answered 503/)).toBeTruthy());
  });

  it("picks the active result with Enter and the arrow keys", async () => {
    answer([PEAPOD, { ...PEAPOD, id: 5, name: "Peapod Reef", code: "WP04" }]);
    const onPick = vi.fn();
    render(<PlaceSearch onPick={onPick} />);
    const field = screen.getByLabelText("Location search");
    fireEvent.change(field, { target: { value: "Peapod" } });
    await waitFor(() => expect(screen.getAllByRole("option")).toHaveLength(2));
    fireEvent.keyDown(field, { key: "ArrowDown" });
    fireEvent.keyDown(field, { key: "Enter" });
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ name: "Peapod Reef" }));
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("closes the list on Escape and keeps the words", async () => {
    answer([PEAPOD]);
    render(<PlaceSearch onPick={() => {}} />);
    const field = screen.getByLabelText("Location search");
    fireEvent.change(field, { target: { value: "Peapod" } });
    await waitFor(() => expect(screen.getByRole("listbox")).toBeTruthy());
    act(() => {
      fireEvent.keyDown(field, { key: "Escape" });
    });
    expect(screen.queryByRole("listbox")).toBeNull();
    expect((field as HTMLInputElement).value).toBe("Peapod");
  });

  it("asks nothing for a single letter", async () => {
    const fetchMock = answer([PEAPOD]);
    render(<PlaceSearch onPick={() => {}} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "P" } });
    await new Promise((resolve) => setTimeout(resolve, PLACE_SEARCH_DEBOUNCE_MS + 50));
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("listbox")).toBeNull();
  });
});
