import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

import App from "./App";
import { RECORDED_CONDITIONS } from "./conditionsFixture";
import { RACE, ROUTES, mockApi } from "./runTestKit";
import { APP_VERSION } from "./version";

// The shell carries the run page and the polar panel, both of which read the API on mount. A stub
// that answers with no boats and no races keeps the page test about the shell. It also answers the
// feedback capability probe with `[]`, so the stamp stays the copyable badge rather than the dialog's
// trigger unless a test asks for it (SCRUM-650).
beforeEach(() => {
  // The chart's readout asks for conditions as soon as the page mounts (SCRUM-738), so the stub
  // answers it with the recorded weekend; every other endpoint still answers with nothing.
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const body = String(input).startsWith("/api/v1/conditions") ? RECORDED_CONDITIONS : [];
      return { ok: true, status: 200, json: async () => body } as Response;
    }),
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
  // So does the badge test, for the clipboard.
  Reflect.deleteProperty(navigator, "clipboard");
});

/**
 * The `MediaQueryList` shape the shell reads, with the answer the test wants and a way to cross the
 * phone width, as rotating a tablet or dragging a window does (SCRUM-1302).
 */
function phoneViewport(matches: boolean) {
  const listeners = new Set<(event: MediaQueryListEvent) => void>();
  const list = {
    matches,
    media: "(max-width: 767px)",
    onchange: null,
    addEventListener: (_type: string, listener: (event: MediaQueryListEvent) => void) => {
      listeners.add(listener);
    },
    removeEventListener: (_type: string, listener: (event: MediaQueryListEvent) => void) => {
      listeners.delete(listener);
    },
    addListener: () => undefined,
    removeListener: () => undefined,
    dispatchEvent: () => false,
  };
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    writable: true,
    value: () => list,
  });
  return {
    set(next: boolean) {
      list.matches = next;
      listeners.forEach((listener) => listener({ matches: next } as MediaQueryListEvent));
    },
  };
}

/** The chart is the landing page (SCRUM-706), so a test that needs the planner opens it first. */
async function openPlanning() {
  fireEvent.click(screen.getByTestId("open-planning"));
  return screen.findByTestId("section-race");
}

const WEATHER_MODELS = [
  {
    id: "hrrr",
    label: "HRRR (3 km)",
    resolution_km: 3,
    area: "US",
    update_hours: 1,
    forecast_horizon_hours: 48,
    archive_starts_on: "2020-01-01",
  },
  {
    id: "gfs",
    label: "GFS (13 km)",
    resolution_km: 13,
    area: "Global",
    update_hours: 6,
    forecast_horizon_hours: 240,
    archive_starts_on: "2020-01-01",
  },
];

