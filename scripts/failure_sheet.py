"""Write the failure-coding workbooks from per-query hits, or report Cohen's kappa.

Usage: uv run python scripts/failure_sheet.py [data/raw] --dates CSV --hits HITS [...]
       uv run python scripts/failure_sheet.py --kappa
Draws 50 answerable queries hit under the random pool and missed under the causal pool
(seed 0), spread over the systems of the ``--query-hits`` files: up to 25 Polish, the
rest English. Writes ``failures_a.xlsx`` and ``failures_b.xlsx`` to ``--out``, one per
annotator, with texts, dates (``--dates``: the CSV of ``corrected_dates.py``), gold
fact-checks and top BM25 matches before the post. Annotators type the code numbers of
``knowledge/handbook/Failure codebook.md``. Existing workbooks are not overwritten.
``--kappa`` prints kappa and code counts only, never text.
"""

import argparse
import ast
import csv
from collections import Counter
from pathlib import Path
from textwrap import shorten

from openpyxl import Workbook
from poc_bm25 import _texts, load_v2
from workbook import add_tab, read_tab, save_new

from temporal_fact_checked_retrieval_eval.dataset import GoldPair, earliest_time
from temporal_fact_checked_retrieval_eval.poc import bm25_score_fn
from temporal_fact_checked_retrieval_eval.protocols import answerable
from temporal_fact_checked_retrieval_eval.stats import (
    cohen_kappa,
    earlier_top,
    sample_failures,
)

