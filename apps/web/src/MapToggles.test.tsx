import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { MapToggles } from "./MapToggles";

function toggles(hasSailChanges: boolean) {
  render(
    <MapToggles
      showGlyphs={false}
      onShowGlyphs={() => undefined}
      hasSailChanges={hasSailChanges}
      glyphs={[]}
      glyphSource="the plan's conditions"
    />,
  );
}

describe("the chart's toggles", () => {
  it("draws the sail-chip key where the chart draws the chip (SCRUM-1025)", () => {
    toggles(true);

    const key = screen.getByTestId("sail-key");
    expect(key).toHaveTextContent("▾ Genoa 2 · 1 h");
    expect(key).toHaveTextContent("above the line, where the sail changes");
    // A change inside a leg happens at its own point, not at a mark (SCRUM-1122).
    expect(key).not.toHaveTextContent(/mark/i);
    // The key's swatch is the chip's own box, not a second style.
    expect(key.querySelector("span")?.className).toContain("border-black");
  });

  it("offers the sail key only while the plan names a change", () => {
    toggles(false);

    expect(screen.queryByTestId("sail-key")).toBeNull();
    // The Sail changes tick box moved to the Plan Results panel (SCRUM-1351): the chart box keeps
    // only the Weather glyphs toggle and the chip key.
    expect(screen.queryByTestId("toggle-sail-changes")).toBeNull();
  });
});
