// The schedule beside the track: one row per point (SCRUM-1490) — each leg's start waypoint, the
// waypoints the track passes inside the leg, a row for each sail change (SCRUM-1122), and the
// finish — and, under the leg it belongs to, every reason not to trust the number. Warnings are not
// collected in a footer, because a reader who sees "leg 2 is past the polar's edge" at the bottom
// has already read leg 2. The row model is `scheduleRows.ts`.

import { type KeyboardEvent, useEffect, useRef, useState } from "react";

import type { Plan } from "./api";
import { type Bearings, bearingText, spokenBearing } from "./bearings";
import { CurrentChevron } from "./bearingGlyphs";
import type { DownloadFormat, ExportFormat } from "./gpxExport";
export type { ExportFormat };
import { clock, courseWarnings, dateOf, elapsed } from "./format";
import { PlanMessages } from "./PlanMessages";
import { legStateStyle } from "./planStates";
import { type ScheduleRow, TACK_HEADING, scheduleRows } from "./scheduleRows";
import { tackOf } from "./tack";
import {
  type Units,
  distanceLabel,
  distanceValue,
  formatSpeed,
  speedLabel,
  speedValue,
} from "./units";
import { depthPlansOf } from "./waypoints";

/** The warning the results table carries while the alternate depth plan is the one shown. */
const ALTERNATE_WARNING = "This plan may cross areas not covered by existing reference data.";

/** The download choices in the pulldown (SCRUM-1491), in the agreed order. */
const DOWNLOADS: { format: DownloadFormat; label: string; testId: string }[] = [
  { format: "csv", label: "CSV", testId: "download-csv" },
  { format: "marks", label: "Marks for course", testId: "download-marks" },
  { format: "waypoints", label: "Waypoints for track", testId: "download-waypoints" },
  { format: "marks-waypoints", label: "Marks and waypoints", testId: "download-marks-waypoints" },
  { format: "planned-route", label: "Planned route", testId: "download-planned-route" },
];

/** The question before a download that takes one object while the screen holds both. */
function downloadQuestion(format: DownloadFormat): string | null {
  if (format === "marks") {
    return "Marks and waypoints currently shown. Only marks will be downloaded.";
  }
  if (format === "waypoints") {
    return "Marks and waypoints currently shown. Only waypoints will be downloaded.";
  }
  return null;
}

/** The card text the print choice carries (SCRUM-1354, docs/print-view-mockup.html). */
const PRINT_SCREEN_LINE =
  "The chart as it shows now, with the marks, sail changes and weather glyphs, then the marks list and the plan's tables. Saves to PDF through your browser's print dialog.";
const PRINT_TABLES_LINE =
  "This chart's terms do not allow its picture to be copied. The sheet prints the marks and tables without the chart picture.";
const PRINT_NOTE =
  "Both can save a PDF, but the files hold different things. Plan summary (PDF) is made by the server; Print this screen is the browser print of the open page.";

/** The small sheet picture on the Plan summary card (SCRUM-1354): fixed, decorative, no capture. */
function SummaryThumb() {
  return (
    <svg viewBox="0 0 120 30" width="100%" height="100%" aria-hidden="true">
      <rect width="120" height="30" fill="#fff" />
      <rect x="34" y="4" width="52" height="4" fill="#c9d2dd" />
      <rect x="6" y="11" width="108" height="3" fill="#c9d2dd" />
      <rect x="6" y="17" width="108" height="3" fill="#c9d2dd" />
      <rect x="6" y="23" width="108" height="3" fill="#c9d2dd" />
    </svg>
  );
}

/** The small chart picture on the Print this screen card (SCRUM-1354): fixed and decorative. */
function ScreenThumb() {
  return (
    <svg viewBox="0 0 120 30" width="100%" height="100%" aria-hidden="true">
      <rect width="120" height="30" fill="#dce8f3" />
      <path
        d="M8 22 C30 10 50 18 70 10 C88 4 100 12 112 6"
        fill="none"
        stroke="#1f6feb"
        strokeWidth="2"
        strokeDasharray="4 3"
      />
      <circle cx="8" cy="22" r="2.4" fill="#fff" stroke="#1f6feb" strokeWidth="1.5" />
      <circle cx="70" cy="10" r="2.4" fill="#fff" stroke="#1f6feb" strokeWidth="1.5" />
      <circle cx="112" cy="6" r="2.4" fill="#fff" stroke="#1f6feb" strokeWidth="1.5" />
    </svg>
  );
}

