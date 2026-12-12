# Data

Raw datasets are access-restricted and research-only (MultiClaim v1/v2, SemEval-2025
Task 7) — never commit them. This `data/` tree is gitignored; only this README is
tracked.

## Layout

| Path | Contents |
|---|---|
| `raw/multiclaim_v1/` | MultiClaim v1: `fact_checks.csv`, `posts.csv`, `fact_check_post_mapping (1).csv` |
| `raw/multiclaim_v2/` | MultiClaim v2: same files plus `relationship` column |
| `raw/multiclaimnet/` | MultiClaimNet claim clusters: `ClaimCheck.csv`, `ClaimMatch.csv`, `MultiClaim.csv` |
| `raw/semeval2025_task7/` | SemEval-2025 Task 7 (unzipped): `train_dev_sets/`, `test_set/`, `baselines/`, `scripts/` |
| `processed/` | Derived artifacts (dedup merge, frozen split, results) — never committed |

Loaders live in `src/temporal_fact_checked_retrieval_eval/dataset/`; `multiclaim.py`
reads v1/v2, `synthetic.py` builds a synthetic fixture for tests. No post text is
ever committed anywhere in the repository.

`uv run python scripts/release_check.py` fails when a tracked file holds MultiClaim text
or an id list. Run it before every release; it needs the raw data, so CI does not.

## Licences

Checked 2026-12-12 against the Zenodo records, the Hugging Face model cards and the
installed package metadata. Nothing below is redistributed; our code is GPL-3.0-only.

| Dataset | Source | Licence or terms |
|---|---|---|
| MultiClaim v1 | Zenodo 7737983 | Restricted record, no licence field; research use only, no re-sharing |
| MultiClaim v2 | Zenodo 15413169 | Restricted record: researchers only, non-commercial research (EU Directive 2019/790), no re-sharing |
| SemEval-2025 Task 7 | Zenodo 14989176 | Restricted record, same terms as MultiClaim |
| MultiClaimNet | Zenodo 15100352 | CC BY 4.0; access on request |
| AMC-16K | Dataset authors | CC BY-NC-SA 4.0; requested 2026-11-11, not received |

| Model | Licence |
|---|---|
| intfloat/multilingual-e5-large | MIT |
| sdadas/mmlw-retrieval-roberta-large | Apache-2.0 |
| BAAI/bge-reranker-v2-m3 | Apache-2.0 |

| Main tools | Licence |
|---|---|
| bm25s, PyYAML, pytest, ruff, mypy, prek | MIT |
| sentence-transformers, transformers, MLflow | Apache-2.0 |
| pandas, seaborn | BSD-3-Clause |
| NumPy, PyTorch | BSD-3-Clause, with bundled parts under other permissive licences |
| matplotlib | matplotlib licence (PSF-based) |
| tqdm | MPL-2.0 and MIT |
