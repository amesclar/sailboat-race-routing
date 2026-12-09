// The three mark flavours, named where a crew changes one (SCRUM-883). The key used to stand on the
// chart all the time, under the Weather glyphs line, where it was read by people who had not yet
// opened a mark and was pushed down by a long glyph legend. The modal is the place it is needed: a
// constraint or a comment set there is what changes the shape, and the line above the key says what
// the mark reads as now.
//
// The shapes, the colours and the labels all come from the one list in `markSymbol.ts` (SCRUM-819),
// so a key that drifts from the marker is a test failure rather than a surprise on the water.

import { SHAPE_CLASS, TONE_CLASS } from "./markStyle";
import { SYMBOL_KEY } from "./markSymbol";

export function SymbolKey() {
  return (
    <ul
      aria-label="Mark symbols"
      data-testid="symbol-key"
      className="m-0 flex list-none flex-wrap items-center gap-x-[0.5rem] gap-y-[0.2rem] p-0 text-[0.7rem] text-muted"
    >
      {SYMBOL_KEY.map((entry) => (
        <li key={entry.tone} className="inline-flex items-center gap-[0.25rem]">
          <span
            aria-hidden="true"
            className={`inline-block h-[0.7rem] w-[0.7rem] border-2 ${SHAPE_CLASS[entry.shape]} ${TONE_CLASS[entry.tone]}`}
          />
          {entry.label}
        </li>
      ))}
    </ul>
  );
}
