import type { ReactNode } from "react";

interface AdminDashboardSectionProps {
  id: string;
  title: string;
  purpose: string;
  method: string;
  status: string;
  children: ReactNode;
}

export function AdminDashboardSection({ id, title, purpose, method, status, children }: AdminDashboardSectionProps) {
  return <section id={id} className="panel admin-dashboard-section" aria-labelledby={`${id}-title`}>
    <div className="admin-dashboard-heading">
      <div><p className="eyebrow">Internal dashboard</p><h2 id={`${id}-title`}>{title}</h2></div>
      <span className="admin-dashboard-status">{status}</span>
    </div>
    <p className="admin-dashboard-purpose">{purpose}</p>
    <p className="admin-dashboard-method"><strong>How it works:</strong> {method}</p>
    {children}
  </section>;
}

export function DashboardMetric({ label, value, note }: { label: string; value: number | string; note?: string }) {
  return <div className="admin-dashboard-metric">
    <span>{label}</span><strong>{value}</strong>{note && <small>{note}</small>}
  </div>;
}

export function DashboardBars({ items, empty }: { items: Array<{ label: string; value: number }>; empty: string }) {
  const total = items.reduce((sum, item) => sum + item.value, 0);
  if (total === 0) return <p className="muted">{empty}</p>;
  return <div className="admin-dashboard-bars">
    {items.map((item) => <div className="admin-dashboard-bar-row" key={item.label}>
      <span>{item.label}</span>
      <div className="admin-dashboard-bar-track" aria-hidden="true"><div style={{ width: `${item.value / total * 100}%` }} /></div>
      <strong>{item.value}</strong>
    </div>)}
  </div>;
}
