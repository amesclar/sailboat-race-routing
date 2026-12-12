// The plan's own clock (SCRUM-843). The schedule says where the boat is at each leg's start and what
// it was sailing in; a time cursor asks the same facts of any minute in between, so the boat can walk
// the drawn track without a request and without inventing weather the plan did not sample.
//
// Two rules keep the readings honest. A leg's numbers hold from the minute it starts to the minute it
// ends — they are the numbers the schedule prints for that leg, so a readout and a row cannot
// disagree. And the boat's position is the plan's own `distance_nm` walked along the drawn course,
// clamped at the marks, rather than a straight chord between them.
//
// Waves are the exception the plan itself makes: it samples wind and current per leg and never uses
// the wave field. The conditions fetch keeps that series in the page, so the cursor interpolates it
// for the minute on the clock and labels it reference-only.

import type { ConditionsReport, Plan, PlannedLeg } from "./api";
import { type Position, type Waypoint, distanceNm } from "./waypoints";

/** One leg as the cursor reads it: its numbers, its place on the track and its minutes. */
export type Reading = {
  /** The plan's own leg index, as the schedule numbers it. */
  index: number;
  fromWaypoint: string;
  toWaypoint: string;
  fromMark: string;
  toMark: string;
  /** Seconds from the plan's start to this leg's start and to its end. */
  from: number;
  to: number;
  /** Nautical miles along the drawn track where this leg begins. */
  sailedNm: number;
  distanceNm: number;
  latitude: number;
  longitude: number;
  headingDeg: number;
  sail: string;
  windFromDeg: number;
  windKnots: number;
  currentSetDeg: number;
  currentDriftKnots: number;
  groundSpeedKnots: number;
};

/** The boat at one minute: where it is on the drawn track, which way it points and what it carries. */
export type Boat = {
  seconds: number;
  latitude: number;
  longitude: number;
  headingDeg: number;
  reading: Reading;
};

export type TrackPoint = { latitude: number; longitude: number; headingDeg: number };

/** The bearing the track runs between two marks, in degrees true. */
function bearingBetween(from: Position, to: Position): number {
  const lat1 = (from.latitude * Math.PI) / 180;
  const lat2 = (to.latitude * Math.PI) / 180;
  const dLon = ((to.longitude - from.longitude) * Math.PI) / 180;
  const east = Math.sin(dLon) * Math.cos(lat2);
  const north =
    Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
  return ((Math.atan2(east, north) * 180) / Math.PI + 360) % 360;
}

/**
 * The line the chart draws and the boat walks (SCRUM-921).
 *
 * A routed plan carries the line the router solved, leg by leg; joined in order it is the track the
 * crew will sail, so the chart and the boat follow the water rather than a chord between marks. A
 * plan that walked the marks carries no points, and the track is the marks themselves.
 */
export function trackOf(course: readonly Waypoint[], legs: readonly PlannedLeg[]): Position[] {
  const routed = legs.flatMap((leg) => leg.points ?? []);
  if (routed.length > 1) {
    return routed.map(({ latitude, longitude }) => ({ latitude, longitude }));
  }
  return course.map(({ latitude, longitude }) => ({ latitude, longitude }));
}

/**
 * The point `nm` along the drawn track, with the direction the track runs there.
 *
 * A distance past the last point sits on it: a routed plan's legs are measured along the route it
 * solved, and clamping keeps the boat on the line rather than inventing water beyond the finish.
 */
export function trackPoint(track: readonly Position[], nm: number): TrackPoint | null {
  if (track.length === 0) {
    return null;
  }
  const first = track[0];
  if (track.length === 1) {
    return { latitude: first.latitude, longitude: first.longitude, headingDeg: 0 };
  }
  const last = track[track.length - 1];
  const headingDeg = bearingBetween(track[track.length - 2], last);
  let remaining = Math.max(nm, 0);
  for (let index = 1; index < track.length; index += 1) {
    const from = track[index - 1];
    const to = track[index];
    const leg = distanceNm(from, to);
    if (leg === 0) {
      continue;
    }
    if (remaining <= leg) {
      const share = remaining / leg;
      return {
        latitude: from.latitude + (to.latitude - from.latitude) * share,
        longitude: from.longitude + (to.longitude - from.longitude) * share,
        headingDeg: bearingBetween(from, to),
      };
    }
    remaining -= leg;
  }
  return { latitude: last.latitude, longitude: last.longitude, headingDeg };
}

/** Seconds from the plan's start to a timestamp, 0 when the timestamp cannot be read. */
function secondsBetween(start: number, at: string): number {
  const parsed = Date.parse(at);
  return Number.isNaN(parsed) ? 0 : (parsed - start) / 1000;
}

