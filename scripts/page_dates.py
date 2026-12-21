"""Read publication times from the fact-check pages of the date audit, without a model.

Usage: uv run python scripts/page_dates.py [--tab TAB] [--workbook XLSX] [--out CSV]
Takes the time from the page's own metadata: ``article:published_time`` or the JSON-LD
article. The ``ClaimReview`` date is kept apart, since some sites put the date of the
claim there. Reads every link of a row, because a fact-check can have several pages.
Writes one row per page to ``data/processed/page_dates.csv``; pages already read are
skipped, so a rerun retries only connection errors. The workbook is never changed.
"""

import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from workbook import read_tab

from temporal_fact_checked_retrieval_eval.page_times import page_times

WARSAW = ZoneInfo("Europe/Warsaw")
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; date-audit/1.0)"}
POLITIFACT = "https://www.politifact.com/wp-json/wp/v2/factcheck_post"
READ = {"ok", "no date", "dead link"}
"""Statuses that a rerun keeps."""
FIELDS = ("url", "status", "published", "source", "claim_review")


def fetch_politifact(urls: list[str]) -> list[dict[str, str]]:
    """Read PolitiFact dates in batches, since the site asks for 10 s between requests.

    The API gives UTC without an offset; a link it does not return is "no date".
    """
    pages = {}
    for start in range(0, len(urls), 50):
        slugs = [urlsplit(u).path.strip("/").split("/")[-1] for u in urls[start:][:50]]
        query = {"slug": ",".join(slugs), "per_page": 100, "_fields": "link,date_gmt"}
        with urlopen(Request(f"{POLITIFACT}?{urlencode(query)}", headers=AGENT)) as out:  # nosec B310
            pages |= {urlsplit(p["link"]).path: p["date_gmt"] for p in json.load(out)}
        time.sleep(10)
    return [
        {"url": u, "status": "ok", "published": f"{date}+00:00", "source": "api"}
        if (date := pages.get(urlsplit(u).path))
        else {"url": u, "status": "no date"}
        for u in urls
    ]


def fetch(url: str) -> dict[str, str]:
    """Metadata times of one page, or the reason it could not be read."""
    if urlsplit(url).scheme not in {"http", "https"}:
        return {"url": url, "status": "bad url"}
    try:
        with urlopen(Request(url, headers=AGENT), timeout=20) as page:  # nosec B310
            html = page.read().decode(
                page.headers.get_content_charset() or "utf-8", "replace"
            )
            landed = urlsplit(page.url).path
    except OSError as error:
        return {"url": url, "status": str(getattr(error, "code", type(error).__name__))}
    if landed in {"", "/"} and urlsplit(url).path not in {"", "/"}:
        return {"url": url, "status": "dead link"}  # sent to the home page
    times = page_times(html)
    return {"url": url, "status": "ok" if times["published"] else "no date"} | times


def fetch_site(urls: list[str]) -> list[dict[str, str]]:
    """Read the pages of one site, a few at a time with a pause."""
    if urlsplit(urls[0]).netloc == "www.politifact.com":
        return fetch_politifact(urls)

    def one(url: str) -> dict[str, str]:
        out = fetch(url)
        time.sleep(0.5)
        return out

    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(one, urls))


def links(row: dict[str, str]) -> list[str]:
    """All page links of a workbook row, the earliest dated first."""
    return [row["url"], *(x.split(" ", 1)[1] for x in row["other_urls"].splitlines())]


def moment(stamp: str) -> datetime | None:
    """An aware time, or None when the page gives a date only."""
    if "T" not in stamp:
        return None
    parsed = datetime.fromisoformat(stamp)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def read_pages(urls: Iterable[str], out: Path) -> dict[str, dict[str, str]]:
    """Every page in ``out`` after adding the missing ones; refusals are not retried."""
    pages: dict[str, dict[str, str]] = {}
    if out.exists():
        with out.open(newline="", encoding="utf-8") as handle:
            pages = {r["url"]: r for r in csv.DictReader(handle)}
    sites = defaultdict(list)
    for url in dict.fromkeys(urls):
        status = pages[url]["status"] if url in pages else ""
        if status not in READ and not status.isdigit():
            sites[urlsplit(url).netloc].append(url)
    with ThreadPoolExecutor(16) as pool:
        for site in pool.map(fetch_site, sites.values()):
            pages |= {page["url"]: page for page in site}
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS, restval="")
        writer.writeheader()
        writer.writerows(pages.values())
    return pages


def main() -> None:
    """Read the missing pages and print how the page times compare with the dataset."""
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--tab", default="same_day", choices=("same_day", "sample"))
    folder = Path("data/processed")
    args.add_argument("--workbook", type=Path, default=folder / "date_audit.xlsx")
    args.add_argument("--out", type=Path, default=folder / "page_dates.csv")
    opts = args.parse_args()
    rows = read_tab(opts.workbook, opts.tab)
    pages = read_pages([u for row in rows for u in links(row)], opts.out)
    report(rows, pages)


def verdict(stamp: str, posted: datetime) -> str:
    """Whether a page is earlier or later than the post; a date alone may not tell."""
    when = moment(stamp)
    if when:
        return "earlier" if when < posted else "later"
    day = f"{posted:%Y-%m-%d}"
    if stamp[:10] == day:
        return "unknown"
    return "earlier" if stamp[:10] < day else "later"


def report(rows: list[dict[str, str]], pages: dict[str, dict[str, str]]) -> None:
    """Print page status, dataset-date agreement and posts with an earlier page.

    A page that cannot be read keeps the date of the dataset.
    """
    first = [pages[row["url"]] for row in rows]
    print("pages:", dict(Counter(page["status"] for page in first)))
    lags = [
        (datetime.fromisoformat(p["published"][:10])
         - datetime.fromisoformat(r["dataset_date"][:10])).days
        for r, p in zip(rows, first, strict=True) if p["status"] == "ok"
    ]  # fmt: skip
    print(
        f"first page date equals dataset date: {lags.count(0)} of {len(lags)}; "
        f"later: {sum(x > 0 for x in lags)}, earlier: {sum(x < 0 for x in lags)}; "
        f"median lag {median(lags):g} days"
    )
    verdicts: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        posted = datetime.fromisoformat(row["post_time_warsaw"]).replace(tzinfo=WARSAW)
        days = [row["dataset_date"], *row["other_urls"].splitlines()]
        for url, day in zip(links(row), days, strict=True):
            stamp = pages[url].get("published") or day[:10]
            verdicts[row["post_id"]].add(verdict(stamp, posted))
    # One earlier page is enough; one unknown page leaves the post open.
    order = ("earlier", "unknown", "later")
    count = Counter(next(v for v in order if v in seen) for seen in verdicts.values())
    print(f"posts by page time against post time ({len(verdicts)}): {dict(count)}")


if __name__ == "__main__":
    main()
