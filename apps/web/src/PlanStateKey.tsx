// The chart's key for the plan's three states (SCRUM-1107): a line sample, a word and what the state
// means. It sits with the plan, beside the chart whose lines it names, so a dash a crew sees on the
// water is a word they can read without telling two oranges apart in the sun.

import type { Plan } from "./api";
import { LEG_STATES, LEG_STATE_STYLE } from "./planStates";

export function PlanStateKey({ plan }: { plan: Plan }) {
  // Which states this plan actually holds, so a planned-only plan does not look like it carries a
  // gap it has not got.
  const present = new Set(plan.legs.map((leg) => leg.state ?? "planned"));
  return (
    <section
      className="flex flex-col gap-[0.3rem] rounded-xl border border-hairline bg-panel px-4 py-3 text-[0.75rem]"
      aria-label="The plan's legs on the chart"
      data-testid="plan-state-key"
    >
      <h3 className="m-0 text-[0.8rem] font-bold">The plan's legs on the chart</h3>
      <ul className="m-0 flex list-none flex-col gap-[0.2rem] p-0">
        {LEG_STATES.map((state) => {
          const style = LEG_STATE_STYLE[state];
          return (
            <li
              key={state}
              className="flex flex-wrap items-center gap-[0.4rem]"
              data-testid={`plan-state-${state}`}
              data-present={present.has(state)}
            >
              {/* The dash is the same pattern the chart draws: the sample is the line, in small. */}
              <svg width="26" height="10" aria-hidden="true" className="shrink-0">
                <line
                  x1="1"
                  y1="5"
                  x2="25"
                  y2="5"
                  stroke={style.colour}
                  strokeWidth={Math.min(style.width, 4)}
                  strokeDasharray={style.dash === null ? undefined : style.dash.join(" ")}
                />
              </svg>
              <span className="font-semibold">{style.label}</span>
              <span className="text-muted">{style.note}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
