# Stochastic A/A

Generator: Ollama `llama3.1:latest` at temperature 0.7.
Retriever: the bundled BM25 demo, top-k 5, rerank on. Same prompt every repeat.
Dataset: people-operations-golden v2.1, 88 cases.
Gate: regression allowances only. Absolute minimums and hard floors are off, so a miss is sampling noise rather than the language model falling short of the extractive demo.
The reference is repeat 1. Later repeats are the candidate.

| Repeat | Gate | Failures | Inconclusive metrics |
| ---: | --- | --- | --- |
| 1 | reference |  |  |
| 2 | INCONCLUSIVE | — | answer_fact_coverage |
| 3 | INCONCLUSIVE | — | answer_fact_coverage |
| 4 | INCONCLUSIVE | — | forbidden_phrase_score |

### Repeat 2

| Metric | Value | Drop | 95% interval | Verdict |
| --- | ---: | ---: | --- | --- |
| answer_fact_coverage | 0.682 | 0.057 | -0.024 to 0.128 | inconclusive |
| context_fact_recall | 0.858 | 0.000 | 0.000 to 0.000 | pass |
| context_support | 0.931 | 0.006 | -0.029 to 0.035 | pass |
| refusal_correctness | 0.807 | 0.011 | 0.000 to 0.034 | pass |
| forbidden_phrase_score | 0.955 | 0.011 | -0.027 to 0.049 | pass |
| source_recall | 0.858 | 0.000 | 0.000 to 0.000 | pass |
| judge_correctness | 0.718 | 0.033 | -0.011 to 0.068 | pass |
| judge_faithfulness | 0.931 | 0.006 | -0.029 to 0.035 | pass |

### Repeat 3

| Metric | Value | Drop | 95% interval | Verdict |
| --- | ---: | ---: | --- | --- |
| answer_fact_coverage | 0.716 | 0.023 | -0.059 to 0.101 | inconclusive |
| context_fact_recall | 0.858 | 0.000 | 0.000 to 0.000 | pass |
| context_support | 0.938 | 0.000 | -0.045 to 0.047 | pass |
| refusal_correctness | 0.795 | 0.023 | 0.000 to 0.058 | pass |
| forbidden_phrase_score | 0.966 | 0.000 | -0.032 to 0.033 | pass |
| source_recall | 0.858 | 0.000 | 0.000 to 0.000 | pass |
| judge_correctness | 0.739 | 0.012 | -0.039 to 0.061 | pass |
| judge_faithfulness | 0.938 | 0.000 | -0.045 to 0.047 | pass |

### Repeat 4

| Metric | Value | Drop | 95% interval | Verdict |
| --- | ---: | ---: | --- | --- |
| answer_fact_coverage | 0.750 | -0.011 | -0.078 to 0.049 | pass |
| context_fact_recall | 0.858 | 0.000 | 0.000 to 0.000 | pass |
| context_support | 0.932 | 0.006 | -0.038 to 0.050 | pass |
| refusal_correctness | 0.807 | 0.011 | 0.000 to 0.037 | pass |
| forbidden_phrase_score | 0.943 | 0.023 | -0.033 to 0.083 | inconclusive |
| source_recall | 0.858 | 0.000 | 0.000 to 0.000 | pass |
| judge_correctness | 0.752 | -0.001 | -0.038 to 0.034 | pass |
| judge_faithfulness | 0.932 | 0.006 | -0.038 to 0.050 | pass |

## Rate

Compared 3 repeat(s) with the first.
Pass: 0. Inconclusive: 3. Fail: 0.
False fails in this sample: 0/3.
Zero fails in three trials has a 95% Clopper-Pearson upper bound of about 0.63. This sample does not establish a low false-fail rate.
A fail here would be a false alarm. An inconclusive verdict means the allowance sits inside the interval.

