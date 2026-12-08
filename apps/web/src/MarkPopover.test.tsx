import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MarkPopover } from "./MarkPopover";
import type { Waypoint } from "./waypoints";

const mark: Waypoint = {
  name: "Peapod Rocks",
  latitude: 47.34125,
  longitude: -122.51275,
  rounding: "port",
};

function open(overrides: Partial<Waypoint> = {}) {
  const onEdit = vi.fn();
  const onMove = vi.fn();
  const onDelete = vi.fn();
  const onClose = vi.fn();
  render(
    <MarkPopover
      frame="WP02"
      waypoint={{ ...mark, ...overrides }}
      point={{ x: 40, y: 60 }}
      onEdit={onEdit}
      onMove={onMove}
      onDelete={onDelete}
      onClose={onClose}
    />,
  );
  return { onEdit, onMove, onDelete, onClose };
}

describe("MarkPopover", () => {
  it("shows the mark's label, name and position, and the constraint it already holds", () => {
    open();

    expect(screen.getByRole("dialog", { name: "Edit WP02" })).toBeTruthy();
    expect((screen.getByLabelText("Name of WP02") as HTMLInputElement).value).toBe(
      "Peapod Rocks",
    );
    expect((screen.getByLabelText("Latitude of WP02") as HTMLInputElement).value).toBe(
      "47.34125",
    );
    expect(
      (screen.getByLabelText("Course routing constraint for WP02") as HTMLSelectElement).value,
    ).toBe("port");
  });

  it("writes a corrected name when the field is left, not on every keystroke", () => {
    const { onEdit } = open();
    const name = screen.getByLabelText("Name of WP02") as HTMLInputElement;

    fireEvent.change(name, { target: { value: "Peapod Rock" } });
    expect(onEdit).not.toHaveBeenCalled();

    fireEvent.blur(name);
    expect(onEdit).toHaveBeenCalledWith({ name: "Peapod Rock" });
  });

  it("writes a coordinate to five decimals and refuses one that is not a position", () => {
    const { onEdit } = open();
    const latitude = screen.getByLabelText("Latitude of WP02") as HTMLInputElement;

    fireEvent.change(latitude, { target: { value: "47.34129" } });
    fireEvent.blur(latitude);
    expect(onEdit).toHaveBeenCalledWith({ latitude: 47.34129 });

    // Off the globe: the mark's own number goes back and nothing is written.
    fireEvent.change(latitude, { target: { value: "147.5" } });
    fireEvent.blur(latitude);
    expect(onEdit).toHaveBeenCalledTimes(1);
    expect(latitude.value).toBe("47.34125");
  });

  it("sets the routing constraint as a value, not as words", () => {
    const { onEdit } = open();
    const side = screen.getByLabelText("Course routing constraint for WP02");

    fireEvent.change(side, { target: { value: "starboard" } });
    expect(onEdit).toHaveBeenCalledWith({ rounding: "starboard" });
  });

  it("keeps the note apart from the constraint, and an emptied note is removed", () => {
    const { onEdit } = open({ note: "tide rips here" });
    const note = screen.getByLabelText("Note for WP02") as HTMLTextAreaElement;

    expect(note.value).toBe("tide rips here");
    fireEvent.change(note, { target: { value: "" } });
    fireEvent.blur(note);
    expect(onEdit).toHaveBeenCalledWith({ note: undefined });
  });

  it("moves, deletes and closes from the popover", () => {
    const { onMove, onDelete, onClose } = open();

    fireEvent.click(screen.getByRole("button", { name: "Move" }));
    expect(onMove).toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Delete WP02" }));
    expect(onDelete).toHaveBeenCalled();

    fireEvent.keyDown(screen.getByRole("dialog", { name: "Edit WP02" }), { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });
});