/**
 * One reading per planned leg, in schedule order, with the minutes it holds for and where it starts.
 *
 * Nothing is interpolated between legs: the plan sampled wind and current once per leg, and a readout
 * that drifted from the schedule's own number would be a second, unsynchronised answer.
 */
export function timelineOf(plan: Plan, course: readonly Waypoint[]): Reading[] {
  const firstLeg = plan.legs[0];
  const track = trackOf(course, plan.legs);
  if (!firstLeg || track.length === 0) {
    return [];
  }
  const start = Date.parse(firstLeg.started_at);
  const readings: Reading[] = [];
  let sailed = 0;
  let previous = 0;
  for (const leg of plan.legs) {
    const point = trackPoint(track, sailed);
    if (point === null) {
      break;
    }
    const from = Math.max(previous, secondsBetween(start, leg.started_at));
    const to = Math.max(from, secondsBetween(start, leg.arrived_at));
    readings.push({
      index: leg.index,
      fromWaypoint: leg.from_waypoint,
      toWaypoint: leg.to_waypoint,
      fromMark: leg.from_mark,
      toMark: leg.to_mark,
      from,
      to,
      sailedNm: sailed,
      distanceNm: Math.max(leg.distance_nm, 0),
      latitude: point.latitude,
      longitude: point.longitude,
      headingDeg: point.headingDeg,
      sail: leg.sail,
      windFromDeg: leg.wind_from_deg,
      windKnots: leg.tws_knots,
      currentSetDeg: leg.current_set_deg,
      currentDriftKnots: leg.current_drift_knots,
      groundSpeedKnots: leg.ground_speed_knots,
    });
    previous = to;
    sailed += Math.max(leg.distance_nm, 0);
  }
  return readings;
}

/**
 * The leg in force at a second of the plan. A leg's end is the next leg's start, and the mark there is
 * where the next one is sailed from, so the boundary belongs to the leg that begins.
 */
export function readingAt(readings: readonly Reading[], seconds: number): Reading | null {
  if (readings.length === 0) {
    return null;
  }
  for (const reading of readings) {
    if (seconds < reading.to) {
      return reading;
    }
  }
  return readings[readings.length - 1];
}

/** The boat at a second: its place along the drawn track, its heading, and the leg it is on. */
export function boatAt(
  track: readonly Position[],
  readings: readonly Reading[],
  seconds: number,
): Boat | null {
  const reading = readingAt(readings, seconds);
  if (reading === null) {
    return null;
  }
  const span = reading.to - reading.from;
  const share = span > 0 ? Math.min(Math.max((seconds - reading.from) / span, 0), 1) : 0;
  const point = trackPoint(track, reading.sailedNm + share * reading.distanceNm);
  if (point === null) {
    return null;
  }
  return { seconds, ...point, reading };
}

/** The last few sampled readings behind the boat, so their line reads as a trend along the leg. */
export function ribbonAt(
  readings: readonly Reading[],
  seconds: number,
  count = 5,
): Position[] {
  const behind = readings.filter((reading) => reading.from <= seconds);
  return behind
    .slice(-Math.max(count, 1))
    .map(({ latitude, longitude }) => ({ latitude, longitude }));
}

/** The wall clock the cursor names: the plan's start plus the seconds sailed. */
export function instantOf(plan: Plan, seconds: number): string | null {
  const firstLeg = plan.legs[0];
  if (!firstLeg) {
    return null;
  }
  const start = Date.parse(firstLeg.started_at);
  return Number.isNaN(start) ? null : new Date(start + seconds * 1000).toISOString();
}

/**
 * The wave height at a minute, walked between the fetched series' own samples.
 *
 * The plan does not use waves, so this is the one reading the cursor has to interpolate: at each end
 * of the window it holds the nearest sample rather than extrapolating past the data.
 */
export function waveHeightAt(
  report: ConditionsReport | null,
  instant: string | null,
): number | null {
  const samples = report?.waves?.samples ?? [];
  if (instant === null || samples.length === 0) {
    return null;
  }
  const at = Date.parse(instant);
  const times = samples.map((sample) => Date.parse(sample.at));
  if (Number.isNaN(at)) {
    return null;
  }
  if (at <= times[0]) {
    return samples[0].height_m;
  }
  for (let index = 1; index < samples.length; index += 1) {
    if (at <= times[index]) {
      const span = times[index] - times[index - 1];
      const share = span === 0 ? 0 : (at - times[index - 1]) / span;
      return samples[index - 1].height_m + (samples[index].height_m - samples[index - 1].height_m) * share;
    }
  }
  return samples[samples.length - 1].height_m;
}
