interface BarItem {
  label: string;
  value: number;
}

interface BarListProps {
  items: BarItem[];
  format?: (n: number) => string;
}

// A horizontal bar for each item, scaled to the largest value.
export function BarList({ items, format }: BarListProps) {
  if (!items.length) return <p className="empty">No data yet.</p>;
  const max = Math.max(1, ...items.map((i) => i.value));
  return (
    <ul className="barlist">
      {items.map((i) => (
        <li key={i.label}>
          <span className="bl-label">{i.label}</span>
          <span className="bl-track">
            <span className="bl-fill" style={{ width: `${(i.value / max) * 100}%` }} />
          </span>
          <span className="bl-value">{format ? format(i.value) : i.value}</span>
        </li>
      ))}
    </ul>
  );
}

interface Series {
  name: string;
  values: number[];
  cls: string;
}

interface LineChartProps {
  labels: string[];
  series: Series[];
}

// A small line chart drawn with SVG (no charting library needed).
export function LineChart({ labels, series }: LineChartProps) {
  const W = 560;
  const H = 150;
  const P = 24;
  const max = Math.max(1, ...series.flatMap((s) => s.values));
  const x = (i: number) => P + (labels.length <= 1 ? 0 : (i * (W - 2 * P)) / (labels.length - 1));
  const y = (v: number) => H - P - (v / max) * (H - 2 * P);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="linechart" role="img" aria-label="Questions per day">
      <line x1={P} y1={H - P} x2={W - P} y2={H - P} className="axis" />
      <text x={P} y={12} className="tick">{max}</text>
      {series.map((s) => (
        <g key={s.name}>
          <polyline className={`line ${s.cls}`} fill="none" points={s.values.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
          {s.values.map((v, i) => (
            <circle key={i} cx={x(i)} cy={y(v)} r={2.5} className={`dot-${s.cls}`} />
          ))}
        </g>
      ))}
      <text x={P} y={H - 6} className="tick">{labels[0]}</text>
      <text x={W - P} y={H - 6} className="tick" textAnchor="end">{labels[labels.length - 1]}</text>
    </svg>
  );
}
