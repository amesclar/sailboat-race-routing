// The plan's frozen inputs in the Plan Results panel (SCRUM-1262, SCRUM-1351): a one-line header
// under the panel title that names the race, the leg and what the plan was made with, with Show
// inputs at the end. Opened, the block sits under the header and names the boat, the polar table,
// the course, the start, the model, the margin and the conditions source.
//
// The component renders what its builder gives it and nothing else: an opened saved plan reads
// its saved inputs, a fresh plan was captured when it came back (planInputs.ts).

import { useEffect, useRef, useState } from "react";

import { type PlanInputs, planInputsText } from "./planInputs";
import { copyVersionBlock } from "./versionInfo";

export function PlanInputsBlock({
  inputs,
  raceName = null,
  legName = null,
}: {
  inputs: PlanInputs;
  /** The race and the leg the header line names, when the page knows them. */
  raceName?: string | null;
  legName?: string | null;
}) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState<"idle" | "done" | "failed">("idle");
  const copiedTimer = useRef<number | null>(null);
  useEffect(
    () => () => {
      if (copiedTimer.current !== null) {
        window.clearTimeout(copiedTimer.current);
      }
    },
    [],
  );
  // Copies the opened block as plain text, the same words the block shows (SCRUM-1516).
  const copyInputs = () => {
    void copyVersionBlock(planInputsText(inputs)).then((ok) => {
      setCopied(ok ? "done" : "failed");
      if (copiedTimer.current !== null) {
        window.clearTimeout(copiedTimer.current);
      }
      copiedTimer.current = window.setTimeout(() => {
        copiedTimer.current = null;
        setCopied("idle");
      }, 4000);
    });
  };
  const context = [raceName, legName]
    .map((part) => (part ?? "").trim())
    .filter((part) => part !== "")
    .join(", ");
  return (
    <div className="min-w-0" data-testid="plan-inputs">
      <p
        className="m-0 text-[0.8rem] break-words text-muted"
        data-testid="plan-inputs-summary"
      >
        {context === "" ? null : <>{context} — </>}
        <b className="font-semibold text-ink">Planned with</b> {inputs.summary}{" "}
        <button
          type="button"
          className="inline cursor-pointer whitespace-nowrap border-0 bg-transparent p-0 font-[inherit] text-[0.8rem] text-accent"
          aria-expanded={open}
          aria-controls="plan-inputs-list"
          data-testid="plan-inputs-toggle"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? "Hide inputs ▴" : "Show inputs ▸"}
        </button>
      </p>

      {open ? (
        <div
          id="plan-inputs-list"
          className="mt-2 rounded-xl border border-hairline bg-panel p-3"
          data-testid="plan-inputs-list"
        >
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
          {/* The usage sentence now lives under the plan's basis (SCRUM-1480). */}
          <p className="m-0 mt-2 text-[0.75rem] text-muted" data-testid="plan-usage">
            This plan is based on user entered data that has not been validated and should not be
            used for navigation.
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-2 py-[0.3rem] text-[0.75rem] text-muted hover:border-accent hover:text-accent"
              data-testid="plan-inputs-copy"
              onClick={copyInputs}
            >
              Copy plan inputs
            </button>
            {copied === "idle" ? null : (
              <span role="status" aria-live="polite" className="text-[0.75rem] text-muted">
                {copied === "done"
                  ? "Plan inputs copied to clipboard"
                  : "nothing was copied: the clipboard is blocked"}
              </span>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
