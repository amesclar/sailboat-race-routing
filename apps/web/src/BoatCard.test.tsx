import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { type ReactNode, useEffect, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type Boat, type BoatType, describe as describeFailure, request } from "./api";
import { BoatCard } from "./BoatCard";
import { PolarView } from "./PolarView";
import { type Handler, ROUTES, STORED_TYPE, MARGARET, BOAT, POLAR, mockApi } from "./runTestKit";
import { DEFAULT_SETTINGS, PRESET_UNITS } from "./settings";
import type { Units } from "./units";
import { useAct } from "./useAct";
import { useBoats } from "./useBoats";
import type { BoatFold } from "./planSections";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/**
 * The boat card with the page's shared parts: one busy flag, one refusal, and the two values the
 * plan would read. The page's own tests drive the same card through the page.
 */
function BoatHarness({
  units = DEFAULT_SETTINGS.units,
  children,
}: {
  units?: Units;
  children?: ReactNode;
}) {
  const { busy, setError, act } = useAct();
  const boat = useBoats({
    units,
    act,
    onError: setError,
    onPlanCleared: () => undefined,
    onBoatChosen: () => undefined,
  });
  const [margin, setMargin] = useState("2");
  const [fold, setFold] = useState<BoatFold>("boats");
  const { adopt } = boat;
  useEffect(() => {
    let active = true;
    void (async () => {
      const [loadedBoats, loadedTypes] = await Promise.all([
        request<Boat[]>("/api/v1/boats"),
        request<BoatType[]>("/api/v1/boat-types"),
      ]);
      if (active) {
        await adopt(loadedBoats, loadedTypes);
      }
    })().catch((reason: unknown) => setError(describeFailure(reason)));
    return () => {
      active = false;
    };
  }, [adopt, setError]);
  return (
    <BoatCard
      boat={boat}
      units={units}
      busy={busy}
      marginPercent={margin}
      onMargin={setMargin}
      onError={setError}
      polarNeeded="Boat needs polar to plan course. Please assign a polar."
      fold={fold}
      onFold={setFold}
    >
      {children}
    </BoatCard>
  );
}

