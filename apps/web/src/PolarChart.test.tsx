import { render, screen } from "@testing-library/react";

import { PolarChart } from "./PolarChart";

const POINTS = [
  { twa_deg: 60, tws_knots: 10, speed_knots: 5 },
  { twa_deg: 90, tws_knots: 10, speed_knots: 6 },
  { twa_deg: 60, tws_knots: 16, speed_knots: 7 },
  { twa_deg: 90, tws_knots: 16, speed_knots: 8 },
];

describe("PolarChart", () => {
  it("draws one curve per true wind speed, labelled at its end", () => {
    render(<PolarChart points={POINTS} />);

    expect(screen.getAllByTestId(/^polar-curve-/)).toHaveLength(2);
    expect(screen.getByTestId("polar-curve-10")).toBeInTheDocument();
    expect(screen.getByTestId("polar-curve-16")).toBeInTheDocument();
    expect(screen.getByTestId("polar-tws-10")).toHaveTextContent("10 kn");
    expect(screen.getByTestId("polar-tws-16")).toHaveTextContent("16 kn");
  });

  it("labels both axes in the units the table uses", () => {
    render(<PolarChart points={POINTS} />);

    expect(screen.getByText(/true wind angle/i)).toBeInTheDocument();
    expect(screen.getByText(/boatspeed, kn/i)).toBeInTheDocument();
    expect(screen.getByText("90°")).toBeInTheDocument();
  });

  it("marks the queried point when it is given one", () => {
    render(<PolarChart points={POINTS} selected={{ twa: 90, tws: 16, speed: 8 }} />);

    expect(screen.getByTestId("polar-selected")).toBeInTheDocument();
  });

  it("marks the queried angle before the API has answered", () => {
    render(<PolarChart points={POINTS} selected={{ twa: 120, tws: 10 }} />);

    expect(screen.getByTestId("polar-selected")).toBeInTheDocument();
    expect(screen.getByTestId("polar-selected").querySelector("circle")).toBeNull();
  });

  it("draws the axes for a set with no points rather than failing", () => {
    render(<PolarChart points={[]} />);

    expect(screen.queryAllByTestId(/^polar-curve-/)).toHaveLength(0);
    expect(screen.getByTestId("polar-chart")).toBeInTheDocument();
  });
});
