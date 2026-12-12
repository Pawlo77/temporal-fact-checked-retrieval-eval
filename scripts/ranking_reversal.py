"""Compare the system ranking under the random and the causal pool (RQ1b).

Usage: uv run python scripts/ranking_reversal.py [data/raw] --hits HITS [HITS ...]
Reads the ``--query-hits`` files of the PoC scripts, one per system, and ranks the
systems by S@10 on the queries they all share, per query set (a sample such as
``eng:3000`` counts as ``eng``). Prints each ranking, Kendall's tau-b with its 95%
cluster-bootstrap interval and every system pair with Holm-adjusted p-values; no ids.
"""

import argparse
import csv
from pathlib import Path

import numpy as np
from poc_bm25 import load_v2

from temporal_fact_checked_retrieval_eval.poc import gold_clusters
from temporal_fact_checked_retrieval_eval.stats import ranking_change


def main() -> None:
    """Print the ranking comparison of each query set."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--hits", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    by_set: dict[str, dict[str, dict[str, tuple[int, int]]]] = {}
    for path in args.hits:
        with path.open(newline="", encoding="utf-8") as handle:
            for r in csv.DictReader(handle):
                systems = by_set.setdefault(r["query_set"].partition(":")[0], {})
                hits_of = systems.setdefault(r["system"], {})
                if r["post_id"] in hits_of:
                    msg = f"{path} repeats {r['system']} {r['query_set']}"
                    raise ValueError(msg)
                hits_of[r["post_id"]] = (int(r["random"]), int(r["causal"]))
    corpus, _, _ = load_v2(args.root)
    for query_set, systems in by_set.items():
        posts = sorted(set.intersection(*(set(h) for h in systems.values())))
        languages = query_set.split("+")
        sub = corpus.language_slice(languages[0], languages)
        hits = {s: np.array([h[p] for p in posts]) for s, h in systems.items()}
        out = ranking_change(hits, gold_clusters(sub, posts))
        low, high = out["ci"]
        print(
            f"{query_set}: {len(posts)} queries, "
            f"tau {out['tau']:.2f} [{low:.2f}, {high:.2f}]"
        )
        best = []
        for pool, name in enumerate(("random", "causal")):
            means = {s: h[:, pool].mean() for s, h in hits.items()}
            ranking = sorted(means.items(), key=lambda item: -item[1])
            print(f"  {name}: " + ", ".join(f"{s} {m:.4f}" for s, m in ranking))
            best.append(ranking[0][0])
        print(f"  best system: {best[0]} -> {best[1]}")
        for r in out["pairs"]:
            mark = "reversed" if r["reversed"] else ""
            print(
                f"  {' vs '.join(r['systems'])}: random {r['random_diff']:+.4f} "
                f"(p {r['p_random']:.4f}), causal {r['causal_diff']:+.4f} "
                f"(p {r['p_causal']:.4f}) {mark}{', significant' * r['significant']}"
            )


if __name__ == "__main__":
    main()
