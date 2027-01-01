// The run page: draw the course on the chart, say what the weather is doing, and read the schedule
// in the drawer. The boat, the course and the chart are their own parts with their own state
// (SCRUM-1008); this page keeps the plan, the route check and the print, and puts them together.

import {
  type KeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  type Boat,
  type BoatType,
  type Leg,
  type Plan,
  type PlanRequest,
  type Race,
  describe,
  postJson,
  request,
} from "./api";
import type { Bearings } from "./bearings";
import { boatLabel } from "./boats";
import { changeMargin, startsAt } from "./conditions";
import {
  type ChartBaseId,
  type ChartOverlayId,
  DEFAULT_CHART,
  DEFAULT_OVERLAYS,
  chartPrintable,
} from "./chartSources";
import { type ModelFacts, liveModelFacts, savedModelFacts } from "./modelFacts";
import { type PlanInputs, freshPlanInputs, planInputsText } from "./planInputs";
import { PlanBar } from "./PlanBar";
import { PlanningBody } from "./PlanningBody";
import { PlanningModal } from "./PlanningModal";
import {
  clampPanelWidth,
  isNarrowPanel,
  maxPanelWidth,
  PANEL_MIN_WIDTH,
  panelShouldClose,
  panelWidthFor,
} from "./planPanel";
import { PlanPrint } from "./PlanPrint";
import type { RaceForm } from "./RaceCard";
import type { SectionKey } from "./planSections";
import { publishE2E } from "./e2eMap";
import { RunChart } from "./RunChart";
import { RunDrawer } from "./RunDrawer";
import { DEFAULT_SETTINGS } from "./settings";
import { useAct } from "./useAct";
import { useBoats } from "./useBoats";
import { useChartReadout } from "./useChartReadout";
import { useConditions } from "./useConditions";
import { useCourse } from "./useCourse";
import { type PageInputs, samePageInputs, usePlan } from "./usePlan";
import { usePrint } from "./usePrint";
import type { Units } from "./units";
import type { CameraFacts, RunFacts } from "./versionInfo";
import {
  DEFAULT_WEATHER_LAYERS,
  type GridBox,
  type WeatherLayers,
  gridBoxOf,
  useWeatherGrid,
} from "./weatherGrid";

