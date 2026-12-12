"""Find restricted MultiClaim content in files that are about to be released."""

import csv
import re
import sys
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path

from temporal_fact_checked_retrieval_eval.poc import tokenize

TEXT_COLUMNS = (
    "text", "text_v1", "post_body", "post_body_en", "ocr",
    "claim", "claim_en", "claim_v1", "title", "title_en", "title_v1",
)  # fmt: skip
ID_COLUMNS = ("post_id", "fact_check_id")
WINDOW = 10
"""Words in a row that count as copied text: 8 also match stock phrases."""
MIN_IDS = 20
"""Distinct ids that make a list: a bibliography's page numbers match 13 by chance."""

_ID = re.compile(r"(?<![^\W_])(?<!\d\.)\d{5,6}(?!\w|\.\d)")
"""Shorter ids look like years; 93% of v2 post and 98% of fact-check ids fit."""


def _windows(text: str) -> set[tuple[str, ...]]:
    # JSON, notebooks and list columns escape line breaks and non-ASCII letters.
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)
    text = unicodedata.normalize("NFC", re.sub(r"\\[nrt]", " ", text))
    words = [w for w in tokenize(text) if not w.isdigit()]
    return {tuple(words[i : i + WINDOW]) for i in range(len(words) - WINDOW + 1)}


def find_leaks(files: Mapping[str, str], raw_csvs: Iterable[Path]) -> dict[str, str]:
    """Return each file that holds raw text or an id list, with the reason.

    The reason has counts only, so printing it leaks nothing. Texts under ``WINDOW``
    words, lists under ``MIN_IDS`` ids and ids under 5 digits are not found.
    """
    csv.field_size_limit(sys.maxsize)
    owners = defaultdict(set)
    for name, text in files.items():
        for window in _windows(text):
            owners[window].add(name)
    ids: set[str] = set()
    copied: dict[str, int] = defaultdict(int)
    for path in raw_csvs:
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                ids.update(row[c] for c in ID_COLUMNS if c in row)
                found = {
                    w for c in TEXT_COLUMNS if row.get(c) for w in _windows(row[c])
                } & owners.keys()
                for name in {name for w in found for name in owners[w]}:
                    copied[name] += 1
    leaks = {name: f"copies text of {n} raw rows" for name, n in copied.items()}
    for name, text in files.items():
        listed = len(ids.intersection(_ID.findall(text)))
        if listed >= MIN_IDS:
            reason = f"lists {listed} raw ids"
            leaks[name] = f"{leaks[name]}; {reason}" if name in leaks else reason
    return leaks
