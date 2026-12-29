// The planning modal's body (SCRUM-1008, SCRUM-1364): one column of collapsible sections — Race,
// Available courses, Boat and polar, Start — then the depth notice and the plan notice. The cards
// own their state; the page passes it through, because the plan reads the same values.

import { useEffect, useState, type ReactNode } from "react";

import { type Course, type Leg, request } from "./api";
import { boatLabel, boatType } from "./boats";
import { BoatCard } from "./BoatCard";
import { ConditionsForm } from "./ConditionsForm";
import { ConditionsPanel } from "./ConditionsPanel";
import { CourseCard, CourseQuestions } from "./CourseCard";
import { DepthNotice } from "./DepthNotice";
import { GpxImport } from "./GpxImport";
import { PLAN_IS_NOT_NAVIGATION } from "./navigationNotice";
import { PlanSection } from "./PlanSection";
import { RaceCard, type RaceForm } from "./RaceCard";
import type { BoatFold, SectionKey, SectionOpen } from "./planSections";
import { type Units, formatDistance } from "./units";
import type { useBoats } from "./useBoats";
import type { useConditions } from "./useConditions";
import type { useCourse } from "./useCourse";
import { courseDistanceNm } from "./waypoints";

/** A date as the mock-up writes it: 2026-12-19 reads 12/19/2026. */
function shortDay(value: string): string {
  const parts = value.split("-");
  return parts.length === 3 ? `${Number(parts[1])}/${Number(parts[2])}/${parts[0]}` : value;
}

