import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AddBoatType } from "./AddBoatType";
import { postJson } from "./api";

vi.mock("./api", () => ({ postJson: vi.fn() }));

const postMock = vi.mocked(postJson);

const CREATED = {
  id: 4,
  name: "Express 37",
  loa_m: 11.28,
  beam_m: null,
  draft_m: null,
  source: "express37.csv",
};

const CSV = "TWA,6,10\n40,4.10,5.30\n90,5.20,6.60\n";

function choose(csv = CSV, name = "express37.csv") {
  fireEvent.change(screen.getByLabelText(/type polar file/i), {
    target: { files: [new File([csv], name, { type: "text/csv" })] },
  });
}

function fillName(value: string) {
  fireEvent.change(screen.getByPlaceholderText("Express 37"), { target: { value } });
}

beforeEach(() => {
  postMock.mockReset();
});

describe("Add a type", () => {
  it("stores the hull with its file's table, then hands the type back", async () => {
    postMock.mockResolvedValue(CREATED);
    const added = vi.fn();
    render(<AddBoatType onAdded={added} onError={() => {}} />);

    fillName("Express 37");
    fireEvent.change(screen.getByLabelText(/^LOA/), { target: { value: "11.28" } });
    choose();
    await screen.findByDisplayValue("express37.csv");
    fireEvent.click(screen.getByTestId("save-boat-type"));

    await waitFor(() => expect(postMock).toHaveBeenCalledTimes(1));
    const [url, body] = postMock.mock.calls[0] as [string, Record<string, unknown>];
    expect(url).toBe("/api/v1/boat-types");
    expect(body).toMatchObject({
      name: "Express 37",
      loa_m: 11.28,
      // A measurement the crew left blank is no measurement, not a zero.
      beam_m: null,
      draft_m: null,
      format: "csv",
      data: CSV,
      source: "express37.csv",
    });
    expect(added).toHaveBeenCalledWith(CREATED);
  });

  it("shows the API's refusal as it comes back", async () => {
    postMock.mockRejectedValue(new Error("the type Express 37 is already stored"));
    const shown = vi.fn();
    render(<AddBoatType onAdded={() => {}} onError={shown} />);

    fillName("Express 37");
    choose();
    await screen.findByDisplayValue("express37.csv");
    fireEvent.click(screen.getByTestId("save-boat-type"));

    await waitFor(() =>
      expect(shown).toHaveBeenCalledWith("the type Express 37 is already stored"),
    );
  });

  it("cannot be sent without a name or a file", () => {
    render(<AddBoatType onAdded={() => {}} onError={() => {}} />);

    const button = screen.getByTestId("save-boat-type") as HTMLButtonElement;
    expect(button.disabled).toBe(true);
  });
});
