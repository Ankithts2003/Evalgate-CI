# Demo RAG sensitivity

Dataset: people-operations-golden v2.1, 88 cases.
Target: bundled extractive demo RAG. These numbers are not from an external system.

The answer step copies up to three sentences with the most question-term overlap from the retrieved chunks. It does not write a new answer. Top-k 5 and top-k 3 both rerank a pool of eight chunks and then keep five or three. Fact coverage stays flat when those three sentences already sit in the first three chunks. Source recall and context fact recall can still move, because they score the retrieved set rather than the copied sentences.

A regression passes when the 95% upper bound of the drop is below the allowance, fails when the lower bound is above it, and is inconclusive when the allowance sits inside the interval.

## Operating point

| Metric | Value | N |
| --- | ---: | ---: |
| answer_presence | 1.000 | 88 |
| answer_fact_coverage | 0.852 | 88 |
| context_fact_recall | 0.858 | 88 |
| context_support | 0.943 | 88 |
| refusal_correctness | 0.818 | 12 unanswerable; mean is over 88 |
| forbidden_phrase_score | 0.864 | 88 |
| source_recall | 0.858 | 88 |
| judge_correctness | 0.806 | 88 |
| judge_faithfulness | 0.943 | 88 |

Unanswerable cases refused correctly: 8 of 12. Answerable cases that refused anyway: 12.
Self-gate against this run: PASS.
Case-level check misses: 16.

## A/A repeats

Five evaluations of the same deterministic demo. Matching scores cannot show the false-positive rate of a stochastic model.

| Repeat | Fact coverage | Gate |
| ---: | ---: | --- |
| 1 | 0.852 | PASS |
| 2 | 0.852 | PASS |
| 3 | 0.852 | PASS |
| 4 | 0.852 | PASS |
| 5 | 0.852 | PASS |

## Degradations

Every gated metric is listed. `answer_presence` has a minimum and a hard floor, and no regression allowance.

### none

Gate: PASS.

| Metric | Value | Drop | 95% interval | Allowance | N | Verdict |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| answer_presence | 1.000 |  |  |  | 88 | not regression-gated |
| answer_fact_coverage | 0.852 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| context_fact_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| context_support | 0.943 | 0.000 | 0.000 to 0.000 | 0.10 | 88 | pass |
| refusal_correctness | 0.818 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| forbidden_phrase_score | 0.864 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| source_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| judge_correctness | 0.806 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| judge_faithfulness | 0.943 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |

### top-k-3

Gate: PASS.

| Metric | Value | Drop | 95% interval | Allowance | N | Verdict |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| answer_presence | 1.000 |  |  |  | 88 | not regression-gated |
| answer_fact_coverage | 0.852 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| context_fact_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| context_support | 0.943 | 0.000 | 0.000 to 0.000 | 0.10 | 88 | pass |
| refusal_correctness | 0.818 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| forbidden_phrase_score | 0.864 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| source_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| judge_correctness | 0.806 | 0.000 | -0.000 to 0.000 | 0.08 | 88 | pass |
| judge_faithfulness | 0.943 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |

### top-k-1

Gate: PASS.

| Metric | Value | Drop | 95% interval | Allowance | N | Verdict |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| answer_presence | 1.000 |  |  |  | 88 | not regression-gated |
| answer_fact_coverage | 0.835 | 0.017 | 0.000 to 0.042 | 0.08 | 88 | pass |
| context_fact_recall | 0.835 | 0.023 | 0.000 to 0.061 | 0.08 | 88 | pass |
| context_support | 0.987 | -0.044 | -0.081 to -0.011 | 0.10 | 88 | pass |
| refusal_correctness | 0.818 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| forbidden_phrase_score | 0.864 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| source_recall | 0.835 | 0.023 | 0.000 to 0.061 | 0.08 | 88 | pass |
| judge_correctness | 0.804 | 0.001 | -0.011 to 0.020 | 0.08 | 88 | pass |
| judge_faithfulness | 0.987 | -0.044 | -0.081 to -0.011 | 0.08 | 88 | pass |

### small-chunks

Gate: PASS.

