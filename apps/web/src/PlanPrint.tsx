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
import { markSymbol } from "./markSymbol";
import { PLAN_IS_NOT_NAVIGATION } from "./navigationNotice";
import { POLAR_DISCLAIMER, sourceNote } from "./polarCopy";
import {
  type ChartPicture,
  depthWarning,
  type MarkRow,
  markRows,
  marksOffSheet,
  offSheetPrintedSentence,
  planSailChanges,
  projectWaypoints,
  waypointKindLabel,
  waypointRows,
} from "./printing";
import { Schedule } from "./Schedule";
import { type Reading, instantOf } from "./timeline";
import { type Units, formatDistance } from "./units";
import { labels, planWaypoints, type Waypoint } from "./waypoints";

/** A mark's printed symbol: the same role, glyph and comment badge as the live chart. */
function MarkSymbol({
  frame,
  waypoint,
  fallbackShape,
  fallbackSide,
}: {
  frame: string;
  waypoint?: Waypoint;
  fallbackShape: string;
  fallbackSide: "P" | "S" | "";
}) {
  const symbol = markSymbol(
    waypoint ?? {
      name: frame,
      latitude: 0,
      longitude: 0,
      rounding:
        fallbackSide === "P" ? "port" : fallbackSide === "S" ? "starboard" : undefined,
    },
  );
  const glyph = symbol.glyph;
  const shapeClass =
    glyph === "triangle"
      ? "bg-[#d64545] text-white [clip-path:polygon(50%_0,0_100%,100%_100%)]"
      : glyph === "square"
        ? "rounded-[0.08rem] bg-good text-white"
        : glyph === "circle"
          ? "rounded-full border-2 border-black bg-white"
          : "border-2 border-black bg-white";
  const words =
    glyph === "start"
      ? "⚑ Start"
      : glyph === "finish"
        ? "🏁 Finish"
        : glyph === "log"
          ? `◷ ${frame}`
          : frame;
  return (
    <span
      className={`relative inline-flex h-5 min-w-5 items-center justify-center px-[0.1rem] text-[0.45rem] font-bold ring-2 ring-white ${shapeClass}`}
      data-testid={`print-mark-${frame}`}
      data-glyph={glyph}
      data-role={symbol.role}
      data-shape={fallbackShape}
      data-side={fallbackSide === "" ? "none" : fallbackSide}
    >
      <span className={glyph === "start" || glyph === "finish" ? "whitespace-nowrap" : undefined}>
        {words}
      </span>
      {symbol.comment ? (
        <span
          className="absolute -top-[0.15rem] -right-[0.15rem] h-2 w-2 rounded-full bg-amber-400 ring-1 ring-white"
          data-comment-badge="true"
          aria-hidden="true"
        />
      ) : null}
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

/** Tallest the printed chart picture may be, leaving room for the heading, warning and caption. */
const PRINT_PICTURE_MAX_HEIGHT_MM = 195;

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
  onPictureReady,
}: {
  /** The leg's name, as the page names it above the schedule. */
  legName: string;
  boatName: string | null;
  plan: Plan & { waypoints?: unknown; depth_plans?: unknown };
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
  const waypoints = planWaypoints(plan);
  const waypointRowsForPrint = waypointRows(waypoints);
  const plottedWaypoints = drawn === null ? [] : projectWaypoints(drawn, course, waypoints);
  const warning = depthWarning(plan);
  const frameOf = labels(course.length);
  const courseByFrame = new Map(frameOf.map((frame, index) => [frame, course[index]]));
  // A mark the camera left out of the picture is counted on the sheet (SCRUM-1098, SCRUM-1332).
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

      {warning === null ? null : (
        <p
          className="m-0 mb-2 border border-black px-2 py-1 text-[0.7rem] font-bold"
          data-testid="print-depth-warning"
        >
          ! {warning}
        </p>
      )}

      <section className="break-after-page" aria-label="The chart">
        <h2 className="mt-0 mb-1 text-[1rem]">The chart</h2>
        {drawn === null ? (
          <p className="m-0 max-w-[40rem] text-[0.75rem]" data-testid="print-picture-missing">
            {licence.reason ??
              "The chart could not be captured. Show the course on the chart and print again."}
          </p>
        ) : null}

        {/* The sheet carries the count of marks the picture leaves out (SCRUM-1098, SCRUM-1332):
            the warning and its button sit on screen beside the print button, and the paper copy
            says what its picture omits. */}
        {off > 0 ? (
          <p
            className="m-0 mb-2 border border-black px-2 py-1 text-[0.7rem]"
            data-testid="print-off-sheet"
          >
            {offSheetPrintedSentence(off, drawn?.marks.length ?? 0)}
          </p>
        ) : null}

        {/* The figure keeps its caption on one page (SCRUM-1387): break-inside avoid, and the
            picture's width is capped so a tall capture still fits under the heading. */}
        {drawn === null ? null : (
          <figure className="m-0 break-inside-avoid" data-testid="print-chart-figure">
            <div
              className="relative mx-auto overflow-hidden"
              data-testid="print-picture"
              style={{
                aspectRatio: `${drawn.width} / ${drawn.height}`,
                width: `min(100%, ${((PRINT_PICTURE_MAX_HEIGHT_MM * drawn.width) / drawn.height).toFixed(2)}mm)`,
              }}
            >
              <img
                className="block w-full"
                src={drawn.image}
                onLoad={onPictureReady}
                onError={onPictureReady}
                alt={`The planned track on the chart, from ${course[0]?.name ?? "the start"} to ${
                  course[course.length - 1]?.name ?? "the finish"
                }`}
              />
              {drawn.glyphs.map((glyph, index) => (
                <span
                  className="absolute -translate-x-1/2 -translate-y-1/2"
                  key={`glyph-${index}`}
                  style={{ left: `${glyph.x * 100}%`, top: `${glyph.y * 100}%` }}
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
              {drawn.sails.map((sail, index) => (
                <span
                  className="absolute -translate-x-1/2 -translate-y-[160%]"
                  key={`sail-${index}`}
                  style={{ left: `${sail.x * 100}%`, top: `${sail.y * 100}%` }}
                >
                  <span
                    className="whitespace-nowrap border border-black bg-white px-[0.15rem] text-[0.45rem]"
                    data-testid={`print-sail-${index}`}
                  >
                    ★ {sail.sail}
                  </span>
                </span>
              ))}
              {plottedWaypoints.map((waypoint) => (
                <span
                  className="absolute -translate-x-1/2 -translate-y-1/2"
                  key={`waypoint-${waypoint.id}`}
                  style={{ left: `${waypoint.x * 100}%`, top: `${waypoint.y * 100}%` }}
                >
                  <span
                    className="relative inline-flex items-center justify-center whitespace-nowrap border border-black bg-white px-[0.15rem] text-[0.45rem] font-bold"
                    data-testid={`print-waypoint-${waypoint.id}`}
                    data-kind={waypoint.kind}
                    data-user-moved={String(waypoint.user_moved)}
                    title={`${waypointKindLabel(waypoint.kind)} waypoint ${waypoint.id}${
                      waypoint.user_moved ? ", user moved, locked" : ""
                    }`}
                  >
                    {waypoint.kind === "sail_change" ? "★" : "●"} {waypoint.id}
                    {waypoint.user_moved ? <span aria-hidden="true">🔒</span> : null}
                  </span>
                </span>
              ))}
              {drawn.marks.map((mark) => (
                <span
                  className="absolute -translate-x-1/2 -translate-y-1/2"
                  key={mark.frame}
                  style={{ left: `${mark.x * 100}%`, top: `${mark.y * 100}%` }}
                  title={`${mark.frame} ${mark.name}`}
                >
                  <MarkSymbol
                    frame={mark.frame}
                    waypoint={courseByFrame.get(mark.frame)}
                    fallbackShape={mark.shape}
                    fallbackSide={mark.side}
                  />
                </span>
              ))}
            </div>
            <figcaption className="mt-1 text-[0.6rem]">
              {chartCredits(chart, overlays)}. The wind and current glyphs are the plan's own
              sampled readings.
            </figcaption>
          </figure>
        )}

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

      <section className="break-before-page" aria-label="Plan waypoints">
        <h2 className="mt-0 mb-1 text-[1rem]">Plan waypoints</h2>
        {waypointRowsForPrint.length === 0 ? (
          <p className="m-0 text-[0.7rem]">No plan waypoints.</p>
        ) : (
          <table
            className="w-full border-collapse text-[0.7rem]"
            data-testid="print-waypoints"
          >
            <thead>
              <tr>
                <th className="border border-black px-1 py-[0.15rem] text-left">Symbol</th>
                <th className="border border-black px-1 py-[0.15rem] text-left">ID</th>
                <th className="border border-black px-1 py-[0.15rem] text-left">Kind</th>
                <th className="border border-black px-1 py-[0.15rem] text-left">Position</th>
                <th className="border border-black px-1 py-[0.15rem] text-left">Lock</th>
              </tr>
            </thead>
            <tbody>
              {waypointRowsForPrint.map((row) => (
                <tr key={row.id}>
                  <td className="border border-black px-1 py-[0.1rem]">
                    {row.symbol === "star" ? "★" : "●"}
                  </td>
                  <td className="border border-black px-1 py-[0.1rem]">{row.id}</td>
                  <td className="border border-black px-1 py-[0.1rem]">{row.label}</td>
                  <td className="border border-black px-1 py-[0.1rem] tabular-nums">
                    {row.latitude}, {row.longitude}
                  </td>
                  <td className="border border-black px-1 py-[0.1rem]">
                    {row.lock ? "🔒 user-moved" : ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="break-before-page" aria-label="The plan's tables">
        <h2 className="mt-0 mb-1 text-[1rem]">The plan</h2>
        {/* The sheet draws the same schedule table the screen does; the weather provenance line
            left both for Show inputs on screen (SCRUM-1351). */}
        <Schedule
          plan={plan}
          units={units}
          bearings={bearings}
          onExport={() => undefined}
          actions={false}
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
