// One collapsible section of the Plan Setup modal (SCRUM-1364): a folded row of the chosen value,
// or the open section with its form and a Close button. More than one section may be open.

import type { KeyboardEvent, ReactNode } from "react";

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
      onClick={open ? undefined : onOpen}
      onKeyDown={open ? undefined : openRow}
    >
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="m-0 text-xl font-bold">{title}</h2>
        <span className="grow" />
        {open ? (
          <>
            {actions}
            {closable ? (
              <button
                type="button"
                className="cursor-pointer rounded-[0.4rem] border border-hairline bg-transparent px-[0.7rem] py-[0.25rem] font-[inherit] text-sm text-muted hover:border-accent hover:text-accent"
                data-testid={`section-${id}-close`}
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
