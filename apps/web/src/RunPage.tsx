// The run page: draw the course on the chart, say what the weather is doing, and read the schedule
// in the drawer. It owns the one request body a plan is made from, so the JSON, the GPX and the CSV
// that leave this page are the same plan — the exports re-post the body that produced the screen.

import {
  type ReactElement,
  type ReactNode,
  cloneElement,
  isValidElement,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  type Boat,
  type BoatType,
  type Course,
  type ConditionsReport,
  type ConditionsSource,
  type ForecastModel,
  type Leg,
  type Plan,
  type PlanRequest,
  type PlannedLeg,
  type PolarSet,
  type Race,
  type Rounding,
  type SavedPlan,
  describe,
  patchJson,
  postJson,
  remove,
  request,
} from "./api";
import { AddBoatType } from "./AddBoatType";
import type { Bearings } from "./bearings";
import { ORC_SEARCH_URL, boatLabels, boatType, classFirst, orcSearchNote } from "./boats";
import { ChartReadout } from "./ChartReadout";
import { publishE2E } from "./e2eMap";
import {
  chartReading,
  conditionsWindow,
  readableReport,
  stepHour,
  waveNotice,
} from "./chartConditions";
import { ConditionsForm } from "./ConditionsForm";
import { ConditionsPanel } from "./ConditionsPanel";
import { PlanningModal } from "./PlanningModal";
import {
  DEFAULT_CONDITIONS,
  type ConditionInputs,
  fetchWindow,
  noteOf,
  startsAt,
} from "./conditions";
import { CourseLibrary } from "./CourseLibrary";
import { DepthNotice } from "./DepthNotice";
import type { DepthReport } from "./depth";
import { DuplicateCourse } from "./DuplicateCourse";
import { START_CENTRE } from "./mapView";
import { CourseMap } from "./CourseMap";
import { GpxImport } from "./GpxImport";
import { missingDataLine } from "./missingData";
import { PLAN_IS_NOT_NAVIGATION } from "./navigationNotice";
import { PlanPrint } from "./PlanPrint";
import { RaceCard, type RaceForm } from "./RaceCard";
import { RunDrawer } from "./RunDrawer";
import { planRequestFor, savePlanExport, saveSavedPlanExport } from "./planRequest";
import { PlanTimeline } from "./PlanTimeline";
import { KNOWN_SAILS, SAIL_CHOICES, nearestSail, sailNames, unknownSails } from "./sailNames";
import { ValidationPanel } from "./ValidationPanel";
import { type ValidationReport, findingsOf } from "./validation";
import { type CaptureChart, type ChartPicture, printFileName, sailChanges } from "./printing";
import { boatAt, ribbonAt, timelineOf, trackOf } from "./timeline";
import {
  type ChartBaseId,
  type ChartOverlayId,
  DEFAULT_CHART,
  DEFAULT_OVERLAYS,
  chartPrintable,
} from "./chartSources";
import { CrewLocation } from "./CrewLocation";
import type { ExportFormat } from "./Schedule";
import { DEFAULT_SETTINGS } from "./settings";
import {
  type Units,
  convertLength,
  formatDistance,
  lengthInMetres,
  lengthLabel,
  lengthValue,
} from "./units";
import {
  addWaypoint,
  courseDistanceNm,
  labels,
  markIndexIn,
  moveWaypoint,
  removeWaypoint,
  sameCourse,
  toMarks,
  type Waypoint,
} from "./waypoints";

/** A stored mark's rounding, when the server holds one the page can act on. */
function roundingOf(value: string | null): Rounding | undefined {
  return value === "port" || value === "starboard" || value === "none" ? value : undefined;
}

/** What the boat card tells the polar card it holds (SCRUM-1015). */
type PolarCardProps = { chosenBoatId?: number | null; hull?: string | null };

type BoatForm = {
  type: string;
  name: string;
  loa: string;
  beam: string;
  draft: string;
  /** The sails the boat carries, comma separated (SCRUM-1011). Empty keeps the boat's own list. */
  sails: string;
};

/**
 * The hulls the form offers, each with the dimensions its class boat starts from (SCRUM-947).
 * The API seeds one generic boat for each of these, so the form's list and the store's boats
 * name the same three hulls.
 */
const CLASS_BOAT = { type: "J/120", loa: "12.09", beam: "3.65", draft: "2.13" } as const;
const BOAT_CLASSES = [
  CLASS_BOAT,
  { type: "San Juan 24", loa: "7.32", beam: "2.13", draft: "1.22" },
  { type: "Olson 25", loa: "7.62", beam: "2.51", draft: "1.37" },
] as const;

const DEFAULT_BOAT: BoatForm = {
  type: CLASS_BOAT.type,
  name: CLASS_BOAT.type,
  loa: CLASS_BOAT.loa,
  beam: CLASS_BOAT.beam,
  draft: CLASS_BOAT.draft,
  sails: "",
};

/** Before a plan exists, the map has no legs to draw; one shared empty array keeps the prop stable. */
const NO_LEGS: PlannedLeg[] = [];
/** And one for the route check, for the same reason: a new array would rebuild every marker. */
const NO_FINDINGS = [] as const;

/** The class boat's metres as the form reads them: feet when the page is set to feet. */
function boatFormIn(units: Units): BoatForm {
  const field = (metres: string) => lengthValue(Number(metres), units.length).toFixed(2);
  return {
    type: DEFAULT_BOAT.type,
    name: DEFAULT_BOAT.name,
    loa: field(DEFAULT_BOAT.loa),
    beam: field(DEFAULT_BOAT.beam),
    draft: field(DEFAULT_BOAT.draft),
    sails: DEFAULT_BOAT.sails,
  };
}

