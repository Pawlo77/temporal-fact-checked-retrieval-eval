"""Print S@10 per pool from per-query hits, as LaTeX rows.

Usage: uv run python scripts/hits_tables.py [data/raw] --hits HITS [HITS ...]
One row per query set and system: S@10 on all queries under the random, size-matched
(seed 0, where the hits have it) and causal pool, the gap from random to causal with the
share that is answerability, then the same scores on answerable queries with the Holm
p-value of that gap (over the systems of one query set). Intervals are 95%
cluster-bootstrap intervals.
"""

import argparse
from pathlib import Path

from gold_timing import read_hits
from poc_bm25 import _texts, load_v2

from temporal_fact_checked_retrieval_eval.poc import (
    PROTOCOLS,
    gap_decomposition,
    gold_clusters,
    holm,
    summarise,
)
from temporal_fact_checked_retrieval_eval.stats import claim_overlaps


def main() -> None:
    """Print one block of rows per query set."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--hits", type=Path, nargs="+", required=True)
    parser.add_argument(
        "--max-overlap",
        type=float,
        default=1.0,
        help="drop posts sharing more than this part of their words with a gold claim",
    )
    args = parser.parse_args()
    corpus, _, post_texts = load_v2(args.root)
    raw = args.root / "multiclaim_v2" / "fact_checks.csv"
    overlaps = claim_overlaps(
        corpus, post_texts, _texts(raw, "fact_check_id", ("claim",))
    )
    copied = {
        p.post_id
        for p, overlap in zip(corpus.pairs, overlaps, strict=True)
        if overlap > args.max_overlap
    }
    for query_set, systems in read_hits(args.hits).items():
        languages = query_set.partition(":")[0].split("+")
        sub = corpus.language_slice(languages[0], languages)
        lines, p_values = [], []
        for system, hits in systems.items():
            # Older hits lack the size-matched pool; its stand-in is not printed.
            pools = [pool for pool in PROTOCOLS if pool in hits[0]]
            rows = [
                {"size_matched": r["causal"]} | r
                for r in hits
                if r["post_id"] not in copied
            ]
            clusters = gold_clusters(sub, [r["post_id"] for r in rows])
            out = summarise(rows, clusters=clusters)
            parts = gap_decomposition(rows, clusters=clusters)
            cells = [
                f"{out[pool][group]['s10']:.3f} [{{:.3f}}, {{:.3f}}]".format(
                    *out[pool][group]["s10_ci"]
                )
                for group in ("all", "answerable")
                for pool in pools
            ]
            share = parts["answerability"]["estimate"] / parts["gap"]["estimate"]
            cells.insert(len(pools), f"{parts['gap']['estimate']:.3f} ({share:.1%})")
            lines.append(f"{system} & " + " & ".join(cells))
            p_values.append(out["tests"]["answerable"]["random_vs_causal"])
        print(
            f"% {query_set}: {out['n']:,} queries, {out['n_answerable']:,} answerable"
        )
        for line, p in zip(lines, holm(p_values), strict=True):
            print(f"{line} & {p:.4f} \\\\")


if __name__ == "__main__":
    main()
