// The run page: draw the course on the chart, say what the weather is doing, and read the schedule
// in the drawer. It owns the one request body a plan is made from, so the JSON, the GPX and the CSV
// that leave this page are the same plan — the exports re-post the body that produced the screen.

import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

import {
  type Boat,
  type ConditionsReport,
  type ConditionsSource,
  type Leg,
  type Plan,
  type PlanRequest,
  type PolarSet,
  type Race,
  describe,
  download,
  postJson,
  request,
} from "./api";
import { classFirst } from "./boats";
import { ConditionsForm } from "./ConditionsForm";
import { ConditionsPanel } from "./ConditionsPanel";
import {
  DEFAULT_CONDITIONS,
  type ConditionInputs,
  changeMargin,
  fromReport,
  seriesFromReport,
  startsAt,
  toConditions,
} from "./conditions";
import { CourseMap } from "./CourseMap";
import { CoursePanel } from "./CoursePanel";
import { IntakePanel, type PickedPoint } from "./IntakePanel";
import { type ExportFormat, Schedule } from "./Schedule";
import { type Units, convertLength, inMetres, inUnits, lengthUnit } from "./settings";
import {
  addWaypoint,
  courseDistanceNm,
  labels,
  moveWaypoint,
  sampleCourse,
  toMarks,
  type Waypoint,
} from "./waypoints";

type BoatForm = { name: string; loa: string; beam: string; draft: string };
type RaceForm = { name: string; date: string; leg: string };

const DEFAULT_BOAT: BoatForm = { name: "J/120", loa: "12.09", beam: "3.65", draft: "2.13" };

/** The class boat's metres as the form reads them: feet when the page is set to feet. */
function boatFormIn(units: Units): BoatForm {
  const field = (metres: string) => inUnits(Number(metres), units).toFixed(2);
  return {
    name: DEFAULT_BOAT.name,
    loa: field(DEFAULT_BOAT.loa),
    beam: field(DEFAULT_BOAT.beam),
    draft: field(DEFAULT_BOAT.draft),
  };
}

