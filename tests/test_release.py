"""Tests for the release check."""

import json
from pathlib import Path

from temporal_fact_checked_retrieval_eval.release import find_leaks


def test_find_leaks_reports_copied_text_and_id_lists_only(tmp_path: Path) -> None:
    post = "Zażółć gęślą jaźń mówi pan Jan do pani Anny w parku"
    ids = [str(n) for n in range(20_000, 20_020)]
    raw = tmp_path / "posts.csv"
    raw.write_text(
        "post_id,text\n" + "".join(f"{i},{post if i == ids[0] else ''}\n" for i in ids),
        encoding="utf-8",
    )
    files = {
        "quote.md": f"> {post.upper()}!",
        "notebook.ipynb": '"' + "\\n".join(post.split()) + '"',
        "escaped.json": json.dumps({"text": post}),
        "ids.json": f"[{', '.join(ids)}]",
        "hits.csv": "".join(f"bm25,{i},1\n" for i in ids),
        "keys.txt": " ".join(f"post_{i}" for i in ids),
        "nine_words.md": " ".join(post.split()[:9]),
        "few_ids.md": " ".join(ids[:19]),
        "numbers.md": " ".join(f"0.{i}" for i in ids),
        "clean.md": "Zażółć gęślą jaźń is a pangram.",
    }
    assert find_leaks(files, [raw]) == {
        "quote.md": "copies text of 1 raw rows",
        "notebook.ipynb": "copies text of 1 raw rows",
        "escaped.json": "copies text of 1 raw rows",
        "ids.json": "lists 20 raw ids",
        "hits.csv": "lists 20 raw ids",
        "keys.txt": "lists 20 raw ids",
    }
