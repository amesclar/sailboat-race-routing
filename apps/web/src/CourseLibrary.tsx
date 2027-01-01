// The courses a leg already holds, in the planning modal: a scrolling list whose whole row selects,
// with delete at the row's right (SCRUM-766, SCRUM-892).
//
// Each row names what it is, how many marks it has, how long it is, its version and when it was
// stored, so two courses can be compared without leaving the list. Selecting never clobbers marks
// the crew typed: when the screen holds marks that are not this course, the click asks first, and
// one of the answers keeps them. Deleting asks too, and the server has the last word: a course a
// saved run still pins is refused with the plan's name.

import { useEffect, useState } from "react";

import { type Course, describe, remove, request } from "./api";
import { DEFAULT_SETTINGS } from "./settings";
import { type Units, formatDistance } from "./units";
import { courseDistanceNm, labels, type Waypoint } from "./waypoints";

/**
 * A course as one summary line (SCRUM-1455): marks, length, version and stored date. The
 * Official/Verified label is gone; the source line or "Placed on the map" sits below it.
 */
function label(course: Course, units: Units): string {
  const marks = `${course.marks.length} mark${course.marks.length === 1 ? "" : "s"}`;
  const length = formatDistance(courseDistanceNm(course.marks as Waypoint[]), units.distance, 1);
  const stored = course.created_at === undefined ? "" : ` · stored ${course.created_at.slice(0, 10)}`;
  return `${marks} · ${length} · v${course.version ?? 1}${stored}`;
}

/** How many mark notes show in the compact, one-line view before +N and Show all (SCRUM-1455, SCRUM-1513). */
const INLINE_NOTES = 2;

/** Every mark as one inline item: its label and its note, or `no rounding` when it has none. */
function markNote(mark: Course["marks"][number], index: number, total: number): string {
  return `${labels(total)[index]}: ${mark.note?.trim() ? mark.note.trim() : "no rounding"}`;
}

