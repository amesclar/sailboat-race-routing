// The polar curve, drawn by hand: one line per true wind speed, boatspeed up the y axis and true
// wind angle along the x axis. No chart library — the plot is a few polylines and the labels are
// the part that matters, because a predicted speed is only as good as the table it came from.
//
// The SVG marks are styled with utilities: `stroke-*`/`fill-*` carry the token colours, and the
// widths and the dash pattern are arbitrary properties (`[stroke-width:2]`, `[stroke-dasharray:4_4]`)
// because a utility silently dropped from the build would change the drawing without an error.

import { type Units, formatSpeedCompact, speedLabel, speedValue } from "./units";

export type PolarPoint = {
  twa_deg: number;
  tws_knots: number;
  speed_knots: number;
};

export type PolarSelection = {
  twa: number;
  tws: number;
  /** The interpolated speed at this point, when the API has answered for it. */
  speed?: number;
};

const WIDTH = 640;
const HEIGHT = 360;
const PAD = { top: 16, right: 56, bottom: 44, left: 52 };

const ANGLES = [0, 30, 60, 90, 120, 150, 180];

const GRID = "stroke-hairline [stroke-width:1]";
const TICK = "fill-muted text-[11px]";

/** Group the points into one ascending curve per true wind speed. */
function curves(points: PolarPoint[]): { tws: number; points: PolarPoint[] }[] {
  const byTws = new Map<number, PolarPoint[]>();
  for (const point of points) {
    const curve = byTws.get(point.tws_knots) ?? [];
    curve.push(point);
    byTws.set(point.tws_knots, curve);
  }
  return [...byTws.entries()]
    .sort(([a], [b]) => a - b)
    .map(([tws, curve]) => ({ tws, points: [...curve].sort((a, b) => a.twa_deg - b.twa_deg) }));
}

function roundUpToTwo(value: number): number {
  return Math.max(2, Math.ceil(value / 2) * 2);
}

export function PolarChart({
  points,
  selected,
  units,
}: {
  points: PolarPoint[];
  selected?: PolarSelection;
  /** The unit the y axis is read in (SCRUM-708): the ticks and the curves take the same one. */
  units: Units;
}) {
  const lines = curves(points);
  const inUnit = (knots: number) => speedValue(knots, units.speed);
  const top = roundUpToTwo(Math.max(0, ...points.map((point) => inUnit(point.speed_knots))));

  const x = (twa: number) =>
    PAD.left + (Math.min(180, Math.max(0, twa)) / 180) * (WIDTH - PAD.left - PAD.right);
  const y = (speed: number) =>
    HEIGHT - PAD.bottom - (Math.max(0, speed) / top) * (HEIGHT - PAD.top - PAD.bottom);

  const speedTicks = Array.from({ length: top / 2 + 1 }, (_, index) => index * 2);

  return (
    <svg
      className="h-auto w-full rounded-lg bg-chart"
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      role="img"
      aria-label="Boat speed by true wind angle and true wind speed"
      data-testid="polar-chart"
    >
      {speedTicks.map((speed) => (
        <g key={`speed-${speed}`}>
          <line
            x1={PAD.left}
            x2={WIDTH - PAD.right}
            y1={y(speed)}
            y2={y(speed)}
            className={GRID}
          />
          <text x={PAD.left - 8} y={y(speed) + 4} textAnchor="end" className={TICK}>
            {speed}
          </text>
        </g>
      ))}

      {ANGLES.map((angle) => (
        <g key={`angle-${angle}`}>
          <line
            x1={x(angle)}
            x2={x(angle)}
            y1={PAD.top}
            y2={HEIGHT - PAD.bottom}
            className={GRID}
          />
          <text x={x(angle)} y={HEIGHT - PAD.bottom + 16} textAnchor="middle" className={TICK}>
            {angle}°
          </text>
        </g>
      ))}

      <text
        x={(WIDTH + PAD.left - PAD.right) / 2}
        y={HEIGHT - 6}
        textAnchor="middle"
        className={TICK}
      >
        true wind angle
      </text>
      <text
        x={12}
        y={PAD.top + 4}
        textAnchor="start"
        className={TICK}
        transform={`rotate(-90 12 ${PAD.top + 4})`}
      >
        boatspeed, {speedLabel(units.speed)}
      </text>

      {lines.map(({ tws, points: curve }) => {
        const path = curve.map((point) => `${x(point.twa_deg)},${y(inUnit(point.speed_knots))}`).join(" ");
        const last = curve[curve.length - 1];
        return (
          <g key={`curve-${tws}`}>
            <polyline
              className="fill-none stroke-accent [stroke-linejoin:round] [stroke-width:2]"
              points={path}
              data-testid={`polar-curve-${tws}`}
            />
            {last ? (
              <text
                x={x(last.twa_deg) + 6}
                y={y(inUnit(last.speed_knots)) + 4}
                className="fill-accent text-[10px]"
                data-testid={`polar-tws-${tws}`}
              >
                {formatSpeedCompact(tws, units.speed)}
              </text>
            ) : null}
          </g>
        );
      })}

      {selected ? (
        <g data-testid="polar-selected">
          <line
            x1={x(selected.twa)}
            x2={x(selected.twa)}
            y1={PAD.top}
            y2={HEIGHT - PAD.bottom}
            className="stroke-ink [stroke-dasharray:4_4] [stroke-width:1]"
          />
          {typeof selected.speed === "number" ? (
            <circle
              cx={x(selected.twa)}
              cy={y(inUnit(selected.speed))}
              r={4}
              className="fill-ink"
            />
          ) : null}
        </g>
      ) : null}
    </svg>
  );
}
