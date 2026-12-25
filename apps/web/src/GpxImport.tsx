// The control that puts an organiser's course on screen: choose a file, and read what was taken
// from it (SCRUM-736).
//
// The file is parsed in the page by `parseCourseGpx`, to the rules in `docs/gpx-import.md`, and it
// never leaves the browser. A refused file changes nothing: the course is replaced only by one read
// whole, so the crew's marks are never half-gone. Importing replaces the marks on the chart; when
// some are drawn the page asks once before it does (SCRUM-892, note 6).

import { type ChangeEvent, useState } from "react";

import { describe } from "./api";
import sampleGpx from "./fixtures/gpx/sample-gpx-course.gpx?raw";
import { MAX_GPX_BYTES, parseCourseGpx } from "./gpx";
import type { Waypoint } from "./waypoints";

/** The sample file's own name, so a download lands with the fixture's name (SCRUM-1201). */
const SAMPLE_GPX_FILE = "sample-gpx-course.gpx";

/**
 * The sample course, offered beside the import control (SCRUM-1201).
 *
 * It is the fixture itself, read as text and handed to the browser as a blob, so there is one copy
 * and no server route. A press only downloads the file: it stores no course on the leg.
 */
export function SampleGpxDownload() {
  const [href] = useState(() =>
    URL.createObjectURL(new Blob([sampleGpx], { type: "application/gpx+xml" })),
  );
  return (
    <a
      className="text-accent"
      href={href}
      download={SAMPLE_GPX_FILE}
      data-testid="download-gpx-sample"
    >
      Download sample GPX
    </a>
  );
}

export function GpxImport({
  onImport,
  disabled = false,
}: {
  /**
   * Handed the marks in file order and the file's name, which the page keeps as the stored course's
   * provenance. The page decides what happens to the marks already on the chart.
   */
  onImport: (waypoints: Waypoint[], fileName: string) => void;
  disabled?: boolean;
}) {
  const [read, setRead] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  const choose = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    // Clearing the input is what lets the same file be chosen again after a refusal.
    event.target.value = "";
    if (!file) {
      return;
    }
    if (file.size > MAX_GPX_BYTES) {
      setRead(null);
      setFailure(
        `a GPX import carries at most ${MAX_GPX_BYTES / 1024 / 1024} MB and this file is ` +
          `${(file.size / 1024 / 1024).toFixed(1)} MB`,
      );
      return;
    }
    try {
      const course = parseCourseGpx(await file.text());
      onImport(course.waypoints, file.name);
      setFailure(null);
      setRead(
        [course.summary, ...course.warnings.map((warning) => `${warning}.`)].join(" "),
      );
    } catch (error) {
      setRead(null);
      setFailure(describe(error));
    }
  };

  return (
    <div className="flex min-w-0 flex-wrap items-center gap-3">
      <label className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent has-[:disabled]:cursor-default has-[:disabled]:opacity-50">
        Import a GPX course
        <input
          type="file"
          accept=".gpx,application/gpx+xml,text/xml"
          className="sr-only"
          disabled={disabled}
          onChange={choose}
        />
      </label>
      {read === null ? null : (
        <p role="status" className="m-0 max-w-[60ch] text-sm text-muted">
          {read}
        </p>
      )}
      {failure === null ? null : (
        <p
          role="alert"
          className="m-0 max-w-[60ch] rounded-[0.35rem] border border-alert-edge bg-alert-bg px-[0.5rem] py-[0.3rem] text-sm text-alert-ink"
        >
          {failure}
        </p>
      )}
    </div>
  );
}
