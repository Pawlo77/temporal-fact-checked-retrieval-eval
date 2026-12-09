"""Run a dense encoder through the three-pool proof of concept on MultiClaim v2.

Usage: uv run --extra dense python scripts/poc_dense.py MODEL [data/raw] [lang[:n] ...]
MODEL is ``e5`` (intfloat/multilingual-e5-large) or ``mmlw``
(sdadas/mmlw-retrieval-roberta-large, Polish). Same query sets and ``--results``
as ``poc_bm25.py``; prints scores, wall time and peak memory as JSON. Post text is
never printed.
"""

import argparse
import json

import numpy as np
from poc_bm25 import load_v2, parser
from sentence_transformers import SentenceTransformer

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus
from temporal_fact_checked_retrieval_eval.poc import ScoreFn, run_languages

# Hugging Face commits used for the Phase 2 runs.
MODELS = {
    "e5": (
        "intfloat/multilingual-e5-large",
        "3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3",
        "query: ",
        "passage: ",
    ),
    "mmlw": (
        "sdadas/mmlw-retrieval-roberta-large",
        "782c6d05aa3b87be810e06d1c798e2fa666b026a",
        "zapytanie: ",
        "",
    ),
}


def main() -> None:
    """Encode each language slice once and score it under three seeds."""
    model_arg = argparse.ArgumentParser(add_help=False)
    model_arg.add_argument("model", choices=MODELS)
    args = parser(__doc__, parents=[model_arg]).parse_args()
    name, revision, query_prefix, passage_prefix = MODELS[args.model]
    model = SentenceTransformer(name, revision=revision)
    corpus, fc_texts, post_texts = load_v2(args.root)

    def encode(texts: list[str]) -> np.ndarray:
        return model.encode(
            texts, batch_size=128, normalize_embeddings=True, show_progress_bar=False
        )

    def build(sub: DatedCorpus, queries: list[str]) -> ScoreFn:
        fc_emb = encode([passage_prefix + fc_texts[f] for f in sub.fact_checks])
        q_emb = encode([query_prefix + post_texts[q] for q in queries])
        row = {q: i for i, q in enumerate(queries)}
        return lambda q: fc_emb @ q_emb[row[q]]

    out = run_languages(
        corpus,
        args.languages,
        build,
        system=args.model,
        model_id=name,
        results=args.results,
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
