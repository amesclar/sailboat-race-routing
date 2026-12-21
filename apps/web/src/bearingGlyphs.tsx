// The direction drawings for a wind reading and a current setting (SCRUM-874, SCRUM-1272): the chart
// readout and the schedule share them, so the two views draw the same barb and chevron.

import type { ReactNode } from "react";

import { barbFeathers } from "./bearings";

/**
 * A wind barb: a shaft turned to the side the wind comes from, a pennant per 50 knots and a
 * feather per 10, with a half feather for the last five. It is a drawing, so the row keeps a
 * spoken direction beside it.
 */
export function WindBarb({
  fromDeg,
  knots,
  testId = "wind-barb",
}: {
  fromDeg: number;
  knots: number;
  testId?: string;
}) {
  const { pennants, full, half, calm } = barbFeathers(knots);
  const marks: ReactNode[] = [];
  let at = 2.5;
  for (let index = 0; index < pennants; index += 1) {
    marks.push(
      <path key={`p${index}`} d={`M10 ${at} L4 ${at - 2} L10 ${at - 1.5} Z`} fill="currentColor" />,
    );
    at += 3.2;
  }
  for (let index = 0; index < full; index += 1) {
    marks.push(
      <line key={`f${index}`} x1="10" y1={at} x2="4" y2={at - 2} stroke="currentColor" strokeWidth="1.1" />,
    );
    at += 3.2;
  }
  if (half > 0) {
    marks.push(
      <line key="h" x1="10" y1={at} x2="7" y2={at - 1} stroke="currentColor" strokeWidth="1.1" />,
    );
  }
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 18 18"
      aria-hidden="true"
      data-testid={testId}
      className="shrink-0 text-ink"
      style={{ transform: `rotate(${Math.round(fromDeg)}deg)` }}
    >
      {calm ? (
        <circle cx="9" cy="9" r="2" fill="none" stroke="currentColor" strokeWidth="1.1" />
      ) : (
        <>
          <line x1="9" y1="9" x2="9" y2="1.5" stroke="currentColor" strokeWidth="1.1" />
          {marks}
        </>
      )}
    </svg>
  );
}

/** A current's set, drawn as a chevron pointing the way the water goes. */
export function CurrentChevron({
  setDeg,
  testId = "current-chevron",
}: {
  setDeg: number;
  testId?: string;
}) {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 14 14"
      aria-hidden="true"
      data-testid={testId}
      className="shrink-0 text-muted"
      style={{ transform: `rotate(${Math.round(setDeg)}deg)` }}
    >
      <path d="M7 1.5 L12 12 L7 9.5 L2 12 Z" fill="currentColor" />
    </svg>
  );
}
