// The Plan Results panel's width (SCRUM-1350, SCRUM-1456): it grows out of the old 30 rem drawer to
// 39 rem or 50% of the window, whichever is smaller. The crew can drag its left edge and the
// browser keeps that width beside the units and bearings; on a narrow window below 900 px the
// panel fills the space between the top bar and the footer. The close rule (SCRUM-1499): a panel
// dragged narrower than the smaller of a third of the window and 280 px closes, and a handle stays
// visible to reopen it.

/** The default panel width at 1440 px and wider: 39 rem (SCRUM-1456). */
export const PANEL_DEFAULT_MAX_REM = 39;
/** The default panel's share of a narrower desktop window (SCRUM-1456). */
export const PANEL_DEFAULT_FRACTION = 0.5;
/** Below this width the panel fills the window, as the mockup draws it. */
export const PANEL_NARROW_BREAKPOINT = 900;
/** The narrowest the panel can be dragged while it stays on screen. */
export const PANEL_MIN_WIDTH = 280;
/** The least chart width the maximum leaves usable. */
export const PANEL_CHART_MIN_WIDTH = 280;
/** The least chart width the opening and remembered width leave on a desktop window (SCRUM-1501). */
export const PANEL_DEFAULT_CHART_MIN = 560;
/** The close rule's fraction: narrower than 1/3 of the landing page width closes. */
export const PANEL_CLOSE_FRACTION = 1 / 3;

/** Whether the viewport is in the panel's full-width narrow layout. */
export function isNarrowPanel(viewportWidth: number): boolean {
  return viewportWidth < PANEL_NARROW_BREAKPOINT;
}

/**
 * The opening width on a desktop window (SCRUM-1456, SCRUM-1501): 39 rem, 50% of the window, or
 * the window less 560 px of chart, whichever is smaller. Never narrower than the 280 px minimum:
 * on a very narrow desktop window the minimum wins.
 */
export function defaultPanelWidth(viewportWidth: number): number {
  const wanted = Math.min(
    PANEL_DEFAULT_MAX_REM * 16,
    viewportWidth * PANEL_DEFAULT_FRACTION,
    viewportWidth - PANEL_DEFAULT_CHART_MIN,
  );
  return Math.max(PANEL_MIN_WIDTH, wanted);
}

/** The widest the panel may be dragged while it leaves the chart usable. */
export function maxPanelWidth(viewportWidth: number): number {
  return Math.max(PANEL_MIN_WIDTH, viewportWidth - PANEL_CHART_MIN_WIDTH);
}

/** Keep a panel width between the minimum and the maximum for this window. */
export function clampPanelWidth(viewportWidth: number, width: number): number {
  return Math.min(Math.max(width, PANEL_MIN_WIDTH), maxPanelWidth(viewportWidth));
}

/**
 * The width the panel shows: full width below 900 px; otherwise the remembered width, or the
 * default when none was remembered, clamped so it stays on screen and leaves the chart usable.
 */
export function panelWidthFor(viewportWidth: number, storedWidth: number | null): number {
  if (isNarrowPanel(viewportWidth)) {
    return Math.max(0, viewportWidth);
  }
  const stored =
    storedWidth !== null && Number.isFinite(storedWidth) && storedWidth > 0 ? storedWidth : null;
  // The 560 px chart minimum also holds for a remembered width and when the window narrows
  // (SCRUM-1501).
  const kept = clampPanelWidth(viewportWidth, stored ?? defaultPanelWidth(viewportWidth));
  const chartCap = Math.max(PANEL_MIN_WIDTH, viewportWidth - PANEL_DEFAULT_CHART_MIN);
  return Math.round(Math.min(kept, chartCap));
}

/**
 * The close rule (SCRUM-1499): on a desktop window, narrower than the smaller of a third of the
 * window and the 280 px minimum closes it. On every desktop window the line is 280 px, so a drag
 * narrows in steps down to 280 px and closes below it.
 */
export function panelShouldClose(viewportWidth: number, width: number): boolean {
  return (
    !isNarrowPanel(viewportWidth) &&
    width < Math.min(viewportWidth * PANEL_CLOSE_FRACTION, PANEL_MIN_WIDTH)
  );
}
