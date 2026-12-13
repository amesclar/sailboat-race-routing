// The sail names the plan can choose (SCRUM-1030). The crossover table in the API names these
// strings, and the plan matches a boat's inventory against them after trimming and folding case and
// spacing (SCRUM-976). A crew that types `J1` still gets a plan — the nearest sail it carries — but
// nothing on the page said so before a plan was made. These helpers name the table's sails, say
// which typed names it does not hold, and offer the nearest one when the typing is close.

/** The names the crossover table carries, in the order the table reads them. */
export const KNOWN_SAILS = [
  "Mainsail",
  "Genoa 1",
  "Genoa 2",
  "Genoa 3",
  "Genoa 4",
  "Spinnaker light",
  "Spinnaker medium",
  "Spinnaker heavy",
] as const;

/** The table's names as a crew reads them in one sentence, for a note that says what it can choose. */
export const SAIL_CHOICES =
  "Mainsail, Genoa 1 to 4, Spinnaker light, medium and heavy";

/** How the API compares a name: case and spacing do not count. */
function fold(name: string): string {
  return name.trim().toLowerCase().replace(/\s+/g, "");
}

/** The table's own spelling of a name that folds to the same string, or null. */
export function knownSail(name: string): string | null {
  const folded = fold(name);
  return KNOWN_SAILS.find((sail) => fold(sail) === folded) ?? null;
}

/**
 * The nearest table name for a typed one, or null when nothing is close. `J1` is the crew's word for
 * the first genoa; anything else is close only when it folds to a table name.
 */
export function nearestSail(name: string): string | null {
  const exact = knownSail(name);
  if (exact !== null) {
    return exact;
  }
  const jib = /^j(\d)$/.exec(fold(name));
  if (jib !== null) {
    return knownSail(`Genoa ${jib[1]}`);
  }
  return null;
}

/** A comma-separated inventory as the names it holds, trimmed and with empty entries dropped. */
export function sailNames(inventory: string): string[] {
  return inventory
    .split(",")
    .map((name) => name.trim())
    .filter((name) => name !== "");
}

/** The typed names the plan cannot choose: the table holds no sail that folds to them. */
export function unknownSails(inventory: string): string[] {
  return sailNames(inventory).filter((name) => knownSail(name) === null);
}
