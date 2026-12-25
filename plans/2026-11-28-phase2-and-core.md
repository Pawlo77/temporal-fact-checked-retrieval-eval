---
title: "Phase 2 and core completion plan"
type: plan
domain: experiments
parent: "[[temporal-fact-checked-retrieval-eval]]"
status: in progress
created: 2026-11-28
updated: 2026-12-23
tags: [plan, report, experiments, phase2, phase3]
related:
  - "[[2026-10-27-temporal-retrieval-eval|Project plan]]"
  - "[[2026-11-11-phase1-feedback-response|Phase 1 feedback response plan]]"
  - "[[Course grading and report]]"
---
# Phase 2 and Core Completion Plan

**Status:** in progress

**Goal:** Part 1 meets every Phase 2 criterion (2.1-2.9) and acceptance condition of [[Course grading and report]] with the code and numbers we already have. Part 2 then reaches the core of the [[2026-10-27-temporal-retrieval-eval|Project plan]]: 4 systems x 3 pools x 2 languages plus the Polish cross-lingual pool, in one results file with cluster-bootstrap intervals, and builds the analyses and the Phase 3 report from that file.

**Architecture:** Part 1: small code changes first (one shared corpus slice, EDA statistics), then report sections that read their numbers from script output, then the rebuttal and the submission checks; it takes over the graded open steps of the [[2026-11-11-phase1-feedback-response|Phase 1 feedback response plan]]. Part 2: one results schema and one runner come first, so every system after that is just a new score function. The existing `evaluate_scores(corpus, score_fn, post_ids)` already separates scoring from pools, so systems stay plain callables (`post_id -> scores`); a class hierarchy of retrievers would add nothing. Gates from the Project plan decide what runs next; work that misses a gate is dropped.

**Tech Stack:** Python 3.12 with uv; `dataset/adapter.py`, `protocols.py`, `poc.py`, `stats.py`; scripts `corpus_stats.py`, `poc_bm25.py`, `poc_dense.py`; `bm25s`, `sentence-transformers` (extra `dense`); EDEN GPU for dense runs; MLflow through the tracking helpers; LaTeX ACL 2015 (`latexmk -pdf` in `report/checkpoint_2/`).

## Working rules

- **Test after every step.** Code step: failing test first on the synthetic corpus, then the code, then `uv run pytest tests/<file>.py`. Report step: build the PDF with no undefined references. Run step: check the new rows in the results file (row count, no empty metrics, values in [0, 1]). End of each task: `make check`.
- **KISS:** functions and callables by default; a dataclass for records; a class only for state with behaviour on it.
- **DRY:** a block that already appears twice becomes one helper; reuse `corpus_summary`, `evaluate_scores` and `summarise` before writing new code; scripts only parse arguments and call the package.
- **Performance:** encode each pool once and mask at search time; stream rows to the file instead of holding all runs in memory.
- Every number in the report comes from script output. No post text and no id lists in git, logs or the results file; only counts are printed.
- Keep this file current: tick a step when it is done and `make check` passed; record gate outcomes and decisions under their task.

## Schedule

Weeks follow the report plan (Sec. 4): W1 to 18 Nov, W2 to 25 Nov, W3 to 2 Dec, W4 to 9 Dec, W5 to 16 Dec, W6 to 23 Dec. Gate: core complete on 16 Dec. EDEN is unreachable (2026-12-06), so GPU runs fall back to laptops: mmlw EN in full or `eng:3000`, the reranker in full for Polish and on an English sample. Done = ✓.

Each row has an id; "Depends on" names the rows, data or events it waits for.

### Implementation (code, report, admin)

| Id | Task | Week | Depends on | Done |
|---|---|---|---|---|
| I1 | Results schema and writer (Part 2, T1) | W3 | - | ✓ |
| I2 | One runner for all systems (T2) | W3 | I1 | ✓ |
| I3 | Bootstrap and PL-EN difference-in-differences code | W4 | - | ✓ |
| I4 | Phase 2 report and PoC table | W3 | C1-C4 | ✓ |
| I5 | Tick Part 1 boxes (Tasks 7.3-7.4, 8.3, 9.1-9.2) | W4 | I4 | ✓ |
| I6 | Margin parameter `margin_days` (T3) | W4 | I2 | ✓ |
| I7 | Reranker wrapper and test (T6.2-6.3) | W4 | I2 | ✓ |
| I8 | BM25 with causal term statistics (T6b.1-6b.3) | W4 | I2, I6 | ✓ |
| I9 | Gap decomposition with covariates (T8.3) | W4 | I2 | ✓ |
| I10 | ~~9 Dec feedback into the rebuttal~~ dropped 2026-12-23: no meeting took place | W4 | none | n/a |
| I11 | Date audit URL sampler (T4.1) | W5 | - | ✓ |
| I12 | Cross-lingual causal pool in `language_slice` (T7.1) | W5 | I2 | ✓ |
| I13 | Cluster bootstrap and Holm correction (T8.1-8.2) | W5 | I3 | ✓ |
| I14 | Failure sampler and kappa helper (T9.1) | W5 | I2 | ✓ |
| I15 | ~~16 Dec feedback into the rebuttal~~ dropped 2026-12-23: no meeting took place | W5 | none | n/a |
| I16 | Results tables from the results file (T8.4) | W6 | I1, I13 | ✓ |
| I17 | Kendall tau with bootstrap interval (T10.1) | W6 | - | ✓ |
| I18 | Release check and licence table (T11.1-11.2) | W6 | - | ✓ |
| I19 | Write-up draft (T13) | W6 | I16, C6, C12, C15 | |
| I20 | Final report, rebuttal, reproducibility checklist, video | 8-13 Jan | [[2026-12-23-phase2-feedback-response]], I18, I19 | |

