"""Publication time of a fact-check page from its own metadata."""

import json
import re
from collections.abc import Iterator
from datetime import datetime
from html.parser import HTMLParser
from typing import Any

ARTICLES = ("NewsArticle", "Article", "BlogPosting", "ReportageNewsArticle", "WebPage")
"""JSON-LD types whose ``datePublished`` is the page's, most specific first."""


class _Metadata(HTMLParser):
    """Collects the published-time meta tag and the JSON-LD blocks."""

    def __init__(self) -> None:
        super().__init__()
        self.meta = ""
        self.blocks: list[str] = []
        self._in_block = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        if tag == "meta" and "article:published_time" in found.values():
            self.meta = self.meta or found.get("content") or ""
        self._in_block = tag == "script" and found.get("type") == "application/ld+json"
        if self._in_block:
            self.blocks.append("")

    def handle_data(self, data: str) -> None:
        if self._in_block:
            self.blocks[-1] += data

    def handle_endtag(self, _tag: str) -> None:
        self._in_block = False


def _nodes(value: Any) -> Iterator[dict[str, Any]]:
    """Every JSON-LD node, without going inside a ``ClaimReview``."""
    if isinstance(value, dict):
        yield value
        if "ClaimReview" not in _types(value):
            for child in value.values():
                yield from _nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from _nodes(child)


def _types(node: dict[str, Any]) -> list[str]:
    kind = node.get("@type", "")
    return kind if isinstance(kind, list) else [kind]


def _iso(stamp: object) -> str:
    """The stamp as an ISO date or time, else an empty string; also reads 24-03-2021."""
    text = re.sub(r"^(\d\d)-(\d\d)-(\d{4})$", r"\3-\2-\1", str(stamp))
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return ""
    return text


def page_times(html: str) -> dict[str, str]:
    """``published`` with its ``source``, and the earliest ``claim_review`` date."""
    parser = _Metadata()
    parser.feed(html)
    found = [("meta", _iso(parser.meta))] if _iso(parser.meta) else []
    by_type: dict[str, str] = {}
    reviews = []
    for block in parser.blocks:
        try:
            nodes = list(_nodes(json.loads(block, strict=False)))
        except json.JSONDecodeError:
            continue
        for node in nodes:
            date = _iso(node.get("datePublished"))
            if date and "ClaimReview" in _types(node):
                reviews.append(date)
            elif date:
                for kind in _types(node):
                    by_type.setdefault(kind, date)
    found += [(kind, by_type[kind]) for kind in ARTICLES if kind in by_type]
    # A date with a time beats one without, whatever its source.
    source, published = next(
        (f for f in found if "T" in f[1]), found[0] if found else ("", "")
    )
    return {
        "published": published,
        "source": source,
        "claim_review": min(reviews, default=""),
    }
