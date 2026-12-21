// The plan on paper (SCRUM-830): the chart as one picture — the track, the marks with their symbols,
// the sail changes and the weather the plan sampled — then the per-mark list and the schedule's own
// tables. It is mounted only while printing, so the screen never carries a second copy of the plan.
//
// The picture is the chart canvas, which holds the chart and the track line; the marks, the sail
// changes and the weather glyphs are DOM markers over it, so they travel separately as fractions of
// the picture and are drawn over the image here. A chart whose terms stop at display (Esri, Google)
// is refused by name rather than captured — the print is a copy, not a display.

import { useEffect } from "react";

import type { Plan, PolarSet } from "./api";
import type { Bearings } from "./bearings";
import {
  type ChartBaseId,
  type ChartOverlayId,
  chartCredits,
  chartPrintable,
} from "./chartSources";
import { clock, dateOf, elapsed } from "./format";
import { sidePlacement, type SymbolShape } from "./markSymbol";
import { PLAN_IS_NOT_NAVIGATION } from "./navigationNotice";
import { POLAR_DISCLAIMER, sourceNote } from "./polarCopy";
import type { ChartPicture } from "./printing";
import {
  type MarkRow,
  PRINT_CHOICES,
  type PrintChoice,
  markRows,
  marksOffSheet,
  offSheetSentence,
  planSailChanges,
  sheetPages,
} from "./printing";
import { Schedule } from "./Schedule";
import { type Reading, instantOf } from "./timeline";
import { type Units, formatDistance } from "./units";
import type { Waypoint } from "./waypoints";

/** The mark's shape on paper: the same three flavours the chart uses, in ink rather than colour. */
const SHAPES: Record<SymbolShape, string> = {
  circle: "rounded-full",
  square: "rounded-[0.1rem]",
  diamond: "rotate-45 rounded-[0.08rem]",
};

function MarkSymbol({
  frame,
  shape,
  side,
}: {
  frame: string;
  shape: SymbolShape;
  side: "P" | "S" | "";
}) {
  return (
    <span
      className={`inline-flex h-5 w-5 items-center justify-center border-2 border-black bg-white text-[0.45rem] font-bold ring-2 ring-white ${SHAPES[shape]}`}
      data-testid={`print-mark-${frame}`}
      data-shape={shape}
      data-side={side === "" ? "none" : side}
    >
      <span className={shape === "diamond" ? "-rotate-45" : undefined}>
        {sidePlacement(side) === "left" ? <sup>{side}</sup> : null}
        {frame}
        {sidePlacement(side) === "right" ? <sup>{side}</sup> : null}
      </span>
    </span>
  );
}

