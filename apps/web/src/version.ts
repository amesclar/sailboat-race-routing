declare const __APP_VERSION__: string;

/** The stamp Vite baked in: `<VERSION>-<short sha>`, plus `-dirty` for an edited tree. */
export const APP_VERSION: string =
  typeof __APP_VERSION__ === "string" ? __APP_VERSION__ : "0.0.0-unknown";

/**
 * True when the stamp could not name its commit (SCRUM-713). A build that cannot say which merge it
 * is must be impossible to mistake for one that can, so the page renders it as a warning rather
 * than as another grey build name.
 */
export function unnamedBuild(stamp: string): boolean {
  return stamp.endsWith("-unknown");
}

/** The badge's hover: what the string means, or why it cannot be trusted. */
export function buildTitle(stamp: string): string {
  return unnamedBuild(stamp)
    ? `${stamp} — this build cannot name its commit, so it does not tell you which merge is running. Start the page with ./dev (or ./dev stack) so VERSION and the commit are stamped.`
    : `Build ${stamp} — the version and the commit this page was built from.`;
}