### Calculations (runs, analyses, annotation)

| Id | Task | Week | Depends on | Done |
|---|---|---|---|---|
| C1 | BM25 and e5, 3 pools, PL and EN | W2 | data access | ✓ |
| C2 | mmlw PL | W2 | data access | ✓ |
| C3 | Causal and size-matched runs: BM25, e5, mmlw PL | W3 | C1, C2 | ✓ |
| C4 | Bootstrap intervals and PL-EN difference-in-differences | W4 | I3, C3 | ✓ |
| C5 | BM25 leakage control run (T6b.4) | W4 | I8 | ✓ |
| C6 | Gap decomposition numbers | W4 | I9, C3; rerun after C14 | ✓ |
| C7 | Date audit, 200 URLs by hand (T4.2-4.4) | W1, moved to W5 | I11 | |
| C8 | mmlw EN (T6.1) | W2, moved to W5 | I2; laptop while EDEN is down | ✓ |
| C9 | Reranker runs: PL full, EN sample (T6.4) | W2, moved to W5 | I7 | ✓ |
| C10 | Cross-lingual pool, 4 systems (T7.2) | W5 | I12, C8, C9 | ✓ |
| C11 | Cluster-bootstrap intervals on all rows | W5 | I13, C7 (posts per gold fact-check), C8-C10 | ✓ |
| C12 | 50 failure annotations and kappa (T9.2); new sample first: F4 of [[2026-12-23-phase2-feedback-response]] | W5 | I14, C3 | |
| C13 | ~~Judge validation on AMC-16K (T9.3)~~ dropped 2026-12-15: all labels by hand | W5 | none | n/a |
| C14 | Core gate: 4 systems x 3 pools x 2 languages | 16 Dec | C8-C11 | ✓ |
| C15 | Ranking reversal and venue decision (T10.2-10.3) | W6 | I17, C14 | |
| C16 | Core+: LLM reranking, RQ4 (T12) | 24 Dec-7 Jan | C14, GPU time | |
| C17 | Optional: e5 and mmlw at margins 1 and 7 days, PL and EN | W5-W6 | I6, GPU time; not part of the gate | ✓ |
| C18 | Optional: e5 + bge on all English queries | W5-W6 | I7, GPU time; not part of the gate | ✓ |

## Part 1: Phase 2 course requirements

### Already met (recheck in Task 8)

| Criterion | Where |
|---|---|
| 2.1 PoC with a first result | PoC table, Sec. 4 |
| 2.5 Revised SOTA table | Table 1, Sec. 2 |
| 2.8 Contribution table | `tab:contrib` |
| LLM-use declaration, data statement | Sec. 7, Sec. 5 |

### Task 1: One language slice for the corpus (refactor, enables Task 2)

The monolingual slice is built three times: `stats.corpus_summary`, `scripts/poc_bm25.py` and `scripts/poc_dense.py`. It is behaviour on the corpus, so it belongs on `DatedCorpus`.

**Files:**
- Modify: `src/temporal_fact_checked_retrieval_eval/dataset/adapter.py`, `stats.py`, `scripts/poc_bm25.py`, `scripts/poc_dense.py`
- Test: `tests/test_synthetic.py` or a new `tests/test_adapter.py`

- [x] **Step 1:** Test: `DatedCorpus.language_slice("pol")` keeps only Polish posts and fact-checks and the pairs between them, on the synthetic corpus. Run it; it fails.
- [x] **Step 2:** Add the method. Run the test; it passes.
- [x] **Step 3:** Replace the three copies with the method. Run `uv run pytest tests/test_stats.py tests/test_poc.py`; outputs unchanged.
- [x] **Step 4:** `make check`.

(2026-11-29: done with `tests/test_adapter.py`; rerun on real data. BM25 Polish matches the report. mmlw Polish matches except random S@10, 0.7513 (1,027 of 1,367 hits) against 0.752 in the report; the pre-refactor code (`f09f3e4`) gives identical results on this machine, so the refactor is not the cause. Report value unchanged: the machine of the original run is to be confirmed in Part 1, Task 5. English not rerun.)

### Task 2: EDA statistics (criterion 2.2)

Needed: length distributions, label distribution, duplicates, a leakage check, a comparison with one other dataset.

**Files:**
- Modify: `src/temporal_fact_checked_retrieval_eval/stats.py`, `scripts/corpus_stats.py`
- Test: `tests/test_stats.py`

- [x] **Step 1:** Text normalisation helper for duplicate checks: NFKC, lowercase, strip URLs and extra whitespace. Test it on a few hand-written strings, then implement.
- [x] **Step 2:** `text_stats(texts)`: count, token length median and p90, number of duplicate groups (texts sharing a normalised hash). Test on a tiny list with one known duplicate, then implement. One function serves posts and fact-checks (DRY).
- [x] **Step 3:** Leakage check `cross_overlap(a, b)`: share of texts in `a` whose normalised hash appears in `b`. Use it for (i) Polish vs English query posts and (ii) a post vs its own gold fact-check text. Test, then implement.
- [x] **Step 4:** Label distribution is already in `corpus_summary` (gold links per post, answerable share); reuse it, add nothing.
- [x] **Step 5:** Extend `scripts/corpus_stats.py` to print the new numbers for v2 PL, v2 EN and SemEval-2025 Task 7 (the comparison dataset). Run it on `data/raw`; check that no text is printed.
- [x] **Step 6:** `make check`.

