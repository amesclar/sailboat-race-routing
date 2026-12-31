// The plan's messages above the schedule (SCRUM-1384). "Please review WP02 — the rounding side does
// not match the chart." and "these legs are estimated" used to sit apart or share one amber block. The
// owner asked for one warning block above the table when a plan raises a warning or an error, a
// message list of owner's warnings, and a More link when the text runs past one line (SCRUM-1480). The
// More link opens one window that groups the messages: Errors, Warnings, Notes.

import { useEffect, useRef, useState } from "react";

import { messageGroups, planMessages } from "./planMessageList";

/** One group's look: errors take the alert tokens, warnings the warn tokens, notes the plain ink. */
function groupClass(level: "error" | "warning" | "note"): string {
  if (level === "error") {
    return "rounded-[0.6rem] border border-alert-edge bg-alert-bg px-3 py-2 text-alert-ink";
  }
  if (level === "warning") {
    return "rounded-[0.6rem] border border-warn-edge bg-warn-bg px-3 py-2 text-warn-ink";
  }
  return "rounded-[0.6rem] border border-hairline px-3 py-2 font-normal text-ink";
}

export function PlanMessages({ warnings }: { warnings: readonly string[] }) {
  const messages = planMessages(warnings);
  const key = warnings.join("\u0000");
  const preview = useRef<HTMLDivElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const [more, setMore] = useState(false);
  const [open, setOpen] = useState(false);

  // More shows only when the clamped preview hides a line. A ResizeObserver measures again when the
  // drawer changes width; jsdom has no layout, so a test sets the two heights itself.
  useEffect(() => {
    const element = preview.current;
    if (element === null) {
      return;
    }
    const measure = () => setMore(element.scrollHeight > element.clientHeight + 1);
    measure();
    if (typeof ResizeObserver === "undefined") {
      return;
    }
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [key]);

  // The window takes focus on its Close button and closes on Escape (SCRUM-1384).
  useEffect(() => {
    if (!open) {
      return;
    }
    closeButton.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  if (warnings.length === 0) {
    return null;
  }

  return (
    <>
      <div
        className="m-0 flex flex-col gap-[0.15rem] rounded-[0.6rem] border border-warn-edge bg-warn-bg px-3 py-2 text-[0.8rem] break-words whitespace-normal text-warn-ink"
        role="note"
        aria-label="Plan warnings"
        data-testid="plan-warning-block"
      >
        <div ref={preview} className="line-clamp-1" data-testid="plan-warning-preview">
          {messages.map((message) => (
            <p key={message.text} className="m-0">
              {message.text}
            </p>
          ))}
        </div>
        {more ? (
          <button
            type="button"
            className="inline-flex cursor-pointer items-center gap-1 self-start border-0 bg-transparent p-0 font-[inherit] text-[0.8rem] font-bold text-accent underline"
            aria-label="More plan messages"
            data-testid="plan-messages-more"
            onClick={() => setOpen(true)}
          >
            More <span aria-hidden="true">▾</span>
          </button>
        ) : null}
      </div>

      {open ? (
        <div
          className="fixed inset-0 z-[3] flex items-center justify-center bg-scrim p-4 print:hidden"
          data-testid="plan-messages-window"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setOpen(false);
            }
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Plan messages"
            className="flex max-h-[80vh] w-[min(34rem,100%)] flex-col gap-3 overflow-y-auto rounded-xl border border-hairline bg-panel p-4 text-[0.8rem]"
          >
            <div className="flex items-center justify-between gap-3">
              <h3 className="m-0 text-[0.95rem] font-bold text-ink">Plan messages</h3>
              <button
                ref={closeButton}
                type="button"
                className="cursor-pointer rounded border border-hairline bg-transparent px-2 py-[0.15rem] font-[inherit] text-ink"
                aria-label="Close plan messages"
                data-testid="plan-messages-close"
                onClick={() => setOpen(false)}
              >
                Close
              </button>
            </div>
            {messageGroups(messages).map((group) => (
              <section
                key={group.level}
                className={groupClass(group.level)}
                aria-label={group.title}
                data-testid={`plan-messages-${group.level}`}
              >
                <h4 className="m-0 mb-1 text-[0.8rem] font-bold">{group.title}</h4>
                <ol className="m-0 flex list-none flex-col gap-1 p-0">
                  {group.items.map((item, index) => (
                    <li key={item.text} className="break-words whitespace-normal">
                      {group.items.length > 1 ? (
                        <span className="mr-1 tabular-nums">{index + 1}.</span>
                      ) : null}
                      {item.text}
                    </li>
                  ))}
                </ol>
              </section>
            ))}
          </div>
        </div>
      ) : null}
    </>
  );
}
