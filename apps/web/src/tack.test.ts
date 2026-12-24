import { describe, expect, it } from "vitest";

import { tackOf } from "./tack";

describe("tackOf", () => {
  it("names the side the wind comes from, relative to the course", () => {
    // Sailing north: wind from the west is the left side, from the east the right side.
    expect(tackOf(0, 270)).toBe("P");
    expect(tackOf(0, 90)).toBe("S");
  });

  it("handles a course that crosses north", () => {
    // Sailing 350°, wind from 20° is 30° to the right; wind from 300° is 50° to the left.
    expect(tackOf(350, 20)).toBe("S");
    expect(tackOf(350, 300)).toBe("P");
  });

  it("names the wind side on a downwind leg", () => {
    // Sailing dead downwind: wind from 225° (left-rear) is P, from 135° (right-rear) is S.
    expect(tackOf(0, 225)).toBe("P");
    expect(tackOf(0, 135)).toBe("S");
  });

  it("follows the plan's fixtures", () => {
    // 205° on a 312.4° course is 107° to the left; 212° on a 210.1° course is 2° to the right.
    expect(tackOf(312.4, 205)).toBe("P");
    expect(tackOf(210.1, 212)).toBe("S");
  });

  it("shows a dash when the leg has no wind reading", () => {
    expect(tackOf(0, null)).toBe("—");
    expect(tackOf(0, undefined)).toBe("—");
    expect(tackOf(0, Number.NaN)).toBe("—");
  });
});
