import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

import App from "./App";
import { APP_VERSION } from "./version";

// The shell carries the run page and the polar panel, both of which read the API on mount. A stub
// that answers with no boats and no races keeps the page test about the shell.
beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => [] }) as Response),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

describe("App", () => {
  it("serves the planner shell with the run page", async () => {
    render(<App />);
    // The polar panel settles its first fetch, so the assertions below are not racing it.
    await screen.findByTestId("create-boat");

    expect(screen.getByRole("heading", { name: /sailboat race routing/i })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /run page/i })).toBeInTheDocument();
  });

  it("carries the boat polar beside the run page", async () => {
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

  it("offers no feedback link when the build has no address", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    expect(screen.queryByRole("link", { name: /send feedback/i })).toBeNull();
  });

  it("puts the feedback link in the masthead with the build stamp prefilled", async () => {
    vi.stubEnv("VITE_FEEDBACK_EMAIL", "crew@example.test");
    render(<App />);
    await screen.findByTestId("create-boat");

    const link = screen.getByRole("link", { name: /send feedback/i });
    const href = link.getAttribute("href") ?? "";

    expect(href).toMatch(/^mailto:crew@example\.test\?subject=/);
    expect(href).toContain(encodeURIComponent(APP_VERSION));
  });

  it("prints the build stamp beside the health link", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    expect(screen.getByTestId("build-version")).toHaveTextContent(APP_VERSION);
    expect(APP_VERSION).toMatch(/^\d+\.\d+\.\d+-[0-9a-z]/);
  });
});
