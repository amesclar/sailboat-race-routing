import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MarkModal, MarkMoveAlert, WaypointDialog } from "./MarkModal";
import type { ValidationFinding } from "./validation";
import type { PlanWaypoint, Waypoint } from "./waypoints";

const mark: Waypoint = {
  name: "Peapod Rocks",
  latitude: 47.34125,
  longitude: -122.51275,
  rounding: "port",
};

function open(overrides: Partial<Waypoint> = {}, finding: ValidationFinding | null = null) {
  const onSave = vi.fn();
  const onMove = vi.fn();
  const onDelete = vi.fn();
  const onCancel = vi.fn();
  render(
    <MarkModal
      frame="WP02"
      waypoint={{ ...mark, ...overrides }}
      finding={finding}
      onSave={onSave}
      onMove={onMove}
      onDelete={onDelete}
      onCancel={onCancel}
    />,
  );
  return { onSave, onMove, onDelete, onCancel };
}

const blockingFinding: ValidationFinding = {
  level: "blocking",
  code: "crosses_shoal",
  message: "the route crosses shoal at NOAA ENC US5OAKFG depth area 3.6–5.4 m",
  latitude: 37.821,
  longitude: -122.448,
  subject: "NOAA ENC US5OAKFG depth area 3.6–5.4 m",
  waypoint: "WP02",
  evidence: "NOAA ENC US5OAKFG depth area 3.6–5.4 m",
  anchor: { kind: "mark", id: "2" },
};

