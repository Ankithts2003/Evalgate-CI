# EvalGate CI

EvalGate CI is a modular regression-testing toolkit for RAG applications. It runs a curated golden dataset against any HTTP RAG endpoint, computes deterministic retrieval/answer metrics, optionally adds an LLM judge and rubric scoring, persists run history with dataset hashes and token/cost telemetry, and gates changes through absolute thresholds plus baseline regression limits.

Every score in this repository is from the bundled demo RAG, an extractive app in this repo. There are no production-RAG results here.

**Portfolio direction:** keep this repo as the checker. Put a real public-docs RAG in a **separate** repository (see sibling scaffold `python-docs-rag`), install EvalGate from Git in that repo’s Actions, and treat resume claims as coming from retrieval tables / PR bot comments — not from more core features.

### Use EvalGate from another repo

```bash
pip install "git+https://github.com/Ankithts2003/Evalgate-CI.git@main"
```

- Reusable workflow: `.github/workflows/reusable-evalgate.yml`
- Composite setup action: `.github/actions/setup-evalgate`
- Copy-paste starter: `examples/external-repo-workflow.yml`
- Demo PASS/FAIL PR recipes (answer-step code changes): `examples/demo-prs/`
- Retrieval-only chunk × top-k sweep (no LLM): `python scripts/measure_retrieval_sweep.py` → `evals/examples/retrieval-sweep.md`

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

- `evalgate_core`: schemas, dataset loading/hashing, deterministic metrics, deterministic/OpenAI-compatible judges, rubric scoring, Redis/in-memory judge cache, gate policy, reports, runner, calibration, and storage repository.
- `evalgate_demo`: bundled policy-document RAG app used as the CI test subject. It exposes `/health`, `/ingest`, `/query`, and `/reset`.
- `evalgate_api`: FastAPI service for storing runs, listing history, fetching reports, serving metric trends, and running judge calibration.
- `evalgate_cli`: `evalgate` command-line entry point for local evaluation, dataset validation, calibration, demo service, and API service.
- `dashboard`: Next.js run explorer with trends, case drilldown, gate failures, latency, usage/cost, and run-evaluation UI.
- `.github/workflows/evalgate-ci.yml`: runs the golden gate on PRs, uploads artifacts, and comments on PRs.
- `.github/workflows/evalgate-baseline.yml`: manual workflow that replaces the pinned baseline only after someone types `update-baseline`.

