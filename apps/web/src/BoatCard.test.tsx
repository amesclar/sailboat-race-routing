import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { type ReactNode, useEffect, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type Boat, type BoatType, describe as describeFailure, request } from "./api";
import { BoatCard } from "./BoatCard";
import { ROUTES, STORED_TYPE, MARGARET, BOAT, POLAR, mockApi } from "./runTestKit";
import { DEFAULT_SETTINGS, PRESET_UNITS } from "./settings";
import type { Units } from "./units";
import { useAct } from "./useAct";
import { useBoats } from "./useBoats";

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

    const select = (await screen.findByTestId("select-boat")) as HTMLSelectElement;
    fireEvent.change(screen.getByTestId("boat-filter"), { target: { value: "marg" } });
    expect([...select.options].map((option) => option.text)).toEqual(["J/120 - Margaret II"]);

    fireEvent.keyDown(screen.getByTestId("boat-filter"), { key: "Enter" });

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
      ).toBe(true),
    );
    expect(select.value).toBe("2");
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

    const select = (await screen.findByTestId("select-boat")) as HTMLSelectElement;
    // "ol" is in the class, not in the boat's name: the round typed exactly this (round SCRUM-1050).
    fireEvent.change(screen.getByTestId("boat-filter"), { target: { value: "ol" } });

    expect([...select.options].map((option) => option.text)).toEqual(["Olson 25 - Windward"]);
  });

  it("lists the saved boats with the class boat first and loads the chosen one", async () => {
    const { fetchMock } = mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    const select = (await screen.findByTestId("select-boat")) as HTMLSelectElement;
    expect([...select.options].map((option) => option.text)).toEqual([
      "J/120 - J/120",
      "J/120 - Margaret II",
    ]);
    expect(select.value).toBe("1");

    fireEvent.change(select, { target: { value: "2" } });
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([input]) => String(input) === "/api/v1/boats/2/polar-sets"),
      ).toBe(true),
    );
    expect((select as HTMLSelectElement).value).toBe("2");
  });

  it("puts the no-polar sentence under the boat selector, above the ORC note (SCRUM-1237)", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    const select = await screen.findByTestId("select-boat");
    fireEvent.change(select, { target: { value: "2" } });

    const strip = await screen.findByTestId("polar-strip");
    await waitFor(() => expect(strip).toHaveTextContent(/has no polar/));
    const row = select.parentElement?.parentElement;
    const note = screen.getByTestId("orc-note");
    const addType = screen.getByTestId("add-boat-type");
    expect(row?.parentElement).toContainElement(strip);
    expect(row!.compareDocumentPosition(strip) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(strip.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(
      strip.compareDocumentPosition(addType) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("sends the crew to ORC with the chosen boat named, not to a dead Search by class", async () => {
    mockApi((method, url) => {
      if (url === "/api/v1/boats") return { body: [MARGARET, BOAT] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [POLAR] };
      if (url === "/api/v1/boats/2/polar-sets") return { body: [] };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness />);

    fireEvent.change(await screen.findByTestId("select-boat"), { target: { value: "2" } });
    const link = await screen.findByTestId("find-at-orc");
    // A link, in a new tab, to the service that grants the crew their own certificate.
    expect(link.tagName).toBe("A");
    expect(link).toHaveAttribute("href", "https://sas.orc.org/");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(link).toHaveTextContent("Find at ORC");
    await waitFor(() =>
      expect(screen.getByTestId("orc-note")).toHaveTextContent("search J/120 and Margaret II"),
    );
    // Nothing in that row is inert: the class button that did nothing is gone.
    expect(screen.queryByTestId("search-polar-class")).toBeNull();
  });

  it("offers the three hulls, and a hull seeds its own dimensions (SCRUM-947)", async () => {
    mockApi(ROUTES);
    render(<BoatHarness />);

    fireEvent.click(await screen.findByTestId("show-boat-form"));
    const select = screen.getByTestId("boat-type") as HTMLSelectElement;
    expect([...select.options].map((option) => option.text)).toEqual([
      "J/120",
      "San Juan 24",
      "Olson 25",
    ]);

    fireEvent.change(select, { target: { value: "Olson 25" } });

    expect(screen.getByLabelText(/^LOA/)).toHaveValue(7.62);
    expect(screen.getByLabelText(/^Beam/)).toHaveValue(2.51);
    expect(screen.getByLabelText(/^Draft/)).toHaveValue(1.37);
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
    expect([...select.options].map((option) => option.text)).toEqual([
      "J/120",
      "San Juan 24",
      "Olson 25",
      "Express 37",
    ]);

    fireEvent.change(select, { target: { value: "Express 37" } });
    expect(screen.getByLabelText(/^LOA/)).toHaveValue(11.28);

    fireEvent.click(screen.getByTestId("add-boat-type"));

    expect(await screen.findByTestId("add-boat-type-form")).toBeInTheDocument();
  });

  it("adds a boat from the list, selects it and closes the form", async () => {
    const created = { id: 9, name: "J/111" };
    const { posted } = mockApi((method, url) => {
      if (method === "GET" && url === "/api/v1/boats") return { body: [BOAT] };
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
    const select = (await screen.findByTestId("select-boat")) as HTMLSelectElement;
    // Both are the class hull, so the names order them: J/111, then the class boat's own name.
    expect([...select.options].map((option) => option.text)).toEqual([
      "J/120 - J/111",
      "J/120 - J/120",
    ]);
    expect(select.value).toBe("9");
    // The form says which hull it is saving, so the label has one to read (SCRUM-676).
    expect(
      (posted.find((call) => call.url === "/api/v1/boats")?.body as { type?: string }).type,
    ).toBe("J/120");
    expect(screen.queryByTestId("create-boat-run")).toBeNull();
  });

  it("reads the hull in feet and posts metres when the page is set to feet", async () => {
    const { posted } = mockApi((method, url) => {
      // No boat yet, so the card offers the form this test types into.
      if (method === "GET" && url === "/api/v1/boats") return { body: [] };
      if (method === "POST" && url === "/api/v1/boats") return { status: 201, body: BOAT };
      return ROUTES(method, url, null);
    });
    render(<BoatHarness units={PRESET_UNITS.imperial} />);

    const loa = (await screen.findByLabelText(/loa, ft/i)) as HTMLInputElement;
    expect(loa.value).toBe("39.67");
    fireEvent.submit(loa.closest("form") as HTMLFormElement);

    await waitFor(() => expect(posted.some((call) => call.url === "/api/v1/boats")).toBe(true));
    const body = posted.find((call) => call.url === "/api/v1/boats")?.body as { loa_m: number };
    expect(body.loa_m).toBeCloseTo(12.09, 2);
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
      expect(screen.getByTestId("select-boat")).toHaveTextContent("J/120 - Selkie"),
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
      expect(screen.getByTestId("select-boat")).toHaveTextContent("J/120 - Margaret III"),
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
    expect(within(card).getByTestId("polar-sentinel")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /boat polar/i })).toBeNull();
  });
});
