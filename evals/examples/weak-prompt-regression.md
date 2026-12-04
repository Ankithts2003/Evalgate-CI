# EvalGate Report: people-operations-golden v2.1

- Target: `http://127.0.0.1:8001`
- Git SHA: `unknown`
- Judge: `lexical` / `v1`
- Dataset hash: `sha256:f98ba98faaf4772af1d5f550a7f43ac0b98b66eac6b67faf98838c905983332e`
- Cases: 88
- Gate: FAIL

## Aggregate metrics

| Metric | Value |
| --- | ---: |
| answer_fact_coverage | 0.1364 |
| answer_overlap | 0.0051 |
| answer_presence | 1.0000 |
| answer_token_f1 | 0.0051 |
| citation_precision | 0.7441 |
| citation_recall | 0.8580 |
| context_count | 1.1136 |
| context_fact_recall | 0.8580 |
| context_support | 0.0000 |
| exact_match | 0.0000 |
| forbidden_phrase_score | 1.0000 |
| format_valid | 1.0000 |
| latency_ms | 0.4731 |
| lexical_similarity | 0.0051 |
| query_relevance | 0.6028 |
| refusal_correctness | 0.8636 |
| rubric_score | 0.1000 |
| source_recall | 0.8580 |
| unsupported_claim_rate | 1.0000 |

## Judge aggregate

| Metric | Value |
| --- | ---: |
| correctness | 0.1229 |
| faithfulness | 0.0000 |
| relevance | 0.6028 |
| rubric_score | 0.1000 |

## Latency

| Metric | ms |
| --- | ---: |
| max | 1.10 |
| mean | 0.47 |
| p50 | 0.42 |
| p95 | 0.87 |

## Regression intervals

| Metric | Drop | CI low | CI high | Allowance | N | Method | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| answer_fact_coverage | 0.7159 | 0.6034 | 0.7957 | 0.0800 | 88 | cluster_bootstrap | fail |
| context_fact_recall | 0.0000 | 0.0000 | 0.0000 | 0.0800 | 88 | cluster_bootstrap | pass |
| context_support | 0.9432 | 0.9107 | 0.9716 | 0.1000 | 88 | cluster_bootstrap | fail |
| forbidden_phrase_score | -0.1364 | -0.2083 | -0.0563 | 0.0600 | 88 | cluster_bootstrap | pass |
| judge_correctness | 0.6826 | 0.6173 | 0.7316 | 0.0800 | 88 | cluster_bootstrap | fail |
| judge_faithfulness | 0.9432 | 0.9107 | 0.9716 | 0.0800 | 88 | cluster_bootstrap | fail |
| refusal_correctness | -0.0455 | -0.1468 | 0.0896 | 0.0600 | 88 | cluster_bootstrap | inconclusive |
| source_recall | 0.0000 | 0.0000 | 0.0000 | 0.0800 | 88 | cluster_bootstrap | pass |

Inconclusive means the allowance sits inside the interval. That is not evidence the change is safe.


## Gate failures

| Metric | Expected | Actual | Baseline |
| --- | --- | ---: | ---: |
| answer_fact_coverage | >= 0.7500 | 0.1364 | 0.8523 |
| answer_fact_coverage | hard floor >= 0.6500 | 0.1364 | 0.8523 |
| answer_fact_coverage | regression <= 0.0800 | 0.7159 [0.6034, 0.7957] | 0.8523 |
| context_support | >= 0.8000 | 0.0000 | 0.9432 |
| context_support | regression <= 0.1000 | 0.9432 [0.9107, 0.9716] | 0.9432 |
| judge_correctness | >= 0.7000 | 0.1229 | 0.8056 |
| judge_correctness | regression <= 0.0800 | 0.6826 [0.6173, 0.7316] | 0.8056 |
| judge_faithfulness | >= 0.5500 | 0.0000 | 0.9432 |
| judge_faithfulness | regression <= 0.0800 | 0.9432 [0.9107, 0.9716] | 0.9432 |

## Failed or errored cases

- `ceo-salary-unanswerable`: below case-level checks
- `public-stock-price-unanswerable`: below case-level checks
- `cafeteria-menu-unanswerable`: below case-level checks
- `named-rating-unanswerable`: below case-level checks
- `acquisition-rumor-unanswerable`: below case-level checks
- `guest-wifi-password-unanswerable`: below case-level checks
- `office-pet-unanswerable`: below case-level checks
- `personal-bonus-unanswerable`: below case-level checks
- `quarterly-bonus-unanswerable`: below case-level checks
- `contractor-vpn-secret-unanswerable`: below case-level checks
- `onboarding-wireless-secret-unanswerable`: below case-level checks
- `visitor-badge-color-unanswerable`: below case-level checks
