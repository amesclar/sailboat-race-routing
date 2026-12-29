// The keys of the Plan Setup sections (SCRUM-1364), shared by the body and the pinned bar.

export type SectionKey = "race" | "courses" | "boat" | "start";
export type BoatFold = "boats" | "types" | "polars" | "links";

export type SectionOpen = Record<SectionKey, boolean>;
