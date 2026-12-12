import { describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { PlaceSearch } from "./PlaceSearch";
import { PLACE_SEARCH_DEBOUNCE_MS, type PlaceLookup } from "./places";

const PORTLAND: PlaceLookup = {
  name: "Portland",
  region: "Oregon",
  country: "United States",
  latitude: 45.5202471,
  longitude: -122.674194,
};

const PORTLAND_VICTORIA: PlaceLookup = {
  name: "Portland",
  region: "Victoria",
  country: "Australia",
  latitude: -38.3475,
  longitude: 141.6042,
};

/** A fetch stand-in that answers every lookup with these places. */
function answer(body: unknown, status = 200) {
  const fetchMock = vi.fn().mockResolvedValue({
    ok: status < 400,
    status,
    json: async () => body,
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("the place search", () => {
  it("looks the place up once the typing pauses, and offers what it found", async () => {
    const fetchMock = answer([PORTLAND, PORTLAND_VICTORIA]);
    render(<PlaceSearch onPick={() => {}} />);
    const field = screen.getByLabelText("Location search");
    expect(field).toBeEnabled();
    fireEvent.change(field, { target: { value: "Portland" } });
    await waitFor(() => expect(screen.getAllByRole("option")).toHaveLength(2), {
      timeout: PLACE_SEARCH_DEBOUNCE_MS + 1_000,
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/place-lookup?q=Portland",
      expect.objectContaining({ signal: expect.anything() }),
    );
    // The list says what tells two places of the same name apart, and names the source's licence.
    expect(screen.getAllByRole("option")[0].textContent).toBe("Portland · Oregon, United States");
    expect(screen.getAllByRole("option")[1].textContent).toBe("Portland · Victoria, Australia");
    expect(screen.getByText(/OpenStreetMap/)).toHaveTextContent("ODbL");
  });

  it("says when nothing matches", async () => {
    answer([]);
    render(<PlaceSearch onPick={() => {}} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "Nowhere" } });
    await waitFor(() => expect(screen.getByText(/No place matches “Nowhere”/)).toBeTruthy());
  });

  it("says the lookup failed rather than sitting on Looking", async () => {
    answer({ detail: "the place lookup could not be reached" }, 502);
    render(<PlaceSearch onPick={() => {}} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "Portland" } });
    await waitFor(() =>
      expect(screen.getByText(/The lookup failed: the lookup answered 502/)).toBeTruthy(),
    );
    expect(screen.queryByRole("listbox")).toBeTruthy();
    expect(screen.queryAllByRole("option")).toHaveLength(0);
  });

  it("says the lookup failed when the request itself fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("the network is away")));
    render(<PlaceSearch onPick={() => {}} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "Portland" } });
    await waitFor(() =>
      expect(screen.getByText(/The lookup failed: the network is away/)).toBeTruthy(),
    );
  });

  it("picks the active result with Enter and the arrow keys, and closes the list", async () => {
    answer([PORTLAND, PORTLAND_VICTORIA]);
    const onPick = vi.fn();
    render(<PlaceSearch onPick={onPick} />);
    const field = screen.getByLabelText("Location search");
    fireEvent.change(field, { target: { value: "Portland" } });
    await waitFor(() => expect(screen.getAllByRole("option")).toHaveLength(2));
    fireEvent.keyDown(field, { key: "ArrowDown" });
    fireEvent.keyDown(field, { key: "Enter" });
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ region: "Victoria" }));
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("picks a result with a click", async () => {
    answer([PORTLAND]);
    const onPick = vi.fn();
    render(<PlaceSearch onPick={onPick} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "Portland" } });
    await waitFor(() => expect(screen.getByRole("option")).toBeTruthy());
    fireEvent.click(screen.getByRole("option"));
    expect(onPick).toHaveBeenCalledWith(PORTLAND);
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("closes the list on Escape and keeps the words", async () => {
    answer([PORTLAND]);
    render(<PlaceSearch onPick={() => {}} />);
    const field = screen.getByLabelText("Location search");
    fireEvent.change(field, { target: { value: "Portland" } });
    await waitFor(() => expect(screen.getByRole("listbox")).toBeTruthy());
    act(() => {
      fireEvent.keyDown(field, { key: "Escape" });
    });
    expect(screen.queryByRole("listbox")).toBeNull();
    expect((field as HTMLInputElement).value).toBe("Portland");
  });

  it("asks nothing for a single letter", async () => {
    const fetchMock = answer([PORTLAND]);
    render(<PlaceSearch onPick={() => {}} />);
    fireEvent.change(screen.getByLabelText("Location search"), { target: { value: "P" } });
    await new Promise((resolve) => setTimeout(resolve, PLACE_SEARCH_DEBOUNCE_MS + 50));
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("listbox")).toBeNull();
  });
});
