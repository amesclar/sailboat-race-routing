// The control that puts an organiser's course on screen: choose a file, say whether it replaces the
// marks or joins them, and read what was taken from it (SCRUM-736).
//
// The file is parsed in the page by `parseCourseGpx`, to the rules in `docs/gpx-import.md`, and it
// never leaves the browser. A refused file changes nothing: the course is replaced only by one read
// whole, so the crew's marks are never half-gone.

import { type ChangeEvent, useState } from "react";

import { describe } from "./api";
import { MAX_GPX_BYTES, parseCourseGpx } from "./gpx";
import type { Waypoint } from "./waypoints";

export type ImportMode = "replace" | "append";

export function GpxImport({
  onImport,
  disabled = false,
}: {
  /**
   * Handed the marks in file order, what the crew chose to do with the course on screen, and the
   * file's name, which the page keeps as the stored course's provenance.
   */
  onImport: (waypoints: Waypoint[], mode: ImportMode, fileName: string) => void;
  disabled?: boolean;
}) {
  const [mode, setMode] = useState<ImportMode>("replace");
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
      onImport(course.waypoints, mode, file.name);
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
      <label className="flex items-center gap-2 text-sm text-muted">
        With the marks on screen:
        <select
          className="rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] text-ink disabled:cursor-default disabled:opacity-50"
          aria-label="With the marks on screen"
          value={mode}
          disabled={disabled}
          onChange={(event) => setMode(event.target.value as ImportMode)}
        >
          <option value="replace">replace them with the file</option>
          <option value="append">add the file's marks after them</option>
        </select>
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
