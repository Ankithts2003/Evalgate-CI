# Retrieval sweep (demo corpus)

Retrieval only: BM25 + rerank, no answer generator, no LLM.
Dataset: `people-operations-golden` v2.1 (88 cases).
Chunk sizes approximate tokens as `4` characters each.
Reference cell: **512-token chunks, top-k 5**.
Mean CIs use cluster bootstrap over document clusters.
Deltas are reference minus cell (positive = this cell is worse than reference).
Do not claim a winner when the verdict is inconclusive.

## Absolute scores

| Chunk tokens | top-k | source_recall mean [CI] | context_fact_recall mean [CI] |
| ---: | ---: | --- | --- |
| 256 | 3 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |
| 256 | 5 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |
| 256 | 8 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |
| 512 | 3 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |
| 512 | 5 | 0.858 [0.789, 0.937] *(ref)* | 0.858 [0.791, 0.927] |
| 512 | 8 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |
| 1024 | 3 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |
| 1024 | 5 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |
| 1024 | 8 | 0.858 [0.789, 0.937] | 0.858 [0.791, 0.927] |

## Paired drop vs reference (512 / top-k 5)

| Chunk tokens | top-k | source_recall drop [CI] | verdict | context_fact_recall drop [CI] | verdict |
| ---: | ---: | --- | --- | --- | --- |
| 256 | 3 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |
| 256 | 5 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |
| 256 | 8 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |
| 512 | 3 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |
| 512 | 5 | — | ref | — | ref |
| 512 | 8 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |
| 1024 | 3 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |
| 1024 | 5 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |
| 1024 | 8 | 0.000 [0.000, 0.000] | inconclusive | 0.000 [0.000, 0.000] | inconclusive |

## Notes

- This table is for the **bundled demo corpus**, not a public-docs RAG.
- Generation sweeps should run only on the 2–3 best retrieval cells at temperature 0.
- On short policy docs, large chunks often equal whole documents, so some cells may tie.
