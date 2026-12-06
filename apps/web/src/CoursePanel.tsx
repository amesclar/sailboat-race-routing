// The course editor: the same marks as the map, as numbers a person can correct. Clicking the water
// is the fast path; typing a coordinate is the one that works when a mark is far off screen or the
// chart is not loaded.

import { type Units, formatDistance } from "./units";
import { addWaypoint, labels, nextWaypoint, type Waypoint } from "./waypoints";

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
  const frames = labels(course.length);

  const edit = (index: number, change: Partial<Waypoint>) => {
    onChange(course.map((mark, position) => (position === index ? { ...mark, ...change } : mark)));
  };

  const remove = (index: number) => {
    onChange(course.filter((_, position) => position !== index));
  };

  return (
    <section
      className="flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
      aria-label="Course"
    >
      <div>
        <h2 className="m-0 text-xl font-bold">Course</h2>
        <p className="m-0 max-w-[60ch] text-sm text-muted">
          Click the water to add a mark, drag it to move it, or type its position.{" "}
          {course.length} mark{course.length === 1 ? "" : "s"} · {formatDistance(distanceNm, units.distance)}.
        </p>
      </div>

      {course.length === 0 ? (
        <p className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted">
          No marks yet. Start from the sample course, add one below, or click the map.
        </p>
      ) : (
        <table className="w-full border-collapse text-[0.85rem] tabular-nums">
          <thead>
            <tr>
              <th
                scope="col"
                className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-[0.75rem] font-medium uppercase tracking-[0.04em] text-muted"
              >
                WP
              </th>
              <th
                scope="col"
                className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-[0.75rem] font-medium uppercase tracking-[0.04em] text-muted"
              >
                Mark
              </th>
              <th
                scope="col"
                className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-[0.75rem] font-medium uppercase tracking-[0.04em] text-muted"
              >
                Latitude
              </th>
              <th
                scope="col"
                className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-[0.75rem] font-medium uppercase tracking-[0.04em] text-muted"
              >
                Longitude
              </th>
              <th
                scope="col"
                aria-label="Remove"
                className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top text-[0.75rem] font-medium uppercase tracking-[0.04em] text-muted"
              />
            </tr>
          </thead>
          <tbody>
            {course.map((waypoint, index) => (
              <tr key={`${index}-${waypoint.name}`}>
                <th
                  scope="row"
                  className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top"
                >
                  {frames[index]}
                </th>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  <input
                    className="w-full min-w-[5.5rem] rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] text-ink"
                    aria-label={`Name of ${frames[index]}`}
                    value={waypoint.name}
                    disabled={disabled}
                    onChange={(event) => edit(index, { name: event.target.value })}
                  />
                </td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  <input
                    className="w-full min-w-[5.5rem] rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] text-ink"
                    type="number"
                    step="0.0001"
                    min={-90}
                    max={90}
                    aria-label={`Latitude of ${frames[index]}`}
                    value={waypoint.latitude}
                    disabled={disabled}
                    onChange={(event) =>
                      edit(index, { latitude: Number(event.target.value) })
                    }
                  />
                </td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  <input
                    className="w-full min-w-[5.5rem] rounded-[0.35rem] border border-hairline bg-sea px-[0.4rem] py-[0.25rem] font-[inherit] text-ink"
                    type="number"
                    step="0.0001"
                    min={-180}
                    max={180}
                    aria-label={`Longitude of ${frames[index]}`}
                    value={waypoint.longitude}
                    disabled={disabled}
                    onChange={(event) =>
                      edit(index, { longitude: Number(event.target.value) })
                    }
                  />
                </td>
                <td className="border-b border-hairline px-[0.4rem] py-[0.35rem] text-left align-top">
                  <button
                    type="button"
                    className="cursor-pointer border-none bg-transparent px-[0.3rem] py-[0.2rem] font-[inherit] text-muted underline disabled:cursor-default disabled:opacity-50"
                    disabled={disabled}
                    aria-label={`Delete ${frames[index]}`}
                    onClick={() => remove(index)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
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
