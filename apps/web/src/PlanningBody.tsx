// The planning modal's body (SCRUM-1008): one column, the course card, the boat and polar card, the
// race when there is none, then the start and the depth notice. The cards own their state; the page
// passes it through, because the plan reads the same values.

import type { ReactNode } from "react";

import type { Leg } from "./api";
import { BoatCard } from "./BoatCard";
import { ConditionsForm } from "./ConditionsForm";
import { ConditionsPanel } from "./ConditionsPanel";
import { CourseCard } from "./CourseCard";
import { DepthNotice } from "./DepthNotice";
import { PLAN_IS_NOT_NAVIGATION } from "./navigationNotice";
import { RaceCard, type RaceForm } from "./RaceCard";
import type { Units } from "./units";
import type { useBoats } from "./useBoats";
import type { useConditions } from "./useConditions";
import type { useCourse } from "./useCourse";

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
  raceForm,
  setRaceForm,
  onCreateRace,
  onError,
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
  raceForm: RaceForm;
  setRaceForm: (form: RaceForm) => void;
  onCreateRace: () => Promise<void> | void;
  onError: (message: string) => void;
  children?: ReactNode;
}) {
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

      <CourseCard course={course} leg={leg} units={units} busy={busy} />

      <BoatCard
        boat={boats}
        units={units}
        busy={busy}
        marginPercent={conditions.conditions.marginPercent}
        onMargin={(value) =>
          conditions.changeConditions({ ...conditions.conditions, marginPercent: value })
        }
        onError={onError}
      >
        {children}
      </BoatCard>

      {leg === null && boats.boats.length > 0 ? (
        <>
          <RaceCard form={raceForm} busy={busy} onChange={setRaceForm} onCreate={onCreateRace} />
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
            value={conditions.conditions}
            onChange={conditions.changeConditions}
            models={conditions.models}
            model={conditions.windModel}
            onModel={conditions.changeModel}
            error={fetchError}
            provenance={conditions.fetched?.note ?? null}
            busy={busy}
          />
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
