declare const __APP_VERSION__: string;

/** The stamp Vite baked in: `<VERSION>-<short sha>`, plus `-dirty` for an edited tree. */
export const APP_VERSION: string =
  typeof __APP_VERSION__ === "string" ? __APP_VERSION__ : "0.0.0-unknown";
