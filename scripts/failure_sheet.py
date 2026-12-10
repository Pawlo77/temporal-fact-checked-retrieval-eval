"""Write the failure-coding sheet from per-query hits, or report its Cohen's kappa.

Usage: uv run python scripts/failure_sheet.py [data/raw] --hits HITS [HITS ...]
       uv run python scripts/failure_sheet.py --kappa
Draws 25 Polish and 25 English queries hit under the random pool and missed under the
causal pool (seed 0), spread over the systems of the ``--query-hits`` files (keep them
under the gitignored ``data/processed/``), into ``data/processed/failure_sheet.csv``
with texts; an existing sheet is never overwritten. Two annotators fill ``code_a`` and
``code_b`` with one code each: answerability, lexical_leakage, narrative_drift,
cross_lingual_only, missing_label, timestamp_error, multimodal_only. ``--kappa``
prints kappa and code counts only, never text.
"""

import argparse
import csv
from collections import Counter
from pathlib import Path

from poc_bm25 import load_v2

from temporal_fact_checked_retrieval_eval.stats import cohen_kappa, sample_failures

SHEET = Path("data/processed/failure_sheet.csv")
"""Default sheet; it holds post text, so it stays under the gitignored data/."""
COLUMNS = (
    "language",
    "system",
    "post_id",
    "answerable",
    "gold_fact_check_ids",
    "post_text",
    "gold_texts",
    "code_a",
    "code_b",
    "note",
)


def write_sheet(root: Path, hits_files: list[Path], n: int, sheet: Path) -> None:
    """Sample ``n`` failures per language and write them with their texts."""
    hits: list[dict[str, str]] = []
    for path in hits_files:
        with path.open(newline="", encoding="utf-8") as handle:
            hits += csv.DictReader(handle)
    answerable = {(h["system"], h["post_id"]): h["answerable"] for h in hits}
    corpus, fc_texts, post_texts = load_v2(root)
    gold: dict[str, list[str]] = {}
    for pair in corpus.pairs:
        gold.setdefault(pair.post_id, []).append(pair.fact_check_id)
    sheet.parent.mkdir(parents=True, exist_ok=True)
    with sheet.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        for language in ("pol", "eng"):
            sample = sample_failures(hits, language, n, seed=0)
            for system, post_id in sample:
                ids = gold.get(post_id, [])
                writer.writerow({
                    "language": language,
                    "system": system,
                    "post_id": post_id,
                    "answerable": answerable[system, post_id],
                    "gold_fact_check_ids": " ".join(ids),
                    "post_text": post_texts.get(post_id, ""),
                    "gold_texts": " || ".join(fc_texts.get(i, "") for i in ids),
                })
            print(f"{language}: {len(sample)} queries")
    print(f"written to {sheet}")


def report_kappa(sheet: Path) -> None:
    """Print kappa and code counts per language for the rows both annotators coded."""
    with sheet.open(newline="", encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if r["code_a"] and r["code_b"]]
    for language in ("pol", "eng", None):
        part = [r for r in rows if language in (None, r["language"])]
        if not part:
            continue
        a, b = [r["code_a"] for r in part], [r["code_b"] for r in part]
        kappa = cohen_kappa(a, b)
        print(f"{language or 'all'}: n={len(part)} kappa={kappa:.3f}")
        print(f"  codes a: {dict(Counter(a))}  b: {dict(Counter(b))}")


def main() -> None:
    """Write the sheet, or report kappa with ``--kappa``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--hits", type=Path, nargs="+", default=[])
    parser.add_argument("--n", type=int, default=25, help="queries per language")
    parser.add_argument("--kappa", action="store_true")
    parser.add_argument("--sheet", type=Path, default=SHEET)
    args = parser.parse_args()
    if args.kappa:
        report_kappa(args.sheet)
    elif args.sheet.exists():
        parser.error(f"{args.sheet} exists; move it aside to draw a new sheet")
    elif args.hits:
        write_sheet(args.root, args.hits, args.n, args.sheet)
    else:
        parser.error("give --hits or --kappa")


if __name__ == "__main__":
    main()
