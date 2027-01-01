import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FeedbackFiled, FeedbackLayer, FeedbackUnavailable } from "./FeedbackPanes";

const layer = {
  build: "0.2.3-abc1234",
  stampClass: "",
  copied: "idle" as const,
  onCopy: () => undefined,
  onClose: () => undefined,
  onFiled: () => undefined,
};

describe("FeedbackPanes", () => {
  it("says a build cannot file, and closes from its button", () => {
    const onClose = vi.fn();
    render(<FeedbackUnavailable onClose={onClose} />);

    expect(screen.getByRole("dialog", { name: "Feedback" })).toBeTruthy();
    expect(
      screen.getByText("This build cannot file a report: the feedback endpoint is not configured here."),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closes the acknowledgement on Escape", () => {
    const onClose = vi.fn();
    render(<FeedbackFiled onClose={onClose} />);

    expect(screen.getByRole("dialog", { name: "Thank you" })).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("draws nothing while it is closed", () => {
    const { container } = render(
      <FeedbackLayer open={false} filed={false} enabled={false} {...layer} />,
    );

    expect(container.firstChild).toBeNull();
  });

  it("leaves the acknowledgement to stand alone, without the copy block", () => {
    render(<FeedbackLayer open filed enabled {...layer} />);

    expect(screen.getByTestId("feedback-filed")).toBeTruthy();
    expect(screen.queryByText("Copy for chat or a ticket:")).toBeNull();
  });

  it("offers Copy version with no second version label, and calls the shell's copy (SCRUM-1091)", () => {
    const onCopy = vi.fn();
    render(<FeedbackLayer open filed={false} enabled {...layer} onCopy={onCopy} />);

    const button = screen.getByRole("button", { name: "Copy version" });
    expect(button.textContent).toBe("Copy version");
    expect(button.textContent).not.toContain("0.2.3-abc1234");
    fireEvent.click(button);
    expect(onCopy).toHaveBeenCalledTimes(1);
  });

  it("styles the dialog's alert lines with the app alert tokens (SCRUM-1297)", () => {
    const { container } = render(<FeedbackLayer open filed={false} enabled {...layer} />);

    const pane = container.firstElementChild as HTMLElement;
    expect(pane.className).toContain("[&_[role=alert]]:border-alert-edge");
    expect(pane.className).toContain("[&_[role=alert]]:bg-alert-bg");
    expect(pane.className).toContain("[&_[role=alert]]:text-alert-ink");

    const dialog = screen.getByTestId("feedback-dialog");
    const input = screen.getByLabelText("Screenshots or logs");
    fireEvent.change(input, {
      target: { files: [new File(["<svg/>"], "run.svg", { type: "image/svg+xml" })] },
    });
    const alert = screen.getByRole("alert");
    expect(dialog.contains(alert)).toBe(true);
    expect(alert.textContent).toBe("run.svg: SVG files are not supported. See supported file types above.");
  });

  it("puts the paste hint in the comment box label and removes the separate line (SCRUM-1298)", () => {
    render(<FeedbackLayer open filed={false} enabled {...layer} />);

    expect(screen.getByLabelText("What happened? You can paste a screenshot here").tagName).toBe("TEXTAREA");
    expect(screen.queryByText("You can also paste a screenshot.")).toBeNull();
  });

  it("carries the plan inputs in the report extra fields when a plan is on screen (SCRUM-1516)", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === "/api/feedback" && (init?.method ?? "GET") === "POST") {
        return {
          ok: true,
          status: 201,
          json: async () => ({ issue_key: "SCRUM-1", issue_url: "https://example.test/SCRUM-1" }),
        } as Response;
      }
      return { ok: true, status: 200, json: async () => ({ enabled: true, missing: [] }) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);
    try {
      render(
        <FeedbackLayer
          open
          filed={false}
          enabled
          {...layer}
          planInputs={"This plan was made with\nBoat: J/120 - Generic\n  hull J/120"}
        />,
      );
      fireEvent.change(screen.getByRole("textbox", { name: /subject/i }), {
        target: { value: "The plan is wrong" },
      });
      fireEvent.change(screen.getByRole("textbox", { name: /what happened/i }), {
        target: { value: "A comment." },
      });
      fireEvent.click(screen.getByRole("button", { name: /^send$/i }));

      await waitFor(() =>
        expect(
          fetchMock.mock.calls.some(
            ([input, init]) =>
              String(input) === "/api/feedback" && (init as RequestInit | undefined)?.method === "POST",
          ),
        ).toBe(true),
      );
      const sent = fetchMock.mock.calls.find(
        ([input, init]) =>
          String(input) === "/api/feedback" && (init as RequestInit | undefined)?.method === "POST",
      );
      const body = JSON.parse(String((sent?.[1] as RequestInit | undefined)?.body)) as {
        extra: string;
        comments: string;
      };
      expect(JSON.parse(body.extra).plan_inputs).toBe(
        "This plan was made with\nBoat: J/120 - Generic\n  hull J/120",
      );
      expect(body.comments).toBe("A comment.");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("shows the shared confirmation, word for word, after a copy (SCRUM-1091)", () => {
    const { rerender } = render(
      <FeedbackLayer open filed={false} enabled {...layer} copied="done" />,
    );

    const button = screen.getByTestId("app-version");
    expect(button).toHaveTextContent("version info copied to clipboard");
    expect(screen.getByTestId("version-copy-status")).toHaveTextContent(
      "version info copied to clipboard",
    );

    rerender(<FeedbackLayer open filed={false} enabled {...layer} copied="failed" />);
    expect(screen.getByTestId("app-version")).toHaveTextContent(
      "nothing was copied: the clipboard is blocked",
    );
  });
});