const warningFinding: ValidationFinding = {
  ...blockingFinding,
  level: "warning",
  code: "rounding_side_mismatch",
  message: "Please review WP02 — the rounding side does not match the chart",
  evidence: "",
};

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

  it("keeps the symbol key behind a Legend below the header and above Name (SCRUM-1408)", () => {
    open();

    const key = screen.getByTestId("symbol-key");
    expect(key.textContent).toContain("keep to port or starboard");
    expect(key.textContent).toContain("a comment (a constraint wins)");

    // Closed by default: the dialog shows one Legend line; open it shows the built key words.
    const legend = screen.getByTestId("mark-legend") as HTMLDetailsElement;
    expect(legend.tagName).toBe("DETAILS");
    expect(legend.open).toBe(false);
    expect(legend.querySelector("summary")?.textContent).toBe("Legend");
    expect(legend.contains(key)).toBe(true);
    const header = screen.getByRole("heading", { level: 2 });
    const name = screen.getByLabelText("Name of WP02");
    expect(header.compareDocumentPosition(legend) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(legend.compareDocumentPosition(name) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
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

describe("MarkModal finding block (SCRUM-1408)", () => {
  it("shows a blocking finding under the header and above Name, in the card's words", () => {
    open({}, blockingFinding);

    const block = screen.getByTestId("mark-finding");
    expect(block.getAttribute("role")).toBe("status");
    expect(block.getAttribute("aria-label")).toBe("Route check finding for WP02");
    expect(block.getAttribute("data-level")).toBe("blocking");
    expect(block.className).toContain("border-alert-edge");
    expect(block.textContent).toContain("Blocking");
    expect(screen.getByTestId("finding-icon-blocking")).toBeTruthy();
    expect(block.textContent).toContain("crosses_shoal");
    expect(block.textContent).toContain("the route crosses shoal at NOAA ENC US5OAKFG");
    expect(block.textContent).toContain("NOAA ENC US5OAKFG depth area 3.6–5.4 m");
    // The subject and the evidence are behind Why, with the position and the code.
    const why = block.querySelector("details");
    expect(why?.querySelector("summary")?.textContent).toBe("Why");
    expect(why?.textContent).toContain("WP02 at 37.82100,-122.44800. Code crosses_shoal.");
    expect(screen.getByTestId("mark-finding-source").textContent).toBe(
      "From the last Route check on these marks. Check again in the Route check panel after a change.",
    );

    const header = screen.getByRole("heading", { level: 2 });
    const name = screen.getByLabelText("Name of WP02");
    expect(header.compareDocumentPosition(block) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(block.compareDocumentPosition(name) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows a warning in the warning tones with the triangle icon", () => {
    open({}, warningFinding);

    const block = screen.getByTestId("mark-finding");
    expect(block.getAttribute("data-level")).toBe("warning");
    expect(block.className).toContain("border-warn-edge");
    expect(block.textContent).toContain("Warning");
    expect(screen.getByTestId("finding-icon-warning")).toBeTruthy();
    expect(block.textContent).toContain("Please review WP02 — the rounding side does not match the chart");
  });

  it("shows no block when the mark has no finding", () => {
    open({}, null);

    expect(screen.queryByTestId("mark-finding")).toBeNull();
    const header = screen.getByRole("heading", { level: 2 });
    const legend = screen.getByTestId("mark-legend");
    expect(header.compareDocumentPosition(legend) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("keeps the block read-only: Move, Delete, Cancel and Save are the only buttons", () => {
    open({}, blockingFinding);

    const block = screen.getByTestId("mark-finding");
    expect(block.querySelectorAll("button")).toHaveLength(0);
    expect(block.querySelectorAll("a")).toHaveLength(0);
    expect(
      screen.getAllByRole("button").map((button) => button.textContent?.trim()),
    ).toEqual(["Move", "Delete WP02", "Cancel", "Save"]);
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
    render(
      <WaypointDialog
        waypoint={planWaypoint}
        onSave={() => undefined}
        onConvert={() => undefined}
        onDelete={() => undefined}
        onCancel={() => undefined}
      />,
    );

    expect(screen.getByRole("dialog", { name: "Waypoint U1" })).toBeInTheDocument();
    const box = screen.getByLabelText("User moved waypoint") as HTMLInputElement;
    expect(box.checked).toBe(true);
  });

  it("saves the checkbox as unchecked, releasing the lock", () => {
    const onSave = vi.fn();
    const onCancel = vi.fn();
    render(
      <WaypointDialog
        waypoint={planWaypoint}
        onSave={onSave}
        onConvert={() => undefined}
        onDelete={() => undefined}
        onCancel={onCancel}
      />,
    );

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
        onConvert={() => undefined}
        onDelete={() => undefined}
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
    render(
      <WaypointDialog
        waypoint={planWaypoint}
        onSave={onSave}
        onConvert={() => undefined}
        onDelete={() => undefined}
        onCancel={onCancel}
      />,
    );

    fireEvent.click(screen.getByLabelText("User moved waypoint"));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onSave).not.toHaveBeenCalled();

    fireEvent.keyDown(screen.getByTestId("waypoint-dialog"), { key: "Escape" });
    expect(onCancel).toHaveBeenCalledTimes(2);
  });

  it("offers Convert to Mark with its i note (SCRUM-1466)", () => {
    const onConvert = vi.fn();
    render(
      <WaypointDialog
        waypoint={planWaypoint}
        onSave={() => undefined}
        onConvert={onConvert}
        onDelete={() => undefined}
        onCancel={() => undefined}
      />,
    );

    expect(screen.getByTestId("convert-note")).toHaveTextContent(
      /A waypoint is a point on the plan's track.*A mark is part of the course/,
    );
    fireEvent.click(screen.getByRole("button", { name: "Convert to Mark" }));
    expect(onConvert).toHaveBeenCalledTimes(1);
  });

  it("asks once to delete and keeps the waypoint on Keep (SCRUM-1468)", () => {
    const onDelete = vi.fn();
    const onCancel = vi.fn();
    render(
      <WaypointDialog
        waypoint={planWaypoint}
        onSave={() => undefined}
        onConvert={() => undefined}
        onDelete={onDelete}
        onCancel={onCancel}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Delete U1" }));
    expect(onDelete).not.toHaveBeenCalled();
    expect(screen.getByText("Delete U1 from the plan? This cannot be undone.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Keep U1" }));
    expect(screen.queryByRole("button", { name: "Yes, delete U1" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Delete U1" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete U1" }));
    expect(onDelete).toHaveBeenCalledTimes(1);
    expect(onCancel).not.toHaveBeenCalled();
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

describe("dialogs sit above the chart layers (SCRUM-1467)", () => {
  it("renders the mark modal, waypoint dialog and alert outside the chart layer and keeps Delete clickable", () => {
    const onDelete = vi.fn();
    const { container } = render(
      <div data-testid="chart-layer">
        <MarkModal
          frame="M01"
          waypoint={{ name: "Peapod Rocks", latitude: 47.34, longitude: -122.51 }}
          onSave={() => undefined}
          onMove={() => undefined}
          onDelete={onDelete}
          onCancel={() => undefined}
        />
        <WaypointDialog
          waypoint={planWaypoint}
          onSave={() => undefined}
          onConvert={() => undefined}
          onDelete={() => undefined}
          onCancel={() => undefined}
        />
        <MarkMoveAlert
          onSave={() => undefined}
          onSaveAs={() => undefined}
          onCancel={() => undefined}
        />
      </div>,
    );
    const layer = screen.getByTestId("chart-layer");
    for (const dialog of screen.getAllByRole("dialog")) {
      expect(layer.contains(dialog)).toBe(false);
    }
    expect(layer.contains(screen.getByRole("alertdialog"))).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Delete M01" }));
    const yes = screen.getByRole("button", { name: "Yes, delete M01" });
    expect(yes).toBeEnabled();
    fireEvent.click(yes);
    expect(onDelete).toHaveBeenCalledTimes(1);
    expect(container.contains(screen.getByRole("dialog", { name: "Edit M01" }))).toBe(false);
  });
});