function MarkTable({ rows }: { rows: MarkRow[] }) {
  return (
    <table className="w-full border-collapse text-[0.7rem]" data-testid="print-marks">
      <thead>
        <tr>
          <th className="border border-black px-1 py-[0.15rem] text-left">Mark</th>
          <th className="border border-black px-1 py-[0.15rem] text-left">Name</th>
          <th className="border border-black px-1 py-[0.15rem] text-left">Latitude</th>
          <th className="border border-black px-1 py-[0.15rem] text-left">Longitude</th>
          <th className="border border-black px-1 py-[0.15rem] text-left">Constraint</th>
          <th className="border border-black px-1 py-[0.15rem] text-left">Comment</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.frame}>
            <td className="border border-black px-1 py-[0.1rem] tabular-nums">{row.frame}</td>
            <td className="border border-black px-1 py-[0.1rem]">{row.name}</td>
            <td className="border border-black px-1 py-[0.1rem] tabular-nums">{row.latitude}</td>
            <td className="border border-black px-1 py-[0.1rem] tabular-nums">{row.longitude}</td>
            <td className="border border-black px-1 py-[0.1rem]">{row.constraint}</td>
            <td className="border border-black px-1 py-[0.1rem]">{row.note}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function PlanPrint({
  legName,
  boatName,
  plan,
  polar,
  course,
  readings,
  picture,
  chart,
  overlays,
  units,
  bearings = "degrees",
  choice,
  onChoice,
  conditionsNote = null,
  onPictureReady,
}: {
  /** The leg's name, as the page names it above the schedule. */
  legName: string;
  boatName: string | null;
  plan: Plan;
  polar: PolarSet | null;
  course: readonly Waypoint[];
  /** The plan's legs as the cursor reads them: the sail-change list comes from here. */
  readings: readonly Reading[];
  /** The chart's capture, or nothing when it could not be taken. */
  picture: ChartPicture | null;
  chart: ChartBaseId;
  overlays: readonly ChartOverlayId[];
  units: Units;
  /** How a wind and a current direction read in the schedule (SCRUM-874, SCRUM-1272). */
  bearings?: Bearings;
  /** What the picture prints when a mark is off the sheet (SCRUM-1098), kept by the print hook so
   * the choice survives a second print. */
  choice: PrintChoice;
  onChoice: (choice: PrintChoice) => void;
  conditionsNote?: string | null;
  /**
   * Called when the picture can be printed: its load, its error, or a fallback that assumes a
   * browser that never reports either (SCRUM-877). The page holds the print dialog until then —
   * the sheet was taken before the image decoded, and the chart came out blank.
   */
  onPictureReady?: () => void;
}) {
  const start = instantOf(plan, 0);
  const changes = planSailChanges(plan, readings);
  const licence = chartPrintable(chart);
  // The image and its overlays are the chart on screen; a chart licensed for display only is not
  // captured at all, and the reason takes its place.
  const drawn = licence.printable ? picture : null;
  const rows = markRows(course);
  // What the picture prints when a mark is off the sheet (SCRUM-1098). This view is the default,
  // so a print that was fine stays the same one page.
  const sheets = drawn === null ? [] : sheetPages(drawn.marks, choice);
  const off = drawn === null ? 0 : marksOffSheet(drawn.marks);

  // A load event that never arrives must not hold the dialog for ever: after a moment and a half,
  // the copy prints with whatever it has, which is the state the page printed in before.
  useEffect(() => {
    if (drawn === null || onPictureReady === undefined) {
      return;
    }
    const timer = setTimeout(onPictureReady, 1500);
    return () => clearTimeout(timer);
  }, [drawn, onPictureReady]);

  return (
    <section className="hidden bg-white text-black print:block" data-testid="print-plan-view">
      <header className="mb-3 border-b border-black pb-2">
        <h1 className="m-0 text-[1.3rem]">Route plan — {legName}</h1>
        <p className="m-0 mt-1 text-[0.75rem]">
          Start {start ? `${clock(start)} on ${dateOf(start)}` : "—"} · arrive{" "}
          {clock(plan.arrived_at)} on {dateOf(plan.arrived_at)} ·{" "}
          {formatDistance(plan.distance_nm, units.distance)} · {elapsed(plan.duration_seconds)}
        </p>
        <p className="m-0 mt-1 text-[0.75rem]">
          {boatName ?? "Boat not named"} ·{" "}
          {polar ? `${polar.name} (source: ${sourceNote(polar.source)})` : "No polar named"}
        </p>
      </header>

      <p className="m-0 mb-2 border border-black px-2 py-1 text-[0.7rem]" data-testid="print-notice">
        {PLAN_IS_NOT_NAVIGATION}
      </p>

      <section className="break-after-page" aria-label="The chart">
        <h2 className="mt-0 mb-1 text-[1rem]">The chart</h2>
        {drawn === null ? (
          <p className="m-0 max-w-[40rem] text-[0.75rem]" data-testid="print-picture-missing">
            {licence.reason ??
              "The chart could not be captured. Show the course on the chart and print again."}
          </p>
        ) : null}

        {/* A mark the camera left out of the picture is named with its count, and the crew picks
            what the sheet shows (SCRUM-1098). The choice is not printed: it is a control. */}
        {off > 0 ? (
          <div
            className="mb-2 border border-black px-2 py-1 print:hidden"
            data-testid="print-off-sheet"
          >
            <p className="m-0 text-[0.7rem]" role="alert">
              {offSheetSentence(off, drawn?.marks.length ?? 0)}
            </p>
            <fieldset className="m-0 mt-1 flex flex-wrap items-center gap-x-3 border-0 p-0 text-[0.7rem]">
              <legend className="sr-only">What the picture prints</legend>
              {PRINT_CHOICES.map((option) => (
                <label className="flex items-center gap-1" key={option.id}>
                  <input
                    type="radio"
                    name="print-view"
                    value={option.id}
                    checked={choice === option.id}
                    data-testid={`print-choice-${option.id}`}
                    onChange={() => onChoice(option.id)}
                  />{" "}
                  {option.label}
                </label>
              ))}
            </fieldset>
          </div>
        ) : null}

        {sheets.map((sheet, page) => {
          if (drawn === null) {
            return null;
          }
          // The sheet's piece of the picture, laid on the page: the image slides and grows so that
          // piece fills it, and a place on the sheet is its place on that piece.
          const beside = (-sheet.region.left / sheet.region.width) * 100;
          const above = (-sheet.region.top / sheet.region.height) * 100;
          const across = (x: number) => ((x - sheet.region.left) / sheet.region.width) * 100;
          const down = (y: number) => ((y - sheet.region.top) / sheet.region.height) * 100;
          const shown = (point: { x: number; y: number }) =>
            point.x >= sheet.region.left &&
            point.x <= sheet.region.left + sheet.region.width &&
            point.y >= sheet.region.top &&
            point.y <= sheet.region.top + sheet.region.height;
          const frames = sheet.marks.map((mark) => drawn.marks[mark].frame);
          return (
            <figure
              className={page < sheets.length - 1 ? "m-0 break-after-page" : "m-0"}
              key={`sheet-${page}`}
            >
              <div
                className="relative w-full overflow-hidden"
                data-testid="print-picture"
                data-part={sheet.part ?? undefined}
                style={{
                  aspectRatio: `${sheet.region.width * drawn.width} / ${
                    sheet.region.height * drawn.height
                  }`,
                }}
              >
                <img
                  className="absolute block max-w-none"
                  style={{
                    width: `${100 / sheet.region.width}%`,
                    left: `${beside}%`,
                    top: `${above}%`,
                  }}
                  src={drawn.image}
                  onLoad={onPictureReady}
                  onError={onPictureReady}
                  alt={`The planned track on the chart, from ${course[0]?.name ?? "the start"} to ${
                    course[course.length - 1]?.name ?? "the finish"
                  }`}
                />
                {drawn.glyphs.filter(shown).map((glyph, index) => (
                  <span
                    className="absolute -translate-x-1/2 -translate-y-1/2"
                    key={`glyph-${index}`}
                    style={{ left: `${across(glyph.x)}%`, top: `${down(glyph.y)}%` }}
                  >
                    {/* Every glyph is sampled at a mark, so the glyph is lifted off the mark's own
                        spot: its current chevrons and wind barb used to sit on the symbol and read
                        as part of it (SCRUM-909). */}
                    <span
                      className="relative top-[-0.8rem] left-[0.8rem] block [&>svg]:h-6 [&>svg]:w-6"
                      // The glyph is the chart's own SVG: the same drawing wherever it appears.
                      dangerouslySetInnerHTML={{ __html: glyph.svg }}
                    />
                  </span>
                ))}
                {drawn.sails.filter(shown).map((sail, index) => (
                  <span
                    className="absolute -translate-x-1/2 -translate-y-[160%]"
                    key={`sail-${index}`}
                    style={{ left: `${across(sail.x)}%`, top: `${down(sail.y)}%` }}
                  >
                    <span className="whitespace-nowrap border border-black bg-white px-[0.15rem] text-[0.45rem]">
                      ▾ {sail.sail}
                    </span>
                  </span>
                ))}
                {sheet.marks.map((mark) => (
                  <span
                    className="absolute -translate-x-1/2 -translate-y-1/2"
                    key={drawn.marks[mark].frame}
                    style={{
                      left: `${across(drawn.marks[mark].x)}%`,
                      top: `${down(drawn.marks[mark].y)}%`,
                    }}
                    title={`${drawn.marks[mark].frame} ${drawn.marks[mark].name}`}
                  >
                    <MarkSymbol
                      frame={drawn.marks[mark].frame}
                      shape={drawn.marks[mark].shape}
                      side={drawn.marks[mark].side}
                    />
                  </span>
                ))}
              </div>
              <figcaption className="mt-1 text-[0.6rem]">
                {chartCredits(chart, overlays)}.{" "}
                {sheet.part === null ? null : `${sheet.part}: ${frames.join(", ")}. `}
                The wind and current glyphs are the plan's own sampled readings.
              </figcaption>
            </figure>
          );
        })}

        <h3 className="mt-2 mb-1 text-[0.85rem]">Sail changes</h3>
        {changes.length === 0 ? (
          <p className="m-0 text-[0.7rem]">One sail for the whole leg.</p>
        ) : (
          <table className="w-full border-collapse text-[0.7rem]" data-testid="print-sail-changes">
            <thead>
              <tr>
                <th className="border border-black px-1 py-[0.15rem] text-left">At</th>
                <th className="border border-black px-1 py-[0.15rem] text-left">Mark</th>
                <th className="border border-black px-1 py-[0.15rem] text-left">Time</th>
                <th className="border border-black px-1 py-[0.15rem] text-left">Sail</th>
              </tr>
            </thead>
            <tbody>
              {changes.map((change, index) => (
                <tr key={`${change.waypoint}-${index}`}>
                  <td className="border border-black px-1 py-[0.1rem] tabular-nums">{change.waypoint}</td>
                  <td className="border border-black px-1 py-[0.1rem]">{change.mark}</td>
                  <td className="border border-black px-1 py-[0.1rem] tabular-nums">
                    {clock(instantOf(plan, change.from) ?? plan.arrived_at)}
                  </td>
                  <td className="border border-black px-1 py-[0.1rem]">{change.sail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="break-before-page" aria-label="The marks">
        <h2 className="mt-0 mb-1 text-[1rem]">Marks</h2>
        <MarkTable rows={rows} />
      </section>

      <section className="break-before-page" aria-label="The plan's tables">
        <h2 className="mt-0 mb-1 text-[1rem]">The plan</h2>
        {/* The sheet carries the same weather line the screen does (SCRUM-1043). */}
        <Schedule
          plan={plan}
          units={units}
          bearings={bearings}
          conditionsNote={conditionsNote}
          onExport={() => undefined}
        />
      </section>

      {/* The sheet a crew carries says what its numbers are worth (SCRUM-1042). */}
      <p
        className="m-0 mt-4 border-t border-black pt-2 text-[0.7rem]"
        data-testid="print-disclaimer"
      >
        {POLAR_DISCLAIMER}
      </p>
    </section>
  );
}
