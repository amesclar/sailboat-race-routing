// The notice a crew sees when the recorded depth does not cover their course (SCRUM-880).
//
// It is shown in the planning modal, beside the course it is about, and only when there is
// something to say: a covered course gets no box. The button opens the steps to have a recording
// made, with the request itself ready to copy, because "no data" without a way to get data is a
// dead end.

import { useState } from "react";

import { type DepthPoint, type DepthReport, boxNames, depthCoverage, depthRequestText } from "./depth";

const BUTTON =
  "cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.7rem] py-[0.25rem] font-[inherit] text-[0.75rem] text-accent";

export function DepthNotice({
  report,
  points,
  courseName,
}: {
  /** What the API said about the recorded water, or `null` before it answered. */
  report: DepthReport | null;
  /** The marks on screen: the course the notice is about. */
  points: readonly DepthPoint[];
  /** The race's name, which the copied request names. */
  courseName: string;
}) {
  const [steps, setSteps] = useState(false);
  const [copied, setCopied] = useState(false);
  const coverage = depthCoverage(report, points);

  if (coverage === null || coverage === "checked" || report === null) {
    return null;
  }

  const headline =
    coverage === "unavailable"
      ? "Water depth is not checked: the recorded depth could not be read."
      : coverage === "partial"
        ? "Water depth is checked for part of this course only."
        : "Water depth is not checked for this course.";
  const detail =
    coverage === "unavailable"
      ? "No recorded depth grid was found, so a plan cannot test the boat's draft against the water."
      : `The recorded depth covers ${boxNames(report)} only.`;

  const copy = () => {
    const request = depthRequestText(courseName, points);
    if (typeof navigator === "undefined" || navigator.clipboard === undefined) {
      return;
    }
    void navigator.clipboard.writeText(request).then(
      () => setCopied(true),
      () => setCopied(false),
    );
  };

  return (
    <section
      className="flex flex-col gap-2 rounded-xl border border-warn-edge bg-warn-bg px-4 py-3 text-[0.8rem]"
      role="note"
      aria-label="Water depth"
      data-testid="depth-notice"
    >
      <p className="m-0 font-bold text-warn-ink" data-testid="depth-headline">
        {headline}
      </p>
      <p className="m-0 max-w-[70ch] text-muted">{detail}</p>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className={BUTTON}
          aria-expanded={steps}
          onClick={() => setSteps((open) => !open)}
          data-testid="depth-help"
        >
          How to get a recording
        </button>
      </div>

      {steps ? (
        <div className="flex flex-col gap-2" data-testid="depth-steps">
          <ol className="m-0 flex list-decimal flex-col gap-1 pl-5 text-muted">
            <li>Send the request below, with the race and the water it is sailed on.</li>
            <li>
              The maintainer records the NOAA ENC depth areas for that water and rebuilds the grid
              with <code>scripts/build-depth-mask.py</code>.
            </li>
            <li>
              Until the water is recorded, the plan says depth was not checked, and this notice
              stays.
            </li>
          </ol>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" className={BUTTON} onClick={copy} data-testid="depth-copy">
              Copy the request
            </button>
            {copied ? (
              <span className="text-good" role="status" data-testid="depth-copied">
                Request copied.
              </span>
            ) : null}
          </div>
        </div>
      ) : null}
    </section>
  );
}
