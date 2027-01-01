// The route-planning modal (SCRUM-706): one dialog over the chart, opened from the top bar, with
// focus moved inside and put back on the control that opened it. Its panels are passed in, so the
// page keeps owning the state they edit — including what Cancel puts back (SCRUM-770). It leaves by
// Escape, the close control, a backdrop click, or the footer's Cancel and Done.

import { type MouseEvent, type ReactNode, useEffect, useRef } from "react";

/** Everything a Tab can land on. The dialog has no form fields of its own, so this is its content. */
const FOCUSABLE = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(", ");

export function PlanningModal({
  title,
  onClose,
  onCancel = onClose,
  onDone = onClose,
  bar = null,
  children,
}: {
  title: string;
  /** Escape, the backdrop and the ×: leave, keeping what was entered. */
  onClose: () => void;
  /** The footer's Cancel: the page puts back what the modal was opened with. */
  onCancel?: () => void;
  /** The footer's Done: leave, keeping what was entered. */
  onDone?: () => void;
  /**
   * The readiness bar (SCRUM-911): the ticks, the plan button and the line that says what is
   * missing. It sits between the scrolling body and the footer, so the control that finishes the
   * job is on screen however long the panels grow.
   */
  bar?: ReactNode;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLElement | null>(null);
  // The heading, which takes the focus when the modal opens (SCRUM-950).
  const heading = useRef<HTMLHeadingElement | null>(null);
  // The control that opened the modal, so closing puts the focus back where it came from.
  const opener = useRef<Element | null>(null);
  // The page hands a new onClose function on each render. The mount effect reads it through a
  // ref, so a page re-render does not run the effect again and pull the focus back to the heading
  // or reset the scroll while the crew works in a fold (SCRUM-1512).
  const closeRef = useRef(onClose);
  useEffect(() => {
    closeRef.current = onClose;
  });
  // A double-click in the file picker can leave its second click on the backdrop after the picker
  // closes (SCRUM-1199), so only a press that starts and ends on the backdrop closes the planner.
  const backdropPress = useRef({ started: false, ended: false });

  const backdropMouseDown = (event: MouseEvent<HTMLDivElement>) => {
    backdropPress.current = {
      started: event.target === event.currentTarget,
      ended: false,
    };
  };

  const backdropMouseUp = (event: MouseEvent<HTMLDivElement>) => {
    backdropPress.current.ended =
      backdropPress.current.started && event.target === event.currentTarget;
  };

  const backdropClick = (event: MouseEvent<HTMLDivElement>) => {
    const { started, ended } = backdropPress.current;
    backdropPress.current = { started: false, ended: false };
    if (event.target === event.currentTarget && started && ended) {
      onClose();
    }
  };

  useEffect(() => {
    opener.current = document.activeElement;
    // A second visit used to land part way down the body, where the last scroll left it, so the
    // first card's heading and its first row were above the visible scroll (SCRUM-950). The body
    // opens at its top, and the heading rather than a control deep inside it takes the focus.
    const body = dialog.current?.querySelector<HTMLElement>('[data-testid="planning-body"]');
    if (body !== null && body !== undefined) {
      body.scrollTop = 0;
    }
    heading.current?.focus();

    const onKey = (event: KeyboardEvent) => {
      // Escape belongs to the topmost dialog: the settings gear opens over this one, and closing
      // it must not close the planner underneath it.
      const modals = [...document.querySelectorAll('[aria-modal="true"]')];
      if (modals[modals.length - 1] !== dialog.current) {
        return;
      }
      if (event.key === "Escape") {
        closeRef.current();
        return;
      }
      if (event.key !== "Tab" || dialog.current === null) {
        return;
      }
      // Focus stays in the modal while it is open: Tab off the last control comes back to the first.
      const items = [...dialog.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
      const first = items[0];
      const last = items[items.length - 1];
      if (first === undefined || last === undefined) {
        return;
      }
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      if (opener.current instanceof HTMLElement) {
        opener.current.focus();
      }
    };
  }, []);

  return (
    <div
      className="fixed inset-0 z-10 flex items-start justify-center overflow-y-auto bg-scrim p-6"
      data-testid="planning-backdrop"
      onMouseDown={backdropMouseDown}
      onMouseUp={backdropMouseUp}
      onClick={backdropClick}
    >
      {/*
        The dialog is bounded by the viewport and its body scrolls inside it, so the header and the
        footer — the two ways out (SCRUM-770) — stay where the crew can see them however long the
        panels below grow.
      */}
      <section
        className="flex max-h-[calc(100dvh-3rem)] w-[min(56rem,100%)] min-w-0 flex-col gap-4 rounded-xl border border-hairline bg-panel p-3 sm:p-5"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        ref={dialog}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center gap-3">
          <h2
            className="m-0 text-xl font-bold outline-none"
            tabIndex={-1}
            ref={heading}
            data-testid="planning-heading"
          >
            {title}
          </h2>
          <a className="ml-auto text-[0.78rem] text-accent" href="/health">
            API health
          </a>
          <button
            type="button"
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[0.45rem] border border-hairline bg-transparent p-0 text-ink hover:border-accent hover:text-accent"
            aria-label={`Close ${title.toLowerCase()}`}
            data-testid="close-planning"
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto" data-testid="planning-body">
          {children}
        </div>

        {/*
          The bar (SCRUM-911): outside the scrolling body and above the footer, so the three ticks
          and Plan the leg stay where the crew can reach them. The body is the only part that
          scrolls.
        */}
        {bar === null ? null : (
          <div
            className="flex flex-col gap-2 border-t border-hairline pt-3"
            data-testid="planning-bar"
          >
            {bar}
          </div>
        )}

        {/*
          The footer (SCRUM-770): the contents are editable, so leaving needs two plain words — one
          that keeps what was entered and one that puts it back — rather than only a ×. It sits
          outside the scrolling body so it is on screen without scrolling to the end of the panels.
        */}
        <div className="flex flex-wrap items-center justify-end gap-3 border-t border-hairline pt-3">
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-muted"
            data-testid="cancel-planning"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-accent bg-transparent px-[0.9rem] py-[0.45rem] font-[inherit] text-accent"
            data-testid="done-planning"
            onClick={onDone}
          >
            Done
          </button>
        </div>
      </section>
    </div>
  );
}
