"""Tests for the date correction of gold fact-checks and saved hits."""

import csv
from datetime import UTC, datetime
from pathlib import Path

import pytest
from corrected_dates import earlier_gold, may_be_earlier, page_time, rewrite_hits

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    FactCheck,
    GoldPair,
    Post,
)


def page(published: str, status: str = "ok") -> dict[str, str]:
    return {"status": status, "published": published}


def test_page_time_is_utc_and_a_bare_date_ends_its_day() -> None:
    assert page_time(page("2021-02-02T16:26:00+01:00")) == datetime(2021, 2, 2, 15, 26)
    assert page_time(page("2021-02-02")) == datetime(2021, 2, 2, 23, 59, 59)
    assert page_time(page("", "403")) is None


def test_only_an_unread_page_or_a_bare_date_of_the_day_leaves_the_order_open() -> None:
    posted = datetime(2021, 2, 2, 12)
    before = datetime(2021, 2, 2, tzinfo=UTC).timestamp()
    after = datetime(2021, 2, 3, tzinfo=UTC).timestamp()
    assert may_be_earlier(before, page("", "403"), posted)
    assert may_be_earlier(before, page("2021-02-02"), posted)
    assert not may_be_earlier(before, page("2021-02-03"), posted)
    assert not may_be_earlier(after, page("", "403"), posted)


def test_earlier_gold_respects_the_margin() -> None:
    corpus = DatedCorpus(
        posts={"p": Post("p", (datetime(2021, 1, 3),), "pol")},
        fact_checks={
            "day": FactCheck("day", (datetime(2021, 1, 2),), "pol"),
            "week": FactCheck("week", (datetime(2020, 12, 27),), "pol"),
        },
        pairs=(GoldPair("p", "day"), GoldPair("p", "week")),
    )
    assert earlier_gold(corpus, "pol") == {"p": {"day", "week"}}
    assert earlier_gold(corpus, "pol", 1) == {"p": {"week"}}


def test_rewrite_keeps_a_hit_only_with_an_earlier_gold(tmp_path: Path) -> None:
    path = tmp_path / "hits.csv"
    path.write_text(
        "query_set,post_id,answerable,random,causal\n"
        "pol,lost,1,1,1\npol,partly,1,1,1\npol,never,0,1,0\n"
    )
    old = {"pol": {"lost": {"a"}, "partly": {"a", "b"}}}
    new = {"pol": {"partly": {"b"}}}
    seen = rewrite_hits(path, old, new)
    with (tmp_path / "corrected" / "hits.csv").open(newline="") as handle:
        rows = {
            r["post_id"]: (r["answerable"], r["causal"]) for r in csv.DictReader(handle)
        }
    assert rows == {"lost": ("0", "0"), "partly": ("1", "1"), "never": ("0", "0")}
    assert seen["ambiguous"] == 1
    with pytest.raises(ValueError, match="another margin"):
        rewrite_hits(path, new, new)
