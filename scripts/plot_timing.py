"""Draw the post-to-fact-check gap and the causal pool size, and print their numbers.

Usage: uv run python scripts/plot_timing.py [data/raw] --dates CSV [--hits HITS ...]
Reads the Polish and English MultiClaim v2 slices, with the dates of the dataset and
with those of ``corrected_dates.py``, and writes ``gold_gap.png`` and
``causal_pool.png`` to ``report/checkpoint_3/figures``. ``--hits`` adds the
answerable posts and S@10 by causal pool size. Prints aggregates only, no ids.
"""

import argparse
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from gold_timing import read_hits
from matplotlib.dates import YearLocator
from poc_bm25 import load_v2

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus, earliest_time
from temporal_fact_checked_retrieval_eval.plotting import (
    COLUMN_SIZE_IN,
    COLUMN_STYLE,
    language_color,
)
from temporal_fact_checked_retrieval_eval.poc import gold_clusters, summarise
from temporal_fact_checked_retrieval_eval.stats import causal_pool_sizes, gold_gap_days

FOLDER = Path("report/checkpoint_3/figures")
LANGUAGES = (("pol", "pl", "Polish"), ("eng", "en", "English"))
GAP_EDGES = [-np.inf, -30, -7, -1, 0, 1, 7, 30, 365, np.inf]
POOL_EDGES = [0, 100, 1_000, 10_000, 100_000, np.inf]


def plot_gap(corpora: dict[str, DatedCorpus]) -> None:
    """Share of gold pairs per gap bin, one line per language and kind of date."""
    fig, ax = plt.subplots(figsize=COLUMN_SIZE_IN, layout="constrained")
    for code, short, name in LANGUAGES:
        for dates, corpus in corpora.items():
            gaps = np.array(gold_gap_days(corpus.language_slice(code)))
            share = 100 * np.histogram(gaps, GAP_EDGES)[0] / gaps.size
            ax.plot(
                share,
                color=language_color(short),
                linestyle="-" if dates == "corrected" else ":",
                marker="o" if dates == "corrected" else None,
                markersize=2.5,
                linewidth=1.2,
                label=f"{name}, {dates}",
            )
            quartiles = np.percentile(gaps, [25, 50, 75]).round(1)
            print(f"{name}, {dates}: pairs {gaps.size}, quartiles {quartiles} days")
            print("  share per bin (%)", share.round(1))
    print("bin edges (days)", GAP_EDGES)
    ax.set_xticks(np.arange(len(GAP_EDGES) - 2) + 0.5, map(str, GAP_EDGES[1:-1]))
    ax.set_xlabel("Days from post to fact-check")
    ax.set_ylabel("Gold pairs (%)")
    fig.legend(loc="outside upper center", ncols=2, frameon=False)
    fig.savefig(FOLDER / "gold_gap.png", dpi=300)
    plt.close(fig)


def plot_pool(corpus: DatedCorpus) -> None:
    """Causal pool size of every query against the date of its post."""
    fig, ax = plt.subplots(figsize=COLUMN_SIZE_IN, layout="constrained")
    for code, short, name in LANGUAGES:
        sub = corpus.language_slice(code)
        queries = sorted({p.post_id for p in sub.pairs})
        sizes = causal_pool_sizes(sub, queries)
        posted = np.array(
            [earliest_time(sub.posts[q].instances) for q in queries],
            dtype="datetime64[s]",
        )
        order = np.argsort(posted)
        ax.plot(
            posted[order],
            sizes[order],
            color=language_color(short),
            linestyle="-" if code == "pol" else "--",
            linewidth=1.2,
            label=name,
        )
        print(
            f"{name}: posts {posted.min()} to {posted.max()}, sizes p10/p50/p90",
            end=" ",
        )
        print(np.percentile(sizes, [10, 50, 90]), "zero", int((sizes == 0).sum()))
        years = posted.astype("datetime64[Y]")
        for year in np.unique(years):
            inside = sizes[years == year]
            print(f"  {year}: posts {inside.size}, median pool {np.median(inside):.0f}")
    ax.set_yscale("log")
    ax.xaxis.set_major_locator(YearLocator(4))
    ax.set_xlabel("Date of the post")
    ax.set_ylabel("Causal pool size")
    fig.legend(loc="outside upper center", ncols=2, frameon=False)
    fig.savefig(FOLDER / "causal_pool.png", dpi=300)
    plt.close(fig)


def print_pool_groups(corpus: DatedCorpus, paths: list[Path]) -> None:
    """Answerable rate and S@10 per causal pool size, language and system."""
    for query_set, systems in read_hits(paths).items():
        languages = query_set.partition(":")[0].split("+")
        sub = corpus.language_slice(languages[0], languages)
        for system, rows in systems.items():
            sizes = causal_pool_sizes(sub, [r["post_id"] for r in rows])
            group = np.digitize(sizes, POOL_EDGES)
            for g in np.unique(group):
                part = [
                    r | {"size_matched": r["causal"]}
                    for r, own in zip(rows, group, strict=True)
                    if own == g
                ]
                out = summarise(
                    part, clusters=gold_clusters(sub, [r["post_id"] for r in part])
                )
                scores = "; ".join(
                    f"{pool} {out[pool]['all']['s10']:.3f} [{{:.3f}}, {{:.3f}}]".format(
                        *out[pool]["all"]["s10_ci"]
                    )
                    for pool in ("random", "causal")
                )
                print(
                    f"{query_set} {system} pool {POOL_EDGES[g - 1]}-{POOL_EDGES[g]}: "
                    f"n {out['n']}, answerable {out['n_answerable']}; {scores}"
                )


def main() -> None:
    """Draw both figures and print the numbers behind them."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path("data/raw"))
    parser.add_argument("--dates", type=Path, required=True)
    parser.add_argument("--hits", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    corpus, _, _ = load_v2(args.root, args.dates)
    with mpl.rc_context(COLUMN_STYLE):
        plot_gap({"dataset": load_v2(args.root)[0], "corrected": corpus})
        plot_pool(corpus)
    print_pool_groups(corpus, args.hits)


if __name__ == "__main__":
    main()
