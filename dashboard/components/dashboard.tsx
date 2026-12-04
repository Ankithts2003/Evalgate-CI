"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  API_URL,
  checkHealth,
  getRun,
  getTrends,
  listRuns,
  loadCalibration,
  runEvaluation,
  type CalibrationReport,
  type EvaluationReport,
  type RunSummary,
  type TrendPoint,
} from "@/lib/api";
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  SectionHeader,
  Skeleton,
  Stat,
  formatDate,
  shortId,
} from "@/components/ui";
import { TrendChart, type TrendSeries } from "@/components/charts";
import RunReport, { type ReportView } from "@/components/run-report";

type Screen = ReportView | "trends" | "calibration";
const SCREENS: Array<[Screen, string]> = [
  ["overview", "Overview"],
  ["diff", "Diff"],
  ["case", "Cases"],
  ["trends", "Trends"],
  ["calibration", "Calibration"],
  ["cost", "Cost"],
];

const RUN_LIMIT = 50;
const AUTO_REFRESH_MS = 15000;

function formatChartDate(value?: string | null) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export default function Dashboard() {
  const [apiUp, setApiUp] = useState<boolean | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState("");
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [loadingReport, setLoadingReport] = useState(false);
  const [error, setError] = useState("");
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [runningEval, setRunningEval] = useState(false);
  const [evalMessage, setEvalMessage] = useState("");
  const [targetUrl, setTargetUrl] = useState("http://127.0.0.1:8001");
  const [selectedMetric, setSelectedMetric] = useState("");
  const [view, setView] = useState<Screen>("overview");
  const [caseId, setCaseId] = useState("");
  const [theme, setTheme] = useState("dark");
  const [baseline, setBaseline] = useState<EvaluationReport | null>(null);
  const [calibration, setCalibration] = useState<CalibrationReport | null>(null);
  const [calibrationError, setCalibrationError] = useState("");
  const [loadingCalibration, setLoadingCalibration] = useState(false);
  const reportAbort = useRef<AbortController | null>(null);
  const trendsAbort = useRef<AbortController | null>(null);

  const loadRuns = useCallback(async (silent = false) => {
    if (!silent) setLoadingRuns(true);
    setError("");
    try {
      const items = await listRuns(RUN_LIMIT);
      setRuns(items);
      setSelectedRunId((current) => current || items[0]?.id || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load runs");
    } finally {
      if (!silent) setLoadingRuns(false);
    }
  }, []);

  const loadReport = useCallback(async (runId: string) => {
    if (!runId) {
      setReport(null);
      return;
    }
    reportAbort.current?.abort();
    const controller = new AbortController();
    reportAbort.current = controller;
    setLoadingReport(true);
    setError("");
    try {
      const data = await getRun(runId, controller.signal);
      if (!controller.signal.aborted) setReport(data);
    } catch (err) {
      if (controller.signal.aborted) return;
      setError(err instanceof Error ? err.message : "Failed to load report");
    } finally {
      if (!controller.signal.aborted) setLoadingReport(false);
    }
  }, []);

  const trendDataset = report?.dataset_name ?? runs[0]?.dataset_name ?? undefined;

  const loadTrends = useCallback(async (datasetName?: string) => {
    trendsAbort.current?.abort();
    const controller = new AbortController();
    trendsAbort.current = controller;
    try {
      const points = await getTrends(datasetName, RUN_LIMIT, controller.signal);
      if (!controller.signal.aborted) setTrends(points);
    } catch {
      if (!controller.signal.aborted) setTrends([]);
    }
  }, []);

  const refreshAll = useCallback(
    async (silent = false) => {
      await loadRuns(silent);
      await loadTrends(trendDataset);
    },
    [loadRuns, loadTrends, trendDataset],
  );

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const run = params.get("run");
    const nextView = params.get("view");
    const nextCase = params.get("case");
    if (run) setSelectedRunId(run);
    if (nextView && SCREENS.some(([id]) => id === nextView)) setView(nextView as Screen);
    if (nextCase) setCaseId(nextCase);
    const saved = window.localStorage.getItem("evalgate-theme");
    const nextTheme = saved === "light" ? "light" : "dark";
    setTheme(nextTheme);
    document.documentElement.dataset.theme = nextTheme;
  }, []);

  useEffect(() => {
    const params = new URLSearchParams();
    if (selectedRunId) params.set("run", selectedRunId);
    if (view !== "overview") params.set("view", view);
    if (caseId) params.set("case", caseId);
    const query = params.toString();
    const next = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    window.history.replaceState(null, "", next);
  }, [selectedRunId, view, caseId]);

  useEffect(() => {
    const id = report?.baseline_result_id;
    if (!id || id === report?.result_id) {
      setBaseline(null);
      return;
    }
    let cancelled = false;
    getRun(id)
      .then((data) => {
        if (!cancelled) setBaseline(data);
      })
      .catch(() => {
        if (!cancelled) setBaseline(null);
      });
    return () => {
      cancelled = true;
    };
  }, [report]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target && target.matches("input, textarea, select")) return;
      const index = Number(event.key) - 1;
      if (index >= 0 && index < SCREENS.length) setView(SCREENS[index][0]);
      if (event.key === "/") {
        event.preventDefault();
        setView("case");
        window.setTimeout(() => document.getElementById("case-search")?.focus(), 0);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    let cancelled = false;
    checkHealth().then((up) => {
      if (!cancelled) setApiUp(up);
    });
    void loadRuns();
    return () => {
      cancelled = true;
    };
  }, [loadRuns]);

  useEffect(() => {
    void loadReport(selectedRunId);
  }, [selectedRunId, loadReport]);

  useEffect(() => {
    void loadTrends(trendDataset);
  }, [trendDataset, loadTrends]);

  useEffect(() => {
    if (!autoRefresh) return;
    const timer = setInterval(() => {
      void checkHealth().then(setApiUp);
      void refreshAll(true);
    }, AUTO_REFRESH_MS);
    return () => clearInterval(timer);
  }, [autoRefresh, refreshAll]);

  const metricOptions = useMemo(() => {
    const names = new Set(trends.map((t) => t.metric));
    return Array.from(names).sort();
  }, [trends]);

  useEffect(() => {
    if (metricOptions.length === 0) return;
    setSelectedMetric((current) =>
      current && metricOptions.includes(current)
        ? current
        : metricOptions.includes("judge_correctness")
          ? "judge_correctness"
          : metricOptions[0],
    );
  }, [metricOptions]);

  const chartPoints = useMemo(
    () =>
      trends
        .filter((t) => t.metric === selectedMetric)
        .sort((a, b) => (a.created_at || "").localeCompare(b.created_at || ""))
        .map((t, i) => ({ x: i, y: t.value, at: t.created_at })),
    [trends, selectedMetric],
  );

  const chartSeries: TrendSeries[] = useMemo(
    () => [
      {
        name: selectedMetric || "metric",
        points: chartPoints.map((p) => ({ x: p.x, y: p.y })),
      },
    ],
    [chartPoints, selectedMetric],
  );

  const latencySpark = useMemo(
    () =>
      trends
        .filter((t) => t.metric === "latency_ms")
        .sort((a, b) => (a.created_at || "").localeCompare(b.created_at || ""))
        .map((t) => t.value),
    [trends],
  );

  const passCount = useMemo(() => {
    if (!report) return null;
    const failed = (report.cases || []).filter((c) => c.error || !c.passed).length;
    return (report.cases || []).length - failed;
  }, [report]);

  const handleRunEvaluation = useCallback(async () => {
    setRunningEval(true);
    setEvalMessage("");
    setError("");
    try {
      const res = await runEvaluation({
        target_url: targetUrl.trim() || undefined,
        store: true,
        gate: true,
      });
      setEvalMessage(
        res.gate
          ? `Evaluation ${res.run_id.slice(0, 8)} finished — gate ${(res.gate.status || (res.gate.passed ? "pass" : "fail")).toUpperCase()}`
          : `Evaluation ${res.run_id.slice(0, 8)} finished`,
      );
      await loadRuns(true);
      if (res.run_id) setSelectedRunId(res.run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run evaluation");
    } finally {
      setRunningEval(false);
    }
  }, [targetUrl, loadRuns]);

  const latestReport = report;
  const latencyMean = latestReport?.latency?.mean;
  const latencyP95 = latestReport?.latency?.p95;

  return (
    <main>
      <header className="app-header">
        <div className="brand">
          <div className="brand-mark">EG</div>
          <div>
            <div className="brand-title">EvalGate</div>
            <div className="brand-sub">RAG regression testing &amp; gating</div>
          </div>
        </div>
        <div className="header-actions">
          <span className="status-pill">
            <span className={`status-dot ${apiUp === null ? "" : apiUp ? "ok" : "down"}`} />
            {apiUp === null ? "checking…" : apiUp ? "API connected" : "API offline"}
          </span>
          <button
            className={autoRefresh ? "primary" : ""}
            onClick={() => setAutoRefresh((v) => !v)}
            title="Refresh every 15 seconds"
          >
            {autoRefresh ? "Auto: on" : "Auto: off"}
          </button>
          <button onClick={() => void refreshAll()} disabled={loadingRuns}>
            {loadingRuns ? "Refreshing…" : "Refresh"}
          </button>
          <button
            onClick={() => {
              const next = theme === "dark" ? "light" : "dark";
              setTheme(next);
              document.documentElement.dataset.theme = next;
              window.localStorage.setItem("evalgate-theme", next);
            }}
          >
            {theme === "dark" ? "Light mode" : "Dark mode"}
          </button>
          <button
            onClick={() => {
              void navigator.clipboard?.writeText(window.location.href);
            }}
          >
            Copy link
          </button>
        </div>
      </header>

      {error && <ErrorBanner message={error} onRetry={() => void refreshAll()} />}
      {evalMessage && (
        <div className="card tight" style={{ marginBottom: 16, borderColor: "rgba(52,211,153,0.35)", background: "rgba(52,211,153,0.07)" }}>
          <span style={{ color: "var(--pass)", fontWeight: 600 }}>✓</span> {evalMessage}
        </div>
      )}

      <div className="grid kpis">
        <Stat
          label="Total runs"
          value={String(runs.length)}
          hint={`last ${RUN_LIMIT} fetched`}
          tone="accent"
        />
        <Stat
          label="Latest gate"
          value={
            latestReport
              ? (latestReport.gate?.status || (latestReport.passed ? "pass" : "fail")).toUpperCase()
              : "—"
          }
          hint={latestReport ? `run ${shortId(latestReport.result_id)}` : "select a run"}
          tone={
            !latestReport
              ? "default"
              : (latestReport.gate?.status || (latestReport.passed ? "pass" : "fail")) === "pass"
                ? "good"
                : (latestReport.gate?.status || "fail") === "inconclusive"
                  ? "warn"
                  : "bad"
          }
        />
        <Stat
          label="Cases passed"
          value={passCount == null ? "—" : `${passCount}/${latestReport?.cases.length ?? 0}`}
          hint={latestReport ? latestReport.dataset_name : "select a run"}
          tone={passCount != null && latestReport ? (passCount === latestReport.cases.length ? "good" : "warn") : "default"}
        />
        <Stat
          label="Mean latency"
          value={latencyMean == null ? "—" : `${Math.round(latencyMean)} ms`}
          hint={latencyP95 == null ? "select a run" : `p95 ${Math.round(latencyP95)} ms`}
          tone="default"
        />
      </div>

      <div className="master-detail">
        <div>
          <Card>
            <SectionHeader
              title="New evaluation"
              hint="Run the golden dataset against a RAG endpoint"
            />
            <div className="grid" style={{ gap: 10 }}>
              <input
                value={targetUrl}
                onChange={(e) => setTargetUrl(e.target.value)}
                placeholder="http://127.0.0.1:8001"
                style={{ width: "100%" }}
              />
              <button className="primary" onClick={() => void handleRunEvaluation()} disabled={runningEval || apiUp === false}>
                {runningEval ? "Running…" : "Run evaluation"}
              </button>
              <p className="faint" style={{ margin: 0, fontSize: 11.5 }}>
                POSTs to {API_URL}/v1/evaluations with gate enabled. The demo RAG must be running.
              </p>
            </div>
          </Card>

          <Card style={{ marginTop: 16 }}>
            <SectionHeader
              title="Runs"
              hint={`${runs.length} shown`}
              actions={
                <button className="ghost" onClick={() => void loadRuns()} disabled={loadingRuns} style={{ padding: "4px 10px", fontSize: 12 }}>
                  ↻
                </button>
              }
            />
            {loadingRuns && runs.length === 0 ? (
              <div className="grid" style={{ gap: 8 }}>
                {Array.from({ length: 5 }).map((_, i) => (
                  <Skeleton key={i} height={58} />
                ))}
              </div>
            ) : runs.length === 0 ? (
              <EmptyState
                title="No runs yet"
                hint="Start the demo RAG and run an evaluation to see history here."
              />
            ) : (
              <div className="run-list">
                {runs.map((run) => (
                  <button
                    key={run.id}
                    className={`run-item ${run.id === selectedRunId ? "selected" : ""}`}
                    onClick={() => setSelectedRunId(run.id)}
                  >
                    <div className="run-item-top">
                      <span className="run-item-name">{run.dataset_name}</span>
                      <Badge tone={run.status === "completed" ? "pass" : "info"}>{run.status}</Badge>
                    </div>
                    <div className="run-item-meta">
                      <span>v{run.dataset_version}</span>
                      <span className="dot-sep">judge {run.judge_name}</span>
                      <span className="dot-sep"><code>{shortId(run.git_sha)}</code></span>
                      <span className="dot-sep">{formatDate(run.created_at)}</span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div>
          {!selectedRunId ? (
            <Card>
              <EmptyState title="Select a run" hint="Pick a run on the left to inspect its full report." />
            </Card>
          ) : loadingReport && !report ? (
            <Card>
              <div className="grid" style={{ gap: 12 }}>
                <Skeleton height={64} />
                <Skeleton height={180} />
                <Skeleton height={140} />
              </div>
            </Card>
          ) : report ? (
            <>
              <div className="view-tabs" role="tablist" aria-label="What broke">
                {SCREENS.map(([id, label], index) => (
                  <button
                    key={id}
                    role="tab"
                    aria-selected={view === id}
                    onClick={() => setView(id)}
                  >
                    {label}
                    <span className="faint"> {index + 1}</span>
                  </button>
                ))}
              </div>
              {view === "trends" ? (
                <Card>
                  <SectionHeader
                    title="Metric trends"
                    hint={trendDataset ? `${trendDataset}. Markers are run dates. History stores means, so the band is not drawn here.` : "no dataset selected"}
                    actions={
                      metricOptions.length > 0 ? (
                        <select value={selectedMetric} onChange={(e) => setSelectedMetric(e.target.value)} aria-label="Trend metric">
                          {metricOptions.map((metric) => (
                            <option key={metric} value={metric}>{metric}</option>
                          ))}
                        </select>
                      ) : undefined
                    }
                  />
                  {metricOptions.length === 0 ? (
                    <EmptyState icon="◔" title="No trend data" hint="Run an evaluation to populate metric history." />
                  ) : (
                    <TrendChart
                      series={chartSeries}
                      height={240}
                      formatX={(i) => formatChartDate(chartPoints[i]?.at)}
                      formatY={(v) => (v >= 100 ? v.toFixed(0) : v.toFixed(2))}
                    />
                  )}
                </Card>
              ) : view === "calibration" ? (
                <CalibrationPanel
                  report={calibration}
                  error={calibrationError}
                  loading={loadingCalibration}
                  onLoad={() => {
                    setLoadingCalibration(true);
                    setCalibrationError("");
                    loadCalibration("calibration/demo-rag-human-labels.yaml")
                      .then(setCalibration)
                      .catch((err: unknown) => setCalibrationError(err instanceof Error ? err.message : "Calibration failed"))
                      .finally(() => setLoadingCalibration(false));
                  }}
                />
              ) : (
                <RunReport
                  report={report}
                  baseline={baseline}
                  view={view}
                  caseId={caseId}
                  onView={(next) => setView(next)}
                  onCase={setCaseId}
                />
              )}
            </>
          ) : (
            <Card>
              <EmptyState title="Report unavailable" hint="The selected run could not be loaded." />
            </Card>
          )}
        </div>
      </div>

      <footer className="faint" style={{ marginTop: 32, fontSize: 12, textAlign: "center" }}>
        EvalGate CI · API {API_URL} · deterministic + optional LLM judge
      </footer>
    </main>
  );
}

function CalibrationPanel({
  report,
  error,
  loading,
  onLoad,
}: {
  report: CalibrationReport | null;
  error: string;
  loading: boolean;
  onLoad: () => void;
}) {
  return (
    <Card>
      <SectionHeader
        title="Judge calibration"
        hint="Lexical judge versus rubric labels written by scripts/record_demo_evidence.py. This is not an OpenAI-judge study."
        actions={<button onClick={onLoad} disabled={loading}>{loading ? "Loading…" : "Load labels"}</button>}
      />
      {error && <p className="error">{error}</p>}
      {!report && !error && (
        <EmptyState title="No calibration loaded" hint="Load the demo-RAG label file to see agreement, kappa, and disagreements." />
      )}
      {report && (
        <div className="grid" style={{ gap: 12 }}>
          <p style={{ margin: 0 }}>
            {report.n_labels} labels. Verdict accuracy {report.verdict_agreement ? report.verdict_agreement.accuracy.toFixed(3) : "—"}.
            Cohen&apos;s kappa {report.verdict_agreement?.cohens_kappa == null ? "—" : report.verdict_agreement.cohens_kappa.toFixed(3)}.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Metric</th><th>MAE</th><th>Pearson</th></tr>
              </thead>
              <tbody>
                {report.score_agreements.map((item) => (
                  <tr key={item.metric}>
                    <td><code>{item.metric}</code></td>
                    <td>{item.mae.toFixed(3)}</td>
                    <td>{item.pearson == null ? "—" : item.pearson.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Disagreements</h3>
          {report.disagreements.length === 0 ? (
            <EmptyState title="No verdict disagreements" hint="Human and judge verdicts matched on every labeled case." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Case</th><th>Human</th><th>Judge</th></tr>
                </thead>
                <tbody>
                  {report.disagreements.map((item) => (
                    <tr key={item.id}>
                      <td>{item.question || item.id}</td>
                      <td>{item.human_verdict ? "✓ pass" : "✕ fail"}</td>
                      <td>{item.judge_verdict ? "✓ pass" : "✕ fail"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {report.notes.map((note) => <p key={note} className="faint" style={{ margin: 0 }}>{note}</p>)}
        </div>
      )}
    </Card>
  );
}