(2026-11-28: added `text_summary` (posts, fact-checks, identical-pair share) and `original_text` for SemEval tuple strings. First real-data run (2026-11-28) found the text keys overwriting the count keys; renamed to `post_text`/`fact_check_text` with a regression test. Output kept in the gitignored `data/processed/corpus_stats.json`.)

### Task 3: EDA section in the report (criterion 2.2)

- [x] **Step 1:** Table in Sec. 3: rows = posts, fact-checks, token length median/p90, duplicate groups, gold per post, answerable share; columns = v2 PL, v2 EN, ST7. Build the PDF.
- [x] **Step 2:** Two or three sentences: what duplicates and leakage mean for the random pool, and how ST7 differs. Build the PDF.
- [x] **Step 3 (optional):** Length histogram through `plotting.py` (`apply_style`, `savefig`) into `report/figures/`. Build the PDF.

(2026-11-29: `pair_identical_share` compared a post with claim and title joined, so its 0% was an artefact; its table row was removed. Replaced by `identical_pairs` on the claim alone, with a regression test, and by the SemEval-in-v2 overlap; `corpus_stats.py` reproduces the report: 37/1,550 PL and 29/28,533 EN pairs, all 8,276 SemEval test posts.)

### Task 4: Experiment plan and settings (criterion 2.3)

Needed: baselines from at least two method classes, hyperparameters, splits, measures.

