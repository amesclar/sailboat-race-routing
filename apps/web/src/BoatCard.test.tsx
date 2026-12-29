import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { type ReactNode, useEffect, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type Boat, type BoatType, describe as describeFailure, request } from "./api";
import { BoatCard } from "./BoatCard";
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

  it("offers the stored boat types by id and shows the tuning fields (SCRUM-1206)", async () => {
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
    const select = screen.getByTestId("boat-type") as HTMLSelectElement;
    expect([...select.options].map((option) => option.text)).toEqual([
      "J/120",
      "San Juan 24",
      "Olson 25",
    ]);
    expect(select.value).toBe("1");

    fireEvent.change(select, { target: { value: "3" } });

    expect(select.value).toBe("3");
    // Dimensions live on the boat type only: the boat form has no length fields (SCRUM-1206).
    expect(screen.queryByLabelText(/^LOA/)).toBeNull();
    expect(screen.getByTestId("boat-adjustment")).toHaveValue(1);
    expect(screen.getByTestId("boat-sail-change")).toHaveValue(90);
    expect(screen.getByTestId("boat-tack-gybe")).toHaveValue(15);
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

  it("posts the boat's tuning values and the margin as a fraction (SCRUM-1206)", async () => {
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
    fireEvent.change(screen.getByTestId("boat-margin"), { target: { value: "7.5" } });
    fireEvent.change(screen.getByTestId("boat-sail-change"), { target: { value: "120" } });
    fireEvent.change(screen.getByTestId("boat-tack-gybe"), { target: { value: "30" } });
    fireEvent.click(screen.getByTestId("create-boat-run"));

    await waitFor(() => expect(posted.some((call) => call.url === "/api/v1/boats")).toBe(true));
    const body = posted.find((call) => call.url === "/api/v1/boats")?.body as {
      boat_type_id: number;
      adjustment_factor: number;
      change_margin: number;
      sail_change_penalty_seconds: number;
      tack_gybe_penalty_seconds: number;
    };
    expect(body.boat_type_id).toBe(1);
    expect(body.adjustment_factor).toBeCloseTo(0.9, 3);
    expect(body.change_margin).toBeCloseTo(0.075, 4);
    expect(body.sail_change_penalty_seconds).toBe(120);
    expect(body.tack_gybe_penalty_seconds).toBe(30);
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
