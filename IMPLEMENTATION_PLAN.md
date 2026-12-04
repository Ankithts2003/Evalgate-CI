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
- [x] Lexical-judge calibration on 80 demo-RAG outputs produced by `scripts/record_demo_evidence.py`: verdict accuracy 0.975, Cohen's kappa 0.925, correctness MAE 0.074. The labels are script-produced on the demo's own outputs, so the agreement is circular. Relevance is not gated. A hand-labeled kappa is not in this repo.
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
- [ ] Dedicated external RAG adapter example beyond the bundled demo.

## Verification snapshot

- `python -m ruff check .` — clean.
- `python -m pytest -q` — passing.
- `python -m compileall` — clean.
- Demo RAG on the 64-case golden set — fact coverage, context fact recall, source recall, and refusal correctness all 1.000. Gate passes against the pinned baseline.
- Weak-prompt demo — fact coverage 0.852 to 0.136, cluster-bootstrap 95% interval [0.603, 0.796], gate FAIL. Report in `evals/examples/weak-prompt-regression.md`. Full metric tables are in `evals/examples/sensitivity.md`.
- Lexical judge calibration on 80 labels — kappa 0.925. Report in `evals/examples/lexical-judge-calibration.md`.
- Dashboard TypeScript changes are type-checked during `npm run build`/`lint` when run.
