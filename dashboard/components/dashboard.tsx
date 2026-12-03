"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  API_URL,
  checkHealth,
  getRun,
  getTrends,
  listRuns,
  runEvaluation,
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
import { Sparkline, TrendChart, type TrendSeries } from "@/components/charts";
import RunReport from "@/components/run-report";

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
          ? `Evaluation ${res.run_id.slice(0, 8)} finished — gate ${res.gate.passed ? "PASS" : "FAIL"}`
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
          value={latestReport ? (latestReport.passed ? "PASS" : "FAIL") : "—"}
          hint={latestReport ? `run ${shortId(latestReport.result_id)}` : "select a run"}
          tone={latestReport ? (latestReport.passed ? "good" : "bad") : "default"}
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

      <Card style={{ marginBottom: 16 }}>
        <SectionHeader
          title="Metric trends"
          hint={trendDataset ? `dataset: ${trendDataset}` : "no dataset selected"}
          actions={
            metricOptions.length > 0 ? (
              <div className="trend-controls">
                {latencySpark.length > 1 && <Sparkline values={latencySpark} width={90} height={26} />}
                <select value={selectedMetric} onChange={(e) => setSelectedMetric(e.target.value)}>
                  {metricOptions.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>
            ) : undefined
          }
        />
        {metricOptions.length === 0 ? (
          <EmptyState
            icon="◔"
            title="No trend data"
            hint="Run an evaluation with the API to populate metric history."
          />
        ) : (
          <TrendChart
            series={chartSeries}
            height={210}
            formatX={(i) => formatChartDate(chartPoints[i]?.at)}
            formatY={(v) => (v >= 100 ? v.toFixed(0) : v.toFixed(2))}
          />
        )}
      </Card>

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
            <RunReport report={report} />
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
