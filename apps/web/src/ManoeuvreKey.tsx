// The chart's key for the plan's waypoints and sail changes (SCRUM-1124, SCRUM-1423): the circle,
// the star and the lock, with the counts beside the schedule they belong to. Tack and gybe use the
// waypoint circle, as the chart does; neither has a letter badge of its own.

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

export function ManoeuvreKey({ plan }: { plan: Plan }) {
  const marks = planManoeuvres(plan.legs);
  const counts = manoeuvreCounts(marks);
  return (
    <section
      className="flex flex-col gap-[0.3rem] rounded-xl border border-hairline bg-panel px-4 py-3 text-[0.75rem]"
      aria-label="Waypoints and sail changes on the chart"
      data-testid="manoeuvre-key"
    >
      <h3 className="m-0 text-[0.8rem] font-bold">Waypoints and sail changes on the chart</h3>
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
  );
}
