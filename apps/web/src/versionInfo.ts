// The short diagnostic block the footer's version copies (SCRUM-680): which build, which page, the
// map's zoom and the browser it ran in. Plain text with one field a line, because it is pasted into
// a ticket and nothing but the text has to survive the paste. A report without the build says
// nothing about which code the crew ran, and five details read off a screenshot are slower than
// this.

/** The name a copied block carries: the app's own, as the page title shows it. */
export const APP_NAME = "Sailboat race routing";

/** Feedback truncates the agent at 200 characters; this block keeps the same limit. */
export const MAX_USER_AGENT_LENGTH = 200;

export type PageInfo = {
  /** The screen the crew is on, in words: `the run page`. */
  page: string;
  /** The boat, when one is chosen: `J/120 - Margaret II`. */
  boat?: string;
  /** The map's zoom. Left out when the chart is not on screen, so the line never reads `unknown`. */
  zoom?: number | null;
  /** Injected by a test; read from the browser otherwise. */
  timezone?: string;
  userAgent?: string;
};

const UNKNOWN = "unknown";

function browserTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone ?? "";
  } catch {
    return "";
  }
}

/**
 * The block, one field a line and no blank lines: the build first, because it is the field a report
 * cannot be read without, then where the crew was, then the browser's own facts.
 */
export function versionBlock(stamp: string, info: PageInfo): string {
  const page = info.boat ? `${info.page}, boat ${info.boat}` : info.page;
  const timezone = info.timezone ?? browserTimezone();
  const agent = (info.userAgent ?? globalThis.navigator?.userAgent ?? "").slice(
    0,
    MAX_USER_AGENT_LENGTH,
  );
  const lines = [`${APP_NAME}: v${stamp}`, `Page: ${page}`];
  if (typeof info.zoom === "number") {
    lines.push(`Map zoom: ${info.zoom}`);
  }
  lines.push(`Timezone: ${timezone || UNKNOWN}`, `Browser: ${agent || UNKNOWN}`);
  return lines.join("\n");
}

/** Put `text` on the clipboard through a control the page adds for the length of the call. */
function copyWithTextarea(text: string): boolean {
  if (typeof document === "undefined") {
    return false;
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.append(area);
  area.select();
  let copied: boolean;
  try {
    copied = document.execCommand("copy");
  } catch {
    copied = false;
  }
  area.remove();
  return copied;
}

/**
 * Copy the block, answering whether anything reached the clipboard: the clipboard API where the
 * browser allows it, a hidden textarea where it does not, and `false` when both are refused so the
 * page can say plainly that nothing was copied.
 */
export async function copyVersionBlock(text: string): Promise<boolean> {
  const clipboard = globalThis.navigator?.clipboard;
  if (clipboard?.writeText) {
    try {
      await clipboard.writeText(text);
      return true;
    } catch {
      return copyWithTextarea(text);
    }
  }
  return copyWithTextarea(text);
}
