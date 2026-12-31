// The chart the run page is drawn on (SCRUM-1008): the course, the overlays, the readout for the
// hour the time bar names, the route check's list and the plan's clock. The page still owns the
// state; this component says where each part goes.

import { type RefObject, useState } from "react";

import type { ConditionsReport, Plan, PlannedLeg } from "./api";
import type { Bearings } from "./bearings";
import { ChartReadout } from "./ChartReadout";
import { REPLAN_BAR_TOP_REM } from "./chartConditions";
import type { CaptureChart } from "./printing";
import { PlanTimeline } from "./PlanTimeline";
import { ValidationPanel } from "./ValidationPanel";
import { CourseMap } from "./CourseMap";
import { MarkMoveAlert } from "./MarkModal";
import type { ChartBaseId, ChartOverlayId } from "./chartSources";
import type { Units } from "./units";
import { useChartReadout } from "./useChartReadout";
import type { useCourse } from "./useCourse";
import type { usePlan } from "./usePlan";
import type { CameraFacts } from "./versionInfo";
import type { GridBox, WeatherGrid, WeatherLayers } from "./weatherGrid";
import { checkMissingLine, moveTarget } from "./validation";
import {
  addWaypoint,
  labels,
  markIndexIn,
  moveWaypoint,
  removeWaypoint,
  type PlanWaypoint,
  type Waypoint,
} from "./waypoints";

/** Before a plan exists, the map has no legs to draw; one shared empty array keeps the prop stable. */
const NO_LEGS: PlannedLeg[] = [];

