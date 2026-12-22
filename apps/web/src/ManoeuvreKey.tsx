// The chart's key for the plan's tacks and gybes (SCRUM-1124): the two marks, and the counts
// beside the schedule they belong to. It sits with the plan, beside the chart whose marks it
// names, so a letter on the water is a word the crew can read.

import type { Plan } from "./api";
import { MANOEUVRE_STYLE, manoeuvreCounts, planManoeuvres } from "./manoeuvres";

const KINDS = ["tack", "gybe"] as const;

export function ManoeuvreKey({ plan }: { plan: Plan }) {
  const marks = planManoeuvres(plan.legs);
  const counts = manoeuvreCounts(marks);
  const present = new Set(marks.map((mark) => mark.kind));
  return (
    <section
      className="flex flex-col gap-[0.3rem] rounded-xl border border-hairline bg-panel px-4 py-3 text-[0.75rem]"
      aria-label="Tacks and gybes on the chart"
      data-testid="manoeuvre-key"
    >
      <h3 className="m-0 text-[0.8rem] font-bold">Tacks and gybes on the track</h3>
      <p className="m-0 tabular-nums" data-testid="manoeuvre-counts">
        Tacks {counts.tacks} · Gybes {counts.gybes}
      </p>
      <ul className="m-0 flex list-none flex-col gap-[0.2rem] p-0">
        {KINDS.map((kind) => {
          const style = MANOEUVRE_STYLE[kind];
          return (
            <li
              key={kind}
              className="flex flex-wrap items-center gap-[0.4rem]"
              data-testid={`manoeuvre-${kind}`}
              data-present={present.has(kind)}
            >
              <span
                aria-hidden="true"
                className={`flex h-[1.1rem] w-[1.1rem] shrink-0 items-center justify-center border border-ink bg-sea text-[0.68rem] leading-none font-bold text-ink ${style.shape}`}
              >
                {style.letter}
              </span>
              <span className="font-semibold">{style.label}</span>
              <span className="text-muted">{style.note}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
