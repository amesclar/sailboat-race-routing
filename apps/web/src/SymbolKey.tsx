// The mark symbols, named where a crew changes one (SCRUM-883, SCRUM-1423). The modal is the place
// it is needed: the role, the side or a comment set there is what changes the symbol, and the line
// above the key says what the mark reads as now.
//
// The shapes, colours and labels all come from the one list in `markSymbol.ts` (SCRUM-819), so a
// key that drifts from the marker is a test failure rather than a surprise on the water.

import {
  COMMENT_BADGE_CLASS,
  GLYPH_CLASS,
  MARK_LINE_CLASS,
  MARK_LOG_LINE_CLASS,
} from "./markStyle";
import { SYMBOL_KEY, type MarkGlyph } from "./markSymbol";

function KeySwatch({ glyph, comment = false }: { glyph: MarkGlyph; comment?: boolean }) {
  if (glyph === "start" || glyph === "finish" || glyph === "log") {
    return (
      <span aria-hidden="true" className="relative inline-flex h-[0.85rem] w-[1.4rem] flex-col items-center justify-center">
        <span className={glyph === "log" ? `${MARK_LOG_LINE_CLASS} !w-[1.4rem]` : `${MARK_LINE_CLASS} !w-[1.4rem]`} />
        <span className="text-[0.55rem] leading-none text-ink">
          {glyph === "start" ? "⚑" : glyph === "finish" ? "🏁" : "◷"}
        </span>
      </span>
    );
  }
  const size = glyph === "circle" ? "h-[0.75rem] w-[0.75rem]" : "h-[0.85rem] w-[0.85rem]";
  return (
    <span aria-hidden="true" className={`relative inline-flex ${size} ${GLYPH_CLASS[glyph]}`}>
      {comment ? <span className={COMMENT_BADGE_CLASS} /> : null}
    </span>
  );
}

export function SymbolKey() {
  return (
    <ul
      aria-label="Mark symbols"
      data-testid="symbol-key"
      className="m-0 flex list-none flex-wrap items-center gap-x-[0.5rem] gap-y-[0.2rem] p-0 text-[0.7rem] text-muted"
    >
      <li className="w-full">For a round mark: keep to port or starboard by the shape.</li>
      {SYMBOL_KEY.map((entry) => (
        <li
          key={`${entry.glyph}-${entry.tone}-${entry.comment === true ? "comment" : "plain"}`}
          data-symbol-glyph={entry.glyph}
          data-symbol-tone={entry.tone}
          className="inline-flex items-center gap-[0.25rem]"
        >
          <KeySwatch glyph={entry.glyph} comment={entry.comment === true} />
          {entry.label}
        </li>
      ))}
    </ul>
  );
}
