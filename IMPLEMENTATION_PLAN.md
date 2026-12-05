# EvalGate CI Implementation Plan

This document tracks the work needed to make EvalGate CI credible as a RAG evaluation and regression-gating tool. It is intentionally practical: prioritize features that improve trust, reproducibility, and recruiter/demo value before adding infrastructure.

## Status legend

- `[x]` implemented and verified
- `[~]` partially implemented
- `[ ]` not implemented yet

## 1. Recruiter-facing visibility

- [x] Architecture diagram in README.
- [ ] Public GitHub repository. **Manual step:** user will publish the repo.
- [x] Polished README with a strict "5-minute quickstart".
- [ ] Dashboard screenshots or short GIF.
- [ ] Live demo links for dashboard/API/demo-RAG.
- [ ] Deployment configs for Vercel/Render/Fly.io if live demo is desired.

## 2. CI gating and baseline comparison

- [x] GitHub Actions workflow runs golden evals on PRs.
- [x] Absolute thresholds via `min_scores`.
- [x] Regression limits via `max_regression`.
- [x] PR comment with markdown report.
- [x] Artifact upload for JSON/Markdown reports.
- [x] Baseline comparison via committed baseline JSON and latest stored API run.
- [x] Pinned baseline. The committed JSON updates only through `--update-baseline` or a workflow dispatch that requires the confirmation string `update-baseline`, and only when the gate passes.
- [x] `hard_floors` are checked on every run and are not stored in the baseline artifact.
- [x] Paired bootstrap regression intervals. Fail when the lower bound is above `max_regression`, pass when the upper bound is below it, inconclusive when the allowance sits inside the interval. Runs without case scores still use the point estimate.
- [x] Dataset-hash-aware baseline comparison is on by default via `require_same_dataset_hash`. The API still prefers exact hash matches with a name/version fallback.

## 3. Evaluation metric coverage

- [x] Answer presence.
- [x] Expected-fact coverage.
- [x] Context fact recall.
- [x] Token overlap / `answer_overlap` / `answer_token_f1`.
- [x] `exact_match` when `expected_answer` is provided.
- [x] `lexical_similarity` is the token-overlap metric. `semantic_similarity` is emitted only from target metadata or an optional `sentence-transformers` embedding (`EVALGATE_EMBEDDINGS=1`).
- [x] Context support heuristic plus explicit `unsupported_claim_rate`.
- [x] Query relevance.
- [x] Refusal correctness for unanswerable cases.
- [x] Forbidden phrase score.
- [x] `source_recall`, `citation_recall`, and `citation_precision`.
- [x] `format_valid` for `expected_format` checks (`json`, `json_object`, `list`, `regex`, `choice`, length bounds).
- [x] Rubric-based scoring through `case.rubric` and judge `rubric`/`rubric_score`.
- [x] Latency and context count.
- [x] Optional OpenAI-compatible LLM judge: correctness, faithfulness, relevance, rubric.
- [ ] Optional RAGAS-style metrics behind a feature flag.

## 4. Judge calibration

- [x] Human-labeled calibration dataset format.
- [x] `evalgate calibrate` command.
- [x] Agreement metrics: MAE, RMSE, within-tolerance, rounded agreement, Pearson/Spearman, verdict accuracy, Cohen's kappa.
- [x] Calibration report JSON + Markdown.
- [x] API endpoint `POST /v1/calibrations`.
- [x] Sample calibration labels for the bundled demo.
- [x] Calibration notes for sets under 50 labels, same-family judge/target models, and temperature above 0 with fewer than 3 samples.
- [ ] Hand-labeled calibration. The committed label file is script output on demo RAG answers. Do not quote it as a kappa or as a calibrated judge.
- [ ] LLM-judge calibration on 50 or more labels. The committed file covers the lexical judge only.
- [ ] Dashboard surface for calibration reports.

## 5. Cost and usage tracking

