import "@testing-library/jest-dom/vitest";

// jsdom has no blob URLs and no WebGL. MapLibre touches the first at import time and the
// second when a map mounts; the page tests assert the shell, so the shim keeps the module
// loadable and the map component skips mounting under `MODE === "test"`.
if (typeof URL.createObjectURL !== "function") {
  Object.defineProperty(URL, "createObjectURL", {
    value: () => "blob:maplibre-worker",
    configurable: true,
  });
  Object.defineProperty(URL, "revokeObjectURL", {
    value: () => undefined,
    configurable: true,
  });
}
