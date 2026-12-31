import { describe, expect, it } from "vitest";

import {
  clampPanelWidth,
  defaultPanelWidth,
  isNarrowPanel,
  maxPanelWidth,
  PANEL_DEFAULT_CHART_MIN,
  PANEL_MIN_WIDTH,
  panelShouldClose,
  panelWidthFor,
} from "./planPanel";

describe("Plan Results panel width (SCRUM-1350, SCRUM-1456)", () => {
  it("opens at 39 rem, 50% of the window or the window less 560 px of chart (SCRUM-1501)", () => {
    expect(PANEL_DEFAULT_CHART_MIN).toBe(560);
    expect(defaultPanelWidth(1440)).toBe(624);
    expect(defaultPanelWidth(1280)).toBe(624);
    expect(defaultPanelWidth(1200)).toBe(600);
    expect(defaultPanelWidth(1080)).toBe(520);
    expect(defaultPanelWidth(1024)).toBe(464);
    expect(defaultPanelWidth(900)).toBe(340);
    // The 280 px minimum wins when a desktop window is too narrow for both.
    expect(defaultPanelWidth(820)).toBe(280);
    expect(panelWidthFor(1440, null)).toBe(624);
    expect(panelWidthFor(1080, null)).toBe(520);
    expect(panelWidthFor(1024, null)).toBe(464);
    expect(panelWidthFor(900, null)).toBe(340);
  });

  it("fills the width below 900 px", () => {
    expect(isNarrowPanel(899)).toBe(true);
    expect(isNarrowPanel(900)).toBe(false);
    expect(panelWidthFor(899, 600)).toBe(899);
    expect(panelWidthFor(768, null)).toBe(768);
  });

  it("remembers a dragged width and keeps 560 px of chart for it (SCRUM-1501)", () => {
    expect(panelWidthFor(1440, 600)).toBe(600);
    expect(panelWidthFor(1440, 100)).toBe(PANEL_MIN_WIDTH);
    // A remembered width is capped so 560 px of chart stays visible.
    expect(panelWidthFor(1440, 4000)).toBe(1440 - PANEL_DEFAULT_CHART_MIN);
    expect(panelWidthFor(1024, 600)).toBe(1024 - PANEL_DEFAULT_CHART_MIN);
    expect(panelWidthFor(900, 600)).toBe(900 - PANEL_DEFAULT_CHART_MIN);
    // The drag limit itself stays at the 280 px chart minimum.
    expect(clampPanelWidth(1200, 2000)).toBe(920);
    expect(maxPanelWidth(1440)).toBe(1440 - 280);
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
