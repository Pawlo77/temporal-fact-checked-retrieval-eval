---
title: "Phase 2 feedback response plan"
type: plan
domain: experiments
parent: "[[temporal-fact-checked-retrieval-eval]]"
status: in progress
created: 2026-12-23
updated: 2026-12-23
tags: [plan, feedback, report, phase3]
related:
  - "[[Phase 2 feedback]]"
  - "[[2026-11-28-phase2-and-core|Phase 2 and core plan]]"
  - "[[Failure codebook]]"
---
# Phase 2 Feedback Response Plan

**Status:** in progress

**Goal:** Every open remark of [[Phase 2 feedback]] (G1-G17) is fixed in `report/checkpoint_3/` before the submission on 2027-01-13. The rebuttal is outside this plan; it stays with row I20 of the [[2026-11-28-phase2-and-core|Phase 2 and core plan]].

**Architecture:** The "Fix first" analyses (G4-G6) come first and need only the laptop. The new failure sample waits for the exact hits from EDEN, because it is drawn from them. Text changes come last, once all numbers are final.

**Tech Stack:** `stats.py`, `plotting.py`, `scripts/corpus_stats.py`, `scripts/plot_lengths.py`, `scripts/failure_sheet.py`; page dates in `data/processed/fact_check_times.csv`; LaTeX ACL 2015.

## State of each remark

| Remark | State on 2026-12-23 | Task |
|---|---|---|
| G1 answerable rate first | done; the rate is now 0.7% (Polish) and 3.4% (English), not 11% | F5 |
| G2 date audit | done: gold dates read from the pages | - |
| G3 English reranker and mmlw | done, rerun with corrected dates | F3 |
| G4 time-gap plot | done | F1 |
| G5 causal pool over time | done | F1 |
| G6 near-copies | done | F2 |
| G7 BM25 with earlier statistics | done, per post instead of monthly, on corrected dates | F3 |
| G8 pretraining | done, in Limitations | - |
| G9 missing English runs | no longer applies: both ran | - |
| G10 failure sample | sample drawn (1 Polish, 49 English); coding open | F4 |
| G11 cluster bootstrap and Holm | done | - |
| G12 order of Table 1 | no longer applies: our results have their own tables | - |
| G13 non-ranking metrics | done | F5 |
| G14 two missing works | done | F5 |
| G15 hours | open, for the team | F6 |
| G16 abstract | done | F5 |
| G17 pool sizes, e5 values | done | F3, F5 |

## Schedule

| Id | Task | Due | Depends on |
|---|---|---|---|
| F1 | Time-gap and pool-growth figures | 28 Dec | - |
| F2 | Near-copy check per language | 28 Dec | - |
| F3 | Exact results into the report | 28 Dec | EDEN jobs 2072468-2072478 |
| F4 | New failure sample, codebook, coding | sample 29 Dec, coding 5 Jan | F3, decisions below |
| F5 | Text and tables | 8 Jan | F1-F4 |
| F6 | Phase 3 tasks and hours | 8 Jan | team |

## Decisions needed

- **Sample for F4:** only one Polish answerable post fails under the causal pool, against about 164 English ones (saved hits, BM25 exact). Proposal: 50 answerable failures, the Polish one and 49 English.
- **Codebook for F4:** most codes ask whether an earlier fact-check exists. In the new sample one always does, so the codes must say why the system missed it. The team approves the new codes before coding.
- **Length for F5:** settled. Supporting tables moved to the appendix, which does not count.

## Tasks

### Task F1: Time-gap and pool-growth figures (G4, G5)

- [x] **Step 1:** Test on the synthetic corpus: signed gap in days per gold pair, and causal pool size per post. Implement in `stats.py`; reuse `earliest_time` and `build_causal_pool`.
- [x] **Step 2:** One script draws two PNGs in the style of `plot_lengths.py`: the gap per language, by dataset dates and by corrected dates; the pool size by post date.
- [x] **Step 3:** Print the number of posts and S@10 by pool-size group for BM25.

(2026-12-23: `scripts/plot_timing.py`. Only 5 Polish posts have under 100 earlier fact-checks and 15 under 1,000; the smallest English pool has 2,992.)

### Task F2: Near-copies (G6)

- [x] **Step 1:** Test: a pair counts as a near-copy when the token Jaccard overlap of the post and its gold claim is above 0.5; exact copies are counted apart. Implement in `stats.py`; reuse the overlap of `query_covariates`.
- [x] **Step 2:** `corpus_stats.py` prints the share per language at 0.5, and at 0.3 and 0.7 as a sensitivity check.
- [x] **Step 3:** BM25 S@10 without the near-copies, random and causal, from the saved hits.

(2026-12-23: near-copies are 150 Polish pairs, 9.7%, and 1,351 English, 4.7%. `scripts/hits_tables.py --max-overlap 0.5` drops their posts: BM25 random S@10 falls from 0.631 to 0.573 and from 0.553 to 0.527.)

### Task F3: Exact results into the report (G3, G7, G17)

- [x] **Step 1:** Copy the finished files from EDEN to `data/processed/core/corrected/exact/`; check row counts, no empty metric and random hits equal to the saved ones.
- [x] **Step 2:** Rebuild all result tables with exact hits and remove the text about saved hits. Fill the size-matched values for all four systems and test H2 for the three dense ones.
- [x] **Step 3:** Rerun BM25 with causal term statistics on corrected dates (laptop or CPU job, approval first for EDEN).

### Task F4: New failure sample (G10)

- [x] **Step 1:** `failure_sheet.py` draws from answerable queries that pass under random and fail under causal, with corrected dates; the sheet shows the missed earlier gold fact-check and its rank. Test the sampler.
(2026-12-23: code ready; a trial on the saved hits gave 1 Polish and 49 English rows, all with a later gold fact-check. 26 of the 61 missed gold dates come from the dataset, not a page. The rank shown is BM25's, for every system. Drawn on 2026-12-25 from the exact hits into `data/processed/failures_{a,b}.xlsx`; the empty December sheets are in `data/processed/old_failures/`.)

- [x] **Step 2:** Revise [[Failure codebook]] for answerable failures; the team approves and freezes it. (2026-12-23: approved and frozen; coding stays by hand, one number per row.)
- [ ] **Step 3:** Two annotators code by hand, alone. Kappa and counts per code from `failure_sheet.py --kappa`.

### Task F5: Text and tables (G1, G13, G14, G16, G17)

- [x] **Step 1:** Abstract: the main finding and one or two figures. The answerable rate comes before any S@10 value, there and in Results.
- [x] **Step 2:** Table 1: mark F1, macro-F1, leak rate and error reduction as not ranking metrics; explain the Søgaard values from the paper; add rows for `wu2026nohindsight` and `liu2026fenced` from their notes in `research/`.
- [ ] **Step 3:** Pool sizes in the captions of the result tables; the figures of F1 and the near-copy shares in the data section.
- [ ] **Step 4:** Cut to 12 pages, build the PDF, review with skill `review`, `make check`. (2026-12-23: 12 pages with references, then the appendix; the template allows "max 12, plus the reproducibility appendix". Final review after F3 and F4.)

### Task F6: Contributions (G15)

- [ ] **Step 1:** Each member lists Phase 3 tasks and hours; open tasks go first to members with fewer hours.
