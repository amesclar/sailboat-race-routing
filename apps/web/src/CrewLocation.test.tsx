import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { CrewLocation } from "./CrewLocation";
import { LOCATE_DISMISSED_KEY } from "./geolocation";

function browser(behaviour: "fix" | "denied") {
  const getCurrentPosition = vi.fn(
    (success: PositionCallback, failure: PositionErrorCallback | null | undefined) => {
      if (behaviour === "fix") {
        success({ coords: { latitude: 48.1, longitude: -122.7 } } as GeolocationPosition);
        return;
      }
      failure?.({ code: 1, message: "denied" } as GeolocationPositionError);
    },
  );
  vi.stubGlobal("navigator", {
    ...navigator,
    geolocation: { getCurrentPosition } as unknown as Geolocation,
  });
  return getCurrentPosition;
}

describe("the crew's position on the chart", () => {
  it("flies to the fix on a page that opened without a course", async () => {
    browser("fix");
    const onLocate = vi.fn();
    render(<CrewLocation askOnLoad onLocate={onLocate} />);
    await waitFor(() => expect(onLocate).toHaveBeenCalledWith({ latitude: 48.1, longitude: -122.7 }));
    expect(screen.queryByTestId("location-notice")).toBeNull();
  });

  it("says why the position was not used, and the dismissal sticks", async () => {
    browser("denied");
    render(<CrewLocation askOnLoad onLocate={() => {}} />);
    const notice = await screen.findByTestId("location-notice");
    expect(notice.textContent).toContain("not allowed to share it");
    expect(notice.textContent).toContain("Puget Sound");
    fireEvent.click(screen.getByTestId("dismiss-location-notice"));
    expect(screen.queryByTestId("location-notice")).toBeNull();
    expect(window.localStorage.getItem(LOCATE_DISMISSED_KEY)).toBe("1");
  });

  it("does not ask by itself after a dismissal", async () => {
    const getCurrentPosition = browser("fix");
    window.localStorage.setItem(LOCATE_DISMISSED_KEY, "1");
    render(<CrewLocation askOnLoad onLocate={() => {}} />);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(getCurrentPosition).not.toHaveBeenCalled();
  });

  it("asks only from the button when the page has a course", async () => {
    const getCurrentPosition = browser("fix");
    const onLocate = vi.fn();
    render(<CrewLocation askOnLoad={false} onLocate={onLocate} />);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(getCurrentPosition).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId("locate-crew"));
    await waitFor(() => expect(onLocate).toHaveBeenCalled());
  });
});