export function RunPage({
  units = DEFAULT_SETTINGS.units,
  // How a direction reads in the readout (SCRUM-874). A bare render reads whole degrees.
  bearings = DEFAULT_SETTINGS.bearings,
  // The shell greets the crew with the chart and passes both flags; a bare render shows neither
  // surface, and a test that drives a flow asks for the one it needs.
  planningOpen = false,
  onClosePlanning = () => undefined,
  onPlanned = () => undefined,
  drawerOpen = false,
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
  onCamera = () => undefined,
  placeFocus = null,
  children,
}: {
  units?: Units;
  /** How a direction reads in the chart's readout: degrees, a compass point, or a barb. */
  bearings?: Bearings;
  /** Whether the planning modal is open. The shell owns it: the top bar opens it. */
  planningOpen?: boolean;
  onClosePlanning?: () => void;
  /** Called when a plan comes back, so the shell can close the modal and show the results. */
  onPlanned?: () => void;
  /** Whether the results drawer is open. The shell owns it, because the top bar toggles it. */
  drawerOpen?: boolean;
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
  /**
   * The chart's settled zoom, for the footer's copied report (SCRUM-680). The shell owns the
   * footer, so the page reports the camera rather than reading it from the map itself.
   */
  onCamera?: (zoom: number) => void;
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
  const [boats, setBoats] = useState<Boat[]>([]);
  const [boatId, setBoatId] = useState<number | null>(null);
  // Whether the Add boat button has opened the form beside the list.
  const [addingBoat, setAddingBoat] = useState(false);
  // Whether the open form edits the chosen boat rather than making a new one (SCRUM-966).
  const [editingBoat, setEditingBoat] = useState(false);
  // Whether the delete question is on screen: a boat is not removed on one press.
  const [deletingBoat, setDeletingBoat] = useState(false);
  // The hulls a crew added, beside the three this build compiles in (SCRUM-951).
  const [boatTypes, setBoatTypes] = useState<BoatType[]>([]);
  const [addingType, setAddingType] = useState(false);
  const [polars, setPolars] = useState<PolarSet[]>([]);
  const [polarId, setPolarId] = useState<number | null>(null);
  const [leg, setLeg] = useState<Leg | null>(null);

  const [course, setCourse] = useState<Waypoint[]>([]);
  // Bumped after an import that succeeded, so the chart fits the course it just put on screen
  // (SCRUM-754). A refused import never bumps it, so a bad file leaves the view where it was.
  const [fitToken, setFitToken] = useState(0);
  // A fit keeps every mark clear of the schedule drawer, which covers the chart's right edge
  // (SCRUM-1039). Its width is the browser's to say: the panel is measured, and read again when the
  // window changes size, because that is when its share of the page changes.
  const [panelWidth, setPanelWidth] = useState(0);
  useEffect(() => {
    const measure = () => {
      setPanelWidth(document.getElementById("route-panels")?.clientWidth ?? 0);
    };
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);
  const [conditions, setConditions] = useState<ConditionInputs>(DEFAULT_CONDITIONS);
  // What a fetch put in the form, and the provenance the plan must carry while it is there.
  const [fetched, setFetched] = useState<{ note: string; source: ConditionsSource } | null>(null);
  // The whole fetched report, kept so the tide and waves can be shown and the plan can walk it.
  const [report, setReport] = useState<ConditionsReport | null>(null);
  // The models the conditions fetch may be asked for, and the one the crew chose (SCRUM-842).
  // An empty choice is the planner's own chain, which is what every plan made before this did.
  const [models, setModels] = useState<ForecastModel[]>([]);
  const [windModel, setWindModel] = useState("");
  // What water the depth check covers (SCRUM-880): the API holds the boxes, so the page asks once
  // and answers for whichever course is on screen.
  const [depthReport, setDepthReport] = useState<DepthReport | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  // The minute the time cursor names, in seconds from the plan's start (SCRUM-843). A plan puts the
  // boat on the start mark; nothing on the page moves it but the slider and its two buttons.
  const [cursor, setCursor] = useState<number | null>(null);
  // The printed plan (SCRUM-830): the chart's capture is asked for at the moment of printing, and
  // the print view exists only while the browser's print dialog is up.
  const capture = useRef<CaptureChart | null>(null);
  // The page's title before a print, put back when the dialog closes (SCRUM-869).
  const titleBeforePrint = useRef<string | null>(null);
  const [picture, setPicture] = useState<ChartPicture | null>(null);
  const [printing, setPrinting] = useState(false);
  // Each press is its own print job (SCRUM-875). A browser whose print() blocks until the dialog
  // closes can fire `afterprint` inside that call; a second press that only set `printing` again
  // would change no state, so the effect would not run and nothing would print.
  const [printJob, setPrintJob] = useState(0);
  // Whether the print copy's chart image has finished decoding (SCRUM-877): the dialog is held
  // until it has, because a sheet taken before then carries no chart.
  const [pictureReady, setPictureReady] = useState(false);
  const [plannedWith, setPlannedWith] = useState<PlanRequest | null>(null);
  // The saved plan on screen, when the schedule came from one (SCRUM-839). Its exports render the
  // numbers it froze; a freshly planned schedule has no id and exports by re-posting its request.
  const [openSavedId, setOpenSavedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  // A failed fetch says so beside the control that started it (SCRUM-844): the page's own banner
  // sits at the top of the modal, and a fetch asked for at the bottom of the form failed out of
  // sight. It is cleared by the next action, so a stale refusal never outlives its attempt.
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Whether the next plan solves the legs between the marks instead of walking one fixed track.
  // The screen, the GPX and the CSV are the same plan either way, so this only picks the solver.
  const [routed, setRouted] = useState(false);
  // The stored course the plan will name, when one was chosen from the leg's list (SCRUM-766).
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  // Bumped whenever a course is stored, so the list in the modal reads itself again.
  const [libraryVersion, setLibraryVersion] = useState(0);
  // The route check's last answer, why it failed, and which finding the list has selected
  // (SCRUM-659). The chart owns the markers; this page owns what they mean.
  // The answer carries the course it named: a report for marks that have changed since is still
  // shown, under a line saying it is for the marks as they were checked (SCRUM-885). A crew fixes a
  // finding and re-checks, so the list they are working from must not go out from under them.
  const [checked, setChecked] = useState<{ courseId: number; report: ValidationReport } | null>(null);
  const [checkFailure, setCheckFailure] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [selectedFinding, setSelectedFinding] = useState<number | null>(null);
  const [focusPoint, setFocusPoint] = useState<{
    latitude: number;
    longitude: number;
    token: number;
  } | null>(null);
  // An import that reads a course the leg already holds, waiting on the crew's answer (SCRUM-788).
  const [duplicate, setDuplicate] = useState<{
    stored: Course;
    combined: Waypoint[];
    fileName: string;
  } | null>(null);
  // The mark the crew picked on the chart: it is ringed, a drag or an arrow key moves it, and a
  // right click opens its modal (SCRUM-927). One at a time, and none on a fresh page.
  const [selectedMark, setSelectedMark] = useState<number | null>(null);
  // The mark whose modal is open: the right click's mark, or none.
  const [editingMark, setEditingMark] = useState<number | null>(null);
  // The text that narrows the boat list (SCRUM-892, note 7), and the imported file waiting on the
  // crew's answer before it replaces the marks already on the chart (note 6).
  const [boatFilter, setBoatFilter] = useState("");
  const [pendingGpx, setPendingGpx] = useState<{ waypoints: Waypoint[]; fileName: string } | null>(
    null,
  );

  const [boatForm, setBoatForm] = useState<BoatForm>(() => boatFormIn(units));
  // The names the plan can choose, and the ones this inventory holds that it cannot (SCRUM-1030):
  // the field suggests the table's sails, and the note beside it names a typed name the plan will
  // skip. Nothing is renamed: the crew's own words are kept until the crew accepts a suggestion.
  const unknownSailNames = unknownSails(boatForm.sails);
  const sailFixes = unknownSailNames
    .map((typed) => ({ typed, suggestion: nearestSail(typed) }))
    .filter((fix): fix is { typed: string; suggestion: string } => fix.suggestion !== null);
  const acceptSail = (typed: string, suggestion: string) =>
    setBoatForm((current) => ({
      ...current,
      sails: sailNames(current.sails)
        .map((name) => (name === typed ? suggestion : name))
        .join(", "),
    }));

  // The form is typed in the page's unit, so a change of unit converts what is already on screen
  // rather than leaving a metre value under a foot label.
  const previousUnits = useRef<Units>(units);
  useEffect(() => {
    const from = previousUnits.current;
    if (from.length === units.length && from.depth === units.depth) {
      return;
    }
    previousUnits.current = units;
    setBoatForm((form) => ({
      ...form,
      loa: convertLength(form.loa, from.length, units.length),
      beam: convertLength(form.beam, from.length, units.length),
      draft: convertLength(form.draft, from.depth, units.depth),
    }));
  }, [units]);
  const [raceForm, setRaceForm] = useState<RaceForm>({
    name: "Puget Sound race",
    date: new Date().toISOString().slice(0, 10),
    leg: "Day one",
  });

  const loadPolars = useCallback(async (id: number) => {
    const loaded = await request<PolarSet[]>(`/api/v1/boats/${id}/polar-sets`);
    setPolars(loaded);
    setPolarId(loaded[0]?.id ?? null);
  }, []);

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
        setBoatTypes(loadedTypes);
        // The class boat leads the list, so it is the boat the page opens on.
        const ordered = classFirst(loadedBoats);
        setBoats(ordered);
        setLeg(loadedRaces.flatMap((race) => race.legs)[0] ?? null);
        const first = ordered[0]?.id ?? null;
        setBoatId(first);
        if (first !== null) {
          await loadPolars(first);
        }
      } catch (reason) {
        if (active) {
          setError(describe(reason));
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [loadPolars]);

  const act = useCallback(
    async (work: () => Promise<void>, report: (message: string) => void = setError) => {
      setBusy(true);
      setError(null);
      setFetchError(null);
      try {
        await work();
      } catch (reason) {
        report(describe(reason));
      } finally {
        setBusy(false);
      }
    },
    [],
  );

  /** A type the crew just added joins the Class list, and the form starts on it. */
  const typeAdded = (created: BoatType) => {
    setBoatTypes((current) => [...current, created]);
    // A new hull's own numbers, and an empty field for a measurement it does not carry: the last
    // class's number never stands under a new class's name (SCRUM-1014).
    const field = (metres: number | null, unit: typeof units.length) =>
      metres === null ? "" : lengthValue(metres, unit).toFixed(2);
    setBoatForm((form) => ({
      ...form,
      type: created.name,
      loa: field(created.loa_m, units.length),
      beam: field(created.beam_m, units.length),
      draft: field(created.draft_m, units.depth),
    }));
    setAddingType(false);
  };

  /** The Class list: the three compiled hulls, then every hull a crew added (SCRUM-951). */
  const classChoices: {
    type: string;
    loa: string | null;
    beam: string | null;
    draft: string | null;
  }[] = useMemo(
    () => [
      ...BOAT_CLASSES.map((hull) => ({ ...hull })),
      ...boatTypes.map((stored) => ({
        type: stored.name,
        loa: stored.loa_m === null ? null : stored.loa_m.toFixed(2),
        beam: stored.beam_m === null ? null : stored.beam_m.toFixed(2),
        draft: stored.draft_m === null ? null : stored.draft_m.toFixed(2),
      })),
    ],
    [boatTypes],
  );

  /**
   * The form's fields as the request's body: the hull, the name, the three dimensions and, when the
   * crew typed one, the sail inventory (SCRUM-1011). An empty field sends no inventory at all, so a
   * new boat keeps the default sails and an edit keeps the ones the boat already has.
   */
  const boatBody = () => {
    const sails = boatForm.sails
      .split(",")
      .map((name) => name.trim())
      .filter((name) => name !== "");
    return {
      // The hull is typed, so two J/120s can be told apart from a different class (SCRUM-676).
      type: boatForm.type.trim() || DEFAULT_BOAT.type,
      name: boatForm.name.trim() || DEFAULT_BOAT.name,
      loa_m: lengthInMetres(Number(boatForm.loa), units.length),
      beam_m: lengthInMetres(Number(boatForm.beam), units.length),
      draft_m: lengthInMetres(Number(boatForm.draft), units.depth),
      ...(sails.length > 0 ? { sails } : {}),
    };
  };

  /**
   * Save the form: a new boat, or the changes to the chosen one (SCRUM-966).
   *
   * An edit is a PATCH of the fields the form shows, so the boat keeps its id, its inventory and
   * the plans already saved against it; only the numbers the crew corrected change.
   */
  const saveBoat = () =>
    act(async () => {
      const body = boatBody();
      const chosen = boats.find((candidate) => candidate.id === boatId);
      if (editingBoat && chosen !== undefined) {
        const updated = await patchJson<Boat>(`/api/v1/boats/${chosen.id}`, body);
        setBoats((current) =>
          classFirst(current.map((candidate) => (candidate.id === updated.id ? updated : candidate))),
        );
        setEditingBoat(false);
        setAddingBoat(false);
        return;
      }
      const created = await postJson<Boat>("/api/v1/boats", body);
      setBoats((current) => classFirst([...current, created]));
      setBoatId(created.id);
      setAddingBoat(false);
      await loadPolars(created.id);
    });

  /** The form opens on the chosen boat's own values, in the page's units (SCRUM-966). */
  const startEditBoat = () => {
    if (chosenBoat === null) {
      return;
    }
    // A measurement the boat does not carry reads as an empty field, not as the last boat's number.
    const shown = (metres: number | null | undefined, unit: typeof units.length) =>
      metres === null || metres === undefined ? "" : lengthValue(metres, unit).toFixed(2);
    setBoatForm({
      type: boatType(chosenBoat),
      name: chosenBoat.name,
      loa: shown(chosenBoat.loa_m, units.length),
      beam: shown(chosenBoat.beam_m, units.length),
      draft: shown(chosenBoat.draft_m, units.depth),
      // The boat's own sails, so an edit that touches nothing else sends the list back unchanged.
      sails: (chosenBoat.sails ?? []).map((sail) => sail.name).join(", "),
    });
    setEditingBoat(true);
    setAddingBoat(true);
    setDeletingBoat(false);
  };

  /**
   * Remove the chosen boat, after the question (SCRUM-966).
   *
   * A saved plan pins its own numbers, so it never changes with the boat it was made for: the
   * question says so, and the page moves to another boat or to the empty state.
   */
  const deleteBoat = () =>
    act(async () => {
      if (chosenBoat === null) {
        return;
      }
      await remove(`/api/v1/boats/${chosenBoat.id}`);
      const rest = classFirst(boats.filter((candidate) => candidate.id !== chosenBoat.id));
      setBoats(rest);
      setDeletingBoat(false);
      setEditingBoat(false);
      setAddingBoat(false);
      const next = rest[0];
      if (next === undefined) {
        setBoatId(null);
        setPolars([]);
        setPolarId(null);
        setPlan(null);
        return;
      }
      chooseBoat(next.id);
    });

  /** A plan belongs to the boat it was made for, so another boat starts from nothing. */
  const chooseBoat = (id: number) => {
    setBoatId(id);
    setPolarId(null);
    setPlan(null);
    setPlannedWith(null);
    setCursor(null);
    // A polar list that cannot be read used to be an unhandled rejection: the button stayed
    // disabled and nothing on screen said why (SCRUM-878).
    void loadPolars(id).catch((reason: unknown) => setError(describe(reason)));
  };

  /** Any edit after a confirmation makes the confirmed course no longer what is on screen. */
  const changeCourse = (next: Waypoint[]) => {
    setCourse(next);
    // A mark that left the course takes its modal with it; the marks after it keep their labels.
    const keeps = (current: number | null) =>
      current !== null && current < next.length ? current : null;
    setSelectedMark(keeps);
    setEditingMark(keeps);
    setSelectedCourseId(null);
  };

  /** A stored course is the course on screen: its marks, and the id the next plan will name. */
  const showStoredCourse = (stored: Course) => {
    setCourse(
      [...stored.marks]
        .sort((left, right) => left.position - right.position)
        .map((mark) => ({
          name: mark.name,
          latitude: mark.latitude,
          longitude: mark.longitude,
          // The stored constraint comes back with the course, so the next plan still reads it.
          rounding: roundingOf(mark.rounding),
        })),
    );
    setSelectedCourseId(stored.id);
    // A stored course can be an ocean away from the view on screen, and a chart that stays put reads
    // as a course that did not load (SCRUM-861). The same fit an import asks for.
    setFitToken((token) => token + 1);
  };

  /** Store the marks as the leg's course and make them the course on screen. */
  const storeCourse = async (combined: Waypoint[], fileName: string) => {
    if (leg === null) {
      // No race to store it against yet: the marks wait on screen and are stored with the leg.
      changeCourse(combined);
      setFitToken((token) => token + 1);
      return;
    }
    const stored = await postJson<Course>(`/api/v1/legs/${leg.id}/courses`, {
        kind: "verified",
        // The file is the provenance: a stored course says where its marks came from.
        source_quote: `Imported from ${fileName}`.slice(0, 480),
        marks: toMarks(combined).map((mark, position) => ({
          ...mark,
          position,
        })),
      });
      setCourse(combined);
      setSelectedCourseId(stored.id);
      setLibraryVersion((version) => version + 1);
    // The whole course, appended marks included: the crew is looking at what just arrived.
    setFitToken((token) => token + 1);
  };

  /**
   * An uploaded file is a course like any other: stored against the leg, then chosen — unless the
   * leg already holds this course, in which case the crew is asked before anything is stored
   * (SCRUM-788). The file on disk is usually the same file that was imported last time.
   */
  const importCourse = (imported: Waypoint[], fileName: string) =>
    act(async () => {
      if (leg === null) {
        await storeCourse(imported, fileName);
        return;
      }
      const storedCourses = await request<Course[]>(`/api/v1/legs/${leg.id}/courses`);
      const match = storedCourses.find((held) =>
        sameCourse(
          imported,
          [...held.marks].sort((left, right) => left.position - right.position),
        ),
      );
      if (match) {
        setDuplicate({ stored: match, combined: imported, fileName });
        return;
      }
      await storeCourse(imported, fileName);
    });

  /**
   * A file replaces the marks on the chart, and asks once when marks are already drawn: the question
   * arrives at the moment its answer matters (SCRUM-892, note 6).
   */
  const offerImport = (imported: Waypoint[], fileName: string) => {
    if (course.length > 0) {
      setPendingGpx({ waypoints: imported, fileName });
      return;
    }
    void importCourse(imported, fileName);
  };

  /** The crew said the stored course is the one they meant: use it and store nothing. */
  const acceptDuplicate = () => {
    if (duplicate === null) {
      return;
    }
    const { stored } = duplicate;
    setDuplicate(null);
    showStoredCourse(stored);
    setLibraryVersion((version) => version + 1);
    setFitToken((token) => token + 1);
  };

  /** The crew said the file is a course of its own after all: store it as an import always did. */
  const importDuplicate = () => {
    if (duplicate === null) {
      return;
    }
    const { combined, fileName } = duplicate;
    setDuplicate(null);
    void act(() => storeCourse(combined, fileName));
  };

  /** Pressing the chosen row clears the choice; its marks stay on the chart as page state. */
  const clearStoredCourse = () => setSelectedCourseId(null);

  /** Deleting the course the planner was using leaves its marks on screen as an unsaved course. */
  const forgetCourse = (stored: Course) => {
    if (stored.id === selectedCourseId) {
      setSelectedCourseId(null);
    }
    // A question about a course that has just been deleted has no answer that means anything: the
    // "already stored" message used to stay up after the course went, over a file that now imports
    // cleanly (SCRUM-846).
    setDuplicate((asked) =>
      asked !== null && asked.stored.id === stored.id ? null : asked,
    );
  };

  const changeConditions = (next: ConditionInputs) => setConditions(next);

  // What the modal was opened with, so Cancel can put the marks and conditions back (SCRUM-770).
  // The refs are filled in by effects, not while rendering: an edit must not overwrite the snapshot.
  const latest = useRef<{
    course: Waypoint[];
    conditions: ConditionInputs;
    fetched: { note: string; source: ConditionsSource } | null;
  }>({ course, conditions, fetched });
  const opened = useRef<typeof latest.current | null>(null);
  useEffect(() => {
    latest.current = { course, conditions, fetched };
  }, [course, conditions, fetched]);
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
      setCourse(before.course);
      setConditions(before.conditions);
      setFetched(before.fetched);
      setSelectedCourseId(null);
      // A question never answered goes with the modal it was asked in.
      setDuplicate(null);
      setPendingGpx(null);
    }
    onClosePlanning();
  };

  // The recorded depth is read once, like the model list. A failed request leaves the notice out:
  // the plan's own warnings still say depth was not checked, and a notice about a grid nobody
  // could describe would be a guess.
  useEffect(() => {
    let live = true;
    request<DepthReport>("/api/v1/depth")
      .then((body) => {
        if (live) {
          setDepthReport(body);
        }
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);

  // The model list is read once; a page whose request fails keeps the automatic chain, which is
  // what the form shows when it has no models to offer.
  useEffect(() => {
    let live = true;
    request<ForecastModel[]>("/api/v1/forecast-models")
      .then((body) => {
        if (live) {
          setModels(body);
        }
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);

  /**
   * A model the crew picks changes what the card reads at once (SCRUM-842).
   *
   * The reading itself runs in the effect below, so the choice has one path, not two.
   */
  const changeModel = (model: string) => setWindModel(model);

  // The start card says what the hour holds without being asked (SCRUM-891): the four boxes and
  // their button are gone, so a course, a start or a model change reads the hour again. The reading
  // is not a plan input — the API reads the series itself — and it does not set the page busy: a
  // crew may press Plan while it is in flight.
  useEffect(() => {
    const first = course[0];
    if (leg === null || first === undefined) {
      return;
    }
    let live = true;
    // The plan keeps the time the crew typed; only the weather window moves when it would straddle
    // now, which the form moves to the next whole hour (SCRUM-858).
    const starts = startsAt(conditions.startDate, conditions.startTime);
    const window = fetchWindow(starts);
    const query = new URLSearchParams({
      latitude: String(first.latitude),
      longitude: String(first.longitude),
      start: window.start,
      end: window.end,
    });
    if (windModel) {
      query.set("model", windModel);
    }
    void (async () => {
      try {
        const fetchedReport = await request<ConditionsReport>(
          `/api/v1/conditions?${query.toString()}`,
        );
        if (!live) {
          return;
        }
        // The page says what that hour holds; the plan asks the API for the series itself.
        const got = noteOf(fetchedReport, starts);
        const moved = window.moved
          ? ` The window starts ${window.start.slice(11, 16)} UTC, the next whole hour: a start` +
            " at or before now cannot be met by one archived and one forecast series."
          : "";
        setFetched({
          note: `${got.note}${moved}`,
          source: windModel ? { ...got.source, model: windModel } : got.source,
        });
        setReport(fetchedReport);
        setFetchError(null);
      } catch (reason) {
        if (live) {
          setFetchError(describe(reason));
        }
      }
    })();
    return () => {
      live = false;
    };
    // The start, the first mark and the model are the whole input of a reading.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    leg,
    course[0]?.latitude,
    course[0]?.longitude,
    conditions.startDate,
    conditions.startTime,
    windModel,
  ]);

  const createRace = () =>
    act(async () => {
      const created = await postJson<Race>("/api/v1/events", {
        name: raceForm.name.trim() || "Race",
        starts_on: raceForm.date,
        time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        legs: [{ number: 1, name: raceForm.leg.trim() || "Day one" }],
      });
      setLeg(created.legs[0] ?? null);
    });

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
      let courseId = selectedCourseId;
      if (courseId === null) {
        // Marks are sent with their index: the drawn order is the order they are sailed in.
        const saved = await postJson<{ id: number }>(`/api/v1/legs/${leg.id}/courses`, {
          kind: "verified",
          marks: toMarks(course).map((mark, position) => ({
            ...mark,
            position,
          })),
        });
        courseId = saved.id;
        setSelectedCourseId(saved.id);
        setLibraryVersion((version) => version + 1);
      }
      const body: PlanRequest = planRequestFor({
        courseId,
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
        checkedNow = await postJson<ValidationReport>(
          `/api/v1/legs/${leg.id}/validation`,
          { course_id: courseId, positions },
        );
      } finally {
        setChecking(false);
      }
      setChecked({ courseId, report: checkedNow });
      setSelectedFinding(null);
      setFocusPoint(null);
      if (checkedNow.blocking.length > 0) {
        // A refused route offers the way to fix it (SCRUM-937): the first blocking finding — the
        // order the panel shows — is selected, its mark is picked, and the chart flies there, so the
        // crew lands on the row and the water it names instead of hunting for them.
        const first = checkedNow.blocking[0];
        if (first !== undefined) {
          setSelectedFinding(0);
          setSelectedMark(markIndexIn(first.waypoint, course.length));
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
    setOpenSavedId(saved.id);
    setRouted(saved.inputs.route);
    setCourse(
      saved.inputs.marks.map((mark) => ({
        name: mark.name,
        latitude: mark.latitude,
        longitude: mark.longitude,
        ...(mark.rounding === "port" || mark.rounding === "starboard"
          ? { rounding: mark.rounding }
          : {}),
      })),
    );
    // The course the plan named is the one it is shown against, even if the list has moved on.
    setSelectedCourseId(saved.inputs.request.course_id);
    setFitToken((token) => token + 1);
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
  const printChanges = useMemo(() => sailChanges(readings), [readings]);

  /**
   * Print the plan: take the chart's picture now, mount the print view, and let the browser's own
   * dialog do the rest. A chart licensed for display only is not captured, and the print says why.
   */
  const printPlan = () => {
    const shot = chartPrintable(chart).printable ? (capture.current?.() ?? null) : null;
    // A saved PDF takes the page's title as its name, so for as long as the dialog is up the title
    // is the course and the day (SCRUM-869).
    if (titleBeforePrint.current === null) {
      titleBeforePrint.current = document.title;
    }
    document.title = printFileName(leg?.name ?? raceForm.name);
    setPicture(shot);
    // No picture is nothing to wait for; the copy says why the chart is missing.
    setPictureReady(shot === null);
    setPrinting(true);
    setPrintJob((job) => job + 1);
  };
  const markPictureReady = useCallback(() => setPictureReady(true), []);

  // The view must be in the document before the dialog opens, so it is printed from the effect that
  // follows the render. `afterprint` is the browser saying the dialog has closed: the copy goes then.
  // The listener goes on before print(), because a browser whose print() blocks until the dialog
  // closes fires `afterprint` inside the call, and a listener added afterwards never sees it
  // (SCRUM-875).
  useEffect(() => {
    if (!printing || !pictureReady) {
      return;
    }
    const done = () => {
      setPrinting(false);
      setPrintJob(0);
      if (titleBeforePrint.current !== null) {
        document.title = titleBeforePrint.current;
        titleBeforePrint.current = null;
      }
    };
    window.addEventListener("afterprint", done);
    window.print();
    return () => window.removeEventListener("afterprint", done);
  }, [printing, pictureReady, printJob]);

  const polar = polars.find((candidate) => candidate.id === polarId) ?? null;
  // The boats the filter leaves (SCRUM-892, note 7): every boat while the box is empty, then the ones
  // whose name holds what was typed. Nothing new is asked of the API; the list is already here.
  const boatQuery = boatFilter.trim().toLowerCase();
  const shownBoats =
    boatQuery === ""
      ? boats
      : boats.filter((candidate) => candidate.name.toLowerCase().includes(boatQuery));
  // The rows' names, with the saved date on two that would otherwise read the same (SCRUM-966).
  const boatNames = new Map(boats.map((candidate, index) => [candidate.id, boatLabels(boats)[index]]));
  // The other boats that read the chosen boat's table: the hull's table is one table (SCRUM-973).
  const chosenBoat = boats.find((candidate) => candidate.id === boatId) ?? null;
  const sameTableBoats =
    chosenBoat === null
      ? []
      : boats
          .filter(
            (candidate) =>
              candidate.id !== chosenBoat.id && boatType(candidate) === boatType(chosenBoat),
          )
          .map((candidate) => candidate.name);
  const margin = Number(conditions.marginPercent);

  /**
   * The polar import lives with the polar chart below; the button takes the crew to its file field.
   * The form is closed once the boat has a set (SCRUM-674), so the button opens it first and then
   * waits a tick for the field to be on the page before it takes the focus.
   */
  const focusPolarImport = () => {
    const opener = document.querySelector<HTMLElement>('[data-testid="show-polar-form"]');
    opener?.click();
    window.setTimeout(() => {
      const field = document.getElementById("polar-import-file");
      if (field instanceof HTMLElement) {
        field.scrollIntoView?.({ block: "center" });
        field.focus();
      }
    }, 0);
  };
  // The glyph legend names where the plan's sampled wind and current came from, and only the
  // fetched report knows that: a typed reading is named as typed.
  // The boat the polar strip is about, so the ORC link and its line can name it (SCRUM-935).
  const polarBoat = boats.find((candidate) => candidate.id === boatId) ?? null;
  const glyphSource = report
    ? `${report.wind.source}; current from ${report.current.stations.join(", ")}`
    : "the conditions entered in the form";

  // The chart's own conditions (SCRUM-738): the hour the time bar names, the point on screen and
  // the report for both. It needs no plan — a crew that has planned nothing still reads what the
  // weather is doing where they are looking — and nothing here feeds the plan's maths.
  const [openedAt] = useState(() => stepHour(new Date(), 0).toISOString());
  const hour = shownAt ?? openedAt;
  // The hour the chart asks about, for the browser suite's bridge (SCRUM-1062). It publishes
  // nothing unless the page was opened with `?debug-map=1`.
  useEffect(() => {
    publishE2E({ hour });
  }, [hour]);
  const [centre, setCentre] = useState<[number, number]>(START_CENTRE);
  const [chartAnswer, setChartAnswer] = useState<
    | { at: string; report: ConditionsReport; error: null }
    | { at: string; report: null; error: string }
    | null
  >(null);
  // Bumped by the retry: the same hour and place are asked for once more.
  const [chartTry, setChartTry] = useState(0);
  // Whether that retry is still out, so the readout can say what it is doing (SCRUM-952).
  const [chartTrying, setChartTrying] = useState(false);
  // A drawn course is where the plan starts, so its first mark wins over the centre; the primitives
  // are what the effect depends on, not the mark object the editor rebuilds on every edit.
  const startMark = course[0] ?? null;
  const placeLatitude = startMark?.latitude ?? centre[1];
  const placeLongitude = startMark?.longitude ?? centre[0];
  const placeName = startMark === null ? "Chart centre" : `${startMark.name} (start mark)`;

  useEffect(() => {
    const { start, end } = conditionsWindow(hour);
    const query = new URLSearchParams({
      latitude: String(placeLatitude),
      longitude: String(placeLongitude),
      start,
      end,
    });
    let live = true;
    request<ConditionsReport>(`/api/v1/conditions?${query.toString()}`)
      .then((body) => {
        if (!live) {
          return;
        }
        setChartTrying(false);
        const answer = readableReport(body);
        setChartAnswer(
          answer === null
            ? {
                at: hour,
                report: null,
                // A missing series is said in the words the retry uses, so the reason and the
                // control agree about what is being fetched (SCRUM-952).
                error:
                  `${missingDataLine("wind")} No wind or current series came back for ` +
                  "this hour and place; press Retry the wind.",
              }
            : { at: hour, report: answer, error: null },
        );
      })
      .catch((reason: unknown) => {
        // A refusal is named where the values would be: a failed fetch is not an empty sky.
        if (live) {
          setChartTrying(false);
          setChartAnswer({ at: hour, report: null, error: describe(reason) });
        }
      });
    return () => {
      live = false;
    };
  }, [hour, placeLatitude, placeLongitude, chartTry]);

  // An answer is only shown under the hour it was asked for, so a step change never puts last
  // hour's numbers under this hour's clock while the new fetch is still out.
  const chartNow = chartAnswer?.at === hour ? chartAnswer.report : null;
  const chartError = chartAnswer?.at === hour ? chartAnswer.error : null;
  const chartReadingNow = chartNow === null ? null : chartReading(chartNow, hour);

  // The three ticks of the readiness bar (SCRUM-892, note 19), and one value the ticks and the
  // button both read, so they cannot disagree.
  const startSet = conditions.startDate.trim() !== "" && conditions.startTime.trim() !== "";
  const boatSet = boatId !== null && polarId !== null;
  const courseSet = course.length >= 2;
  const ready = leg !== null && courseSet && boatSet && startSet;
  // Every piece the plan needs and has not got, each in the words of the control it is chosen with
  // (SCRUM-878, SCRUM-937): the control is absent while this list is not empty, so these sentences
  // are the whole answer to "where is Plan the route".
  const planMissing: string[] = [];
  if (leg === null) {
    planMissing.push("Save the race before the leg can be planned.");
  } else {
    if (!courseSet) {
      planMissing.push("Draw at least two marks in Available courses before the leg can be planned.");
    }
    if (boatId === null) {
      planMissing.push("Choose the boat in Boat and polar before the leg can be planned.");
    } else if (polarId === null) {
      // A polar belongs to a type, so the sentence names it and both ways out (SCRUM-1041).
      const hull = chosenBoat?.type;
      planMissing.push(
        (hull ? `The type ${hull}` : "This boat's type") +
          " has no polar set yet: load its table in Boat and polar, or choose a boat of a " +
          "type that has one, then plan.",
      );
    }
    if (!startSet) {
      planMissing.push("Set the start date and the start time in Start before the leg can be planned.");
    }
  }

  // The check names the stored course the planner has, or — after an edit — none, which Check
  // answers by storing the marks first (SCRUM-885). The marks on screen are the route it asks about.
  const checkCourseId = selectedCourseId;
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
  const checkStale = checked !== null && checked.courseId !== checkCourseId;
  const validationError = checkFailure;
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
        let courseId = selectedCourseId;
        if (courseId === null) {
          // Marks are sent with their index: the drawn order is the order they are sailed in.
          const saved = await postJson<{ id: number }>(`/api/v1/legs/${leg.id}/courses`, {
            kind: "verified",
            marks: toMarks(course).map((mark, position) => ({
              ...mark,
              position,
            })),
          });
          courseId = saved.id;
          setSelectedCourseId(saved.id);
          setLibraryVersion((version) => version + 1);
        }
        const report = await postJson<ValidationReport>(
          `/api/v1/legs/${leg.id}/validation`,
          { course_id: courseId, positions },
        );
        setChecked({ courseId, report });
        // A new answer is a new list: nothing in the old one stays selected.
        setSelectedFinding(null);
        setFocusPoint(null);
      } catch (reason) {
        setCheckFailure(describe(reason));
      } finally {
        setChecking(false);
      }
    });

  return (
    <>
      {/* The chart is the page: the chrome floats over it, and the panels sit in the drawer. */}
      <div className="fixed inset-0 z-0 print:hidden" role="group" aria-label="Course chart">
        <CourseMap
          course={course}
          chart={chart}
          overlays={overlays}
          legs={plan?.legs ?? NO_LEGS}
          glyphSource={glyphSource}
          fitToken={fitToken}
          panelInset={drawerOpen ? panelWidth : 0}
          boat={boat}
          ribbon={ribbon}
          captureRef={capture}
          sailChanges={printChanges}
          onCentre={(latitude, longitude, zoom) => {
            setCentre([longitude, latitude]);
            // The footer's copied report names the chart's zoom (SCRUM-680); it is reported to the
            // page rather than read from the map, which owns the camera.
            onCamera?.(Number(zoom.toFixed(1)));
          }}
          selected={selectedMark}
          onSelect={setSelectedMark}
          editing={editingMark}
          onEditMark={setEditingMark}
          onEdit={(index, change) => changeCourse(moveWaypoint(course, index, change))}
          onDelete={(index) => changeCourse(removeWaypoint(course, index))}
          onAdd={(latitude, longitude) =>
            changeCourse(
              addWaypoint(course, {
                name: `Mark ${course.length + 1}`,
                latitude: Number(latitude.toFixed(5)),
                longitude: Number(longitude.toFixed(5)),
              }),
            )
          }
          onMove={(index, latitude, longitude) =>
            changeCourse(
              moveWaypoint(course, index, {
                latitude: Number(latitude.toFixed(5)),
                longitude: Number(longitude.toFixed(5)),
              }),
            )
          }
          findings={findings}
          selectedFinding={selectedFinding}
          onSelectFinding={setSelectedFinding}
          focus={placeFocus ?? focusPoint}
          panelOpen={drawerOpen}
        />
        {/* The crew's own position, when the browser will say (SCRUM-739): a course still sets the
            first view, so the ask happens only on a page that opened with no course. */}
        <CrewLocation
          askOnLoad={course.length === 0}
          onLocate={(fix) =>
            setFocusPoint((previous) => ({
              latitude: fix.latitude,
              longitude: fix.longitude,
              token: (previous?.token ?? 0) + 1,
            }))
          }
        />
      </div>

      {/*
        What the chart is showing, at the hour the time bar names (SCRUM-738): the readout is there
        before a plan exists and stays there after one, because it answers a different question.
      */}
      {courseSet ? (
        <ChartReadout
          reading={chartReadingNow}
        at={hour}
        start={openedHour ?? openedAt}
        step={stepLabel}
        latitude={placeLatitude}
        longitude={placeLongitude}
        place={placeName}
        waveNote={waveNotice(chartNow)}
        error={chartError}
          units={units}
          bearings={bearings}
          retrying={chartTrying}
          onRetry={() => {
            setChartTrying(true);
            setChartTry((attempt) => attempt + 1);
          }}
        />
      ) : null}

      {/*
        The route check's findings, beside the chart they mark (SCRUM-659). The list selects a
        finding and centres it; the list and the markers read one order, `findingsOf`.
      */}
      {course.length === 0 || (validation === null && validationError === null && !checking) ? null : (
        <ValidationPanel
          report={validation}
          // The findings name the marks with no side; the page holds the course, so it names the
          // marks that do carry one, in one sentence (SCRUM-965).
          rounding={course.flatMap((mark, index) =>
            mark.rounding === "port" || mark.rounding === "starboard"
              ? [{ waypoint: labels(course.length)[index], side: mark.rounding }]
              : [],
          )}
          error={validationError}
          // The check holds no wind or current series (SCRUM-944); the page does, so it names the
          // ones it could not read for this hour rather than letting the plan read as complete.
          missing={chartError === null ? [] : ["wind and current series"]}
          busy={checking}
          blocked={checkBlocker}
          stale={checkStale}
          selected={selectedFinding}
          onCheck={() => void checkRoute()}
          onSelect={(finding, index) => {
            setSelectedFinding(index);
            // The zoom also picks the mark the finding names, so the next drag or arrow key acts on
            // it instead of the crew hunting for it under the marker (SCRUM-927).
            setSelectedMark(markIndexIn(finding.waypoint, course.length));
            setFocusPoint({
              latitude: finding.latitude,
              longitude: finding.longitude,
              token: Date.now(),
            });
          }}
        />
      )}

      {/*
        The plan's clock sits on the chart, where the boat it moves is (SCRUM-843). It is only there
        once a plan exists: before that there are no minutes to scrub and no samples to read.
      */}
      {plan !== null && cursor !== null && readings.length > 0 ? (
        <PlanTimeline
          plan={plan}
          readings={readings}
          seconds={cursor}
          onChange={setCursor}
          report={report}
          units={units}
        />
      ) : null}

      {/*
        Setting a plan up happens in the modal (SCRUM-706): course, boat, polar and the conditions
        they are planned with. Its Plan closes it and shows the schedule in the drawer below.
      */}
      {planningOpen ? (
        <PlanningModal
          title="Route planning"
          onClose={onClosePlanning}
          onCancel={cancelPlanning}
          onDone={onClosePlanning}
          bar={
            leg === null ? null : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <ul
                    className="m-0 flex list-none flex-wrap items-center gap-4 p-0 text-sm"
                    aria-label="What the plan needs"
                  >
                    <li data-testid="tick-course" data-set={courseSet}>
                      <span aria-hidden="true">{courseSet ? "✓" : "○"}</span> Course chosen
                      {course.length > 0
                        ? ` · ${course.length} mark${course.length === 1 ? "" : "s"}`
                        : ""}
                    </li>
                    <li data-testid="tick-boat" data-set={boatSet}>
                      <span aria-hidden="true">{boatSet ? "✓" : "○"}</span> Boat and polar
                    </li>
                    <li data-testid="tick-start" data-set={startSet}>
                      <span aria-hidden="true">{startSet ? "✓" : "○"}</span> Start time
                    </li>
                  </ul>
                  {/* One press plans the route (SCRUM-906, decision in SCRUM-913): the check runs
                      first and a refused route stops before the plan. The one control is absent,
                      not grey, until the three inputs are set (SCRUM-937), and the list below names
                      each missing piece and the panel it is chosen in. */}
                  {ready ? (
                    <button
                      type="button"
                      className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:border-hairline disabled:text-muted disabled:opacity-50"
                      disabled={busy}
                      data-testid="plan-leg"
                      onClick={() => void planLeg()}
                    >
                      Plan the route
                    </button>
                  ) : null}
                </div>
                {!busy && planMissing.length > 0 ? (
                  <ul
                    className="m-0 flex list-none flex-col gap-1 p-0 text-sm text-muted"
                    data-testid="plan-blocked"
                  >
                    {planMissing.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                ) : null}
              </>
            )
          }
        >
          {/* One column, three cards and the bar (SCRUM-892, SCRUM-955): the courses, the boat and
              its polar, the start, then the bar that says when the leg can be planned. */}
          <section className="flex flex-col gap-[0.9rem]" aria-label="Run page">
      {error ? (
        <p className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-sm text-alert-ink" role="alert">
          {error}
        </p>
      ) : null}

      {/*
        The course comes first (SCRUM-767): the crew imports the SI/NOR before it has a boat, a polar
        or a race, and the marks are page state until the race exists and the course is confirmed.
      */}
      {/*
        A stored course belongs to a leg, so the leg's list appears with the race (SCRUM-766).
        Before that the marks are page state: they are stored when a race exists.
      */}
      {leg === null ? null : (
        <CourseLibrary
          legId={leg.id}
          selectedId={selectedCourseId}
          marksOnScreen={course.length}
          screenDistance={
            course.length > 1
              ? formatDistance(courseDistanceNm(course), units.distance, 1)
              : undefined
          }
          units={units}
          unsaved={selectedCourseId === null && course.length > 0}
          disabled={busy}
          refreshToken={libraryVersion}
          onSelect={showStoredCourse}
          onClear={clearStoredCourse}
          onDeleted={forgetCourse}
        />
      )}
      {/* Under the list: the file, then the one line that says how a mark is added (SCRUM-892,
          notes 5, 16 and 17). The row is how a course is chosen, so no button repeats it
          (SCRUM-975). */}
      <div className="flex flex-wrap items-center gap-3">
        <GpxImport disabled={busy} onImport={offerImport} />
        {/* The note about the file sits with the control that chooses it (SCRUM-1016). */}
        <span className="max-w-[60ch] text-sm text-muted" data-testid="gpx-note">
          A GPX file is read in this browser and is never uploaded.
        </span>
      </div>
      <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="mark-hint">
        Click the water to add a mark.
      </p>

      {pendingGpx === null ? null : (
        <div
          className="flex flex-wrap items-center gap-3 rounded-[0.6rem] border border-hairline bg-panel px-4 py-3"
          role="group"
          aria-label="Replace the marks on the chart"
        >
          <span role="status" className="m-0 text-sm text-muted">
            Replace the {course.length} mark{course.length === 1 ? "" : "s"} on the chart?
          </span>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent"
            onClick={() => {
              const held = pendingGpx;
              setPendingGpx(null);
              if (held !== null) {
                void importCourse(held.waypoints, held.fileName);
              }
            }}
          >
            Replace them
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
            onClick={() => setPendingGpx(null)}
          >
            Keep them
          </button>
        </div>
      )}

      {duplicate === null ? null : (
        <DuplicateCourse
          stored={duplicate.stored}
          onUse={acceptDuplicate}
          onImportAgain={importDuplicate}
        />
      )}

      <section
        className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
        aria-label="Boat"
      >
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="m-0 text-xl font-bold">Boat and polar</h2>
          {boats.length > 0 ? (
            <div className="flex flex-wrap items-baseline gap-3">
              {/* Add boat stays after a save, so a second boat never needs a reload (SCRUM-966). */}
              <button
                type="button"
                className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline"
                disabled={busy}
                data-testid="show-boat-form"
                onClick={() => {
                  setEditingBoat(false);
                  setDeletingBoat(false);
                  setAddingBoat(true);
                }}
              >
                Add boat
              </button>
              <button
                type="button"
                className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline disabled:cursor-default disabled:opacity-50"
                disabled={busy || chosenBoat === null}
                data-testid="edit-boat"
                onClick={startEditBoat}
              >
                Edit boat
              </button>
              <button
                type="button"
                className="cursor-pointer border-0 bg-transparent px-[0.3rem] py-[0.2rem] text-muted underline disabled:cursor-default disabled:opacity-50"
                disabled={busy || chosenBoat === null}
                data-testid="delete-boat"
                onClick={() => {
                  setEditingBoat(false);
                  setAddingBoat(false);
                  setDeletingBoat(true);
                }}
              >
                Delete boat
              </button>
            </div>
          ) : null}
        </div>
        <p className="m-0 max-w-[70ch] text-sm text-muted">
          The hull the polar is estimated from. The J/120 values are the class boat.
        </p>
        {boats.length > 0 ? (
          <div className="flex flex-col gap-2">
            {/* Three ways to give a boat, on one row (SCRUM-892, note 18): the field first, then
                the crew's own table, then ORC. The filter and the list share one field, so the row
                reads as three ways rather than four (SCRUM-955). */}
            <div className="flex flex-wrap items-end gap-3">
              <div className="flex min-w-[12rem] flex-1 flex-col gap-1 text-[0.8rem] text-muted">
                Boat
                <input
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  aria-label="Filter the boats"
                  data-testid="boat-filter"
                  placeholder="Type part of a name, then Enter"
                  value={boatFilter}
                  disabled={busy}
                  onChange={(event) => setBoatFilter(event.target.value)}
                  onKeyDown={(event) => {
                    const first = shownBoats[0];
                    if (event.key === "Enter" && first !== undefined) {
                      event.preventDefault();
                      chooseBoat(first.id);
                    }
                  }}
                />
                <select
                  className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                  aria-label="Boat"
                  data-testid="select-boat"
                  value={boatId ?? ""}
                  disabled={busy}
                  onChange={(event) => chooseBoat(Number(event.target.value))}
                >
                  {shownBoats.map((boat) => (
                    <option key={boat.id} value={boat.id}>
                      {boatNames.get(boat.id) ?? boat.name}
                    </option>
                  ))}
                </select>
                {shownBoats.length === 0 ? <span>No boat matches</span> : null}
              </div>
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
                disabled={busy}
                data-testid="import-polar-table"
                onClick={focusPolarImport}
              >
                Import a table
              </button>
              {/* The way to a boat's own certificate, where the source publishes one (SCRUM-935).
                  It is a link, not a button that does nothing: ORC grants a crew their certificate
                  and sells a Speed Guide, and neither may be fetched and kept by this app. */}
              <a
                className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent no-underline"
                href={ORC_SEARCH_URL}
                target="_blank"
                rel="noopener noreferrer"
                data-testid="find-at-orc"
              >
                Find at ORC
              </a>
            </div>
            <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="orc-note">
              {polarBoat === null
                ? "Pick a boat above, or import your own table."
                : orcSearchNote(polarBoat)}
            </p>
            {/* A hull the list does not hold: add it once, with the table its boats start from
                (SCRUM-951). The type is stored; each boat of it copies the table when saved. */}
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
                disabled={busy}
                data-testid="add-boat-type"
                onClick={() => setAddingType((open) => !open)}
              >
                Add a type
              </button>
              <span className="text-sm text-muted">
                A hull that is not in the Class list, with the table its boats start from.
              </span>
            </div>
            {addingType ? (
              <AddBoatType disabled={busy} onAdded={typeAdded} onError={setError} />
            ) : null}
          </div>
        ) : null}
        {boats.length > 0 ? (
          <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="polar-strip">
            {polar === null ? (
              // A polar belongs to a type, so the strip names it and both ways out (SCRUM-1041).
              <>
                {chosenBoat === null ? "This boat's type" : `The type ${boatType(chosenBoat)}`} has
                no polar: load a table with <b>Import a table</b>, or choose a boat of a type that
                has one. No plan can be made without it.
              </>
            ) : (
              <>
                <span
                  className="inline-block rounded-full border border-accent px-2 py-[0.1rem] text-[0.75rem] tracking-[0.02em] text-accent"
                  data-testid="run-polar"
                >
                  {polar.confidence === "measured"
                    ? "measured polar"
                    : `${polar.confidence} polar`}
                </span>{" "}
                · {polar.name} · source: {polar.source}
              </>
            )}
          </p>
        ) : null}
        {/* The table is the hull's, so a crew reads which other boats plan from it (SCRUM-973,
            SCRUM-966): two boats that read one table are two names here. */}
        {boats.length === 0 || chosenBoat === null ? null : (
          <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="boats-same-table">
            {sameTableBoats.length === 0
              ? `No other boat reads ${boatType(chosenBoat)}'s table.`
              : `Also read by ${boatType(chosenBoat)}'s table: ${sameTableBoats.join(", ")}.`}
          </p>
        )}
        {deletingBoat && chosenBoat !== null ? (
          <div
            className="flex flex-wrap items-center gap-3 rounded-[0.6rem] border border-hairline bg-sea px-4 py-3"
            role="group"
            aria-label="Delete the boat"
          >
            <span role="status" className="m-0 text-sm text-muted">
              Delete {boatNames.get(chosenBoat.id) ?? chosenBoat.name}? A saved plan keeps its own
              numbers.
            </span>
            <button
              type="button"
              className="cursor-pointer rounded-[0.4rem] border border-alert-edge bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-alert-ink disabled:cursor-default disabled:opacity-50"
              disabled={busy}
              data-testid="confirm-delete-boat"
              onClick={deleteBoat}
            >
              Delete it
            </button>
            <button
              type="button"
              className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
              onClick={() => setDeletingBoat(false)}
            >
              Keep it
            </button>
          </div>
        ) : null}
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex max-w-[14rem] flex-col gap-1 text-[0.8rem] text-muted">
            Sail-change margin, %
            <input
              className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
              type="number"
              min={0}
              max={99}
              step="0.5"
              value={conditions.marginPercent}
              onChange={(event) =>
                changeConditions({ ...conditions, marginPercent: event.target.value })
              }
              data-testid="sail-change-margin"
            />
          </label>
          <p className="m-0 max-w-[60ch] text-sm text-muted">
            A sail changes only when the candidate beats the one in force by more than this, so two
            rules a hundredth of a knot apart do not flap on every leg. {Number.isFinite(margin) ? margin : 0}
            % here is {(Number(conditions.marginPercent) / 100).toFixed(3)} in the request.
          </p>
        </div>
        {boats.length === 0 || addingBoat ? (
          <form
            className="flex flex-col gap-3"
            aria-label={editingBoat ? "Edit boat" : "New boat"}
            data-testid={editingBoat ? "edit-boat-form" : "new-boat-form"}
            onSubmit={(event) => {
              event.preventDefault();
              saveBoat();
            }}
          >
          <div className="grid grid-cols-[repeat(auto-fit,minmax(7.5rem,1fr))] gap-3">
            {/* The hull, seeded with the class boat: the three this build compiles in, then
                every hull a crew added with its own table (SCRUM-676, SCRUM-951). */}
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              Class
              <select
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                aria-label="Boat class"
                data-testid="boat-type"
                value={boatForm.type}
                onChange={(event) => {
                  const hull = classChoices.find(
                    (candidate) => candidate.type === event.target.value,
                  );
                  if (hull === undefined) {
                    return;
                  }
                  // The hull's own dimensions replace the last class's, in the page's units. A
                  // measurement the hull does not carry leaves its field empty rather than showing
                  // the last class's number under this class's name (SCRUM-1014).
                  const field = (metres: string | null, unit: typeof units.length) =>
                    metres === null ? "" : lengthValue(Number(metres), unit).toFixed(2);
                  setBoatForm({
                    ...boatForm,
                    type: hull.type,
                    loa: field(hull.loa, units.length),
                    beam: field(hull.beam, units.length),
                    draft: field(hull.draft, units.depth),
                  });
                }}
              >
                {classChoices.map((hull) => (
                  <option key={hull.type} value={hull.type}>
                    {hull.type}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              Name
              <input
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                value={boatForm.name}
                onChange={(event) => setBoatForm({ ...boatForm, name: event.target.value })}
              />
            </label>
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              LOA, {lengthLabel(units.length)}
              <input
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                type="number"
                step="0.01"
                value={boatForm.loa}
                onChange={(event) => setBoatForm({ ...boatForm, loa: event.target.value })}
              />
            </label>
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              Beam, {lengthLabel(units.length)}
              <input
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                type="number"
                step="0.01"
                value={boatForm.beam}
                onChange={(event) => setBoatForm({ ...boatForm, beam: event.target.value })}
              />
            </label>
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              Draft, {lengthLabel(units.depth)}
              <input
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                type="number"
                step="0.01"
                value={boatForm.draft}
                onChange={(event) => setBoatForm({ ...boatForm, draft: event.target.value })}
              />
            </label>
            {/* The sails the boat carries, in the crew's order (SCRUM-1011). The plan reads this
                list, so a leg that flies a sail the boat lacks says so in its warnings. */}
            <label className="flex flex-col gap-1 text-[0.8rem] text-muted">
              Sail inventory
              <input
                className="w-full rounded-[0.4rem] border border-hairline bg-sea px-2 py-[0.35rem] font-[inherit] text-ink"
                value={boatForm.sails}
                placeholder="Mainsail, Genoa 1, Genoa 3, Spinnaker medium"
                list="sail-name-suggestions"
                onChange={(event) => setBoatForm({ ...boatForm, sails: event.target.value })}
                data-testid="boat-sails"
              />
              {/* The table's own spelling, offered as the crew types (SCRUM-1030). */}
              <datalist id="sail-name-suggestions" data-testid="sail-name-suggestions">
                {KNOWN_SAILS.map((sail) => (
                  <option key={sail} value={sail} />
                ))}
              </datalist>
              <span className="text-[0.75rem] text-muted">Comma separated list</span>
            </label>
            {unknownSailNames.length === 0 ? null : (
              <p
                className="m-0 rounded-[0.4rem] border border-warn-edge bg-warn-bg px-2 py-1 text-[0.78rem] text-warn-ink"
                data-testid="sail-name-note"
              >
                The plan cannot choose {unknownSailNames.join(", ")}: the table it reads holds no
                sail by that name. It can choose {SAIL_CHOICES}. A name is kept as it is typed.
                {sailFixes.length === 0 ? null : (
                  <span className="mt-1 flex flex-wrap gap-2">
                    {sailFixes.map((fix) => (
                      <button
                        key={fix.typed}
                        type="button"
                        className="cursor-pointer rounded-[0.35rem] border border-hairline bg-transparent px-[0.45rem] py-[0.1rem] font-[inherit] text-accent"
                        data-testid={`use-sail-${fix.typed}`}
                        onClick={() => acceptSail(fix.typed, fix.suggestion)}
                      >
                        Use {fix.suggestion} for {fix.typed}
                      </button>
                    ))}
                  </span>
                )}
              </p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
              disabled={busy}
              data-testid="create-boat-run"
            >
              {editingBoat ? "Save the changes" : "Save the boat"}
            </button>
            {boats.length > 0 ? (
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
                disabled={busy}
                data-testid="cancel-boat"
                onClick={() => {
                  setAddingBoat(false);
                  setEditingBoat(false);
                }}
              >
                Cancel
              </button>
            ) : null}
          </div>
          </form>
        ) : null}
        {/* The polar card is the page's child, and it follows the boat this card has chosen
            (SCRUM-1015): the choice is handed to it here, so the curve is the chosen hull's. */}
        {isValidElement(children)
          ? cloneElement(children as ReactElement<PolarCardProps>, {
              chosenBoatId: chosenBoat?.id ?? null,
              hull: chosenBoat === null ? null : boatType(chosenBoat),
            })
          : children}
      </section>

      {leg === null && boats.length > 0 ? (
        <>
          <RaceCard form={raceForm} busy={busy} onChange={setRaceForm} onCreate={createRace} />
          {/* Said before a course exists, so a crew looking for the conditions panel knows what
              it waits for (SCRUM-1018). */}
          <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="conditions-when">
            The conditions panel appears once a course exists: it reads the wind and current for
            that course's start.
          </p>
        </>
      ) : null}

      {leg !== null ? (
        <>
          <ConditionsForm
            value={conditions}
            onChange={changeConditions}
            models={models}
            model={windModel}
            onModel={changeModel}
            error={fetchError}
            provenance={fetched?.note ?? null}
            busy={busy}
          />
          {report ? <ConditionsPanel report={report} units={units} /> : null}
          <label className="m-0 flex max-w-[70ch] flex-col gap-1 text-sm text-muted">
            <span className="flex items-center gap-2 text-ink">
              <input
                type="checkbox"
                checked={routed}
                disabled={busy}
                onChange={(event) => setRouted(event.target.checked)}
                data-testid="route-leg"
              />{" "}
              Route along the water
            </span>
            <span>
              Off — the plan follows straight lines between the marks. On — the plan follows the
              water, so the GPX and the CSV show the line found.
            </span>
          </label>

          {/* The water this course is sailed in, when the recorded depth does not cover it
              (SCRUM-880). It stays in the scroll, directly above the pinned bar (SCRUM-911). */}
          <DepthNotice
            report={depthReport}
            points={course}
            courseName={raceForm.name}
            onRecorded={() => {
              request<DepthReport>("/api/v1/depth").then(setDepthReport, () => undefined);
            }}
          />

          <p
            className="m-0 max-w-[70ch] rounded-[0.6rem] border border-hairline bg-panel px-4 py-3 text-[0.8rem] text-muted"
            role="note"
            data-testid="plan-notice"
          >
            {PLAN_IS_NOT_NAVIGATION}
          </p>
        </>
      ) : null}
    </section>
        </PlanningModal>
      ) : null}

      <RunDrawer
        open={drawerOpen}
        onClose={onCloseDrawer}
        plan={plan}
        units={units}
        conditionsNote={fetched?.note ?? null}
        busy={busy}
        onExport={(format) => void exportPlan(format)}
        onPrint={printPlan}
        printable={chartPrintable(chart).printable}
        legId={leg?.id ?? null}
        plannedWith={plannedWith}
        openSavedId={openSavedId}
        onOpenSaved={openSavedPlan}
        atSeconds={cursor}
      />

      {/* The paper copy, mounted only while printing (SCRUM-830). */}
      {printing && plan !== null ? (
        <PlanPrint
          legName={leg?.name ?? "the leg"}
          boatName={boats.find((candidate) => candidate.id === boatId)?.name ?? null}
          plan={plan}
          polar={polar}
          course={course}
          readings={readings}
          picture={picture}
          chart={chart}
          overlays={overlays}
          units={units}
          conditionsNote={fetched?.note ?? null}
          onPictureReady={markPictureReady}
        />
      ) : null}
    </>
  );
}