export function RunPage({
  units = DEFAULT_SETTINGS.units,
  // How a direction reads in the readout and the schedule (SCRUM-874, SCRUM-1272). A bare render
  // reads whole degrees.
  bearings = DEFAULT_SETTINGS.bearings,
  // The shell greets the crew with the chart and passes both flags; a bare render shows neither
  // surface, and a test that drives a flow asks for the one it needs.
  planningOpen = false,
  onClosePlanning = () => undefined,
  onPlanned = () => undefined,
  drawerOpen = false,
  // The width the crew dragged the Plan Results panel to, kept beside units and bearings
  // (SCRUM-1350); null opens at the default for the window size.
  panelWidth: storedPanelWidth = DEFAULT_SETTINGS.panelWidth,
  onPanelWidthChange = () => undefined,
  onOpenDrawer = () => undefined,
  // The chart under the course is the shell's choice, so a bare render gets the paper chart.
  chart = DEFAULT_CHART,
  overlays = DEFAULT_OVERLAYS,
  // The hour the shell's time bar names (SCRUM-738). A bare render reads the hour it opened in.
  shownAt,
  // Which step the shell pressed and the hour it counts from, so the readout can say both
  // (SCRUM-893). A bare render pressed Now on the hour it opened in.
  stepLabel = "Now",
  openedHour,
  onCloseDrawer = () => undefined,
  showPanelHandle = false,
  onPanelWidthClose = onCloseDrawer,
  onCamera = () => undefined,
  onTriage = () => undefined,
  onModelFacts = () => undefined,
  onPlanHour = () => undefined,
  onSavedModel = () => undefined,
  onMarks = () => undefined,
  weatherModel = "",
  weatherLayers = DEFAULT_WEATHER_LAYERS,
  placeFocus = null,
  children,
}: {
  units?: Units;
  /** How a direction reads in the readout and the schedule: degrees, a compass point, or a barb. */
  bearings?: Bearings;
  /** Whether the planning modal is open. The shell owns it: the top bar opens it. */
  planningOpen?: boolean;
  onClosePlanning?: () => void;
  /** Called when a plan comes back, so the shell can close the modal and show the results. */
  onPlanned?: () => void;
  /** Whether the results drawer is open. The shell owns it, because the top bar toggles it. */
  drawerOpen?: boolean;
  /** The remembered Plan Results panel width in pixels, or null for the default (SCRUM-1350). */
  panelWidth?: number | null;
  onPanelWidthChange?: (width: number | null) => void;
  /** Open the results panel from the handle left by the width close rule (SCRUM-1350). */
  onOpenDrawer?: () => void;
  /** The chart under the course and the overlays over it (SCRUM-698). */
  chart?: ChartBaseId;
  overlays?: readonly ChartOverlayId[];
  /** The hour the time bar shows, as an ISO timestamp; the readout's place and window follow it. */
  shownAt?: string;
  /** The footer's pressed step, as its button reads it: `Now`, `+2h`. */
  stepLabel?: string;
  /** The hour the page opened on, rounded down: the readout's step line counts from it. */
  openedHour?: string;
  onCloseDrawer?: () => void;
  /** Show the right-edge handle after the width close rule closed the panel (SCRUM-1350). */
  showPanelHandle?: boolean;
  /** Close the panel because its width fell below the close rule (SCRUM-1350). */
  onPanelWidthClose?: () => void;
  /**
   * The chart's settled camera, for the copied triage block (SCRUM-1091, SCRUM-680). The shell owns
   * the copy buttons, so the page reports the camera rather than reading it from the map itself.
   */
  onCamera?: (camera: CameraFacts) => void;
  /**
   * The race, course, boat and plan facts for the copied triage block (SCRUM-1091). The shell owns
   * the buttons and reads the latest facts when one is pressed.
   */
  onTriage?: (facts: RunFacts) => void;
  /** The shown model's data time and refresh cadence for the footer (SCRUM-1457). */
  onModelFacts?: (facts: ModelFacts | null) => void;
  /** The plan's own start hour, or null when no plan is open (SCRUM-1464). */
  onPlanHour?: (startsAt: string | null) => void;
  /**
   * The saved plan's own weather model while one is open (SCRUM-1489), or null when none is. An
   * empty string is the planner's default model.
   */
  onSavedModel?: (model: string | null) => void;
  /** How many marks the course on the chart holds: the top bar asks for the crew position only
   * while there is no course (SCRUM-1480). */
  onMarks?: (count: number) => void;
  /** The weather grid model the chart asks for: the top bar's choice, or a saved plan's own (SCRUM-1489, SCRUM-1269). */
  weatherModel?: string;
  /** Which weather grid layers the chart draws, set in Settings (SCRUM-1269). */
  weatherLayers?: WeatherLayers;
  /**
   * The saved place the top bar's search picked (SCRUM-737): the chart flies to it and rings it. A
   * place pick outranks the check's focus, because the crew asked for it a moment ago.
   */
  placeFocus?: {
    latitude: number;
    longitude: number;
    label: string;
    detail: string;
    token: number;
  } | null;
  /** Panels the page renders but does not own — the boat's polar view. */
  children?: ReactNode;
}) {
  const [leg, setLeg] = useState<Leg | null>(null);
  // Whether the first fetch of boats, races and types has answered, so the modal can choose its
  // first open section (SCRUM-1364).
  const [loaded, setLoaded] = useState(false);
  // The race the leg belongs to, for the copied triage block (SCRUM-1091) and the Race summary.
  const [raceName, setRaceName] = useState<string | null>(null);
  const [raceStartsOn, setRaceStartsOn] = useState<string | null>(null);
  // A tick in the pinned bar asks the body to open its section (SCRUM-1364).
  const [openRequest, setOpenRequest] = useState<{ section: SectionKey; token: number } | null>(null);
  const requestSection = (section: SectionKey) =>
    setOpenRequest((current) => ({ section, token: (current?.token ?? 0) + 1 }));
  // Reset the body's arrival choices when the modal closes, so the next open starts fresh.
  const closePlanning = () => {
    setOpenRequest(null);
    onClosePlanning();
  };
  const [raceForm, setRaceForm] = useState<RaceForm>({
    name: "Puget Sound race",
    date: new Date().toISOString().slice(0, 10),
    leg: "Day one",
  });
  // A failed fetch says so beside the control that started it (SCRUM-844): the page's own banner
  // sits at the top of the modal, and a fetch asked for at the bottom of the form failed out of
  // sight. It is cleared by the next action, so a stale refusal never outlives its attempt.
  const [fetchError, setFetchError] = useState<string | null>(null);
  const clearFetchError = useCallback(() => setFetchError(null), []);
  const { busy, error, setError, act } = useAct(clearFetchError);
  // The refusal of an export, shown beside the export buttons in the Plan Results drawer
  // (SCRUM-1382): the Plan Setup modal carries the page's other refusals.
  const [exportError, setExportError] = useState<string | null>(null);
  // An information line under a download, such as marks with no rounding side (SCRUM-1491).
  const [exportNote, setExportNote] = useState<string | null>(null);

  const [plan, setPlan] = useState<Plan | null>(null);
  // Whether the chart draws the plan's sail-change chips (SCRUM-1351): the Plan Results panel holds
  // the tick box and the chart reads the same switch, on by default (SCRUM-840).
  const [showSails, setShowSails] = useState(true);
  // The minute the time cursor names, in seconds from the plan's start (SCRUM-843). A plan puts the
  // boat on the start mark; nothing on the page moves it but the slider and its two buttons.
  const [cursor, setCursor] = useState<number | null>(null);
  // The saved request the exports re-post, so the JSON, the GPX and the CSV are the same plan.
  const [plannedWith, setPlannedWith] = useState<PlanRequest | null>(null);
  // The saved plan on screen, when the schedule came from one (SCRUM-839). Its exports render the
  // numbers it froze; a freshly planned schedule has no id and exports by re-posting its request.
  const [openSavedId, setOpenSavedId] = useState<number | null>(null);
  // How many marks the chart's camera leaves off the view (SCRUM-1332): the print warning beside
  // the print button reads this, and the page keeps no count when every mark is in view.
  const [offSheet, setOffSheet] = useState<{ off: number; total: number } | null>(null);
  const reportOffView = useCallback((off: number, total: number) => {
    setOffSheet((current) => {
      if (off === 0) {
        return current === null ? current : null;
      }
      if (current !== null && current.off === off && current.total === total) {
        return current;
      }
      return { off, total };
    });
  }, []);
  // The Plan Results panel width (SCRUM-1350): the viewport sets the narrow and default sizes,
  // the crew's dragged width comes from settings, and a drag previews before it is saved. The
  // chart's fit inset and the chart controls read the same width (SCRUM-1039).
  const [viewportWidth, setViewportWidth] = useState(() =>
    typeof window === "undefined" ? 1024 : window.innerWidth,
  );
  useEffect(() => {
    const measure = () => setViewportWidth(window.innerWidth);
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);
  const narrowPanel = isNarrowPanel(viewportWidth);
  const resolvedPanelWidth = panelWidthFor(viewportWidth, storedPanelWidth);
  const [dragWidth, setDragWidth] = useState<number | null>(null);
  const shownPanelWidth = dragWidth ?? resolvedPanelWidth;
  // A panel closed by the width rule leaves a handle on the right edge (owner, 2026-12-26).
  const stopDragRef = useRef<(() => void) | null>(null);
  useEffect(() => () => stopDragRef.current?.(), []);
  const closeForWidth = () => {
    setDragWidth(null);
    onPanelWidthClose();
  };
  const startResize = (event: ReactMouseEvent<HTMLDivElement>) => {
    if (narrowPanel) {
      return;
    }
    event.preventDefault();
    const startX = event.clientX;
    const startWidth = shownPanelWidth;
    const viewport = viewportWidth;
    const maxWidth = maxPanelWidth(viewport);
    let movedWidth: number | null = null;
    const cleanup = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
      stopDragRef.current = null;
    };
    const move = (moveEvent: globalThis.MouseEvent) => {
      const raw = startWidth + (startX - moveEvent.clientX);
      if (panelShouldClose(viewport, raw)) {
        cleanup();
        closeForWidth();
        return;
      }
      const next = Math.min(Math.max(raw, PANEL_MIN_WIDTH), maxWidth);
      movedWidth = next;
      setDragWidth(next);
    };
    const up = () => {
      cleanup();
      setDragWidth(null);
      if (movedWidth !== null && movedWidth !== startWidth) {
        onPanelWidthChange(Math.round(movedWidth));
      }
    };
    stopDragRef.current = cleanup;
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  };
  const resizeByKey = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") {
      return;
    }
    event.preventDefault();
    const raw = shownPanelWidth + (event.key === "ArrowLeft" ? 16 : -16);
    if (panelShouldClose(viewportWidth, raw)) {
      closeForWidth();
      return;
    }
    const next = clampPanelWidth(viewportWidth, raw);
    if (next !== resolvedPanelWidth) {
      onPanelWidthChange(Math.round(next));
    }
  };

  // The hour the chart asks about, for the browser suite's bridge (SCRUM-1062). Nothing is
  // published unless the page was opened with `?debug-map=1`.
  const hour = shownAt ?? openedHour ?? null;
  useEffect(() => {
    publishE2E({ hour });
  }, [hour]);

  const clearPlan = useCallback(() => setPlan(null), []);
  // A boat was chosen (SCRUM-1353): the plan stays on screen, and the panel says the inputs
  // changed instead of the page dropping it.
  const keepPlanOnBoatChosen = useCallback(() => undefined, []);
  const boats = useBoats({
    units,
    act,
    onError: setError,
    onPlanCleared: clearPlan,
    onBoatChosen: keepPlanOnBoatChosen,
  });
  const course = useCourse({ leg, act });
  const conditions = useConditions({ leg, course: course.course, fetchError, setFetchError });
  // The inputs a fresh plan is made with, captured when the plan comes back (SCRUM-1262): the
  // request it posted and the picks that produced it. A changed pick clears the plan, so no
  // later page value can show under an old plan.
  const freshInputs = (request: PlanRequest, made: Plan): PlanInputs => {
    const model = conditions.models.find((candidate) => candidate.id === request.model);
    // The boat type carries the hull's draft and class table name (SCRUM-1484).
    const hullType =
      boats.boatTypes.find((candidate) => candidate.id === boats.chosenBoat?.boat_type_id) ?? null;
    return freshPlanInputs({
      request,
      marks: made.legs.length + 1,
      legName: leg?.name ?? null,
      boatName: boats.chosenBoat?.name ?? null,
      hull: boats.chosenBoat?.type ?? null,
      draftM: hullType?.draft_m ?? null,
      classTable: hullType?.polar_name ?? null,
      sails: boats.chosenBoat?.sails?.map((sail) => sail.name) ?? null,
      sailChangeSeconds: boats.chosenBoat?.sail_change_penalty_seconds ?? null,
      tackGybeSeconds: boats.chosenBoat?.tack_gybe_penalty_seconds ?? null,
      polarName: boats.polar?.name ?? null,
      polarSource: boats.polar?.source ?? null,
      polarConfidence: boats.polar?.confidence ?? null,
      polarImportedAt: boats.polar?.imported_at ?? null,
      modelLabel: model?.label ?? null,
      courseVersion: course.selectedCourseVersion,
      timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      conditionsNote: conditions.fetched?.note ?? null,
    });
  };
  const planState = usePlan({
    leg,
    course: course.course,
    courseId: course.selectedCourseId,
    boatId: boats.boatId,
    polarId: boats.polarId,
    conditions: conditions.conditions,
    windModel: conditions.windModel,
    act,
    onPlanned,
    onStoredCourse: course.adoptStoredId,
    plan,
    setPlan,
    cursor,
    setCursor,
    plannedWith,
    setPlannedWith,
    freshInputs,
    openSavedId,
    setOpenSavedId,
    showPlanCourse: course.showPlanCourse,
  });
  const print = usePrint({ chart, legName: leg?.name ?? raceForm.name });
  const readout = useChartReadout({ shownAt, course: course.course });

  // The page inputs the plan would be made from now (SCRUM-1353). The hook keeps the inputs at the
  // moment the plan was set or opened, so an opened saved plan keeps its own inputs until the
  // crew changes a page input.
  const pageInputs: PageInputs = {
    courseId: course.selectedCourseId,
    boatId: boats.boatId,
    polarId: boats.polarId,
    start: conditions.startSet
      ? startsAt(conditions.conditions.startDate, conditions.conditions.startTime)
      : null,
    margin: changeMargin(conditions.conditions),
    model: conditions.windModel,
  };
  const inputsChanged =
    plan !== null &&
    planState.pageInputsAtPlan !== null &&
    !samePageInputs(pageInputs, planState.pageInputsAtPlan);
  const boatNow = boats.chosenBoat === null ? null : boatLabel(boats.chosenBoat);
  const boatBeforeRow =
    planState.planInputs?.rows.find((row) => row.label === "Boat")?.value ?? null;
  const boatBeforeStored =
    plannedWith === null
      ? null
      : (boats.boats.find((candidate) => candidate.id === plannedWith.boat_id) ?? null);
  const boatBefore = boatBeforeStored !== null ? boatLabel(boatBeforeStored) : boatBeforeRow;
  const inputsChangedNote = !inputsChanged
    ? null
    : plannedWith !== null &&
        boats.boatId !== null &&
        boats.boatId !== plannedWith.boat_id &&
        boatNow !== null &&
        boatBefore !== null
      ? `No plan for the current inputs. The boat is now ${boatNow}; the plan on screen was made for ${boatBefore}. Plan the route to make a plan for these inputs.`
      : "No plan for the current inputs. The inputs changed since the plan on screen was made. Plan the route to make a plan for these inputs.";

  const { adopt } = boats;
  useEffect(() => {
    // Every write below happens after an await, so the first render is never cascaded into.
    let active = true;
    void (async () => {
      try {
        const [loadedBoats, loadedRaces, loadedTypes] = await Promise.all([
          request<Boat[]>("/api/v1/boats"),
          request<Race[]>("/api/v1/events"),
          request<BoatType[]>("/api/v1/boat-types"),
        ]);
        if (!active) {
          return;
        }
        setLeg(loadedRaces.flatMap((race) => race.legs)[0] ?? null);
        setRaceName(loadedRaces[0]?.name ?? null);
        setRaceStartsOn(loadedRaces[0]?.starts_on ?? null);
        await adopt(loadedBoats, loadedTypes);
        if (active) {
          setLoaded(true);
        }
      } catch (reason) {
        if (active) {
          setError(describe(reason));
          setLoaded(true);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [adopt, setError]);

  const createRace = () =>
    act(async () => {
      const created = await postJson<Race>("/api/v1/events", {
        name: raceForm.name.trim() || "Race",
        starts_on: raceForm.date,
        time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        legs: [{ number: 1, name: raceForm.leg.trim() || "Day one" }],
      });
      setLeg(created.legs[0] ?? null);
      setRaceName(created.name);
      setRaceStartsOn(created.starts_on ?? raceForm.date);
    });

  // What the modal was opened with, so Cancel can put the marks and conditions back (SCRUM-770).
  // The refs are filled in by effects, not while rendering: an edit must not overwrite the snapshot.
  const latest = useRef<{
    course: typeof course.course;
    conditions: typeof conditions.conditions;
    fetched: typeof conditions.fetched;
  }>({ course: course.course, conditions: conditions.conditions, fetched: conditions.fetched });
  const opened = useRef<typeof latest.current | null>(null);
  useEffect(() => {
    latest.current = {
      course: course.course,
      conditions: conditions.conditions,
      fetched: conditions.fetched,
    };
    // The marks, the start and its provenance are the whole snapshot.
  }, [course.course, conditions.conditions, conditions.fetched]);
  useEffect(() => {
    if (planningOpen) {
      opened.current ??= latest.current;
    } else {
      opened.current = null;
    }
  }, [planningOpen]);

  /** Cancel closes the modal and puts back the course and the conditions it was opened with. */
  const cancelPlanning = () => {
    const before = opened.current;
    if (before !== null) {
      course.restore(before.course);
      conditions.restore(before.conditions, before.fetched);
    }
    closePlanning();
  };

  // The three ticks of the readiness bar (SCRUM-892, note 19), and one value the ticks and the
  // button both read, so they cannot disagree.
  const startSet = conditions.startSet;
  const boatSet = boats.boatId !== null && boats.polarId !== null;
  const courseSet = course.course.length >= 2;
  const ready = leg !== null && courseSet && boatSet && startSet;
  // Every piece the plan needs and has not got, each in the words of the control it is chosen with
  // (SCRUM-878, SCRUM-937): the control is absent while this list is not empty, so these sentences
  // are the whole answer to "where is Plan the route".
  // The one sentence for a boat whose type holds no table (SCRUM-1041, SCRUM-1092): the readiness
  // list and the schedule card both show it, so the page cannot say two things about one boat.
  const noPolar =
    boats.boatId !== null && boats.polarId === null
      ? (boats.chosenBoat?.type ? `The type ${boats.chosenBoat.type}` : "This boat's type") +
        " has no polar set yet: load its table in Boat and polar, or choose a boat of a " +
        "type that has one, then plan."
      : null;
  const polarNeeded = "Boat needs polar to plan course. Please assign a polar.";
  const boatBar = boats.boatId === null ? "none" : boats.polarId === null ? "polar" : "ok";
  const planMissing: string[] = [];
  if (leg !== null) {
    if (!courseSet) {
      planMissing.push("Upload a course GPX file or create a course using the map.");
    }
    if (boats.boatId === null) {
      planMissing.push("Choose the boat in Boat and polar before the leg can be planned.");
    } else if (boats.polarId === null) {
      planMissing.push(polarNeeded);
    }
    if (!startSet) {
      planMissing.push("Set the start date and the start time in Start before the leg can be planned.");
    }
  }

  // The state facts the copied triage block names (SCRUM-1091), reported to the shell after every
  // render so a press reads the page as it is then.
  const triage: RunFacts = {
    race: raceName,
    leg: leg?.name ?? null,
    plan: openSavedId ?? (plan !== null ? "unsaved" : null),
    course:
      course.course.length > 0
        ? {
            name: course.courseName,
            id: course.selectedCourseId ?? plannedWith?.course_id ?? null,
            marks: course.course.length,
          }
        : null,
    boat: boats.chosenBoat
      ? {
          name: boats.chosenBoat.name,
          id: boats.chosenBoat.id,
          type: boats.chosenBoat.type ?? null,
          polar: boats.polar
            ? {
                name: boats.polar.name,
                id: boats.polar.id,
                confidence: boats.polar.confidence,
              }
            : null,
        }
      : null,
    planInputs: plannedWith
      ? {
          start: plannedWith.starts_at,
          model: plannedWith.model ?? null,
          margin: plannedWith.change_margin,
        }
      : null,
    planInputsText:
      plan !== null && planState.planInputs !== null ? planInputsText(planState.planInputs) : null,
  };
  useEffect(() => {
    onTriage(triage);
  });

  // The glyph legend names where the plan's sampled wind and current came from, and only the
  // fetched report knows that: a typed reading is named as typed.
  const glyphSource = conditions.report
    ? `${conditions.report.wind.source}; current from ${conditions.report.current.stations.join(", ")}`
    : "the conditions entered in the form";
  // An opened saved plan reads its frozen weather source only; otherwise the footer reads the
  // live conditions report, or shows no facts when no report has been fetched (SCRUM-1496).
  const modelFacts = useMemo(
    () =>
      openSavedId !== null
        ? savedModelFacts(planState.savedSource)
        : liveModelFacts(conditions.report),
    [openSavedId, planState.savedSource, conditions.report],
  );
  useEffect(() => {
    onModelFacts(modelFacts);
  }, [onModelFacts, modelFacts]);
  // The plan's own start hour: the shell moves the time bar there when a plan opens, and the Route
  // check reads the series at this hour (SCRUM-1464).
  const planHour = plan !== null ? (plannedWith?.starts_at ?? null) : null;
  useEffect(() => {
    onPlanHour(planHour);
  }, [onPlanHour, planHour]);
  const markCount = course.course.length;
  useEffect(() => {
    onMarks(markCount);
  }, [onMarks, markCount]);
  const savedModel = openSavedId !== null ? (plannedWith?.model ?? "") : null;
  useEffect(() => {
    onSavedModel(savedModel);
  }, [onSavedModel, savedModel]);

  // The weather grid (SCRUM-1269): with a saved plan open it asks for the plan's own saved weather
  // over its course box at its own hour (SCRUM-1266); with no plan it asks for the live model
  // over the visible chart box at the chart hour. The map reports its settled box.
  const [chartBox, setChartBox] = useState<GridBox | null>(null);
  const savedOpen = openSavedId !== null;
  const courseBox = gridBoxOf(course.course);
  const weatherBox = savedOpen ? courseBox : chartBox;
  const weatherHour = savedOpen
    ? (plannedWith?.starts_at ?? null)
    : (shownAt ?? openedHour ?? null);
  const weatherGrid = useWeatherGrid({
    box: weatherBox,
    hour: weatherHour,
    model: weatherModel,
    boxKind: savedOpen ? "course" : "chart",
  });

  return (
    <>
      <RunChart
        chart={chart}
        overlays={overlays}
        units={units}
        bearings={bearings}
        course={course}
        plan={plan}
        planState={planState}
        readout={readout}
        cursor={cursor}
        setCursor={setCursor}
        capture={print.capture}
        stepLabel={stepLabel}
        openedHour={openedHour}
        placeFocus={placeFocus}
        onCamera={onCamera}
        onOffView={reportOffView}
        glyphSource={glyphSource}
        report={conditions.report}
        panelInset={drawerOpen ? shownPanelWidth : 0}
        panelOpen={drawerOpen}
        showSails={showSails}
        savedPlan={savedOpen}
        weatherGrid={weatherGrid.grid}
        weatherLayers={weatherLayers}
        onBounds={setChartBox}
        planHour={plannedWith?.starts_at ?? null}
      />

      {/*
        Setting a plan up happens in the modal (SCRUM-706): course, boat, polar and the conditions
        they are planned with. Its Plan closes it and shows the schedule in the drawer below.
      */}
      {planningOpen ? (
        <PlanningModal
          title="Plan Setup"
          onClose={closePlanning}
          onCancel={cancelPlanning}
          onDone={closePlanning}
          bar={
            <PlanBar
              raceMissing={leg === null}
              courseCount={course.course.length}
              courseSet={courseSet}
              boat={boatBar}
              boatSet={boatSet}
              startSet={startSet}
              ready={ready}
              missing={planMissing}
              busy={busy}
              coverageNotice={planState.coverageNotice}
              onOpenSection={requestSection}
              onPlan={() => void planState.planLeg()}
            />
          }
        >
          {loaded ? (
            <PlanningBody
              error={error}
              leg={leg}
              units={units}
            busy={busy}
            boats={boats}
            course={course}
            conditions={conditions}
            fetchError={fetchError}
            raceName={raceName}
            raceStartsOn={raceStartsOn}
            raceForm={raceForm}
            setRaceForm={setRaceForm}
            onCreateRace={createRace}
            onError={setError}
              openRequest={openRequest}
              polarNeeded={polarNeeded}
            >
              {children}
            </PlanningBody>
          ) : (
            <p role="status" className="m-0 text-sm text-muted">
              Reading the race and the boat…
            </p>
          )}
        </PlanningModal>
      ) : null}

      <RunDrawer
        open={drawerOpen}
        onClose={onCloseDrawer}
        width={shownPanelWidth}
        narrow={narrowPanel}
        onResizeStart={startResize}
        onResizeKey={resizeByKey}
        showHandle={showPanelHandle}
        onOpen={onOpenDrawer}
        plan={plan}
        units={units}
        bearings={bearings}
        // The minute the time bar names, so the schedule follows it (SCRUM-1024).
        atSeconds={cursor}
        busy={busy}
        onExport={(format) => {
          setExportError(null);
          void planState.exportPlan(format, setExportError, setExportNote);
        }}
        exportError={exportError}
        exportNote={exportNote}
        markCount={course.course.length}
        waypointCount={planState.waypoints.length}
        onPrint={print.printPlan}
        printable={chartPrintable(chart).printable}
        legId={leg?.id ?? null}
        plannedWith={plannedWith}
        planInputs={planState.planInputs}
        raceName={raceName}
        legName={leg?.name ?? null}
        showSails={showSails}
        onShowSails={setShowSails}
        hasSailChanges={
          planState.printChanges.length > 0 ||
          planState.waypoints.some((waypoint) => waypoint.kind === "sail_change")
        }
        openSavedId={openSavedId}
        modelNote={planState.modelNote}
        onOpenSaved={planState.openSavedPlan}
        noPolar={noPolar}
        inputsChangedNote={inputsChangedNote}
        offSheet={chartPrintable(chart).printable ? offSheet : null}
        onShowAll={course.showAllMarks}
      />

      {/* The paper copy, mounted only while printing (SCRUM-830). */}
      {print.printing && plan !== null ? (
        <PlanPrint
          legName={leg?.name ?? "the leg"}
          boatName={boats.chosenBoat?.name ?? null}
          plan={plan}
          polar={boats.polar}
          course={course.course}
          readings={planState.readings}
          picture={print.picture}
          chart={chart}
          overlays={overlays}
          units={units}
          bearings={bearings}
          onPictureReady={print.markPictureReady}
        />
      ) : null}
    </>
  );
}
