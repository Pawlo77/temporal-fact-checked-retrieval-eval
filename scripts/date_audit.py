"""Write the workbook for the manual date audit: ``data/processed/date_audit.xlsx``.

Usage: uv run python scripts/date_audit.py [data/raw] [--n 100] [--out XLSX]
[--same-day LANGUAGE]
Tab ``same_day``: the posts of one language (default Polish) that count as answerable
only because a gold fact-check without a time (stamped 00:00) has the date of the post;
the page's publication time decides. Tab ``sample``: ``--n`` gold pairs per language
(seed 0, drawn per pair, so a fact-check linked to many posts is likelier). Posts carry
a platform, not a URL, so only fact-check dates can be checked. ``url`` is the instance
with the earliest date. An existing workbook is never overwritten; prints counts only.
"""

import argparse
import ast
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from poc_bm25 import _texts
from workbook import add_tab, save_new

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    GoldPair,
    earliest_time,
)
from temporal_fact_checked_retrieval_eval.dataset.multiclaim import load_multiclaim
from temporal_fact_checked_retrieval_eval.stats import same_day_pairs, sample_pairs

WARSAW = ZoneInfo("Europe/Warsaw")
HOW_TO = (
    "Fill only the yellow columns. Do the tab same_day first, then sample.",
    "Open url and find when the page was first published, not when it was updated.",
    "page_date: that date as YYYY-MM-DD.",
    "page_time: the time as the page shows it, HH:MM; empty if none is shown.",
    "page_status: ok; only update date; no date; dead link.",
    "note: anything unusual, such as a time zone named on the page.",
    "dataset_date has no time when the dataset gives none (stamped 00:00).",
    "The data is restricted: keep this file on your disk, never in an online service.",
    "Fill it by hand: no LLM, chatbot or other AI tool may fill in or check a cell.",
)
"""Rules for the annotator, on the first tab."""
WIDTHS = {
    "language": 9, "post_id": 9, "fact_check_id": 13, "post_time_warsaw": 18,
    "dataset_date": 18, "url": 85, "page_date": 13, "page_time": 11, "page_status": 18,
    "note": 35, "other_urls": 60,
}  # fmt: skip
TO_FILL = {
    "page_date": (),
    "page_time": (),
    "page_status": ("ok", "only update date", "no date", "dead link"),
    "note": (),
}


def sheet_rows(
    corpus: DatedCorpus, pairs: Iterable[GoldPair], instances: dict[str, str]
) -> list[dict[str, str]]:
    """One row per pair, with the dated links of its fact-check, earliest first."""
    rows = []
    for pair in pairs:
        dated = sorted(
            (datetime.fromtimestamp(float(stamp), UTC), url)
            for stamp, url in ast.literal_eval(instances[pair.fact_check_id])
            if stamp is not None
        )
        posted = earliest_time(corpus.posts[pair.post_id].instances)
        local = posted.replace(tzinfo=UTC).astimezone(WARSAW) if posted else None
        date, url = dated[0]
        rows.append({
            "language": corpus.posts[pair.post_id].language or "",
            "post_id": pair.post_id,
            "fact_check_id": pair.fact_check_id,
            "post_time_warsaw": f"{local:%Y-%m-%d %H:%M}",
            "dataset_date": f"{date:%Y-%m-%d}"
            + ("" if date.time() == time(0) else f" {date:%H:%M} UTC"),
            "url": url,
            "other_urls": "\n".join(f"{d:%Y-%m-%d} {u}" for d, u in dated[1:]),
        })
    return rows


def main() -> None:
    """Write both tabs and print their sizes."""
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    args.add_argument("--n", type=int, default=100)
    args.add_argument("--same-day", metavar="LANGUAGE", default="pol")
    args.add_argument(
        "--out", type=Path, default=Path("data/processed/date_audit.xlsx")
    )
    opts = args.parse_args()
    if opts.out.exists():
        args.error(f"{opts.out} exists; move it aside to write a new one")
    folder = opts.root / "multiclaim_v2"
    corpus = load_multiclaim(
        fact_checks_csv=folder / "fact_checks.csv",
        posts_csv=folder / "posts.csv",
        mapping_csv=folder / "fact_check_post_mapping.csv",
    )
    # The loader keeps instance dates only; the URLs are in the raw column.
    instances = _texts(folder / "fact_checks.csv", "fact_check_id", ("instances",))
    same_day = same_day_pairs(corpus.language_slice(opts.same_day))
    sample: list[GoldPair] = []
    for language in ("pol", "eng"):
        sub = corpus.language_slice(language)
        dated = tuple(
            p
            for p in sub.pairs
            if earliest_time(sub.fact_checks[p.fact_check_id].instances)
        )
        sample += sample_pairs(replace(sub, pairs=dated), opts.n, seed=0)
    book = Workbook()
    add_tab(book, "how_to", [{"How to": line} for line in HOW_TO], {"How to": 95}, {})
    for title, pairs in (("same_day", same_day), ("sample", sample)):
        rows = sheet_rows(corpus, pairs, instances)
        if title == "same_day":
            rows.sort(key=lambda row: row["url"])  # a page is then opened once
        add_tab(book, title, rows, WIDTHS, TO_FILL)
        posts, pages = {r["post_id"] for r in rows}, {r["url"] for r in rows}
        print(f"{title}: {len(rows)} rows, {len(posts)} posts, {len(pages)} pages")
    save_new(book, opts.out)
    print(f"written to {opts.out}")


if __name__ == "__main__":
    main()
