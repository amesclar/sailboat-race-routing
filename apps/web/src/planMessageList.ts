// Plan feedback has one shape from the server: plain sentences in `plan.warnings` (SCRUM-1384).
// The owner asked for three groups — errors, warnings and notes — so the screen sorts each sentence
// by what it says. The server keeps one list and the wording stays the server's.

/** The three groups, in the order the window shows them. */
export type PlanMessageLevel = "error" | "warning" | "note";

export interface PlanMessage {
  level: PlanMessageLevel;
  text: string;
}

/** Group headings, in display order. */
export const MESSAGE_GROUPS: readonly { level: PlanMessageLevel; title: string }[] = [
  { level: "error", title: "Errors" },
  { level: "warning", title: "Warnings" },
  { level: "note", title: "Notes" },
];

/** A plan that cannot be trusted as drawn: a gap, or a course the crew has not verified. */
const ERROR_MARKS = ["is a gap:", "not verified by the crew", "These legs are estimated."];

/** A plan whose numbers may be wrong or incomplete. */
const WARNING_MARKS = [
  "outside the posted series",
  "runs past the posted series",
  "no polar data",
  "past the polar's edge",
  "was not checked",
  "are not available",
  "is not available",
  "not warned",
];

/** The group one sentence belongs to. Anything that is only for the reader's information is a note. */
export function messageLevel(text: string): PlanMessageLevel {
  const lower = text.toLowerCase();
  if (ERROR_MARKS.some((mark) => lower.includes(mark.toLowerCase()))) {
    return "error";
  }
  if (WARNING_MARKS.some((mark) => lower.includes(mark.toLowerCase()))) {
    return "warning";
  }
  return "note";
}

/** Every warning as a grouped message, in the order the server gave them. */
export function planMessages(warnings: readonly string[]): PlanMessage[] {
  return warnings.map((text) => ({ level: messageLevel(text), text }));
}

/** The non-empty groups in display order, each holding its messages in their original order. */
export function messageGroups(
  messages: readonly PlanMessage[],
): { level: PlanMessageLevel; title: string; items: PlanMessage[] }[] {
  return MESSAGE_GROUPS.map((group) => ({
    ...group,
    items: messages.filter((message) => message.level === group.level),
  })).filter((group) => group.items.length > 0);
}
