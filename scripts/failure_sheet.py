"""Write the failure-coding workbooks from per-query hits, or report Cohen's kappa.

Usage: uv run python scripts/failure_sheet.py [data/raw] --hits HITS [HITS ...]
       uv run python scripts/failure_sheet.py --kappa
Draws 25 Polish and 25 English queries hit under the random pool and missed under the
causal pool (seed 0), spread over the systems of the ``--query-hits`` files, into
``data/processed/failures_a.xlsx`` and ``failures_b.xlsx``, one per annotator, with
texts, dates and the top BM25 fact-checks dated before the post. The codes come from
``knowledge/handbook/Failure codebook.md``. An existing workbook is never overwritten.
``--kappa`` prints kappa and code counts only, never text.
"""

import argparse
import ast
import csv
from collections import Counter
from dataclasses import replace
from pathlib import Path
from textwrap import shorten

from openpyxl import Workbook
from poc_bm25 import _texts, load_v2
from workbook import add_tab, read_tab, save_new

from temporal_fact_checked_retrieval_eval.dataset import earliest_time
from temporal_fact_checked_retrieval_eval.poc import bm25_score_fn
from temporal_fact_checked_retrieval_eval.stats import (
    cohen_kappa,
    earlier_top,
    sample_failures,
)

CODEBOOK = Path("knowledge/handbook/Failure codebook.md")
ANNOTATORS = ("a", "b")
CANDIDATES = 5
"""Earlier fact-checks shown per query, for the post's language and for the others."""
SHOWN = 220
"""Characters of a candidate or of the image text shown, to keep the rows readable."""
WIDTHS = {
    "language": 9, "post_id": 9, "code": 19, "note": 28, "post_time_utc": 17,
    "post_text": 70, "post_text_en": 55, "image_text": 35, "gold": 55, "url": 40,
    "earlier_same_language": 80, "earlier_other_languages": 80,
}  # fmt: skip


def codes() -> list[dict[str, str]]:
    """Return the rows of the codebook table."""
    table = [
        [cell.strip() for cell in line.strip("|\n").split("|")]
        for line in CODEBOOK.read_text(encoding="utf-8").splitlines()
        if line.startswith("|")
    ]
    header, _, *rows = table
    return [dict(zip(header, row, strict=True)) for row in rows]