- [x] Token usage fields on RAG responses and judge evaluations.
- [x] Cost fields or pricing-derived `cost_usd`.
- [x] Per-run aggregates: target/judge/total prompt, completion, total tokens and costs.
- [~] Per-model/per-prompt-version breakdown is stored in case metadata but not aggregated separately yet.
- [x] Dashboard/report display for usage and cost when telemetry is non-zero.

## 6. Dataset versioning and reproducibility

- [x] Dataset `name` and manual `version`.
- [x] Content-addressed `dataset_hash` (`sha256:...`) for every evaluated dataset.
- [x] `dataset_hash` stored in results, reports, run records, and summaries.
- [x] Optional policy flag `require_same_dataset_hash` for baseline comparison.
- [ ] Immutable dataset registry or artifact store for long-term reproducibility.

## 7. API, storage, and dashboard

- [x] FastAPI evaluation endpoint.
- [x] SQLite local persistence and PostgreSQL-compatible SQL path.
- [x] Redis/in-memory judge cache.
- [x] Run list/detail endpoints.
- [x] Metric trends endpoint.
- [x] Calibration endpoint.
- [x] Dashboard run explorer, trends, case drilldown, gate failures, latency, usage/cost, and run-evaluation UI.
- [x] Dataset hash display in reports/dashboard.
- [ ] Dashboard display for calibration summaries.

## 8. Documentation and examples

- [x] README architecture and quickstart.
- [x] Dataset format documentation including `expected_format` and `rubric`.
- [x] Gate policy documentation including `require_same_dataset_hash`.
- [x] Calibration guide and sample labels.
- [x] Cost/usage tracking guide and pricing env vars.
- [x] Main-branch baseline workflow documentation.
- [x] Install-from-Git packaging path + reusable workflow / composite action for external repos.
- [x] Example external-repo workflow under `examples/external-repo-workflow.yml`.
- [x] Demo pass/fail PR recipe under `examples/demo-prs/` (open after `gh auth login`).
- [ ] Dedicated LangChain / LlamaIndex adapter (extra; not MVP).
- [ ] Dashboard screenshots or 60-second GIF at top of README (**manual**).

## 9. Portfolio MVP (stop expanding core; prove the checker on real systems)

Minimum viable public story:

1. **External real RAG repo** (not inside EvalGate-CI) — scaffold lives at sibling `python-docs-rag` (public Python docs target). Needs corpus ingest + 50–100 hand-verified golden questions.
2. **Retrieval-only sweep table with intervals** — `scripts/measure_retrieval_sweep.py` → `evals/examples/retrieval-sweep.md`. On the short demo corpus cells tie; re-run on the real RAG for resume claims. Do not declare a winner unless CIs separate.
3. **Passing + failing PRs** with bot comments — use `examples/demo-prs/` answer-step code changes now; repeat later on `python-docs-rag`.
4. **60s GIF** in this README — still outstanding (record fail → flipped cases → case drill-down).

Extras (after MVP): API model cost-vs-quality chart (local models are $0); LangChain adapter; generation sweep only on top 2–3 retrieval cells at temperature 0; separate judge from models under test.

## Verification snapshot

- `python -m ruff check .` — clean.
- `python -m pytest -q` — passing.
- `python -m compileall` — clean.
- Demo RAG on the 88-case golden set — fact coverage 0.852. Tables are in `evals/examples/sensitivity.md`. These are demo RAG numbers.
- Retrieval-only 3×3 sweep on the demo corpus — all cells tie at source_recall / context_fact_recall 0.858; see `evals/examples/retrieval-sweep.md`. Expected on short docs; not a resume claim until re-run on a real corpus.
- Weak-prompt demo — fact coverage 0.852 to 0.136, cluster-bootstrap 95% interval [0.603, 0.796], gate FAIL. Report in `evals/examples/weak-prompt-regression.md`.
- Script labels on demo RAG outputs live in `datasets/calibration/demo-rag-script-labels.yaml`. That file is not a calibration result.
- Dashboard TypeScript changes are type-checked during `npm run build`/`lint` when run.
