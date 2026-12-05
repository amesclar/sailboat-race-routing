import { render, screen } from "@testing-library/react";

import App from "./App";

describe("App", () => {
  it("serves the planner shell with its map placeholder", () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: /sailboat race routing/i })).toBeInTheDocument();
    expect(screen.getByText(/map placeholder/i)).toBeInTheDocument();
    expect(screen.getByTestId("map-canvas")).toBeInTheDocument();
  });

  it("links to the API health endpoint", () => {
    render(<App />);

    expect(screen.getByRole("link", { name: /api health/i })).toHaveAttribute("href", "/health");
  });
});
