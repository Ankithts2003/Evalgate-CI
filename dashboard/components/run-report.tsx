"use client";

import { useMemo, useState } from "react";
import type { CaseResult, EvaluationReport, MetricComparison } from "@/lib/api";
import { Badge, Card, EmptyState, SectionHeader, formatDate, formatMetric, shortId } from "@/components/ui";
import { MetricBar } from "@/components/charts";

function comparisonVerdict(item: MetricComparison): "pass" | "fail" | "inconclusive" {
  if (item.verdict === "pass" || item.verdict === "fail" || item.verdict === "inconclusive") return item.verdict;
  return item.significant ? "fail" : "pass";
}

function verdictBadge(verdict: "pass" | "fail" | "inconclusive") {
  if (verdict === "fail") return <Badge tone="error">✕ Fail</Badge>;
  if (verdict === "inconclusive") return <Badge tone="warn">? Inconclusive</Badge>;
  return <Badge tone="pass">✓ Pass</Badge>;
}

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

export type ReportView = "overview" | "diff" | "case" | "cost";

export default function RunReport({
  report,
  baseline,
  view = "overview",
  caseId = "",
  onView,
  onCase,
}: {
  report: EvaluationReport;
  baseline?: EvaluationReport | null;
  view?: ReportView;
  caseId?: string;
  onView?: (view: ReportView) => void;
  onCase?: (caseId: string) => void;
}) {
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
  const usage = report.usage || {};
  const cost = report.cost || {};
  const hasTelemetry =
    Object.values(usage).some((value) => value !== 0) ||
    Object.values(cost).some((value) => value !== 0);
  const gate = report.gate;
  const gateState = !gate
    ? "none"
    : gate.status === "pass" || gate.status === "fail" || gate.status === "inconclusive"
      ? gate.status
      : gate.passed
        ? "pass"
        : "fail";
  const gateTitle =
    gateState === "pass"
      ? "Gate passed"
      : gateState === "fail"
        ? "Gate failed"
        : gateState === "inconclusive"
          ? "Inconclusive"
          : "No gate report";
  const gateIcon = gateState === "pass" ? "✓" : gateState === "fail" ? "✕" : gateState === "inconclusive" ? "?" : "–";
  const changes = [...(gate?.comparisons || [])].sort((left, right) => {
    const rank = { fail: 0, inconclusive: 1, pass: 2 };
    const order = rank[comparisonVerdict(left)] - rank[comparisonVerdict(right)];
    if (order !== 0) return order;
    return right.drop - left.drop;
  });
  const flips = gate?.flips || [];
  const baselineCases = new Map((baseline?.cases || []).map((item) => [item.case_id, item]));

  return (
    <div>
      <div className={`gate-banner ${gateState}`}>
        <div className="gate-banner-icon" aria-hidden="true">{gateIcon}</div>
        <div>
          <div className="gate-banner-title">
            <span aria-hidden="true">{gateIcon} </span>
            {gateTitle}
          </div>
          <div className="gate-banner-sub">
            {report.dataset_name} v{report.dataset_version} · hash{" "}
            <code>{report.dataset_hash ? report.dataset_hash.slice(0, 18) : "unversioned"}</code> ·{" "}
            {report.cases.length} cases · target{" "}
            <code>{report.target_url}</code> · judge {report.judge_name}/{report.judge_version} · {formatDate(report.started_at || report.finished_at)}
          </div>
          {gateState === "inconclusive" && (
            <div className="gate-banner-sub">
              {(gate?.on_inconclusive || "warn") === "fail"
                ? "✕ CI blocks this run."
                : (gate?.on_inconclusive || "warn") === "require_review"
                  ? "? Needs a reviewer. The job stays green."
                  : "! CI warning. The job stays green."}
            </div>
          )}
        </div>
      </div>

      {view === "overview" && (
        <Card style={{ marginBottom: 16 }}>
          <SectionHeader
            title="What changed"
            hint="Fail when the lower bound is above the allowance. Pass when the upper bound is below it. Anything else is inconclusive: not enough evidence."
          />
          {changes.length === 0 ? (
            <EmptyState title="No baseline comparison" hint="Run the gate against a pinned baseline to see which metrics moved." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Now</th>
                    <th>Baseline</th>
                    <th>Drop</th>
                    <th>95% interval</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {changes.map((item) => (
                    <tr key={item.metric}>
                      <td>
                        <code>{item.metric}</code>
                        {item.note && <div className="faint" style={{ marginTop: 4, maxWidth: 360 }}>{item.note}</div>}
                      </td>
                      <td style={{ fontFamily: "var(--mono)" }}>{formatMetric(item.candidate)}</td>
                      <td className="muted">{formatMetric(item.baseline)}</td>
                      <td style={{ fontFamily: "var(--mono)" }}>{item.drop > 0 ? "+" : ""}{formatMetric(item.drop)}</td>
                      <td className="muted">
                        {item.ci_low == null || item.ci_high == null
                          ? item.method
                          : `${formatMetric(item.ci_low)} to ${formatMetric(item.ci_high)}`}
                      </td>
                      <td>{verdictBadge(comparisonVerdict(item))}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {view === "diff" && (
        <Card style={{ marginBottom: 16 }}>
          <SectionHeader
            title="Cases that flipped"
            hint={flips.length === 0 ? "No pass/fail changes versus the baseline" : `${flips.length} changed`}
          />
          {flips.length === 0 ? (
            <EmptyState title="No flipped cases" hint="Pass and fail outcomes match the baseline for every paired case." />
          ) : (
            <div className="grid" style={{ gap: 12 }}>
              {flips.map((flip) => {
                const current = report.cases.find((item) => item.case_id === flip.case_id);
                const previous = baselineCases.get(flip.case_id);
                return (
                  <div key={flip.case_id} className="case-detail">
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                      <strong>{flip.question}</strong>
                      <Badge tone={flip.direction === "regressed" ? "error" : "pass"}>
                        {flip.direction === "regressed" ? "✕ pass → fail" : "✓ fail → pass"}
                      </Badge>
                    </div>
                    <div className="inspector" style={{ marginTop: 10 }}>
                      <div>
                        <h4>Baseline answer</h4>
                        <p>{previous?.response?.answer || "Baseline case was not loaded."}</p>
                      </div>
                      <div>
                        <h4>This run</h4>
                        <p>{current?.response?.answer || "No answer."}</p>
                      </div>
                    </div>
                    <button style={{ marginTop: 8 }} onClick={() => { onCase?.(flip.case_id); onView?.("case"); }}>
                      Open case
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      )}

      {view === "cost" && (
        <Card style={{ marginBottom: 16 }}>
          <SectionHeader title="Cost and usage" hint="Per-model breakdowns are not aggregated yet." />
          {hasTelemetry ? (
            <div className="metric-row">
              {Object.entries(usage).map(([name, value]) => (
                <MetricBar key={name} name={name} value={value} max={Math.max(...Object.values(usage), 1)} />
              ))}
              {Object.entries(cost).map(([name, value]) => (
                <MetricBar key={name} name={name} value={value} max={Math.max(...Object.values(cost), 0.000001)} />
              ))}
            </div>
          ) : (
            <EmptyState title="No spend recorded" hint="This run did not report token or dollar usage. The deterministic judge is local." />
          )}
        </Card>
      )}

      {view === "overview" && (<>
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

        <Card>
          <SectionHeader title="Usage & cost" hint="Tokens and USD when providers report them" />
          <div className="metric-row">
            {hasTelemetry ? (
              <>
                {Object.entries(usage).map(([name, value]) => (
                  <MetricBar key={name} name={name} value={value} max={Math.max(...Object.values(usage), 1)} />
                ))}
                {Object.entries(cost).map(([name, value]) => (
                  <MetricBar key={name} name={name} value={value} max={Math.max(...Object.values(cost), 0.000001)} />
                ))}
              </>
            ) : (
              <p className="muted" style={{ margin: 0, fontSize: 13 }}>
                No token/cost telemetry reported for this run.
              </p>
            )}
          </div>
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

      {gate && gate.comparisons && gate.comparisons.length > 0 && (
        <Card style={{ marginBottom: 16 }}>
          <SectionHeader
            title="Regression intervals"
            hint="Fail when the lower bound is above the allowance. Pass when the upper bound is below it."
          />
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>Drop</th>
                  <th>CI low</th>
                  <th>CI high</th>
                  <th>Allowance</th>
                  <th>N</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {gate.comparisons.map((item) => (
                  <tr key={item.metric}>
                    <td><code>{item.metric}</code></td>
                    <td style={{ fontFamily: "var(--mono)" }}>{formatMetric(item.drop)}</td>
                    <td className="muted">{item.ci_low == null ? "—" : formatMetric(item.ci_low)}</td>
                    <td className="muted">{item.ci_high == null ? "—" : formatMetric(item.ci_high)}</td>
                    <td className="muted">{formatMetric(item.allowance)}</td>
                    <td className="muted">{item.n}</td>
                    <td>{verdictBadge(comparisonVerdict(item))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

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
                    <td className="error" style={{ fontFamily: "var(--mono)", fontWeight: 600 }}>
                      {formatMetric(failure.actual)}
                      {failure.ci_low != null && failure.ci_high != null
                        ? ` [${formatMetric(failure.ci_low)}, ${formatMetric(failure.ci_high)}]`
                        : ""}
                    </td>
                    <td className="muted">{failure.baseline == null ? "—" : formatMetric(failure.baseline)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      </>)}

      {view === "case" && (
        <CaseBrowser report={report} caseId={caseId} onCase={onCase} />
      )}
    </div>
  );
}

function CaseBrowser({
  report,
  caseId,
  onCase,
}: {
  report: EvaluationReport;
  caseId: string;
  onCase?: (caseId: string) => void;
}) {
  const [query, setQuery] = useState("");
  const hasFailures = report.cases.some((item) => item.error || !item.passed);
  const [onlyFailing, setOnlyFailing] = useState(hasFailures);
  const filtered = report.cases.filter((item) => {
    const haystack = `${item.case_id} ${item.question}`.toLowerCase();
    if (query && !haystack.includes(query.toLowerCase())) return false;
    if (onlyFailing && item.passed && !item.error) return false;
    return true;
  });
  const selected = report.cases.find((item) => item.case_id === caseId) || filtered[0];

  return (
    <Card>
      <SectionHeader
        title="Case drill-down"
        hint="Input, expected answer, output, sources, and the judge rationale"
        actions={<Badge tone="info">{filtered.length} shown</Badge>}
      />
      <div className="case-toolbar">
        <input
          id="case-search"
          aria-label="Search cases"
          placeholder="Search failing cases"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <button aria-pressed={onlyFailing} onClick={() => setOnlyFailing((value) => !value)}>
          {onlyFailing ? "✕ Failing only" : "All cases"}
        </button>
      </div>
      {filtered.length === 0 ? (
        <EmptyState title="No matching cases" hint="Clear the search or show all cases." />
      ) : (
        <div className="table-wrap" style={{ maxHeight: 240, overflowY: "auto", marginBottom: 12 }}>
          <table>
            <thead>
              <tr>
                <th>Case</th>
                <th>Question</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((item) => (
                <tr
                  key={item.case_id}
                  className="case-row"
                  onClick={() => onCase?.(item.case_id)}
                  style={item.case_id === selected?.case_id ? { background: "var(--panel-hover)" } : undefined}
                >
                  <td><code>{shortId(item.case_id)}</code></td>
                  <td>{item.question}</td>
                  <td>
                    <Badge tone={item.error ? "error" : item.passed ? "pass" : "fail"}>
                      {item.error ? "✕ ERROR" : item.passed ? "✓ PASS" : "✕ FAIL"}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {selected && <CaseInspector item={selected} />}
    </Card>
  );
}

function CaseInspector({ item }: { item: CaseResult }) {
  const judge = item.judge || {};
  const rationale = typeof judge.rationale === "string" ? judge.rationale : "";
  const rubric = judge.rubric && typeof judge.rubric === "object" ? judge.rubric as Record<string, number> : {};
  return (
    <div className="inspector">
      <div>
        <h4>Question</h4>
        <p>{item.question}</p>
        <h4>Expected</h4>
        <p>{item.expected_answer || (item.expected_facts || []).join("; ") || "No expected answer stored."}</p>
        <h4>Output</h4>
        <p>{item.response?.answer || "No answer returned."}</p>
      </div>
      <div>
        <h4>Retrieved sources</h4>
        <div className="chip-list">
          {(item.response?.sources || []).length === 0 && <span className="faint">None</span>}
          {(item.response?.sources || []).map((source) => <span key={source} className="chip">{source}</span>)}
        </div>
        <h4 style={{ marginTop: 12 }}>Judge rationale</h4>
        <p>{rationale || "No rationale."}</p>
        <h4>Rubric</h4>
        {Object.keys(rubric).length === 0 ? <p className="faint">No per-criterion scores.</p> : (
          <div className="chip-list">
            {Object.entries(rubric).map(([name, value]) => (
              <span key={name} className="chip">{name}: {formatMetric(value)}</span>
            ))}
          </div>
        )}
        {item.error && <p className="error">{item.error}</p>}
      </div>
    </div>
  );
}
