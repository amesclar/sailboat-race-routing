// The boat list as the page offers it: the class boat first, because that is the hull the polar
// and the dimensions are written for, and everything else after it by name so the order is stable
// between two loads rather than the order the API happened to answer in.

import type { Boat } from "./api";

/** The class boat: the hull whose values the form and the seed polar carry. */
export const CLASS_BOAT = "J/120";

/** The hull a boat is, as the API says it: the class when the boat was saved without one. */
export function boatType(boat: Boat): string {
  const type = boat.type?.trim();
  return type ? type : CLASS_BOAT;
}

/** How a boat reads in a list: the hull, then the crew's name for it (SCRUM-676). */
export function boatLabel(boat: Boat): string {
  return `${boatType(boat)} - ${boat.name}`;
}

/**
 * The labels for a whole list, in its order, with the saved date where two would read the same
 * (SCRUM-966).
 *
 * Two boats of one class and name are both kept: a crew copies a boat to try a draft, or a whole
 * hull, and renaming either is not the point. The date tells them apart, and only the duplicate
 * pair carries it, so every other row stays short.
 */
export function boatLabels(boats: Boat[]): string[] {
  const counts = new Map<string, number>();
  for (const boat of boats) {
    counts.set(boatLabel(boat), (counts.get(boatLabel(boat)) ?? 0) + 1);
  }
  return boats.map((boat) => {
    const label = boatLabel(boat);
    const saved = boat.created_at ? ` — saved ${boat.created_at.slice(0, 10)}` : "";
    return (counts.get(label) ?? 0) > 1 && saved !== "" ? `${label}${saved}` : label;
  });
}

/**
 * Where ORC Sailor Services is searched for a boat's own certificate (SCRUM-935), and what to
 * type. The service asks for a free sign-in first and has no documented query string that preloads
 * a boat, so the link lands on its front door and the line beneath says exactly what to search —
 * inventing parameters would give a link that quietly does nothing.
 */
export const ORC_SEARCH_URL = "https://sas.orc.org/";

/** The two words a crew types on the search form: the hull, then the boat's name. */
export function orcSearchTerms(boat: Boat): [string, string] {
  return [boatType(boat), boat.name];
}

/** The line beside the link: what to search, what to bring back, and where it goes afterwards. */
export function orcSearchNote(boat: Boat): string {
  const [hull, name] = orcSearchTerms(boat);
  return `Sign in, open Search for certificates, and search ${hull} and ${name}. Bring back the boat's own certificate, or its Speed Guide, and import it with Import a table.`;
}

/** The boats in the order the page lists them, without changing the array it was given. */
export function classFirst(boats: Boat[]): Boat[] {
  const rank = (boat: Boat) => (boatType(boat) === CLASS_BOAT ? 0 : 1);
  return [...boats].sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name));
}
