// The plan's frozen inputs in the Schedule drawer (SCRUM-1262): a compact card that names the
// boat, the polar table, the course, the start, the model, the margin, the route flag and the
// conditions source a plan was made with. Closed it is one line; opened it is the labelled list.
//
// The component renders what its builder gives it and nothing else: an opened saved plan reads
// its saved inputs, a fresh plan was captured when it came back (planInputs.ts).

import { useState } from "react";

import type { PlanInputs } from "./planInputs";

export function PlanInputsBlock({ inputs }: { inputs: PlanInputs }) {
  const [open, setOpen] = useState(false);
  return (
    <section
      className="rounded-xl border border-hairline bg-panel p-3"
      aria-label="Plan inputs"
      data-testid="plan-inputs"
    >
      <div className="flex flex-wrap items-center gap-2">
        <p
          className="m-0 min-w-0 flex-1 text-[0.8rem] break-words text-muted"
          data-testid="plan-inputs-summary"
        >
          <b className="font-semibold text-ink">Planned with</b> {inputs.summary}
        </p>
        <button
          type="button"
          className="shrink-0 cursor-pointer whitespace-nowrap rounded-[0.4rem] border border-accent bg-transparent px-[0.7rem] py-[0.3rem] font-[inherit] text-[0.8rem] text-accent"
          aria-expanded={open}
          aria-controls="plan-inputs-list"
          data-testid="plan-inputs-toggle"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? "Hide inputs ▴" : "Show inputs ▸"}
        </button>
      </div>

      {open ? (
        <div id="plan-inputs-list" className="mt-3" data-testid="plan-inputs-list">
          <h3 className="m-0 mb-2 text-[0.85rem] font-semibold">{inputs.heading}</h3>
          <dl className="m-0 grid grid-cols-[minmax(6.5rem,auto)_1fr] gap-x-3 gap-y-1 text-[0.8rem] max-sm:grid-cols-1">
            {inputs.rows.map((row) => (
              <div key={row.label} className="contents">
                <dt className="m-0 text-muted">{row.label}</dt>
                <dd className="m-0 min-w-0 break-words">
                  {row.value}
                  {row.detail === undefined ? null : (
                    <span className="block text-[0.75rem] text-muted">{row.detail}</span>
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      ) : null}
    </section>
  );
}
