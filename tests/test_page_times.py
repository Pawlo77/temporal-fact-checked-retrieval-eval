"""Tests of the publication-time reader of the date audit."""

import json

import pytest

from temporal_fact_checked_retrieval_eval.page_times import page_times

REVIEW = {"@type": "ClaimReview", "datePublished": "2021-01-20T00:00:00+00:00"}


def _article(kind: str, date: str) -> dict[str, object]:
    return {"@type": [kind], "datePublished": date}


def _page(*nodes: dict[str, object], meta: str = "") -> str:
    tag = f'<meta content="{meta}" property="article:published_time">' if meta else ""
    blocks = "".join(
        f'<script type="application/ld+json">{json.dumps(n)}</script>' for n in nodes
    )
    return f"<html><head>{tag}{blocks}</head></html>"


@pytest.mark.parametrize(
    ("html", "published"),
    [
        pytest.param(
            _page(REVIEW, _article("NewsArticle", "2021-02-02T16:26:54Z")),
            "2021-02-02T16:26:54Z",
            id="claim-date-is-not-the-publication",
        ),
        pytest.param(
            _page(
                {"@graph": [_article("WebPage", "2021-02-02")]},
                REVIEW,
                meta="2021-02-02T10:00:00+01:00",
            ),
            "2021-02-02T10:00:00+01:00",
            id="a-time-beats-a-date",
        ),
        pytest.param(_page(REVIEW), "", id="claim-date-alone-is-no-answer"),
        pytest.param(
            _page(REVIEW, _article("Article", "28-05-2020")),
            "2020-05-28",
            id="day-first",
        ),
    ],
)
def test_page_times(html: str, published: str) -> None:
    """The article's own time is used and the claim date is kept apart."""
    times = page_times(html)
    assert times["published"] == published
    assert times["claim_review"] == REVIEW["datePublished"]
