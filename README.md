<div align="center">
  <h1>temporal-fact-checked-retrieval-eval</h1>
  <p><strong>Retrieval that cannot see the future: a causal evaluation protocol for previously fact-checked claim retrieval.</strong></p>
  <p>Time-respecting indexes, answerability-aware metrics and a Polish focus, on MultiClaim.</p>
  <p>
    <a href="https://github.com/Pawlo77/temporal-fact-checked-retrieval-eval/actions/workflows/test.yaml"><img src="https://github.com/Pawlo77/temporal-fact-checked-retrieval-eval/actions/workflows/test.yaml/badge.svg" alt="Pytest"></a>
    <a href="https://github.com/Pawlo77/temporal-fact-checked-retrieval-eval/actions/workflows/prek.yaml"><img src="https://github.com/Pawlo77/temporal-fact-checked-retrieval-eval/actions/workflows/prek.yaml/badge.svg" alt="Prek Checks"></a>
    <a href="https://github.com/Pawlo77/temporal-fact-checked-retrieval-eval/actions/workflows/codeql.yaml"><img src="https://github.com/Pawlo77/temporal-fact-checked-retrieval-eval/actions/workflows/codeql.yaml/badge.svg" alt="CodeQL"></a>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.12-blue.svg" alt="Python 3.12"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-blue.svg" alt="License"></a>
  </p>
</div>

Previously fact-checked claim retrieval (PFCR) matches a social media post against an archive of fact-checks. Standard benchmarks (MultiClaim, SemEval-2025 Task 7) score systems against an index that also holds fact-checks published after the post, while a fact-checker searching on the day of the post only has the earlier archive. This project measures how much reported performance survives when the index holds only fact-checks published before each query post. It separates the reasons for the drop and releases the protocol for reuse.

> **Status:** proof of concept. BM25 and multilingual-e5 (Polish, English) and mmlw (Polish) are scored under the random, size-matched and strict causal pools; the report and the rebuttal are in [`report/checkpoint_2/`](report/checkpoint_2/). The reranker, the margins and the cross-lingual pool are not run yet.

## What the project does

- **A causal protocol.** Per-query pools of earlier fact-checks and a size-matched random control. The split separates four effects: the gold fact-check not existing yet, a smaller pool, training-data leakage, and missing labels for earlier fact-checks of the same claim.
- **Answerability-aware metrics.** Success@10 reported unconditionally and on answerable queries, with paired-bootstrap intervals over queries (cluster bootstrap planned); MRR and time-to-findability are planned.
- **A ranking check (planned).** Whether the order of retrieval systems changes between the random and the causal protocol.
- **A Polish focus.** Polish is the headline language and English the control; an extended tier adds Spanish, German, Turkish, Czech and Slovak to test whether the penalty tracks archive density.

## Scope

| Tier | Contents |
|---|---|
| Core (the brief) | Polish and English; BM25 with full-corpus statistics (earlier-fact-check statistics planned), multilingual-e5-large, a cross-lingual or Polish encoder, bge-reranker-v2-m3; random, strict causal and size-matched protocols; gap decomposition; 50 hand-coded failing queries |
| Extended (gated) | Sibling qrels with an LLM judge panel, more languages, a second dated dataset, a fine-tuned retriever, LLM rerankers from several families (Gemma 3, Apertus, Olmo 3, Llama 3.3, Bielik, Qwen3) |

Out of scope: a new retrieval architecture, judging claim veracity, language-bias analysis. The full plan, with tasks, decision gates and risks, is in [`plans/`](plans/).

## Data and ethics

MultiClaim (Pikuliak et al., EMNLP 2023; [kinit-sk/multiclaim](https://github.com/kinit-sk/multiclaim)) and the SemEval-2025 Task 7 release. The Zenodo records are access-restricted and research-only: access is requested with an institutional address naming every team member, and the data is never committed or shared outside the named members. No post text appears in the repository, the report or any release; releases contain code only: the id lists stay confidential at the dataset authors' request. Errors are reported in aggregate, with no ranked list of outlets or authors.

## Reproduce the BM25 result

The commands below are for Linux or macOS; on Windows, use WSL.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then clone and install (Python 3.12 is fetched by uv):

   ```bash
   git clone https://github.com/Pawlo77/temporal-fact-checked-retrieval-eval.git
   cd temporal-fact-checked-retrieval-eval
   uv sync
   ```

2. Check the installation without any restricted data:

   ```bash
   uv run pytest tests/test_poc.py tests/test_protocols.py
   ```

3. Request MultiClaim v2 on [Zenodo, record 15413169](https://zenodo.org/records/15413169) (researchers only, non-commercial) and place `fact_checks.csv`, `posts.csv` and `fact_check_post_mapping.csv` in `data/raw/multiclaim_v2/`, which git ignores ([`data/README.md`](data/README.md)).
4. Run Polish BM25; it takes seconds on a laptop and prints scores only, never text:

   ```bash
   uv run python scripts/poc_bm25.py data/raw pol
   ```

Expected Success@10 (key `s10`, first entry of `runs`) over 1,367 queries, 152 of them answerable. The table below uses seed 0; Table~5 of the report averages seeds 0--2, so its size-matched value is 0.484 rather than 0.486.

| Pool | All queries | Answerable only |
|---|---|---|
| `random` | 0.631 | 0.829 |
| `size_matched` (seed 0) | 0.486 | 0.822 |
| `causal` | 0.091 | 0.822 |

English takes longer (`eng` instead of `pol`). The dense encoders use `uv run --extra dense python scripts/poc_dense.py e5 data/raw pol` (or `mmlw`) and download the model first. Corpus statistics: `uv run python scripts/corpus_stats.py data/raw`.

## Repository layout

| Path | Contents |
|---|---|
| `src/temporal_fact_checked_retrieval_eval/` | package: `dataset`, `protocols`, `poc`, `stats`, `plotting`, `training`, `orchestration`, `config` |
| `configs/` | experiment configuration |
| `plans/` | one folder per plan: the project plan with its topic research, language scope, LLM selection and risk register |
| `research/` | one note per paper read, in five areas, with verified citations |
| `knowledge/` | Obsidian vault: the assigned brief and the EDEN cluster guide (`knowledge/compute/`) |
| `report/` | LaTeX report |
| `notebooks/`, `outputs/` | analysis notebooks and run outputs, kept out of git |

The repository root is an Obsidian vault; notes link with `[[wikilinks]]` and `make vault-check` validates them. Setup, quality gates and the pull-request workflow are in [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Citing

See [`CITATION.cff`](CITATION.cff); GitHub's "Cite this repository" button renders it as APA or BibTeX.

## License

Apache License 2.0. See [LICENSE](LICENSE).

Copyright 2026 Pawel Pozorski.
