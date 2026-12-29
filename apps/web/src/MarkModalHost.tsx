// The mark's modal as the chart mounts it: one mark's dialog, with the three edits it offers routed
// back to the page (SCRUM-992). It renders only while a mark is being edited.

import { MarkModal } from "./MarkModal";
import type { ValidationFinding } from "./validation";
import type { Waypoint } from "./waypoints";

export function MarkModalHost({
  index,
  frame,
  waypoint,
  finding = null,
  onSave,
  onMove,
  onDelete,
  onCancel,
}: {
  index: number;
  frame: string;
  waypoint: Waypoint;
  /** The last Route check finding on this mark, or null (SCRUM-1408). */
  finding?: ValidationFinding | null;
  onSave: (change: Partial<Waypoint>) => void;
  onMove: () => void;
  onDelete: () => void;
  onCancel: () => void;
}) {
  return (
    <MarkModal
      key={index}
      frame={frame}
      waypoint={waypoint}
      finding={finding}
      onSave={onSave}
      onMove={onMove}
      onDelete={onDelete}
      onCancel={onCancel}
    />
  );
}
