import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Course } from "./api";
import { DuplicateCourse } from "./DuplicateCourse";

const STORED: Course = {
  id: 11,
  leg_id: 5,
  kind: "official",
  version: 2,
  source_quote: "Imported from round-whidbey-2026-navionics-rte.gpx",
  created_at: "2026-12-04T09:15:00Z",
  marks: [
    { id: 1, name: "Start", latitude: 47.3, longitude: -122.4, position: 0, rounding: "none" },
    { id: 2, name: "Finish", latitude: 47.4, longitude: -122.5, position: 1, rounding: null },
  ],
};

describe("DuplicateCourse", () => {
  it("names the stored course instead of asking about an unnamed one", () => {
    const { unmount } = render(
      <DuplicateCourse stored={STORED} onUse={() => undefined} onImportAgain={() => undefined} />,
    );
    expect(screen.getByRole("alert").textContent).toContain(
      "2 marks · v2 · stored 2026-12-04",
    );
    expect(screen.getByRole("alert").textContent).not.toMatch(/official course|verified course/i);
    unmount();

    render(
      <DuplicateCourse
        stored={{ ...STORED, kind: "verified", version: 1, created_at: undefined, marks: [STORED.marks[0]] }}
        onUse={() => undefined}
        onImportAgain={() => undefined}
      />,
    );
    expect(screen.getByRole("alert").textContent).toContain("1 mark · v1");
  });

  it("offers the two answers the ticket names, and nothing else", () => {
    const onUse = vi.fn();
    const onImportAgain = vi.fn();
    render(<DuplicateCourse stored={STORED} onUse={onUse} onImportAgain={onImportAgain} />);

    const question = screen.getByRole("alert");
    expect(question.textContent).toContain("This leg already holds this course");
    expect(question.textContent).toContain("2 marks · v2 · stored 2026-12-04");

    fireEvent.click(screen.getByRole("button", { name: "Use the stored course" }));
    expect(onUse).toHaveBeenCalled();
    expect(onImportAgain).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Import it again" }));
    expect(onImportAgain).toHaveBeenCalled();
  });
});
