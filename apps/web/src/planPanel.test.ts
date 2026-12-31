import { describe, expect, it } from "vitest";

import {
  clampPanelWidth,
  defaultPanelWidth,
  isNarrowPanel,
  maxPanelWidth,
  PANEL_MIN_WIDTH,
  panelShouldClose,
  panelWidthFor,
} from "./planPanel";

describe("Plan Results panel width (SCRUM-1350, SCRUM-1456)", () => {
  it("opens at 39 rem or 50% of the window, whichever is smaller", () => {
    expect(defaultPanelWidth(1440)).toBe(624);
    expect(defaultPanelWidth(1080)).toBe(540);
    expect(defaultPanelWidth(1200)).toBe(600);
    expect(defaultPanelWidth(900)).toBe(450);
    expect(panelWidthFor(1440, null)).toBe(624);
    expect(panelWidthFor(1200, null)).toBe(600);
  });

  it("fills the width below 900 px", () => {
    expect(isNarrowPanel(899)).toBe(true);
    expect(isNarrowPanel(900)).toBe(false);
    expect(panelWidthFor(899, 600)).toBe(899);
    expect(panelWidthFor(768, null)).toBe(768);
  });

  it("remembers a dragged width and clamps it so the panel and chart share the window", () => {
    expect(panelWidthFor(1440, 600)).toBe(600);
    expect(panelWidthFor(1440, 100)).toBe(PANEL_MIN_WIDTH);
    expect(panelWidthFor(1440, 4000)).toBe(maxPanelWidth(1440));
    expect(clampPanelWidth(1200, 2000)).toBe(920);
    expect(panelWidthFor(1440, Number.NaN)).toBe(624);
    expect(panelWidthFor(1440, 0)).toBe(624);
  });

  it("closes below the smaller of a third of the window and 280 px (SCRUM-1499)", () => {
    expect(panelShouldClose(1440, 480)).toBe(false);
    expect(panelShouldClose(1440, 280)).toBe(false);
    expect(panelShouldClose(1440, 279)).toBe(true);
    expect(panelShouldClose(1024, 280)).toBe(false);
    expect(panelShouldClose(1024, 279)).toBe(true);
    // A wide window opens at 624 px, below one third of 1952 px but above 280 px, so it stays open.
    expect(panelShouldClose(1952, 624)).toBe(false);
    expect(panelShouldClose(1952, 400)).toBe(false);
    expect(panelShouldClose(1952, 279)).toBe(true);
    // The narrow layout fills the window and keeps its own rules.
    expect(panelShouldClose(800, 200)).toBe(false);
  });
});
