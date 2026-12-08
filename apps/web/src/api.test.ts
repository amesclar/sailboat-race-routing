import { afterEach, describe, expect, it, vi } from "vitest";

import { REQUEST_TIMEOUT_MS, request } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("a call that never answers (SCRUM-878)", () => {
  it("gives up at its deadline instead of leaving the page waiting for ever", async () => {
    vi.stubGlobal(
      "fetch",
      (_input: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () =>
            reject(new DOMException("The operation timed out.", "TimeoutError")),
          );
        }),
    );

    await expect(request("/api/v1/slow", undefined, 5)).rejects.toThrow(
      "The API did not answer in time. Try again.",
    );
  });

  it("passes any other failure through unchanged", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));

    await expect(request("/api/v1/gone")).rejects.toThrow("Failed to fetch");
  });

  it("waits a minute by default", () => {
    expect(REQUEST_TIMEOUT_MS).toBe(60_000);
  });
});