export function CourseLibrary({
  legId,
  selectedId,
  marksOnScreen,
  units = DEFAULT_SETTINGS.units,
  unsaved,
  disabled = false,
  refreshToken = 0,
  emptyMessage = "No courses stored for this leg yet. An upload or a planned course on screen is kept here.",
  onSelect,
  onClear,
  onDeleted,
  onCount,
}: {
  legId: number;
  /** The stored course the planner is using, if any. */
  selectedId: number | null;
  /** The marks on the chart, so a selection can say what it would replace. */
  marksOnScreen: number;
  /** How long those marks are, already in the page's unit; nothing when they are fewer than two. */
  screenDistance?: string;
  /** The unit a row's length is read in. */
  units?: Units;
  /** Whether those marks are an edit nobody has stored, so selecting one has to ask first. */
  unsaved: boolean;
  disabled?: boolean;
  /** Bumped by the page after it stores a course, so the list reads itself again. */
  refreshToken?: number;
  /** The line shown when the leg holds no stored course. */
  emptyMessage?: string;
  onSelect: (course: Course) => void;
  /** Pressing the chosen row again: the marks stay, and become the crew's own course (SCRUM-949). */
  onClear: () => void;
  onDeleted: (course: Course) => void;
  /** Told how many courses the leg holds, so the folded summary can name the count. */
  onCount?: (count: number) => void;
}) {
  const [courses, setCourses] = useState<Course[]>([]);
  const [loaded, setLoaded] = useState(false);
  // The course waiting on a yes: one to replace the marks on screen, one to delete.
  const [replacing, setReplacing] = useState<Course | null>(null);
  const [deleting, setDeleting] = useState<Course | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  // The course whose full inline mark list is open (SCRUM-1455); every other row is capped.
  const [notesOpen, setNotesOpen] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const listed = await request<Course[]>(`/api/v1/legs/${legId}/courses`);
        if (active) {
          // Newest first: the course just uploaded or confirmed is the one being looked for.
          setCourses([...listed].reverse());
          setFailure(null);
          setLoaded(true);
          onCount?.(listed.length);
        }
      } catch (reason) {
        if (active) {
          setFailure(describe(reason));
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [legId, refreshToken, onCount]);

  const choose = (course: Course) => {
    if (course.id === selectedId) {
      // The chosen row is a checkbox, not a dead end: pressing it clears the choice and leaves the
      // marks on the chart (SCRUM-949).
      onClear();
      return;
    }
    if (unsaved && marksOnScreen > 0) {
      setReplacing(course);
      return;
    }
    onSelect(course);
  };

  const forget = (course: Course) =>
    void (async () => {
      try {
        await remove(`/api/v1/courses/${course.id}`);
        setCourses((current) => {
          const next = current.filter((row) => row.id !== course.id);
          onCount?.(next.length);
          return next;
        });
        setDeleting(null);
        setFailure(null);
        onDeleted(course);
      } catch (reason) {
        setDeleting(null);
        setFailure(describe(reason));
      }
    })();

  return (
    <div className="flex flex-col gap-3">
      {failure === null ? null : (
        <p
          role="alert"
          className="m-0 max-w-[60ch] rounded-[0.35rem] border border-alert-edge bg-alert-bg px-[0.5rem] py-[0.3rem] text-sm text-alert-ink"
        >
          {failure}
        </p>
      )}

      {!loaded && failure === null ? (
        <p role="status" className="m-0 text-sm text-muted">
          Reading the courses stored for this leg…
        </p>
      ) : courses.length === 0 ? (
        <p className="m-0 max-w-[60ch] rounded-[0.6rem] border border-dashed border-hairline p-4 text-sm text-muted">
          {emptyMessage}
        </p>
      ) : (
        <ul
          className="m-0 flex max-h-[15rem] list-none flex-col gap-2 overflow-y-auto p-0"
          aria-label="Stored courses"
          data-testid="course-list"
        >
          {courses.map((course) => {
            const selected = course.id === selectedId;
            return (
              <li
                key={course.id}
                className={`flex flex-wrap items-center gap-3 rounded-[0.5rem] border px-3 py-2 ${
                  selected ? "border-accent" : "border-hairline"
                }`}
              >
                <div
                  className={`flex min-w-0 flex-1 items-start gap-2 text-left font-[inherit] text-sm text-ink ${
                    disabled ? "cursor-default opacity-50" : "cursor-pointer"
                  }`}
                  role="checkbox"
                  tabIndex={0}
                  aria-checked={selected}
                  aria-disabled={disabled || undefined}
                  data-testid={`select-${course.id}`}
                  onClick={() => {
                    if (!disabled) {
                      choose(course);
                    }
                  }}
                  onKeyDown={(event) => {
                    if (disabled) {
                      return;
                    }
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      choose(course);
                    }
                  }}
                >
                  {/* The checkbox the row carries: filled with a tick on the course in use, so
                      the choice reads at a glance and a second press is an obvious way back. */}
                  <span
                    className={`mt-[0.15rem] flex h-4 w-4 shrink-0 items-center justify-center rounded-[0.2rem] border text-[0.7rem] ${
                      selected ? "border-accent text-accent" : "border-hairline text-transparent"
                    }`}
                    aria-hidden="true"
                  >
                    ✓
                  </span>
                  <span className="min-w-0 flex-1" data-testid={`course-${course.id}`}>
                    <span className="block">
                      {label(course, units)}
                      {selected ? (
                        <span className="ml-2 rounded-full border border-accent px-2 text-[0.7rem] text-accent">
                          in use
                        </span>
                      ) : null}
                    </span>
                    <span className="block text-muted" data-testid={`course-source-${course.id}`}>
                      {course.source_quote?.trim() ? course.source_quote : "Placed on the map"}
                    </span>
                    {/* The marks as one comma-separated inline list, capped at one line's
                        worth by default (SCRUM-1455, SCRUM-1513): +N names the marks not shown
                        yet, and Show all reveals them; Show less folds the list again. */}
                    {(() => {
                      const open = notesOpen === course.id;
                      const all = course.marks.map((mark, index) =>
                        markNote(mark, index, course.marks.length),
                      );
                      const shown = open ? all : all.slice(0, INLINE_NOTES);
                      const hidden = all.length - shown.length;
                      return (
                        <span className="block text-muted">
                          <span data-testid={`course-marks-${course.id}`}>
                            {shown.join(", ")}
                            {hidden > 0 ? `, +${hidden}` : ""}
                          </span>
                          {all.length > INLINE_NOTES ? (
                            <button
                              type="button"
                              className="ml-2 cursor-pointer rounded-[0.3rem] border border-hairline bg-transparent px-[0.4rem] py-0 font-[inherit] text-[0.72rem] text-accent hover:border-accent"
                              aria-expanded={open}
                              data-testid={`toggle-notes-${course.id}`}
                              onClick={(event) => {
                                event.stopPropagation();
                                setNotesOpen(open ? null : course.id);
                              }}
                            >
                              {open ? "Show less" : "Show all"}
                            </button>
                          ) : null}
                        </span>
                      );
                    })()}
                  </span>
                </div>
                {replacing?.id === course.id ? (
                  <>
                    <span role="status" className="text-sm text-muted">
                      Replace the {marksOnScreen} mark{marksOnScreen === 1 ? "" : "s"} on screen with
                      this course?
                    </span>
                    <button
                      type="button"
                      className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent"
                      onClick={() => {
                        onSelect(course);
                        setReplacing(null);
                      }}
                    >
                      Replace them
                    </button>
                    <button
                      type="button"
                      className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
                      onClick={() => setReplacing(null)}
                    >
                      Keep them
                    </button>
                  </>
                ) : deleting?.id === course.id ? (
                  <>
                    <span role="status" className="text-sm text-muted">
                      Delete this course from the leg?
                    </span>
                    <button
                      type="button"
                      className="cursor-pointer rounded-[0.4rem] border border-alert-edge bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-alert-ink"
                      onClick={() => forget(course)}
                    >
                      Delete it
                    </button>
                    <button
                      type="button"
                      className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
                      onClick={() => setDeleting(null)}
                    >
                      Cancel
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted disabled:cursor-default disabled:opacity-50"
                    disabled={disabled}
                    data-testid={`delete-${course.id}`}
                    onClick={() => setDeleting(course)}
                  >
                    Delete
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
