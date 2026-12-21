"""Date gold fact-checks by their pages and re-read the hits of earlier runs.

Usage: uv run python scripts/corrected_dates.py [data/raw] [--hits HITS ...]
MultiClaim often dates a fact-check by the day of the claim. This reads the pages of
every gold fact-check that the dataset dates before its Polish or English post
(``page_dates.csv``, only missing pages), writes ``fact_check_times.csv`` for the
``--dates`` option of the other scripts and prints how many posts stay answerable.
``--hits`` files are rewritten to ``corrected/`` beside them, an approximate rerun: a
causal hit stays only while an earlier gold remains, though it may have come from a gold
that dropped out (``ambiguous``), and rank changes from the new pool are not seen.
Gold that the dataset dates after the post is not read.
"""

import argparse
import ast
import csv
from collections import Counter
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

from page_dates import moment, read_pages
from poc_bm25 import _texts, load_v2

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus, earliest_time

FOLDER = Path("data/processed")
SPECS = ("pol", "eng", "pol+eng")


def earlier_gold(
    corpus: DatedCorpus, spec: str, margin_days: int = 0
) -> dict[str, set[str]]:
    """Gold fact-checks dated before each answerable post of a query set."""
    languages = spec.split("+")
    sub = corpus.language_slice(languages[0], languages)
    # As in run_languages, the query set needs a gold in the post's own language.
    queries = {p.post_id for p in corpus.language_slice(languages[0]).pairs}
    out: dict[str, set[str]] = {}
    for pair in sub.pairs:
        posted = earliest_time(sub.posts[pair.post_id].instances)
        checked = earliest_time(sub.fact_checks[pair.fact_check_id].instances)
        if pair.post_id not in queries or posted is None or checked is None:
            continue
        if checked < posted - timedelta(days=margin_days):
            out.setdefault(pair.post_id, set()).add(pair.fact_check_id)
    return out


def page_time(page: dict[str, str]) -> datetime | None:
    """Naive UTC time of a read page; a date alone counts as the end of its day."""
    if page["status"] != "ok":
        return None
    when = moment(page["published"])
    if when:
        return when.astimezone(UTC).replace(tzinfo=None)
    day = datetime.fromisoformat(page["published"])
    return datetime.combine(day, time(23, 59, 59))


def may_be_earlier(stamp: float, page: dict[str, str], posted: datetime | None) -> bool:
    """Whether an instance dated before the post has no page time that settles it."""
    listed = datetime.fromtimestamp(stamp, UTC).replace(tzinfo=None)
    when = page_time(page)
    if posted is None or listed >= posted:
        return False
    return when is None or (
        "T" not in page["published"] and when.date() == posted.date()
    )


def rewrite_hits(
    path: Path, old: dict[str, dict[str, set[str]]], new: dict[str, dict[str, set[str]]]
) -> Counter[str]:
    """Write the corrected copy of a hits file and count the kinds of change."""
    seen: Counter[str] = Counter()
    target = path.parent / "corrected" / path.name
    target.parent.mkdir(exist_ok=True)
    with (
        path.open(newline="", encoding="utf-8") as source,
        target.open("w", newline="", encoding="utf-8") as copy,
    ):
        reader = csv.DictReader(source)
        writer = csv.DictWriter(copy, reader.fieldnames or ())
        writer.writeheader()
        for row in reader:
            spec, post = row["query_set"].partition(":")[0], row["post_id"]
            before, after = old[spec].get(post, set()), new[spec].get(post, set())
            if row["answerable"] != str(int(bool(before))):
                message = f"{path}: hits of another margin or corpus"
                raise ValueError(message)
            seen["answerable before"] += bool(before)
            seen["gained"] += bool(after - before)
            seen["answerable after"] += bool(after)
            seen["hits before"] += row["causal"] == "1"
            row["answerable"] = str(int(bool(after)))
            if not after:
                row["causal"] = "0"
            hit = row["causal"] == "1"
            seen["hits after"] += hit
            seen["ambiguous"] += bool(hit and before - after)
            writer.writerow(row)
    return seen


def main() -> None:
    """Write the corrected dates, print the counts and rewrite the hits files."""
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    args.add_argument("--hits", type=Path, nargs="*", default=[])
    args.add_argument("--margin-days", type=int, default=0, help="margin of the hits")
    opts = args.parse_args()
    corpus, _, _ = load_v2(opts.root)
    raw = opts.root / "multiclaim_v2" / "fact_checks.csv"
    instances = _texts(raw, "fact_check_id", ("instances",))
    dated = {s: earlier_gold(corpus, s) for s in SPECS}
    stamped = {
        f: [(t, u) for t, u in ast.literal_eval(instances[f]) if t is not None]
        for posts in dated.values() for found in posts.values() for f in found
    }  # fmt: skip
    links = {f: [u for _, u in found] for f, found in stamped.items()}
    urls = [u for found in links.values() for u in found]
    pages = read_pages(urls, FOLDER / "page_dates.csv")
    times = {
        f: min(read)
        for f, found in links.items()
        if (read := [t for u in found if (t := page_time(pages[u]))])
    }
    dates = FOLDER / "fact_check_times.csv"
    with dates.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("fact_check_id", "time"))
        writer.writerows((f, t.isoformat()) for f, t in sorted(times.items()))
    fixed = corpus.with_page_times(times)
    print(f"gold fact-checks dated by a page: {len(times)} of {len(links)}")
    for spec, before in dated.items():
        after = earlier_gold(fixed, spec)
        read = sum(any(f in times for f in found) for found in after.values())
        undecided = 0
        for post in before.keys() - after.keys():
            posted = earliest_time(corpus.posts[post].instances)
            undecided += any(
                may_be_earlier(stamp, pages[url], posted)
                for f in before[post] for stamp, url in stamped[f]
            )  # fmt: skip
        print(
            f"{spec}: answerable {len(before)} by the dataset, {len(after)} corrected, "
            f"of which {read} confirmed by a page; {undecided} more undecided"
        )
    old = {s: earlier_gold(corpus, s, opts.margin_days) for s in SPECS}
    new = {s: earlier_gold(fixed, s, opts.margin_days) for s in SPECS}
    for path in opts.hits:
        print(f"{path.name}: {dict(rewrite_hits(path, old, new))}")


if __name__ == "__main__":
    main()
