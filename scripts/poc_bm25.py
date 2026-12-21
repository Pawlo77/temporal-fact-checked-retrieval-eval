"""Run the BM25 proof of concept on MultiClaim v2; print JSON (scores only).

Usage: uv run python scripts/poc_bm25.py [data/raw] [language[:n] ...] [--results CSV]
Language slices (default pol eng); ``eng:3000`` samples 3000 queries;
``pol+eng`` scores the Polish queries against Polish and English fact-checks. The query
set is the dated posts with a gold fact-check, scored under the random,
size-matched and causal pools. Reports wall time and peak memory too. Post text
is read locally and never printed. ``--results`` appends one row per pool and seed.
``--margin-days`` keeps only fact-checks dated more than that many days before the post.
``--dates`` corrects the fact-check dates (``scripts/corrected_dates.py``).
``--causal-stats`` takes term statistics from each post's causal pool only.
"""

import argparse
import csv
import json
import sys
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus
from temporal_fact_checked_retrieval_eval.dataset.multiclaim import load_multiclaim
from temporal_fact_checked_retrieval_eval.poc import (
    bm25_score_fn,
    causal_bm25_score_fn,
    run_languages,
)


def _texts(
    path: Path,
    key: str,
    columns: tuple[str, ...],
    parse: Callable[[str], str] = str,
) -> dict[str, str]:
    """Map an id column to the joined, ``parse``d text of ``columns``."""
    csv.field_size_limit(sys.maxsize)
    with path.open(newline="", encoding="utf-8") as handle:
        return {
            row[key]: " ".join(parse(row[c]) for c in columns)
            for row in csv.DictReader(handle)
        }


def load_v2(
    root: Path, dates: Path | None = None
) -> tuple[DatedCorpus, dict[str, str], dict[str, str]]:
    """Return the MultiClaim v2 corpus with its fact-check and post texts.

    ``dates`` is the CSV of ``scripts/corrected_dates.py``; without it the corpus keeps
    the dates of the dataset.
    """
    folder = root / "multiclaim_v2"
    corpus = load_multiclaim(
        fact_checks_csv=folder / "fact_checks.csv",
        posts_csv=folder / "posts.csv",
        mapping_csv=folder / "fact_check_post_mapping.csv",
    )
    if dates:
        with dates.open(newline="", encoding="utf-8") as handle:
            corpus = corpus.with_page_times({
                r["fact_check_id"]: datetime.fromisoformat(r["time"])
                for r in csv.DictReader(handle)
            })
    fc_texts = _texts(folder / "fact_checks.csv", "fact_check_id", ("claim", "title"))
    return corpus, fc_texts, _texts(folder / "posts.csv", "post_id", ("post_body",))


def parser(
    description: str | None, parents: Sequence[argparse.ArgumentParser] = ()
) -> argparse.ArgumentParser:
    """Return the arguments shared by the proof-of-concept scripts."""
    args = argparse.ArgumentParser(description=description, parents=parents)
    args.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    args.add_argument("languages", nargs="*", default=["pol", "eng"])
    args.add_argument("--results", type=Path, help="CSV to append the result rows to")
    args.add_argument(
        "--margin-days", type=int, default=0, help="causal pool margin in days"
    )
    args.add_argument(
        "--dates", type=Path, help="CSV of page times, see corrected_dates.py"
    )
    args.add_argument(
        "--query-hits", type=Path, help="CSV to append per-query hits to (ids only)"
    )
    return args


def main() -> None:
    """Print the summary of each language, one run per size-matched seed."""
    causal_arg = argparse.ArgumentParser(add_help=False)
    causal_arg.add_argument(
        "--causal-stats",
        action="store_true",
        help="term statistics from each post's causal pool only (system bm25_causal)",
    )
    args = parser(__doc__, parents=[causal_arg]).parse_args()
    corpus, fc_texts, post_texts = load_v2(args.root, args.dates)
    out = run_languages(
        corpus,
        args.languages,
        lambda sub, _queries: (
            causal_bm25_score_fn(
                sub, fc_texts, post_texts, margin_days=args.margin_days
            )
            if args.causal_stats
            else bm25_score_fn(sub, fc_texts, post_texts)
        ),
        system="bm25_causal" if args.causal_stats else "bm25",
        model_id="bm25s default, \\w+ tokens",
        results=args.results,
        margin_days=args.margin_days,
        texts=(post_texts, fc_texts),
        query_hits=args.query_hits,
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
