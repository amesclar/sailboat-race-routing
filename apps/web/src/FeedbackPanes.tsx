// The feedback surfaces the top bar opens: its plain icons, the pane that dresses the copied
// dialog, and the two answers this app gives instead (SCRUM-1002, SCRUM-777, SCRUM-863).

import { useEffect } from "react";

import type { Copied } from "./FooterBar";
import { FeedbackDialog } from "./vendor/feedback/FeedbackDialog.tsx";
import { viewportReport } from "./viewport";

/**
 * The copied feedback dialog carries no styling — it is copied whole, not restyled — so the pane
 * around it is where this app dresses it: the scrim and the panel on the dialog's own root, and the
 * field, button and text utilities mapped onto the plain controls it renders. Arbitrary variants on
 * this one element keep every rule inside the app, and the copy stays the tagged bytes (SCRUM-650).
 * The dialog's role="alert" lines (a refused file, a failed Send) take the app alert tokens so
 * they stand out from the attachment list and the other text (SCRUM-1297).
 */
// z-30 so the dialog, its scrim and the copy bar sit above the top bar controls pinned over Plan
// Setup at z-20 (SCRUM-1242), like the Settings dialog.
const FEEDBACK_PANE = [
  "fixed inset-0 z-30 flex items-center justify-center bg-scrim p-6 print:hidden",
  "[&>[role=dialog]]:flex [&>[role=dialog]]:max-h-full [&>[role=dialog]]:w-[min(32rem,100%)] [&>[role=dialog]]:flex-col [&>[role=dialog]]:gap-3 [&>[role=dialog]]:overflow-y-auto [&>[role=dialog]]:rounded-xl [&>[role=dialog]]:border [&>[role=dialog]]:border-hairline [&>[role=dialog]]:bg-panel [&>[role=dialog]]:p-5",
  "[&_h2]:m-0 [&_h2]:text-xl [&_h2]:font-bold",
  "[&_form]:flex [&_form]:flex-col [&_form]:gap-3",
  "[&_label]:flex [&_label]:flex-col [&_label]:gap-1 [&_label]:text-sm [&_label]:text-muted",
  "[&_input]:rounded-[0.4rem] [&_input]:border [&_input]:border-hairline [&_input]:bg-sea [&_input]:px-2 [&_input]:py-[0.35rem] [&_input]:text-ink",
  "[&_select]:rounded-[0.4rem] [&_select]:border [&_select]:border-hairline [&_select]:bg-sea [&_select]:px-2 [&_select]:py-[0.35rem] [&_select]:text-ink",
  "[&_textarea]:rounded-[0.4rem] [&_textarea]:border [&_textarea]:border-hairline [&_textarea]:bg-sea [&_textarea]:px-2 [&_textarea]:py-[0.35rem] [&_textarea]:text-ink",
  "[&_button]:cursor-pointer [&_button]:rounded-[0.4rem] [&_button]:border [&_button]:border-accent [&_button]:bg-transparent [&_button]:px-[0.9rem] [&_button]:py-[0.45rem] [&_button]:text-accent [&_button]:disabled:cursor-default [&_button]:disabled:opacity-50",
  "[&_p]:m-0 [&_p]:text-sm",
  "[&_[role=alert]]:m-0 [&_[role=alert]]:rounded-[0.4rem] [&_[role=alert]]:border [&_[role=alert]]:border-alert-edge [&_[role=alert]]:bg-alert-bg [&_[role=alert]]:px-2 [&_[role=alert]]:py-[0.35rem] [&_[role=alert]]:font-semibold [&_[role=alert]]:text-alert-ink",
  "[&_ul]:m-0 [&_ul]:flex [&_ul]:list-none [&_ul]:flex-col [&_ul]:gap-1 [&_ul]:p-0 [&_ul]:text-sm",
].join(" ");

/** The copy of the build sitting under the panel, in the scrim, where the report is being written. */
const FEEDBACK_COPY =
  "absolute bottom-4 left-1/2 flex -translate-x-1/2 items-center gap-2 rounded-[0.4rem] border border-hairline bg-panel px-3 py-2 text-[0.75rem] text-muted";

/**
 * The feedback mark, the one wind-map's bar carries (SCRUM-948): a message square with lines. Plain
 * inline SVG, like the gear, so the bar needs no image file or icon font. The words leave the bar;
 * the button's name and title still say what it does.
 */
export function FeedbackIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z M7 11h10 M7 15h6 M7 7h8"
      />
    </svg>
  );
}

/**
 * The Plan Setup mark (SCRUM-1270): a clipboard with a clip and three list rows. It sits after the
 * button's word and divider, and `aria-hidden` keeps the shape out of the button's name.
 */
export function PlanSetupIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M8 4H6a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-2 M9 2.5h6v4H9z M9 11h6 M9 15h6 M9 18h4"
      />
    </svg>
  );
}

