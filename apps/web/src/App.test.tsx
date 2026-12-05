import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

import App from "./App";

// The shell now carries the polar panel, which reads the API on mount. A stub that answers with
// no boats keeps the page test about the shell.
beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => [] }) as Response),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("App", () => {
  it("serves the planner shell with its map placeholder", async () => {
    render(<App />);
    // The polar panel settles its first fetch, so the assertions below are not racing it.
    await screen.findByTestId("create-boat");

    expect(screen.getByRole("heading", { name: /sailboat race routing/i })).toBeInTheDocument();
    expect(screen.getByText(/map placeholder/i)).toBeInTheDocument();
    expect(screen.getByTestId("map-canvas")).toBeInTheDocument();
  });

  it("carries the boat polar beside the map", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    expect(screen.getByRole("region", { name: /boat polar/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /boat polar/i })).toBeInTheDocument();
  });

  it("links to the API health endpoint", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    expect(screen.getByRole("link", { name: /api health/i })).toHaveAttribute("href", "/health");
  });
});