describe("App", () => {
  it("greets the crew with the NOAA paper chart and its credit (SCRUM-698)", async () => {
    render(<App />);
    // The picker opens on the paper chart; CHS draws through the planner's tile route (SCRUM-712).
    const picker = screen.getByTestId("chart-source") as HTMLSelectElement;
    expect(picker.value).toBe("paper_chart");
    const chs = within(picker).getByRole("option", { name: "CHS" }) as HTMLOptionElement;
    expect(chs.disabled).toBe(false);
    expect(chs.title).toMatch(/Canadian waters/);

    // Depth and Seamarks are on by default in Settings (SCRUM-1457); flipping one flips the credit.
    fireEvent.click(screen.getByTestId("open-settings"));
    expect((screen.getByTestId("overlay-seamarks") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByTestId("overlay-depth") as HTMLInputElement).checked).toBe(true);
    expect(screen.getByTestId("chart-attribution")).toHaveTextContent(
      "© NOAA Office of Coast Survey · Bathymetry © CHS NONNA · Seamarks © OpenSeaMap contributors · Not for navigation",
    );
    fireEvent.click(screen.getByTestId("overlay-depth"));
    expect(screen.getByTestId("chart-attribution")).toHaveTextContent(
      "© NOAA Office of Coast Survey · Seamarks © OpenSeaMap contributors · Not for navigation",
    );
    expect(screen.getByTestId("chart-attribution")).not.toHaveTextContent("Bathymetry");
  });

  it("serves the planner shell with the run page", async () => {
    render(<App />);
    // The polar panel settles its first fetch, so the assertions below are not racing it.
    await openPlanning();

    expect(screen.getByRole("heading", { name: /route planner/i })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /run page/i })).toBeInTheDocument();
  });

  it("carries the polar sets inside the boat card, in the Polars fold (SCRUM-955, SCRUM-1364)", async () => {
    const race = { id: 3, name: "Puget Sound race", legs: [{ id: 5, number: 1, name: "Day one" }] };
    const boat = { id: 1, name: "J/120" };
    mockApi((_method, url) => {
      if (url === "/api/v1/events") return { body: [race] };
      if (url === "/api/v1/boats") return { body: [boat] };
      if (url === "/api/v1/boats/1/polar-sets") return { body: [] };
      if (url === "/api/v1/boat-types") return { body: [] };
      if (url.startsWith("/api/v1/conditions")) return { body: RECORDED_CONDITIONS };
      return { body: [] };
    });
    render(<App />);
    fireEvent.click(screen.getByTestId("open-planning"));
    const raceSection = await screen.findByTestId("section-race");
    expect(raceSection).toHaveAttribute("data-open", "false");
    fireEvent.click(screen.getByTestId("open-boat"));
    const card = await screen.findByRole("region", { name: /^boat$/i });
    fireEvent.click(within(card).getByTestId("boat-fold-polars"));
    expect(await within(card).findByRole("group", { name: /polar sets/i })).toBeInTheDocument();
    expect(within(card).getByRole("heading", { name: /polar sets/i })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /boat polar/i })).toBeNull();
  });

  it("links to the API health endpoint", async () => {
    render(<App />);
    await openPlanning();

    expect(screen.getByRole("link", { name: /api health/i })).toHaveAttribute("href", "/health");
  });

  it("names the way in the bar, and says so where the endpoint cannot file", async () => {
    render(<App />);
    await screen.findByTestId("feedback-link");

    // The bar carries a word for the way in (SCRUM-863), and the version is the footer's alone
    // (SCRUM-1020): the reporter files from the link, and the bar names no build.
    expect(within(screen.getByRole("banner")).queryByTestId("app-version")).toBeNull();
    expect(screen.getByTestId("copy-version")).toHaveTextContent(`v${APP_VERSION}`);
    const link = within(screen.getByRole("banner")).getByRole("button", { name: "Send feedback" });
    expect(link).toHaveAttribute("aria-haspopup", "dialog");
    expect(link).toHaveAttribute("aria-expanded", "false");
    // The control is wind-map's mark, not a word (SCRUM-948). The name and the title still tell a
    // reader what a press does, and the glyph stays out of the name.
    expect(link).toHaveAttribute("aria-label", "Send feedback");
    expect(link).toHaveAttribute("title", "Send feedback");
    expect(link.textContent).toBe("");
    const mark = link.querySelector("svg");
    expect(mark).not.toBeNull();
    expect(mark).toHaveAttribute("aria-hidden", "true");

    fireEvent.click(link);
    const panel = screen.getByTestId("feedback-unavailable");
    expect(panel).toHaveTextContent(/cannot file a report/i);
    expect(screen.getByText(/copy for chat or a ticket/i)).toBeInTheDocument();
    expect(within(panel).queryByRole("form")).toBeNull();

    // Closing returns the focus to the control that opened it, and Escape closes it too.
    fireEvent.click(within(panel).getByRole("button", { name: /^close$/i }));
    expect(screen.queryByTestId("feedback-unavailable")).toBeNull();
    expect(link).toHaveFocus();
    fireEvent.click(link);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("feedback-unavailable")).toBeNull();

    // The focused mark takes the press, and the close returns the focus to it.
    link.focus();
    expect(link).toHaveFocus();
    fireEvent.click(link);
    fireEvent.click(within(screen.getByTestId("feedback-unavailable")).getByRole("button", { name: /^close$/i }));
    expect(link).toHaveFocus();
  });

  it("opens the copied dialog from the build stamp and files a report against the mocked endpoint", async () => {
    const posts: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/api/feedback") {
          if ((init?.method ?? "GET") === "GET") {
            return { ok: true, status: 200, json: async () => ({ enabled: true, missing: [] }) } as Response;
          }
          posts.push(String(init?.body ?? ""));
          return {
            ok: true,
            status: 201,
            json: async () => ({ issue_key: "SCRUM-1", issue_url: "https://example.test/SCRUM-1" }),
          } as Response;
        }
        return { ok: true, status: 200, json: async () => [] } as Response;
      }),
    );
    render(<App />);
    await openPlanning();

    // The link is the trigger (SCRUM-863): one control, and the report names the build the footer
    // carries (SCRUM-1020).
    const trigger = await screen.findByTestId("feedback-link");
    expect(trigger).toHaveAccessibleName("Send feedback");
    expect(trigger).toHaveAttribute("aria-haspopup", "dialog");
    fireEvent.click(trigger);
    const dialog = screen.getByTestId("feedback-dialog");
    expect(within(dialog).getByTestId("feedback-version")).toHaveTextContent(APP_VERSION);

    fireEvent.change(within(dialog).getByRole("textbox", { name: /subject/i }), {
      target: { value: "The chart does not draw" },
    });
    fireEvent.change(within(dialog).getByRole("textbox", { name: /what happened/i }), {
      target: { value: "Nothing renders on the map after a reload." },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: /^send$/i }));

    await waitFor(() => expect(posts).toHaveLength(1));
    expect(JSON.parse(posts[0])).toMatchObject({
      type: "bug",
      subject: "The chart does not draw",
      app_version: APP_VERSION,
    });
    // The app answers the send itself (SCRUM-777): the form goes and a plain acknowledgement takes
    // its place, with no issue key — the sender is not a reader of the tracker.
    const filed = await screen.findByTestId("feedback-filed");
    expect(filed).toHaveTextContent(/thank you/i);
    expect(filed).toHaveTextContent(/your feedback has been logged/i);
    expect(filed).not.toHaveTextContent(/SCRUM-1/);
    expect(screen.queryByTestId("feedback-dialog")).toBeNull();

    // The breadcrumbs the pinned copy does not gather itself travel with the report.
    const extra = JSON.parse(JSON.parse(posts[0]).extra);
    expect(extra.page).toContain("http");
    expect(extra.timezone).toEqual(expect.any(String));
    expect(extra.useragent.length).toBeLessThanOrEqual(200);
    // The size, its ratio and the screen (SCRUM-1047): one number alone cannot be reproduced from.
    expect(extra.viewport).toMatch(/^\d+x\d+ @\d+(\.\d+)?, screen (\d+x\d+|unknown)$/);

    // Closing puts the focus back on the stamp, so a keyboard reader is where they left off.
    fireEvent.click(within(filed).getByRole("button", { name: /^close$/i }));
    expect(screen.queryByTestId("feedback-filed")).toBeNull();
    expect(screen.getByTestId("feedback-link")).toHaveFocus();

    // The next open starts at the form again, not at the acknowledgement.
    fireEvent.click(screen.getByTestId("feedback-link"));
    expect(screen.getByTestId("feedback-dialog")).toBeTruthy();
  });

  it("dismisses the acknowledgement on Escape", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/api/feedback" && (init?.method ?? "GET") !== "GET") {
          return {
            ok: true,
            status: 201,
            json: async () => ({ issue_key: "SCRUM-1", issue_url: "https://example.test/SCRUM-1" }),
          } as Response;
        }
        if (url === "/api/feedback") {
          return { ok: true, status: 200, json: async () => ({ enabled: true, missing: [] }) } as Response;
        }
        return { ok: true, status: 200, json: async () => [] } as Response;
      }),
    );
    render(<App />);
    await openPlanning();
    fireEvent.click(await screen.findByTestId("feedback-link"));
    const dialog = screen.getByTestId("feedback-dialog");
    fireEvent.change(within(dialog).getByRole("textbox", { name: /subject/i }), {
      target: { value: "Waves are blank" },
    });
    fireEvent.change(within(dialog).getByRole("textbox", { name: /what happened/i }), {
      target: { value: "The overlay draws nothing." },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: /^send$/i }));
    await screen.findByTestId("feedback-filed");

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("feedback-filed")).toBeNull();
    expect(screen.getByTestId("feedback-link")).toHaveFocus();
  });

  it("copies the version and the page's details from the footer (SCRUM-680)", async () => {
    const written: string[] = [];
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText: async (text: string) => {
          written.push(text);
        },
      },
    });
    render(<App />);
    await openPlanning();

    const button = screen.getByTestId("copy-version");
    expect(button).toHaveTextContent(`v${APP_VERSION}`);
    fireEvent.click(button);

    // The label and the live region both acknowledge it, and the block is the built text.
    await waitFor(() => expect(button).toHaveTextContent("version info copied to clipboard"));
    expect(screen.getByTestId("copy-version-status")).toHaveTextContent(
      "version info copied to clipboard",
    );
    const lines = written[0].split("\n");
    expect(lines).toHaveLength(9);
    expect(lines[0]).toBe(`Sailboat race routing v${APP_VERSION}`);
    expect(lines[1]).toBe(`Page: ${window.location.href}`);
    expect(lines[2]).toMatch(/^Viewport: /);
    expect(lines[3]).toMatch(/^Timezone: /);
    expect(lines[4]).toMatch(/^Browser: /);
    expect(lines[5]).toBe("State: race none · leg none · plan none · course none");
    expect(lines[6]).toBe("Boat: none");
    expect(lines[7]).toBe("Plan inputs: none");
    expect(lines[8]).toMatch(
      /^Chart: base paper_chart · overlay wind, current, waves · step Now \(\d{2}:\d{2}\)$/,
    );
  });

  it("copies the build from inside the feedback dialog, where the stamp only opens it (SCRUM-817)", async () => {
    const written: string[] = [];
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText: async (text: string) => {
          written.push(text);
        },
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/feedback") {
          return {
            ok: true,
            status: 200,
            json: async () => ({ enabled: true, missing: [] }),
          } as Response;
        }
        return { ok: true, status: 200, json: async () => [] } as Response;
      }),
    );
    render(<App />);
    await openPlanning();

    // The bar has no version now (SCRUM-1020), so the link is the one way in.
    const trigger = await screen.findByTestId("feedback-link");
    expect(screen.queryByTestId("app-version")).toBeNull();
    fireEvent.click(trigger);

    // The dialog prints the build; the copy button beside it carries no second version label and
    // pastes the app's one triage block (SCRUM-1091).
    const dialog = screen.getByTestId("feedback-dialog");
    expect(within(dialog).getByTestId("feedback-version")).toHaveTextContent(APP_VERSION);
    const copy = screen.getByRole("button", { name: "Copy version" });
    expect(copy).not.toHaveTextContent(APP_VERSION);
    fireEvent.click(copy);

    expect(await screen.findByTestId("version-copy-status")).toHaveTextContent(
      "version info copied to clipboard",
    );
    expect(written[0]).toContain(`Sailboat race routing v${APP_VERSION}`);
    expect(written[0]).toContain(`Page: ${window.location.href}`);
    expect(written[0]).toContain("Viewport: ");
    expect(written[0]).toContain("Timezone: ");
    expect(written[0]).toContain("Browser:");
    expect(written[0]).toContain("State: ");
    expect(written[0]).toContain("Boat: ");
    expect(written[0]).toContain("Plan inputs: ");
    expect(written[0]).toContain("Chart: ");

    // Closing takes the copy with it: the overlay is the only place it was offered.
    fireEvent.click(within(dialog).getByRole("button", { name: /^close$/i }));
    expect(screen.queryByTestId("app-version")).toBeNull();
  });

  it("pastes the same triage block from the footer and from Feedback (SCRUM-1091)", async () => {
    const written: string[] = [];
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText: async (text: string) => {
          written.push(text);
        },
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/feedback") {
          return {
            ok: true,
            status: 200,
            json: async () => ({ enabled: true, missing: [] }),
          } as Response;
        }
        return { ok: true, status: 200, json: async () => [] } as Response;
      }),
    );
    render(<App />);
    await openPlanning();

    fireEvent.click(screen.getByTestId("copy-version"));
    await waitFor(() =>
      expect(screen.getByTestId("copy-version")).toHaveTextContent(
        "version info copied to clipboard",
      ),
    );
    fireEvent.click(await screen.findByTestId("feedback-link"));
    fireEvent.click(screen.getByTestId("app-version"));
    await waitFor(() => expect(written).toHaveLength(2));

    expect(written[1]).toBe(written[0]);
    expect(written[0]).toContain("State: race none · leg none · plan none · course none");
    expect(written[0]).toContain("Boat: none");
    expect(written[0]).toContain("Chart: ");
    // Both buttons show the same confirmation text for the same time.
    expect(screen.getByTestId("copy-version")).toHaveTextContent(
      "version info copied to clipboard",
    );
    expect(screen.getByTestId("app-version")).toHaveTextContent(
      "version info copied to clipboard",
    );
  });

  it("shows the version once, in the footer (SCRUM-1020)", async () => {
    render(<App />);
    await openPlanning();

    // The bar names the page; the build is the footer's, so a crew reads one version on screen.
    expect(within(screen.getByRole("banner")).queryByTestId("app-version")).toBeNull();
    expect(screen.getByTestId("copy-version")).toHaveTextContent(`v${APP_VERSION}`);
    expect(APP_VERSION).toMatch(/^\d+\.\d+\.\d+-[0-9a-z]/);
    const stamped = [...document.querySelectorAll("body *")].filter(
      (element) => element.children.length === 0 && element.textContent === `v${APP_VERSION}`,
    );
    expect(stamped).toHaveLength(1);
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
      expect(screen.getByTestId("copy-version")).toHaveTextContent("v0.0.0-feed123"),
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
      expect(screen.getByTestId("copy-version")).toHaveTextContent(`v${APP_VERSION}`),
    );
  });

  it("clears a searched place, and a new search replaces the old one (SCRUM-1023)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.startsWith("/api/v1/place-lookup")) {
          const name = url.toLowerCase().includes("blaine") ? "Blaine" : "Bellingham";
          return {
            ok: true,
            status: 200,
            json: async () => [
              {
                name,
                region: "Washington",
                country: "United States",
                latitude: name === "Blaine" ? 48.99 : 48.75,
                longitude: -122.48,
              },
            ],
          } as Response;
        }
        return { ok: true, status: 200, json: async () => [] } as Response;
      }),
    );
    render(<App />);
    await openPlanning();

    const field = screen.getByLabelText("Location search");
    fireEvent.change(field, { target: { value: "Bellingham" } });
    fireEvent.click(
      await screen.findByRole("option", { name: /Bellingham/ }, { timeout: 3_000 }),
    );
    const clear = await screen.findByTestId("clear-place");
    expect(clear).toHaveAccessibleName("Clear Bellingham");

    // A second search leaves one place marked, and the control names that one.
    fireEvent.change(field, { target: { value: "Blaine" } });
    fireEvent.click(await screen.findByRole("option", { name: /Blaine/ }));
    expect(screen.getAllByTestId("clear-place")).toHaveLength(1);
    expect(screen.getByTestId("clear-place")).toHaveAccessibleName("Clear Blaine");

    fireEvent.click(screen.getByTestId("clear-place"));
    expect(screen.queryByTestId("clear-place")).toBeNull();
    // The words that found the place go with it, so the field names nothing unmarked (SCRUM-1095).
    expect(screen.getByLabelText("Location search")).toHaveValue("");
  });

  it("puts the settings gear in the top bar and keeps the unit chosen", async () => {
    mockApi((method, url, body) =>
      url === "/api/v1/events" ? { body: [RACE] } : ROUTES(method, url, body),
    );
    render(<App />);
    await openPlanning();
    fireEvent.click(await screen.findByTestId("open-boat"));
    fireEvent.click(screen.getByTestId("show-boat-form"));

    fireEvent.click(screen.getByRole("button", { name: /settings/i }));
    const dialog = screen.getByRole("dialog", { name: /settings/i });
    expect(within(dialog).getByRole("radio", { name: /^nautical/i })).toBeChecked();
    expect(within(dialog).getByTestId("units-in-force")).toHaveTextContent(
      "lengths m, speeds kn, distances nm, depths m",
    );

    fireEvent.click(within(dialog).getByRole("radio", { name: /^imperial/i }));
    expect(within(dialog).getByRole("radio", { name: /^imperial/i })).toBeChecked();
    expect(within(dialog).getByTestId("units-in-force")).toHaveTextContent(
      "lengths ft, speeds kn, distances nm, depths ft",
    );
    expect(window.localStorage.getItem("sailboat-race-routing.settings")).toBe(
      '{"version":7,"units":{"length":"ft","speed":"kn","distance":"nm","depth":"ft"},"bearings":"degrees","panelWidth":null,"overlays":["depth","seamarks"],"weatherLayers":{"wind":true,"current":true,"waves":true},"weatherModel":null}',
    );

    // How a direction reads is the same dialog's second choice (SCRUM-874), kept beside the units.
    fireEvent.click(within(dialog).getByRole("radio", { name: /^cardinal/i }));
    expect(within(dialog).getByRole("radio", { name: /^cardinal/i })).toBeChecked();
    expect(window.localStorage.getItem("sailboat-race-routing.settings")).toContain(
      '"bearings":"cardinal"',
    );

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
    expect(screen.getByTestId("boat-adjustment")).toBeInTheDocument();
  });

  it("closes the settings dialog from inside it, and keeps the units", async () => {
    mockApi((method, url, body) =>
      url === "/api/v1/events" ? { body: [RACE] } : ROUTES(method, url, body),
    );
    render(<App />);
    await openPlanning();
    fireEvent.click(await screen.findByTestId("open-boat"));
    fireEvent.click(screen.getByTestId("show-boat-form"));

    // Done closes it, and the choice survives: the boat form reads feet (SCRUM-679).
    fireEvent.click(screen.getByTestId("open-settings"));
    fireEvent.click(screen.getByRole("radio", { name: /^imperial/i }));
    fireEvent.click(screen.getByTestId("settings-done"));
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
    expect(screen.getByTestId("boat-adjustment")).toBeInTheDocument();

    // The × does the same, and both name themselves for a screen reader.
    fireEvent.click(screen.getByTestId("open-settings"));
    expect(screen.getByTestId("settings-done")).toHaveTextContent("Done");
    expect(screen.getByTestId("settings-close")).toHaveAccessibleName("Close settings");
    fireEvent.click(screen.getByTestId("settings-close"));
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
    expect(screen.getByTestId("boat-adjustment")).toBeInTheDocument();
  });

  it("puts the inert weather controls and the panels toggle in the top bar", async () => {
    render(<App />);
    await openPlanning();

    const bar = screen.getByRole("banner");
    // The bar carries no stamp (SCRUM-1020): the footer is where the build is read.
    expect(within(bar).queryByTestId("app-version")).toBeNull();
    // The place search works over the saved library (SCRUM-737), and its title names no ticket
    // that is done: a control that does something carries no "not wired" note.
    const search = within(bar).getByLabelText(/location search/i);
    expect(search).toBeEnabled();
    expect(search.getAttribute("title") ?? "").not.toMatch(/SCRUM-\d+/);
    expect(within(bar).getByLabelText(/^model$/i)).toBeDisabled();
    // Two pickers, names only (SCRUM-1457): the map picker and the model picker share the centre;
    // the weather overlay, Depth, Seamarks and Weather glyphs moved into Settings.
    const centre = within(bar).getByRole("group", { name: /map and weather model/i });
    expect(within(centre).getByTestId("chart-source")).toBeEnabled();
    expect(within(centre).getByLabelText(/^model$/i)).toBeDisabled();
    expect(within(bar).queryByLabelText(/weather overlay/i)).toBeNull();
    expect(within(bar).queryByTestId("overlay-depth")).toBeNull();
    expect(within(bar).queryByTestId("overlay-seamarks")).toBeNull();
    expect(within(bar).getByTestId("toggle-drawer")).toHaveAttribute("aria-expanded", "false");
    expect(within(bar).getByTestId("open-planning")).toHaveAttribute("aria-expanded", "true");
    // The entry reads Plan Setup and the results control is a glyph named Plan Results (SCRUM-1035).
    expect(within(bar).getByTestId("open-planning")).toHaveTextContent("Plan Setup");
    // The old top-left chart box is gone (SCRUM-1457).
    expect(screen.queryByTestId("toggle-weather-glyphs")).toBeNull();
  });

  it("gives the top bar one control style with named icons and titles (SCRUM-1270)", async () => {
    render(<App />);
    await screen.findByRole("group", { name: /map and weather model/i });

    const bar = screen.getByRole("banner");
    const row = within(bar).getByRole("group", { name: "Top bar controls" });
    // The row order stays Plan Setup, Plan Results, Feedback, Settings.
    expect(within(row).getAllByRole("button")).toEqual([
      within(row).getByRole("button", { name: "Plan Setup" }),
      within(row).getByRole("button", { name: "Plan Results" }),
      within(row).getByRole("button", { name: "Send feedback" }),
      within(row).getByRole("button", { name: "Settings" }),
    ]);

    const setup = within(row).getByRole("button", { name: "Plan Setup" });
    expect(setup).toHaveAccessibleName("Plan Setup");
    expect(setup).toHaveAttribute("title", "Plan Setup: the race, course, boat, polar and start");
    expect(setup).toHaveAttribute("aria-haspopup", "dialog");
    expect(setup).toHaveAttribute("aria-expanded", "false");
    expect(setup).toHaveAttribute("data-testid", "open-planning");
    expect(within(setup).getByText("Plan Setup")).toBeInTheDocument();
    const setupIcon = setup.querySelector("svg");
    expect(setupIcon).not.toBeNull();
    expect(setupIcon).toHaveAttribute("aria-hidden", "true");
    expect(setupIcon).toHaveAttribute("focusable", "false");
    expect(setupIcon).toHaveAttribute("width", "18");

    const results = within(row).getByRole("button", { name: "Plan Results" });
    expect(results).toHaveAccessibleName("Plan Results");
    expect(results).toHaveAttribute("title", "Plan Results: the schedule and saved plans");
    expect(results).toHaveAttribute("aria-expanded", "false");
    expect(results).toHaveAttribute("aria-controls", "route-panels");
    expect(results).toHaveAttribute("data-testid", "toggle-drawer");
    const resultsIcon = results.querySelector("svg");
    expect(resultsIcon).not.toBeNull();
    expect(resultsIcon).toHaveAttribute("aria-hidden", "true");
    expect(resultsIcon).toHaveAttribute("focusable", "false");
    // The sailboat and the three rising bars: three solid bars beside the stroked boat.
    const bars = [...(resultsIcon?.querySelectorAll("rect") ?? [])];
    expect(bars).toHaveLength(3);
    const heights = bars.map((bar) => Number(bar.getAttribute("height")));
    expect(heights[0]).toBeLessThan(heights[1]);
    expect(heights[1]).toBeLessThan(heights[2]);
    expect(bars.every((bar) => bar.getAttribute("fill") === "currentColor")).toBe(true);
    // The sailboat's hull is stroked, not solid, and carries no wave.
    expect(resultsIcon?.querySelectorAll("path")).toHaveLength(1);
    expect(resultsIcon?.querySelector("path")).toHaveAttribute("fill", "none");

    const feedback = within(row).getByRole("button", { name: "Send feedback" });
    expect(feedback).toHaveAttribute("title", "Send feedback");
    expect(feedback).toHaveAccessibleName("Send feedback");
    expect(feedback.querySelector("svg")).toHaveAttribute("aria-hidden", "true");

    const settings = within(row).getByRole("button", { name: "Settings" });
    expect(settings).toHaveAttribute("title", "Settings: units, bearings and display choices");
    expect(settings.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    expect(settings).toHaveAccessibleName("Settings");

    // Both controls still do what they did: the dialog opens and the schedule toggles.
    fireEvent.click(setup);
    expect(screen.getByRole("dialog", { name: /plan setup/i })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /plan setup/i })).toBeNull();
    fireEvent.click(within(row).getByRole("button", { name: "Plan Results" }));
    expect(screen.getByTestId("drawer")).not.toHaveAttribute("inert");
    expect(within(row).getByRole("button", { name: "Plan Results" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("closes and reopens the panels drawer from the top bar", async () => {
    render(<App />);
    await openPlanning();

    const drawer = screen.getByTestId("drawer");
    expect(drawer).toHaveAttribute("inert");

    // Show panels opens the results and closes the planning modal: one surface over the chart.
    // The button names the state it is in, so the way back is visible (SCRUM-873).
    expect(screen.getByRole("button", { name: "Plan Results" })).toHaveAccessibleName("Plan Results");
    fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
    expect(drawer).not.toHaveAttribute("inert");
    expect(screen.getByRole("button", { name: "Plan Results" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    // The glyph carries the name; aria-expanded says the results are open (SCRUM-1035).
    expect(screen.getByTestId("toggle-drawer")).toHaveAccessibleName("Plan Results");
    // The drawer's × hides it and says the plan is kept rather than sounding destructive (SCRUM-873).
    expect(screen.getByTestId("close-drawer")).toHaveAttribute(
      "title",
      "Hides the results; the plan is kept",
    );
    expect(screen.getByTestId("close-drawer")).toHaveAccessibleName("Hide the results");
    expect(screen.queryByRole("dialog", { name: /plan setup/i })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
    expect(drawer).toHaveAttribute("inert");
    expect(screen.getByTestId("toggle-drawer")).toHaveAccessibleName("Plan Results");

    fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
    fireEvent.click(screen.getByTestId("close-drawer"));
    expect(drawer).toHaveAttribute("inert");
  });

  it("opens Plan Results at 39 rem and keeps a dragged width across a reload (SCRUM-1350, SCRUM-1456)", async () => {
    const original = window.innerWidth;
    Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: 1440 });
    try {
      const first = render(<App />);
      await screen.findByRole("group", { name: /map and weather model/i });
      fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
      const drawer = screen.getByTestId("drawer");
      expect(drawer).toHaveStyle({ width: "624px" });

      fireEvent.mouseDown(screen.getByTestId("panel-resize-handle"), { clientX: 816 });
      fireEvent.mouseMove(window, { clientX: 840 });
      fireEvent.mouseUp(window);

      expect(drawer).toHaveStyle({ width: "600px" });
      expect(window.localStorage.getItem("sailboat-race-routing.settings")).toContain(
        '"panelWidth":600',
      );

      first.unmount();
      render(<App />);
      await screen.findByRole("group", { name: /map and weather model/i });
      fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
      expect(screen.getByTestId("drawer")).toHaveStyle({ width: "600px" });
    } finally {
      Object.defineProperty(window, "innerWidth", {
        configurable: true,
        writable: true,
        value: original,
      });
    }
  });

  it("keeps at least 560 px of chart on narrow desktop windows and as the window narrows (SCRUM-1501)", async () => {
    const original = window.innerWidth;
    const setWidth = (value: number) =>
      Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value });
    try {
      setWidth(1024);
      const first = render(<App />);
      await screen.findByRole("group", { name: /map and weather model/i });
      fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
      expect(screen.getByTestId("drawer")).toHaveStyle({ width: "464px" });

      // The window narrowing caps the open panel so the chart keeps 560 px.
      setWidth(900);
      fireEvent(window, new Event("resize"));
      expect(screen.getByTestId("drawer")).toHaveStyle({ width: "340px" });

      // A remembered width is capped the same way when the window narrows back.
      first.unmount();
      window.localStorage.setItem(
        "sailboat-race-routing.settings",
        JSON.stringify({ panelWidth: 600 }),
      );
      setWidth(1440);
      render(<App />);
      await screen.findByRole("group", { name: /map and weather model/i });
      fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
      expect(screen.getByTestId("drawer")).toHaveStyle({ width: "600px" });
      setWidth(1024);
      fireEvent(window, new Event("resize"));
      expect(screen.getByTestId("drawer")).toHaveStyle({ width: "464px" });
    } finally {
      window.localStorage.clear();
      setWidth(original);
    }
  });

  it("closes Plan Results below 280 px and reopens from the edge handle (SCRUM-1350, SCRUM-1499)", async () => {
    const original = window.innerWidth;
    Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: 1440 });
    try {
      render(<App />);
      await screen.findByRole("group", { name: /map and weather model/i });
      fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
      const drawer = screen.getByTestId("drawer");

      // Drag from 624 px to 276 px: below the 280 px close line.
      fireEvent.mouseDown(screen.getByTestId("panel-resize-handle"), { clientX: 816 });
      fireEvent.mouseMove(window, { clientX: 1164 });
      fireEvent.mouseUp(window);

      expect(drawer).toHaveAttribute("inert");
      expect(screen.queryByTestId("panel-resize-handle")).toBeNull();
      const reopen = screen.getByTestId("panel-handle");
      expect(reopen).toHaveAccessibleName("Show Plan Results");
      fireEvent.click(reopen);
      expect(drawer).not.toHaveAttribute("inert");
      expect(screen.queryByTestId("panel-handle")).toBeNull();
      expect(drawer).toHaveStyle({ width: "624px" });
    } finally {
      Object.defineProperty(window, "innerWidth", {
        configurable: true,
        writable: true,
        value: original,
      });
    }
  });

  it("narrows Plan Results in steps at a wide window and closes it only below 280 px (SCRUM-1499)", async () => {
    const original = window.innerWidth;
    Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: 1952 });
    try {
      render(<App />);
      await screen.findByRole("group", { name: /map and weather model/i });
      fireEvent.click(screen.getByRole("button", { name: "Plan Results" }));
      const drawer = screen.getByTestId("drawer");
      // The opening width, 624 px, is below one third of 1952 px but stays open.
      expect(drawer).toHaveStyle({ width: "624px" });

      // ArrowRight narrows the panel in 16 px steps and keeps it open down to 280 px.
      const handle = screen.getByTestId("panel-resize-handle");
      fireEvent.keyDown(handle, { key: "ArrowRight" });
      expect(drawer).toHaveStyle({ width: "608px" });
      // The first narrower drag narrows the panel instead of closing it.
      fireEvent.mouseDown(handle, { clientX: 1952 - 608 });
      fireEvent.mouseMove(window, { clientX: 1952 - 400 });
      fireEvent.mouseUp(window);
      expect(drawer).toHaveStyle({ width: "400px" });
      expect(drawer).not.toHaveAttribute("inert");

      fireEvent.mouseDown(screen.getByTestId("panel-resize-handle"), { clientX: 1952 - 400 });
      fireEvent.mouseMove(window, { clientX: 1952 - 276 });
      fireEvent.mouseUp(window);
      expect(drawer).toHaveAttribute("inert");
      expect(screen.getByTestId("panel-handle")).toBeInTheDocument();
    } finally {
      Object.defineProperty(window, "innerWidth", {
        configurable: true,
        writable: true,
        value: original,
      });
    }
  });

  it("greets the crew with the chart, with neither surface open", async () => {
    render(<App />);
    await screen.findByRole("group", { name: /map and weather model/i });

    // The map, its wind and current controls, and nothing over them: no readout and no route check
    // before a course is set (SCRUM-906), not the conditions a chart centre used to invent.
    expect(screen.queryByTestId("chart-readout")).toBeNull();
    expect(screen.queryByTestId("route-check")).toBeNull();
    expect(screen.queryByRole("dialog", { name: /plan setup/i })).toBeNull();
    // Locate me sits in the top bar beside the place search (SCRUM-1480).
    expect(within(screen.getByRole("banner")).getByTestId("locate-crew")).toBeInTheDocument();
    expect(screen.getByTestId("drawer")).toHaveAttribute("inert");
    expect(screen.getByLabelText(/^model$/i)).toBeDisabled();
    expect(screen.getByTestId("open-planning")).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByTestId("toggle-drawer")).toHaveAttribute("aria-expanded", "false");
  });

  it("keeps the weather layer ticks chosen in Settings across a reload (SCRUM-1269)", async () => {
    const first = render(<App />);
    await screen.findByRole("group", { name: /map and weather model/i });

    fireEvent.click(screen.getByTestId("open-settings"));
    // Wind, Current and Waves replace the old picker and Weather glyphs tick, all on at first run.
    expect(screen.queryByTestId("weather-overlay")).toBeNull();
    expect(screen.queryByTestId("toggle-weather-glyphs")).toBeNull();
    const wind = screen.getByTestId("weather-wind") as HTMLInputElement;
    const current = screen.getByTestId("weather-current") as HTMLInputElement;
    const waves = screen.getByTestId("weather-waves") as HTMLInputElement;
    expect(wind.checked).toBe(true);
    expect(current.checked).toBe(true);
    expect(waves.checked).toBe(true);
    // The weather legend is in Settings only.
    expect(screen.getByTestId("weather-legend")).toBeInTheDocument();
    expect(screen.getByTestId("map-layers-note").textContent).toContain("own soundings");

    fireEvent.click(current);
    expect(current.checked).toBe(false);
    expect(window.localStorage.getItem("sailboat-race-routing.settings")).toContain(
      '"weatherLayers":{"wind":true,"current":false,"waves":true}',
    );

    first.unmount();
    render(<App />);
    fireEvent.click(screen.getByTestId("open-settings"));

    expect((screen.getByTestId("weather-current") as HTMLInputElement).checked).toBe(false);
    expect((screen.getByTestId("weather-wind") as HTMLInputElement).checked).toBe(true);
  });

  it("opens Plan Setup from the top bar, and Escape puts the focus back on it", async () => {
    render(<App />);
    await screen.findByRole("group", { name: /map and weather model/i });

    const button = screen.getByTestId("open-planning");
    button.focus();
    fireEvent.click(button);

    const dialog = screen.getByRole("dialog", { name: /plan setup/i });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(within(dialog).getByRole("region", { name: /run page/i })).toBeInTheDocument();
    expect(await within(dialog).findByTestId("section-race")).toHaveAttribute("data-open", "true");
    // With no race only Race shows; the course sections wait for the saved race (SCRUM-1364).
    expect(within(dialog).queryByLabelText(/upload GPX/i)).toBeNull();
    expect(within(dialog).queryByTestId("section-courses")).toBeNull();
    expect(
      within(dialog).queryByRole("button", { name: /start from this course/i }),
    ).toBeNull();

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /plan setup/i })).toBeNull();
    expect(button).toHaveFocus();
  });

  it("keeps the settings dialog on top of the planning modal", async () => {
    render(<App />);
    await openPlanning();

    fireEvent.click(screen.getByTestId("open-settings"));
    fireEvent.keyDown(document, { key: "Escape" });

    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
    // Escape answered the gear, not the planner underneath it.
    expect(screen.getByRole("dialog", { name: /plan setup/i })).toBeInTheDocument();
  });

  it("opens the settings gear over Plan Setup and returns to the boat form in the new units", async () => {
    mockApi((method, url, body) =>
      url === "/api/v1/events" ? { body: [RACE] } : ROUTES(method, url, body),
    );
    render(<App />);
    await openPlanning();
    fireEvent.click(await screen.findByTestId("open-boat"));
    fireEvent.click(screen.getByTestId("show-boat-form"));

    // The planner's backdrop covers the header, so the gear is pinned above it (SCRUM-1231): the
    // gear is outside the banner while the planner is open, so the backdrop cannot dismiss it.
    expect(within(screen.getByRole("banner")).queryByTestId("open-settings")).toBeNull();
    fireEvent.click(screen.getByTestId("open-settings"));
    expect(screen.getByRole("dialog", { name: /settings/i })).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: /plan setup/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("radio", { name: /^imperial/i }));
    fireEvent.click(screen.getByTestId("settings-done"));

    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
    expect(screen.getByRole("dialog", { name: /plan setup/i })).toBeInTheDocument();
    expect(screen.getByTestId("boat-adjustment")).toBeInTheDocument();

    // Closing the planner puts the gear back in the header row.
    fireEvent.click(screen.getByTestId("close-planning"));
    expect(within(screen.getByRole("banner")).getByTestId("open-settings")).toBeInTheDocument();
  });

  it("opens the feedback button over Plan Setup without closing the planner (SCRUM-1242)", async () => {
    render(<App />);
    await openPlanning();

    // The planner's backdrop covers the header, so the feedback button is pinned above it: it is
    // outside the banner while the planner is open, so the backdrop cannot dismiss the planner.
    expect(within(screen.getByRole("banner")).queryByTestId("feedback-link")).toBeNull();
    const pinned = screen.getByTestId("feedback-link");
    fireEvent.click(pinned);

    // The endpoint is unconfigured here, so the pane that says so is the feedback surface.
    const panel = screen.getByTestId("feedback-unavailable");
    expect(panel).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: /plan setup/i })).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("feedback-unavailable")).toBeNull();
    // Escape answered Feedback, not the planner underneath it, and focus returns to its pinned button.
    expect(screen.getByRole("dialog", { name: /plan setup/i })).toBeInTheDocument();
    expect(pinned).toHaveFocus();

    // Closing the planner puts the feedback button back in the header row.
    fireEvent.click(screen.getByTestId("close-planning"));
    expect(within(screen.getByRole("banner")).getByTestId("feedback-link")).toBeInTheDocument();
  });

  it("shows the not-supported notice on a phone instead of the planner", async () => {
    phoneViewport(true);
    render(<App />);

    expect(screen.getByRole("status")).toHaveTextContent(/does not support a phone/i);
    expect(screen.queryByRole("region", { name: /run page/i })).toBeNull();
    expect(screen.queryByRole("banner")).toBeNull();
  });

  it("keeps the planner on a tablet-sized viewport", async () => {
    phoneViewport(false);
    render(<App />);
    await openPlanning();

    expect(screen.getByRole("region", { name: /run page/i })).toBeInTheDocument();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("keeps the boat field text and planner state across the phone width (SCRUM-1302)", async () => {
    const viewport = phoneViewport(false);
    // The page needs one boat so the Boat area shows its one-field selector.
    mockApi(ROUTES);
    render(<App />);
    await openPlanning();
    fireEvent.click(await screen.findByTestId("open-boat"));

    // Type in the one-field boat selector without picking a row: the text is planner state.
    const field = (await screen.findByTestId("boat-selector")) as HTMLInputElement;
    fireEvent.focus(field);
    fireEvent.change(field, { target: { value: "ol" } });
    expect(field).toHaveValue("ol");

    // Narrow below the phone width: the notice shows and the planner is hidden, not unmounted.
    act(() => viewport.set(true));
    expect(screen.getByRole("status")).toHaveTextContent(/does not support a phone/i);
    expect(screen.queryByRole("region", { name: /run page/i })).toBeNull();
    expect(screen.queryByRole("dialog", { name: /plan setup/i })).toBeNull();

    // Widen again: Plan Setup is still open with the same typed text and the same boat state.
    act(() => viewport.set(false));
    expect(screen.queryByText(/does not support a phone/i)).toBeNull();
    expect(screen.getByRole("dialog", { name: /plan setup/i })).toBeInTheDocument();
    expect(screen.getByTestId("boat-selector")).toHaveValue("ol");
  });

  it("shows the forecast steps, and each one names the hour it reads (SCRUM-738)", async () => {
    render(<App />);
    await openPlanning();

    const steps = screen.getByRole("group", { name: /forecast steps/i });
    const buttons = within(steps).getAllByRole("button");
    expect(buttons.map((button) => button.textContent)).toEqual([
      "Now",
      "+2h",
      "+4h",
      "+6h",
      "+8h",
      "+10h",
    ]);
    expect(within(steps).getByRole("button", { name: "Now" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByTestId("shown-hour")).toHaveTextContent("Showing now");

    fireEvent.click(within(steps).getByRole("button", { name: "+2h" }));
    expect(within(steps).getByRole("button", { name: "+2h" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(steps).getByRole("button", { name: "Now" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    // The footer names the hour, not only the step: the readout and the bar show the same time.
    expect(screen.getByTestId("shown-hour")).toHaveTextContent("Showing +2h");
    expect(screen.getByTestId("shown-hour")).toHaveTextContent(/\d{2}:\d{2} local/);
    expect(screen.getByLabelText(/forecast time/i)).toBeInTheDocument();
  });

  it("closes the settings dialog from its Close button and the backdrop", async () => {
    render(<App />);
    await openPlanning();

    fireEvent.click(screen.getByTestId("open-settings"));
    const dialog = screen.getByRole("dialog", { name: /settings/i });
    fireEvent.click(within(dialog).getByRole("button", { name: /close/i }));
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();

    fireEvent.click(screen.getByTestId("open-settings"));
    fireEvent.click(screen.getByTestId("settings-backdrop"));
    expect(screen.queryByRole("dialog", { name: /settings/i })).toBeNull();
  });

  it("enables the top bar weather model selector and remembers the choice (SCRUM-1489)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        const body = url.startsWith("/api/v1/weather-model") || url.includes("/forecast-models")
          ? WEATHER_MODELS
          : url.startsWith("/api/v1/conditions")
            ? RECORDED_CONDITIONS
            : [];
        return { ok: true, status: 200, json: async () => body } as Response;
      }),
    );
    const first = render(<App />);
    const picker = (await screen.findByTestId("weather-model")) as HTMLSelectElement;
    expect(picker).toBeEnabled();
    // The list opens on the planner's first model (best match).
    await waitFor(() => expect(picker.value).toBe("hrrr"));
    expect(within(picker).getByRole("option", { name: "GFS (13 km)" })).toBeInTheDocument();
    expect(picker.textContent).toContain("HRRR (3 km)");

    fireEvent.change(picker, { target: { value: "gfs" } });
    expect(picker.value).toBe("gfs");
    expect(window.localStorage.getItem("sailboat-race-routing.settings")).toContain(
      '"weatherModel":"gfs"',
    );
    // The Settings source line names the chosen model.
    fireEvent.click(screen.getByTestId("open-settings"));
    expect(screen.getByTestId("weather-source").textContent).toContain("GFS (13 km)");
    fireEvent.click(screen.getByTestId("settings-close"));

    // A reload keeps the choice from the browser.
    first.unmount();
    render(<App />);
    const again = (await screen.findByTestId("weather-model")) as HTMLSelectElement;
    await waitFor(() => expect(again.value).toBe("gfs"));
  });
});
