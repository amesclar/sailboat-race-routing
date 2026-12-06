/** The feedback entry point: a mailto link prefilled with the build stamp (SCRUM-647). */

const SUBJECT = "[sailboat-race-routing] feedback";

/** What the message says before the crew member writes anything. */
export type FeedbackContext = {
  stamp: string;
  page: string;
  timezone: string;
  browser: string;
};

/** The message body: the stamp first, so a report never arrives without a code version. */
export function feedbackBody(context: FeedbackContext): string {
  return [
    `Build: ${context.stamp}`,
    `Page: ${context.page}`,
    `Timezone: ${context.timezone}`,
    `Browser: ${context.browser.slice(0, 200)}`,
    "",
    "",
  ].join("\n");
}

/** A mailto href for the address, or null when no address is configured. */
export function feedbackHref(email: string, context: FeedbackContext): string | null {
  const address = email.trim();
  if (!address) {
    return null;
  }
  const subject = encodeURIComponent(SUBJECT);
  const body = encodeURIComponent(feedbackBody(context));
  return `mailto:${address}?subject=${subject}&body=${body}`;
}

/**
 * The href for this build, from the build-time address and the page it is rendered on.
 * `VITE_FEEDBACK_EMAIL` is baked in at build time; unset, there is no link rather than a dead one.
 */
export function feedbackLink(stamp: string): string | null {
  const email = import.meta.env.VITE_FEEDBACK_EMAIL ?? "";
  return feedbackHref(email, {
    stamp,
    page: window.location.href,
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    browser: navigator.userAgent,
  });
}
