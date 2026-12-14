// The plan's three states on the chart (SCRUM-1107): a leg the boat can sail, a gap it cannot, and
// the estimated legs after one. Each state carries a colour, a dash pattern and a word, so the chart
// reads without colour, on a phone, in sunlight. The lines are drawn by `courseLayers.ts` and the
// key that names them by `PlanStateKey.tsx`, so the picture and its words cannot drift.

import type { PlannedLeg } from "./api";
import type { Position, Waypoint } from "./waypoints";

export type LegState = "planned" | "gap" | "provisional";

/** The three states, in the order the key reads them. */
export const LEG_STATES = ["planned", "gap", "provisional"] as const;

export type LegStateStyle = {
  state: LegState;
  /** The word the key and the leg's chip use. */
  label: string;
  /** The line's colour. The dash and the word carry the meaning when colour cannot. */
  colour: string;
  /** The dash pattern in pixels, or `null` for a solid line. */
  dash: number[] | null;
  width: number;
  /** One line for the key: what the state means. */
  note: string;
};

/**
 * The three states as they are drawn. Planned is solid, a gap is short dashes and the legs after it
 * are long dashes: three line styles a reader can tell apart in the sun and on a phone, where two
 * shades of orange cannot be told apart at all.
 */
export const LEG_STATE_STYLE: Record<LegState, LegStateStyle> = {
  planned: {
    state: "planned",
    label: "Planned",
    colour: "#f4a259",
    dash: null,
    width: 3,
    note: "the boat can sail this leg",
  },
  gap: {
    state: "gap",
    label: "Gap",
    colour: "#d8493f",
    dash: [1.5, 2],
    width: 4,
    note: "land, shallow water or no way through",
  },
  provisional: {
    state: "provisional",
    label: "Estimated",
    colour: "#f4a259",
    dash: [6, 3],
    width: 3,
    note: "after a gap, so these times are a guess",
  },
};

/** The drawing of one leg's state, with `planned` standing in for a plan saved before it. */
export function legStateStyle(state: LegState | undefined): LegStateStyle {
  return LEG_STATE_STYLE[state ?? "planned"];
}

/** One leg as the chart draws it: the state it is in, and the line it covers. */
export type LegPath = {
  index: number;
  state: LegState;
  label: string;
  points: Position[];
};

/**
 * Every leg's line and state: the routed points when the leg has them, and the chord between its
 * two marks when it does not. A leg whose marks are not on the course is left out rather than drawn
 * to nowhere.
 */
export function legPaths(course: readonly Waypoint[], legs: readonly PlannedLeg[]): LegPath[] {
  return legs.map((leg) => {
    const style = legStateStyle(leg.state);
    const routed = (leg.points ?? []).map((point) => ({
      latitude: point.latitude,
      longitude: point.longitude,
    }));
    const from = course[leg.index - 1];
    const to = course[leg.index];
    const chord: Position[] =
      from === undefined || to === undefined
        ? []
        : [
            { latitude: from.latitude, longitude: from.longitude },
            { latitude: to.latitude, longitude: to.longitude },
          ];
    return {
      index: leg.index,
      state: style.state,
      label: style.label,
      points: routed.length >= 2 ? routed : chord,
    };
  });
}

/** A leg's line as the chart's source takes it, with the state and its word on the feature. */
export type LegStateFeature = {
  type: "Feature";
  properties: { state: LegState; label: string; leg: number };
  geometry: { type: "LineString"; coordinates: [number, number][] };
};

/** The legs grouped by state, ready for one source and one layer per state. */
export function legStateFeatures(legs: readonly LegPath[]): Record<LegState, LegStateFeature[]> {
  const grouped: Record<LegState, LegStateFeature[]> = { planned: [], gap: [], provisional: [] };
  for (const leg of legs) {
    if (leg.points.length < 2) {
      continue;
    }
    grouped[leg.state].push({
      type: "Feature",
      properties: { state: leg.state, label: leg.label, leg: leg.index },
      geometry: {
        type: "LineString",
        coordinates: leg.points.map((point) => [point.longitude, point.latitude]),
      },
    });
  }
  return grouped;
}
