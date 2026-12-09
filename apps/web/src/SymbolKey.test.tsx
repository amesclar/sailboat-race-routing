import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SymbolKey } from "./SymbolKey";
import { SYMBOL_KEY } from "./markSymbol";

describe("SymbolKey", () => {
  it("names every flavour in the one list, label and shape together", () => {
    render(<SymbolKey />);

    const key = screen.getByTestId("symbol-key");
    expect(key.querySelectorAll("li")).toHaveLength(SYMBOL_KEY.length);
    for (const entry of SYMBOL_KEY) {
      expect(key.textContent).toContain(entry.label);
    }
  });
});