export function RunChart({
  chart,
  overlays,
  units,
  bearings,
  course,
  plan,
  planState,
  readout,
  cursor,
  setCursor,
  capture,
  stepLabel,
  openedHour,
  placeFocus,
  onCamera,
  onOffView,
  glyphSource,
  report,
  panelInset,
  panelOpen,
  showSails,
  savedPlan = false,
  weatherGrid = null,
  weatherLayers,
  onBounds,
  planHour = null,
}: {
  chart: ChartBaseId;
  overlays: readonly ChartOverlayId[];
  units: Units;
  bearings: Bearings;
  course: ReturnType<typeof useCourse>;
  plan: Plan | null;
  planState: ReturnType<typeof usePlan>;
  readout: ReturnType<typeof useChartReadout>;
  cursor: number | null;
  setCursor: (seconds: number | null) => void;
  capture: RefObject<CaptureChart | null>;
  stepLabel: string;
  openedHour?: string;
  placeFocus: {
    latitude: number;
    longitude: number;
    label: string;
    detail: string;
    token: number;
  } | null;
  onCamera: (camera: CameraFacts) => void;
  /** How many marks the camera has left off the chart (SCRUM-1332). */
  onOffView?: (off: number, total: number) => void;
  /** Where the plan's sampled wind and current came from, for the legend (SCRUM-680). */
  glyphSource: string;
  /** The fetched report, for the clock's glyph legend. */
  report: ConditionsReport | null;
  /** The drawer's width, so a fit keeps every mark clear of it (SCRUM-1039). */
  panelInset: number;
  /** Whether the drawer is open, so the check's list can step aside for it. */
  panelOpen: boolean;
  /** Whether the chart draws the plan's sail-change chips (SCRUM-1351): the page owns the switch. */
  showSails: boolean;
  /** True while an opened saved plan is on screen: the time cursor card hides its weather rows and
   * note (SCRUM-1498). */
  savedPlan?: boolean;
  /** The weather grid the chart draws: the plan's saved weather or the live model (SCRUM-1269). */
  weatherGrid?: WeatherGrid | null;
  /** Which weather layers to draw, set in Settings (SCRUM-1269). */
  weatherLayers?: WeatherLayers;
  /** The settled chart box, so the page can fetch the grid for it (SCRUM-1269). */
  onBounds?: (box: GridBox) => void;
  /** The plan's own start hour (SCRUM-1464): the Route check reads the series at this hour, not the map hour. */
  planHour?: string | null;
}) {
  const marks = course.course;
  const replanPending = plan !== null && planState.pendingWaypoints.length > 0;
  // A plan exists: the Route check names missing wind/current only when the plan's own hour lacks
  // them (SCRUM-1464); with no plan the map hour is the only hour there is.
  const planReadout = useChartReadout({
    shownAt: planHour ?? undefined,
    course: marks,
    enabled: plan !== null && planHour !== null,
  });
  const checkMissing = checkMissingLine(
    plan !== null,
    planHour,
    planReadout.chartError,
    readout.chartError,
  );
  const validationShown =
    marks.length > 0 &&
    (planState.validation !== null || planState.checkFailure !== null || planState.checking);
  // Room the floating cards and bars leave for the fit (SCRUM-1457).
  const fitRoom = {
    top: 72,
    bottom: plan !== null ? 160 : 64,
    left: validationShown ? 380 : 24,
    right: 340,
  };
  // The mark a drag just moved, while the course-change alert is open (SCRUM-1422): the mark has
  // already followed the pointer, and Cancel puts it back where it was.
  const [markMoved, setMarkMoved] = useState<{
    index: number;
    from: Waypoint;
  } | null>(null);
  // Move waypoint on a finding (SCRUM-1421): a mark finding starts a mark move, and a waypoint or
  // leg finding selects its waypoint. The token makes a second press on the same row act again.
  const [markMove, setMarkMove] = useState<{ index: number; token: number } | null>(null);
  const [chosenWaypoint, setChosenWaypoint] = useState<{ id: string; token: number } | null>(null);
  // A waypoint converted to a mark (SCRUM-1466): the course changed, so the same alert as a mark
  // move asks before the plan is lost; Cancel restores the mark and the waypoint.
  const [converted, setConverted] = useState<{
    mark: Waypoint;
    waypoint: PlanWaypoint;
  } | null>(null);
  const pickFinding = (finding: Parameters<typeof moveTarget>[0], move: boolean) => {
    const target = moveTarget(finding, marks, planState.waypoints);
    if (target === null) {
      course.setSelectedMark(markIndexIn(finding.waypoint, marks.length));
      planState.setFocusPoint({
        latitude: finding.latitude,
        longitude: finding.longitude,
        token: Date.now(),
      });
      return;
    }
    if (target.kind === "mark") {
      course.setSelectedMark(target.index);
      if (move) {
        course.setEditingMark(null);
        setChosenWaypoint(null);
        setMarkMove({ index: target.index, token: Date.now() });
      }
      planState.setFocusPoint({
        latitude: finding.latitude,
        longitude: finding.longitude,
        token: Date.now(),
      });
      return;
    }
    course.setSelectedMark(null);
    setMarkMove(null);
    setChosenWaypoint({ id: target.id, token: Date.now() });
    const waypoint = planState.waypoints.find((entry) => entry.id === target.id);
    planState.setFocusPoint({
      latitude: waypoint?.latitude ?? finding.latitude,
      longitude: waypoint?.longitude ?? finding.longitude,
      token: Date.now(),
    });
  };
  return (
    <>
      {/* The chart is the page: the chrome floats over it, and the panels sit in the drawer. */}
      <div className="fixed inset-0 z-0 print:hidden" role="group" aria-label="Course chart">
        <CourseMap
          course={marks}
          chart={chart}
          overlays={overlays}
          legs={plan?.legs ?? NO_LEGS}
          glyphSource={glyphSource}
          fitToken={course.fitToken}
          fitRoom={fitRoom}
          planFitToken={plan === null ? null : plan}
          panelInset={panelInset}
          panelOpen={panelOpen}
          boat={planState.boat}
          ribbon={planState.ribbon}
          captureRef={capture}
          showSails={showSails}
          weatherGrid={weatherGrid}
          weatherLayers={weatherLayers}
          onBounds={onBounds}
          sailChanges={planState.printChanges}
          waypoints={planState.waypoints}
          pendingWaypoints={planState.pendingWaypoints}
          onWaypointDrag={planState.dragWaypoints}
          onWaypointLock={planState.setWaypointLock}
          onChartClick={plan !== null ? planState.addTrackWaypoint : undefined}
          onConvertWaypoint={(waypoint) => {
            const mark: Waypoint = {
              name: `Mark ${marks.length + 1}`,
              latitude: Number(waypoint.latitude.toFixed(5)),
              longitude: Number(waypoint.longitude.toFixed(5)),
            };
            course.changeCourse(addWaypoint(marks, mark));
            planState.removeWaypoint(waypoint.id);
            setConverted({ mark, waypoint });
          }}
          onDeleteWaypoint={(waypoint) => planState.removeWaypoint(waypoint.id)}
          moveMark={markMove}
          chosenWaypoint={chosenWaypoint}
          onOffView={onOffView}
          onCentre={(latitude, longitude, zoom) => {
            readout.setCentre([longitude, latitude]);
            // The copied triage block names the chart's zoom and centre (SCRUM-1091, SCRUM-680);
            // they are reported to the page rather than read from the map, which owns the camera.
            onCamera({ zoom: Number(zoom.toFixed(1)), latitude, longitude });
          }}
          selected={course.selectedMark}
          onSelect={course.setSelectedMark}
          editing={course.editingMark}
          onEditMark={course.setEditingMark}
          onEdit={(index, change) => course.changeCourse(moveWaypoint(marks, index, change))}
          onDelete={(index) => course.changeCourse(removeWaypoint(marks, index))}
          onMove={(index, latitude, longitude) => {
            const from = marks[index];
            setMarkMove(null);
            course.changeCourse(
              moveWaypoint(marks, index, {
                latitude: Number(latitude.toFixed(5)),
                longitude: Number(longitude.toFixed(5)),
              }),
            );
            // A mark drag changes the course itself, so a plan on screen asks before it is lost
            // (SCRUM-1422). A waypoint drag and a track-line click never ask.
            if (plan !== null && from !== undefined) {
              setMarkMoved({ index, from });
            }
          }}
          findings={planState.findings}
          staleFindings={planState.checkStale}
          selectedFinding={planState.selectedFinding}
          onSelectFinding={planState.setSelectedFinding}
          focus={placeFocus ?? planState.focusPoint}
        />
      </div>

      {/*
        What the chart is showing, at the hour the time bar names (SCRUM-738): the readout is there
        before a plan exists and stays there after one, because it answers a different question.
      */}
      {marks.length >= 2 ? (
        <ChartReadout
          reading={readout.reading}
          at={readout.hour}
          start={openedHour ?? readout.openedAt}
          step={stepLabel}
          latitude={readout.placeLatitude}
          longitude={readout.placeLongitude}
          place={readout.placeName}
          waveNote={readout.waveNote}
          error={readout.chartError}
          units={units}
          bearings={bearings}
          retrying={readout.chartTrying}
          onRetry={readout.retry}
          panelOpen={panelOpen}
          panelWidth={panelInset}
          belowReplanBar={replanPending}
        />
      ) : null}

      {/*
        The route check's findings, beside the chart they mark (SCRUM-659). The list selects a
        finding and centres it; the list and the markers read one order, `findingsOf`.
      */}
      {marks.length === 0 || !validationShown ? null : (
        <ValidationPanel
          report={planState.validation}
          // The findings name the marks with no side; the page holds the course, so it names the
          // marks that do carry one, in one sentence (SCRUM-965).
          rounding={marks.flatMap((mark, index) =>
            mark.rounding === "port" || mark.rounding === "starboard"
              ? [{ waypoint: labels(marks.length)[index], side: mark.rounding }]
              : [],
          )}
          error={planState.checkFailure}
          // The check holds no wind or current series (SCRUM-944); the page does, so it names the
          // ones it could not read for this hour rather than letting the plan read as complete.
          missing={checkMissing}
          busy={planState.checking}
          blocked={planState.checkBlocker}
          stale={planState.checkStale}
          selected={planState.selectedFinding}
          onCheck={() => void planState.checkRoute()}
          onSelect={(finding, index) => {
            planState.setSelectedFinding(index);
            // The row selects the object it is anchored to, so the next drag or arrow key acts on
            // it instead of the crew hunting for it under the marker (SCRUM-927, SCRUM-1421).
            pickFinding(finding, false);
          }}
          onMove={(finding, index) => {
            planState.setSelectedFinding(index);
            pickFinding(finding, true);
          }}
        />
      )}

      {/*
        The plan's clock sits on the chart, where the boat it moves is (SCRUM-843). It is only there
        once a plan exists: before that there are no minutes to scrub and no samples to read.
      */}
      {plan !== null && cursor !== null && planState.readings.length > 0 ? (
        <PlanTimeline
          plan={plan}
          readings={planState.readings}
          seconds={cursor}
          onChange={setCursor}
          report={report}
          units={units}
          hideWeather={savedPlan}
        />
      ) : null}

      {/* Waypoint edits wait for the crew's Replan press (SCRUM-1422): nothing asks the planner
          until then, and the pending waypoints are ringed on the chart. With no edits pending the
          bar is not on screen at all (SCRUM-1458). */}
      {plan !== null && planState.pendingWaypoints.length > 0 ? (
        <ReplanBar
          pending={planState.pendingWaypoints.length}
          replanning={planState.replanning}
          onReplan={() => void planState.replan()}
          panelOpen={panelOpen}
          panelWidth={panelInset}
        />
      ) : null}

      {converted !== null ? (
        <MarkMoveAlert
          onSave={() => {
            setConverted(null);
            void planState.planLeg();
          }}
          onSaveAs={() => {
            setConverted(null);
            void planState.planLeg(true);
          }}
          onCancel={() => {
            const { waypoint } = converted;
            setConverted(null);
            course.changeCourse(removeWaypoint(course.course, course.course.length - 1));
            planState.restoreWaypoint(waypoint);
          }}
        />
      ) : null}

      {/* A mark drag on a plan asks before the changed course is planned again (SCRUM-1422). */}
      {markMoved !== null ? (
        <MarkMoveAlert
          onSave={() => {
            setMarkMoved(null);
            void planState.planLeg();
          }}
          onSaveAs={() => {
            setMarkMoved(null);
            void planState.planLeg(true);
          }}
          onCancel={() => {
            const { index, from } = markMoved;
            setMarkMoved(null);
            course.changeCourse(moveWaypoint(course.course, index, from));
          }}
        />
      ) : null}
    </>
  );
}

