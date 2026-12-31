// The course card (SCRUM-1008): the leg's stored courses, the file that puts marks on the chart,
// and the two questions a file asks. Its state lives in `useCourse`; the page keeps the marks for
// the plan and for the map.

import type { Leg } from "./api";
import { CourseLibrary } from "./CourseLibrary";
import { DuplicateCourse } from "./DuplicateCourse";
import { GpxImport, SampleGpxDownload } from "./GpxImport";
import { type Units, formatDistance } from "./units";
import { courseDistanceNm } from "./waypoints";
import type { useCourse } from "./useCourse";

export function CourseQuestions({ course }: { course: ReturnType<typeof useCourse> }) {
  const { course: marks, duplicate, pendingGpx, importCourse, acceptDuplicate, importDuplicate, setPendingGpx } =
    course;
  return (
    <>
      {pendingGpx === null ? null : (
        <div
          className="flex flex-wrap items-center gap-3 rounded-[0.6rem] border border-hairline bg-panel px-4 py-3"
          role="group"
          aria-label="Replace the marks on the chart"
        >
          <span role="status" className="m-0 text-sm text-muted">
            Replace the {marks.length} mark{marks.length === 1 ? "" : "s"} on the chart?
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
    </>
  );
}

export function CourseCard({
  course,
  leg,
  units,
  busy,
  showUpload = true,
  emptyMessage,
  onCount,
}: {
  course: ReturnType<typeof useCourse>;
  leg: Leg | null;
  units: Units;
  busy: boolean;
  /** False when the section header carries the Upload GPX control (SCRUM-1364). */
  showUpload?: boolean;
  emptyMessage?: string;
  onCount?: (count: number) => void;
}) {
  const {
    course: marks,
    selectedCourseId,
    libraryVersion,
    showStoredCourse,
    clearStoredCourse,
    forgetCourse,
    offerImport,
  } = course;

  return (
    <>
      {/* The course comes first (SCRUM-767): the crew imports the SI/NOR before it has a boat, a polar
          or a race, and the marks are page state until the race exists and the course is confirmed. */}
      {/* A stored course belongs to a leg, so the leg's list appears with the race (SCRUM-766).
          Before that the marks are page state: they are stored when a race exists. */}
      {leg === null ? null : (
        <CourseLibrary
          legId={leg.id}
          selectedId={selectedCourseId}
          marksOnScreen={marks.length}
          screenDistance={
            marks.length > 1
              ? formatDistance(courseDistanceNm(marks), units.distance, 1)
              : undefined
          }
          units={units}
          unsaved={selectedCourseId === null && marks.length > 0}
          disabled={busy}
          refreshToken={libraryVersion}
          emptyMessage={emptyMessage}
          onSelect={showStoredCourse}
          onClear={clearStoredCourse}
          onDeleted={forgetCourse}
          onCount={onCount}
        />
      )}
      {/* Under the list: the file, then the one line that says how a mark is added (SCRUM-892,
          notes 5, 16 and 17). The row is how a course is chosen, so no button repeats it
          (SCRUM-975). */}
      <div className="flex flex-wrap items-center gap-3">
        {showUpload ? <GpxImport disabled={busy} onImport={offerImport} /> : null}
        <SampleGpxDownload />
        {/* The note about the file sits with the control that chooses it (SCRUM-1016). */}
        {showUpload ? (
          <span className="max-w-[60ch] text-sm text-muted" data-testid="gpx-note">
            A GPX file is read in this browser and is never uploaded.
          </span>
        ) : null}
      </div>
      <p className="m-0 max-w-[70ch] text-sm text-muted" data-testid="mark-hint">
        Upload a GPX course to add marks. With a plan, click the water to add a waypoint.
      </p>
      <CourseQuestions course={course} />
    </>
  );
}