describe("BoatCard", () => {
  it("narrows the boat list as the crew types, and Enter picks the first match (SCRUM-892)", async () => {
    const { fetchMock } = mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - J/120"));
    fireEvent.change(field, { target: { value: "marg" } });
    expect(
      within(screen.getByRole("listbox", { name: "Boats" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["J/120 - Margaret II"]);

    fireEvent.keyDown(field, { key: "Enter" });

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
      ).toBe(true),
    );
    await waitFor(() => expect(field).toHaveValue("J/120 - Margaret II"));
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("finds a boat by its class as well as by its name (SCRUM-1094)", async () => {
    const OLSON = { ...MARGARET, id: 3, name: "Windward", type: "Olson 25" };
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [BOAT, MARGARET, OLSON] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      if (url === "/api/v1/boats/3/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    const field = await screen.findByRole("combobox", { name: "Boat" });
    // "ol" is in the class, not in the boat's name: the round typed exactly this (round SCRUM-1050).
    fireEvent.change(field, { target: { value: "ol" } });

    expect(
      within(screen.getByRole("listbox", { name: "Boats" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Olson 25 - Windward"]);
  });

  it("lists the saved boats with the class boat first and loads the chosen one", async () => {
    const { fetchMock } = mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - J/120"));
    fireEvent.focus(field);
    const options = within(screen.getByRole("listbox", { name: "Boats" })).getAllByRole("option");
    expect(options.map((option) => option.textContent)).toEqual([
      "J/120 - J/120",
      "J/120 - Margaret II",
    ]);
    expect(options[0]).toHaveAttribute("aria-selected", "true");

    fireEvent.click(screen.getByRole("option", { name: "J/120 - Margaret II" }));
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
      ).toBe(true),
    );
    await waitFor(() => expect(field).toHaveValue("J/120 - Margaret II"));
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("puts the no-polar sentence under the boat selector (SCRUM-1237, SCRUM-1364)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    const field = await screen.findByRole("combobox", { name: "Boat" });
    fireEvent.focus(field);
    fireEvent.click(screen.getByRole("option", { name: "J/120 - Margaret II" }));

    const strip = await screen.findByTestId("polar-strip");
    await waitFor(() =>
      expect(strip).toHaveTextContent("Boat needs polar to plan course. Please assign a polar."),
    );
    const row = field.parentElement?.parentElement?.parentElement;
    expect(row?.parentElement).toContainElement(strip);
    expect(row!.compareDocumentPosition(strip) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("keeps the boat row free of an import trigger and shows the polar view only in its fold (SCRUM-1364)", async () => {
    mockApi(ROUTES);
    render(
      <BoatHarness>
        <span data-testid="polar-child" />
      </BoatHarness>,
    );

    await screen.findByRole("combobox", { name: "Boat" });
    expect(screen.queryByTestId("import-polar-table")).toBeNull();
    expect(screen.queryByTestId("polar-child")).toBeNull();
    fireEvent.click(screen.getByTestId("boat-fold-polars"));
    expect(screen.getByTestId("polar-child")).toBeInTheDocument();
  });

  it("carries no Find at ORC link or ORC/PHRF wording on the boat row (SCRUM-1213)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    const field = await screen.findByRole("combobox", { name: "Boat" });
    fireEvent.focus(field);
    fireEvent.click(screen.getByRole("option", { name: "J/120 - Margaret II" }));
    await screen.findByTestId("polar-strip");
    expect(screen.queryByTestId("find-at-orc")).toBeNull();
    expect(screen.queryByTestId("orc-note")).toBeNull();
    expect(document.body.textContent ?? "").not.toMatch(/\b(ORC|PHRF)\b/i);
    // Nothing in that row is inert: the class button that did nothing is gone.
    expect(screen.queryByTestId("search-polar-class")).toBeNull();
  });

  it("shows Type, the polar-through-type line, Dimensions and Crew performance with their defaults (SCRUM-1365)", async () => {
    const types = [
      { ...STORED_TYPE, id: 1, name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13 },
      { ...STORED_TYPE, id: 2, name: "San Juan 24", loa_m: 7.32, beam_m: 2.13, draft_m: 1.22 },
      { ...STORED_TYPE, id: 3, name: "Olson 25", loa_m: 7.62, beam_m: 2.51, draft_m: 1.37 },
    ];
    mockApi((method, url, body) =>
      url === "/api/v1/boat-types" ? { body: types } : ROUTES(method, url, body),
    );
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    const form = screen.getByTestId("new-boat-form");
    const select = within(form).getByLabelText("Type") as HTMLSelectElement;
    expect(select).toBe(screen.getByTestId("boat-type"));
    expect([...select.options].map((option) => option.text)).toEqual([
      "J/120",
      "San Juan 24",
      "Olson 25",
    ]);
    expect(select.value).toBe("1");
    expect(within(form).getByText(/Polars are assigned through boat type/)).toHaveTextContent(
      "Polars are assigned through boat type. Please change boat type to change polar.",
    );
    expect(within(form).getByRole("group", { name: "Dimensions" })).toBeInTheDocument();
    expect(within(form).getByRole("group", { name: "Crew performance" })).toBeInTheDocument();
    expect(within(form).getByLabelText("LOA, m")).toHaveValue(12.09);
    expect(within(form).getByLabelText("Beam, m")).toHaveValue(3.65);
    expect(within(form).getByLabelText("Draft, m")).toHaveValue(2.13);
    expect(within(form).getByLabelText("Boat/Sail age correction")).toHaveValue(1);
    expect(within(form).getByText(/^Adjustment factor for boat\/sail age/)).toHaveTextContent(
      "Adjustment factor for boat/sail age >1 is better than polar performance",
    );
    expect(within(form).getByLabelText("Sail change duration, s")).toHaveValue(90);
    expect(within(form).getByLabelText("Tack/gybe duration, s")).toHaveValue(15);
    expect(within(form).getByLabelText(/^Sail inventory/)).toBeInTheDocument();
    expect(within(form).getByTestId("create-boat-run")).toHaveTextContent("Save the boat");
    expect(within(form).queryByTestId("boat-margin")).toBeNull();
    // The margin keeps its own control outside the boat form.
    expect(screen.getByTestId("sail-change-margin")).toBeInTheDocument();
    expect(within(form).queryByTestId("sail-change-margin")).toBeNull();

    fireEvent.change(select, { target: { value: "3" } });

    expect(select.value).toBe("3");
    expect(within(form).getByLabelText("LOA, m")).toHaveValue(7.62);
    expect(within(form).getByLabelText("Beam, m")).toHaveValue(2.51);
    expect(within(form).getByLabelText("Draft, m")).toHaveValue(1.37);
  });

  it("reads and saves changed dimensions in the settings units on the linked type (SCRUM-1365)", async () => {
    const type = { ...STORED_TYPE, id: 1, name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13, source: "class" };
    const called: { method: string; url: string; body: unknown }[] = [];
    const { posted } = mockApi((method, url, body) => {
      if (method === "GET" && url === "/api/v1/boats") return { body: [] };
      if (url === "/api/v1/boat-types") return { body: [type] };
      if (method === "PUT" && url === "/api/v1/boat-types/1") {
        const payload = body as { loa_m: number; beam_m: number; draft_m: number };
        called.push({ method, url, body });
        return { body: { ...type, loa_m: payload.loa_m, beam_m: payload.beam_m, draft_m: payload.draft_m } };
      }
      if (method === "POST" && url === "/api/v1/boats") {
        called.push({ method, url, body });
        return { status: 201, body: { ...BOAT, id: 9, boat_type_id: 1 } };
      }
      return ROUTES(method, url, body);
    });
    render(<BoatHarness units={PRESET_UNITS.imperial} />);

    const form = await screen.findByTestId("new-boat-form");
    expect(within(form).getByLabelText("LOA, ft")).toHaveValue(39.67);
    expect(within(form).getByLabelText("Beam, ft")).toHaveValue(11.98);
    expect(within(form).getByLabelText("Draft, ft")).toHaveValue(6.99);

    fireEvent.change(within(form).getByLabelText("LOA, ft"), { target: { value: "40" } });
    fireEvent.click(within(form).getByTestId("create-boat-run"));

    await waitFor(() => expect(called.some((call) => call.method === "PUT")).toBe(true));
    const put = called.find((call) => call.method === "PUT")?.body as {
      name: string;
      loa_m: number;
      beam_m: number;
      draft_m: number;
      source: string;
    };
    expect(put.name).toBe("J/120");
    expect(put.loa_m).toBeCloseTo(12.192, 3);
    expect(put.beam_m).toBeCloseTo(3.65, 3);
    expect(put.draft_m).toBeCloseTo(2.13, 3);
    expect(put.source).toBe("class");
    expect(posted.some((call) => call.url === "/api/v1/boats")).toBe(true);
  });

  it("converts the open boat form's lengths when the units change (SCRUM-1449)", async () => {
    const type = {
      ...STORED_TYPE,
      id: 1,
      name: "J/120",
      loa_m: 12.09,
      beam_m: 3.65,
      draft_m: 2.13,
      source: "class",
    };
    mockApi((method, url, body) => {
      if (method === "GET" && url === "/api/v1/boats") return { body: [] };
      if (url === "/api/v1/boat-types") return { body: [type] };
      return ROUTES(method, url, body);
    });
    const { rerender } = render(<BoatHarness units={PRESET_UNITS.metric} />);

    const form = await screen.findByTestId("new-boat-form");
    expect(within(form).getByLabelText("LOA, m")).toHaveValue(12.09);
    expect(within(form).getByLabelText("Draft, m")).toHaveValue(2.13);

    rerender(<BoatHarness units={PRESET_UNITS.imperial} />);
    expect(within(form).getByLabelText("LOA, ft")).toHaveValue(39.67);
    expect(within(form).getByLabelText("Beam, ft")).toHaveValue(11.98);
    expect(within(form).getByLabelText("Draft, ft")).toHaveValue(6.99);

    rerender(<BoatHarness units={PRESET_UNITS.metric} />);
    expect(within(form).getByLabelText("LOA, m")).toHaveValue(12.09);
  });

  it("prefills Type, dimensions, age correction and crew durations on edit (SCRUM-1365)", async () => {
    const type = { ...STORED_TYPE, id: 1, name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13 };
    const boat = {
      ...BOAT,
      boat_type_id: 1,
      adjustment_factor: 0.92,
      sail_change_penalty_seconds: 120,
      tack_gybe_penalty_seconds: 30,
    };
    const calls: { method: string; url: string; body: unknown }[] = [];
    mockApi((method, url, body) => {
      calls.push({ method, url, body });
      if (url === "/api/v1/boats" && method === "GET") return { body: [boat] };
      if (url === "/api/v1/boat-types") return { body: [type] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/1" && method === "PATCH") return { body: boat };
      return ROUTES(method, url, body);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("edit-boat"));
    const form = await screen.findByTestId("edit-boat-form");
    expect(within(form).getByLabelText("Type")).toHaveValue("1");
    expect(within(form).getByLabelText("LOA, m")).toHaveValue(12.09);
    expect(within(form).getByLabelText("Beam, m")).toHaveValue(3.65);
    expect(within(form).getByLabelText("Draft, m")).toHaveValue(2.13);
    expect(within(form).getByLabelText("Boat/Sail age correction")).toHaveValue(0.92);
    expect(within(form).getByLabelText("Sail change duration, s")).toHaveValue(120);
    expect(within(form).getByLabelText("Tack/gybe duration, s")).toHaveValue(30);
    expect(within(form).getByTestId("create-boat-run")).toHaveTextContent("Save the changes");
    expect(within(form).getByText(/Polars are assigned through boat type/)).toBeInTheDocument();

    fireEvent.change(within(form).getByLabelText("Sail change duration, s"), {
      target: { value: "75" },
    });
    fireEvent.click(within(form).getByTestId("create-boat-run"));
    await waitFor(() =>
      expect(calls.some((call) => call.url === "/api/v1/boats/1" && call.method === "PATCH")).toBe(true),
    );
    const patch = calls.find((call) => call.url === "/api/v1/boats/1" && call.method === "PATCH")?.body as {
      sail_change_penalty_seconds: number;
      change_margin?: number;
    };
    expect(patch.sail_change_penalty_seconds).toBe(75);
    expect(patch.change_margin).toBeUndefined();
  });

  it("shows each seeded class once when the store returns its class rows (SCRUM-1230)", async () => {
    const seededTypes = [
      { ...STORED_TYPE, id: 1, name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13 },
      { ...STORED_TYPE, id: 2, name: "San Juan 24", loa_m: 7.32, beam_m: 2.13, draft_m: 1.22 },
      { ...STORED_TYPE, id: 3, name: "Olson 25", loa_m: 7.62, beam_m: 2.51, draft_m: 1.37 },
      STORED_TYPE,
    ];
    mockApi((method, url, body) =>
      url === "/api/v1/boat-types" ? { body: seededTypes } : ROUTES(method, url, body),
    );
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    const select = screen.getByTestId("boat-type") as HTMLSelectElement;
    expect([...select.options].map((option) => option.text)).toEqual([
      "J/120",
      "San Juan 24",
      "Olson 25",
      "Express 37",
    ]);
  });

  it("offers a stored hull in the Class list, and Add a type opens its form (SCRUM-951)", async () => {
    mockApi((method, url, body) =>
      url === "/api/v1/boat-types" ? { body: [STORED_TYPE] } : ROUTES(method, url, body),
    );
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    const select = screen.getByTestId("boat-type") as HTMLSelectElement;
    expect([...select.options].map((option) => option.text)).toEqual(["Express 37"]);

    fireEvent.change(select, { target: { value: String(STORED_TYPE.id) } });
    expect(select.value).toBe(String(STORED_TYPE.id));

    fireEvent.click(screen.getByTestId("boat-fold-types"));
    fireEvent.click(screen.getByTestId("add-boat-type"));

    expect(await screen.findByTestId("add-boat-type-form")).toBeInTheDocument();
  });

  it("adds a boat from the list, selects it and closes the form", async () => {
    const created = { id: 9, name: "J/111", type: "J/120", boat_type_id: 1 };
    const { posted } = mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/boats") return { body: [BOAT] };
      if (url === "/api/v1/boat-types") {
        return { body: [{ ...STORED_TYPE, id: 1, name: "J/120", source: "class" }] };
      }
      if (method === "POST" && url === "/api/v1/boats") return { status: 201, body: created };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/9/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    fireEvent.change(screen.getByLabelText(/^name$/i), { target: { value: "J/111" } });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    await waitFor(() => expect(posted.some((call) => call.url === "/api/v1/boats")).toBe(true));
    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - J/111"));
    // Both are the class hull, so the names order them: J/111, then the class boat's own name.
    fireEvent.focus(field);
    expect(
      within(screen.getByRole("listbox", { name: "Boats" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["J/120 - J/111", "J/120 - J/120"]);
    // The form links the boat to its stored type by id (SCRUM-1206): no name matching, no dims.
    const body = posted.find((call) => call.url === "/api/v1/boats")?.body as {
      boat_type_id?: number;
    };
    expect(body.boat_type_id).toBe(1);
    expect(screen.queryByTestId("create-boat-run")).toBeNull();
  });

  it("posts the boat's age correction and crew durations without the margin (SCRUM-1365)", async () => {
    const { posted } = mockApi((method, url) => {
      // No boat yet, so the card offers the form this test types into.
      if (method === "GET" && url === "/api/v1/boats") return { body: [] };
      if (url === "/api/v1/boat-types") {
        return { body: [{ ...STORED_TYPE, id: 1, name: "J/120", source: "class" }] };
      }
      if (method === "POST" && url === "/api/v1/boats") return { status: 201, body: BOAT };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness units={PRESET_UNITS.imperial} />);

    fireEvent.change(await screen.findByTestId("boat-adjustment"), { target: { value: "0.9" } });
    fireEvent.change(screen.getByTestId("boat-sail-change"), { target: { value: "120" } });
    fireEvent.change(screen.getByTestId("boat-tack-gybe"), { target: { value: "30" } });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    await waitFor(() => expect(posted.some((call) => call.url === "/api/v1/boats")).toBe(true));
    const body = posted.find((call) => call.url === "/api/v1/boats")?.body as {
      boat_type_id: number;
      adjustment_factor: number;
      change_margin?: number;
      sail_change_penalty_seconds: number;
      tack_gybe_penalty_seconds: number;
    };
    expect(body.boat_type_id).toBe(1);
    expect(body.adjustment_factor).toBeCloseTo(0.9, 3);
    expect(body.change_margin).toBeUndefined();
    expect(body.sail_change_penalty_seconds).toBe(120);
    expect(body.tack_gybe_penalty_seconds).toBe(30);
    expect(screen.getByTestId("sail-change-margin")).toHaveValue(2);
  });
});

describe("a stored boat, edited and removed (SCRUM-966)", () => {
  it("adds a second boat of the same class from the card after a save", async () => {
    let boats = [BOAT];
    const { fetchMock } = mockApi((method, url) => {
      if (url === "/api/v1/boats" && method === "GET") return { body: boats };
      if (url === "/api/v1/boats" && method === "POST") {
        const selkie = {
          id: 2,
          name: "Selkie",
          type: "J/120",
          loa_m: 12.09,
          beam_m: 3.65,
          draft_m: 2.13,
          created_at: "2026-12-10T10:00:00Z",
        };
        boats = [...boats, selkie];
        return { status: 201, body: selkie };
      }
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Selkie" } });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    // The new boat is in the list, and the card's own Add boat opens the form again.
    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Boat" })).toHaveValue("J/120 - Selkie"),
    );
    fireEvent.click(screen.getByTestId("show-boat-form"));
    expect(await screen.findByTestId("new-boat-form")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalled();
  });

  it("edits the chosen boat and the row follows the edit", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats" && method === "GET") return { body: [BOAT] };
      if (url === "/api/v1/boats/1" && method === "PATCH") {
        return {
          body: {
            id: 1,
            name: "Margaret III",
            type: "J/120",
            loa_m: 12.09,
            beam_m: 3.65,
            draft_m: 2.13,
            created_at: "2026-12-01T10:00:00Z",
          },
        };
      }
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("edit-boat"));
    const form = await screen.findByTestId("edit-boat-form");
    // The form opens on the chosen boat's own name, so a correction starts from the truth.
    expect(within(form).getByLabelText("Name")).toHaveValue("J/120");
    fireEvent.change(within(form).getByLabelText("Name"), { target: { value: "Margaret III" } });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Boat" })).toHaveValue("J/120 - Margaret III"),
    );
    expect(screen.queryByTestId("edit-boat-form")).toBeNull();
  });

  it("asks before it deletes, and the question says saved plans keep their numbers", async () => {
    const calls: string[] = [];
    const { fetchMock } = mockApi((method, url) => {
      calls.push(`${method} ${url}`);
      if (url === "/api/v1/boats" && method === "GET") return { body: [BOAT] };
      if (url === "/api/v1/boats/1" && method === "DELETE") return { status: 204 };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("delete-boat"));
    const question = screen.getByRole("group", { name: "Delete the boat" });
    expect(question).toHaveTextContent("A saved plan keeps its own numbers.");
    // Nothing is removed until the crew answers.
    expect(calls).not.toContain("DELETE /api/v1/boats/1");

    fireEvent.click(screen.getByTestId("confirm-delete-boat"));
    await waitFor(() => expect(calls).toContain("DELETE /api/v1/boats/1"));
    // The store is empty now, so the card offers the form that makes the first boat.
    expect(await screen.findByTestId("new-boat-form")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalled();
  });

  it("offers the polar view inside the card, not in a region of its own (SCRUM-955)", async () => {
    mockApi(ROUTES);
    render(
      <BoatHarness>
        <span data-testid="polar-sentinel" />
      </BoatHarness>,
    );

    const card = await screen.findByRole("region", { name: /^boat$/i });
    fireEvent.click(within(card).getByTestId("boat-fold-polars"));
    expect(within(card).getByTestId("polar-sentinel")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /boat polar/i })).toBeNull();
  });


  it("lists boat types with name, source, boat count and Edit, and prefills Edit (SCRUM-1366)", async () => {
    const types = [
      { ...STORED_TYPE, id: 1, name: "J/120", loa_m: 12.09, beam_m: 3.65, draft_m: 2.13, source: "class seed", polar_set_id: 7, polar_name: "J/120 generic" },
      { ...STORED_TYPE, id: 2, name: "Olson 25", loa_m: 7.62, beam_m: 2.51, draft_m: 1.37, source: "olson25.csv", polar_set_id: 8, polar_name: "Olson 25 seed" },
    ];
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [{ ...BOAT, boat_type_id: 1 }, { ...MARGARET, boat_type_id: 1 }] };
      if (url === "/api/v1/boat-types") return { body: types };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [POLAR] };
      return ROUTES(method, url, body);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("boat-fold-types"));
    expect(screen.queryByText(/A hull that is not in the Class list/)).toBeNull();
    const first = await screen.findByTestId("boat-type-row-1");
    expect(first).toHaveTextContent("J/120");
    expect(first).toHaveTextContent("class seed");
    expect(first).toHaveTextContent("2 boats");
    const second = screen.getByTestId("boat-type-row-2");
    expect(second).toHaveTextContent("Olson 25");
    expect(second).toHaveTextContent("olson25.csv");
    expect(second).toHaveTextContent("0 boats");
    expect(within(first).queryByRole("button", { name: /delete/i })).toBeNull();
    expect(within(second).queryByRole("button", { name: /delete/i })).toBeNull();

    fireEvent.click(within(first).getByTestId("edit-boat-type-1"));
    const form = await screen.findByTestId("add-boat-type-form");
    expect(form).toHaveAttribute("aria-label", "Edit a type");
    expect(within(form).getByTestId("boat-type-name")).toHaveValue("J/120");
    expect(within(form).getByLabelText("LOA, m")).toHaveValue(12.09);
    const picker = within(form).getByTestId("type-polar") as HTMLSelectElement;
    expect(picker.value).toBe("7");
    expect([...picker.options].map((option) => option.text)).toEqual([
      "— choose a polar —",
      "J/120 generic (J/120)",
      "Olson 25 seed (Olson 25)",
    ]);
    expect(within(form).getByTestId("save-boat-type")).toHaveTextContent("Save the type");
  });

  it("lists every boat in the Boat links table with its type, polar and chain line (SCRUM-1362)", async () => {
    const types = [
      { ...STORED_TYPE, id: 1, name: "J/120", source: "class seed", polar_set_id: 7, polar_name: "J/120 generic" },
      { ...STORED_TYPE, id: 2, name: "Olson 25", source: "olson25.csv", polar_set_id: null, polar_name: null },
    ];
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") {
        return {
          body: [
            { ...BOAT, type: "J/120", boat_type_id: 1 },
            { ...MARGARET, type: "Olson 25", boat_type_id: 2 },
          ],
        };
      }
      if (url === "/api/v1/boat-types") return { body: types };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("boat-fold-links"));
    const chain = screen.getByTestId("boat-chain");
    expect(chain).toHaveTextContent(/boat → boat type → polar/i);
    expect(chain).toHaveTextContent(/a boat reads the polar of its type/i);
    const table = screen.getByTestId("boat-links-table");
    expect(within(table).getByRole("columnheader", { name: "Boat" })).toBeInTheDocument();
    expect(within(table).getByRole("columnheader", { name: "Boat type" })).toBeInTheDocument();
    expect(within(table).getByRole("columnheader", { name: "Polar" })).toBeInTheDocument();
    const first = screen.getByTestId("boat-link-row-1");
    expect(first).toHaveTextContent("J/120");
    expect(first).toHaveTextContent("J/120 generic");
    expect(within(first).getByRole("button", { name: "Edit polar" })).toBeInTheDocument();
    expect(within(first).queryByRole("button", { name: /edit boat/i })).toBeNull();
    const second = screen.getByTestId("boat-link-row-2");
    expect(second).toHaveTextContent("Margaret II");
    expect(second).toHaveTextContent("Olson 25");
    expect(second).toHaveTextContent("no polar");
    expect(within(second).getByRole("button", { name: "Add polar" })).toBeInTheDocument();
  });

  it("opens the Boats fold with that boat selected on a Boat links row click (SCRUM-1362)", async () => {
    const types = [
      { ...STORED_TYPE, id: 1, name: "J/120", source: "class seed", polar_set_id: 7, polar_name: "J/120 generic" },
      { ...STORED_TYPE, id: 2, name: "Olson 25", source: "olson25.csv", polar_set_id: null, polar_name: null },
    ];
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") {
        return {
          body: [
            { ...BOAT, type: "J/120", boat_type_id: 1 },
            { ...MARGARET, type: "Olson 25", boat_type_id: 2 },
          ],
        };
      }
      if (url === "/api/v1/boat-types") return { body: types };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("boat-fold-links"));
    fireEvent.click(screen.getByTestId("boat-link-row-2"));

    expect(screen.getByTestId("boats-fold")).toBeInTheDocument();
    expect(screen.getByTestId("boat-fold-boats")).toHaveAttribute("aria-pressed", "true");
    await waitFor(() =>
      expect((screen.getByTestId("boat-selector") as HTMLInputElement).value).toBe(
        "Olson 25 - Margaret II",
      ),
    );
  });

  it("opens the Polars fold with that polar's table from Edit polar (SCRUM-1362)", async () => {
    const types = [
      { ...STORED_TYPE, id: 1, name: "J/120", source: "class seed", polar_set_id: 7, polar_name: "J/120 generic" },
    ];
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [{ ...BOAT, type: "J/120", boat_type_id: 1 }] };
      if (url === "/api/v1/boat-types") return { body: types };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      return ROUTES(method, url, body);
    });
    render(
      <BoatHarness>
        <PolarView units={DEFAULT_SETTINGS.units} />
      </BoatHarness>,
    );

    fireEvent.click(await screen.findByTestId("boat-fold-links"));
    fireEvent.click(screen.getByTestId("edit-polar-1"));

    expect(screen.getByTestId("boat-fold-polars")).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByTestId("boats-fold")).toBeNull();
    const table = await screen.findByTestId("polar-table-7");
    expect(table).toBeInTheDocument();
    expect(within(table).getByTestId("polar-table")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save the table" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hide table" })).toBeInTheDocument();
  });

  it("opens the Add polar form in the Polars fold from Add polar when the type has no polar (SCRUM-1362)", async () => {
    const types = [
      { ...STORED_TYPE, id: 2, name: "Olson 25", source: "olson25.csv", polar_set_id: null, polar_name: null },
    ];
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [{ ...MARGARET, type: "Olson 25", boat_type_id: 2 }] };
      if (url === "/api/v1/boat-types") return { body: types };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(
      <BoatHarness>
        <PolarView units={DEFAULT_SETTINGS.units} />
      </BoatHarness>,
    );

    fireEvent.click(await screen.findByTestId("boat-fold-links"));
    fireEvent.click(screen.getByTestId("add-polar-2"));

    expect(screen.getByTestId("boat-fold-polars")).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByTestId("boats-fold")).toBeNull();
    const form = await screen.findByRole("form", { name: "Add polar" });
    expect(form).toHaveTextContent(/Receiving boat type:\s*Olson 25/);
    expect(within(form).getByLabelText(/polar file/i)).toBeInTheDocument();
  });

  it("shows No boat chosen. in an empty Boat links table (SCRUM-1362)", async () => {
    mockApi((method, url, body) => {
      if (url === "/api/v1/boats") return { body: [] };
      if (url === "/api/v1/boat-types") return { body: [] };
      return ROUTES(method, url, body);
    });
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("boat-fold-links"));
    expect(screen.getByTestId("boat-links-empty")).toHaveTextContent("No boat chosen.");
  });

  it("opens Boats on arrival and opens one fold at a time (SCRUM-1364)", async () => {
    mockApi(ROUTES);
    render(
      <BoatHarness>
        <span data-testid="polar-child" />
      </BoatHarness>,
    );

    const strip = await screen.findByRole("group", { name: "Boat folds" });
    expect(strip).toHaveClass("flex-wrap");
    expect(screen.getByTestId("boat-fold-boats")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("boats-fold")).toBeInTheDocument();
    expect(screen.queryByTestId("types-fold")).toBeNull();
    expect(screen.queryByTestId("polars-fold")).toBeNull();
    expect(screen.queryByTestId("links-fold")).toBeNull();

    fireEvent.click(screen.getByTestId("boat-fold-types"));
    expect(screen.queryByTestId("boats-fold")).toBeNull();
    expect(screen.getByTestId("types-fold")).toBeInTheDocument();
    expect(screen.getByTestId("add-boat-type")).toHaveTextContent("Add type");

    fireEvent.click(screen.getByTestId("boat-fold-polars"));
    expect(screen.queryByTestId("types-fold")).toBeNull();
    expect(screen.getByTestId("polars-fold")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("boat-fold-links"));
    expect(screen.queryByTestId("polars-fold")).toBeNull();
    expect(screen.getByTestId("links-fold")).toBeInTheDocument();
    expect(screen.getByLabelText("Boat links")).toHaveTextContent("J/120 - J/120");

    // Add and Edit stay inside the Boats fold.
    fireEvent.click(screen.getByTestId("boat-fold-boats"));
    fireEvent.click(screen.getByTestId("show-boat-form"));
    expect(within(screen.getByTestId("boats-fold")).getByTestId("new-boat-form")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("cancel-boat"));
    fireEvent.click(screen.getByTestId("edit-boat"));
    expect(within(screen.getByTestId("boats-fold")).getByTestId("edit-boat-form")).toBeInTheDocument();
  });
});

