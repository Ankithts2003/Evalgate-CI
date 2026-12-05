# Northstar Company RAG

Complex multi-department company knowledge RAG for manual EvalGate testing.

## Path

```text
C:\Users\bhara\anki\Evalgate-CI\company_rag
```

## What it includes

- People Ops, Workplace, Finance, Legal, Security, Engineering, Sales, IT, Facilities
- Golden-qa-compatible source ids (so the existing dataset still works)
- Draft / deprecated distractor docs that retrieval must down-rank
- Department-boosted BM25 + extractive answers
- Default port **8002** (demo RAG stays on 8001)

## Run

From the repo root with the venv active:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m company_rag
```

Health check:

```powershell
Invoke-WebRequest http://127.0.0.1:8002/health
```

## Test with EvalGate

Keep this RAG running, then:

```powershell
python -m evalgate_cli evaluate `
  --dataset datasets/golden/golden-qa.yaml `
  --target-url http://127.0.0.1:8002 `
  --baseline evals/baselines/golden-qa.json `
  --policy config/policy.yaml `
  --gate `
  --output evals/results/company-rag.json
```

Compare against the demo RAG on `:8001` to see how a noisier company KB changes metrics and gate outcomes.
