import { ArrowRight, BarChart3, CheckCircle2, LockKeyhole, TrendingDown, TrendingUp } from "lucide-react";
import { navigate } from "../../router";
import type { PlacementReadiness } from "../../types";

export function ReadinessSnapshot({ readiness, compact = false }: { readiness: PlacementReadiness; compact?: boolean }) {
  const score = readiness.overall_score;
  const confidence = readiness.confidence === "not_enough_evidence"
    ? "Not enough evidence"
    : `${readiness.confidence[0].toUpperCase()}${readiness.confidence.slice(1)} confidence`;

  return (
    <section className={`readiness-card ${compact ? "compact" : ""}`} aria-labelledby="readiness-title">
      <div className="readiness-score-column">
        <span className="readiness-kicker"><BarChart3 size={15} /> Placement readiness</span>
        {score === null ? (
          <div className="readiness-locked-score">
            <LockKeyhole size={28} />
            <strong>Not enough evidence yet</strong>
            <span>{readiness.evidence.total} verified evidence item{readiness.evidence.total === 1 ? "" : "s"}</span>
          </div>
        ) : (
          <div className="readiness-score" role="img" aria-label={`Placement readiness ${Math.round(score)} out of 100`}>
            <strong>{Math.round(score)}</strong><span>/ 100</span>
          </div>
        )}
        <div className="readiness-meta">
          <span>{confidence}</span>
          <span>{formatDate(readiness.generated_at)}</span>
          {readiness.trend.delta !== null && (
            <span className={readiness.trend.direction === "down" ? "trend-down" : "trend-up"}>
              {readiness.trend.direction === "down" ? <TrendingDown size={14} /> : <TrendingUp size={14} />}
              {Math.abs(readiness.trend.delta)} points
            </span>
          )}
        </div>
        {readiness.confidence_progress !== undefined && <div className="confidence-progress"><span>Evidence confidence</span><div role="progressbar" aria-label="Evidence confidence progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={readiness.confidence_progress}><i style={{ width: `${readiness.confidence_progress}%` }} /></div><strong>{readiness.confidence_progress}%</strong></div>}
      </div>

      <div className="readiness-dimensions" id="readiness-title">
        {readiness.dimensions.map((dimension) => (
          <div className="dimension-row" key={dimension.key} title={dimension.explanation}>
            <div>
              <span>{dimension.label}</span>
              <strong>{dimension.score === null ? "Needs evidence" : Math.round(dimension.score)}</strong>
            </div>
            <div
              className={`dimension-track ${dimension.score === null ? "missing" : ""}`}
              role="progressbar"
              aria-label={dimension.label}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={dimension.score === null ? undefined : Math.round(dimension.score)}
              aria-valuetext={dimension.score === null ? "Not enough evidence" : `${Math.round(dimension.score)} out of 100`}
            >
              <i style={{ width: `${dimension.score || 0}%` }} />
            </div>
          </div>
        ))}
      </div>

      <div className="readiness-next-step">
        <span><CheckCircle2 size={16} /> Recommended next step</span>
        <strong>{readiness.recommendation.title}</strong>
        <p>{readiness.recommendation.action}</p>
        <button className="ghost-button" onClick={() => routeForRecommendation(readiness)}>
          Take action <ArrowRight size={15} />
        </button>
      </div>
    </section>
  );
}
function routeForRecommendation(readiness: PlacementReadiness) {
  if (readiness.recommendation.dimension === "dsa") navigate("career", { view: "leetcode" });
  else if (readiness.recommendation.dimension === "portfolio") navigate("career", { view: "github" });
  else if (readiness.recommendation.route) navigate(readiness.recommendation.route);
  else if (readiness.recommendation.dimension === "resume") navigate("resume");
  else navigate("career");
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Updated recently" : `Updated ${date.toLocaleDateString(undefined, { day: "numeric", month: "short" })}`;
}
