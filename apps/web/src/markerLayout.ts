// Chart marker layout (SCRUM-1461): symbols that share a position are offset apart so each id
// stays readable, and a leader line joins an offset symbol to its point. The coordinates and the
// waypoint and mark data are never changed.

/** How far apart two positions are in degrees before they count as the same point on the chart. */
const SAME_POINT_DEG = 1e-4;

/** One position in the layout: a course mark or a plan waypoint. */
export type LayoutPoint = {
  id: string;
  latitude: number;
  longitude: number;
  kind?: string;
};

/** A marker's pixel offset from its point, `[x, y]` as MapLibre takes it. */
export type MarkerOffset = readonly [number, number];

/** The vertical step between symbols that share a point. */
export const SHARED_MARKER_STEP_PX = 26;

const NO_OFFSET: MarkerOffset = [0, 0];

/** True when two coordinates are the same point on the chart. */
export function samePoint(a: LayoutPoint, b: LayoutPoint): boolean {
  return (
    Math.abs(a.latitude - b.latitude) <= SAME_POINT_DEG &&
    Math.abs(a.longitude - b.longitude) <= SAME_POINT_DEG
  );
}

/** The offsets for waypoints that share a position with a mark or with each other. */
export function waypointOffsets(
  marks: readonly LayoutPoint[],
  waypoints: readonly LayoutPoint[],
): Map<string, MarkerOffset> {
  const offsets = new Map<string, MarkerOffset>();
  for (const waypoint of waypoints) {
    const cluster = waypoints
      .filter((other) => samePoint(other, waypoint))
      .sort((a, b) => {
        // A circle sits before a sail-change star, so the star takes the next free slot.
        const starA = a.kind === "sail_change" ? 1 : 0;
        const starB = b.kind === "sail_change" ? 1 : 0;
        return starA - starB || a.id.localeCompare(b.id);
      });
    const index = cluster.findIndex((other) => other.id === waypoint.id);
    const sharesMark = marks.some((mark) => samePoint(mark, waypoint));
    const slot = index + (sharesMark ? 1 : 0);
    const othersAtPoint = sharesMark ? slot : Math.max(0, index);
    const offset: MarkerOffset =
      othersAtPoint === 0
        ? NO_OFFSET
        : [0, othersAtPoint % 2 === 1 ? SHARED_MARKER_STEP_PX : -SHARED_MARKER_STEP_PX * (othersAtPoint / 2)];
    offsets.set(waypoint.id, offset);
  }
  return offsets;
}

/** A thin leader line from an offset marker's centre back to its point. */
export function leaderElement(offset: MarkerOffset): HTMLElement {
  const line = document.createElement("span");
  line.dataset.markerLeader = "true";
  line.setAttribute("aria-hidden", "true");
  line.className = "pointer-events-none absolute left-1/2 top-1/2 w-px bg-ink/60";
  const length = Math.hypot(offset[0], offset[1]);
  line.style.height = `${length}px`;
  line.style.transformOrigin = "0 0";
  line.style.transform = `rotate(${Math.atan2(-offset[1], -offset[0])}rad) translateY(-50%)`;
  return line;
}
