// The course, as a count and a distance — not as a table of every mark (SCRUM-819).
//
// The table this replaces listed a row per mark with three inputs each, which is a wall of rows for
// an imported course the intake contract allows 100 points for, and it pushed the map off the page
// while editing numbers nobody reads as numbers. The marks live on the chart: that is where a mark's
// position and its surroundings are legible, and clicking one opens its modal. This panel keeps what
// a course is — how many marks, how long, and the way to add one — and nothing that duplicates the map.

import { type Units, formatDistance } from "./units";
import { addWaypoint, nextWaypoint, type Waypoint } from "./waypoints";

export function CoursePanel({
  course,
  distanceNm,
  units,
  onChange,
  disabled = false,
}: {
  course: Waypoint[];
  distanceNm: number;
  /** The units the course distance is read in (SCRUM-708). */
  units: Units;
  onChange: (course: Waypoint[]) => void;
  disabled?: boolean;
}) {
  return (
    <section
      className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
      aria-label="Course"
    >
      <div>
        <h2 className="m-0 text-xl font-bold">Course</h2>
        <p className="m-0 max-w-[60ch] text-sm text-muted">
          Click the water to add a mark, drag it to move it, or click a mark to edit it.{" "}
          {course.length} mark{course.length === 1 ? "" : "s"} ·{" "}
          {formatDistance(distanceNm, units.distance)}.
        </p>
      </div>

      {course.length === 0 ? (
        <p className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted">
          No marks yet. Start from the sample course, add one below, or click the map.
        </p>
      ) : (
        <p
          className="m-0 max-w-[60ch] text-sm text-muted"
          data-testid="course-on-the-chart"
        >
          The marks are on the chart, numbered in order. Click one to open its name, position,
          course constraint and comments.
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent disabled:cursor-default disabled:opacity-50"
          disabled={disabled}
          onClick={() => onChange(addWaypoint(course, nextWaypoint(course)))}
        >
          Add mark
        </button>
      </div>
    </section>
  );
}
