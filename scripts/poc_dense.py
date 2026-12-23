"""Run a dense encoder through the three-pool proof of concept on MultiClaim v2.

Usage: uv run --extra dense python scripts/poc_dense.py MODEL [data/raw] [lang[:n] ...]
MODEL is ``e5`` (intfloat/multilingual-e5-large) or ``mmlw``
(sdadas/mmlw-retrieval-roberta-large, Polish). Same query sets, ``--results``
and ``--margin-days`` as ``poc_bm25.py``; prints scores, wall time and peak memory
as JSON. Post text is never printed. ``--rerank`` rescores the top 100 of the
encoder in each pool with the cross-encoder BAAI/bge-reranker-v2-m3.
"""

import argparse
import json
from collections.abc import Callable

import numpy as np
from poc_bm25 import load_v2, parser
from sentence_transformers import CrossEncoder, SentenceTransformer
from torch.nn import Identity

from temporal_fact_checked_retrieval_eval.dataset import DatedCorpus
from temporal_fact_checked_retrieval_eval.poc import (
    Rescore,
    ScoreFn,
    run_languages,
)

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
RERANKER = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"


def main() -> None:
    """Encode each language slice once and score it under three seeds."""
    model_arg = argparse.ArgumentParser(add_help=False)
    model_arg.add_argument("model", choices=MODELS)
    model_arg.add_argument("--rerank", action="store_true", help=f"add {RERANKER}")
    args = parser(__doc__, parents=[model_arg]).parse_args()
    name, revision, query_prefix, passage_prefix = MODELS[args.model]
    # mmlw ships float16 weights; scores in float16 tie at the top 10 and are slow.
    model = SentenceTransformer(name, revision=revision).float()
    corpus, fc_texts, post_texts = load_v2(args.root, args.dates)

    def encode(texts: list[str]) -> np.ndarray:
        return model.encode(
            texts, batch_size=128, normalize_embeddings=True, show_progress_bar=False
        )

    def build(sub: DatedCorpus, queries: list[str]) -> ScoreFn:
        fc_emb = encode([passage_prefix + fc_texts[f] for f in sub.fact_checks])
        q_emb = encode([query_prefix + post_texts[q] for q in queries])
        row = {q: i for i, q in enumerate(queries)}
        return lambda q: fc_emb @ q_emb[row[q]]

    rerank: Callable[[DatedCorpus, list[str]], Rescore] | None = None
    if args.rerank:
        cross = CrossEncoder(RERANKER, revision=RERANKER_REVISION, max_length=512)

        def rerank_slice(sub: DatedCorpus, _queries: list[str]) -> Rescore:
            fc_ids = list(sub.fact_checks)

            def rescore(q: str, candidates: np.ndarray) -> np.ndarray:
                pairs = [(post_texts[q], fc_texts[fc_ids[i]]) for i in candidates]
                # Raw logits: the default sigmoid saturates to ties at 1.0.
                return np.asarray(
                    cross.predict(
                        pairs,
                        batch_size=32,
                        activation_fn=Identity(),
                        show_progress_bar=False,
                    )
                )

            return rescore

        rerank = rerank_slice

    out = run_languages(
        corpus,
        args.languages,
        build,
        system=f"{args.model}+bge" if args.rerank else args.model,
        model_id=f"{name} + {RERANKER}" if args.rerank else name,
        results=args.results,
        margin_days=args.margin_days,
        rerank=rerank,
        texts=(post_texts, fc_texts),
        query_hits=args.query_hits,
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
