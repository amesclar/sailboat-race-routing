// The footer: the forecast steps, the hour they show and the build a report copies. It takes its
// values and callbacks as props and holds no state of its own (SCRUM-1002).

import { CHART_STEPS } from "./chartConditions";
import { clock, planStartLine } from "./format";
import type { ModelFacts } from "./modelFacts";

export type Copied = "idle" | "done" | "failed";

export function FooterBar({
  shownStep,
  onStep,
  shownAt,
  build,
  copied,
  onCopy,
  modelFacts = null,
  savedPlanStart = null,
}: {
  shownStep: number;
  onStep: (index: number) => void;
  shownAt: string;
  build: string;
  copied: Copied;
  onCopy: () => void;
  /** The weather facts (SCRUM-1496): wind model, last update and retrieved time, left of the
   * version. */
  modelFacts?: ModelFacts | null;
  /** An opened saved plan's start hour; while set, the forecast steps give way to one plain line
   * (SCRUM-1498). */
  savedPlanStart?: string | null;
}) {
  const savedPlan = savedPlanStart !== null;
  return (
    <footer
      className="fixed right-0 bottom-0 left-0 z-[4] flex flex-wrap items-center gap-3 border-t border-hairline bg-chart-fixed px-[0.9rem] py-[0.4rem] print:hidden"
      aria-label="Forecast time"
    >
      {savedPlan ? (
        /* A saved plan holds its own hours, so the live forecast steps and shown-hour line give
           way to its start hour (SCRUM-1498). */
        <p className="m-0 text-[0.75rem] text-muted" data-testid="plan-start-line">
          {planStartLine(savedPlanStart)}
        </p>
      ) : (
        <>
          <div className="flex gap-[0.3rem]" role="group" aria-label="Forecast steps">
            {CHART_STEPS.map((step, index) => (
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.55rem] py-1 font-[inherit] text-[0.78rem] text-ink aria-pressed:border-accent aria-pressed:text-accent"
                key={step.label}
                aria-pressed={index === shownStep}
                data-testid={`time-step-${index}`}
                onClick={() => onStep(index)}
              >
                {step.label}
              </button>
            ))}
          </div>
          {/* The hour, not only the step: a crew reading 10:00 on the chart and 14:00 in the
              readout would otherwise have to work out which one the buttons moved (SCRUM-738). */}
          <p className="m-0 text-[0.75rem] text-muted" data-testid="shown-hour">
            Showing {shownStep === 0 ? "now" : CHART_STEPS[shownStep].label} — {clock(shownAt)} local,
            at the chart's centre.
          </p>
        </>
      )}
      {/* The weather facts (SCRUM-1496): wind model, last update and retrieved time, left of the
          version. They clip from the right at narrow widths, so the version keeps the edge. */}
      {modelFacts === null ? null : (
        <span
          className="ml-auto min-w-0 overflow-hidden text-[0.75rem] whitespace-nowrap text-muted"
          data-testid="model-facts"
        >
          {modelFacts.line}
        </span>
      )}
      {/* The version the crew copies into a report (SCRUM-680). It sits in the footer with the
          other page-wide facts, and says what it copied for the two seconds it is up. */}
      <button
        type="button"
        className={`${modelFacts === null ? "ml-auto " : "ml-0 shrink-0 "}cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.55rem] py-1 font-mono text-[0.75rem] text-muted hover:border-accent hover:text-accent`}
        title="Copy the version and the details a report needs"
        data-testid="copy-version"
        onClick={onCopy}
      >
        {copied === "done"
          ? "version info copied to clipboard"
          : copied === "failed"
            ? "nothing was copied: the clipboard is blocked"
            : `v${build}`}
      </button>
      {/* Announced as well as shown, so a crew that copied the block is told so either way. It
          exists only while the acknowledgement does, so a quiet page carries no live region. */}
      {copied === "done" ? (
        <span role="status" aria-live="polite" className="sr-only" data-testid="copy-version-status">
          version info copied to clipboard
        </span>
      ) : null}
    </footer>
  );
}
