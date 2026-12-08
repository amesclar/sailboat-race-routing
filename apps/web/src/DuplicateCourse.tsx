// An import that reads the course the leg already holds asks first (SCRUM-788).
//
// Re-uploading the same SI/NOR is the common case — the file is already on disk and nobody remembers
// importing it — and storing it again leaves two identical rows in the leg's list, one of which the
// planner may pin. So the import stops here with the stored course named, and the crew either takes
// that one (storing nothing) or says the file should be stored as a separate course.

import type { Course } from "./api";

/** How the stored course is named in the question: kind, size, version and when it was stored. */
function describeStored(course: Course): string {
  const kind = course.kind === "official" ? "official course" : "verified course";
  const marks = `${course.marks.length} mark${course.marks.length === 1 ? "" : "s"}`;
  const stored =
    course.created_at === undefined
      ? ""
      : ` stored ${course.created_at.slice(0, 10)}`;
  return `${kind} · ${marks} · v${course.version ?? 1}${stored}`;
}

export function DuplicateCourse({
  stored,
  onUse,
  onImportAgain,
}: {
  stored: Course;
  /** Take the stored course: no second row, and its marks are the ones on screen. */
  onUse: () => void;
  /** Store the file anyway, as an import always did. */
  onImportAgain: () => void;
}) {
  return (
    <section
      className="flex flex-col gap-2 rounded-lg border border-alert-edge bg-alert-bg px-3 py-2 text-sm"
      aria-label="This course is already stored"
      role="alert"
    >
      <p className="m-0 max-w-[70ch] text-alert-ink">
        This leg already holds this course: <strong>{describeStored(stored)}</strong>. Use it, or
        import the file as a second course.
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-accent"
          onClick={onUse}
        >
          Use the stored course
        </button>
        <button
          type="button"
          className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.35rem] font-[inherit] text-ink"
          onClick={onImportAgain}
        >
          Import it again
        </button>
      </div>
    </section>
  );
}
