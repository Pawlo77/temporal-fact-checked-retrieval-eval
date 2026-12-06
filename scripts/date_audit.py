"""Write a seeded sample of gold pairs to a gitignored sheet for the manual date audit.

Usage: uv run python scripts/date_audit.py [data/raw] [--n 100] [--out CSV]
Samples ``--n`` gold pairs per language (Polish and English, seed 0) from MultiClaim
v2 into ``data/processed/date_audit.csv``: ids, the dataset dates of post and
fact-check, and each dated fact-check instance as ``date|url``. Only pairs with a
dated fact-check are drawn; sampling is per pair, so a fact-check linked to many
posts is likelier to appear. Posts carry a platform, not a URL, so only fact-check
dates can be checked against live pages. The empty columns
``page_date``, ``agrees``, ``lag_days`` and ``note`` are filled by hand. Prints
counts only.
"""

import argparse
import ast
import csv
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from poc_bm25 import _texts

from temporal_fact_checked_retrieval_eval.dataset import earliest_time
from temporal_fact_checked_retrieval_eval.dataset.multiclaim import load_multiclaim
from temporal_fact_checked_retrieval_eval.stats import sample_pairs

COLUMNS = (
    "language",
    "post_id",
    "fact_check_id",
    "relationship",
    "post_time",
    "fact_check_time",
    "fact_check_urls",
    "page_date",
    "agrees",
    "lag_days",
    "note",
)


def main() -> None:
    """Sample each language and write one sheet row per pair."""
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    args.add_argument("--n", type=int, default=100)
    args.add_argument("--out", type=Path, default=Path("data/processed/date_audit.csv"))
    opts = args.parse_args()
    folder = opts.root / "multiclaim_v2"
    corpus = load_multiclaim(
        fact_checks_csv=folder / "fact_checks.csv",
        posts_csv=folder / "posts.csv",
        mapping_csv=folder / "fact_check_post_mapping.csv",
    )
    # The loader keeps instance dates only; the URLs are in the raw column.
    instances = _texts(folder / "fact_checks.csv", "fact_check_id", ("instances",))
    opts.out.parent.mkdir(parents=True, exist_ok=True)
    with opts.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        for language in ("pol", "eng"):
            sub = corpus.language_slice(language)
            dated = tuple(
                p
                for p in sub.pairs
                if earliest_time(sub.fact_checks[p.fact_check_id].instances)
            )
            sample = sample_pairs(replace(sub, pairs=dated), opts.n, seed=0)
            for pair in sample:
                urls = [
                    f"{datetime.fromtimestamp(float(time), UTC):%Y-%m-%d}|{url}"
                    for time, url in ast.literal_eval(instances[pair.fact_check_id])
                    if time is not None
                ]
                writer.writerow({
                    "language": language,
                    "post_id": pair.post_id,
                    "fact_check_id": pair.fact_check_id,
                    "relationship": pair.relationship or "",
                    "post_time": earliest_time(corpus.posts[pair.post_id].instances),
                    "fact_check_time": earliest_time(
                        corpus.fact_checks[pair.fact_check_id].instances
                    ),
                    "fact_check_urls": " ".join(urls),
                })
            print(f"{language}: {len(sample)} pairs")
    print(f"written to {opts.out}")


if __name__ == "__main__":
    main()
