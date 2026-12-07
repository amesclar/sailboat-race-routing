import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { WeatherLegend } from "./WeatherLegend";

describe("WeatherLegend", () => {
  it("names knots, the wind scale's ticks and every current tier", () => {
    render(<WeatherLegend source="NOAA HRRR; current from PUG1703" />);

    expect(screen.getByTestId("weather-legend")).toHaveTextContent("Wind barbs, knots");
    expect(screen.getByText("0")).toBeInTheDocument();
    expect(screen.getByText("50")).toBeInTheDocument();
    expect(screen.getByText("Light 0–0.5")).toBeInTheDocument();
    expect(screen.getByText("Extreme 3+")).toBeInTheDocument();
  });

  it("says where the readings came from", () => {
    render(<WeatherLegend source="NOAA HRRR; current from PUG1703" />);

    expect(screen.getByTestId("weather-legend")).toHaveTextContent(
      "Wind and current: NOAA HRRR; current from PUG1703.",
    );
  });
});