/** The export and print buttons (SCRUM-1352, SCRUM-1354): the pinned action bar of the panel. */
export function PlanActions({
  onExport,
  exporting = false,
  exportError = null,
  exportNote = null,
  markCount = 0,
  waypointCount = 0,
  onPrint,
  printsMap = true,
  onSave,
  onClose,
}: {
  onExport: (format: ExportFormat) => void;
  exporting?: boolean;
  /** The refusal of the last export, shown beside the export buttons (SCRUM-1382). */
  exportError?: string | null;
  /** An information line after a download (SCRUM-1491), such as marks with no rounding side. */
  exportNote?: string | null;
  /** The marks on screen, so a download of one object asks first when both exist (SCRUM-1491). */
  markCount?: number;
  /** The plan's waypoints on screen, for the same question (SCRUM-1491). */
  waypointCount?: number;
  onPrint?: () => void;
  printsMap?: boolean;
  /** Save the plan on screen (SCRUM-1480); absent when the action bar is not in the panel. */
  onSave?: () => void;
  /** Close Plan Results (SCRUM-1480); sits beside Print plan in the pinned bottom group. */
  onClose?: () => void;
}) {
  // The download pulldown (SCRUM-1491): one control that shows Download until a type is picked.
  const [downloadOpen, setDownloadOpen] = useState(false);
  const [confirmDownload, setConfirmDownload] = useState<{
    format: DownloadFormat;
    question: string;
  } | null>(null);
  const downloadBar = useRef<HTMLDivElement>(null);
  const downloadTrigger = useRef<HTMLButtonElement>(null);
  const runDownload = (format: DownloadFormat) => {
    setDownloadOpen(false);
    downloadTrigger.current?.focus();
    const question = downloadQuestion(format);
    const both = markCount > 0 && waypointCount > 0;
    if (both && question !== null) {
      setConfirmDownload({ format, question });
      return;
    }
    onExport(format);
  };
  // A press outside the download control closes its menu.
  useEffect(() => {
    if (!downloadOpen) {
      return;
    }
    const onPointerDown = (event: MouseEvent) => {
      if (downloadBar.current !== null && !downloadBar.current.contains(event.target as Node)) {
        setDownloadOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [downloadOpen]);
  // The print choice popup (SCRUM-1354): two cards, one for the server PDF and one for the
  // browser print of this screen. Focus moves to the first card on open, the arrow keys move
  // between the cards, and Escape closes and returns focus to the Print plan button.
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const bar = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const cards = useRef<(HTMLButtonElement | null)[]>([null, null]);

  const closePopup = (restoreFocus: boolean) => {
    setOpen(false);
    if (restoreFocus) {
      trigger.current?.focus();
    }
  };
  const choose = (run: () => void) => {
    setOpen(false);
    run();
    trigger.current?.focus();
  };

  // The open card takes focus; the arrow keys change `active`, so the next card takes it too.
  useEffect(() => {
    if (!open) {
      return;
    }
    cards.current[active]?.focus();
  }, [open, active]);

  // A press outside the bar closes the popup.
  useEffect(() => {
    if (!open) {
      return;
    }
    const onPointerDown = (event: MouseEvent) => {
      if (bar.current !== null && !bar.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [open]);

  const onMenuKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      closePopup(true);
    } else if (event.key === "Tab") {
      closePopup(false);
    } else if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      event.preventDefault();
      setActive((index) => (index + 1) % 2);
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      event.preventDefault();
      // Two cards wrap either way, so the previous card is the other one.
      setActive((index) => (index + 1) % 2);
    }
  };

  return (
    <div ref={bar} className="relative flex flex-wrap items-center gap-3" data-testid="plan-actions">
      <div ref={downloadBar} className="relative">
        <button
          ref={downloadTrigger}
          className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
          type="button"
          disabled={exporting}
          data-testid="download-plan"
          aria-haspopup="menu"
          aria-expanded={downloadOpen}
          aria-controls="download-plan-menu"
          onClick={() => setDownloadOpen((open) => !open)}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              setDownloadOpen(false);
            }
          }}
        >
          Download ▾
        </button>
        {downloadOpen ? (
          <div
            id="download-plan-menu"
            role="menu"
            aria-label="Download choices"
            className="absolute bottom-full left-0 z-20 mb-1 min-w-[13rem] rounded-[0.55rem] border border-hairline bg-panel p-[0.3rem] shadow-[0_8px_20px_rgba(29,36,51,0.14)]"
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                setDownloadOpen(false);
                downloadTrigger.current?.focus();
              } else if (event.key === "Tab") {
                setDownloadOpen(false);
              }
            }}
          >
            {DOWNLOADS.map(({ format, label, testId }) => (
              <button
                key={format}
                type="button"
                role="menuitem"
                disabled={exporting}
                data-testid={testId}
                className="block w-full cursor-pointer rounded-[0.4rem] border-0 bg-transparent px-[0.6rem] py-[0.4rem] text-left font-[inherit] text-[0.85rem] text-ink hover:bg-sea disabled:cursor-default disabled:opacity-50"
                onClick={() => runDownload(format)}
              >
                {label}
              </button>
            ))}
          </div>
        ) : null}
      </div>
      {confirmDownload === null ? null : (
        <div
          className="flex basis-full flex-wrap items-center gap-3 rounded-[0.6rem] border border-hairline bg-panel px-3 py-2"
          role="group"
          aria-label="Confirm the download"
          data-testid="download-confirm"
        >
          <span role="status" className="m-0 text-sm text-muted">
            {confirmDownload.question}
          </span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-accent"
            data-testid="download-confirm-yes"
            onClick={() => {
              const held = confirmDownload;
              setConfirmDownload(null);
              if (held !== null) {
                onExport(held.format);
              }
            }}
          >
            Download
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-muted"
            data-testid="download-confirm-cancel"
            onClick={() => setConfirmDownload(null)}
          >
            Cancel
          </button>
        </div>
      )}
      {onPrint ? (
        <>
          <button
            ref={trigger}
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] font-semibold text-accent"
            type="button"
            data-testid="print-plan"
            aria-haspopup="menu"
            aria-expanded={open}
            aria-controls="print-plan-popup"
            onClick={() => setOpen((value) => !value)}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown") {
                event.preventDefault();
                setActive(0);
                setOpen(true);
              }
            }}
          >
            Print plan… ▾
          </button>
          {open ? (
            <div
              className="absolute right-0 bottom-full z-10 mb-2 w-[min(34rem,calc(100vw-2rem))] print:hidden"
              data-testid="print-plan-popup"
            >
              <div
                id="print-plan-popup"
                role="menu"
                aria-label="Print plan choices"
                className="grid grid-cols-1 gap-[0.7rem] rounded-[0.65rem] border border-hairline bg-panel p-3 shadow-[0_8px_20px_rgba(29,36,51,0.14)] sm:grid-cols-2"
                onKeyDown={onMenuKeyDown}
              >
                <button
                  ref={(element) => {
                    cards.current[0] = element;
                  }}
                  role="menuitem"
                  type="button"
                  disabled={exporting}
                  data-testid="print-choice-summary"
                  className="flex cursor-pointer flex-col gap-[0.3rem] rounded-[0.55rem] border border-hairline bg-transparent p-[0.6rem] text-left font-[inherit] text-ink hover:border-accent disabled:cursor-default disabled:opacity-50"
                  onClick={() => choose(() => onExport("pdf"))}
                >
                  <span
                    className="block h-[3.1rem] overflow-hidden rounded-[0.35rem] border border-hairline bg-[#f5f9fc]"
                    data-testid="print-choice-summary-picture"
                  >
                    <SummaryThumb />
                  </span>
                  <span className="block text-[0.86rem] font-semibold">Plan summary (PDF)</span>
                  <span className="block text-[0.74rem] text-muted">
                    The plan's tables only: every leg with its sail, tack, speeds, course and ETA,
                    plus the weather line. No chart picture.
                  </span>
                </button>
                <button
                  ref={(element) => {
                    cards.current[1] = element;
                  }}
                  role="menuitem"
                  type="button"
                  data-testid="print-choice-screen"
                  className="flex cursor-pointer flex-col gap-[0.3rem] rounded-[0.55rem] border border-hairline bg-transparent p-[0.6rem] text-left font-[inherit] text-ink hover:border-accent"
                  onClick={() => choose(onPrint)}
                >
                  <span
                    className="block h-[3.1rem] overflow-hidden rounded-[0.35rem] border border-hairline bg-[#f5f9fc]"
                    data-testid="print-choice-screen-picture"
                  >
                    <ScreenThumb />
                  </span>
                  <span className="block text-[0.86rem] font-semibold">
                    {printsMap ? "Print this screen" : "Print this screen (tables)"}
                  </span>
                  <span className="block text-[0.74rem] text-muted">
                    {printsMap ? PRINT_SCREEN_LINE : PRINT_TABLES_LINE}
                  </span>
                </button>
              </div>
              <p
                className="m-0 mt-[0.4rem] rounded-[0.55rem] border border-hairline bg-panel px-[0.6rem] py-[0.4rem] text-[0.74rem] text-muted"
                data-testid="print-plan-note"
              >
                {PRINT_NOTE}
              </p>
            </div>
          ) : null}
        </>
      ) : null}
      {onSave ? (
        <button
          className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
          type="button"
          disabled={exporting}
          data-testid="save-plan-action"
          onClick={onSave}
        >
          Save
        </button>
      ) : null}
      {onClose ? (
        <button
          className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-ink hover:border-accent hover:text-accent"
          type="button"
          data-testid="close-results"
          onClick={onClose}
        >
          Close
        </button>
      ) : null}
      {exportNote === null ? null : (
        <p
          className="m-0 basis-full rounded-[0.6rem] border border-hairline bg-panel px-3 py-2 text-[0.8rem] text-muted"
          role="status"
          data-testid="export-note"
        >
          {exportNote}
        </p>
      )}
      {exportError === null ? null : (
        <p
          className="m-0 basis-full rounded-[0.6rem] border border-alert-edge bg-alert-bg px-3 py-2 text-[0.8rem] text-alert-ink"
          role="alert"
          data-testid="export-error"
        >
          {exportError}
        </p>
      )}
    </div>
  );
}

