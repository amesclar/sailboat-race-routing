import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
  // The stored choice outlives a test otherwise, and the next one opens on the wrong unit.
  window.localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
  // The phone test installs `matchMedia` itself, because jsdom has none.
  Reflect.deleteProperty(window, "matchMedia");
});

/** The `MediaQueryList` shape the shell reads, with the answer the test wants. */
function phoneViewport(matches: boolean) {
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    writable: true,
    value: () => ({
      matches,
      media: "(max-width: 767px)",
      onchange: null,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
      dispatchEvent: () => false,
    }),
  });
}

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

  it("puts the feedback link in the top bar with the build stamp prefilled", async () => {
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

  it("prints the stamp the running API reports, not only the baked one", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const body = String(input) === "/health" ? { version: "0.0.0-feed123" } : [];
        return { ok: true, status: 200, json: async () => body } as Response;
      }),
    );
    render(<App />);

    await waitFor(() =>
      expect(screen.getByTestId("build-version")).toHaveTextContent("0.0.0-feed123"),
    );
  });

  it("keeps the baked stamp when the API cannot be asked", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new Error("offline");
      }),
    );
    render(<App />);

    await waitFor(() =>
      expect(screen.getByTestId("build-version")).toHaveTextContent(APP_VERSION),
    );
  });

  it("puts the settings gear in the top bar and keeps the unit chosen", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    fireEvent.click(screen.getByRole("button", { name: /settings/i }));
    const dialog = screen.getByRole("dialog", { name: /settings/i });
    expect(within(dialog).getByRole("radio", { name: /metres/i })).toBeChecked();

    fireEvent.click(within(dialog).getByRole("radio", { name: /feet/i }));
    expect(within(dialog).getByRole("radio", { name: /feet/i })).toBeChecked();
    expect(window.localStorage.getItem("sailboat-race-routing.settings")).toBe(
      '{"units":"imperial"}',
    );

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
    expect(screen.getByLabelText(/loa, ft/i)).toBeInTheDocument();
  });

  it("puts the stamp, the inert weather controls and the panels toggle in the top bar", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    const bar = screen.getByRole("banner");
    expect(within(bar).getByTestId("build-version")).toHaveTextContent(APP_VERSION);
    expect(within(bar).getByLabelText(/location search/i)).toBeDisabled();
    expect(within(bar).getByLabelText(/model/i)).toBeDisabled();
    expect(within(bar).getByRole("button", { name: "Wind" })).toBeDisabled();
    expect(within(bar).getByRole("button", { name: "Currents" })).toBeDisabled();
    expect(within(bar).getByTestId("toggle-drawer")).toHaveAttribute("aria-expanded", "true");
    // The key waits for SCRUM-697's glyphs, so the shell carries none.
    expect(screen.queryByRole("complementary", { name: /map key/i })).toBeNull();
  });

  it("closes and reopens the panels drawer from the top bar", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    const drawer = screen.getByTestId("drawer");
    expect(drawer).not.toHaveAttribute("inert");

    fireEvent.click(screen.getByTestId("toggle-drawer"));
    expect(drawer).toHaveAttribute("inert");
    expect(screen.getByTestId("toggle-drawer")).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(screen.getByTestId("toggle-drawer"));
    expect(drawer).not.toHaveAttribute("inert");

    fireEvent.click(screen.getByTestId("close-drawer"));
    expect(drawer).toHaveAttribute("inert");
  });

  it("shows the not-supported notice on a phone instead of the planner", async () => {
    phoneViewport(true);
    render(<App />);

    expect(screen.getByRole("status")).toHaveTextContent(/not currently supported/i);
    expect(screen.queryByRole("region", { name: /run page/i })).toBeNull();
    expect(screen.queryByRole("banner")).toBeNull();
  });

  it("keeps the planner on a tablet-sized viewport", async () => {
    phoneViewport(false);
    render(<App />);
    await screen.findByTestId("create-boat");

    expect(screen.getByRole("region", { name: /run page/i })).toBeInTheDocument();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("puts the forecast steps in a time bar, unwired", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    const steps = screen.getByRole("group", { name: /forecast steps/i });
    expect(within(steps).getAllByRole("button")).toHaveLength(6);
    expect(within(steps).getByRole("button", { name: "Now" })).toBeDisabled();
    expect(screen.getByLabelText(/forecast time/i)).toBeInTheDocument();
  });

  it("closes the settings dialog from its Close button and the backdrop", async () => {
    render(<App />);
    await screen.findByTestId("create-boat");

    fireEvent.click(screen.getByTestId("open-settings"));
    const dialog = screen.getByRole("dialog", { name: /settings/i });
    fireEvent.click(within(dialog).getByRole("button", { name: /close/i }));
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();

    fireEvent.click(screen.getByTestId("open-settings"));
    fireEvent.click(screen.getByTestId("settings-backdrop"));
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
  });
});
