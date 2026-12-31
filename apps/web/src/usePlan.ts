// The plan and the route check (SCRUM-1008): one press checks the route and plans it, the schedule
// is reopened from its stored numbers, and the three files leave from the body the screen shows.
//
// The plan itself is page state — the map, the drawer and the print view all read it — so the page
// passes it in. The check, its findings and the clock's readings belong to this hook.

import { useMemo, useState } from "react";

import {
  type ConditionsSource,
  type Leg,
  type Plan,
  type PlanRequest,
  type PlannedLeg,
  type SavedPlan,
  describe,
  postJson,
} from "./api";
import { type ConditionInputs, changeMargin, startsAt } from "./conditions";
import {
  gpxFileName,
  marksAndWaypointsGpx,
  marksGpx,
  marksNameRoundingSide,
  saveTextFile,
  waypointsGpx,
} from "./gpxExport";
import { type PlanInputs, savedPlanInputs } from "./planInputs";
import {
  planRequestFor,
  replanRequest,
  savePlanExport,
  saveSavedPlanExport,
} from "./planRequest";
import { planSailChanges } from "./printing";
import type { ExportFormat } from "./Schedule";
import { boatAt, ribbonAt, timelineOf, trackOf } from "./timeline";
import type { Act } from "./useAct";
import { type ValidationReport, findingsOf } from "./validation";
import {
  addTrackWaypoint,
  dragWaypoints,
  hardWaypointsFor,
  pendingWaypointIds,
  planWaypoints,
  setWaypointUserMoved,
  toMarks,
  type PlanWaypoint,
  type Waypoint,
} from "./waypoints";

/** The page inputs a plan is made from, compared to say when they changed (SCRUM-1353). */
export type PageInputs = {
  courseId: number | null;
  boatId: number | null;
  polarId: number | null;
  start: string | null;
  margin: number;
  model: string;
};

export function samePageInputs(left: PageInputs, right: PageInputs): boolean {
  return (
    left.courseId === right.courseId &&
    left.boatId === right.boatId &&
    left.polarId === right.polarId &&
    left.start === right.start &&
    left.margin === right.margin &&
    left.model === right.model
  );
}

/** Before a plan exists, the map has no legs to draw; one shared empty array keeps the prop stable. */
const NO_LEGS: PlannedLeg[] = [];
/** And one for the route check, for the same reason: a new array would rebuild every marker. */
const NO_FINDINGS = [] as const;