export function Schedule({
  plan,
  units,
  onExport,
  exporting = false,
  exportError = null,
  exportNote = null,
  markCount = 0,
  waypointCount = 0,
  onPrint,
  printsMap = true,
  atSeconds = null,
  bearings = "degrees",
  actions = true,
}: {
  plan: Plan;
  /** The units the schedule's speeds and distances are read in (SCRUM-708). */
  units: Units;
  onExport: (format: ExportFormat) => void;
  exporting?: boolean;
  /** The refusal of the last export, shown beside the export buttons (SCRUM-1382). */
  exportError?: string | null;
  /** An information line after a download (SCRUM-1491). */
  exportNote?: string | null;
  /** The marks on screen, for the download question (SCRUM-1491). */
  markCount?: number;
  /** The plan's waypoints on screen, for the download question (SCRUM-1491). */
  waypointCount?: number;
  /**
   * Print the plan, chart and tables together (SCRUM-830). Absent inside the print view itself, which
   * already is the copy, and in a test that only reads the table.
   */
  onPrint?: () => void;
  /**
   * Whether the printed sheet carries the chart's picture (SCRUM-872). A chart a licence lets the page
   * display but not copy prints the tables alone, and the button says so instead of promising a map.
   */
  printsMap?: boolean;
  /**
   * The minute the page's time bar names, in seconds from the plan's start, or null when no bar is
   * on screen (SCRUM-1024). The row the boat is on — and the warnings under it — follow the bar, so
   * a scrub changes the schedule rather than only the bar's own readout.
   */
  atSeconds?: number | null;
  /** How a wind and a current direction read (SCRUM-874, SCRUM-1272): degrees, a compass point, or a barb. */
  bearings?: Bearings;
  /** Draw the export and print buttons under the table; off when the panel pins them (SCRUM-1352). */
  actions?: boolean;
}) {
  // The baseline and alternate depth plans (SCRUM-1419): the baseline is shown by default, and the
  // alternate is offered when it finishes at least a minute sooner. With no baseline the alternate
  // is the only plan shown; either way the table warns while the alternate is the one shown.
  const depth = depthPlansOf(plan);
  const canToggle = depth.baseline !== null && depth.alternate !== null;
  // The choice is kept with the plan it was made on: a new plan answers for the baseline again.
  const [alternateChoice, setAlternateChoice] = useState<{ plan: Plan; alternate: boolean } | null>(
    null,
  );
  const alternateChosen = alternateChoice !== null && alternateChoice.plan === plan && alternateChoice.alternate;
  const chooseAlternate = (alternate: boolean) => setAlternateChoice({ plan, alternate });
  const showingAlternate =
    depth.shown === "alternate" || (canToggle && alternateChosen && depth.alternate !== null);
  const course = courseWarnings(plan);
  // A gap is a hole the crew must move a mark to close, and the legs after it are a guess
  // (SCRUM-1105). The sentence is the server's, so the page and the print cannot word it twice.
  const gaps = plan.gaps ?? [];
  const gapSentence =
    plan.warnings.find((warning) => warning.startsWith("These legs are estimated.")) ?? null;
  // A leg's span is its arrival minus the plan's start, which is the first leg's start.
  const startMs = plan.legs.length === 0 ? null : Date.parse(plan.legs[0].started_at);
  const atISO =
    atSeconds === null || startMs === null || Number.isNaN(startMs)
      ? null
      : new Date(startMs + atSeconds * 1000).toISOString();
  const within =
    atSeconds === null || startMs === null || Number.isNaN(startMs)
      ? -1
      : plan.legs.findIndex(
          // A leg's arrival is the next leg's first minute, so the boundary belongs to the leg
          // ahead: the boat leaves a mark the moment it reaches it.
          (leg) => atSeconds < (Date.parse(leg.arrived_at) - startMs) / 1000,
        );
  // Past the last arrival the boat is at the finish, which is the last leg's minute.
  const current = within === -1 && atSeconds !== null ? plan.legs.length - 1 : within;
  const currentLeg = current === -1 ? null : plan.legs[current];
  // The heading names the format the column reads in, so a card or a sheet is never ambiguous.
  const currentHeading =
    bearings === "degrees" ? "CUR" : bearings === "cardinal" ? "CUR (cardinal)" : "CUR (barb)";
  const rows = scheduleRows(plan);
  const rowsByLeg = new Map<number, ScheduleRow[]>();
  for (const row of rows) {
    const list = rowsByLeg.get(row.legIndex) ?? [];
    list.push(row);
    rowsByLeg.set(row.legIndex, list);
  }

  return (
    <section className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5" aria-label="Schedule" data-testid="schedule">
      <div>
        <h2 className="m-0 text-xl font-bold">Schedule</h2>
        {/* The separate Wind and current provenance line left the top of the schedule (SCRUM-1351):
            the source now sits in Show inputs. The polar and the margin stay on their own cards. */}
        {gaps.length === 0 ? null : (
          <p
            className="m-0 mt-1 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-[0.8rem] text-warn-ink"
            role="status"
            data-testid="plan-gap"
          >
            {gaps.map((gap) => (
              <span key={gap.index} className="block">
                Leg {gap.index} ({gap.from_waypoint} → {gap.to_waypoint}) is a gap: {gap.reason}.
              </span>
            ))}
            {gapSentence === null ? null : <span className="block">{gapSentence}</span>}
          </p>
        )}
        {atISO === null || currentLeg === null ? null : (
          <p className="m-0 text-[0.8rem] text-muted tabular-nums" data-testid="schedule-cursor">
            Reading at {clock(atISO)} — leg {currentLeg.index} of {plan.legs.length}:{" "}
            {currentLeg.from_waypoint} → {currentLeg.to_waypoint}.
          </p>
        )}
      </div>

      {/* The alternate depth plan (SCRUM-1419, SCRUM-1422): the message and its button while the
          baseline is shown, the Baseline | Alternate toggle while both exist, and the warning while
          the alternate is the plan shown. */}
      {canToggle && depth.alternate?.message && !showingAlternate ? (
        <div className="flex flex-wrap items-center gap-3" data-testid="alternate-offer">
          <p className="m-0 min-w-[12rem] flex-1 text-[0.8rem] text-ink" role="status">
            {depth.alternate.message}
          </p>
          <button
            className="shrink-0 cursor-pointer whitespace-nowrap rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent"
            type="button"
            data-testid="show-alternate-plan"
            onClick={() => chooseAlternate(true)}
          >
            Show alternate plan
          </button>
        </div>
      ) : null}
      {canToggle ? (
        <div
          className="flex items-center gap-2 text-[0.8rem]"
          role="group"
          aria-label="Depth plan"
          data-testid="depth-toggle"
        >
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.6rem] py-[0.25rem] font-[inherit] text-ink aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:font-bold aria-pressed:text-sea"
            aria-pressed={!showingAlternate}
            data-testid="depth-baseline"
            onClick={() => chooseAlternate(false)}
          >
            Baseline
          </button>
          <span aria-hidden="true" className="text-muted">
            |
          </span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.6rem] py-[0.25rem] font-[inherit] text-ink aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:font-bold aria-pressed:text-sea"
            aria-pressed={showingAlternate}
            data-testid="depth-alternate"
            onClick={() => chooseAlternate(true)}
          >
            Alternate
          </button>
        </div>
      ) : null}
      {showingAlternate && depth.alternate !== null && depth.alternate.warning ? (
        <details
          className="rounded-[0.6rem] border border-warn-edge bg-warn-bg px-3 py-2 text-[0.8rem] text-warn-ink"
          role="note"
          data-testid="alternate-warning"
        >
          <summary className="cursor-pointer font-semibold">Alternate plan warning</summary>
          <p className="m-0 mt-1">{ALTERNATE_WARNING}</p>
        </details>
      ) : null}

      {/* The plan messages block (SCRUM-1351, SCRUM-1312 part 2, SCRUM-1384): shown only when the
          plan raises a warning or an error, above the schedule table. Long text folds behind More;
          the per-leg warnings keep their row under the leg they belong to. */}
      <PlanMessages warnings={course} />

      {/* The table scrolls sideways and the Point column stays in view (SCRUM-1355, SCRUM-1490):
          one row per point — each leg's start waypoint, the waypoints inside the leg, a row for each
          sail change and the finish. The leg's facts (State, Tack to the next point, nm, leg time)
          sit on the row where the leg starts. The State column names Planned, Gap or Estimated in
          full (SCRUM-1383). SOG is the speed over the ground (what sets the arrival time); SOW is
          the speed through the water. */}
      <div
        className="overflow-x-auto"
        role="region"
        aria-label="Schedule table"
        tabIndex={0}
      >
        <table className="w-full border-collapse text-[0.85rem] tabular-nums">
          <thead className="sticky top-0 z-[2] bg-panel">
            <tr>
              <th scope="col" aria-label="Point" className="sticky left-0 z-[2] border-b border-hairline bg-panel px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">
                Point
              </th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">State</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Sail</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">{TACK_HEADING}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">SOG {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">TWS {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">TWA °</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">SOW {speedLabel(units.speed)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">{currentHeading}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">{distanceLabel(units.distance)}</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">Leg time</th>
              <th scope="col" className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-xs font-medium uppercase tracking-[0.04em] text-muted">ETA</th>
            </tr>
          </thead>
          {plan.legs.map((leg) => {
            const marked = currentLeg !== null && leg.index === currentLeg.index;
            const legRows = rowsByLeg.get(leg.index) ?? [];
            const legChanges = [...(leg.sail_changes ?? [])].sort(
              (left, right) => left.from_seconds - right.from_seconds,
            );
            return (
            <tbody
              key={leg.index}
              data-testid={`leg-${leg.index}`}
              aria-current={marked ? "step" : undefined}
              className={
                [
                  leg.outside_range ? "[&_th]:bg-leg-flagged [&_td]:bg-leg-flagged" : "",
                  marked ? "[&_th]:bg-sea [&_td]:bg-sea" : "",
                ]
                  .filter(Boolean)
                  .join(" ") || undefined
              }
            >
              {legRows.map((row) => {
                const changeIndex =
                  row.change === null ? -1 : legChanges.indexOf(row.change.change);
                const rowTestId =
                  row.change === null
                    ? `leg-${leg.index}-row-${row.point}`
                    : `leg-${leg.index}-change-${changeIndex}`;
                return (
                  <tr key={row.key} data-testid={rowTestId}>
                    <th scope="row" className="sticky left-0 z-[1] border-b border-hairline bg-panel px-[0.4rem] py-[0.35rem] text-left align-top">
                      <span className="tabular-nums text-accent">{row.point}</span>
                      <span className="block text-xs text-muted">{row.detail}</span>
                    </th>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-left align-top text-xs font-semibold" data-testid={row.legStart ? `leg-state-${leg.index}` : undefined}>
                      {row.state === null ? "" : legStateStyle(row.state).label}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">{row.sail ?? "—"}</td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top" data-testid={row.legStart ? `leg-${leg.index}-tack` : undefined}>
                      {row.tack === null
                        ? ""
                        : tackOf(row.tack.bearing_deg, row.tack.wind_from_deg)}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {row.sog === null ? "—" : speedValue(row.sog, units.speed).toFixed(2)}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {row.tws === null ? "—" : speedValue(row.tws, units.speed).toFixed(1)}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {row.twa === null ? "—" : row.twa.toFixed(1)}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {row.sow === null ? "—" : speedValue(row.sow, units.speed).toFixed(2)}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top" data-testid={row.legStart ? `leg-${leg.index}-current` : undefined}>
                      {row.current === null ? (
                        "—"
                      ) : (
                        <>
                          {bearings === "barbs" ? (
                            <span className="inline-flex items-center gap-[0.25rem]">
                              <CurrentChevron
                                setDeg={row.current.set_deg}
                                testId="schedule-current-chevron"
                              />
                              <span className="sr-only">
                                {spokenBearing(row.current.set_deg, bearings)}
                              </span>
                            </span>
                          ) : (
                            bearingText(row.current.set_deg, bearings)
                          )}{" "}
                          <span className="block text-xs text-muted">
                            {formatSpeed(row.current.drift_knots, units.speed, 2)}
                          </span>
                        </>
                      )}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {row.nm === null
                        ? ""
                        : distanceValue(row.nm, units.distance).toFixed(2)}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {row.legSeconds === null ? "" : elapsed(row.legSeconds)}
                    </td>
                    <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                      {row.eta === null ? (
                        "—"
                      ) : (
                        <>
                          {clock(row.eta)}
                          <span className="block text-xs text-muted">{dateOf(row.eta)}</span>
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
              {(leg.warnings ?? []).map((warning) => (
                <tr key={warning}>
                  <td colSpan={12} className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top pt-0">
                    {/* A leg's warning is a sentence, not a column: it wraps in its own row rather
                        than running off the drawer's edge (SCRUM-862); it folds behind a summary
                        (SCRUM-1480). */}
                    <details
                      role="note"
                      className="mb-[0.35rem] border-l-[3px] border-warn-edge bg-warn-bg px-[0.6rem] py-[0.4rem] text-[0.78rem] break-words whitespace-normal text-warn-ink"
                      data-testid={`leg-warning-${leg.index}`}
                    >
                      <summary className="cursor-pointer">Leg {leg.index} warning</summary>
                      <p className="m-0 mt-1">{warning}</p>
                    </details>
                  </td>
                </tr>
              ))}
            </tbody>
            );
          })}
        </table>
      </div>

      {/* No totals sentence under the table (SCRUM-1355): the agreed page keeps the reading line
          and the actions, not a repeat of the CSV's totals. The weather provenance sentence left
          this place too (SCRUM-1351): it now lives in Show inputs. */}

      {actions ? (
        <PlanActions
          onExport={onExport}
          exporting={exporting}
          exportError={exportError}
          exportNote={exportNote}
          markCount={markCount}
          waypointCount={waypointCount}
          onPrint={onPrint}
          printsMap={printsMap}
        />
      ) : null}
    </section>
  );
}
