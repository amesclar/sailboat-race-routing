import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AddBoatType } from "./AddBoatType";
import { postJson, putJson } from "./api";
import { DEFAULT_SETTINGS, PRESET_UNITS } from "./settings";

vi.mock("./api", () => ({ postJson: vi.fn(), putJson: vi.fn() }));

const postMock = vi.mocked(postJson);
const putMock = vi.mocked(putJson);
const UNITS = DEFAULT_SETTINGS.units;
const POLARS = [
  { id: 7, name: "J/120 generic", type: "J/120" },
  { id: 8, name: "Express seed", type: "Express 37" },
];

const CREATED = {
  id: 4,
  name: "Express 37",
  loa_m: 11.28,
  beam_m: null,
  draft_m: null,
  source: "polar assigned through the JSON API",
  polar_set_id: 7,
  polar_name: "J/120 generic",
};

const EDITING = {
  id: 9,
  name: "Express 37",
  loa_m: 11.28,
  beam_m: 3.35,
  draft_m: 1.83,
  source: "express37.csv",
  polar_set_id: 7,
  polar_name: "J/120 generic",
};

function fillName(value: string) {
  fireEvent.change(screen.getByPlaceholderText("Express 37"), { target: { value } });
}

beforeEach(() => {
  postMock.mockReset();
  putMock.mockReset();
});

describe("Add and edit a boat type (SCRUM-1366)", () => {
  it("stores a new type with the chosen existing polar", async () => {
    postMock.mockResolvedValue(CREATED);
    const added = vi.fn();
    render(
      <AddBoatType units={UNITS} polars={POLARS} onAdded={added} onError={() => {}} />,
    );

    fillName("Express 37");
    fireEvent.change(screen.getByLabelText(/^LOA/), { target: { value: "11.28" } });
    const picker = screen.getByTestId("type-polar") as HTMLSelectElement;
    expect([...picker.options].map((option) => option.text)).toEqual([
      "— choose a polar —",
      "J/120 generic (J/120)",
      "Express seed (Express 37)",
    ]);
    fireEvent.change(picker, { target: { value: "7" } });
    fireEvent.click(screen.getByTestId("save-boat-type"));

    await waitFor(() => expect(postMock).toHaveBeenCalledTimes(1));
    const [url, body] = postMock.mock.calls[0] as [string, Record<string, unknown>];
    expect(url).toBe("/api/v1/boat-types");
    expect(body).toEqual({
      name: "Express 37",
      loa_m: 11.28,
      beam_m: null,
      draft_m: null,
      polar_set_id: 7,
    });
    expect(added).toHaveBeenCalledWith(CREATED);
  });

  it("refuses to save with no polar and shows the agreed message", async () => {
    const added = vi.fn();
    const shown = vi.fn();
    render(
      <AddBoatType units={UNITS} polars={POLARS} onAdded={added} onError={shown} />,
    );

    fillName("Express 37");
    fireEvent.click(screen.getByTestId("save-boat-type"));

    expect(await screen.findByTestId("type-error")).toHaveTextContent(
      "Please assign a boat polar or create a polar then assign.",
    );
    expect(postMock).not.toHaveBeenCalled();
    expect(added).not.toHaveBeenCalled();
    expect(shown).not.toHaveBeenCalled();
  });

  it("edits the type name, dimensions and assigned polar with the same form", async () => {
    const updated = {
      ...EDITING,
      name: "Express 38",
      polar_set_id: 8,
      polar_name: "Express seed",
    };
    putMock.mockResolvedValue(updated);
    const added = vi.fn();
    render(
      <AddBoatType
        units={UNITS}
        editing={EDITING}
        polars={POLARS}
        onAdded={added}
        onError={() => {}}
      />,
    );

    expect(screen.getByTestId("add-boat-type-form")).toHaveAttribute("aria-label", "Edit a type");
    expect(screen.getByPlaceholderText("Express 37")).toHaveValue("Express 37");
    expect(screen.getByLabelText("LOA, m")).toHaveValue(11.28);
    expect(screen.getByLabelText("Beam, m")).toHaveValue(3.35);
    expect(screen.getByLabelText("Draft, m")).toHaveValue(1.83);
    const picker = screen.getByTestId("type-polar") as HTMLSelectElement;
    expect(picker.value).toBe("7");
    expect(screen.getByTestId("save-boat-type")).toHaveTextContent("Save the type");

    fillName("Express 38");
    fireEvent.change(picker, { target: { value: "8" } });
    fireEvent.click(screen.getByTestId("save-boat-type"));

    await waitFor(() => expect(putMock).toHaveBeenCalledTimes(1));
    const [url, body] = putMock.mock.calls[0] as [string, Record<string, unknown>];
    expect(url).toBe("/api/v1/boat-types/9");
    expect(body).toEqual({
      name: "Express 38",
      loa_m: 11.28,
      beam_m: 3.35,
      draft_m: 1.83,
      polar_set_id: 8,
    });
    expect(added).toHaveBeenCalledWith(updated);
  });

  it("shows and saves the dimensions in the settings units", async () => {
    putMock.mockResolvedValue(EDITING);
    render(
      <AddBoatType
        units={PRESET_UNITS.imperial}
        editing={EDITING}
        polars={POLARS}
        onAdded={() => {}}
        onError={() => {}}
      />,
    );

    expect(screen.getByLabelText("LOA, ft")).toHaveValue(37.01);
    expect(screen.getByLabelText("Beam, ft")).toHaveValue(10.99);
    expect(screen.getByLabelText("Draft, ft")).toHaveValue(6);
    expect(screen.getByText(/units follow the settings value \(ft\)/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("LOA, ft"), { target: { value: "38" } });
    fireEvent.click(screen.getByTestId("save-boat-type"));

    await waitFor(() => expect(putMock).toHaveBeenCalledTimes(1));
    const [, body] = putMock.mock.calls[0] as [string, Record<string, unknown>];
    expect(body.loa_m).toBeCloseTo(11.5824, 4);
    expect(body.beam_m).toBe(3.35);
    expect(body.draft_m).toBe(1.83);
  });

  it("calls Create a polar from the form", () => {
    const created = vi.fn();
    render(
      <AddBoatType
        units={UNITS}
        polars={POLARS}
        onAdded={() => {}}
        onError={() => {}}
        onCreatePolar={created}
      />,
    );

    fireEvent.click(screen.getByTestId("create-polar-for-type"));
    expect(created).toHaveBeenCalledTimes(1);
  });

  it("shows the API's refusal as it comes back", async () => {
    postMock.mockRejectedValue(new Error("the type Express 37 is already stored"));
    const shown = vi.fn();
    render(
      <AddBoatType units={UNITS} polars={POLARS} onAdded={() => {}} onError={shown} />,
    );

    fillName("Express 37");
    fireEvent.change(screen.getByTestId("type-polar"), { target: { value: "7" } });
    fireEvent.click(screen.getByTestId("save-boat-type"));

    await waitFor(() =>
      expect(shown).toHaveBeenCalledWith("the type Express 37 is already stored"),
    );
    expect(screen.getByTestId("type-error")).toHaveTextContent(
      "the type Express 37 is already stored",
    );
  });

  it("cannot be sent without a name", () => {
    render(<AddBoatType units={UNITS} polars={POLARS} onAdded={() => {}} onError={() => {}} />);

    const button = screen.getByTestId("save-boat-type") as HTMLButtonElement;
    expect(button.disabled).toBe(true);
  });
});
