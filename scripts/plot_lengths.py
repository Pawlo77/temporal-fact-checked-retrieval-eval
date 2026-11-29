"""Draw the post-length histogram of the report and print what it leaves out.

Usage: uv run python scripts/plot_lengths.py [data/raw]
Reads the Polish and English MultiClaim v2 posts and writes
report/checkpoint_2/figures/post_lengths.png. Prints counts only, no text.
"""

import sys
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from poc_bm25 import _texts

from temporal_fact_checked_retrieval_eval.dataset.multiclaim import load_multiclaim
from temporal_fact_checked_retrieval_eval.plotting import language_color
from temporal_fact_checked_retrieval_eval.stats import token_lengths

OUTPUT = Path("report/checkpoint_2/figures/post_lengths.png")
SIZE_IN = (3.0, 1.9)  # one report column, included at 1:1
EDGES = [
    2.0**i for i in range(11)
]  # doubling bins: integer edges, heavy-tailed lengths


def main(root: Path) -> None:
    """Draw one outline per language and print the posts outside the bins."""
    folder = root / "multiclaim_v2"
    corpus = load_multiclaim(
        fact_checks_csv=folder / "fact_checks.csv",
        posts_csv=folder / "posts.csv",
        mapping_csv=folder / "fact_check_post_mapping.csv",
    )
    texts = _texts(folder / "posts.csv", "post_id", ("post_body",))
    style: dict[Any, Any] = {
        "font.family": "serif",
        "font.size": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
    with mpl.rc_context(style):
        fig, ax = plt.subplots(figsize=SIZE_IN, layout="constrained")
        for code, short, name in (("pol", "pl", "Polish"), ("eng", "en", "English")):
            ids = corpus.language_slice(code).posts
            lengths = np.array(token_lengths([texts[k] for k in ids]))
            ax.hist(
                lengths,
                bins=EDGES,
                weights=np.full(lengths.size, 100 / lengths.size),
                histtype="step",
                linewidth=1.2,
                linestyle="-" if code == "pol" else "--",
                color=language_color(short),
                label=name,
            )
            outside = (lengths < EDGES[0]) | (lengths > EDGES[-1])
            print(name, "posts", lengths.size, "outside the bins", int(outside.sum()))
            print(name, "median", np.median(lengths), "p90", np.percentile(lengths, 90))
        ax.set_xscale("log", base=2)
        ax.set_xticks([1, 4, 16, 64, 256, 1024], ["1", "4", "16", "64", "256", "1024"])
        ax.set_xlabel("Words per post")
        ax.set_ylabel("Share of posts (%)")
        fig.legend(loc="outside upper center", ncols=2, frameon=False)
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUTPUT, dpi=300)
        plt.close(fig)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"))
