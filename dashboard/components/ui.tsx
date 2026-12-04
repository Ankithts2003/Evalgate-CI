import type { ReactNode } from "react";

export function Card({
  children,
  className = "",
  tight = false,
  style,
}: {
  children: ReactNode;
  className?: string;
  tight?: boolean;
  style?: React.CSSProperties;
}) {
  return (
    <div className={`card ${tight ? "tight" : ""} ${className}`.trim()} style={style}>
      {children}
    </div>
  );
}

export function SectionHeader({
  title,
  hint,
  actions,
}: {
  title: string;
  hint?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="section-title">
      <div>
        <h2>{title}</h2>
        {hint && <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>{hint}</div>}
      </div>
      {actions}
    </div>
  );
}

export function Badge({ tone, children }: { tone: "pass" | "fail" | "check" | "error" | "info" | "warn"; children: ReactNode }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

export function Stat({
  label,
  value,
  hint,
  tone = "default",
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "default" | "good" | "bad" | "warn" | "accent";
}) {
  return (
    <Card tight className="stat">
      <div className="stat-label">{label}</div>
      <div className={`stat-value ${tone === "default" ? "" : tone}`}>{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </Card>
  );
}

export function Skeleton({ height = 16, width = "100%", style }: { height?: number; width?: number | string; style?: React.CSSProperties }) {
  return <div className="skeleton" style={{ height, width, ...style }} />;
}

export function EmptyState({ icon = "∅", title, hint }: { icon?: string; title: string; hint?: string }) {
  return (
    <div className="empty">
      <div className="empty-icon">{icon}</div>
      <div style={{ fontWeight: 600 }}>{title}</div>
      {hint && <div style={{ fontSize: 12.5, maxWidth: 320 }}>{hint}</div>}
    </div>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      className="card"
      style={{
        marginBottom: 16,
        borderColor: "rgba(251, 113, 133, 0.4)",
        background: "rgba(251, 113, 133, 0.08)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <span
          style={{
            color: "var(--fail)",
            fontSize: 13,
            fontWeight: 800,
            width: 22,
            height: 22,
            borderRadius: 999,
            border: "1.5px solid var(--fail)",
            display: "grid",
            placeItems: "center",
            flexShrink: 0,
          }}
        >
          !
        </span>
        <span style={{ color: "var(--text)" }}>{message}</span>
      </div>
      {onRetry && (
        <button onClick={onRetry} className="ghost">
          Retry
        </button>
      )}
    </div>
  );
}

export function formatDate(value?: string | null) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatMetric(value: number) {
  if (!Number.isFinite(value)) return "—";
  return Number.isInteger(value) ? value.toString() : value.toFixed(3);
}

export function shortId(id: string) {
  return id.length > 10 ? `${id.slice(0, 8)}…` : id;
}