- [x] **Step 1:** Read the settings from the code, not from memory: bm25s defaults and tokenizer (`poc.tokenize`), e5 and mmlw prefixes, max length and batch size (`scripts/poc_dense.py`), seeds (`SEEDS`). (2026-11-29: done. For Step 2: model revisions are not pinned in code; e5's max length was not checked, its files are not on this machine; margins 1 and 7 exist only in `corpus_summary`, not in `evaluate_scores`; p-values and the difference-in-differences cover S@10 only.)
- [x] **Step 2:** Table in Sec. 4: system | method class | model id | settings. Rows: BM25 (lexical), multilingual-e5-large and mmlw-retrieval-roberta-large (dense bi-encoders), bge-reranker-v2-m3 (cross-encoder, marked planned). Build the PDF.
- [x] **Step 3:** One paragraph on splits: random, strict causal and size-matched pools on one query set; margins 0, 1, 7 days; Polish and English. Build the PDF.
- [x] **Step 4:** One paragraph on measures: S@10 primary, MRR; unconditional and answerable-only; bootstrap intervals, permutation p-values, PL-EN difference-in-differences. Build the PDF.

### Task 5: Runtime and memory (criterion 2.7)

- [x] **Step 1:** Collect wall time and peak memory from the JSON the PoC scripts already print; rerun a script only where its numbers were not kept.
- [x] **Step 2:** Replace the runtime sentence in Sec. 4 with a table: system | language | queries | wall time | peak memory | hardware. Unrun systems are marked "not yet run". Build the PDF.

(2026-11-29: the table keeps the report's 11 Nov numbers; their JSON was not kept. Open: ask Pozorski for chip, RAM and whether the GPU was used.)

### Task 6: Reproducible README (criterion 2.6)

- [x] **Step 1:** Replace the stale README lines ("no experiments") with a section "Reproduce the BM25 result": data access request, where the files go under `data/raw/`, `uv sync`, `uv run python scripts/poc_bm25.py data/raw pol`, expected S@10 and runtime.
- [x] **Step 2:** Test: follow the README on a fresh clone in a temporary folder; the printed S@10 matches the report. Fix the README until it does. (2026-11-29: passed on this Mac from the pushed branch, data linked in by hand; a run by a teammate on another machine is still open.)
- [x] **Step 3:** Read the layout rules of `github.com/grant-TraDA/NLP-2026W`; prepare the merge request content (code under GPL v3, no data, no id lists). The team opens it.
- [x] **Step 4:** `make check`.

(2026-11-29: the course repository has no README, licence or contributing file. Phase 1 folder there: `Projects/Phase 1/Pozorski_Jarosz_Florek_Cwalina`, which fixes the name and the order; no Phase 2 folder yet, so ask where it goes. Merge request content: report and rebuttal PDF and LaTeX from `report/checkpoint_2/`, `src/`, `scripts/` (experiment scripts only), `tests/`, `configs/`, `pyproject.toml`, `uv.lock`, `README.md`, `data/README.md`; no data, id lists, `plans/`, `knowledge/`, `research/` or agent files. Licence GPL v3 against this repository's Apache 2.0: open, the copyright holder decides.)

### Task 7: Rebuttal completion (criterion 2.4)

A restated remark scores 0; every row quotes the remark, answers it and names the place in the report.

**Files:**
- Modify: `report/checkpoint_2/rebuttal.tex`

- [x] **Step 1:** Add every question received at the 25 Nov Q&A as a row. Build the PDF.
- [x] **Step 2:** Add the supervisor meeting remarks, or one row stating the meeting did not take place. Build the PDF.
- [x] **Step 3:** Update the F29 row to the true state: which systems ran under the three pools, which are planned. Build the PDF.
- [ ] **Step 4:** Test: for every row, open the cited section and confirm it says what the row claims; fix rows that do not match.

(2026-12-06: Step 3 holds after `e4042eb`: BM25 and e5 ran for PL and EN under the three pools, mmlw for PL only, the reranker did not run. Step 4 rerun on all 55 rows: the 29 Nov list now matches. Still off: M6 says the cross-lingual pool run is planned, but no week holds it; F29 says "deferred to Phase 3", the report says "planned" or "not run"; F22 and Q1 place the 138-of-152 caveat in Dates and ties, it is in Proof of concept and the mid-term Q&A points; M8 says a rerun without quotes is not planned, the report does not say so. 2026-12-13: Phase 2 is submitted, so these four go into the Phase 3 rebuttal, Task 13, Step 4.)

(2026-11-29: rows S1 and M1-M12 added from the written comments under the mid-term video; questions asked aloud on 25 Nov were not recorded and are not included. Our replies under the video differ in places from the code, the data or the report; the rows give our own answers, which follow the code, not the quoted replies. Counts: `scripts/qa_stats.py`. Step 3 is open by decision: existing rows keep the team's wording, apart from table numbers, the places of F9, F10, Urbano and S1, and F22 and Q1, which now say planned; F29 still says W3.)

(2026-11-29, Step 4: all 49 rows read against the report; no row edited, so the step stays open. Content differs from the report: F12, F14, F22, Q1, M8, M12. Place does not hold the content: F9, F10, Urbano, M3, M4, S1. Goes stale when Task 8 changes the report: F24, F30. Report finding: e5 has twice the BM25 difference-in-differences, against the "especially for lexical BM25" half of H3, but the text said it is in the direction of H3. Then fixed on the report side only: M12, F14, M3, M4, H3 and the SOTA abbreviation.)

### Task 8: Consistency pass

- [x] **Step 1:** RQ4 is "future work" in Sec. 1; make Sec. 4 and the rebuttal say the same.
- [x] **Step 2:** Add the PoC-stage rows still missing from the SOTA table.
- [x] **Step 3:** Update the contribution table for the Phase 2 work; check each named task against `git log --format=%an`.

(2026-12-06: done in `4d04698`; all four rows name Phase 2 tasks and hours. Git authors are Pozorski, Florek and Jarosz (`jrsh44`); Cwalina has no commits, so that row rests on non-code work: report text, PoC table and the mid-term video.)
- [x] **Step 4:** Resolve the folder-name TODO in `report.tex` with the author order used at Milestone 1.
- [x] **Step 5:** Build the PDF; check the ACL 2015 template and page count; `make check`.

(2026-11-29: Step 3 open: Florek's tasks are updated from git; hours and the other members' Phase 2 tasks need the team. Folder name: `Pozorski_Jarosz_Florek_Cwalina`, from the course repository.)

### Task 9: Submission checks

- [x] **Step 1:** Acceptance checklist: contribution table, LLM declaration, ACL 2015 template, PDF and LaTeX sources, merge request link in the report, folder named `surname_surname_surname_surname` in the Milestone 1 order (a wrong name means the submission is not accepted).
- [x] **Step 2:** Final `make check` and both PDFs rebuilt from a clean `latexmk -C`.
- [x] **Step 3:** Tick the finished boxes of the [[2026-11-11-phase1-feedback-response|Phase 1 feedback response plan]] and set its status to `superseded by 2026-11-28-phase2-and-core.md`.

(2026-12-06: Step 1 open. The ACL 2015 template, the contribution table and the LLM declaration are in. `grant-TraDA/NLP-2026W` has no Phase 2 folder and no Phase 2 pull request from the team (Phase 1: PRs 7 and 21, folder `Pozorski_Jarosz_Florek_Cwalina`), and the report links only our own repository, not a merge request. Step 2: both PDFs build from a clean `latexmk -C` with no undefined references, and `make check` passes.)

(2026-12-13: submitted on 9 Dec as [grant-TraDA/NLP-2026W pull request 30](https://github.com/grant-TraDA/NLP-2026W/pull/30), folder `Projects/Phase 2/Pozorski_Jarosz_Florek_Cwalina`, with the report and rebuttal PDFs, the LaTeX sources and the code; open, no review yet. The report does not link the pull request: add the link in Phase 3.)

## Part 2: Core completion

Uses `DatedCorpus.language_slice` from Part 1, Task 1.

### Task 1: Results schema and writer

**Files:**
- Modify: `src/temporal_fact_checked_retrieval_eval/poc.py`
- Test: `tests/test_poc.py`

- [x] **Step 1:** Test: a `ResultRow` dataclass (system, model id, language, pool, margin days, query set, n queries, S@10, MRR, answerable-only flag, seed, git commit) written by `append_results(rows, path)` to CSV and read back unchanged; a second call appends without a second header. Run; it fails.
- [x] **Step 2:** Implement the dataclass and the writer with the stdlib `csv` module. Run the test.
- [x] **Step 3:** Test: `summarise` output converts to `ResultRow`s, one per pool and answerable flag. Implement the conversion. Run the test.
- [x] **Step 4:** `make check`.

### Task 2: One runner for all systems

`poc_bm25.py` and `poc_dense.py` repeat the loop over languages, seeds, timing and peak memory.

**Files:**
- Modify: `src/temporal_fact_checked_retrieval_eval/poc.py`, both PoC scripts
- Test: `tests/test_poc.py`

- [x] **Step 1:** Test: `run_system(corpus, score_fn, post_ids, seeds)` on the synthetic corpus returns the per-seed rows and the wall time and peak memory. Run; it fails.
- [x] **Step 2:** Move the shared loop out of the scripts into `run_system`. Run the test.
- [x] **Step 3:** Rewrite both scripts as: load corpus, slice by language, build `score_fn`, call `run_system`, `append_results`. Run each script on a 200-query sample (`pol:200`) and compare with the numbers before the change.
- [x] **Step 4:** Backfill BM25, e5 and mmlw Polish rows into the results file. Check the rows reproduce the PoC table.
- [x] **Step 5:** `make check`.

(2026-11-30: 54 Polish rows in the gitignored `data/processed/results.csv` at `48af914`. BM25 and e5 reproduce the PoC table. mmlw does except random S@10, 0.7513 (1,027 hits) against 0.752 (1,028), and its lower bound, 0.729 against 0.730, as in Part 1, Task 1. Rows need `--results`; a repeated run appends duplicates. English rows are not backfilled.)

### Task 3: Margin parameter

The causal mask is `fact_check_time < post_time`; the analysis needs margins of 1 and 7 days too.

- [x] **Step 1:** Test: with `margin_days=1`, a fact-check 12 hours before the post leaves the causal pool. Run; it fails.
- [x] **Step 2:** Add `margin_days: int = 0` to `evaluate_scores` and pass it through `run_system`. Run the test and `tests/test_protocols.py` (pools stay monotone in the cutoff).
- [x] **Step 3:** `make check`.

(2026-12-06: also passed through `run_languages` into the `margin_days` result column and exposed as `--margin-days` in both PoC scripts. The cutoff is strict: a fact-check must be dated more than `margin_days` days before the post.)

### Task 4: Date audit

Decides whether the Polish result survives the margin.

- [x] **Step 1:** Script that samples 100 Polish and 100 English gold pairs with a fixed seed and writes their URLs to a gitignored file for manual checking. Test the sampler on the synthetic corpus (fixed seed gives the same sample).

(2026-12-07: `scripts/date_audit.py` writes `data/processed/date_audit.csv` with `sample_pairs` (seed 0), drawing only pairs whose fact-check is dated. Each row lists every fact-check instance as `date|url` (up to 8) and leaves `page_date`, `agrees`, `lag_days` and `note` for Step 2. v2 posts carry a platform tag, not a URL, so only fact-check dates can be checked against live pages.)
(2026-12-13: 85% of Polish and 25% of English fact-checks are stamped 00:00, a date without a time, so they count as earlier than every post of that day. The earliest gold of 138 of the 152 answerable Polish posts and 1,218 of the 2,364 English ones is such a same-day stamp: at margin 0 their order is unknown. The sheet is now `data/processed/date_audit.xlsx`: tab `same_day` holds the 157 pairs of those 138 Polish posts, tab `sample` the same 200 pairs as before; the columns are `page_date`, `page_time`, `page_status` and `note`, and agreement and lag are computed from them in Step 3.)
- [ ] **Step 2:** Check the dates by hand against the live pages; record agreement and lag in the gitignored file.
- [ ] **Step 3:** Report aggregates only: agreement rate, median lag, share of mixed earlier-and-later gold, posts per gold fact-check (needed for the cluster bootstrap).
(2026-12-10, BM25 margin runs, EDEN jobs 2059640-2059641: Polish answerable posts fall from 152 at margin 0 to 14 at 1 day and 9 at 7 days; English from 2,364 to 1,058 and 567. Polish causal S@10 is 0.005 at 1 day and 0.002 at 7 days. Step 4's gate (Polish answerable at least 150) holds only at margin 0.)
(2026-12-13, e5 and mmlw margin runs, EDEN jobs 2063659-2063662: both behave like BM25. Causal S@10 at 0, 1 and 7 days: e5 Polish 0.093, 0.006, 0.002 and English 0.062, 0.022, 0.010; mmlw Polish 0.093, 0.005, 0.001 and English 0.063, 0.022, 0.010. English answerable queries lose S@10 beyond answerability once same-day fact-checks go: at 1 day, random against causal is 0.530/0.475 for e5 and 0.541/0.472 for mmlw, both significant.)
(2026-12-13, part of Step 3, dates as in the dataset: posts per gold fact-check are 1.25 on average in Polish (1,367 posts, 1,237 fact-checks, at most 6) and 1.31 in English (22,600 and 21,759, at most 21), which gives 1,084 and 16,630 bootstrap clusters. Mixed earlier-and-later gold: 7 Polish posts (0.5%) and 1,147 English (5.1%). Agreement rate and median lag wait for Step 2.)
(2026-12-21: dates read from the fact-check pages by `scripts/page_dates.py`, no LLM. The dataset often stores the day of the claim. `scripts/corrected_dates.py` dates 2,001 of the 2,411 gold fact-checks listed before their post; answerable posts fall from 152 to 10 in Polish and from 2,364 to 770 in English, with 129 more English posts undecided. In tab `sample`, 104 of 200 pages were readable and 87 agree with the dataset day; the other 96 need a person.)
- [ ] **Step 4:** Apply the Project plan answerability gate (Polish answerable at least 150: PL-EN difference-in-differences stays the headline; margin sensitivity is descriptive).
(2026-12-21: the gate fails, 10 Polish answerable posts instead of 150. The Polish-English difference is no longer the headline.)

### Task 5: EDEN setup

Reference: [[EDEN guide]]. Everything here runs on the login node except the test job.

- [x] **Step 1:** SSH login without a password ([[EDEN guide]], Login), once per machine:
  1. `ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_mini` with a passphrase.
  2. `~/.ssh/config` with hosts `mini` (faculty login, which may differ from the EDEN one, e.g. surname + first initial) and `eden` (EDEN login, `ProxyJump mini`), both with `IdentityFile`, `AddKeysToAgent yes`, `UseKeychain yes`.
  3. `ssh-add --apple-use-keychain ~/.ssh/id_ed25519_mini`.
  4. `ssh mini` once with the faculty password (3 failed logins lock the account), then `ssh-copy-id -i ~/.ssh/id_ed25519_mini mini` and `... eden` (EDEN password from the one-time link).
  5. Test: `ssh -o BatchMode=yes eden hostname` prints `eden` with no prompt.
- [x] **Step 1b:** Before sizing any job, check what the account can use now (read-only, nothing submitted): `sinfo` (partitions and time limits), `sfree` (free CPUs, GPUs, memory), `sinfo -N -o "%N %P %G"` (GPU type per node), `sacctmgr show assoc user=$USER` (accounts and QOS), `sacctmgr show qos` (limits). Resources change, so never copy these numbers into the plan.
- [x] **Step 2:** (replaced by a uv environment, see the note) Build the Apptainer image from `apptainer.def` and pre-download the three models into a shared cache (`HF_HOME` under `/home2`). Test: `apptainer exec` imports the package and loads each model offline.
- [x] **Step 3:** One parametrised sbatch script in `scripts/` (system, language, sample) that binds `data/`, sets `--time`, `--mem`, `--gres=gpu:1` and writes `slurm_logs/%x-%j.log`. Test: a `pol:200` BM25 job gives the same rows as the laptop run.
- [x] **Step 4:** (dropped, see the note) Measure a `pol:200` e5 job (`sacct` for time and memory) and size the full requests from it.
- [x] **Step 5:** `make check`.

(2026-12-10: data cleared for EDEN and uploaded to `~/data/raw` (mode 700); models cached. Step 2 deviates: apptainer is missing on the login node, so the job runs a `uv sync --extra dense` environment in the clone instead of an image. Step 3: `scripts/eden.sbatch` takes the script and its arguments; `sbatch --test-only` accepts it. Jobs run on partition `short` (A100), since `student` refuses the user. Step 3 test passed: the `pol:200` BM25 job (2059638) gives the same summaries as the laptop run. Step 4 dropped: all runs were submitted at once with guessed limits.)

### Task 6: Missing systems

Each new system is only a new `score_fn`; the runner and pools stay unchanged.

- [x] **Step 1:** mmlw English on EDEN with `poc_dense.py`. Check the rows.
- [x] **Step 2:** Test: a reranker `score_fn` that wraps a first-stage `score_fn`, rescores its top 100 with a cross-encoder and leaves the rest below them; use a stub cross-encoder on the synthetic corpus. Run; it fails.
- [x] **Step 3:** Implement the wrapper with `sentence_transformers.CrossEncoder` (`BAAI/bge-reranker-v2-m3`). Run the test.

(2026-12-06: built as a pool-aware reranker, not a `score_fn` wrapper. Taking the full pool's top 100 and masking afterwards left the causal and size-matched pools with only the candidates they contain, which biased the reranker's causal gap. Now each pool reranks its own first-stage top 100 (`RERANK_TOP`); `run_system` caches each post and fact-check pair across pools and seeds. Run with `poc_dense.py e5 --rerank`; raw logits, not the default sigmoid, avoid ties.)
- [x] **Step 4:** Run the reranker over e5 for Polish and English on EDEN. Check the rows.

(2026-12-11: EDEN job 2061112, Polish in full and `eng:3000`. S@10 random/causal: Polish 0.732/0.097, English 0.665/0.063; answerable-only causal 0.868 (152) and 0.602 (314), against 0.836 and 0.573 for e5 alone on the same queries; neither gain is significant (paired permutation p 0.13 and 0.20, uncorrected). Rows in the gitignored `data/processed/core/e5bge.csv`. Step 1 (mmlw English) completed as job 2062545 after two time-outs at 4 h and 6 h.)

(2026-12-12, Step 1: the mmlw checkpoint is float16, so all mmlw runs so far scored in float16: 19% of Polish queries tie at the top-10 cut-off, broken by corpus order, and English took 14 h. In float32 at most 3 of 1,367 Polish queries change and causal S@10 stays 0.0929. `poc_dense.py` now loads encoders in float32; mmlw is rerun on `pol`, `eng` and `pol+eng`, and Step 1 stays open until those rows are checked.)

(2026-12-13: float32 mmlw rows from EDEN jobs 2063610-2063611. S@10 random/causal: Polish 0.751/0.093, English 0.679/0.063, `pol+eng` 0.655/0.092. Against float16, 4 Polish, 36 English and 1 `pol+eng` query change under random and 0, 2 and 0 under causal. e5 + bge on all 22,600 English queries (job 2063663): 0.669/0.063, answerable-only causal 0.607.)
- [x] **Step 5:** `make check`. Gate: 4 systems x 3 pools x 2 languages are in the results file.

### Task 6b: BM25 with causal term statistics

`bm25_score_fn` takes document frequency, document count and average length from the whole corpus, so the causal pool still sees statistics of later fact-checks (report W4, rebuttal M7, Project plan Task 3, Step 1). Per query, the control takes them only from fact-checks in the causal pool (same cutoff and margin); bm25s parameters stay, so the gap to `bm25` comes from the statistics alone. Only its causal-pool rows are read as the control.

- [x] **Step 1:** Test: on the synthetic corpus, the scores of a post's causal pool equal those of a BM25 index built on that pool alone, and a term found only in later fact-checks leaves them unchanged. Run; it fails.
- [x] **Step 2:** Implement exact per-query statistics from a sparse doc-term matrix sorted by time (document frequency by binary search per query term, lengths by cumulative sum). Fall back to monthly cutoffs only if a `pol` run is too slow. Run the test.
- [x] **Step 3:** Expose it in `poc_bm25.py` as system `bm25_causal`. Run `pol:200` and compare its rows with `bm25`.

(2026-12-06: `causal_bm25_score_fn`, flag `--causal-stats`. Exact statistics were fast enough, so no monthly fallback: `pol:200` scores in about 1 s for three seeds. Causal S@10 is 0.075 for both `bm25` and `bm25_causal` (16 answerable queries). On 5 Polish posts the pool scores differ by up to 9-24% from full-corpus BM25, but the top 10 is the same, so the statistics barely move the ranking at this size.)
- [x] **Step 4:** Run Polish and English in full; check the rows.

(2026-12-10: EDEN job 2059639. Causal S@10 with causal statistics: Polish 0.0914 (0.077-0.109), the same as `bm25`; English 0.0521 (0.049-0.055) against 0.051. Answerable-only causal: Polish 0.822, English 0.498. Polish-English difference in differences -0.041 (-0.073 to -0.010). Future term statistics do not explain the gap.)
- [x] **Step 5:** `make check`.

### Task 7: Cross-lingual causal pool

No new pool code: the cross-lingual pool is the causal pool of a corpus with Polish posts and Polish plus English fact-checks.

- [x] **Step 1:** Test: `DatedCorpus` with Polish posts and all PL+EN fact-checks gives a causal pool that contains English fact-checks dated before the post and none after. Run; make it pass (extend `language_slice` with a fact-check language set only if needed).
- [x] **Step 2:** Run the 4 systems with spec `pol+eng` (rows with language `pol+eng`; their causal rows are the cross-lingual causal pool). Check the rows.

(2026-12-11: EDEN jobs 2061109 and 2061113-2061115; pool 175,474 fact-checks, 153 answerable against 152. Causal S@10 is unchanged (BM25 0.091, e5 0.093, mmlw 0.092, e5 + bge 0.097), while the wider random pool lowers random S@10, mmlw most (0.752 to 0.656). An earlier English debunk rescues one Polish post.)

(2026-12-07, Step 1: `language_slice` takes `fact_check_languages`; `run_languages` reads `pol+eng` as the `pol` query set (1,367 posts with Polish gold) against Polish and English fact-checks, where English gold counts too, so the two runs are paired. Its random and size-matched rows come from the wider pool too. Rows keep language `pol+eng` and the usual pool names instead of a `cross_lingual_causal` label. BM25 check: answerable 152 to 153; causal S@10 0.0914 (0.076-0.108) to 0.0907 (0.075-0.107), pool 9,044 to 175,474; BM25 cannot match across languages, so the dense systems carry RQ3b.)
- [x] **Step 3:** `make check`.

### Task 8: Core analysis

**Files:**
- Modify: `src/temporal_fact_checked_retrieval_eval/poc.py` or `stats.py` (next to `did_interval` and `paired_permutation_p`)
- Test: `tests/test_poc.py`

- [x] **Step 1:** Test: cluster bootstrap resamples gold fact-check clusters, not posts; on a synthetic case with two identical clusters the interval is wider than the post-level one. Implement; run the test.
- [x] **Step 2:** Test: Holm correction on known p-values against a hand-computed answer. Implement; run the test.

(2026-12-07: `gold_clusters` joins posts that share a gold fact-check (connected components). `summarise` and `did_interval` resample whole clusters, and the sign-flip test flips per cluster. `tests_holm` corrects only the four tests of one summary; the family across systems is left to the tables (T8.4). (2026-12-10: replaced by the table-level Holm of Step 4; `tests_holm` removed.) BM25 pol, 1,367 queries: causal S@10 0.0914 (0.077-0.109), against (0.076-0.108) per post, so clustering barely widens it. Polish-English difference in differences on eng:3000: -0.039 (-0.075 to -0.004).)

- [x] **Step 3:** Test: gap decomposition, where the random-to-causal gap equals answerability part plus ranking part on a synthetic case. Implement; run the test.

(2026-12-10: `gap_decomposition` splits the gap into answerability, pool size (a lower bound: the size-matched pool keeps the earlier gold) and composition, all over one query set; `run_languages` reports it per seed and, given texts, `covariate_effects` of `query_covariates` (signed log lag, overlap, cross-lingual gold, relationship type, log causal pool size). Not done: Shapley averaging over orders (the reverse chain needs a random-size pool of earlier fact-checks), and the earlier-sibling count, topic and platform covariates. BM25 Polish on the laptop: gap 0.539 = answerability 0.538 + pool size 0.001 + composition 0.000.)
- [x] **Step 4:** Results tables from the results file: unconditional and answerable-only kept apart. Check against the PoC numbers.

(2026-12-10: result rows now carry the S@10 interval and the p-value against the causal pool; `results_table` pools seeds (mean, widest interval, largest p) and applies Holm per answerable flag and margin; `scripts/results_tables.py` prints LaTeX rows. Results files of the old schema are refused and must be regenerated, which includes the EDEN runs of 10 Dec. Checked on a laptop `pol:200` BM25 run: random 0.605 and causal 0.075, as in the Task 6b note.)
- [x] **Step 5:** `make check`. Gate: core complete (4 systems x 3 protocols x 2 languages with cluster-bootstrap intervals, plus the cross-lingual pool); if not, all later tasks stop.

(2026-12-13: every cell has its final rows in `data/processed/core/`. Gap in S@10, seed 0, Polish/English: BM25 0.539/0.502, e5 0.661/0.584, mmlw 0.658/0.616, e5 + bge 0.635/0.605; `pol+eng`: 0.471, 0.653, 0.563, 0.604. Answerability is over 99% of each; pool size and composition stay within 0.004. The gate and C14 stay open for the date audit.)
(2026-12-21: recomputed with page dates into `data/processed/core/corrected/`; BM25 rerun in full, the other systems from saved hits. Causal S@10 is 0.002-0.003 in Polish and 0.012-0.016 in English; on 770 answerable English posts it is 0.07 to 0.11 below the random pool. The dense systems still need a rerun with `--dates` on EDEN; for BM25 the saved hits overstate that score by 0.03.)
(2026-12-25: gate closed. All four systems rerun with corrected dates under the three pools, both languages and the cross-lingual pool. English causal S@10 is 0.012-0.015; H2 is not supported for any system. Polish has 10 answerable posts, so it is a case study.)

### Task 9: Failure coding and judge validation

- [x] **Step 1:** Script that samples 50 queries passing under random and failing under causal (fixed seed) into a gitignored annotation sheet; test the sampler on the synthetic corpus.

(2026-12-10: the PoC scripts write per-query hits with `--query-hits` (ids only); `scripts/failure_sheet.py` draws 25 Polish and 25 English failures round-robin over systems (not system families), each post once, into `data/processed/failure_sheet.csv` with texts and empty `code_a`/`code_b`, and never overwrites it. The sampler is tested on hand-built hits rows, not the synthetic corpus. `cohen_kappa` is tested for Step 2; `--kappa` prints kappa and code counts only.)
(2026-12-13: the sheet is now one workbook per annotator, `data/processed/failures_a.xlsx` and `failures_b.xlsx`, with dates, links and the top 5 earlier BM25 fact-checks in the post's language and in the others (searched in English translation), without gold. Drawn from the final hits; all 50 queries are unanswerable, so `lexical_leakage`, which needs an earlier gold fact-check, cannot occur in this sample. Codes and rules: [[Failure codebook]], a draft to freeze before coding.)
- [ ] **Step 2:** Two annotators code the sheet with the codebook; compute Cohen's kappa with a tested helper. Errors are reported in aggregate only.
- ~~**Step 3:** Judge validation on AMC-16K if it has arrived; otherwise the sibling labels are reported as unvalidated.~~

(2026-12-15: dropped. The team fills every annotation by hand, failure codes and date audit alike; no LLM labels, judges or pre-annotation anywhere, so AMC-16K is not needed.)

### Task 10: Ranking reversal and venue decision

- [x] **Step 1:** Test: Kendall tau with a bootstrap interval on two known rankings. Implement; run the test.

(2026-12-12: `ranking_change` in `stats.py`, printed by `scripts/ranking_reversal.py`. Step 2 waits for the float32 mmlw rows.)

- [x] **Step 2:** Rank the 4 systems under random and causal; list every pairwise reversal with its significance and whether the best system changes.

(2026-12-13: no reversal is significant. Kendall tau-b: Polish 0.18 (-0.55 to 0.55), English 0.67 (0.33 to 1.00), `pol+eng` 0.67 (-0.18 to 0.67). The best system changes in all three, from e5 (Polish, `pol+eng`) or mmlw (English) to e5 + bge, but by at most 0.0044 in the causal pool with Holm-adjusted p of 0.29 or more.)

- [ ] **Step 3:** Apply the Project plan venue rule and record the decision in this plan. `make check`.

### Task 11: Release check

- [x] **Step 1:** Test: a check that fails when a tracked file contains post text or id lists (scan the git index for columns or values from the raw data). Run it on the repository.
- [x] **Step 2:** Licence table for datasets, models and tools.
- [x] **Step 3:** Update the stale project note `knowledge/temporal-fact-checked-retrieval-eval.md` and the Project plan status.

(2026-12-12: `scripts/release_check.py` finds nothing in the tracked files; one-off runs over the git history and the text of the committed PDFs were clean too. It does not find texts under 10 words, lists under 20 ids or ids under 5 digits. Licence table: `data/README.md`. Rerun the check before the Phase 3 release.)

### Task 12: Core+ (only if the core gate held and GPU time is confirmed)

- [ ] **Step 1:** LLM-scale reranking over one shared first-stage list, as one more `score_fn` wrapper (Part 2, Task 6 pattern).
- [ ] **Step 2:** RQ4 only if Step 1 finished; unfinished work is reported as exploratory.

The extended tier of the Project plan (Task 5 there) stays out of this plan.

### Task 13: Phase 3 report

- [ ] **Step 1:** Results section from the results file only: three runs with spread for the main comparison, measurement procedures, metric choice for rare positives. Build the PDF.
- [ ] **Step 2:** At least 20 classified errors with counts (from Part 2, Task 9), limitations each with its consequence, self-contained captions. Build the PDF.
- [ ] **Step 3:** Reproducibility checklist (`reproducibility-checklist.tex`): seeds, versions, commands, runtime and memory. Test: rerun one command from it and match the reported number.
- [ ] **Step 4:** Rebuttal updated for every review and Q&A question since Phase 2. Build the PDF.
- [ ] **Step 5:** `make check`; final PDFs from a clean build.
