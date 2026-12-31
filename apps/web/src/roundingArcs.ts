// The mark rounding drawn on the chart (SCRUM-1485): part of the track, on the side the mark is
// rounded (red for port, green for starboard), with a minimum on-screen size at 100% zoom. It is a
// symbol, not a measurement: when the real rounding is smaller than the minimum, the drawn line
// still bulges to the minimum; when it is larger, the true track near the mark is coloured.

import { type Waypoint, roleOf } from "./waypoints";

/** The smallest arc drawn around a mark, in screen pixels. */
export const ROUNDING_MIN_PX = 16;

/** The side colours: the same red and green the mark symbols use. */
export const ROUNDING_COLOURS = { port: "#d64545", starboard: "#7fd1a8" } as const;

export type RoundingSide = keyof typeof ROUNDING_COLOURS;

export type PixelPoint = { x: number; y: number };

export type RoundingArc = {
  side: RoundingSide;
  colour: string;
  /** A GeoJSON LineString's coordinates: [longitude, latitude] pairs. */
  coordinates: [number, number][];
};

/** Half the angle an arc spans either side of the pass direction. */
const ARC_SPAN_DEG = 70;
const ARC_STEPS = 8;

function distanceToSegment(point: PixelPoint, start: PixelPoint, end: PixelPoint): number {
  const dx = end.x - start.x;
  const dy = end.y - start.y;
  const lengthSquared = dx * dx + dy * dy;
  if (lengthSquared === 0) {
    return Math.hypot(point.x - start.x, point.y - start.y);
  }
  const t = Math.max(0, Math.min(1, ((point.x - start.x) * dx + (point.y - start.y) * dy) / lengthSquared));
  return Math.hypot(point.x - (start.x + t * dx), point.y - (start.y + t * dy));
}

/**
 * The rounding arcs for the course, from the marks, the track and the chart's own projection.
 *
 * A mark with no side (start, finish, log, or a round mark with no side) gets no arc. The pass side
 * is the side of the mark the boat travels on: right of the course for port, left for starboard.
 */
export function roundingArcs(
  course: readonly Waypoint[],
  track: readonly { latitude: number; longitude: number }[],
  project: (longitude: number, latitude: number) => PixelPoint,
  unproject: (x: number, y: number) => { longitude: number; latitude: number },
  minPx: number = ROUNDING_MIN_PX,
): RoundingArc[] {
  const trackPx = track.map((point) => project(point.longitude, point.latitude));
  const arcs: RoundingArc[] = [];
  course.forEach((mark, index) => {
    const side = mark.rounding;
    if (roleOf(mark) !== "round" || (side !== "port" && side !== "starboard")) {
      return;
    }
    const previous = course[index - 1];
    const next = course[index + 1];
    if (!previous || !next) {
      return;
    }
    const centre = project(mark.longitude, mark.latitude);
    // The real rounding: the closest the track comes to the mark, in screen pixels.
    let realPx = Number.POSITIVE_INFINITY;
    let nearest = -1;
    trackPx.forEach((point, pointIndex) => {
      const distance = Math.hypot(point.x - centre.x, point.y - centre.y);
      if (distance < realPx) {
        realPx = distance;
        nearest = pointIndex;
      }
    });
    for (let i = 1; i < trackPx.length; i += 1) {
      realPx = Math.min(realPx, distanceToSegment(centre, trackPx[i - 1], trackPx[i]));
    }
    const colour = ROUNDING_COLOURS[side];
    // A real rounding larger than the minimum is the true track, coloured near the mark.
    if (Number.isFinite(realPx) && realPx > minPx && nearest >= 0) {
      const window = Math.max(realPx * 1.5, minPx * 1.5);
      let start = nearest;
      let end = nearest;
      while (
        start > 0 &&
        Math.hypot(trackPx[start - 1].x - centre.x, trackPx[start - 1].y - centre.y) <= window
      ) {
        start -= 1;
      }
      while (
        end < trackPx.length - 1 &&
        Math.hypot(trackPx[end + 1].x - centre.x, trackPx[end + 1].y - centre.y) <= window
      ) {
        end += 1;
      }
      if (end > start) {
        arcs.push({
          side,
          colour,
          coordinates: track
            .slice(start, end + 1)
            .map((point) => [point.longitude, point.latitude] as [number, number]),
        });
        return;
      }
    }
    // Otherwise draw the symbol: a small arc of the minimum size on the pass side.
    const before = project(previous.longitude, previous.latitude);
    const after = project(next.longitude, next.latitude);
    let travelX = after.x - before.x;
    let travelY = after.y - before.y;
    const length = Math.hypot(travelX, travelY);
    if (length < 1e-6) {
      travelX = centre.x - before.x;
      travelY = centre.y - before.y;
    }
    const travelLength = Math.hypot(travelX, travelY) || 1;
    // Right of travel on the screen: (x, y) with y down gives (-dy, dx).
    const rightX = -travelY / travelLength;
    const rightY = travelX / travelLength;
    const sign = side === "port" ? 1 : -1;
    const passAngle = Math.atan2(sign * rightY, sign * rightX);
    const coordinates: [number, number][] = [];
    for (let step = 0; step <= ARC_STEPS; step += 1) {
      const angle = passAngle + ((-ARC_SPAN_DEG + (2 * ARC_SPAN_DEG * step) / ARC_STEPS) * Math.PI) / 180;
      const point = unproject(centre.x + minPx * Math.cos(angle), centre.y + minPx * Math.sin(angle));
      coordinates.push([point.longitude, point.latitude]);
    }
    arcs.push({ side, colour, coordinates });
  });
  return arcs;
}