/**
 * The results drawer's mark (SCRUM-1270): a sailboat beside three rising solid bars, with no wave.
 * The earlier panel with the schedule's lines is gone; the button's name, `aria-expanded` and title
 * still say what it opens and whether it is open.
 */
export function ResultsIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M9.5 4v12.5 M9.5 5l5 11.5h-5 M8.5 8.5 5.5 16.5h3 M3 19.5h11l-1.6 2.2H4.6z"
      />
      <rect x="16.2" y="16" width="1.7" height="5.7" fill="currentColor" />
      <rect x="18.6" y="12.6" width="1.7" height="9.1" fill="currentColor" />
      <rect x="21" y="9.2" width="1.7" height="12.5" fill="currentColor" />
    </svg>
  );
}

/** The gear: a plain inline icon, so the top bar needs no image file or icon font. */
export function GearIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"
      />
    </svg>
  );
}

/**
 * The answer to a sent report (SCRUM-777). The copied dialog prints a muted `role="status"` line of
 * its own, which a sender reads as an unchanged panel; this app instead replaces the form with a
 * panel that says the report arrived in words a sailor uses. It names no issue key and links to
 * nothing: the tracker is not the sender's surface.
 */
export function FeedbackFiled({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="feedback-filed-title"
      data-testid="feedback-filed"
    >
      <h2 id="feedback-filed-title">Thank you</h2>
      <p>Your feedback has been logged.</p>
      <div>
        <button type="button" autoFocus onClick={onClose}>
          Close
        </button>
      </div>
    </div>
  );
}

/**
 * Where the build cannot file a report, the top bar's Feedback link still opens, and says what it
 * can do instead of offering a form that cannot send (SCRUM-863). This is the reporter's own
 * case: a local build with no tracker credentials had no visible way in at all.
 */
export function FeedbackUnavailable({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="feedback-unavailable-title"
      data-testid="feedback-unavailable"
    >
      <h2 id="feedback-unavailable-title">Feedback</h2>
      <p>This build cannot file a report: the feedback endpoint is not configured here.</p>
      <p>Copy the block below into chat or a ticket.</p>
      <div>
        <button type="button" autoFocus onClick={onClose}>
          Close
        </button>
      </div>
    </div>
  );
}

/**
 * The pane itself: the scrim over the chart, the copied dialog or this app's answer, and the build's
 * stamp one glance below it. Closed, it renders nothing (SCRUM-1002).
 */
export function FeedbackLayer({
  open,
  filed,
  enabled,
  build,
  stampClass,
  planInputs = null,
  copied,
  onCopy,
  onClose,
  onFiled,
}: {
  open: boolean;
  filed: boolean;
  enabled: boolean;
  build: string;
  stampClass: string;
  /** The full plan inputs text, when a plan is on screen (SCRUM-1516); goes with the report. */
  planInputs?: string | null;
  /** The shared acknowledgement the footer's copy button also shows (SCRUM-1091). */
  copied: Copied;
  onCopy: () => void;
  onClose: () => void;
  onFiled: () => void;
}) {
  if (!open) {
    return null;
  }
  return (
    <div className={FEEDBACK_PANE}>
      {filed ? (
        <FeedbackFiled onClose={onClose} />
      ) : enabled ? (
        <FeedbackDialog
          open
          onClose={onClose}
          appVersion={build}
          // The endpoint took the report: the pane answers it in the app's own words (SCRUM-777).
          onFiled={onFiled}
          // The breadcrumbs the pinned copy does not gather itself (SCRUM-657): where the crew
          // was, in what browser, at what size. The keys stay lower-case words for the endpoint.
          extra={{
            page: window.location.href,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
            useragent: navigator.userAgent.slice(0, 200),
            viewport: viewportReport(),
            ...(planInputs === null || planInputs.trim() === "" ? {} : { plan_inputs: planInputs }),
          }}
        />
      ) : (
        <FeedbackUnavailable onClose={onClose} />
      )}
      {/* The report and the facts that name the build, one glance apart (SCRUM-817): where
          feedback can file, the header stamp is behind the scrim and only opens this. It goes
          with the form, not with the acknowledgement, which stands alone (SCRUM-791). The button
          copies the app's one triage block, built at press time, and shows the same confirmation
          as the footer's button (SCRUM-1091); it carries no second version label. */}
      {filed ? null : (
        <div className={FEEDBACK_COPY}>
          <span>Copy for chat or a ticket:</span>
          <button
            type="button"
            className={stampClass}
            title="Copy the version and the details a report needs"
            data-testid="app-version"
            onClick={onCopy}
          >
            {copied === "done"
              ? "version info copied to clipboard"
              : copied === "failed"
                ? "nothing was copied: the clipboard is blocked"
                : "Copy version"}
          </button>
          {copied === "done" ? (
            <span
              role="status"
              aria-live="polite"
              className="sr-only"
              data-testid="version-copy-status"
            >
              version info copied to clipboard
            </span>
          ) : null}
        </div>
      )}
    </div>
  );
}
