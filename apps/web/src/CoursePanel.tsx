// The course editor: the same marks as the map, as numbers a person can correct. Clicking the water
// is the fast path; typing a coordinate is the one that works when a mark is far off screen or the
// chart is not loaded.

import { addWaypoint, labels, nextWaypoint, type Waypoint } from "./waypoints";

export function CoursePanel({
  course,
  distanceNm,
  onChange,
  disabled = false,
}: {
  course: Waypoint[];
  distanceNm: number;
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
    <section className="course-panel" aria-label="Course">
      <div className="panel-head">
        <h2>Course</h2>
        <p className="panel-note">
          Click the water to add a mark, drag it to move it, or type its position.{" "}
          {course.length} mark{course.length === 1 ? "" : "s"} · {distanceNm.toFixed(2)} nm.
        </p>
      </div>

      {course.length === 0 ? (
        <p className="panel-empty">
          No marks yet. Start from the sample course, add one below, or click the map.
        </p>
      ) : (
        <table className="waypoint-table">
          <thead>
            <tr>
              <th scope="col">WP</th>
              <th scope="col">Mark</th>
              <th scope="col">Latitude</th>
              <th scope="col">Longitude</th>
              <th scope="col" aria-label="Remove" />
            </tr>
          </thead>
          <tbody>
            {course.map((waypoint, index) => (
              <tr key={`${index}-${waypoint.name}`}>
                <th scope="row">{frames[index]}</th>
                <td>
                  <input
                    aria-label={`Name of ${frames[index]}`}
                    value={waypoint.name}
                    disabled={disabled}
                    onChange={(event) => edit(index, { name: event.target.value })}
                  />
                </td>
                <td>
                  <input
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
                <td>
                  <input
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
                <td>
                  <button
                    type="button"
                    className="link-button"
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

      <div className="course-actions">
        <button
          type="button"
          disabled={disabled}
          onClick={() => onChange(addWaypoint(course, nextWaypoint(course)))}
        >
          Add mark
        </button>
      </div>
    </section>
  );
}