def failure_rows(root: Path, hits_files: list[Path], n: int) -> list[dict[str, str]]:
    """Sample ``n`` failures per language and return their workbook rows."""
    hits: list[dict[str, str]] = []
    for path in hits_files:
        with path.open(newline="", encoding="utf-8") as handle:
            hits += csv.DictReader(handle)
    corpus, fc_texts, post_texts = load_v2(root)
    folder = root / "multiclaim_v2"
    fc_en = _texts(
        folder / "fact_checks.csv", "fact_check_id", ("claim_en", "title_en")
    )
    posts_en = _texts(folder / "posts.csv", "post_id", ("post_body_en",))
    ocr = _texts(folder / "posts.csv", "post_id", ("ocr",))
    instances = _texts(folder / "fact_checks.csv", "fact_check_id", ("instances",))
    gold: dict[str, list[str]] = {}
    for pair in corpus.pairs:
        gold.setdefault(pair.post_id, []).append(pair.fact_check_id)

    def link(fact_check_id: str) -> str:
        links = ast.literal_eval(instances[fact_check_id])
        return str(min(links, key=lambda dated: dated[0] or float("inf"))[1])

    def show(fact_check_id: str, text: str) -> str:
        fact_check = corpus.fact_checks[fact_check_id]
        dated = earliest_time(fact_check.instances)
        stamp = f"{dated:%Y-%m-%d %H:%M}" if dated else "no date"
        return f"[{stamp} UTC {fact_check.language}] {text}\n{link(fact_check_id)}"

    rows = []
    for language in ("pol", "eng"):
        same = corpus.language_slice(language)
        other = replace(
            corpus,
            fact_checks={
                k: f for k, f in corpus.fact_checks.items() if f.language != language
            },
        )
        # Other languages are searched and shown in the dataset's English translation.
        searches = {
            "earlier_same_language": (
                same,
                bm25_score_fn(same, fc_texts, post_texts),
                fc_texts,
            ),
            "earlier_other_languages": (
                other,
                bm25_score_fn(other, fc_en, posts_en),
                fc_en,
            ),
        }
        sample = sample_failures(hits, language, n, seed=0)
        for _, post_id in sample:
            posted = earliest_time(corpus.posts[post_id].instances)
            row = {
                "language": language,
                "post_id": post_id,
                "post_time_utc": f"{posted:%Y-%m-%d %H:%M}",
                "post_text": post_texts[post_id],
                "post_text_en": "" if language == "eng" else posts_en[post_id],
                "image_text": shorten(
                    " ".join(
                        part[0] for part in ast.literal_eval(ocr[post_id] or "[]")
                    ),
                    SHOWN,
                ),
                "gold": "\n".join(show(f, fc_texts[f]) for f in gold[post_id]),
                "url": link(gold[post_id][0]),
            }
            for name, (pool, score, texts) in searches.items():
                # The post's own gold has its column, so it is no candidate here.
                k = CANDIDATES + len(gold[post_id])
                top = earlier_top(pool, post_id, score(post_id), k)
                top = [f for f in top if f not in gold[post_id]][:CANDIDATES]
                row[name] = "\n".join(show(f, shorten(texts[f], SHOWN)) for f in top)
            rows.append(row)
        print(f"{language}: {len(sample)} queries")
    return rows


def report_kappa(paths: list[Path]) -> None:
    """Print kappa and code counts per language for the rows both annotators coded."""
    first, second = (
        {r["post_id"]: r for r in read_tab(path, "failures")} for path in paths
    )
    allowed = {row["Code"] for row in read_tab(paths[0], "codes")}
    coded = [
        (r["language"], r["code"], second[post]["code"])
        for post, r in first.items()
        if r["code"] and second[post]["code"]
    ]
    one_only = sum(bool(r["code"]) != bool(second[p]["code"]) for p, r in first.items())
    print(f"{len(coded)} of {len(first)} coded by both, {one_only} by one only")
    unknown = {code for _, *pair in coded for code in pair} - allowed
    if unknown:
        msg = f"codes outside the codebook: {sorted(unknown)}"
        raise ValueError(msg)
    for language in ("pol", "eng", None):
        part = [(a, b) for lang, a, b in coded if language in (None, lang)]
        if not part:
            continue
        a, b = [x for x, _ in part], [y for _, y in part]
        kappa = cohen_kappa(a, b)
        print(f"{language or 'all'}: n={len(part)} kappa={kappa:.3f}")
        print(f"  codes a: {dict(Counter(a))}  b: {dict(Counter(b))}")


def main() -> None:
    """Write the workbooks, or report kappa with ``--kappa``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--hits", type=Path, nargs="+", default=[])
    parser.add_argument("--n", type=int, default=25, help="queries per language")
    parser.add_argument("--kappa", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    paths = [args.out / f"failures_{name}.xlsx" for name in ANNOTATORS]
    if args.kappa:
        report_kappa(paths)
        return
    if not args.hits:
        parser.error("give --hits or --kappa")
    for path in paths:
        if path.exists():
            parser.error(f"{path} exists; move it aside to draw a new sample")
    rows = failure_rows(args.root, args.hits, args.n)
    for path in paths:
        book = Workbook()
        choices = {"code": [row["Code"] for row in codes()], "note": ()}
        add_tab(book, "failures", rows, WIDTHS, choices, freeze="E2")
        add_tab(book, "codes", codes(), {"Order": 8, "Code": 20, "Question": 110}, {})
        save_new(book, path)
        print(f"written to {path}")


if __name__ == "__main__":
    main()
