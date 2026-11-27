import type { LucideIcon } from "lucide-react";

interface FeatureCardProps {
  title: string;
  eyebrow: string;
  body: string;
  tooltip: string;
  action: string;
  icon: LucideIcon;
  onClick: () => void;
}

export function FeatureCard({ title, eyebrow, body, tooltip, action, icon: Icon, onClick }: FeatureCardProps) {
  return (
    <button className="feature-card" onClick={onClick}>
      <span className="feature-tip">{tooltip}</span>
      <span className="feature-icon"><Icon size={20} /></span>
      <span className="feature-eyebrow">{eyebrow}</span>
      <strong>{title}</strong>
      <span>{body}</span>
      <em>{action}</em>
    </button>
  );
}