## 5-minute quickstart

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .[dev]
```

### Windows commands (no Python typing)

After the venv install above, open CMD in the repo root and run:

```bat
start-company-rag.cmd
check-rag.cmd http://127.0.0.1:8002
stop-services.cmd
```

| Command | Meaning |
|---------|---------|
| `start-demo-rag.cmd` | Small practice RAG on port `8001` |
| `start-company-rag.cmd` | Larger company practice RAG on port `8002` |
| `check-rag.cmd <url>` | Score that RAG → PASS/FAIL + `evals\results\check-rag.md` |
| `stop-services.cmd` | Stop local RAG/API/dashboard ports |
| `start-api.cmd` / `start-dashboard.cmd` | Optional UI stack |

`EvalGate.cmd` only prints this help. `.cmd` files are Windows scripts that wrap the tool so end users do not need Python commands.

If the `evalgate` console script is unavailable on your shell, use `python -m evalgate_cli` with the same arguments.

Start the bundled demo RAG app:

```bash
evalgate demo-rag --host 127.0.0.1 --port 8001
```

In another terminal, run the golden dataset with gating:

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

## API and dashboard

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

Run judge calibration against human labels:

```bash
curl -X POST http://localhost:8000/v1/calibrations \
  -H "Content-Type: application/json" \
  -d '{"labels_path": "calibration/judge-calibration.example.yaml"}'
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
    expected_format: text        # text | json | json_object | list | regex:<pattern> | choice:a|b | min_length:N | max_length:N
    rubric:                       # optional LLM-judge rubric criteria
      - id: correctness
        description: Answer states the correct stipend amount.
        weight: 2.0
      - id: grounded
        description: Answer is supported by retrieved policy text.
        weight: 1.0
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
  "latency_ms": 42.5,
  "usage": {
    "prompt_tokens": 120,
    "completion_tokens": 40,
    "total_tokens": 160,
    "cost_usd": 0.00012
  }
}
```

Use `EVALGATE_RAG_QUERY_PATH` if the target uses a different path.

## Metrics and judge

Deterministic metrics include:

- `answer_presence`
- `answer_fact_coverage`
- `context_fact_recall`
- `answer_overlap` / `answer_token_f1` / `lexical_similarity` — token overlap, not embeddings
- `exact_match` when `expected_answer` is provided
- `semantic_similarity` — present only when the target reports an embedding score in `metadata`, or when `EVALGATE_EMBEDDINGS=1` and `sentence-transformers` is installed (`pip install -e .[embeddings]`, model `all-MiniLM-L6-v2` by default)
- `context_support` heuristic and explicit `unsupported_claim_rate`
- `query_relevance`
- `refusal_correctness` for unanswerable cases
- `forbidden_phrase_score`
- `source_recall`, `citation_recall`, and `citation_precision`
- `format_valid` for `expected_format` checks
- `rubric_score` when the judge returns rubric scores
- `latency_ms` and `context_count`

The default `deterministic` judge is local, free, and stable. For semantic evaluation, set:

```bash
EVALGATE_JUDGE_MODE=openai
EVALGATE_JUDGE_API_KEY=...
EVALGATE_JUDGE_MODEL=gpt-4o-mini
```

or provide `OPENAI_API_KEY`. The default judge temperature is `0`. If you raise `EVALGATE_JUDGE_TEMPERATURE`, set `EVALGATE_JUDGE_SAMPLES` to 3 or more so the stored score is an average. Judge calls are cached by case, response, and judge version when Redis is configured; otherwise an in-memory cache is used for the process lifetime. If `EVALGATE_JUDGE_INPUT_PRICE_PER_1M` / `EVALGATE_JUDGE_OUTPUT_PRICE_PER_1M` are set, judge token usage is converted into `cost_usd`.

## Judge calibration

Calibration measures agreement between judge scores and human labels. Labels live under `datasets/calibration/`; the bundled `judge-calibration.example.yaml` is a format example, not a substitute for real human review.

```yaml
name: judge-calibration-demo
version: "1.0"
judge_name: lexical
judge_version: v1
labels:
  - id: stipend-good
    question: What is the annual home office stipend?
    answer: The annual home office stipend is $500.
    human_scores:
      correctness: 1.0
      faithfulness: 1.0
      relevance: 1.0
    judge_scores:
      correctness: 0.95
      faithfulness: 1.0
      relevance: 1.0
    human_verdict: true
    judge_verdict: true
```

Run calibration locally:

```bash
evalgate calibrate \
  datasets/calibration/judge-calibration.example.yaml \
  --output evals/calibration/latest.json
```

Reports include MAE, RMSE, within-tolerance rate, rounded agreement, Pearson/Spearman correlation, verdict accuracy, and Cohen's kappa. Sets under 50 labels, a shared judge/target model family, and temperature above 0 with fewer than 3 samples are called out in the report notes.

`datasets/calibration/demo-rag-script-labels.yaml` was written by `scripts/record_demo_evidence.py` on the demo RAG's own outputs. Those are script labels, and they are not a calibration result. Do not quote a kappa or call the judge calibrated from that file. `judge_relevance` is not gated. A hand-labeled set of about 50 outputs, and an OpenAI-judge comparison against it, are still to do.

## Cost and usage tracking

Runs aggregate token usage and cost when providers report it:

- `usage.target_*` — prompt/completion/total tokens from the target RAG response.
- `usage.judge_*` — prompt/completion/total tokens from the judge.
- `usage.total_*` — combined totals.
- `cost.target_cost_usd`, `cost.judge_cost_usd`, `cost.total_cost_usd`.

To estimate cost from token counts, set per-1M-token prices:

```bash
EVALGATE_RAG_INPUT_PRICE_PER_1M=0.15
EVALGATE_RAG_OUTPUT_PRICE_PER_1M=0.60
EVALGATE_JUDGE_INPUT_PRICE_PER_1M=0.15
EVALGATE_JUDGE_OUTPUT_PRICE_PER_1M=0.60
```

Targets can also report `usage.cost_usd` directly; EvalGate will not overwrite a reported cost.

## Dataset versioning and reproducibility

Every evaluation computes a content-addressed `dataset_hash` (`sha256:...`) from the canonical dataset payload and stores it on the result and run record. Manual `name`/`version` remain useful for readability, but the hash detects content drift even when the version string is unchanged.

To require baseline comparisons to use identical dataset content, enable:

```yaml
require_same_dataset_hash: true
```

in `config/policy.yaml`.

## Gate policy

`config/policy.yaml` supports:

- `min_scores`: absolute aggregate thresholds
- `hard_floors`: absolute floors that are not part of the baseline file and are not moved by a baseline update
- `max_regression`: allowed drop versus the pinned baseline
- `statistics`: paired bootstrap (`resamples`, `confidence`, `seed`). When both runs have case scores, the verdict is fail if the lower bound of the drop is above `max_regression`, pass if the upper bound is below it, and inconclusive when the allowance sits inside the interval. Without case scores, the gate uses the aggregate point estimate.
- `on_inconclusive`: `warn`, `fail`, or `require_review`. The default is `warn`.
- `fail_on_case_errors`: fail when cases error or fail case-level checks
- `require_same_dataset_hash`: fail when the baseline dataset hash differs or is unavailable

Example:

```yaml
min_scores:
  judge_correctness: 0.55
