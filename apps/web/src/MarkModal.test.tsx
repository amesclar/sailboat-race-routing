import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MarkModal, MarkMoveAlert, WaypointDialog } from "./MarkModal";
import type { PlanWaypoint, Waypoint } from "./waypoints";

const mark: Waypoint = {
  name: "Peapod Rocks",
  latitude: 47.34125,
  longitude: -122.51275,
  rounding: "port",
};

function open(overrides: Partial<Waypoint> = {}) {
  const onSave = vi.fn();
  const onMove = vi.fn();
  const onDelete = vi.fn();
  const onCancel = vi.fn();
  render(
    <MarkModal
      frame="WP02"
      waypoint={{ ...mark, ...overrides }}
      onSave={onSave}
      onMove={onMove}
      onDelete={onDelete}
      onCancel={onCancel}
    />,
  );
  return { onSave, onMove, onDelete, onCancel };
}

describe("MarkModal", () => {
  it("shows the mark's label, name, position and constraint, and what its symbol means", () => {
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
    expect(screen.getByTestId("mark-symbol-meaning").textContent).toBe("keep to port");
  });

  it("leads with the name and the constraint and ends with the position (SCRUM-847)", () => {
    open({ rounding: undefined });

    const name = screen.getByLabelText("Name of WP02");
    const constraint = screen.getByLabelText("Course routing constraint for WP02");
    const latitude = screen.getByLabelText("Latitude of WP02");
    const comments = screen.getByLabelText("Comments for WP02");
    // The order a crew reads the fields in: the two it edits, then the comment, then the position it
    // usually only reads.
    expect(name.compareDocumentPosition(constraint) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(
      constraint.compareDocumentPosition(comments) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(comments.compareDocumentPosition(latitude) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    const select = constraint as HTMLSelectElement;
    expect(select.value).toBe("none");
    expect(select.selectedOptions[0].textContent).toBe("Rounding (either side)");
  });

  it("disables Delete while its own question is open (SCRUM-1022)", () => {
    open();

    const remove = screen.getByRole("button", { name: "Delete WP02" });
    expect(remove).toBeEnabled();
    fireEvent.click(remove);

    // The question asks; the control that opened it cannot be pressed again until it is answered.
    expect(screen.getByRole("button", { name: "Delete WP02" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Keep WP02" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Yes, delete WP02" })).toBeEnabled();

    fireEvent.click(screen.getByRole("button", { name: "Keep WP02" }));
    expect(screen.getByRole("button", { name: "Delete WP02" })).toBeEnabled();
  });

  it("names the three mark symbols beside the mark it edits", () => {
    open();

    const key = screen.getByTestId("symbol-key");
    expect(key.textContent).toContain("keep to port or starboard");
    expect(key.textContent).toContain("a comment (a constraint wins)");
  });

  it("writes nothing until Save: Cancel discards every draft", () => {
    const { onSave, onCancel } = open();

    fireEvent.change(screen.getByLabelText("Name of WP02"), {
      target: { value: "Peapod Rock" },
    });
    fireEvent.change(screen.getByLabelText("Latitude of WP02"), {
      target: { value: "47.5" },
    });
    fireEvent.change(screen.getByLabelText("Comments for WP02"), {
      target: { value: "tide rips here" },
    });
    expect(onSave).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onSave).not.toHaveBeenCalled();
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("writes the whole mark once when Save is pressed", () => {
    const { onSave } = open();

    fireEvent.change(screen.getByLabelText("Name of WP02"), {
      target: { value: "  Peapod Rock  " },
    });
    fireEvent.change(screen.getByLabelText("Latitude of WP02"), {
      target: { value: "47.34129" },
    });
    fireEvent.change(screen.getByLabelText("Longitude of WP02"), {
      target: { value: "-122.5" },
    });
    fireEvent.change(screen.getByLabelText("Course routing constraint for WP02"), {
      target: { value: "none" },
    });
    fireEvent.change(screen.getByLabelText("Comments for WP02"), {
      target: { value: "tide rips here" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(onSave).toHaveBeenCalledTimes(1);
    expect(onSave).toHaveBeenCalledWith({
      name: "Peapod Rock",
      latitude: 47.34129,
      longitude: -122.5,
      rounding: undefined,
      note: "tide rips here",
    });
  });

  it("refuses a position off the globe, and a mark with no name, without writing", () => {
    const { onSave } = open();

    fireEvent.change(screen.getByLabelText("Latitude of WP02"), {
      target: { value: "147.5" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSave).not.toHaveBeenCalled();
    expect(screen.getByRole("alert").textContent).toContain("Latitude");

    fireEvent.change(screen.getByLabelText("Latitude of WP02"), {
      target: { value: "47.34125" },
    });
    fireEvent.change(screen.getByLabelText("Name of WP02"), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSave).not.toHaveBeenCalled();
    expect(screen.getByRole("alert").textContent).toContain("name");
  });

  it("asks before deleting, and a kept mark is not deleted", () => {
    const { onDelete } = open();

    fireEvent.click(screen.getByRole("button", { name: "Delete WP02" }));
    expect(onDelete).not.toHaveBeenCalled();
    expect(screen.getByText(/cannot be undone/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Keep WP02" }));
    expect(onDelete).not.toHaveBeenCalled();
    expect(screen.queryByText(/cannot be undone/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Delete WP02" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete WP02" }));
    expect(onDelete).toHaveBeenCalledTimes(1);
  });

  it("hands Move to the page, and Escape cancels", () => {
    const { onMove, onCancel } = open();

    fireEvent.click(screen.getByRole("button", { name: "Move" }));
    expect(onMove).toHaveBeenCalled();

    fireEvent.keyDown(screen.getByRole("dialog", { name: "Edit WP02" }), { key: "Escape" });
    expect(onCancel).toHaveBeenCalled();
  });

  it("follows the drafts: a note on a constrained mark keeps the constraint's symbol", () => {
    open({ rounding: undefined });

    fireEvent.change(screen.getByLabelText("Course routing constraint for WP02"), {
      target: { value: "port" },
    });
    fireEvent.change(screen.getByLabelText("Comments for WP02"), {
      target: { value: "tide rips here" },
    });
    expect(screen.getByTestId("mark-symbol-meaning").textContent).toBe("keep to port");

    fireEvent.change(screen.getByLabelText("Course routing constraint for WP02"), {
      target: { value: "none" },
    });
    expect(screen.getByTestId("mark-symbol-meaning").textContent).toBe("has a comment");
  });
});

const planWaypoint: PlanWaypoint = {
  id: "U1",
  latitude: 47.3,
  longitude: -122.5,
  kind: "user",
  order: 2,
  user_moved: true,
};

describe("WaypointDialog (SCRUM-1422)", () => {
  it("shows the User moved waypoint checkbox checked for a locked waypoint", () => {
    render(<WaypointDialog waypoint={planWaypoint} onSave={() => undefined} onCancel={() => undefined} />);

    expect(screen.getByRole("dialog", { name: "Waypoint U1" })).toBeInTheDocument();
    const box = screen.getByLabelText("User moved waypoint") as HTMLInputElement;
    expect(box.checked).toBe(true);
  });

  it("saves the checkbox as unchecked, releasing the lock", () => {
    const onSave = vi.fn();
    const onCancel = vi.fn();
    render(<WaypointDialog waypoint={planWaypoint} onSave={onSave} onCancel={onCancel} />);

    fireEvent.click(screen.getByLabelText("User moved waypoint"));
    expect(onSave).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSave).toHaveBeenCalledWith(false);
    expect(onCancel).not.toHaveBeenCalled();
  });

  it("starts unchecked for a free waypoint and saves it as locked", () => {
    const onSave = vi.fn();
    render(
      <WaypointDialog
        waypoint={{ ...planWaypoint, kind: "tack", user_moved: false }}
        onSave={onSave}
        onCancel={() => undefined}
      />,
    );
    const box = screen.getByLabelText("User moved waypoint") as HTMLInputElement;
    expect(box.checked).toBe(false);
    fireEvent.click(box);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSave).toHaveBeenCalledWith(true);
  });

  it("throws the draft away on Cancel and Escape", () => {
    const onSave = vi.fn();
    const onCancel = vi.fn();
    render(<WaypointDialog waypoint={planWaypoint} onSave={onSave} onCancel={onCancel} />);

    fireEvent.click(screen.getByLabelText("User moved waypoint"));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onSave).not.toHaveBeenCalled();

    fireEvent.keyDown(screen.getByTestId("waypoint-dialog"), { key: "Escape" });
    expect(onCancel).toHaveBeenCalledTimes(2);
  });
});

describe("MarkMoveAlert (SCRUM-1422)", () => {
  it("asks the owner's sentence and offers Save, Save as and Cancel", () => {
    const onSave = vi.fn();
    const onSaveAs = vi.fn();
    const onCancel = vi.fn();
    render(<MarkMoveAlert onSave={onSave} onSaveAs={onSaveAs} onCancel={onCancel} />);

    expect(screen.getByRole("alertdialog", { name: "Changing the course" })).toBeInTheDocument();
    expect(screen.getByTestId("mark-move-message").textContent).toBe(
      "You are changing the course. Your changes will be lost unless you save.",
    );
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSave).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Save as" }));
    expect(onSaveAs).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });
});
