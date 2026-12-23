"""Split answerable queries by whether some gold fact-check is outside the causal pool.

Usage: uv run python scripts/gold_timing.py [data/raw] --hits HITS [HITS ...]
Prints causal minus random and minus size-matched S@10 (seed 0, where the hits have it)
per system, query set and group (``only_earlier``: all gold is in the causal pool;
``mixed``: some is not) with 95% cluster-bootstrap intervals and Holm p-values over the
rows of one query set and pool, then the Polish-English difference in differences per
system. Aggregates only, no ids.
"""

import argparse
import csv
from pathlib import Path
from typing import Any

from poc_bm25 import load_v2

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus, earliest_time
from temporal_fact_checked_retrieval_eval.poc import (
    PROTOCOLS,
    did_interval,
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
                out.setdefault(r["query_set"], {}).setdefault(r["system"], []).append(
                    {
                        "post_id": r["post_id"],
                        "answerable": r["answerable"] == "1",
                    }
                    | {pool: float(r[pool]) for pool in PROTOCOLS if pool in r}
                )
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
    """Print causal minus random and minus size-matched S@10 per group and system."""
    for pool, part_name in (("random", "gap"), ("size_matched", "composition")):
        lines, p_values = [], []
        for system, rows in systems.items():
            for group, part in split(corpus, rows, margin_days).items():
                if not part or pool not in part[0]:
                    continue
                # Older hits lack the size-matched pool; the gap does not read it.
                full = [{"size_matched": r["causal"]} | r for r in part]
                clusters = gold_clusters(corpus, [r["post_id"] for r in part])
                out = summarise(full, clusters=clusters)
                gap = gap_decomposition(full, clusters=clusters)[part_name]
                p_values.append(out["tests"]["all"][f"{pool}_vs_causal"])
                low, high = gap["ci"]
                lines.append(
                    f"  {group} {system} (n {len(part)}): {pool} "
                    f"{out[pool]['all']['s10']:.4f}, causal minus {pool} "
                    f"{-gap['estimate']:+.4f} [{-high:+.4f}, {-low:+.4f}]"
                )
        for line, p in zip(lines, holm(p_values), strict=True):
            print(f"{line} p {p:.4f}")


def main() -> None:
    """Print the split and the language contrast."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--hits", type=Path, nargs="+", required=True)
    parser.add_argument("--margin-days", type=int, default=0, help="margin of the hits")
    parser.add_argument("--dates", type=Path, help="CSV of corrected_dates.py")
    args = parser.parse_args()
    hits = read_hits(args.hits)
    corpus, _, _ = load_v2(args.root, args.dates)
    slices = {q: corpus.language_slice(q) for q in ("pol", "eng")}
    for query_set, sub in slices.items():
        print(f"{query_set}: S@10 of answerable queries")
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


if __name__ == "__main__":
    main()