export function PlanningBody({
  error,
  leg,
  units,
  busy,
  boats,
  course,
  conditions,
  fetchError,
  routed,
  setRouted,
  raceName,
  raceStartsOn,
  raceForm,
  setRaceForm,
  onCreateRace,
  onError,
  polarNeeded,
  openRequest,
  children,
}: {
  /** The page's own refusal, drawn at the top of the body. */
  error: string | null;
  leg: Leg | null;
  units: Units;
  busy: boolean;
  boats: ReturnType<typeof useBoats>;
  course: ReturnType<typeof useCourse>;
  conditions: ReturnType<typeof useConditions>;
  /** The start card's refusal, kept beside its own control (SCRUM-844). */
  fetchError: string | null;
  routed: boolean;
  setRouted: (routed: boolean) => void;
  raceName: string | null;
  raceStartsOn: string | null;
  raceForm: RaceForm;
  setRaceForm: (form: RaceForm) => void;
  onCreateRace: () => Promise<void> | void;
  onError: (message: string) => void;
  polarNeeded: string;
  openRequest: { section: SectionKey; token: number } | null;
  children?: ReactNode;
}) {
  const courseSet = course.course.length >= 2;
  const boatSet = boats.boatId !== null && boats.polarId !== null;
  const startSet = conditions.startSet;
  // The open section each key starts with, frozen when the body mounts (SCRUM-1364). The body is
  // mounted only after the first fetch, so the race, course, boat and start are already known.
  const [arrival] = useState<SectionOpen>(() => {
    if (leg === null) {
      return { race: true, courses: false, boat: false, start: false };
    }
    if (!courseSet) {
      return { race: false, courses: true, boat: false, start: false };
    }
    if (!boatSet) {
      return { race: false, courses: false, boat: true, start: false };
    }
    if (!startSet) {
      return { race: false, courses: false, boat: false, start: true };
    }
    return { race: false, courses: false, boat: false, start: false };
  });
  const [choices, setChoices] = useState<
    Partial<Record<SectionKey, { value: boolean; token: number }>>
  >({});
  const [boatFold, setBoatFold] = useState<BoatFold>("boats");
  // Set when Create a polar in the type form asks the Polars fold to open its form (SCRUM-1366).
  const [polarFormToken, setPolarFormToken] = useState(0);
  const [courseCount, setCourseCount] = useState<number | null>(null);
  const [initialToken] = useState(() => openRequest?.token ?? 0);

  const tokenOf = (section: SectionKey) =>
    openRequest?.section === section && openRequest.token > initialToken ? openRequest.token : 0;
  const isOpen = (section: SectionKey) => {
    const token = tokenOf(section);
    const choice = choices[section];
    if (choice !== undefined && choice.token >= token) {
      return choice.value;
    }
    return arrival[section] || token > 0;
  };
  const choose = (section: SectionKey, value: boolean) =>
    setChoices((current) => ({
      ...current,
      [section]: { value, token: Math.max(tokenOf(section), current[section]?.token ?? 0) },
    }));

  // The folded Available courses row names how many courses the leg holds when none is chosen.
  useEffect(() => {
    if (leg === null) {
      return;
    }
    let active = true;
    void (async () => {
      try {
        const listed = await request<Course[]>(`/api/v1/legs/${leg.id}/courses`);
        if (active) {
          setCourseCount(listed.length);
        }
      } catch {
        if (active) {
          setCourseCount(null);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [leg, course.libraryVersion]);

  const createRace = async () => {
    await onCreateRace();
    choose("race", false);
    if (!courseSet) {
      choose("courses", true);
    }
  };

  const raceSummary = `${raceName ?? raceForm.name} · ${shortDay(raceStartsOn ?? raceForm.date)} · ${
    leg?.name ?? raceForm.leg
  }`;
  const existingRace: RaceForm = {
    name: raceName ?? raceForm.name,
    date: raceStartsOn ?? raceForm.date,
    leg: leg?.name ?? raceForm.leg,
  };
  const chosenCourse = course.course.length > 1
    ? `${course.courseName ?? "Stored course"} · ${course.course.length} marks · ${formatDistance(
        courseDistanceNm(course.course),
        units.distance,
        1,
      )}`
    : null;
  const courseSummary =
    course.selectedCourseId !== null && chosenCourse !== null
      ? chosenCourse
      : `${courseCount ?? 0} available courses`;
  const boatSummary =
    boats.chosenBoat === null
      ? "No boat chosen"
      : `${boatLabel(boats.chosenBoat)} · ${boatType(boats.chosenBoat)} · ${
          boats.polar?.source ?? "no polar"
        }`;
  const startSummary = startSet
    ? `${shortDay(conditions.conditions.startDate)} ${conditions.conditions.startTime} · ${
        conditions.windModel || "Automatic"
      }`
    : "No start time set";
  const noCoursesMessage = `No courses saved for ${raceName ?? raceForm.name}. Please upload a course GPX file or create a course using the map.`;

  return (
    <section className="flex flex-col gap-[0.9rem]" aria-label="Run page">
      {error ? (
        <p
          className="m-0 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-sm text-alert-ink"
          role="alert"
        >
          {error}
        </p>
      ) : null}

      <PlanSection
        id="race"
        title="Race"
        summary={raceSummary}
        open={isOpen("race")}
        onOpen={() => choose("race", true)}
        onClose={() => choose("race", false)}
      >
        <RaceCard
          form={leg === null ? raceForm : existingRace}
          busy={busy}
          onChange={setRaceForm}
          onCreate={() => void createRace()}
          canSave={leg === null}
        />
      </PlanSection>

      {leg !== null ? (
        <>
          <PlanSection
            id="courses"
            title="Available courses"
            summary={courseSummary}
            open={isOpen("courses")}
            onOpen={() => choose("courses", true)}
            onClose={() => choose("courses", false)}
            closable={courseCount !== 0}
            actions={
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <GpxImport disabled={busy} onImport={course.offerImport} />
                <span className="max-w-[60ch] text-sm text-muted" data-testid="gpx-note">
                  A GPX file is read in this browser and is never uploaded.
                </span>
              </div>
            }
          >
            <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="chart-course">
              {"Every course stored for this leg. Click a row to plan it, press it again to clear " +
                "the choice, or delete the ones you no longer need."}
              {course.course.length === 0
                ? ""
                : ` ${course.course.length} mark${course.course.length === 1 ? "" : "s"} on the chart` +
                  `${
                    course.course.length > 1
                      ? ` · ${formatDistance(courseDistanceNm(course.course), units.distance, 1)}`
                      : ""
                  }.`}
            </p>
            {courseCount === 0 ? (
              <>
                <p
                  className="m-0 max-w-[70ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted"
                  data-testid="no-courses"
                >
                  {noCoursesMessage}
                </p>
                <CourseQuestions course={course} />
              </>
            ) : (
              <CourseCard
                course={course}
                leg={leg}
                units={units}
                busy={busy}
                showUpload={false}
                emptyMessage={noCoursesMessage}
                onCount={setCourseCount}
              />
            )}
          </PlanSection>

          <PlanSection
            id="boat"
            title="Boat and polar"
            summary={boatSummary}
            open={isOpen("boat")}
            onOpen={() => choose("boat", true)}
            onClose={() => choose("boat", false)}
          >
            <BoatCard
              boat={boats}
              units={units}
              busy={busy}
              marginPercent={conditions.conditions.marginPercent}
              onMargin={(value) =>
                conditions.changeConditions({ ...conditions.conditions, marginPercent: value })
              }
              onError={onError}
              polarNeeded={polarNeeded}
              fold={boatFold}
              onFold={(next) => {
                if (next !== "polars") {
                  setPolarFormToken(0);
                }
                setBoatFold(next);
              }}
              openFormToken={polarFormToken}
              onCreatePolar={() => {
                setPolarFormToken((token) => token + 1);
                setBoatFold("polars");
              }}
            >
              {children}
            </BoatCard>
          </PlanSection>

          <PlanSection
            id="start"
            title="Start"
            summary={startSummary}
            open={isOpen("start")}
            onOpen={() => choose("start", true)}
            onClose={() => choose("start", false)}
          >
            <ConditionsForm
              value={conditions.conditions}
              onChange={conditions.changeConditions}
              models={conditions.models}
              model={conditions.windModel}
              onModel={conditions.changeModel}
              error={fetchError}
              provenance={conditions.fetched?.note ?? null}
              busy={busy}
            />
            {courseSet ? null : (
              <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="conditions-when">
                The conditions panel appears once a course exists: it reads the wind and current for
                that course's start.
              </p>
            )}
            {conditions.report ? <ConditionsPanel report={conditions.report} units={units} /> : null}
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
          </PlanSection>

          {/* The water this course is sailed in, when the recorded depth does not cover it
              (SCRUM-880). It stays in the scroll, directly above the pinned bar (SCRUM-911). */}
          <DepthNotice
            report={conditions.depthReport}
            points={course.course}
            courseName={raceForm.name}
            onRecorded={conditions.reloadDepth}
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
  );
}
