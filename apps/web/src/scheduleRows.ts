// The schedule rows, one per point (SCRUM-1490): each leg's start point, the waypoints the track
// passes inside the leg (tack, gybe, user waypoint), a row for each sail change in its place, and
// the finish point. The plan holds one weather reading at each leg start, so the columns show the
// plan's own value where it has one and a dash where it has none — nothing is interpolated for a
// point the plan did not read.

import type { LegSailChange, Plan, PlannedLeg } from "./api";
import { planWaypoints, type PlanWaypoint } from "./waypoints";

/** The column heading for the tack: it is the tack of the leg from this point to the next point. */
export const TACK_HEADING = "Tack (to next point)";

/** One row of the schedule table. */
export type ScheduleRow = {
  /** Stable React key and test id. */
  key: string;
  /** The point id: a waypoint id, a mark id, or `sc1`, `sc2` for the sail changes. */
  point: string;
  /** The line under the point id: the mark and its name, the waypoint kind, or the sail change. */
  detail: string;
  /** The leg this row belongs to, as `PlannedLeg.index`. */
  legIndex: number;
  /** True on the row where the leg starts: it carries that leg's facts and warnings. */
  legStart: boolean;
  sail: string | null;
  tws: number | null;
  twa: number | null;
  sog: number | null;
  sow: number | null;
  current: { set_deg: number; drift_knots: number } | null;
  eta: string | null;
  /** The leg facts, on the leg-start row only. */
  state: PlannedLeg["state"] | null;
  tack: { bearing_deg: number; wind_from_deg: number } | null;
  nm: number | null;
  legSeconds: number | null;
  /** A sail change row keeps its change so the page can read the sail it changes to. */
  change: { leg: PlannedLeg; change: LegSailChange } | null;
};

const WAYPOINT_DETAIL: Record<string, string> = {
  start: "Start",
  tack: "Tack",
  gybe: "Gybe",
  user: "Waypoint",
  sail_change: "Sail change",
};

/** `M01`, `M02`… for the marks in the order they appear on the course. */
export function markLabels(plan: Plan): Map<string, string> {
  const names: string[] = [];
  const add = (name: string) => {
    if (name !== "" && !names.includes(name)) {
      names.push(name);
    }
  };
  for (const leg of plan.legs) {
    add(leg.from_mark);
    add(leg.to_mark);
  }
  const width = Math.max(2, String(Math.max(names.length, 1)).length);
  return new Map(names.map((name, index) => [name, `M${String(index + 1).padStart(width, "0")}`]));
}

function momentOf(iso: string): number | null {
  const value = Date.parse(iso);
  return Number.isNaN(value) ? null : value;
}

function legStartMoment(leg: PlannedLeg): number {
  return momentOf(leg.started_at) ?? 0;
}

/** The moment a tack or gybe waypoint is reached: its manoeuvre's arrival, matched by position. */
function waypointMoment(leg: PlannedLeg, waypoint: PlanWaypoint): number | null {
  if (waypoint.kind !== "tack" && waypoint.kind !== "gybe") {
    return null;
  }
  let best: number | null = null;
  let bestDistance = Infinity;
  for (const manoeuvre of leg.manoeuvres ?? []) {
    if (manoeuvre.kind !== waypoint.kind) {
      continue;
    }
    const distance = Math.hypot(
      manoeuvre.latitude - waypoint.latitude,
      manoeuvre.longitude - waypoint.longitude,
    );
    if (distance < bestDistance && distance < 1e-4) {
      bestDistance = distance;
      best = momentOf(manoeuvre.arrived_at);
    }
  }
  return best;
}

type Item =
  | { type: "waypoint"; waypoint: PlanWaypoint; moment: number | null; order: number }
  | { type: "change"; change: LegSailChange; moment: number };

function legItems(leg: PlannedLeg, waypoints: readonly PlanWaypoint[]): Item[] {
  const from = waypoints.find((waypoint) => waypoint.id === leg.from_waypoint);
  const to = waypoints.find((waypoint) => waypoint.id === leg.to_waypoint);
  const inside =
    from !== undefined && to !== undefined
      ? waypoints.filter(
          (waypoint) =>
            waypoint.order > from.order &&
            waypoint.order < to.order &&
            waypoint.kind !== "sail_change",
        )
      : [];
  const items: Item[] = inside.map((waypoint) => ({
    type: "waypoint",
    waypoint,
    moment: waypointMoment(leg, waypoint),
    order: waypoint.order,
  }));
  const start = legStartMoment(leg);
  for (const change of leg.sail_changes ?? []) {
    items.push({ type: "change", change, moment: start + change.from_seconds * 1000 });
  }
  // A row with a stored moment sorts by it; a waypoint the plan stored no moment for follows the
  // timed events in track order, so a row never jumps ahead of the point before it.
  items.sort((left, right) => {
    if (left.moment !== null && right.moment !== null) {
      return left.moment - right.moment;
    }
    if (left.moment !== null || right.moment !== null) {
      return left.moment !== null ? -1 : 1;
    }
    const leftOrder = left.type === "waypoint" ? left.order : Number.MAX_SAFE_INTEGER;
    const rightOrder = right.type === "waypoint" ? right.order : Number.MAX_SAFE_INTEGER;
    return leftOrder - rightOrder;
  });
  return items;
}