/** The Replan control on the chart while a plan exists (SCRUM-1422). */
export function ReplanBar({
  pending,
  replanning,
  onReplan,
  panelOpen = false,
  panelWidth = 0,
}: {
  /** How many waypoints differ from the plan on screen: added, moved or unlocked since it was made. */
  pending: number;
  /** True while the replan request is out. */
  replanning: boolean;
  onReplan: () => void;
  /** The open drawer's width, so the bar sits at the centre of the visible chart (SCRUM-1457). */
  panelOpen?: boolean;
  panelWidth?: number;
}) {
  // No pending edits means no bar (SCRUM-1458): the page does not render it, and this guard keeps
  // a direct caller from drawing a zero-pending bar.
  if (pending === 0) {
    return null;
  }
  const line =
    pending === 1
      ? "1 waypoint edit is pending until you press Replan."
      : `${pending} waypoint edits are pending until you press Replan.`;
  return (
    <div
      className="fixed z-[2] flex -translate-x-1/2 items-center gap-3 rounded-xl border border-hairline bg-chart-list px-3 py-2 text-[0.78rem] text-ink shadow-lg print:hidden"
      style={{
        top: `${REPLAN_BAR_TOP_REM}rem`,
        left: panelOpen ? `calc((100% - ${panelWidth}px) / 2)` : "50%",
      }}
      role="group"
      aria-label="Replan"
      data-testid="replan-bar"
    >
      <span data-testid="replan-pending">{line}</span>
      <button
        type="button"
        className="shrink-0 cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
        data-testid="replan-plan"
        disabled={replanning}
        onClick={onReplan}
      >
        Replan
      </button>
    </div>
  );
}