export function usePlan({
  leg,
  course,
  courseId,
  boatId,
  polarId,
  conditions,
  windModel,
  act,
  onPlanned,
  onStoredCourse,
  plan,
  setPlan,
  cursor,
  setCursor,
  plannedWith,
  setPlannedWith,
  freshInputs,
  openSavedId,
  setOpenSavedId,
  showPlanCourse,
}: {
  leg: Leg | null;
  course: Waypoint[];
  /** The stored course the plan will name, when the crew chose one (SCRUM-766). */
  courseId: number | null;
  boatId: number | null;
  polarId: number | null;
  conditions: ConditionInputs;
  windModel: string;
  act: Act;
  /** Called when a plan comes back, so the shell can close the modal and show the results. */
  onPlanned: () => void;
  /** The page stored the marks: the plan names the course it stored. */
  onStoredCourse: (id: number) => void;
  plan: Plan | null;
  setPlan: (plan: Plan | null) => void;
  /** The minute the time cursor names, in seconds from the plan's start (SCRUM-843). */
  cursor: number | null;
  setCursor: (seconds: number | null) => void;
  plannedWith: PlanRequest | null;
  setPlannedWith: (request: PlanRequest | null) => void;
  /** The inputs of a fresh plan, captured when the plan comes back (SCRUM-1262). */
  freshInputs: (request: PlanRequest, plan: Plan) => PlanInputs;
  openSavedId: number | null;
  setOpenSavedId: (id: number | null) => void;
  /** A saved plan brings the marks it was made from. */
  showPlanCourse: (marks: Waypoint[], courseId: number) => void;
}) {
  // The route check's last answer, why it failed, and which finding the list has selected
  // (SCRUM-659). The chart owns the markers; this hook owns what they mean.
  // The answer carries the course it named: a report for marks that have changed since is still
  // shown, under a line saying it is for the marks as they were checked (SCRUM-885). A crew fixes a
  // finding and re-checks, so the list they are working from must not go out from under them.
  const [checked, setChecked] = useState<{ courseId: number; report: ValidationReport } | null>(
    null,
  );
  // The inputs the plan on screen was made with (SCRUM-1262): captured with the plan, or copied
  // from a saved plan's frozen inputs when it opens. Never read from the page while it shows.
  const [planInputs, setPlanInputs] = useState<PlanInputs | null>(null);
  // The planning-model note of an opened older saved plan (SCRUM-1487): shown inline at the top of
  // Plan Results while that plan is on screen, cleared when a fresh plan replaces it or it closes.
  const [modelNote, setModelNote] = useState<string | null>(null);
  // An opened saved plan's frozen weather source (SCRUM-1496), so the footer reads the saved
  // record only. Cleared when a fresh plan or a replan replaces it.
  const [savedSource, setSavedSource] = useState<ConditionsSource | null>(null);
  // The name of the saved plan on screen, for its download file names (SCRUM-1491).
  const [savedName, setSavedName] = useState<string | null>(null);
  // The page inputs at the moment the plan on screen was set or opened (SCRUM-1353): a later
  // change makes the panel say the plan no longer fits the current inputs.
  const [pageInputsAtPlan, setPageInputsAtPlan] = useState<PageInputs | null>(null);
  const pageInputsNow = (courseIdNow: number | null): PageInputs => ({
    courseId: courseIdNow,
    boatId,
    polarId,
    start:
      conditions.startDate.trim() !== "" && conditions.startTime.trim() !== ""
        ? startsAt(conditions.startDate, conditions.startTime)
        : null,
    margin: changeMargin(conditions),
    model: windModel,
  });
  const [checkFailure, setCheckFailure] = useState<string | null>(null);
  // The Plan Setup notice when no water current station reaches the course (SCRUM-1373): the press
  // shows it and sends no plan request. It is kept with the marks it was found for, so an edited
  // course does not keep a stale notice.
  const courseKey = course.map((mark) => `${mark.latitude},${mark.longitude}`).join("|");
  const [coverageNotice, setCoverageNotice] = useState<{ key: string; notice: string } | null>(
    null,
  );
  const [checking, setChecking] = useState(false);
  const [selectedFinding, setSelectedFinding] = useState<number | null>(null);
  const [focusPoint, setFocusPoint] = useState<{
    latitude: number;
    longitude: number;
    token: number;
  } | null>(null);
  // The waypoint edits not yet sent (SCRUM-1422): a track-line click adds a locked user waypoint, a
  // drag moves and locks the dragged waypoints, and the dialog's checkbox releases a lock. They
  // show on the chart at once and clear when a plan replaces the one they were made against.
  // The draft is kept with the plan it was made against: a new plan answers from its own waypoints.
  const [waypointDraft, setWaypointDraft] = useState<{
    plan: Plan | null;
    waypoints: PlanWaypoint[];
  } | null>(null);
  // User waypoint ids deleted from the draft (SCRUM-1468): a deleted id stays reserved for the next
  // user waypoint until the next Replan replaces the plan.
  const [removedDraft, setRemovedDraft] = useState<{ plan: Plan | null; ids: string[] } | null>(
    null,
  );
  const removedIds = removedDraft !== null && removedDraft.plan === plan ? removedDraft.ids : [];
  const [replanning, setReplanning] = useState(false);
  const baseWaypoints = useMemo(() => planWaypoints(plan), [plan]);
  const waypoints =
    waypointDraft !== null && waypointDraft.plan === plan ? waypointDraft.waypoints : baseWaypoints;
  const keepDraft = (next: PlanWaypoint[]) => setWaypointDraft({ plan, waypoints: next });
  const pendingWaypoints = useMemo(
    () => pendingWaypointIds(baseWaypoints, waypoints),
    [baseWaypoints, waypoints],
  );

  const planLeg = (saveAs = false) =>
    act(async () => {
      if (leg === null || boatId === null || polarId === null) {
        throw new Error("The leg needs a boat and its polar set before it can be planned.");
      }
      if (course.length < 2) {
        throw new Error("A course needs at least two marks before it can be planned.");
      }
      const positions = course.map((mark) => ({
        latitude: mark.latitude,
        longitude: mark.longitude,
      }));
      // The pre-plan coverage check (SCRUM-1373): no current station in range shows the notice in
      // Plan Setup and sends no plan request. Wind still blocks a plan through the plan endpoint.
      const coverage = await postJson<{ notice: string | null }>("/api/v1/water-coverage", {
        positions,
      });
      if (coverage.notice !== null) {
        setCoverageNotice({ key: courseKey, notice: coverage.notice });
        return;
      }
      setCoverageNotice(null);
      // A course chosen from the leg's list needs no copy: the plan names it. Anything else is the
      // crew's own marks, stored as a course first.
      let chosenId = courseId;
      if (chosenId === null) {
        // Marks are sent with their index: the drawn order is the order they are sailed in.
        const saved = await postJson<{ id: number }>(`/api/v1/legs/${leg.id}/courses`, {
          marks: toMarks(course).map((mark, position) => ({
            ...mark,
            position,
          })),
        });
        chosenId = saved.id;
        onStoredCourse(saved.id);
      }
      const body: PlanRequest = planRequestFor({
        courseId: chosenId,
        boatId,
        polarId,
        conditions,
        windModel,
      });
      // The check is the first step of the one press (SCRUM-906, decision in SCRUM-913). Its
      // findings stay on the chart beside the marks they name and do not stop the plan
      // (SCRUM-1284): a leg the water blocks comes back as a gap (SCRUM-1105), and only a refusal
      // from the plan endpoint stops the press.
      setChecking(true);
      setCheckFailure(null);
      let checkedNow: ValidationReport;
      try {
        checkedNow = await postJson<ValidationReport>(`/api/v1/legs/${leg.id}/validation`, {
          course_id: chosenId,
          positions,
        });
      } finally {
        setChecking(false);
      }
      setChecked({ courseId: chosenId, report: checkedNow });
      setSelectedFinding(null);
      setFocusPoint(null);
      const answer = await postJson<Plan>(`/api/v1/legs/${leg.id}/plans`, body);
      setPlan(answer);
      setCursor(0);
      setPlannedWith(body);
      setPlanInputs(freshInputs(body, answer));
      setPageInputsAtPlan(pageInputsNow(chosenId));
      // A fresh evaluation is not the saved plan that was on screen a moment ago.
      setOpenSavedId(null);
      setSavedSource(null);
      setSavedName(null);
      setModelNote(null);
      // Save as in the mark-move alert (SCRUM-1422): the solved plan is also kept as a new saved
      // plan, named by the server for its start, and becomes the saved plan on screen.
      if (saveAs) {
        const saved = await postJson<SavedPlan>(`/api/v1/legs/${leg.id}/plans/saved`, {
          name: null,
          request: body,
        });
        setPlan(saved.plan);
        setPlannedWith(saved.inputs.request);
        setPlanInputs(savedPlanInputs(saved.inputs));
        setOpenSavedId(saved.id);
        setSavedSource(saved.inputs.conditions_source ?? null);
        setSavedName(saved.name);
        setModelNote(null);
      }
      // The plan is the point of the modal: closing it reveals the schedule in the drawer.
      onPlanned();
    });

  const exportPlan = (
    format: ExportFormat,
    report?: (message: string | null) => void,
    note?: (message: string | null) => void,
  ) =>
    act(async () => {
      note?.(null);
      const name = savedName ?? leg?.name ?? "plan";
      // The course files are built in the page from the marks and waypoints on screen (SCRUM-1491).
      if (format === "marks" || format === "waypoints" || format === "marks-waypoints") {
        const hasMarks = course.length > 0;
        const hasWaypoints = waypoints.length > 0;
        const noSide = "No mark names a rounding side. The file continues as marks with no side.";
        if (format === "marks") {
          if (!hasMarks) {
            report?.("There are no marks on the chart to download.");
            return;
          }
          report?.(null);
          saveTextFile(gpxFileName(name, "marks"), marksGpx(course), "application/gpx+xml");
          if (!marksNameRoundingSide(course)) {
            note?.(noSide);
          }
          return;
        }
        if (format === "waypoints") {
          if (!hasWaypoints) {
            report?.("This plan has no waypoints on the screen. Nothing was downloaded.");
            return;
          }
          report?.(null);
          saveTextFile(
            gpxFileName(name, "waypoints"),
            waypointsGpx(waypoints, name),
            "application/gpx+xml",
          );
          return;
        }
        if (!hasMarks && !hasWaypoints) {
          report?.("There are no marks or waypoints on the screen. Nothing was downloaded.");
          return;
        }
        report?.(null);
        saveTextFile(
          gpxFileName(name, "marks-waypoints"),
          marksAndWaypointsGpx(course, waypoints, name),
          "application/gpx+xml",
        );
        if (hasMarks && !marksNameRoundingSide(course)) {
          note?.(noSide);
        }
        return;
      }
      // Planned route is the server's plan GPX, under the new name pattern (SCRUM-1491).
      if (format === "planned-route") {
        if (plan === null || leg === null || plannedWith === null) {
          report?.(
            "A planned route is not on the screen. Please plan a route or select a saved route plan.",
          );
          return;
        }
        report?.(null);
        if (openSavedId !== null) {
          await saveSavedPlanExport(openSavedId, "gpx", gpxFileName(name, "planned-route"));
          return;
        }
        await savePlanExport(leg, plannedWith, "gpx", gpxFileName(name, "planned-route"));
        return;
      }
      // CSV keeps today's content and file name; an opened saved plan renders its stored numbers.
      report?.(null);
      if (openSavedId !== null) {
        await saveSavedPlanExport(openSavedId, format);
        return;
      }
      if (leg === null || plannedWith === null) {
        return;
      }
      await savePlanExport(leg, plannedWith, format);
    }, report);

  /**
   * Reopen a saved plan: its frozen schedule goes on screen with the course it was planned from.
   *
   * The conditions form is left alone on purpose: editing the marks and planning again is how a
   * crew changes a plan, and it makes a new one. This plan keeps the numbers it was saved with,
   * and its exports render those numbers.
   */
  const openSavedPlan = (saved: SavedPlan) => {
    setPlan(saved.plan);
    setPlannedWith(saved.inputs.request);
    setPlanInputs(savedPlanInputs(saved.inputs));
    setPageInputsAtPlan(pageInputsNow(saved.inputs.request.course_id));
    setOpenSavedId(saved.id);
    setSavedSource(saved.inputs.conditions_source ?? null);
    setSavedName(saved.name);
    setModelNote(saved.model_note ?? null);
    showPlanCourse(
      saved.inputs.marks.map((mark) => ({
        name: mark.name,
        latitude: mark.latitude,
        longitude: mark.longitude,
        ...(mark.rounding === "port" || mark.rounding === "starboard"
          ? { rounding: mark.rounding }
          : {}),
        // The mark's note travels with a saved plan's course (SCRUM-758).
        ...(mark.note ? { note: mark.note } : {}),
      })),
      saved.inputs.request.course_id,
    );
    setCursor(0);
    onPlanned();
  };

  // The plan's own clock, its boat and the few readings behind it. All three are derived from the
  // plan and the drawn course, so a scrub is arithmetic: no request, no second copy of the weather.
  const readings = useMemo(() => (plan === null ? [] : timelineOf(plan, course)), [plan, course]);
  // The line the chart draws (SCRUM-921): the route the plan solved when it has one, so the boat
  // walks the water rather than a chord between the marks.
  const track = useMemo(() => trackOf(course, plan?.legs ?? NO_LEGS), [course, plan]);
  const boat = useMemo(
    () => (cursor === null ? null : boatAt(track, readings, cursor)),
    [track, readings, cursor],
  );
  const ribbon = useMemo(
    () => (cursor === null ? [] : ribbonAt(readings, cursor)),
    [readings, cursor],
  );
  // The legs where the sail changes, for the printed picture and its list.
  const printChanges = useMemo(
    () => (plan === null ? [] : planSailChanges(plan, readings)),
    [plan, readings],
  );

  // Why Check cannot be pressed, in the words of what is missing. Marks that are drawn but not yet
  // stored are no longer a reason: Check stores them, so a crew can fix a finding and re-check.
  const checkBlocker =
    leg === null
      ? "Save the race before the route can be checked."
      : course.length < 2
        ? "Draw at least two marks before the route can be checked."
        : null;
  const validation = checked === null ? null : checked.report;
  // The answer is for another course than the one on screen: the marks moved after the check.
  const checkStale = checked !== null && checked.courseId !== courseId;
  const findings = useMemo(
    () => (validation === null ? NO_FINDINGS : findingsOf(validation)),
    [validation],
  );

  /**
   * Ask the API about the route on screen. A check names a stored course, so marks edited since the
   * last one are stored first, with the POST planning makes (SCRUM-885): a crew that fixes a finding
   * presses Check again instead of planning the leg or picking a stored course to get there.
   *
   * The last answer stays on screen while the request is out, and a refusal keeps it: a failed
   * check must not throw away the list the crew is working from.
   */
  const checkRoute = () =>
    act(async () => {
      if (leg === null || course.length < 2) {
        return;
      }
      const positions = course.map((mark) => ({
        latitude: mark.latitude,
        longitude: mark.longitude,
      }));
      setChecking(true);
      setCheckFailure(null);
      try {
        let chosenId = courseId;
        if (chosenId === null) {
          // Marks are sent with their index: the drawn order is the order they are sailed in.
          const saved = await postJson<{ id: number }>(`/api/v1/legs/${leg.id}/courses`, {
            marks: toMarks(course).map((mark, position) => ({
              ...mark,
              position,
            })),
          });
          chosenId = saved.id;
          onStoredCourse(saved.id);
        }
        const report = await postJson<ValidationReport>(`/api/v1/legs/${leg.id}/validation`, {
          course_id: chosenId,
          positions,
          // The plan's waypoints travel with the check so a waypoint inside a polygon is anchored
          // to its own id (SCRUM-1421).
          ...(plan === null ? {} : { waypoints: planWaypoints(plan) }),
        });
        setChecked({ courseId: chosenId, report });
        // A new answer is a new list: nothing in the old one stays selected.
        setSelectedFinding(null);
        setFocusPoint(null);
      } catch (reason) {
        setCheckFailure(describe(reason));
      } finally {
        setChecking(false);
      }
    });

  // The waypoint interactions (SCRUM-1422): each changes the draft only, never the plan; the
  // Replan press is what asks the planner to solve through the user-moved waypoints in track order.
  const moveWaypointSelection = (ids: readonly string[], dLatitude: number, dLongitude: number) =>
    keepDraft(dragWaypoints(waypoints, ids, dLatitude, dLongitude));
  const addWaypointOnTrack = (latitude: number, longitude: number) =>
    keepDraft(addTrackWaypoint(waypoints, latitude, longitude, removedIds));
  const lockWaypoint = (id: string, userMoved: boolean) =>
    keepDraft(setWaypointUserMoved(waypoints, id, userMoved));
  // A waypoint converted to a mark leaves the draft until the conversion is saved or cancelled
  // (SCRUM-1466); Cancel puts it back in track order.
  const removeWaypointFromDraft = (id: string) => {
    keepDraft(waypoints.filter((waypoint) => waypoint.id !== id));
    if (!removedIds.includes(id)) {
      setRemovedDraft({ plan, ids: [...removedIds, id] });
    }
  };
  const restoreWaypointToDraft = (restored: PlanWaypoint) => {
    keepDraft(
      [...waypoints.filter((waypoint) => waypoint.id !== restored.id), restored].sort(
        (left, right) => left.order - right.order,
      ),
    );
    const ids = removedIds.filter((id) => id !== restored.id);
    setRemovedDraft(ids.length === 0 ? null : { plan, ids });
  };
  const replan = () =>
    act(async () => {
      if (leg === null || plannedWith === null) {
        return;
      }
      setReplanning(true);
      try {
        const body = replanRequest(plannedWith, hardWaypointsFor(waypoints, track));
        const answer = await postJson<Plan>(`/api/v1/legs/${leg.id}/plans`, body);
        setPlan(answer);
        setCursor(0);
        setPlannedWith(body);
        setPlanInputs(freshInputs(body, answer));
        setPageInputsAtPlan(pageInputsNow(courseId));
        // A replan solves a new plan: it is not the saved plan that was on screen a moment ago.
        setOpenSavedId(null);
        setSavedSource(null);
        setSavedName(null);
        setModelNote(null);
      } finally {
        setReplanning(false);
      }
    });

  return {
    waypoints,
    pendingWaypoints,
    replanning,
    dragWaypoints: moveWaypointSelection,
    addTrackWaypoint: addWaypointOnTrack,
    setWaypointLock: lockWaypoint,
    removeWaypoint: removeWaypointFromDraft,
    restoreWaypoint: restoreWaypointToDraft,
    replan,
    checked,
    validation,
    findings,
    checkFailure,
    coverageNotice:
      coverageNotice !== null && coverageNotice.key === courseKey ? coverageNotice.notice : null,
    checking,
    checkStale,
    checkBlocker,
    selectedFinding,
    setSelectedFinding,
    focusPoint,
    setFocusPoint,
    readings,
    track,
    boat,
    ribbon,
    printChanges,
    planInputs,
    savedSource,
    modelNote,
    pageInputsAtPlan,
    planLeg,
    exportPlan,
    openSavedPlan,
    checkRoute,
  };
}