/**
 * The sail in force at a moment inside a leg: the last change before it, or the leg's own sail.
 * A waypoint with no stored moment sits after the leg's timed events, so it carries the sail the
 * leg ends with.
 */
function sailAt(leg: PlannedLeg, moment: number | null): string {
  let sail = leg.sail;
  const start = legStartMoment(leg);
  for (const change of leg.sail_changes ?? []) {
    if (moment === null || start + change.from_seconds * 1000 <= moment) {
      sail = change.sail;
    }
  }
  return sail;
}

/** Build the schedule's point rows for a plan, in course order. */
export function scheduleRows(plan: Plan): ScheduleRow[] {
  const waypoints = planWaypoints(plan);
  const marks = markLabels(plan);
  const rows: ScheduleRow[] = [];
  let changeNumber = 0;
  const markText = (name: string) => {
    const id = marks.get(name);
    return id === undefined ? name : `${id} · ${name}`;
  };
  for (const leg of plan.legs) {
    const startSeconds =
      momentOf(leg.arrived_at) !== null && momentOf(leg.started_at) !== null
        ? (Date.parse(leg.arrived_at) - Date.parse(leg.started_at)) / 1000
        : null;
    rows.push({
      key: `leg-${leg.index}-start`,
      point: leg.from_waypoint,
      detail: markText(leg.from_mark),
      legIndex: leg.index,
      legStart: true,
      sail: leg.sail,
      tws: leg.tws_knots,
      twa: leg.twa_deg,
      sog: leg.ground_speed_knots,
      sow: leg.boat_speed_knots,
      current: { set_deg: leg.current_set_deg, drift_knots: leg.current_drift_knots },
      eta: leg.started_at,
      state: leg.state ?? "planned",
      tack: { bearing_deg: leg.bearing_deg, wind_from_deg: leg.wind_from_deg },
      nm: leg.distance_nm,
      legSeconds: startSeconds,
      change: null,
    });
    for (const item of legItems(leg, waypoints)) {
      if (item.type === "change") {
        changeNumber += 1;
        rows.push({
          key: `leg-${leg.index}-change-${changeNumber}`,
          point: `sc${changeNumber}`,
          detail: `Sail change to ${item.change.sail}`,
          legIndex: leg.index,
          legStart: false,
          sail: item.change.sail,
          tws: null,
          twa: null,
          sog: null,
          sow: null,
          current: null,
          eta: new Date(item.moment).toISOString(),
          state: null,
          tack: null,
          nm: null,
          legSeconds: null,
          change: { leg, change: item.change },
        });
        continue;
      }
      const kind = item.waypoint.kind;
      rows.push({
        key: `leg-${leg.index}-wp-${item.waypoint.id}`,
        point: item.waypoint.id,
        detail: WAYPOINT_DETAIL[kind] ?? kind,
        legIndex: leg.index,
        legStart: false,
        sail: sailAt(leg, item.moment),
        tws: null,
        twa: null,
        sog: null,
        sow: null,
        current: null,
        eta: item.moment === null ? null : new Date(item.moment).toISOString(),
        state: null,
        tack: null,
        nm: null,
        legSeconds: null,
        change: null,
      });
    }
  }
  const last = plan.legs[plan.legs.length - 1];
  if (last !== undefined) {
    const lastChanges = [...(last.sail_changes ?? [])].sort(
      (left, right) => left.from_seconds - right.from_seconds,
    );
    const arrivalSail = lastChanges[lastChanges.length - 1]?.sail ?? last.sail;
    rows.push({
      key: `leg-${last.index}-finish`,
      point: last.to_waypoint,
      detail: markText(last.to_mark),
      legIndex: last.index,
      legStart: false,
      sail: arrivalSail,
      tws: last.end_tws_knots ?? null,
      twa: null,
      sog: null,
      sow: null,
      current: null,
      eta: last.arrived_at,
      state: null,
      tack: null,
      nm: null,
      legSeconds: null,
      change: null,
    });
  }
  return rows;
}
