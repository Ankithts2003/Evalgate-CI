# Script labels: demo-rag-lexical-judge v1.0

Do not quote this file as a calibrated judge or as a kappa. The labels were written by a script on demo RAG outputs.

- Judge: `lexical` / `v1`
- Labels: 80

## Score agreement

| Metric | N | MAE | RMSE | Within 0.1 | 1dp agreement | Pearson | Spearman | Human mean | Judge mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| correctness | 80 | 0.0743 | 0.0833 | 0.825 | 0.287 | 0.9940 | 0.6943 | 0.8000 | 0.7593 |
| faithfulness | 80 | 0.0552 | 0.1204 | 0.787 | 0.787 | 0.9636 | 0.7832 | 0.8000 | 0.7448 |
| relevance | 80 | 0.3786 | 0.5167 | 0.200 | 0.200 | -0.1141 | -0.0212 | 0.8000 | 0.7449 |

## Verdict agreement

- Accuracy: 0.9750
- Cohen's kappa: 0.9254
- Confusion: TP=62, FP=0, TN=16, FN=2

## Notes

- Scores are rubric labels on live demo-RAG answers, not copies of the judge.
- Correctness is exact fact-substring coverage. Faithfulness is the share of answer sentences found in retrieved context. Relevance is question-term overlap.
- Sixteen answerable outputs were replaced with a non-answer so the negative class is real.
- Script labels on demo RAG outputs. This is not a human calibration and does not transfer to an LLM judge.
