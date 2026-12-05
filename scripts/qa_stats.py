"""Print the counts quoted in the mid-term Q&A answers of the rebuttal as JSON.

Usage: PYTHONPATH=scripts uv run python scripts/qa_stats.py [data/raw]
Covers MultiClaim v2 posts per language: answerable posts with gold in any language
at margins of 0, 1 and 7 days, earlier English gold, and the share of later or
same-day monolingual pairs with heavy word overlap. No text is printed.
"""

import json
import sys
from datetime import timedelta
from pathlib import Path

from poc_bm25 import _texts

from temporal_fact_checked_retrieval_eval.dataset import earliest_time
from temporal_fact_checked_retrieval_eval.dataset.multiclaim import load_multiclaim
from temporal_fact_checked_retrieval_eval.poc import tokenize


def _jaccard(a: str, b: str) -> float:
    """Word-set Jaccard overlap of two texts."""
    x, y = set(tokenize(a)), set(tokenize(b))
    return len(x & y) / len(x | y) if x | y else 0.0


def main(root: Path) -> None:
    """Print the counts for Polish and English posts."""
    folder = root / "multiclaim_v2"
    corpus = load_multiclaim(
        fact_checks_csv=folder / "fact_checks.csv",
        posts_csv=folder / "posts.csv",
        mapping_csv=folder / "fact_check_post_mapping.csv",
    )
    post_texts = _texts(folder / "posts.csv", "post_id", ("post_body",))
    fc_texts = _texts(folder / "fact_checks.csv", "fact_check_id", ("claim", "title"))
    out = {}
    for lang in ("pol", "eng"):
        timed = []
        for pair in corpus.pairs:
            fact_check = corpus.fact_checks[pair.fact_check_id]
            posted = earliest_time(corpus.posts[pair.post_id].instances)
            checked = earliest_time(fact_check.instances)
            if corpus.posts[pair.post_id].language == lang and posted and checked:
                timed.append((pair, fact_check.language, posted, checked))
        overlaps = [
            _jaccard(post_texts[p.post_id], fc_texts[p.fact_check_id])
            for p, fc_lang, posted, checked in timed
            if fc_lang == lang
            and (checked >= posted or checked.date() == posted.date())
        ]
        out[lang] = {
            "posts": sum(p.language == lang for p in corpus.posts.values()),
            "answerable_any_language": {
                days: len({
                    p.post_id
                    for p, _, posted, checked in timed
                    if checked < posted - timedelta(days=days)
                })
                for days in (0, 1, 7)
            },
            "earlier_english_gold": len({
                p.post_id for p, fc, posted, ck in timed if fc == "eng" and ck < posted
            }),
            "heavy_overlap_share": sum(o >= 0.5 for o in overlaps) / len(overlaps),
        }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"))
