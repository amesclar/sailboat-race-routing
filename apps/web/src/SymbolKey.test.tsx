import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SymbolKey } from "./SymbolKey";
import { SYMBOL_KEY } from "./markSymbol";

describe("SymbolKey", () => {
  it("names every mark symbol in the one list, label and glyph together", () => {
    render(<SymbolKey />);

    const key = screen.getByTestId("symbol-key");
    expect(key.querySelectorAll("li[data-symbol-glyph]")).toHaveLength(SYMBOL_KEY.length);
    for (const entry of SYMBOL_KEY) {
      expect(key.textContent).toContain(entry.label);
    }
    expect(key.querySelector('[data-symbol-glyph="triangle"]')).not.toBeNull();
    expect(key.querySelector('[data-symbol-glyph="square"]')).not.toBeNull();
    expect(key.querySelector('[data-symbol-glyph="start"]')).not.toBeNull();
    expect(key.querySelector('[data-symbol-glyph="finish"]')).not.toBeNull();
    expect(key.querySelector('[data-symbol-glyph="log"]')).not.toBeNull();
    expect(key.textContent).toContain("amber");
  });
});
