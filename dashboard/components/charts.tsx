import { useId } from "react";

export type TrendSeries = {
  name: string;
  points: Array<{ x: number; y: number | null }>;
};

/** Hand-rolled SVG area/line chart — no external chart dependency. */
export function TrendChart({
  series,
  height = 220,
  formatX,
  formatY = (v) => v.toFixed(2),
}: {
  series: TrendSeries[];
  height?: number;
  formatX: (index: number) => string;
  formatY?: (value: number) => string;
}) {
  const gradientId = useId().replace(/:/g, "");
  const width = 720;
  const padX = 48;
  const padY = 18;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const allY = series.flatMap((s) => s.points.map((p) => p.y).filter((v): v is number => v != null));
  if (allY.length === 0) {
    return (
      <div style={{ height, display: "grid", placeItems: "center", color: "var(--text-faint)", fontSize: 13 }}>
        No data points
      </div>
    );
  }

  const minY = Math.min(...allY);
  const maxY = Math.max(...allY);
  const spanY = maxY - minY || 1;
  const minX = Math.min(...series.flatMap((s) => s.points.map((p) => p.x)));
  const maxX = Math.max(...series.flatMap((s) => s.points.map((p) => p.x)));
  const spanX = maxX - minX || 1;

  const toX = (x: number) => padX + ((x - minX) / spanX) * innerW;
  const toY = (y: number) => padY + innerH - ((y - minY) / spanY) * innerH;

  const ticks = 4;
  const yTicks = Array.from({ length: ticks + 1 }, (_, i) => minY + (spanY * i) / ticks);

  const colors = ["#6366f1", "#22d3ee", "#34d399", "#fbbf24", "#fb7185", "#a78bfa"];

  return (
    <div style={{ width: "100%", overflowX: "auto" }}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        height={height}
        role="img"
        aria-label="Metric trend chart"
        preserveAspectRatio="none"
        style={{ display: "block", minWidth: 480 }}
      >
        <defs>
          {series.map((s, i) => (
            <linearGradient key={i} id={`${gradientId}-${i}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colors[i % colors.length]} stopOpacity="0.28" />
              <stop offset="100%" stopColor={colors[i % colors.length]} stopOpacity="0" />
            </linearGradient>
          ))}
        </defs>

        {yTicks.map((tick, i) => (
          <g key={i}>
            <line
              x1={padX}
              x2={width - padX}
              y1={toY(tick)}
              y2={toY(tick)}
              stroke="rgba(148,163,184,0.12)"
              strokeDasharray="3 5"
            />
            <text x={padX - 8} y={toY(tick) + 4} textAnchor="end" fontSize="10" fill="var(--text-faint)" fontFamily="var(--mono)">
              {formatY(tick)}
            </text>
          </g>
        ))}

        {series.map((s, i) => {
          const color = colors[i % colors.length];
          const valid = s.points.filter((p): p is { x: number; y: number } => p.y != null);
          if (valid.length === 0) return null;
          const line = valid.map((p, j) => `${j === 0 ? "M" : "L"}${toX(p.x).toFixed(1)},${toY(p.y).toFixed(1)}`).join(" ");
          const area = `${line} L${toX(valid[valid.length - 1].x).toFixed(1)},${(padY + innerH).toFixed(1)} L${toX(valid[0].x).toFixed(1)},${(padY + innerH).toFixed(1)} Z`;
          return (
            <g key={s.name}>
              <path d={area} fill={`url(#${gradientId}-${i})`} />
              <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
              {valid.map((p, j) => (
                <circle key={j} cx={toX(p.x)} cy={toY(p.y)} r="3" fill={color} stroke="#0a101d" strokeWidth="1.5" />
              ))}
            </g>
          );
        })}

        {series.length === 1 &&
          series[0].points
            .filter((p) => p.y != null)
            .filter((_, i, arr) => i % Math.ceil(arr.length / 6) === 0 || i === arr.length - 1)
            .map((p, i) => (
              <text
                key={i}
                x={toX(p.x)}
                y={height - 4}
                textAnchor="middle"
                fontSize="10"
                fill="var(--text-faint)"
                fontFamily="var(--mono)"
              >
                {formatX(p.x)}
              </text>
            ))}
      </svg>

      {series.length > 1 && (
        <div style={{ display: "flex", gap: 14, flexWrap: "wrap", padding: "6px 4px 0" }}>
          {series.map((s, i) => (
            <div key={s.name} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, color: "var(--text-dim)" }}>
              <span style={{ width: 10, height: 3, borderRadius: 2, background: colors[i % colors.length], display: "inline-block" }} />
              {s.name}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/** Horizontal bar for a single metric value (0..1 scale or absolute). */
export function MetricBar({
  name,
  value,
  max = 1,
  tone,
}: {
  name: string;
  value: number;
  max?: number;
  tone?: "auto" | "good" | "warn" | "bad";
}) {
  const ratio = max > 0 ? Math.min(Math.max(value / max, 0), 1) : 0;
  const resolvedTone =
    tone === "auto" || tone == null
      ? ratio >= 0.8
        ? "good"
        : ratio >= 0.5
          ? "warn"
          : "bad"
      : tone;
  return (
    <div className="metric-item">
      <div className="metric-name" title={name}>
        {name}
      </div>
      <div className="metric-track">
        <div className={`metric-fill ${resolvedTone}`} style={{ width: `${ratio * 100}%` }} />
      </div>
      <div className="metric-value">{Number.isInteger(value) ? value.toString() : value.toFixed(3)}</div>
    </div>
  );
}

/** Tiny inline sparkline for KPI cards. */
export function Sparkline({ values, width = 120, height = 34 }: { values: number[]; width?: number; height?: number }) {
  if (values.length < 2) return <div style={{ width, height }} />;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * width},${height - 3 - ((v - min) / span) * (height - 6)}`)
    .join(" ");
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden>
      <polyline points={pts} fill="none" stroke="#22d3ee" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" opacity="0.9" />
    </svg>
  );
}