describe("the boat selector is one type-ahead field (SCRUM-1311)", () => {
  const J120_GENERIC = { ...BOAT, id: 1, name: "Generic", type: "J/120" };
  const OLSON_GENERIC = { ...BOAT, id: 2, name: "Generic", type: "Olson 25" };
  const SAN_JUAN_GENERIC = { ...BOAT, id: 3, name: "Generic", type: "San Juan 24" };
  const J120_POLAR = { ...POLAR, id: 7, name: "J/120 class table", source: "class table" };
  const OLSON_POLAR = { ...POLAR, id: 8, name: "Olson 25 class table", source: "class table" };

  const seeded: Handler = (method, url) => {
    if (url === "/api/v1/boats") return { body: [J120_GENERIC, OLSON_GENERIC, SAN_JUAN_GENERIC] };
    if (url === "/api/v1/boats/1/polar-sets") return { body: [J120_POLAR] };
    if (url === "/api/v1/boats/2/polar-sets") return { body: [OLSON_POLAR] };
    if (url === "/api/v1/boats/3/polar-sets") return { body: [] };
    return ROUTES(method, url, null);
  };

  const options = () =>
    within(screen.getByRole("listbox", { name: "Boats" })).queryAllByRole("option");

  it("picks the only ol match on Enter and keeps the chosen boat until then", async () => {
    const { fetchMock } = mockApi(seeded);
    render(<BoatHarness />);

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - Generic"));
    fireEvent.change(field, { target: { value: "ol" } });

    expect(field).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("listbox", { name: "Boats" })).toHaveAttribute(
      "id",
      field.getAttribute("aria-controls"),
    );
    expect(options().map((option) => option.textContent)).toEqual(["Olson 25 - Generic"]);
    // Typed text is only a filter: the chosen boat and its polar stay J/120 until a pick.
    expect(screen.getByTestId("polar-strip")).toHaveTextContent(/J\/120 class table/);
    expect(
      fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
    ).toBe(false);

    fireEvent.keyDown(field, { key: "Enter" });

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
      ).toBe(true),
    );
    expect(field).toHaveValue("Olson 25 - Generic");
    expect(screen.queryByRole("listbox")).toBeNull();
    await waitFor(() =>
      expect(screen.getByTestId("polar-strip")).toHaveTextContent(/Olson 25 class table/),
    );
  });

  it("picks the only ol match with a click", async () => {
    const { fetchMock } = mockApi(seeded);
    render(<BoatHarness />);

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - Generic"));
    fireEvent.change(field, { target: { value: "ol" } });
    fireEvent.click(screen.getByRole("option", { name: "Olson 25 - Generic" }));

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
      ).toBe(true),
    );
    expect(field).toHaveValue("Olson 25 - Generic");
    expect(screen.queryByRole("listbox")).toBeNull();
    await waitFor(() =>
      expect(screen.getByTestId("polar-strip")).toHaveTextContent(/Olson 25 class table/),
    );
  });

  it("shows every boat on focus and after the field is cleared", async () => {
    mockApi(seeded);
    render(<BoatHarness />);

    const field = await screen.findByRole("combobox", { name: "Boat" });
    await waitFor(() => expect(field).toHaveValue("J/120 - Generic"));
    fireEvent.focus(field);
    expect(options().map((option) => option.textContent)).toEqual([
      "J/120 - Generic",
      "Olson 25 - Generic",
      "San Juan 24 - Generic",
    ]);
    expect(options()[0]).toHaveAttribute("aria-selected", "true");

    fireEvent.change(field, { target: { value: "" } });
    expect(options().map((option) => option.textContent)).toEqual([
      "J/120 - Generic",
      "Olson 25 - Generic",
      "San Juan 24 - Generic",
    ]);
  });

  it("says No boat matches, and Escape closes the list and shows the chosen boat", async () => {
    const { fetchMock } = mockApi(seeded);
    render(<BoatHarness />);

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - Generic"));
    fireEvent.change(field, { target: { value: "zz" } });

    expect(screen.getByText("No boat matches")).toBeInTheDocument();
    expect(options()).toEqual([]);
    expect(screen.getByTestId("polar-strip")).toHaveTextContent(/J\/120 class table/);
    expect(
      fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
    ).toBe(false);

    fireEvent.keyDown(field, { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(field).toHaveValue("J/120 - Generic");
  });

  it("moves the pick with Arrow Down and picks the active row on Enter", async () => {
    const OLSON_MOLLY = { ...BOAT, id: 4, name: "Molly", type: "Olson 25" };
    const { fetchMock } = mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [J120_GENERIC, OLSON_GENERIC, OLSON_MOLLY] };
      if (url === "/api/v1/boats/4/polar-sets") return { body: [] };
      return seeded(method, url, null);
    });
    render(<BoatHarness />);

    const field = (await screen.findByRole("combobox", { name: "Boat" })) as HTMLInputElement;
    await waitFor(() => expect(field).toHaveValue("J/120 - Generic"));
    fireEvent.change(field, { target: { value: "ol" } });
    expect(options().map((option) => option.textContent)).toEqual([
      "Olson 25 - Generic",
      "Olson 25 - Molly",
    ]);
    expect(options()[0]).toHaveAttribute("aria-selected", "true");

    fireEvent.keyDown(field, { key: "ArrowDown" });
    expect(options()[1]).toHaveAttribute("aria-selected", "true");
    expect(field).toHaveAttribute("aria-activedescendant", options()[1].id);

    fireEvent.keyDown(field, { key: "Enter" });
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/4/polar-sets"),
      ).toBe(true),
    );
    expect(field).toHaveValue("Olson 25 - Molly");
    expect(screen.queryByRole("listbox")).toBeNull();
  });
});
