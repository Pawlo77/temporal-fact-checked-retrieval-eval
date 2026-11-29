"""Print Table 2 and EDA statistics (counts, balance, order, text, leakage) as JSON.

Usage: uv run python scripts/corpus_stats.py [data/raw]
Reads MultiClaim v1/v2 and the SemEval-2025 Task 7 monolingual test set from the
gitignored raw tree; prints counts only, no text. v1 has no post language column,
so its pl/en slices are empty; use the paper counts. Text statistics (lengths,
duplicates, identical pairs, SemEval posts found in v2) cover v2 and SemEval;
SemEval texts are measured in the original language.
"""

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from poc_bm25 import _texts

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus
from temporal_fact_checked_retrieval_eval.dataset.multiclaim import load_multiclaim
from temporal_fact_checked_retrieval_eval.dataset.semeval import (
    load_semeval,
    original_text,
)
from temporal_fact_checked_retrieval_eval.stats import (
    corpus_summary,
    cross_overlap,
    text_summary,
)

VERSIONS = {
    "v1": ("multiclaim_v1", "fact_check_post_mapping (1).csv"),
    "v2": ("multiclaim_v2", "fact_check_post_mapping.csv"),
}


def _semeval_test(root: Path, v2_posts: Sequence[str]) -> dict[str, Any]:
    """Summarise the SemEval monolingual test set, whole and per language pool."""
    test = root / "semeval2025_task7" / "test_set"
    corpus = load_semeval(
        fact_checks_csv=test / "fact_checks.csv",
        posts_csv=test / "posts.csv",
        reference_jsons=(test / "monolingual_reference.json",),
    )
    tasks = json.loads((test / "tasks.json").read_text(encoding="utf-8"))["monolingual"]
    post_texts = _texts(test / "posts.csv", "post_id", ("text",), original_text)
    fc_texts = _texts(
        test / "fact_checks.csv", "fact_check_id", ("claim", "title"), original_text
    )
    claims = _texts(
        test / "fact_checks.csv", "fact_check_id", ("claim",), original_text
    )
    out: dict[str, Any] = {"all": corpus_summary(corpus)}
    out["posts_in_v2_share"] = cross_overlap(list(post_texts.values()), v2_posts)
    out["posts_in_file"] = len(post_texts)
    for lang in ("pol", "eng"):
        posts = {str(i) for i in tasks[lang]["posts_test"]}
        fcs = {str(i) for i in tasks[lang]["fact_checks"]}
        sub = DatedCorpus(
            posts={k: v for k, v in corpus.posts.items() if k in posts},
            fact_checks={k: v for k, v in corpus.fact_checks.items() if k in fcs},
            pairs=tuple(p for p in corpus.pairs if p.post_id in posts),
        )
        out[lang] = corpus_summary(sub) | text_summary(
            sub, post_texts, fc_texts, claims
        )
    return out


def _v2_text(
    folder: Path,
    corpus: DatedCorpus,
    summaries: dict[str, Any],
    post_texts: dict[str, str],
) -> dict[str, Any]:
    """Add text statistics to the v2 Polish and English summaries."""
    fc_texts = _texts(folder / "fact_checks.csv", "fact_check_id", ("claim", "title"))
    claims = _texts(folder / "fact_checks.csv", "fact_check_id", ("claim",))
    slices = {lang: corpus.language_slice(lang) for lang in ("pol", "eng")}
    return {
        lang: summaries[lang] | text_summary(sub, post_texts, fc_texts, claims)
        for lang, sub in slices.items()
    }


def main(root: Path) -> None:
    """Print the summary of each version, overall and for Polish and English."""
    v2_posts = _texts(root / VERSIONS["v2"][0] / "posts.csv", "post_id", ("post_body",))
    out = {}
    for name, (folder, mapping) in VERSIONS.items():
        corpus = load_multiclaim(
            fact_checks_csv=root / folder / "fact_checks.csv",
            posts_csv=root / folder / "posts.csv",
            mapping_csv=root / folder / mapping,
        )
        out[name] = {
            lang or "all": corpus_summary(corpus, language=lang)
            for lang in (None, "pol", "eng")
        }
        if name == "v2":
            out[name] |= _v2_text(root / folder, corpus, out[name], v2_posts)
    out["semeval_test"] = _semeval_test(root, list(v2_posts.values()))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"))
