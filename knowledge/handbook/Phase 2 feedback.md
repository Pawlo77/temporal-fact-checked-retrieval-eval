---
title: "Phase 2 feedback"
type: handbook
domain: vault
parent: "[[temporal-fact-checked-retrieval-eval]]"
tags: [handbook, course, feedback, report, grading]
created: 2026-12-23
related:
  - "[[Course grading and report]]"
  - "[[Phase 1 feedback]]"
  - "[[2026-12-23-phase2-feedback-response]]"
---
# Phase 2 feedback

Assessment of checkpoint 2 (`report/checkpoint_2/`), received by 2026-12-23. Items keep the reviewer's wording in short form; the response plan uses the ids (G1, ...). The suggestions are for Phase 3 and do not lower the Phase 2 score.

## Score

| Criterion | Points | Max |
|---|---|---|
| 2.1 Working PoC | 4 | 4 |
| 2.2 Exploratory analysis | 3 | 3 |
| 2.3 Experiment plan | 3 | 3 |
| 2.4 Rebuttal and Q&A | 3 | 3 |
| 2.5 Revised related work | 2 | 2 |
| 2.6 Repository and README | 2 | 2 |
| 2.7 Runtime and memory | 1 | 1 |
| 2.8 Contributions | 1 | 1 |
| 2.9 Text and references | 1 | 1 |
| **Total** | **20** | **20** |

## Findings

Nothing to change in 2.4, 2.6 and 2.7.

### 2.1 Working PoC

- G1: put the answerable rate (about 11% of posts) before the headline numbers; most of the drop from 0.631 to 0.091 comes from how the labels were built, not from ranking.
- G2: do the date audit before any further runs; 138 of the 152 answerable Polish posts have their fact-check less than a day earlier, so time zones could change the result.
- G3: run the reranker and mmlw for English to deliver the promised "≥4 systems × 2 languages".

### 2.2 Exploratory analysis (marked "Fix first")

- G4: plot the time gap between each post and its gold fact-check.
- G5: show how the causal pool grows over time; early posts have very small pools.
- G6: extend the copied-text check (2.4% of Polish pairs) to near-copies, for example word overlap above 0.5, and report it per language.

### 2.3 Experiment plan

- G7: run the BM25 control with term statistics from earlier fact-checks only, for example monthly snapshots.
- G8: say that the encoders may have seen the fact-checks during pretraining.
- G9: say what happens if the reranker and mmlw English runs are not done.
- G10: take the 50 annotated queries from answerable queries that fail under the causal pool.
- G11: include both the planned cluster bootstrap and the Holm correction.

### 2.5 Revised related work

- G12: in Table 1, put the PoC rows after the newly added works.
- G13: mark entries that are not ranking metrics (F1 of Kazemi et al., error reduction of Søgaard et al.) and explain the Søgaard value.
- G14: add Lu & Setiawan (2026) and Liu et al. (2026), which are discussed only in the text.

### 2.8 Contributions

- G15: Phase 2 hours are uneven across the team; follow the Phase 3 plan to balance them.

### 2.9 Text and references

- G16: shorten the abstract to the main finding and one or two key figures.
- G17: in Table 5, add the pool sizes to the caption and fill in the missing (n.l.) size-matched values for e5.
