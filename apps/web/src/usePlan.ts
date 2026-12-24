// The plan and the route check (SCRUM-1008): one press checks the route and plans it, the schedule
// is reopened from its stored numbers, and the three files leave from the body the screen shows.
//
// The plan itself is page state — the map, the drawer and the print view all read it — so the page
// passes it in. The check, its findings and the clock's readings belong to this hook.

import { useMemo, useState } from "react";

import {
  type Leg,
  type Plan,
  type PlanRequest,
  type PlannedLeg,
  type SavedPlan,
  describe,
  postJson,
} from "./api";
import type { ConditionInputs } from "./conditions";
import { type PlanInputs, savedPlanInputs } from "./planInputs";
import { planRequestFor, savePlanExport, saveSavedPlanExport } from "./planRequest";
import { planSailChanges } from "./printing";
import type { ExportFormat } from "./Schedule";
import { boatAt, ribbonAt, timelineOf, trackOf } from "./timeline";
import type { Act } from "./useAct";
import { type ValidationReport, findingsOf } from "./validation";
import { markIndexIn, toMarks, type Waypoint } from "./waypoints";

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
  routed,
  act,
  onPlanned,
  onStoredCourse,
  onPickMark,
  plan,
  setPlan,
  cursor,
  setCursor,
  plannedWith,
  setPlannedWith,
  freshInputs,
  openSavedId,
  setOpenSavedId,
  onRouteChoice,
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
  routed: boolean;
  act: Act;
  /** Called when a plan comes back, so the shell can close the modal and show the results. */
  onPlanned: () => void;
  /** The page stored the marks: the plan names the course it stored. */
  onStoredCourse: (id: number) => void;
  /** The zoom picks the mark a finding names (SCRUM-927). */
  onPickMark: (index: number | null) => void;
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
  /** The saved plan's own route choice, so its export body is the one it was saved with. */
  onRouteChoice: (routed: boolean) => void;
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
  const [checkFailure, setCheckFailure] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [selectedFinding, setSelectedFinding] = useState<number | null>(null);
  const [focusPoint, setFocusPoint] = useState<{
    latitude: number;
    longitude: number;
    token: number;
  } | null>(null);

  const planLeg = () =>
    act(async () => {
      if (leg === null || boatId === null || polarId === null) {
        throw new Error("The leg needs a boat and its polar set before it can be planned.");
      }
      if (course.length < 2) {
        throw new Error("A course needs at least two marks before it can be planned.");
      }
      // A course chosen from the leg's list needs no copy: the plan names it. Anything else is the
      // crew's own marks, stored as a verified course first.
      let chosenId = courseId;
      if (chosenId === null) {
        // Marks are sent with their index: the drawn order is the order they are sailed in.
        const saved = await postJson<{ id: number }>(`/api/v1/legs/${leg.id}/courses`, {
          kind: "verified",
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
        routed,
      });
      // The check is the first step of the one press (SCRUM-906, decision in SCRUM-913): a route the
      // check refuses is not planned, and the findings stay on screen beside the marks they name.
      const positions = course.map((mark) => ({
        latitude: mark.latitude,
        longitude: mark.longitude,
      }));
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
      if (checkedNow.blocking.length > 0) {
        // A refused route offers the way to fix it (SCRUM-937): the first blocking finding — the
        // order the panel shows — is selected, its mark is picked, and the chart flies there, so the
        // crew lands on the row and the water it names instead of hunting for them.
        const first = checkedNow.blocking[0];
        if (first !== undefined) {
          setSelectedFinding(0);
          onPickMark(markIndexIn(first.waypoint, course.length));
          setFocusPoint({
            latitude: first.latitude,
            longitude: first.longitude,
            token: Date.now(),
          });
        }
        return;
      }
      const answer = await postJson<Plan>(`/api/v1/legs/${leg.id}/plans`, body);
      setPlan(answer);
      setCursor(0);
      setPlannedWith(body);
      setPlanInputs(freshInputs(body, answer));
      // A fresh evaluation is not the saved plan that was on screen a moment ago.
      setOpenSavedId(null);
      // The plan is the point of the modal: closing it reveals the schedule in the drawer.
      onPlanned();
    });

  const exportPlan = (format: ExportFormat) =>
    act(async () => {
      // An opened saved plan exports its stored numbers, not a new evaluation of its request.
      if (openSavedId !== null) {
        await saveSavedPlanExport(openSavedId, format);
        return;
      }
      if (leg === null || plannedWith === null) {
        return;
      }
      await savePlanExport(leg, plannedWith, format);
    });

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
    setOpenSavedId(saved.id);
    onRouteChoice(saved.inputs.route);
    showPlanCourse(
      saved.inputs.marks.map((mark) => ({
        name: mark.name,
        latitude: mark.latitude,
        longitude: mark.longitude,
        ...(mark.rounding === "port" || mark.rounding === "starboard"
          ? { rounding: mark.rounding }
          : {}),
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
            kind: "verified",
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

  return {
    checked,
    validation,
    findings,
    checkFailure,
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
    planLeg,
    exportPlan,
    openSavedPlan,
    checkRoute,
  };
}
