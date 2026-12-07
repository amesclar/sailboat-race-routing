import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";

/**
 * A filed report answers in one place (SCRUM-791). The pane swaps the copied form for the app's own
 * panel (SCRUM-777), so the copy's `Thanks: your report was filed.` line and its Done button never
 * paint beside the sender's fields and cannot be read as one more field. This drives the real send
 * against a mocked endpoint, because the swap only happens on the endpoint's answer.
 */
beforeEach(() => {
  window.localStorage.clear();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) !== "/api/feedback") {
        return { ok: true, status: 200, json: async () => [] } as Response;
      }
      if ((init?.method ?? "GET") === "GET") {
        return {
          ok: true,
          status: 200,
          json: async () => ({ enabled: true, missing: [] }),
        } as Response;
      }
      return {
        ok: true,
        status: 201,
        json: async () => ({ issue_key: "SCRUM-1", issue_url: "https://example.test/SCRUM-1" }),
      } as Response;
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("the filed feedback pane", () => {
  it("holds the app's acknowledgement alone, with no second thanks among the fields", async () => {
    render(<App />);
    fireEvent.click(screen.getByTestId("open-planning"));
    await screen.findByTestId("create-boat");

    fireEvent.click(await screen.findByRole("button", { name: /send feedback/i }));
    const dialog = screen.getByTestId("feedback-dialog");
    fireEvent.change(within(dialog).getByRole("textbox", { name: /subject/i }), {
      target: { value: "The chart does not draw" },
    });
    fireEvent.change(within(dialog).getByRole("textbox", { name: /what happened/i }), {
      target: { value: "Nothing renders after a reload." },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: /^send$/i }));

    const filed = await screen.findByTestId("feedback-filed");
    const pane = filed.parentElement as HTMLElement;
    // One panel and one acknowledgement: the copied form, its Send and Done buttons and its own
    // filed-status line are all gone, so nothing else in the pane says the report arrived.
    expect(pane.children).toHaveLength(1);
    expect(within(pane).queryByTestId("feedback-dialog")).toBeNull();
    expect(within(pane).queryByText(/thanks: your report was filed/i)).toBeNull();
    expect(within(pane).queryByRole("status")).toBeNull();
    expect(within(pane).queryByRole("button", { name: /^send$/i })).toBeNull();
    expect(within(pane).queryByRole("button", { name: /^done$/i })).toBeNull();
    expect(filed).toHaveTextContent(/your feedback has been logged/i);
  });
});
