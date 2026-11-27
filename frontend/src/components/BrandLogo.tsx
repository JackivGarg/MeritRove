import "./BrandLogo.css";

export function BrandLogo() {
  return (
    <span className="meritrove-logo" aria-label="MERITrove. Learn. Build. Show.">
      <span className="meritrove-logo-wordmark" aria-hidden="true">
        MERIT<span className="meritrove-logo-accent">rove</span>
      </span>
      <small className="meritrove-logo-tagline" aria-hidden="true">Learn. Build. Show.</small>
    </span>
  );
}
