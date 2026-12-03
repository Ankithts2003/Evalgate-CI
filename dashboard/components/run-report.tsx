"use client";

import { useMemo, useState } from "react";
import type { CaseResult, EvaluationReport } from "@/lib/api";
import { Badge, Card, EmptyState, SectionHeader, formatDate, formatMetric, shortId } from "@/components/ui";
import { MetricBar } from "@/components/charts";

function caseStatus(caseResult: CaseResult) {
  if (caseResult.error) return { tone: "error" as const, label: "ERROR" };
  if (caseResult.passed) return { tone: "pass" as const, label: "PASS" };
  return { tone: "check" as const, label: "CHECK" };
}

function CaseRow({ item }: { item: CaseResult }) {
  const [open, setOpen] = useState(false);
  const status = caseStatus(item);
  const answer = item.response?.answer || "";
  const contexts = item.response?.contexts || [];
  const sources = item.response?.sources || [];

  return (
    <>
      <tr className={`case-row ${open ? "expanded" : ""}`} onClick={() => setOpen((v) => !v)}>
        <td style={{ width: 130 }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
            <span className="expand-icon">▶</span>
            <code>{shortId(item.case_id)}</code>
          </span>
        </td>
        <td style={{ maxWidth: 320 }}>{item.question}</td>
        <td style={{ width: 110 }} className="faint">
          {item.latency_ms == null ? "—" : `${formatMetric(item.latency_ms)} ms`}
        </td>
        <td style={{ width: 110 }}>
          <Badge tone={status.tone}>{status.label}</Badge>
        </td>
      </tr>
      {open && (
        <tr>
          <td colSpan={4} style={{ padding: 0 }}>
            <div className="case-detail">
              <div className="case-detail-grid">
                <div className="case-detail-block" style={{ gridColumn: "1 / -1" }}>
                  <h4>Answer</h4>
                  <p>{answer || <span className="faint">No answer returned.</span>}</p>
                </div>
                <div className="case-detail-block">
                  <h4>Metrics</h4>
                  <div className="metric-row" style={{ gap: 6 }}>
                    {Object.entries(item.metrics || {})
                      .sort(([a], [b]) => a.localeCompare(b))
                      .map(([name, value]) => (
                        <MetricBar key={name} name={name} value={value} max={1} />
                      ))}
                  </div>
                </div>
                <div className="case-detail-block">
                  <h4>Sources ({sources.length})</h4>
                  <div className="chip-list">
                    {sources.length === 0 && <span className="faint">None</span>}
                    {sources.map((s) => (
                      <span key={s} className="chip">{s}</span>
                    ))}
                  </div>
                  <h4 style={{ marginTop: 14 }}>Contexts ({contexts.length})</h4>
                  <div className="chip-list">
                    {contexts.length === 0 && <span className="faint">None</span>}
                    {contexts.map((c) => (
                      <span key={c.id} className="chip" title={c.text.slice(0, 200)}>
                        {c.source_id || c.id} · {c.score.toFixed(1)}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="case-detail-block">
                  <h4>Provenance</h4>
                  <p>
                    model: {item.response?.model_version || "—"}
                    <br />
                    prompt: {item.response?.prompt_version || "—"}
                    <br />
                    latency: {item.latency_ms == null ? "—" : `${formatMetric(item.latency_ms)} ms`}
                  </p>
                  {item.error && (
                    <>
                      <h4 style={{ marginTop: 14 }}>Error</h4>
                      <p className="error">{item.error}</p>
                    </>
                  )}
                </div>
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export default function RunReport({ report }: { report: EvaluationReport }) {
  const aggregateRows = useMemo(
    () =>
      Object.entries(report.aggregate || {})
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([metric, value]) => ({ metric, value })),
    [report],
  );

  const judgeRows = useMemo(
    () =>
      Object.entries(report.judge_aggregate || {})
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([metric, value]) => ({ metric: `judge_${metric}`, value })),
    [report],
  );

  const latency = report.latency || {};
  const gate = report.gate;
  const gateState = gate ? (gate.passed ? "pass" : "fail") : "none";

  return (
    <div>
      <div className={`gate-banner ${gateState}`}>
        <div className="gate-banner-icon">{gateState === "pass" ? "✓" : gateState === "fail" ? "✕" : "–"}</div>
        <div>
          <div className="gate-banner-title">
            {gateState === "pass" ? "Gate passed" : gateState === "fail" ? "Gate failed" : "No gate report"}
            <span style={{ marginLeft: 10 }}>
              <Badge tone={report.passed ? "pass" : "fail"}>{report.passed ? "PASS" : "FAIL"}</Badge>
            </span>
          </div>
          <div className="gate-banner-sub">
            {report.dataset_name} v{report.dataset_version} · {report.cases.length} cases · target{" "}
            <code>{report.target_url}</code> · judge {report.judge_name}/{report.judge_version} · {formatDate(report.started_at || report.finished_at)}
          </div>
        </div>
      </div>

      <div className="grid two" style={{ marginBottom: 16 }}>
        <Card>
          <SectionHeader title="Latency" hint="End-to-end per case" />
          <div className="grid kpis" style={{ gridTemplateColumns: "repeat(4, 1fr)", marginBottom: 0 }}>
            {(["mean", "p50", "p95", "max"] as const).map((key) => (
              <div key={key}>
                <div className="stat-label">{key.toUpperCase()}</div>
                <div className="stat-value" style={{ fontSize: 20 }}>
                  {latency[key] == null ? "—" : formatMetric(latency[key])}
                </div>
                <div className="stat-hint">ms</div>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <SectionHeader title="Judge aggregate" hint="Semantic scores (if enabled)" />
          {judgeRows.length === 0 ? (
            <p className="muted" style={{ margin: 0, fontSize: 13 }}>
              No judge metrics — the deterministic judge was used.
            </p>
          ) : (
            <div className="metric-row">
              {judgeRows.map((row) => (
                <MetricBar key={row.metric} name={row.metric} value={row.value} max={1} />
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card style={{ marginBottom: 16 }}>
        <SectionHeader title="Aggregate metrics" hint="Deterministic scores for this run" />
        {aggregateRows.length === 0 ? (
          <EmptyState title="No metrics" hint="This run has no aggregate metrics." />
        ) : (
          <div className="metric-row">
            {aggregateRows.map((row) => (
              <MetricBar
                key={row.metric}
                name={row.metric}
                value={row.value}
                max={row.metric.includes("latency") ? Math.max(...aggregateRows.map((r) => r.value), 1) : 1}
              />
            ))}
          </div>
        )}
      </Card>

      {gate && gate.failures.length > 0 && (
        <Card style={{ marginBottom: 16 }}>
          <SectionHeader title="Gate failures" hint={`${gate.failures.length} threshold(s) breached`} />
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>Expected</th>
                  <th>Actual</th>
                  <th>Baseline</th>
                </tr>
              </thead>
              <tbody>
                {gate.failures.map((failure) => (
                  <tr key={`${failure.metric}-${failure.expected}`}>
                    <td><code>{failure.metric}</code></td>
                    <td className="muted">{failure.expected}</td>
                    <td className="error" style={{ fontFamily: "var(--mono)", fontWeight: 600 }}>{formatMetric(failure.actual)}</td>
                    <td className="muted">{failure.baseline == null ? "—" : formatMetric(failure.baseline)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Card>
        <SectionHeader
          title="Cases"
          hint="Click a row to inspect the answer, metrics, and sources"
          actions={<Badge tone="info">{report.cases.length} total</Badge>}
        />
        {report.cases.length === 0 ? (
          <EmptyState title="No cases" hint="This run returned no case results." />
        ) : (
          <div className="table-wrap" style={{ maxHeight: 520, overflowY: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Question</th>
                  <th>Latency</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {report.cases.map((item) => (
                  <CaseRow key={item.case_id} item={item} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
