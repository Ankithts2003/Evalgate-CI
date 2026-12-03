# EvalGate CI

EvalGate CI is a modular regression-testing toolkit for RAG applications. It runs a curated golden dataset against any HTTP RAG endpoint, computes deterministic retrieval/answer metrics, optionally adds an LLM judge, persists run history, and gates changes through absolute thresholds plus baseline regression limits.

## Architecture

```text
┌──────────────────┐      ┌──────────────────┐      ┌──────────────────┐
│ Golden dataset   │─────▶│ Evaluation runner│─────▶│ Target RAG HTTP  │
│ YAML/JSON/JSONL  │      │ + metrics + judge│      │ /query endpoint  │
└──────────────────┘      └────────┬─────────┘      └──────────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │ Gate policy + baseline diff │
                    └──────────────┬──────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              ▼                    ▼                    ▼
       JSON/Markdown         API/PostgreSQL          Dashboard
       reports               + Redis judge cache     run explorer
```

### Packages

- `evalgate_core`: schemas, dataset loading, BM25-independent metrics, deterministic/OpenAI-compatible judges, Redis/in-memory judge cache, gate policy, reports, runner, and storage repository.
- `evalgate_demo`: bundled policy-document RAG app used as the CI test subject. It exposes `/health`, `/ingest`, `/query`, and `/reset`.
- `evalgate_api`: FastAPI service for storing runs, listing history, fetching reports, and serving metric trends.
- `evalgate_cli`: `evalgate` command-line entry point for local evaluation, dataset validation, demo service, and API service.
- `dashboard`: minimal Next.js run explorer.
- `.github/workflows/evalgate-ci.yml`: starts the demo RAG service, runs the golden gate, uploads artifacts, and comments on PRs.

## Quick start

### Python evaluation

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .[dev]
```

If the `evalgate` console script is unavailable on your shell, use `python -m evalgate_cli` with the same arguments (for example, `python -m evalgate_cli evaluate ...`).

Start the bundled demo RAG app:

```bash
evalgate demo-rag --host 127.0.0.1 --port 8001
```

In another terminal, run the golden dataset:

```bash
evalgate evaluate \
  --dataset datasets/golden/golden-qa.yaml \
  --target-url http://127.0.0.1:8001 \
  --baseline evals/baselines/golden-qa.json \
  --policy config/policy.yaml \
  --gate \
  --output evals/results/local.json
```

The command writes:

- `evals/results/local.json` — machine-readable `EvaluationResult`
- `evals/results/local.md` — human-readable report

Exit code is non-zero when `--gate` is enabled and the gate fails.

### API and dashboard

```bash
evalgate serve --host 0.0.0.0 --port 8000
```

Submit an evaluation:

```bash
curl -X POST http://localhost:8000/v1/evaluations \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_path": "golden/golden-qa.yaml",
    "target_url": "http://127.0.0.1:8001",
    "judge_mode": "deterministic",
    "store": true,
    "gate": true
  }'
```

List and inspect runs:

```bash
curl http://localhost:8000/v1/evaluations?limit=20
curl http://localhost:8000/v1/evaluations/<run-id>
curl "http://localhost:8000/v1/metrics/trends?dataset_name=people-operations-golden&metric=judge_correctness"
```

Run the dashboard:

```bash
cd dashboard
npm install
cp .env.example .env.local
npm run dev
```

### Docker Compose

```bash
docker compose up --build
```

Services:

- `demo-rag` on `http://localhost:8001`
- `api` on `http://localhost:8000`
- `postgres` for run history
- `redis` for optional judge-result caching

## Dataset format

Golden datasets are YAML by default, with JSON and JSONL also supported.

```yaml
name: people-operations-golden
version: "1.0"
cases:
  - id: stable-case-id
    question: What is the annual home office stipend?
    expected_answer: $500
    expected_facts:
      - home office stipend is $500
    expected_sources:
      - remote-work-policy
    forbidden_phrases:
      - I don't have enough evidence
    tags: [workplace]
    params:
      top_k: 5
    unanswerable: false
```

Target RAG endpoints must accept `POST /query` by default and return JSON compatible with `RagResponse`:

```json
{
  "answer": "...",
  "contexts": [
    {"id": "chunk-1", "text": "...", "score": 1.2, "source_id": "remote-work-policy"}
  ],
  "sources": ["remote-work-policy"],
  "model_version": "model-name",
  "prompt_version": "prompt-version",
  "latency_ms": 42.5
}
```

Use `EVALGATE_RAG_QUERY_PATH` if the target uses a different path.

## Metrics and judge

Deterministic metrics include:

- answer presence and expected-fact coverage
- context fact recall
- token overlap against expected answers
- context support / unsupported-sentence proxy
- query relevance
- refusal correctness for unanswerable cases
- forbidden phrase score
- expected-source recall
- latency and context count

The default `deterministic` judge is local, free, and stable. For semantic evaluation, set:

```bash
EVALGATE_JUDGE_MODE=openai
EVALGATE_JUDGE_API_KEY=...
EVALGATE_JUDGE_MODEL=gpt-4o-mini
```

or provide `OPENAI_API_KEY`. Judge calls are cached by case, response, and judge version when Redis is configured; otherwise an in-memory cache is used for the process lifetime.

## Gate policy

`config/policy.yaml` supports:

- `min_scores`: absolute aggregate thresholds
- `max_regression`: allowed drop versus a baseline run
- `fail_on_case_errors`: fail when cases error or fail case-level checks

Example:

```yaml
min_scores:
  judge_correctness: 0.55
max_regression:
  judge_correctness: 0.08
fail_on_case_errors: true
```

Metric names are the deterministic metric names plus `judge_correctness`, `judge_faithfulness`, and `judge_relevance` for judge aggregates.

## CI behavior

The GitHub Actions workflow:

1. Installs the package with dev dependencies.
2. Starts `evalgate demo-rag` on port `8001`.
3. Runs `evalgate evaluate` against `datasets/golden/golden-qa.yaml`.
4. Compares the candidate with `evals/baselines/golden-qa.json`.
5. Applies `config/policy.yaml`.
6. Uploads JSON/Markdown artifacts.
7. Upserts a PR comment with the markdown report.

The job fails when `--gate` is enabled and the gate fails.

To refresh the baseline after an intentional improvement:

```bash
evalgate evaluate \
  --dataset datasets/golden/golden-qa.yaml \
  --target-url http://127.0.0.1:8001 \
  --baseline evals/baselines/golden-qa.json \
  --policy config/policy.yaml \
  --gate \
  --update-baseline \
  --output evals/results/new-baseline.json
```

Then commit `evals/baselines/golden-qa.json`.

## Operational notes

- Pin model, prompt, chunking, and judge versions in run metadata. Historical comparisons are only meaningful when those versions are recorded.
- The deterministic judge is intentionally conservative; use an LLM judge for semantic quality, but expect cost and variance. Keep `temperature=0`, cache judgments, and allow regression margins.
- Treat `context_support` as a support heuristic, not a calibrated hallucination rate.
- Include unanswerable, ambiguous, and multi-hop cases in real golden datasets.
- Start with a small CI dataset; run larger suites nightly or on demand.
