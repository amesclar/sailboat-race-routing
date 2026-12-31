// The control that puts an organiser's course on screen (SCRUM-736, SCRUM-1491): one pulldown to
// upload a GPX file, and read what was taken from it.
//
// The file is parsed in the page by `parseCourseGpx`, to the rules in `docs/gpx-import.md`, and it
// never leaves the browser. A refused file changes nothing: the course is replaced only by one read
// whole, so the crew's marks are never half-gone. Uploading replaces the marks on the chart; when
// some are drawn the page asks once before it does (SCRUM-892, note 6). A file that holds more than
// the chosen type asks before it uploads the chosen type only (SCRUM-1491).

import { type ChangeEvent, useEffect, useRef, useState } from "react";

import { describe } from "./api";
import sampleGpx from "./fixtures/gpx/sample-gpx-course.gpx?raw";
import { MAX_GPX_BYTES, gpxContents, parseCourseGpx } from "./gpx";
import type { Waypoint } from "./waypoints";

/** The sample file's own name, so a download lands with the fixture's name (SCRUM-1201). */
const SAMPLE_GPX_FILE = "sample-gpx-course.gpx";

/**
 * The sample course, offered beside the upload control (SCRUM-1201).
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

/** The upload choices in Plan Setup. Only Marks for course is ready (SCRUM-1491). */
const UPLOAD_TYPES = ["Marks for course"] as const;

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
  const [menuOpen, setMenuOpen] = useState(false);
  const [pending, setPending] = useState<{ file: File; text: string; contains: string } | null>(
    null,
  );
  const input = useRef<HTMLInputElement>(null);
  const bar = useRef<HTMLDivElement>(null);

  // A press outside the control closes the menu.
  useEffect(() => {
    if (!menuOpen) {
      return;
    }
    const onPointerDown = (event: MouseEvent) => {
      if (bar.current !== null && !bar.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [menuOpen]);

  const handleFile = async (file: File) => {
    if (file.size > MAX_GPX_BYTES) {
      setRead(null);
      setFailure(
        `a GPX upload carries at most ${MAX_GPX_BYTES / 1024 / 1024} MB and this file is ` +
          `${(file.size / 1024 / 1024).toFixed(1)} MB`,
      );
      return;
    }
    const text = await file.text();
    const contents = gpxContents(text);
    if (contents.tracks) {
      const contains = contents.marks ? "marks and tracks" : "tracks";
      setPending({ file, text, contains });
      setFailure(null);
      setRead(null);
      return;
    }
    await upload(file, text);
  };

  const upload = async (file: File, text: string) => {
    try {
      const course = parseCourseGpx(text);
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

  const choose = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    // Clearing the input is what lets the same file be chosen again after a refusal.
    event.target.value = "";
    if (!file) {
      return;
    }
    await handleFile(file);
  };

  return (
    <div ref={bar} className="relative flex min-w-0 flex-wrap items-center gap-3">
      <button
        type="button"
        disabled={disabled}
        className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
        aria-haspopup="menu"
        aria-expanded={menuOpen}
        aria-controls="upload-gpx-menu"
        data-testid="upload-gpx"
        onClick={() => setMenuOpen((open) => !open)}
      >
        Upload GPX ▾
      </button>
      {menuOpen ? (
        <div
          id="upload-gpx-menu"
          role="menu"
          aria-label="Upload GPX choices"
          className="absolute top-full left-0 z-20 mt-[0.3rem] min-w-[11rem] rounded-[0.55rem] border border-hairline bg-panel p-[0.3rem] shadow-[0_8px_20px_rgba(29,36,51,0.14)]"
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.preventDefault();
              setMenuOpen(false);
            }
          }}
        >
          {UPLOAD_TYPES.map((label) => (
            <button
              key={label}
              type="button"
              role="menuitem"
              className="block w-full cursor-pointer rounded-[0.4rem] border-0 bg-transparent px-[0.6rem] py-[0.4rem] text-left font-[inherit] text-[0.85rem] text-ink hover:bg-sea"
              data-testid="upload-marks"
              onClick={() => {
                setMenuOpen(false);
                input.current?.click();
              }}
            >
              {label}
            </button>
          ))}
        </div>
      ) : null}
      <input
        ref={input}
        type="file"
        accept=".gpx,application/gpx+xml,text/xml"
        className="sr-only"
        aria-label="Upload GPX"
        disabled={disabled}
        onChange={choose}
      />
      {pending === null ? null : (
        <div
          className="flex basis-full flex-wrap items-center gap-3 rounded-[0.6rem] border border-hairline bg-panel px-3 py-2"
          role="group"
          aria-label="Confirm the upload"
          data-testid="upload-confirm"
        >
          <span role="status" className="m-0 text-sm text-muted">
            The file you specified contains {pending.contains}. Only marks will be uploaded.
          </span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-accent"
            data-testid="upload-confirm-yes"
            onClick={() => {
              const held = pending;
              setPending(null);
              if (held !== null) {
                void upload(held.file, held.text);
              }
            }}
          >
            Upload
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-muted"
            data-testid="upload-confirm-cancel"
            onClick={() => setPending(null)}
          >
            Cancel
          </button>
        </div>
      )}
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
