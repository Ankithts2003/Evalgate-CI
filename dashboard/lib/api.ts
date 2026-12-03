export const API_URL =
  process.env.NEXT_PUBLIC_EVALGATE_API_URL || "http://localhost:8000";

export type RunSummary = {
  id: string;
  dataset_name: string;
  dataset_version: string;
  target_url: string;
  git_sha: string;
  judge_name: string;
  judge_version: string;
  status: string;
  created_at: string;
  finished_at?: string | null;
};

export type ContextItem = {
  id: string;
  text: string;
  score: number;
  source_id?: string | null;
  metadata?: Record<string, unknown> | null;
};

export type RagResponse = {
  answer?: string;
  contexts?: ContextItem[];
  sources?: string[];
  model_version?: string;
  prompt_version?: string;
  latency_ms?: number | null;
  metadata?: Record<string, unknown> | null;
};

export type CaseResult = {
  case_id: string;
  question: string;
  response?: RagResponse;
  metrics: Record<string, number>;
  judge?: Record<string, unknown> | null;
  latency_ms?: number | null;
  passed: boolean;
  error?: string | null;
};

export type GateFailure = {
  metric: string;
  expected: string;
  actual: number;
  baseline?: number | null;
};

export type GateReport = {
  passed: boolean;
  failures: GateFailure[];
  checked_metrics: string[];
};

export type EvaluationReport = {
  result_id: string;
  dataset_name: string;
  dataset_version: string;
  target_url: string;
  git_sha: string;
  judge_name: string;
  judge_version: string;
  started_at?: string | null;
  finished_at?: string | null;
  concurrency?: number;
  aggregate: Record<string, number>;
  judge_aggregate: Record<string, number>;
  latency: Record<string, number>;
  cases: CaseResult[];
  passed: boolean;
  gate?: GateReport | null;
};

export type TrendPoint = {
  run_id: string;
  created_at: string | null;
  dataset_name: string;
  dataset_version: string;
  metric: string;
  value: number;
};

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, init);
  if (!response.ok) {
    let detail = `API returned ${response.status}`;
    try {
      const body = await response.json();
      if (body && typeof body.detail === "string") detail = body.detail;
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export async function checkHealth(signal?: AbortSignal): Promise<boolean> {
  try {
    const res = await fetch(`${API_URL}/health`, { signal });
    return res.ok;
  } catch {
    return false;
  }
}

export async function listRuns(limit = 50, signal?: AbortSignal): Promise<RunSummary[]> {
  const data = await fetchJSON<{ items: RunSummary[] }>(
    `/v1/evaluations?limit=${limit}`,
    { signal },
  );
  return data.items || [];
}

export async function getRun(runId: string, signal?: AbortSignal): Promise<EvaluationReport> {
  return fetchJSON<EvaluationReport>(`/v1/evaluations/${encodeURIComponent(runId)}`, { signal });
}

export async function getTrends(
  datasetName?: string,
  limit = 50,
  signal?: AbortSignal,
): Promise<TrendPoint[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (datasetName) params.set("dataset_name", datasetName);
  const data = await fetchJSON<{ items: TrendPoint[] }>(`/v1/metrics/trends?${params}`, {
    signal,
  });
  return data.items || [];
}

export type RunEvaluationRequest = {
  target_url?: string;
  judge_mode?: string;
  concurrency?: number;
  store?: boolean;
  gate?: boolean;
  dataset_path?: string;
};

export type RunEvaluationResponse = {
  run_id: string;
  stored: boolean;
  result: EvaluationReport;
  gate: GateReport | null;
};

export async function runEvaluation(
  body: RunEvaluationRequest,
  signal?: AbortSignal,
): Promise<RunEvaluationResponse> {
  return fetchJSON<RunEvaluationResponse>("/v1/evaluations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}
