// The notice a crew sees when the recorded depth does not cover their course (SCRUM-880, SCRUM-917).
//
// It is shown in the planning modal, beside the course it is about, and only when there is
// something to say: a covered course gets no box. Its button records that water on the server, then
// follows the job's stage, because a crew should know whether to wait. When the job is done the
// notice is replaced by one sentence naming the source and the day.

import { useEffect, useRef, useState } from "react";

import { postJson, request } from "./api";
import { missingDataLine } from "./missingData";
import {
  type DepthPoint,
  type DepthRecording,
  type DepthReport,
  boundsText,
  boxNames,
  courseBounds,
  depthCoverage,
  stageText,
} from "./depth";

const BUTTON =
  "cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.7rem] py-[0.25rem] font-[inherit] text-[0.75rem] text-accent";

// What the page promises before the job starts (SCRUM-952): the missing-data sentence with the
// measured wait, then the one thing a crew wants to know — that leaving the page is safe. A job
// that runs longer names its stage instead of counting down, so the promise is never kept by a
// clock the service cannot see.
const CLOSE_LINE = "You can close this page; the recording continues.";

export function DepthNotice({
  report,
  points,
  courseName,
  onRecorded,
}: {
  /** What the API said about the recorded water, or `null` before it answered. */
  report: DepthReport | null;
  /** The marks on screen: the course the notice is about. */
  points: readonly DepthPoint[];
  /** The race's name, which the recorded box is named after. */
  courseName: string;
  /** Asked once when a recording is done, so the page reads the grid again. */
  onRecorded?: () => void;
}) {
  const [job, setJob] = useState<DepthRecording | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const told = useRef(false);
  const coverage = depthCoverage(report, points);
  const bounds = courseBounds(points);

  // The status line follows the job until it is done or failed. One request a second is the same
  // order as the press itself, and it stops as soon as there is nothing left to ask.
  useEffect(() => {
    if (job === null || job.state === "done" || job.state === "failed") {
      return;
    }
    const timer = setTimeout(() => {
      request<DepthRecording>(`/api/v1/depth/recordings/${job.id}`).then(setJob, (reason: Error) =>
        setProblem(reason.message),
      );
    }, 1000);
    return () => clearTimeout(timer);
  }, [job]);

  // The page re-reads the grid once, so the notice can go and a later plan tests the new box.
  useEffect(() => {
    if (job?.state === "done" && !told.current) {
      told.current = true;
      onRecorded?.();
    }
  }, [job, onRecorded]);

  if (job?.state === "done") {
    return (
      <section
        className="flex flex-col gap-1 rounded-xl border border-hairline bg-panel px-4 py-3 text-[0.8rem]"
        role="status"
        aria-label="Water depth"
        data-testid="depth-recorded"
      >
        <p className="m-0 font-bold text-good" data-testid="depth-headline">
          Water depth is now checked for this course (NOAA ENC DEPARE, {job.day ?? "today"}).
        </p>
        <p className="m-0 max-w-[70ch] text-muted">
          The recording lasts until this deployment is replaced. A recording that must outlive it is
          committed and rebuilt into the grid.
        </p>
      </section>
    );
  }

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

  const record = () => {
    if (bounds === null) {
      return;
    }
    setStarting(true);
    setProblem(null);
    postJson<DepthRecording>("/api/v1/depth/recordings", {
      ...bounds,
      name: courseName,
    }).then((started) => {
      setJob(started);
      setStarting(false);
    }, (reason: Error) => {
      setProblem(reason.message);
      setStarting(false);
    });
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
          <p className="m-0 max-w-[70ch] text-muted" data-testid="depth-missing">
            {missingDataLine("depth")}
          </p>

      {coverage === "unavailable" ? null : (
        <div className="flex flex-col gap-1">
          {bounds === null ? null : (
            <p className="m-0 text-[0.75rem] text-muted" data-testid="depth-bounds">
              {boundsText(bounds)}
            </p>
          )}
          <p className="m-0 text-[0.75rem] text-muted" data-testid="depth-time">
            {CLOSE_LINE}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className={BUTTON}
              onClick={record}
              disabled={starting || (job !== null && job.state !== "failed")}
              data-testid="depth-record"
            >
              Record water depth for this course
            </button>
          </div>
        </div>
      )}

      {job !== null && job.state !== "failed" ? (
        <p className="m-0 text-muted" role="status" data-testid="depth-stage">
          Recording: {stageText(job.state)}.
        </p>
      ) : null}

      {problem !== null ? (
        <p className="m-0 text-warn-ink" role="status" data-testid="depth-failure">
          {problem}
        </p>
      ) : null}

      {job?.state === "failed" ? (
        <p className="m-0 text-warn-ink" role="status" data-testid="depth-failure">
          {job.reason ?? "The recording stopped without a reason the server named."}
        </p>
      ) : null}
    </section>
  );
}
