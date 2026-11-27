import type { ReadinessHistoryPoint } from "../../types";

const WIDTH = 640;
const HEIGHT = 190;
const PADDING = { top: 28, right: 24, bottom: 38, left: 42 };

export function buildReadinessHistoryModel(history: ReadinessHistoryPoint[]) {
  const points = history.filter((item) => item.overall_score !== null);
  const innerWidth = WIDTH - PADDING.left - PADDING.right;
  const innerHeight = HEIGHT - PADDING.top - PADDING.bottom;
  const x = (index: number) => PADDING.left + (points.length === 1 ? innerWidth / 2 : index * innerWidth / Math.max(points.length - 1, 1));
  const y = (score: number) => PADDING.top + ((100 - score) / 100) * innerHeight;
  const line = points.map((point, index) => `${x(index)},${y(point.overall_score as number)}`).join(" ");
  const first = points.length ? points[0].overall_score as number : null;
  const last = points.length ? points[points.length - 1].overall_score as number : null;
  const change = first !== null && last !== null ? Math.round((last - first) * 10) / 10 : null;
  return { points, x, y, line, first, last, change };
}

export function ReadinessHistoryChart({ history }: { history: ReadinessHistoryPoint[] }) {
  const model = buildReadinessHistoryModel(history);
  const { points, x, y, line } = model;
  if (!points.length) {
    return <div className="chart-empty">Your readiness trend will appear after enough verified evidence supports an overall score.</div>;
  }
  const first = model.first as number;
  const last = model.last as number;
  const change = model.change as number;

  return (
    <figure className="readiness-history-chart" aria-labelledby="readiness-history-title readiness-history-summary">
      <figcaption>
        <div><p className="eyebrow">Evidence trend</p><h2 id="readiness-history-title">Readiness over time</h2></div>
        <strong className={change < 0 ? "trend-down" : "trend-up"}>{change > 0 ? "+" : ""}{change} points</strong>
      </figcaption>
      <p id="readiness-history-summary" className="chart-summary">
        {points.length === 1
          ? `One measured snapshot at ${Math.round(last)} out of 100.`
          : `${points.length} measured snapshots, moving from ${Math.round(first)} to ${Math.round(last)} out of 100.`}
      </p>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`Readiness trend from ${Math.round(first)} to ${Math.round(last)} out of 100`}>
        {[0, 50, 100].map((tick) => (
          <g key={tick}>
            <line x1={PADDING.left} x2={WIDTH - PADDING.right} y1={y(tick)} y2={y(tick)} className="chart-gridline" />
            <text x={PADDING.left - 10} y={y(tick) + 4} textAnchor="end" className="chart-axis-label">{tick}</text>
          </g>
        ))}
        {points.length > 1 && <polyline points={line} className="chart-line" />}
        {points.map((point, index) => (
          <g key={point.snapshot_id}>
            <circle cx={x(index)} cy={y(point.overall_score as number)} r="5" className="chart-point" />
            <text x={x(index)} y={y(point.overall_score as number) - 11} textAnchor="middle" className="chart-value">{Math.round(point.overall_score as number)}</text>
            <text x={x(index)} y={HEIGHT - 14} textAnchor="middle" className="chart-date">{shortDate(point.generated_at)}</text>
          </g>
        ))}
      </svg>
      <table className="sr-only">
        <caption>Placement readiness score history</caption>
        <thead><tr><th>Date</th><th>Score</th><th>Evidence items</th><th>Confidence</th></tr></thead>
        <tbody>{points.map((point) => <tr key={point.snapshot_id}><td>{longDate(point.generated_at)}</td><td>{point.overall_score}</td><td>{point.evidence_count}</td><td>{point.confidence.replaceAll("_", " ")}</td></tr>)}</tbody>
      </table>
    </figure>
  );
}

function shortDate(value: string) {
  return new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

function longDate(value: string) {
  return new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
}