export function RunPage({
  units = "metric",
  drawerOpen = true,
  onCloseDrawer = () => undefined,
  children,
}: {
  units?: Units;
  /** Whether the panels drawer is open. The shell owns it, because the top bar toggles it. */
  drawerOpen?: boolean;
  onCloseDrawer?: () => void;
  /** Panels the page renders but does not own — the boat's polar view. */
  children?: ReactNode;
}) {
  const [boats, setBoats] = useState<Boat[]>([]);
  const [boatId, setBoatId] = useState<number | null>(null);
  // Whether the Add boat button has opened the form beside the list.
  const [addingBoat, setAddingBoat] = useState(false);
  const [polars, setPolars] = useState<PolarSet[]>([]);
  const [polarId, setPolarId] = useState<number | null>(null);
  const [leg, setLeg] = useState<Leg | null>(null);

  const [course, setCourse] = useState<Waypoint[]>([]);
  const [conditions, setConditions] = useState<ConditionInputs>(DEFAULT_CONDITIONS);
  // What a fetch put in the form, and the provenance the plan must carry while it is there.
  const [fetched, setFetched] = useState<{ note: string; source: ConditionsSource } | null>(null);
  // The whole fetched report, kept so the tide and waves can be shown and the plan can walk it.
  const [report, setReport] = useState<ConditionsReport | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [plannedWith, setPlannedWith] = useState<PlanRequest | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // An imported course is unconfirmed until the workspace says otherwise, and only a confirmed one
  // may be planned; a manual course drawn below is posted as verified, as it always was.
  const [importedCourseId, setImportedCourseId] = useState<number | null>(null);
  // Whether the next plan solves the legs between the marks instead of walking one fixed track.
  // The screen, the GPX and the CSV are the same plan either way, so this only picks the solver.
  const [routed, setRouted] = useState(false);
  const [confirmedCourseId, setConfirmedCourseId] = useState<number | null>(null);
  // Which unplaced mark is waiting for a click on the map, and the point that click produced.
  const [pickingIndex, setPickingIndex] = useState<number | null>(null);
  const [picked, setPicked] = useState<PickedPoint | null>(null);

  const [boatForm, setBoatForm] = useState<BoatForm>(() => boatFormIn(units));

  // The form is typed in the page's unit, so a change of unit converts what is already on screen
  // rather than leaving a metre value under a foot label.
  const previousUnits = useRef<Units>(units);
  useEffect(() => {
    const from = previousUnits.current;
    if (from === units) {
      return;
    }
    previousUnits.current = units;
    setBoatForm((form) => ({
      ...form,
      loa: convertLength(form.loa, from, units),
      beam: convertLength(form.beam, from, units),
      draft: convertLength(form.draft, from, units),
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
        const [loadedBoats, loadedRaces] = await Promise.all([
          request<Boat[]>("/api/v1/boats"),
          request<Race[]>("/api/v1/events"),
        ]);
        if (!active) {
          return;
        }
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

  const act = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (reason) {
      setError(describe(reason));
    } finally {
      setBusy(false);
    }
  }, []);

  const createBoat = () =>
    act(async () => {
      const created = await postJson<Boat>("/api/v1/boats", {
        name: boatForm.name.trim() || DEFAULT_BOAT.name,
        loa_m: inMetres(Number(boatForm.loa), units),
        beam_m: inMetres(Number(boatForm.beam), units),
        draft_m: inMetres(Number(boatForm.draft), units),
      });
      setBoats((current) => classFirst([...current, created]));
      setBoatId(created.id);
      setAddingBoat(false);
      await loadPolars(created.id);
    });

  /** A plan belongs to the boat it was made for, so another boat starts from nothing. */
  const chooseBoat = (id: number) => {
    setBoatId(id);
    setPolarId(null);
    setPlan(null);
    setPlannedWith(null);
    void loadPolars(id);
  };

  const seedPolar = () =>
    act(async () => {
      if (boatId === null) {
        return;
      }
      await postJson<PolarSet>(`/api/v1/boats/${boatId}/polar-sets/seed`, {});
      await loadPolars(boatId);
    });

  /** Any edit after a confirmation makes the confirmed course no longer what is on screen. */
  const changeCourse = (next: Waypoint[]) => {
    setCourse(next);
    if (confirmedCourseId !== null) {
      setConfirmedCourseId(null);
    }
  };

  /** A typed number is no longer the fetched one, so the provenance goes with the edit. */
  const changeConditions = (next: ConditionInputs) => {
    setConditions(next);
    const edited =
      next.windFrom !== conditions.windFrom ||
      next.windKnots !== conditions.windKnots ||
      next.currentSet !== conditions.currentSet ||
      next.currentDrift !== conditions.currentDrift;
    if (edited) {
      setFetched(null);
    }
  };

  const fetchConditions = () =>
    act(async () => {
      const first = course[0];
      if (first === undefined) {
        throw new Error("Draw the first mark before fetching conditions for it.");
      }
      const starts = startsAt(conditions.startDate, conditions.startTime);
      const ends = new Date(new Date(starts).getTime() + 6 * 3600 * 1000).toISOString();
      const query = new URLSearchParams({
        latitude: String(first.latitude),
        longitude: String(first.longitude),
        start: starts,
        end: ends,
      });
      const fetchedReport = await request<ConditionsReport>(
        `/api/v1/conditions?${query.toString()}`,
      );
      const got = fromReport(fetchedReport, starts);
      setConditions({ ...conditions, ...got.inputs });
      setFetched({ note: got.note, source: got.source });
      setReport(fetchedReport);
    });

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
        return;
      }
      if (course.length < 2) {
        throw new Error("A course needs at least two marks before it can be planned.");
      }
      if (importedCourseId !== null && confirmedCourseId === null) {
        throw new Error("Confirm the imported SI/NOR course before planning.");
      }
      let courseId = confirmedCourseId;
      if (courseId === null) {
        // Marks are sent with their index: the drawn order is the order they are sailed in.
        const saved = await postJson<{ id: number }>(`/api/v1/legs/${leg.id}/courses`, {
          kind: "verified",
          marks: toMarks(course).map((mark, position) => ({
            ...mark,
            rounding: null,
            position,
          })),
        });
        courseId = saved.id;
      }
      const body: PlanRequest = {
        course_id: courseId,
        boat_id: boatId,
        polar_set_id: polarId,
        starts_at: startsAt(conditions.startDate, conditions.startTime),
        conditions: toConditions(conditions),
        change_margin: changeMargin(conditions),
        ...(fetched ? { conditions_source: fetched.source } : {}),
        // The series travels with every export: the screen and the files walk the same hours.
        ...(fetched && report ? { conditions_series: seriesFromReport(report) } : {}),
        // The same body carries the choice, so the exports leaving this page are the plan above.
        ...(routed ? { route: true } : {}),
      };
      const answer = await postJson<Plan>(`/api/v1/legs/${leg.id}/plans`, body);
      setPlan(answer);
      setPlannedWith(body);
    });

  const exportPlan = (format: ExportFormat) =>
    act(async () => {
      if (leg === null || plannedWith === null) {
        return;
      }
      // GPX is a sub-path of the plan; the CSV and the PDF hang off it as an extension.
      const url =
        format === "gpx"
          ? `/api/v1/legs/${leg.id}/plans/gpx`
          : `/api/v1/legs/${leg.id}/plans.${format}`;
      await download(
        url,
        plannedWith,
        `plan-${leg.name.replace(/\s+/g, "-").toLowerCase()}.${format}`,
      );
    });

  const polar = polars.find((candidate) => candidate.id === polarId) ?? null;
  const ready =
    leg !== null &&
    boatId !== null &&
    polarId !== null &&
    course.length >= 2 &&
    (importedCourseId === null || confirmedCourseId !== null);

  return (
    <>
      {/* The chart is the page: the chrome floats over it, and the panels sit in the drawer. */}
      <div className="chart-layer" role="group" aria-label="Course chart">
        <CourseMap
          course={course}
          picking={pickingIndex !== null}
          onPick={(latitude, longitude) => {
            if (pickingIndex === null) {
              return;
            }
            setPicked({ index: pickingIndex, latitude, longitude });
            setPickingIndex(null);
          }}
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
        />
      </div>

      {/*
        The temporary drawer: every panel the page had in a column, over the chart, so the shell
        can land before SCRUM-706 redraws the modal and the results.
      */}
      <aside
        id="route-panels"
        className={drawerOpen ? "drawer is-open" : "drawer"}
        aria-label="Route planning panels"
        data-testid="drawer"
        inert={!drawerOpen}
      >
        <div className="drawer-head">
          <h2>Route planning</h2>
          <a className="health-link" href="/health">
            API health
          </a>
          <button
            type="button"
            className="icon-button"
            aria-label="Close panels"
            data-testid="close-drawer"
            onClick={onCloseDrawer}
          >
            ×
          </button>
        </div>

    <section className="run-page" aria-label="Run page">
      {error ? (
        <p className="panel-error" role="alert">
          {error}
        </p>
      ) : null}

      <section className="setup-form" aria-label="Boat">
        <div className="panel-head">
          <h2>Boat</h2>
          {boats.length > 0 ? (
            <button
              type="button"
              className="link-button"
              disabled={busy}
              data-testid="show-boat-form"
              onClick={() => setAddingBoat(true)}
            >
              Add boat
            </button>
          ) : null}
        </div>
        <p className="panel-note">
          The hull the polar is estimated from. The J/120 values are the class boat.
        </p>
        {boats.length > 0 ? (
          <label>
            Boat
            <select
              aria-label="Boat"
              data-testid="select-boat"
              value={boatId ?? ""}
              disabled={busy}
              onChange={(event) => chooseBoat(Number(event.target.value))}
            >
              {boats.map((boat) => (
                <option key={boat.id} value={boat.id}>
                  {boat.name}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        {boats.length === 0 || addingBoat ? (
          <form
            aria-label="New boat"
            onSubmit={(event) => {
              event.preventDefault();
              createBoat();
            }}
          >
          <div className="setup-grid">
            <label>
              Name
              <input
                value={boatForm.name}
                onChange={(event) => setBoatForm({ ...boatForm, name: event.target.value })}
              />
            </label>
            <label>
              LOA, {lengthUnit(units)}
              <input
                type="number"
                step="0.01"
                value={boatForm.loa}
                onChange={(event) => setBoatForm({ ...boatForm, loa: event.target.value })}
              />
            </label>
            <label>
              Beam, {lengthUnit(units)}
              <input
                type="number"
                step="0.01"
                value={boatForm.beam}
                onChange={(event) => setBoatForm({ ...boatForm, beam: event.target.value })}
              />
            </label>
            <label>
              Draft, {lengthUnit(units)}
              <input
                type="number"
                step="0.01"
                value={boatForm.draft}
                onChange={(event) => setBoatForm({ ...boatForm, draft: event.target.value })}
              />
            </label>
          </div>
          <div className="course-actions">
            <button type="submit" disabled={busy} data-testid="create-boat-run">
              Save the boat
            </button>
            {boats.length > 0 ? (
              <button
                type="button"
                disabled={busy}
                data-testid="cancel-boat"
                onClick={() => setAddingBoat(false)}
              >
                Cancel
              </button>
            ) : null}
          </div>
          </form>
        ) : null}
      </section>

      {boats.length > 0 && polars.length === 0 ? (
        <button
          type="button"
          disabled={busy}
          data-testid="seed-polar-run"
          onClick={() => void seedPolar()}
        >
          Seed the polar
        </button>
      ) : null}

      {leg === null && boats.length > 0 ? (
        <form
          className="setup-form"
          aria-label="Race"
          onSubmit={(event) => {
            event.preventDefault();
            createRace();
          }}
        >
          <h2>Race</h2>
          <p className="panel-note">One leg to plan. The course is drawn below.</p>
          <div className="setup-grid">
            <label>
              Race
              <input
                value={raceForm.name}
                onChange={(event) => setRaceForm({ ...raceForm, name: event.target.value })}
              />
            </label>
            <label>
              Date
              <input
                type="date"
                value={raceForm.date}
                onChange={(event) => setRaceForm({ ...raceForm, date: event.target.value })}
              />
            </label>
            <label>
              Leg
              <input
                value={raceForm.leg}
                onChange={(event) => setRaceForm({ ...raceForm, leg: event.target.value })}
              />
            </label>
          </div>
          <button type="submit" disabled={busy} data-testid="create-race">
            Save the race
          </button>
        </form>
      ) : null}

      {leg !== null ? (
        <>
          <p className="run-headline">
            Planning <strong>{leg.name}</strong>
            {polar ? (
              <>
                {" "}
                with{" "}
                <span className="polar-badge" data-testid="run-polar">
                  {polar.confidence === "measured"
                    ? "measured polar"
                    : `${polar.confidence} polar — not verified`}
                </span>
              </>
            ) : null}
            .
          </p>

          <div className="run-grid">
            <div className="run-column">
              <CoursePanel
                course={course}
                distanceNm={courseDistanceNm(course)}
                onChange={changeCourse}
                disabled={busy}
              />
              <div className="course-actions">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => changeCourse(sampleCourse())}
                  data-testid="sample-course"
                >
                  Start from the sample course
                </button>
                <span className="panel-note">
                  {course.length > 0
                    ? `Marks ${labels(course.length).join(", ")}.`
                    : "No marks drawn yet."}
                </span>
              </div>
              <IntakePanel
                legId={leg.id}
                picked={picked}
                onPicked={() => setPicked(null)}
                onPickRequest={(index) => setPickingIndex(index)}
                onPlace={changeCourse}
                onImported={(id) => {
                  setImportedCourseId(id);
                  setConfirmedCourseId(null);
                }}
                onConfirmed={setConfirmedCourseId}
                onCleared={() => setConfirmedCourseId(null)}
                disabled={busy}
              />
              <ConditionsForm
                value={conditions}
                onChange={changeConditions}
                onPlan={() => void planLeg()}
                onFetch={() => void fetchConditions()}
                provenance={fetched?.note ?? null}
                busy={busy}
                canPlan={ready}
                canFetch={course.length > 0}
              />
              {report ? <ConditionsPanel report={report} /> : null}
              <label className="panel-note">
                <input
                  type="checkbox"
                  checked={routed}
                  disabled={busy}
                  onChange={(event) => setRouted(event.target.checked)}
                  data-testid="route-leg"
                />{" "}
                Route the leg between its marks, then plan it again: the GPX and the CSV follow
                the line found, not a straight chord between the marks.
              </label>
            </div>

            <div className="run-column">
              {plan ? (
                <Schedule
                  plan={plan}
                  polar={polar}
                  conditionsNote={fetched?.note ?? null}
                  marginPercent={conditions.marginPercent}
                  exporting={busy}
                  onExport={(format) => void exportPlan(format)}
                />
              ) : (
                <p className="panel-empty">
                  Plan the leg to see the schedule beside the track. Nothing is saved until then:
                  the plan is computed from the course and the conditions you set here.
                </p>
              )}
            </div>
          </div>
        </>
      ) : null}
    </section>

        {children}
      </aside>
    </>
  );
}
