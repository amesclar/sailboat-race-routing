// One expandable legend for everything the chart draws (SCRUM-1480): marks, waypoints and sail
// changes, the track in its planned, gap and estimated states, and the weather glyphs. It opens
// from the Plan Results panel and stays closed until asked for.

import type { Plan } from "./api";
import { LOCK_BADGE_CLASS, SAIL_STAR_CLASS, WAYPOINT_CIRCLE_CLASS } from "./markStyle";
import { WAYPOINT_KEY } from "./markSymbol";
import { manoeuvreCounts, planManoeuvres } from "./manoeuvres";

function WaypointGlyph({ id, lock = false }: { id: string; lock?: boolean }) {
  return (
    <span className="relative inline-flex shrink-0 items-center justify-center">
      <span aria-hidden="true" className={WAYPOINT_CIRCLE_CLASS}>
        {id}
      </span>
      {lock ? (
        <span aria-hidden="true" className={LOCK_BADGE_CLASS} data-lock-badge="true">
          🔒
        </span>
      ) : null}
    </span>
  );
}

function SailChangeGlyph({ id }: { id: string }) {
  return (
    <span aria-hidden="true" className={SAIL_STAR_CLASS}>
      <span className="text-[0.85rem] leading-none text-accent">★</span>
      {id}
    </span>
  );
}

export function MapLegend({
  plan,
  weatherSource = null,
}: {
  plan: Plan;
  /** Where the plan's weather came from, named under the weather glyphs, when known. */
  weatherSource?: string | null;
}) {
  const counts = manoeuvreCounts(planManoeuvres(plan.legs));
  return (
    <details
      className="rounded-xl border border-hairline bg-panel px-4 py-2 text-[0.75rem] print:hidden"
      data-testid="map-legend"
    >
      <summary className="cursor-pointer text-[0.8rem] font-bold select-none">Legend</summary>
      <div className="mt-2 flex flex-col gap-[0.45rem]">
        <section aria-label="Marks">
          <h3 className="m-0 text-[0.78rem] font-bold">Marks</h3>
          <p className="m-0 text-muted">
            <span aria-hidden="true" className={WAYPOINT_CIRCLE_CLASS}>
              M01
            </span>{" "}
            Marks read M01..Mnn in course order; the finish is a mark.
          </p>
        </section>
        <section aria-label="Waypoints and sail changes">
          <h3 className="m-0 text-[0.78rem] font-bold">Waypoints and sail changes</h3>
          <p className="m-0 tabular-nums" data-testid="manoeuvre-counts">
            Tacks {counts.tacks} · Gybes {counts.gybes}
          </p>
          <ul className="m-0 flex list-none flex-col gap-[0.2rem] p-0">
            {WAYPOINT_KEY.map((entry) => (
              <li
                key={entry.kind}
                className="flex flex-wrap items-center gap-[0.4rem]"
                data-testid={`waypoint-key-${entry.kind}`}
              >
                {entry.kind === "waypoint" ? (
                  <WaypointGlyph id="id" />
                ) : entry.kind === "sail_change" ? (
                  <SailChangeGlyph id="sc1" />
                ) : (
                  <WaypointGlyph id="id" lock />
                )}
                <span className="font-semibold">{entry.label}</span>
                <span className="text-muted">{entry.note}</span>
              </li>
            ))}
          </ul>
        </section>
        <section aria-label="Track">
          <h3 className="m-0 text-[0.78rem] font-bold">Track</h3>
          <ul className="m-0 flex list-none flex-col gap-[0.2rem] p-0">
            <li>
              <span className="font-semibold">Planned</span>{" "}
              <span className="text-muted">
                — solid line point to point; a routed track runs through each tack and gybe.
              </span>
            </li>
            <li>
              <span className="font-semibold">Gap</span>{" "}
              <span className="text-muted">— broken track; the water refused that leg.</span>
            </li>
            <li>
              <span className="font-semibold">Estimated</span>{" "}
              <span className="text-muted">— dashed track after a gap; its time is an estimate.</span>
            </li>
          </ul>
        </section>
        <section aria-label="Weather glyphs">
          <h3 className="m-0 text-[0.78rem] font-bold">Weather glyphs</h3>
          <ul className="m-0 flex list-none flex-col gap-[0.2rem] p-0">
            <li>
              <span className="font-semibold">Wind barb</span>{" "}
              <span className="text-muted">— wind speed and direction, coloured by speed.</span>
            </li>
            <li>
              <span className="font-semibold">Current chevron</span>{" "}
              <span className="text-muted">— current set and drift.</span>
            </li>
            <li>
              <span className="font-semibold">Wave arrow</span>{" "}
              <span className="text-muted">— wave height and direction.</span>
            </li>
          </ul>
          {weatherSource === null ? null : (
            <p className="m-0 text-[0.7rem] text-muted">Wind and current: {weatherSource}.</p>
          )}
        </section>
      </div>
    </details>
  );
}