max_regression:
  judge_correctness: 0.08
fail_on_case_errors: true
```

Metric names are the deterministic metric names plus `judge_correctness`, `judge_faithfulness`, and optional `judge_rubric_score`. `judge_relevance` is reported and is not gated. `fail_on_case_errors` counts request failures, not ordinary metric misses.

## CI behavior

The PR workflow:

1. Installs the package with dev dependencies.
2. Starts `evalgate demo-rag` on port `8001`.
3. Runs `evalgate evaluate` against `datasets/golden/golden-qa.yaml`.
4. Compares the candidate with `evals/baselines/golden-qa.json`.
5. Applies `config/policy.yaml`.
6. Uploads JSON/Markdown artifacts.
7. Upserts a PR comment with the markdown report.

The job fails when `--gate` is enabled and the verdict is fail. An inconclusive verdict blocks the job only when `on_inconclusive` is `fail`. The default is `warn`: the report lists the inconclusive metrics and the job stays green. `require_review` also leaves the job green and labels the report for a person. It does not open a GitHub review request.

`warn` is the default because, on this 88-case set, Ollama `llama3.1` at temperature 0.7 was inconclusive on every A/A comparison. `fail` would have blocked those unchanged runs. A team with a deterministic target, or a larger set, can set `fail` when an unresolved interval should stop the merge. Updating the pinned baseline still requires a pass. An inconclusive run cannot rewrite it.

The baseline in `evals/baselines/golden-qa.json` is a pinned reference. Pushes to `main` do not refresh it. Replacing it is a reviewed change: run the command below, then commit the file, or run the `evalgate-baseline` workflow and type `update-baseline` in the confirmation input. The workflow still refuses to publish a result that fails the gate. `hard_floors` in `config/policy.yaml` stay put either way, so a slow slide cannot be absorbed by updating the baseline alone.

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

Then commit `evals/baselines/golden-qa.json`. `--update-baseline` refuses to write the file when the gate does not pass, including when the verdict is inconclusive.

## Measured on the bundled demo

These numbers are from `evalgate demo-rag`, the extractive app in this repo. They are not results from an external RAG system.

The answer step copies up to three sentences with the most question-term overlap. It does not write a new answer. Top-k 5 and top-k 3 both rerank a pool of eight chunks and then keep five or three. On this corpus those two extra chunks add no expected source and no expected fact, so every gated metric stays put, not only fact coverage.

The golden set has 88 cases and 27 document clusters. A regression passes when the 95% upper bound of the drop is below the allowance, fails when the lower bound is above it, and is inconclusive when the allowance sits inside the interval.

| Metric | Baseline | N |
| --- | ---: | --- |
| answer presence | 1.000 | 88 |
| answer fact coverage | 0.852 | 88 |
| context fact recall | 0.858 | 88 |
| context support | 0.943 | 88 |
| refusal correctness | 0.818 | mean over all 88; mixes the two rates below |
| false refusal rate | 0.158 | 12 of 76 answerable cases |
| missed refusal rate | 0.333 | 4 of 12 unanswerable cases |
| forbidden phrase score | 0.864 | 88 |
| source recall | 0.858 | 88 |
| judge correctness | 0.806 | 88 |
| judge faithfulness | 0.943 | 88 |

Refusal correctness at 0.818 mixes two different failures. The false-refusal rate is 0.158: 12 of 76 answerable questions were refused, about 16% over-refusal. The missed-refusal rate is 0.333: 4 of 12 unanswerable questions were answered anyway. Each rate is the mean over its own cases, so the headline 0.818 is not either of them. Sixteen cases miss a case-level check. Intervals resample 27 document clusters.

Five identical repeats of this deterministic demo all score 0.852 and the gate passes. That does not estimate a stochastic false-positive rate.

A stochastic false-positive rate is not reported. An Ollama `llama3.1` run at temperature 0.7, on the same BM25 retriever, was too small a sample to quote. The log is in `evals/examples/stochastic-aa.md`. Absolute floors were left off on that run, because those floors are tuned to the extractive demo.

Top-k 5 to 3, and turning the reranker off, match the baseline on all nine gated metrics. The intervals are 0.000 to 0.000 and the verdict on each regression check is pass.

Top-k 1 does move retrieval. Source recall falls from 0.858 to 0.835 (drop 0.023, interval 0.000 to 0.061). Fact coverage falls from 0.852 to 0.835 (drop 0.017, interval 0.000 to 0.042). Both upper bounds are under the 0.08 allowance, so the verdict is pass. The gate is not hiding a source-recall failure. Context support rises (drop −0.044), because a single chunk leaves fewer unsupported sentences. Smaller chunks move fact coverage by 0.006 and source recall by 0.011, and every upper bound stays under its allowance. Full rows are in `evals/examples/sensitivity.md`.

The weak prompt fails. Fact coverage falls to 0.136 (drop 0.716, interval 0.603 to 0.796). Context support, judge correctness, and judge faithfulness fail with it. Refusal on that run is inconclusive: drop −0.045, interval −0.147 to 0.090, allowance 0.06.

The allowances are tighter than this set can resolve for a sparse failure. Fact coverage, context fact recall, and source recall allow a drop of 0.08, but zeroing cases one document at a time does not clear that allowance until 11 cases are zero, a mean drop of 0.125 (lower bound 0.082). Refusal and forbidden-phrase allow 0.06 and clear it at 10 cases, a mean drop of 0.114 (lower bound 0.069). A smaller sparse drop stays a pass when its upper bound is under the allowance, as top-k 1 did, or comes out inconclusive when the interval covers the allowance. A uniform drop on every case has a zero-width interval, so any uniform drop above the allowance fails. The allowances stay at 0.08 and 0.06. They are the drops the policy wants to police. Raising them to the detection floor would stop treating a drop of 0.08 as a concern.

The gap from the 0.125 floor down to a drop of about 0.09 is about 0.04 of interval margin at 27 clusters. Cluster-bootstrap width scales roughly with 1/sqrt(clusters). Shrinking that margin by about 4× needs on the order of 500 document clusters. At the current density of about three cases per document, that is roughly 1,600 cases. This is a scaling sketch from one observed margin, not a simulated power curve.

## Dashboard

The person using the dashboard is an engineer whose pull request just failed the gate. The question on every screen is what broke, and why. The previous layout led with trends, latency, and a flat metric list, so the verdict and the cases that moved were easy to miss.

The run view now opens with a text-and-icon verdict: pass, fail, or inconclusive. Inconclusive means the allowance sits inside the interval, and it is drawn separately from a failure. Under that, the metrics that moved are sorted with fails first. Diff lists cases that flipped from pass to fail. A case shows the question, expected answer, output, retrieved sources, judge rationale, and rubric scores. Trends, calibration, and cost are separate tabs. The URL keeps `run`, `view`, and `case`. Keys 1–6 switch screens, and `/` focuses case search. Pass, fail, and inconclusive each use an icon and a word. The theme toggle switches light and dark. A colleague click-through has not been run, so this README does not report usability findings. There is no public screenshot yet.

## Operational notes

- Pin model, prompt, chunking, judge, and dataset versions in run metadata. Historical comparisons are only meaningful when those versions are recorded; `dataset_hash` adds a content check.
- The deterministic judge is lexical. Use an LLM judge for semantic quality, but expect cost and variance. Keep temperature at 0, or average `EVALGATE_JUDGE_SAMPLES` when temperature is above 0. If the judge and the target are the same model family, record both model names on the calibration file; the report calls out that same-family agreement is an upper bound.
- `lexical_similarity` is token overlap. `semantic_similarity` is omitted unless an embedding score is actually available. Treat `context_support` / `unsupported_claim_rate` as support heuristics, not calibrated hallucination rates.
- The bundled golden set has 88 cases. Paraphrases, multi-hop questions, and near-miss documents keep the demo off a perfect score. The bootstrap resamples document clusters.
- Do not let a passing run rewrite the baseline automatically. Pin it, and keep `hard_floors` below the moving reference.
