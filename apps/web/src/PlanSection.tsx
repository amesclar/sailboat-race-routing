// One collapsible section of the Plan Setup modal (SCRUM-1364): a folded row of the chosen value,
// or the open section with its form and a Close button. More than one section may be open.
// A section opened by the crew scrolls into view and takes the focus on its first field
// (SCRUM-1512); the section open on arrival keeps the focus where the modal put it.

import { useEffect, useRef, type KeyboardEvent, type ReactNode } from "react";

/** The first field a crew can type in, or choose in, inside an opened section. */
function firstField(root: HTMLElement): HTMLElement | null {
  const shown = (el: HTMLElement) =>
    !el.closest('[aria-hidden="true"]') && !el.closest(".sr-only") && !el.hidden;
  const pick = (selector: string) =>
    [...root.querySelectorAll<HTMLElement>(selector)].find(shown) ?? null;
  return (
    pick('input:not([type="file"]):not([type="hidden"]):not([disabled]), textarea:not([disabled])') ??
    pick("select:not([disabled])") ??
    pick("button:not([disabled]):not([data-section-close])")
  );
}

export function PlanSection({
  id,
  title,
  summary,
  open,
  onOpen,
  onClose,
  actions,
  closable = true,
  children,
}: {
  id: string;
  title: string;
  summary: string;
  open: boolean;
  onOpen: () => void;
  onClose: () => void;
  /** Extra controls shown at the right of an open section's header (for example Upload GPX). */
  actions?: ReactNode;
  /** False hides Close, for a section that cannot fold yet (a race with no saved courses). */
  closable?: boolean;
  children: ReactNode;
}) {
  const section = useRef<HTMLElement | null>(null);
  const heading = useRef<HTMLHeadingElement | null>(null);
  // The state on the previous render, so the first render (arrival) does nothing.
  const wasOpen = useRef(open);

  useEffect(() => {
    if (wasOpen.current === open) {
      return;
    }
    wasOpen.current = open;
    const root = section.current;
    if (root === null) {
      return;
    }
    if (open) {
      // Bring the section's header to the top of the modal's scroll body, so its fields show.
      const body = root.closest<HTMLElement>('[data-testid="planning-body"]');
      if (body !== null) {
        const header = heading.current ?? root;
        body.scrollTop += header.getBoundingClientRect().top - body.getBoundingClientRect().top;
      }
      (firstField(root) ?? heading.current)?.focus();
    } else {
      // The Close button is gone after the fold, so the focus lands on the folded row.
      (
        root.querySelector<HTMLElement>(`[data-testid="section-${id}-change"]`) ?? heading.current
      )?.focus();
    }
  }, [open, id]);

  const openRow = (event: KeyboardEvent<HTMLElement>) => {
    if (open) {
      return;
    }
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onOpen();
    }
  };

  return (
    <section
      className={
        open
          ? "flex flex-col gap-3 rounded-xl border border-hairline bg-panel p-5"
          : "flex cursor-pointer flex-col gap-1 rounded-xl border border-hairline bg-panel p-5 hover:border-accent"
      }
      aria-label={title}
      data-testid={`section-${id}`}
      data-open={open}
      ref={section}
      onClick={open ? undefined : onOpen}
      onKeyDown={open ? undefined : openRow}
    >
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="m-0 text-xl font-bold outline-none" tabIndex={-1} ref={heading}>
          {title}
        </h2>
        <span className="grow" />
        {open ? (
          <>
            {actions}
            {closable ? (
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.7rem] py-[0.25rem] font-[inherit] text-sm text-muted hover:border-accent hover:text-accent"
                data-testid={`section-${id}-close`}
                data-section-close=""
                onClick={onClose}
              >
                Close
              </button>
            ) : null}
          </>
        ) : (
          <button
            type="button"
            className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.7rem] py-[0.25rem] font-[inherit] text-sm text-muted hover:border-accent hover:text-accent"
            data-testid={`section-${id}-change`}
            onClick={(event) => {
              event.stopPropagation();
              onOpen();
            }}
          >
            Change
          </button>
        )}
      </div>
      {open ? (
        children
      ) : (
        <p className="m-0 text-sm text-muted" data-testid={`section-${id}-summary`}>
          {summary}
        </p>
      )}
    </section>
  );
}
