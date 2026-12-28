// The chart's own controls (SCRUM-735), in wind-map's shape: one rounded column with `+`, the live
// level and `−`, and a compass above it once the chart has been turned. wind-map puts its group in
// the map's top-right corner; here that corner is the conditions readout (SCRUM-738), so the group
// sits on the same right edge above the chart credit. The map itself is a browser fact; the states
// these buttons draw are `mapCamera.ts`, tested without WebGL.

import type { MapControlState } from "./mapCamera";

const BUTTON =
  "flex h-9 cursor-pointer items-center justify-center border-0 bg-transparent p-0 text-base leading-none text-ink transition hover:bg-panel hover:text-accent disabled:cursor-default disabled:opacity-40 pointer-coarse:h-11";

export function MapControls({
  view,
  onZoomIn,
  onZoomOut,
  onResetBearing,
  panelOpen = false,
  panelWidth = 0,
}: {
  /** What the camera is doing now: the level, the two ends and whether it has been turned. */
  view: MapControlState;
  onZoomIn: () => void;
  onZoomOut: () => void;
  /** North-up and flat again in one move, as MapLibre's own compass does. */
  onResetBearing: () => void;
  /**
   * Whether the results drawer covers the chart's right edge (SCRUM-1021). The group steps left by
   * the panel's measured width (SCRUM-1350) and stays pressable; closed, it returns to the same
   * edge, so a crew's hand finds it in the same place twice.
   */
  panelOpen?: boolean;
  /** The measured Plan Results panel width in pixels while it is open. */
  panelWidth?: number;
}) {
  return (
    <div
      className="absolute bottom-[7rem] z-[2] flex flex-col items-end gap-2 print:hidden"
      data-testid="map-controls"
      style={{ right: panelOpen ? `calc(${panelWidth}px + 0.9rem)` : "0.9rem" }}
    >
      {view.rotated ? (
        <button
          type="button"
          aria-label="Reset bearing to north"
          title="Reset bearing to north"
          data-testid="reset-bearing"
          onClick={onResetBearing}
          className={`${BUTTON} w-9 rounded-lg border border-hairline bg-chart-list pointer-coarse:w-11`}
        >
          {/* The needle turns with the chart, like MapLibre's compass, so it points north on screen. */}
          <svg
            viewBox="0 0 24 24"
            width="18"
            height="18"
            aria-hidden="true"
            focusable="false"
            style={{ transform: `rotate(${-view.bearing}deg)` }}
          >
            <path d="M12 2 15.5 12 12 22 8.5 12Z" fill="currentColor" />
          </svg>
        </button>
      ) : null}
      <div
        role="group"
        aria-label="Map zoom"
        data-testid="zoom-control"
        className="flex w-9 flex-col items-stretch overflow-hidden rounded-lg border border-hairline bg-chart-list shadow-lg pointer-coarse:w-11"
      >
        <button
          type="button"
          aria-label="Zoom in"
          title="Zoom in"
          data-testid="zoom-in"
          onClick={onZoomIn}
          disabled={!view.canZoomIn}
          className={BUTTON}
        >
          +
        </button>
        <span
          data-testid="zoom-level"
          aria-live="polite"
          className="flex h-7 items-center justify-center border-y border-hairline text-[11px] tabular-nums text-muted"
        >
          {view.zoom}
        </span>
        <button
          type="button"
          aria-label="Zoom out"
          title="Zoom out"
          data-testid="zoom-out"
          onClick={onZoomOut}
          disabled={!view.canZoomOut}
          className={BUTTON}
        >
          −
        </button>
      </div>
    </div>
  );
}
