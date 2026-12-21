"""Split answerable queries by whether some gold fact-check is outside the causal pool.

Usage: uv run python scripts/gold_timing.py [data/raw] --hits HITS [HITS ...]
Prints causal minus random S@10 per system, query set and group (``only_earlier``: all
gold is in the causal pool; ``mixed``: some is not) with 95% cluster-bootstrap intervals
and Holm p-values over the rows of one query set, then the Polish-English difference in
differences per system. ``--replay-bm25 LANGUAGE`` rescores BM25 for the same groups,
since the hits files do not hold the size-matched pool. Aggregates only, no ids.
"""

import argparse
import csv
from pathlib import Path
from typing import Any

import numpy as np
from poc_bm25 import load_v2

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus, earliest_time
from temporal_fact_checked_retrieval_eval.poc import (
    bm25_score_fn,
    did_interval,
    evaluate_scores,
    gap_decomposition,
    gold_clusters,
    holm,
    summarise,
)

Rows = list[dict[str, Any]]


def read_hits(paths: list[Path]) -> dict[str, dict[str, Rows]]:
    """Rows per query set and system, as ``evaluate_scores`` returns them."""
    out: dict[str, dict[str, Rows]] = {}
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            for r in csv.DictReader(handle):
                out.setdefault(r["query_set"], {}).setdefault(r["system"], []).append({
                    "post_id": r["post_id"],
                    "answerable": r["answerable"] == "1",
                    "random": float(r["random"]),
                    "causal": float(r["causal"]),
                })
    return out


def split(corpus: DatedCorpus, rows: Rows, margin_days: int) -> dict[str, Rows]:
    """Answerable rows by whether all their gold is in the causal pool."""
    gold: dict[str, list[str]] = {}
    for pair in corpus.pairs:
        gold.setdefault(pair.post_id, []).append(pair.fact_check_id)
    groups: dict[str, Rows] = {"only_earlier": [], "mixed": []}
    for row in (r for r in rows if r["answerable"]):
        post_time = earliest_time(corpus.posts[row["post_id"]].instances)
        times = [
            earliest_time(corpus.fact_checks[f].instances) for f in gold[row["post_id"]]
        ]
        inside = all(
            t and post_time and (post_time - t).total_seconds() > margin_days * 86_400
            for t in times
        )
        groups["only_earlier" if inside else "mixed"].append(row)
    return groups


def print_split(
    corpus: DatedCorpus, systems: dict[str, Rows], margin_days: int
) -> None:
    """Print causal minus random S@10 per group and system."""
    lines, p_values = [], []
    for system, rows in systems.items():
        for group, part in split(corpus, rows, margin_days).items():
            if not part:
                continue
            # The gap alone is read, so the missing size-matched pool is a stand-in.
            full = [r | {"size_matched": r["causal"]} for r in part]
            clusters = gold_clusters(corpus, [r["post_id"] for r in part])
            gap = gap_decomposition(full, clusters=clusters)["gap"]
            tests = summarise(full, clusters=clusters)["tests"]["all"]
            p_values.append(tests["random_vs_causal"])
            low, high = gap["ci"]
            lines.append(
                f"  {group} {system} (n {len(part)}): "
                f"{-gap['estimate']:+.4f} [{-high:+.4f}, {-low:+.4f}]"
            )
    for line, p in zip(lines, holm(p_values), strict=True):
        print(f"{line} p {p:.4f}")


def print_replay(
    corpus: DatedCorpus, rows: Rows, texts: dict[str, dict[str, str]], margin_days: int
) -> None:
    """Rescore BM25 on the answerable posts and print S@10 per group and seed."""
    score = bm25_score_fn(corpus, texts["fact_checks"], texts["posts"])
    answerable = {r["post_id"] for r in rows if r["answerable"]}
    blank = np.zeros(len(corpus.fact_checks))
    for seed in range(3):
        # Every post is replayed, so the sampler draws the pools of the original run.
        replay = evaluate_scores(
            corpus,
            lambda post_id: score(post_id) if post_id in answerable else blank,
            [r["post_id"] for r in rows],
            seed=seed,
            margin_days=margin_days,
        )
        for group, part in split(corpus, replay, margin_days).items():
            out = summarise(
                part, clusters=gold_clusters(corpus, [r["post_id"] for r in part])
            )
            print(
                f"  bm25 seed {seed} {group} (n {len(part)}): size-matched "
                f"{out['size_matched']['all']['s10']:.4f}, causal "
                f"{out['causal']['all']['s10']:.4f}, "
                f"p {out['tests']['all']['size_matched_vs_causal']:.4f}"
            )


def main() -> None:
    """Print the split, the language contrast and, on request, the BM25 replay."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--hits", type=Path, nargs="+", required=True)
    parser.add_argument("--margin-days", type=int, default=0, help="margin of the hits")
    parser.add_argument("--dates", type=Path, help="CSV of corrected_dates.py")
    parser.add_argument("--replay-bm25", metavar="LANGUAGE")
    args = parser.parse_args()
    hits = read_hits(args.hits)
    corpus, fc_texts, post_texts = load_v2(args.root, args.dates)
    slices = {q: corpus.language_slice(q) for q in ("pol", "eng")}
    for query_set, sub in slices.items():
        print(f"{query_set}: causal minus random S@10, answerable queries")
        print_split(sub, hits[query_set], args.margin_days)
    print("pol minus eng: difference in differences, all queries")
    for system in sorted(hits["pol"].keys() & hits["eng"].keys()):
        pol, eng = hits["pol"][system], hits["eng"][system]
        out = did_interval(
            pol,
            eng,
            clusters_a=gold_clusters(slices["pol"], [r["post_id"] for r in pol]),
            clusters_b=gold_clusters(slices["eng"], [r["post_id"] for r in eng]),
        )
        low, high = out["ci"]
        print(f"  {system}: {out['estimate']:+.4f} [{low:+.4f}, {high:+.4f}]")
    if args.replay_bm25:
        texts = {"fact_checks": fc_texts, "posts": post_texts}
        rows = hits[args.replay_bm25]["bm25"]
        print_replay(slices[args.replay_bm25], rows, texts, args.margin_days)


if __name__ == "__main__":
    main()
