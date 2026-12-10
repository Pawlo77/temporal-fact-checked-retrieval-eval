"""Print the S@10 results tables as LaTeX rows: unconditional, then answerable-only.

Usage: uv run python scripts/results_tables.py RESULTS.csv [RESULTS.csv ...]
One row per system, query set and margin; one column per pool with the seed-pooled
S@10 and its widest 95% cluster-bootstrap interval. ``ns`` marks a pool whose
difference to the causal pool is not significant after Holm correction (p >= 0.05),
see ``results_table``.
"""

import argparse
from pathlib import Path

from temporal_fact_checked_retrieval_eval.poc import (
    PROTOCOLS,
    read_results,
    results_table,
)


def main() -> None:
    """Read the results files and print both tables."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, nargs="+")
    rows = [r for path in parser.parse_args().results for r in read_results(path)]
    table = results_table(rows)
    for flag, title in ((False, "unconditional"), (True, "answerable only")):
        print(f"% S@10, {title}: queries & random & size-matched & causal")
        for system, query_set, margin in sorted({k[:3] for k in table}):
            cells = [table[system, query_set, margin, flag, pool] for pool in PROTOCOLS]
            label = f"{system}, {query_set}" + (
                f", margin {margin} d" if margin else ""
            )
            values = [
                f"{c.s10:.3f} [{c.s10_low:.3f}, {c.s10_high:.3f}]"
                + (
                    "$^{\\mathrm{ns}}$"
                    if c.p_holm is not None and c.p_holm >= 0.05
                    else ""
                )
                for c in cells
            ]
            print(f"{label} & {cells[0].n_queries:,} & " + " & ".join(values) + " \\\\")


if __name__ == "__main__":
    main()