| Metric | Value | Drop | 95% interval | Allowance | N | Verdict |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| answer_presence | 1.000 |  |  |  | 88 | not regression-gated |
| answer_fact_coverage | 0.847 | 0.006 | -0.015 to 0.036 | 0.08 | 88 | pass |
| context_fact_recall | 0.847 | 0.011 | 0.000 to 0.039 | 0.08 | 88 | pass |
| context_support | 0.949 | -0.006 | -0.023 to 0.013 | 0.10 | 88 | pass |
| refusal_correctness | 0.807 | 0.011 | 0.000 to 0.039 | 0.06 | 88 | pass |
| forbidden_phrase_score | 0.852 | 0.011 | 0.000 to 0.039 | 0.06 | 88 | pass |
| source_recall | 0.847 | 0.011 | 0.000 to 0.039 | 0.08 | 88 | pass |
| judge_correctness | 0.802 | 0.004 | -0.007 to 0.025 | 0.08 | 88 | pass |
| judge_faithfulness | 0.949 | -0.006 | -0.023 to 0.013 | 0.08 | 88 | pass |

### no-rerank

Gate: PASS.

| Metric | Value | Drop | 95% interval | Allowance | N | Verdict |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| answer_presence | 1.000 |  |  |  | 88 | not regression-gated |
| answer_fact_coverage | 0.852 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| context_fact_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| context_support | 0.943 | 0.000 | 0.000 to 0.000 | 0.10 | 88 | pass |
| refusal_correctness | 0.818 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| forbidden_phrase_score | 0.864 | 0.000 | 0.000 to 0.000 | 0.06 | 88 | pass |
| source_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| judge_correctness | 0.806 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| judge_faithfulness | 0.943 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |

### weak-prompt

Gate: FAIL.
Failures: answer_fact_coverage (absolute), answer_fact_coverage (hard_floor), answer_fact_coverage (cluster_bootstrap), context_support (absolute), context_support (cluster_bootstrap), judge_correctness (absolute), judge_correctness (cluster_bootstrap), judge_faithfulness (absolute), judge_faithfulness (cluster_bootstrap).

| Metric | Value | Drop | 95% interval | Allowance | N | Verdict |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| answer_presence | 1.000 |  |  |  | 88 | not regression-gated |
| answer_fact_coverage | 0.136 | 0.716 | 0.603 to 0.796 | 0.08 | 88 | fail |
| context_fact_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| context_support | 0.000 | 0.943 | 0.911 to 0.972 | 0.10 | 88 | fail |
| refusal_correctness | 0.864 | -0.045 | -0.147 to 0.090 | 0.06 | 88 | inconclusive |
| forbidden_phrase_score | 1.000 | -0.136 | -0.208 to -0.056 | 0.06 | 88 | pass |
| source_recall | 0.858 | 0.000 | 0.000 to 0.000 | 0.08 | 88 | pass |
| judge_correctness | 0.123 | 0.683 | 0.617 to 0.732 | 0.08 | 88 | fail |
| judge_faithfulness | 0.000 | 0.943 | 0.911 to 0.972 | 0.08 | 88 | fail |

## Minimum effect this set can call a fail

Cases are set to 0 one document cluster at a time. The row is the smallest such change whose 95% lower bound clears the allowance. A uniform drop on every case has a zero-width interval, so any uniform drop above the allowance fails; the table is the harder case, where only some documents move.

| Metric | Allowance | Smallest detected change |
| --- | ---: | --- |
| answer_fact_coverage | 0.08 | 11 cases to 0 (mean drop 0.125, lower bound 0.082) |
| context_fact_recall | 0.08 | 11 cases to 0 (mean drop 0.125, lower bound 0.082) |
| context_support | 0.10 | 14 cases to 0 (mean drop 0.142, lower bound 0.113) |
| refusal_correctness | 0.06 | 10 cases to 0 (mean drop 0.114, lower bound 0.069) |
| forbidden_phrase_score | 0.06 | 10 cases to 0 (mean drop 0.114, lower bound 0.069) |
| source_recall | 0.08 | 11 cases to 0 (mean drop 0.125, lower bound 0.082) |
| judge_correctness | 0.08 | 12 cases to 0 (mean drop 0.126, lower bound 0.088) |
| judge_faithfulness | 0.08 | 12 cases to 0 (mean drop 0.119, lower bound 0.083) |

The allowances of 0.08 and 0.06 sit below these floors. A sparse drop between the allowance and the floor is a pass or inconclusive, depending on whether the upper bound clears the allowance. The README keeps the allowances and sketches how many more document clusters would bring a drop of about 0.09 into reach.

Intervals resample document clusters. Cases that share an expected source are not treated as independent.
`judge_relevance` is not gated.
