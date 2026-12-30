// SCRUM-1384: long plan feedback folds behind a More link, and the More link opens one window with
// Errors, Warnings and Notes in that order, in their colours, with no message lost.

import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { PlanMessages } from "./PlanMessages";
import { messageGroups, messageLevel, planMessages } from "./planMessageList";

const ERROR_GAP =
  'These legs are estimated. Please update the segment marked "Gap" and replan.';
const ERROR_SECOND_GAP =
  'leg 2 (Peapod Rocks -> Finish) is a gap: land. These legs are estimated. Please update the segment marked "Gap" and replan.';
const WARNING =
  "Water current data is not available for this area. No water current station is within 20 nm of this course. The plan uses wind and wave data only and assumes zero drift.";
const NOTE_GRID =
  "the route is the fastest path found on a 0.25 NM grid at 10° heading steps; a finer grid is a different, more expensive answer";
const NOTE_SAIL =
  "the sail was re-chosen at each step with a 15% margin, so this leg flew Genoa 1, Genoa 3 rather than one sail throughout";

const ALL = [ERROR_GAP, ERROR_SECOND_GAP, WARNING, NOTE_GRID, NOTE_SAIL];

/** Make the clamped preview report more lines than it shows, as a real overflow does. */
function overflowPreview() {
  Object.defineProperty(HTMLElement.prototype, "scrollHeight", {
    configurable: true,
    get: () => 90,
  });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", {
    configurable: true,
    get: () => 40,
  });
}

afterEach(() => {
  // The other tests in this suite (and the Schedule suite) measure with the plain zeros of jsdom.
  delete (HTMLElement.prototype as { scrollHeight?: number }).scrollHeight;
  delete (HTMLElement.prototype as { clientHeight?: number }).clientHeight;
});

describe("plan message groups", () => {
  it("sorts errors, warnings and notes from the sentence, and keeps every message", () => {
    const messages = planMessages(ALL);
    expect(messages.map((message) => message.level)).toEqual([
      "error",
      "error",
      "warning",
      "note",
      "note",
    ]);
    const groups = messageGroups(messages);
    expect(groups.map((group) => group.title)).toEqual(["Errors", "Warnings", "Notes"]);
    expect(groups.flatMap((group) => group.items.map((item) => item.text))).toEqual(
      expect.arrayContaining(ALL),
    );
    expect(messageLevel("the route is the grid")).toBe("note");
  });
});

describe("the plan messages block", () => {
  it("shows no More link when every message fits in the two clamped lines", () => {
    render(<PlanMessages warnings={[ERROR_GAP]} />);
    expect(screen.getByTestId("plan-warning-block")).toHaveTextContent(ERROR_GAP);
    expect(screen.queryByTestId("plan-messages-more")).toBeNull();
  });

  it("shows More for long feedback and opens one window with the three groups in order", () => {
    overflowPreview();
    render(<PlanMessages warnings={ALL} />);

    const more = screen.getByTestId("plan-messages-more");
    expect(more).toHaveTextContent(/More/);
    fireEvent.click(more);

    const dialog = screen.getByRole("dialog", { name: "Plan messages" });
    const sections = within(dialog).getAllByTestId(/^plan-messages-(error|warning|note)$/);
    expect(sections.map((section) => section.getAttribute("aria-label"))).toEqual([
      "Errors",
      "Warnings",
      "Notes",
    ]);

    const errors = within(dialog).getByTestId("plan-messages-error");
    expect(errors.className).toContain("bg-alert-bg");
    expect(errors.className).toContain("text-alert-ink");
    expect(errors).toHaveTextContent(ERROR_GAP);
    expect(errors).toHaveTextContent(ERROR_SECOND_GAP);
    // A group with more than one item numbers its items.
    expect(within(errors).getByText("1.")).toBeInTheDocument();
    expect(within(errors).getByText("2.")).toBeInTheDocument();

    const warning = within(dialog).getByTestId("plan-messages-warning");
    expect(warning.className).toContain("bg-warn-bg");
    expect(warning.className).toContain("text-warn-ink");
    expect(warning).toHaveTextContent(WARNING);
    // A single item carries no number.
    expect(within(warning).queryByText("1.")).toBeNull();

    const notes = within(dialog).getByTestId("plan-messages-note");
    expect(notes.className).not.toContain("bg-warn-bg");
    expect(notes.className).not.toContain("bg-alert-bg");
    expect(notes.className).toContain("text-ink");
    expect(notes).toHaveTextContent(NOTE_GRID);
    expect(notes).toHaveTextContent(NOTE_SAIL);
    expect(within(notes).getByText("1.")).toBeInTheDocument();
    expect(within(notes).getByText("2.")).toBeInTheDocument();

    // Escape closes the window; the Close button opens and closes it again.
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("plan-messages-window")).toBeNull();

    fireEvent.click(screen.getByTestId("plan-messages-more"));
    fireEvent.click(screen.getByTestId("plan-messages-close"));
    expect(screen.queryByTestId("plan-messages-window")).toBeNull();
  });
});