CODEBOOK = Path("knowledge/handbook/Failure codebook.md")
ANNOTATORS = ("a", "b")
CANDIDATES = 5
"""Earlier fact-checks shown per query beside the gold ones."""
SHOWN = 220
"""Characters of a candidate or of the image text shown, to keep the rows readable."""
WIDTHS = {
    "nr": 4, "code": 6, "note": 22, "post": 75, "missed_gold": 60, "url": 14,
    "other_earlier": 95, "later_gold": 75, "language": 9, "system": 9, "post_id": 9,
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


def failure_rows(
    root: Path, dates: Path, hits_files: list[Path], n: int
) -> list[dict[str, str]]:
    """Sample ``n`` failures, at most half of them Polish, as workbook rows."""
    hits: list[dict[str, str]] = []
    for path in hits_files:
        with path.open(newline="", encoding="utf-8") as handle:
            hits += csv.DictReader(handle)
    with dates.open(newline="", encoding="utf-8") as handle:
        page_dated = {r["fact_check_id"] for r in csv.DictReader(handle)}
    corpus, fc_texts, post_texts = load_v2(root, dates)
    folder = root / "multiclaim_v2"
    posts_en = _texts(folder / "posts.csv", "post_id", ("post_body_en",))
    ocr = _texts(folder / "posts.csv", "post_id", ("ocr",))
    instances = _texts(folder / "fact_checks.csv", "fact_check_id", ("instances",))

    def link(fact_check_id: str) -> str:
        links = ast.literal_eval(instances[fact_check_id])
        return str(min(links, key=lambda dated: dated[0] or float("inf"))[1])

    def show(fact_check_id: str, text: str) -> str:
        dated = earliest_time(corpus.fact_checks[fact_check_id].instances)
        stamp = f"{dated:%Y-%m-%d %H:%M} UTC" if dated else "no date"
        source = "page" if fact_check_id in page_dated else "dataset"
        return f"[{stamp}, {source}] {text}\n{link(fact_check_id)}"

    rows: list[dict[str, str]] = []
    for language, size in (("pol", n // 2), ("eng", n)):
        pool = corpus.language_slice(language)
        score = bm25_score_fn(pool, fc_texts, post_texts)
        sample = sample_failures(hits, language, size - len(rows), seed=0)
        for system, post_id in sample:
            posted = earliest_time(pool.posts[post_id].instances)
            gold = [p.fact_check_id for p in pool.pairs if p.post_id == post_id]
            ranked = earlier_top(pool, post_id, score(post_id), len(pool.fact_checks))
            ranks = {f: str(i) for i, f in enumerate(ranked, start=1) if f in gold}
            earlier = [f for f in gold if answerable(pool, GoldPair(post_id, f))]
            if not earlier:
                msg = f"post {post_id} has no earlier gold: hits made with other dates"
                raise ValueError(msg)
            candidates = [f for f in ranked if f not in gold][:CANDIDATES]
            image = " ".join(part[0] for part in ast.literal_eval(ocr[post_id] or "[]"))
            post = {
                "post_time_utc": f"{posted:%Y-%m-%d %H:%M}",
                "post_text": post_texts[post_id],
                "image_text": shorten(image, SHOWN),
                "post_text_en": "" if language == "eng" else posts_en[post_id],
            }
            rows.append({
                "nr": str(len(rows) + 1),
                "language": language,
                "system": system,
                "post_id": post_id,
                "post": "\n".join(f"{k}: {v}" for k, v in post.items() if v),
                "missed_gold": "\n".join(
                    f"bm25_rank {ranks.get(f, 'no match')} {show(f, fc_texts[f])}"
                    for f in earlier
                ),
                "url": link(earlier[0]),
                "later_gold": "\n".join(
                    show(f, fc_texts[f]) for f in gold if f not in earlier
                ),
                "other_earlier": "\n".join(
                    f"{i}. {show(f, shorten(fc_texts[f], SHOWN))}"
                    for i, f in enumerate(candidates, start=1)
                ),
            })
        print(f"{language}: {len(sample)} queries")
    return rows


def report_kappa(paths: list[Path]) -> None:
    """Print kappa and code counts per language for the rows both annotators coded."""
    first, second = (
        {r["post_id"]: r for r in read_tab(path, "failures")} for path in paths
    )
    names = {row["Order"]: row["Code"] for row in read_tab(paths[0], "codes")}
    coded = [
        (r["language"], r["code"], second[post]["code"])
        for post, r in first.items()
        if r["code"] and second[post]["code"]
    ]
    one_only = sum(bool(r["code"]) != bool(second[p]["code"]) for p, r in first.items())
    print(f"{len(coded)} of {len(first)} coded by both, {one_only} by one only")
    unknown = {code for _, *pair in coded for code in pair} - set(names)
    if unknown:
        msg = f"codes outside the codebook: {sorted(unknown)}"
        raise ValueError(msg)
    for language in ("pol", "eng", None):
        part = [(a, b) for lang, a, b in coded if language in (None, lang)]
        if not part:
            continue
        a, b = [names[x] for x, _ in part], [names[y] for _, y in part]
        kappa = cohen_kappa(a, b)
        print(f"{language or 'all'}: n={len(part)} kappa={kappa:.3f}")
        print(f"  codes a: {dict(Counter(a))}  b: {dict(Counter(b))}")


def main() -> None:
    """Write the workbooks, or report kappa with ``--kappa``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--hits", type=Path, nargs="+", default=[])
    parser.add_argument("--dates", type=Path)
    parser.add_argument("--n", type=int, default=50, help="queries in all")
    parser.add_argument("--kappa", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    paths = [args.out / f"failures_{name}.xlsx" for name in ANNOTATORS]
    if args.kappa:
        report_kappa(paths)
        return
    if not (args.hits and args.dates):
        parser.error("give --hits and --dates, or --kappa")
    for path in paths:
        if path.exists():
            parser.error(f"{path} exists; move it aside to draw a new sample")
    rows = failure_rows(args.root, args.dates, args.hits, args.n)
    for path in paths:
        book = Workbook()
        choices = {"code": [row["Order"] for row in codes()], "note": ()}
        legend = "\n".join(f"{row['Order']} {row['Code']}" for row in codes())
        add_tab(book, "failures", rows, WIDTHS, choices, freeze="D2", prompt=legend)
        add_tab(book, "codes", codes(), {"Order": 8, "Code": 20, "Question": 110}, {})
        save_new(book, path)
        print(f"written to {path}")


if __name__ == "__main__":
    main()
