"""Proof of concept: one query set under three pools, and the shared results file."""

import csv
import math
import re
import resource
import sys
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Any

import bm25s  # type: ignore[import-untyped]
import numpy as np

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    GoldPair,
    earliest_time,
)
from temporal_fact_checked_retrieval_eval.orchestration.reproducibility import (
    collect_reproducibility_report,
)

PROTOCOLS = ("random", "size_matched", "causal")
SEEDS = (0, 1, 2)
type ScoreFn = Callable[[str], np.ndarray]
type Rescore = Callable[[str, np.ndarray], np.ndarray]
RERANK_TOP = 100
"""First-stage candidates per pool that a reranker rescores."""
_EPOCH = datetime(1970, 1, 1)
_TOKEN = re.compile(r"\w+")


@dataclass(frozen=True, slots=True)
class ResultRow:
    """One aggregate result; holds no post text and no ids."""

    system: str
    model_id: str
    language: str
    pool: str
    margin_days: int
    query_set: str
    n_queries: int
    s10: float
    mrr: float
    answerable_only: bool
    seed: int
    git_commit: str
    s10_low: float
    s10_high: float
    p_vs_causal: float | None
    """Paired permutation p-value of S@10 against the causal pool; None for it."""


_HEADER = [f.name for f in fields(ResultRow)]


def _check_header(header: Sequence[str] | None, path: Path) -> None:
    """Refuse a results file of another schema; older files must be regenerated."""
    if list(header or []) != _HEADER:
        msg = f"{path} has another results header; regenerate it"
        raise ValueError(msg)


def append_results(rows: Sequence[ResultRow], path: Path) -> None:
    """Append ``rows`` to the CSV at ``path``; a new file starts with the header.

    Raises:
        ValueError: The file has another header, such as an older schema.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size:
        with path.open(newline="", encoding="utf-8") as handle:
            _check_header(next(csv.reader(handle)), path)
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, _HEADER)
        if handle.tell() == 0:
            writer.writeheader()
        writer.writerows(asdict(row) for row in rows)


def read_results(path: Path) -> list[ResultRow]:
    """Read the rows written by :func:`append_results`."""
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        _check_header(reader.fieldnames, path)
        return [
            ResultRow(
                system=r["system"],
                model_id=r["model_id"],
                language=r["language"],
                pool=r["pool"],
                margin_days=int(r["margin_days"]),
                query_set=r["query_set"],
                n_queries=int(r["n_queries"]),
                s10=float(r["s10"]),
                mrr=float(r["mrr"]),
                answerable_only=r["answerable_only"] == "True",
                seed=int(r["seed"]),
                git_commit=r["git_commit"],
                s10_low=float(r["s10_low"]),
                s10_high=float(r["s10_high"]),
                p_vs_causal=float(r["p_vs_causal"]) if r["p_vs_causal"] else None,
            )
            for r in reader
        ]


QUERY_HITS = (
    "system",
    "query_set",
    "post_id",
    "answerable",
    "random",
    "size_matched",
    "causal",
)
"""Columns of the per-query hits file: ids only, never text; it stays gitignored."""


def append_query_hits(
    rows: Sequence[dict[str, Any]], path: Path, *, system: str, query_set: str
) -> None:
    """Append each query's S@10 hit under the three pools to ``path``.

    One seed's rows are enough: only the size-matched pool differs between seeds.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, QUERY_HITS)
        if handle.tell() == 0:
            writer.writeheader()
        writer.writerows(
            {
                "system": system,
                "query_set": query_set,
                "post_id": r["post_id"],
                "answerable": int(r["answerable"]),
                "random": int(r["random"] > 0),
                "size_matched": int(r["size_matched"] > 0),
                "causal": int(r["causal"] > 0),
            }
            for r in rows
        )


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens."""
    return _TOKEN.findall(text.lower())


def jaccard(a: str, b: str) -> float:
    """Overlap of the word sets of two texts, 0 when both are empty."""
    first, second = set(tokenize(a)), set(tokenize(b))
    return len(first & second) / (len(first | second) or 1)


def _rank_score(
    scores: np.ndarray,
    mask: np.ndarray,
    gold: np.ndarray,
    k: int,
    rerank: Callable[[np.ndarray], np.ndarray] | None = None,
) -> float:
    """Reciprocal rank of the first gold item in the top ``k`` of the masked pool.

    With ``rerank``, the top ``RERANK_TOP`` of the pool are ordered by its scores.
    """
    in_pool = np.flatnonzero(mask)
    if in_pool.size == 0:
        return 0.0
    ranked = in_pool[np.argsort(-scores[in_pool], kind="stable")]
    if rerank:
        candidates = ranked[:RERANK_TOP]
        ranked = candidates[np.argsort(-rerank(candidates), kind="stable")]
    top = ranked[:k]
    hits = np.flatnonzero(np.isin(top, gold))
    return 1.0 / (hits[0] + 1) if hits.size else 0.0


def _fact_check_seconds(corpus: DatedCorpus) -> np.ndarray:
    """Earliest time of each fact-check in corpus order, in seconds; undated is inf."""
    return np.array([
        (t - _EPOCH).total_seconds() if (t := earliest_time(fc.instances)) else np.inf
        for fc in corpus.fact_checks.values()
    ])


def _cutoff(corpus: DatedCorpus, post_id: str, margin_days: int) -> float:
    """Seconds before which a fact-check is in the causal pool of ``post_id``."""
    post_time = earliest_time(corpus.posts[post_id].instances)
    if post_time is None:
        msg = f"post {post_id} is undated"
        raise ValueError(msg)
    return (post_time - _EPOCH).total_seconds() - margin_days * 86_400


def evaluate_scores(
    corpus: DatedCorpus,
    score_fn: ScoreFn,
    post_ids: Sequence[str],
    *,
    seed: int = 0,
    k: int = 10,
    margin_days: int = 0,
    rescore: Rescore | None = None,
) -> list[dict[str, Any]]:
    """Rank each post under the three pools of one fixed query set.

    Args:
        corpus: Dated corpus; its fact-checks, in insertion order, are the full pool.
        score_fn: Post id to the scores of every fact-check, in corpus order.
        post_ids: The query set, scored identically under every protocol.
        seed: Seed of the size-matched sampling.
        k: Cut-off of the reciprocal rank (MRR@k).
        margin_days: The causal pool keeps fact-checks dated more than this many days
            before the post.
        rescore: Scores a post's candidate fact-checks (indices in corpus order); it
            reorders the first-stage top ``RERANK_TOP`` of each pool.

    Returns:
        One row per post: ``answerable`` (a gold fact-check predates it),
        ``pool_size`` (causal pool size) and the reciprocal rank at ``k`` under
        ``random``, ``size_matched`` and ``causal``; 0 when no gold is in the top ``k``.
    """
    fc_ids = list(corpus.fact_checks)
    index = {fc: i for i, fc in enumerate(fc_ids)}
    times = _fact_check_seconds(corpus)
    gold_of: dict[str, list[int]] = {}
    for pair in corpus.pairs:
        if pair.fact_check_id in index:
            gold_of.setdefault(pair.post_id, []).append(index[pair.fact_check_id])
    rng = np.random.default_rng(seed)
    rows = []
    for post_id in post_ids:
        causal = times < _cutoff(corpus, post_id, margin_days)
        gold = np.array(gold_of.get(post_id, []), dtype=int)
        gold_in_pool = gold[causal[gold]] if gold.size else gold
        scores = score_fn(post_id)
        rerank = partial(rescore, post_id) if rescore else None
        size = int(causal.sum())
        forced = np.unique(gold_in_pool)[:size]
        pool = np.zeros_like(causal)
        pool[forced] = True
        others = np.flatnonzero(~pool)
        pool[rng.choice(others, size - forced.size, replace=False)] = True
        rows.append({
            "post_id": post_id,
            "answerable": bool(gold_in_pool.size),
            "pool_size": size,
            "random": _rank_score(scores, np.ones_like(causal), gold, k, rerank),
            "size_matched": _rank_score(scores, pool, gold, k, rerank),
            "causal": _rank_score(scores, causal, gold, k, rerank),
        })
    return rows


def bm25_score_fn(
    corpus: DatedCorpus, fc_texts: Mapping[str, str], post_texts: Mapping[str, str]
) -> ScoreFn:
    """Index the fact-checks of ``corpus`` and return the BM25 scores of a post.

    Document-frequency statistics come from the whole corpus; only the candidate
    set is restricted, so the causal pool still shares full-corpus statistics.
    """
    retriever = bm25s.BM25()
    retriever.index(
        [tokenize(fc_texts.get(f, "")) for f in corpus.fact_checks], show_progress=False
    )
    return lambda post_id: retriever.get_scores(tokenize(post_texts.get(post_id, "")))


def causal_bm25_score_fn(
    corpus: DatedCorpus,
    fc_texts: Mapping[str, str],
    post_texts: Mapping[str, str],
    *,
    margin_days: int = 0,
    k1: float = 1.5,
    b: float = 0.75,
) -> ScoreFn:
    """BM25 whose statistics for a post come only from fact-checks in its causal pool.

    Document frequency, document count and average length are those of the causal
    pool (same cutoff and margin as :func:`evaluate_scores`); ``k1``, ``b`` and the
    Lucene IDF are the bm25s defaults, so the gap to :func:`bm25_score_fn` comes from
    the statistics alone. Fact-checks outside the pool get scores too, from the same
    statistics, but only the causal pool is the control.
    """
    times = _fact_check_seconds(corpus)
    order = np.argsort(times, kind="stable")
    sorted_times = times[order]
    fc_ids = list(corpus.fact_checks)
    vocab: dict[str, int] = {}
    terms, ranks, counts = [], [], []  # one small array per fact-check, not per token
    lengths = np.zeros(len(fc_ids))
    for rank, i in enumerate(order):
        tokens = tokenize(fc_texts.get(fc_ids[i], ""))
        lengths[rank] = len(tokens)
        bag = Counter(tokens)
        ids = (vocab.setdefault(term, len(vocab)) for term in bag)
        terms.append(np.fromiter(ids, int, len(bag)))
        ranks.append(np.full(len(bag), rank))
        counts.append(np.fromiter(bag.values(), float, len(bag)))
    # Postings per term in time order: a term's df at a cutoff is a binary search.
    by_term = np.argsort(np.concatenate(terms), kind="stable")
    term_of = np.concatenate(terms)[by_term]
    doc_of = np.concatenate(ranks)[by_term]
    tf_of = np.concatenate(counts)[by_term]
    start = np.searchsorted(term_of, np.arange(len(vocab) + 1))
    total_length = np.concatenate([[0.0], np.cumsum(lengths)])

    def score(post_id: str) -> np.ndarray:
        n = int(np.searchsorted(sorted_times, _cutoff(corpus, post_id, margin_days)))
        by_rank = np.zeros(len(fc_ids))
        if n == 0:
            return by_rank
        average = total_length[n] / n or 1.0  # a pool of empty texts matches nothing
        norm = k1 * (1 - b + b * lengths / average)
        for term, repeats in Counter(tokenize(post_texts.get(post_id, ""))).items():
            if term not in vocab:
                continue
            postings = slice(start[vocab[term]], start[vocab[term] + 1])
            docs, tf = doc_of[postings], tf_of[postings]
            df = np.searchsorted(docs, n)
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            by_rank[docs] += repeats * idf * tf / (tf + norm[docs])
        out = np.empty_like(by_rank)
        out[order] = by_rank
        return out

    return score


def _cached(rescore: Rescore) -> Rescore:
    """Wrap ``rescore`` so each post and fact-check pair is scored once."""
    cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    def cached(post_id: str, candidates: np.ndarray) -> np.ndarray:
        known, values = cache.get(post_id, (np.empty(0, int), np.empty(0)))
        new = np.setdiff1d(candidates, known)
        if new.size:
            known = np.concatenate([known, new])
            values = np.concatenate([values, rescore(post_id, new)])
            order = np.argsort(known)
            known, values = known[order], values[order]
            cache[post_id] = known, values
        return values[np.searchsorted(known, candidates)]

    return cached


@dataclass(frozen=True, slots=True)
class SystemRun:
    """Rows of :func:`evaluate_scores` per seed, with the cost of the run."""

    rows: dict[int, list[dict[str, Any]]]
    seconds: float
    peak_rss_mb: float
    """Peak resident memory of the whole process, not of this run alone."""


def run_system(
    corpus: DatedCorpus,
    score_fn: ScoreFn,
    post_ids: Sequence[str],
    seeds: Sequence[int],
    margin_days: int = 0,
    rescore: Rescore | None = None,
) -> SystemRun:
    """Score one query set under the three pools, once per size-matched seed.

    The time covers the scoring passes only, not indexing or encoding; ``rescore``
    runs once per post and fact-check pair across pools and seeds.
    """
    cached = _cached(rescore) if rescore else None
    start = time.perf_counter()
    rows = {
        seed: evaluate_scores(
            corpus,
            score_fn,
            post_ids,
            seed=seed,
            margin_days=margin_days,
            rescore=cached,
        )
        for seed in seeds
    }
    seconds = time.perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # ru_maxrss is in kilobytes on Linux and in bytes on macOS.
    megabyte = 1024 if sys.platform == "linux" else 1024**2
    return SystemRun(rows, seconds, peak / megabyte)


def gold_clusters(corpus: DatedCorpus, post_ids: Sequence[str]) -> np.ndarray:
    """Cluster label of each post; posts linked by shared gold fact-checks share one.

    Posts that share a gold fact-check are not independent, so they are resampled
    together. A post with no gold pair is its own cluster.
    """
    parent: dict[tuple[str, str], tuple[str, str]] = {}

    def root(node: tuple[str, str]) -> tuple[str, str]:
        while (up := parent.setdefault(node, node)) != node:
            parent[node] = parent.setdefault(up, up)  # path compression
            node = up
        return node

    for pair in corpus.pairs:
        parent[root(("post", pair.post_id))] = root(("fc", pair.fact_check_id))
    roots = [root(("post", post_id)) for post_id in post_ids]
    return np.unique([f"{kind}:{key}" for kind, key in roots], return_inverse=True)[1]


def _boot_means(
    values: np.ndarray, weight: np.ndarray, labels: np.ndarray, draws: np.ndarray
) -> np.ndarray:
    """Weighted mean of ``values`` per cluster resample (a row of ``draws``)."""
    size = draws.shape[1]
    total = np.bincount(labels, values * weight, size)[draws].sum(axis=1)
    denominator = np.bincount(labels, weight, size)[draws].sum(axis=1)
    return np.asarray(total / np.where(denominator, denominator, np.nan))


def _dense(clusters: Sequence[int] | np.ndarray | None, n: int) -> np.ndarray:
    """Labels ``0..k-1`` of ``clusters``; every query is its own cluster when None."""
    if clusters is None:
        return np.arange(n)
    return np.unique(np.asarray(clusters), return_inverse=True)[1]


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm step-down adjusted p-values, in the input order."""
    order = np.argsort(p_values)
    scaled = np.asarray(p_values, dtype=float)[order] * (
        len(order) - np.arange(len(order))
    )
    adjusted = np.empty(len(order))
    adjusted[order] = np.minimum(np.maximum.accumulate(scaled), 1.0)
    return [float(x) for x in adjusted]


def paired_permutation_p(
    a: Sequence[float] | np.ndarray,
    b: Sequence[float] | np.ndarray,
    *,
    resamples: int = 10_000,
    seed: int = 0,
) -> float:
    """Two-sided paired sign-flip permutation p-value for equal means.

    Args:
        a: Per-query scores of one system.
        b: Per-query scores of the other, aligned with ``a``.
        resamples: Random sign assignments of the per-query differences.
        seed: Seed of the sign draws.

    Returns:
        ``(hits + 1) / (resamples + 1)``, where a hit is a permuted mean difference at
        least as large in absolute value as the observed one.
    """
    diff = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    if not diff.any():
        return 1.0
    rng = np.random.default_rng(seed)
    observed = abs(diff.sum())
    chunk = max(1, 2_000_000 // diff.size)
    hits = 0
    for start in range(0, resamples, chunk):
        signs = rng.choice((-1.0, 1.0), size=(min(chunk, resamples - start), diff.size))
        hits += int((np.abs(signs @ diff) >= observed - 1e-9).sum())
    return (hits + 1) / (resamples + 1)


def did_interval(
    rows_a: Sequence[dict[str, Any]],
    rows_b: Sequence[dict[str, Any]],
    *,
    clusters_a: Sequence[int] | np.ndarray | None = None,
    clusters_b: Sequence[int] | np.ndarray | None = None,
    resamples: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Difference in differences of S@10, causal minus random, of query set A minus B.

    Args:
        rows_a: Output of :func:`evaluate_scores` for the focus language.
        rows_b: Output of :func:`evaluate_scores` for the control language.
        clusters_a: Cluster of each row of ``rows_a`` (:func:`gold_clusters`); each
            row is its own cluster when None.
        clusters_b: The same for ``rows_b``.
        resamples: Bootstrap resamples of clusters, drawn independently within each
            query set.
        seed: Bootstrap seed.

    Returns:
        ``estimate`` and the 95% percentile interval ``ci``.
    """
    penalties = [
        np.array([float(r["causal"] > 0) - float(r["random"] > 0) for r in rows])
        for rows in (rows_a, rows_b)
    ]
    rng = np.random.default_rng(seed)
    boot = []
    for p, clusters in zip(penalties, (clusters_a, clusters_b), strict=True):
        labels = _dense(clusters, len(p))
        draws = rng.integers(0, labels.max() + 1, (resamples, labels.max() + 1))
        boot.append(_boot_means(p, np.ones(len(p)), labels, draws))
    return {
        "estimate": float(penalties[0].mean() - penalties[1].mean()),
        "ci": [float(x) for x in np.percentile(boot[0] - boot[1], [2.5, 97.5])],
    }


def summarise(
    rows: Sequence[dict[str, Any]],
    *,
    clusters: Sequence[int] | np.ndarray | None = None,
    resamples: int = 1000,
    permutations: int = 10_000,
    seed: int = 0,
) -> dict[str, Any]:
    """Mean S@10 and MRR@10 per protocol with paired cluster-bootstrap 95% intervals.

    Args:
        rows: Output of :func:`evaluate_scores`.
        clusters: Cluster of each row (:func:`gold_clusters`), resampled and permuted
            as a whole; each row is its own cluster when None.
        resamples: Bootstrap resamples over clusters, shared by all protocols.
        permutations: Sign flips of the paired permutation tests.
        seed: Bootstrap and permutation seed.

    Returns:
        ``n``, ``n_answerable`` and, per protocol, ``all`` and ``answerable`` entries
        with ``s10``, ``mrr`` and their intervals ``s10_ci`` and ``mrr_ci``; ``tests``
        holds the paired permutation p-values of S@10 for each of the random and
        size-matched pools against the causal pool.
    """
    if not rows:
        msg = "no queries to summarise"
        raise ValueError(msg)
    answerable = np.array([r["answerable"] for r in rows], dtype=float)
    labels = _dense(clusters, len(rows))
    size = labels.max() + 1
    draws = np.random.default_rng(seed).integers(0, size, (resamples, size))
    out: dict[str, Any] = {"n": len(rows), "n_answerable": int(answerable.sum())}
    for name in PROTOCOLS:
        rr = np.array([r[name] for r in rows])
        out[name] = {}
        for label, weight in (("all", np.ones(len(rows))), ("answerable", answerable)):
            out[name][label] = {}
            for key, values in (("s10", (rr > 0).astype(float)), ("mrr", rr)):
                total = weight.sum()
                boot = _boot_means(values, weight, labels, draws)
                out[name][label][key] = (
                    float((values * weight).sum() / total) if total else 0.0
                )
                out[name][label][f"{key}_ci"] = (
                    [float(x) for x in np.nanpercentile(boot, [2.5, 97.5])]
                    if total
                    else [0.0, 0.0]
                )
    out["tests"] = {}
    for label, weight in (("all", np.ones(len(rows))), ("answerable", answerable)):
        # Signs flip per cluster sum; a cluster with no kept query adds nothing.
        hit = {
            n: np.bincount(labels, np.array([r[n] > 0 for r in rows]) * weight, size)
            for n in PROTOCOLS
        }
        out["tests"][label] = {
            f"{n}_vs_causal": paired_permutation_p(
                hit[n], hit["causal"], resamples=permutations, seed=seed
            )
            for n in ("random", "size_matched")
        }
    return out


def result_rows(
    summary: Mapping[str, Any],
    *,
    system: str,
    model_id: str,
    language: str,
    query_set: str,
    seed: int,
    git_commit: str,
    margin_days: int = 0,
) -> list[ResultRow]:
    """Turn :func:`summarise` output into one row per pool and answerable flag.

    ``query_set`` is the language, plus the size if sampled, such as ``eng:3000``.
    """
    return [
        ResultRow(
            system=system,
            model_id=model_id,
            language=language,
            pool=pool,
            margin_days=margin_days,
            query_set=query_set,
            n_queries=summary[count],
            s10=summary[pool][label]["s10"],
            mrr=summary[pool][label]["mrr"],
            answerable_only=label == "answerable",
            seed=seed,
            git_commit=git_commit,
            s10_low=summary[pool][label]["s10_ci"][0],
            s10_high=summary[pool][label]["s10_ci"][1],
            p_vs_causal=summary["tests"][label].get(f"{pool}_vs_causal"),
        )
        for pool in PROTOCOLS
        for label, count in (("all", "n"), ("answerable", "n_answerable"))
    ]


def gap_decomposition(
    rows: Sequence[dict[str, Any]],
    *,
    clusters: Sequence[int] | np.ndarray | None = None,
    resamples: int = 1000,
    seed: int = 0,
) -> dict[str, dict[str, Any]]:
    """Split the random-to-causal S@10 gap into parts that add up to it.

    Every part is a sum over its queries divided by all queries of the one fixed
    query set, so the parts are additive by construction:

    - ``answerability``: random hits of queries with no earlier gold, which no
      causal pool can retrieve;
    - ``pool_size``: random minus size-matched hits of answerable queries; the
      size-matched pool always holds the earlier gold, so this is a lower bound on
      the effect of size alone;
    - ``composition``: size-matched minus causal hits of answerable queries, the
      effect of the pool holding earlier rather than random fact-checks.

    ``answerability`` is a partition of the queries and does not depend on order.
    The other two follow the fixed chain random, size-matched, causal; the reverse
    order would need a random-size pool of earlier fact-checks, which is not built,
    so no Shapley averaging over orders is done.

    Args:
        rows: Output of :func:`evaluate_scores`.
        clusters: Cluster of each row, see :func:`summarise`.
        resamples: Cluster-bootstrap resamples, shared by all parts.
        seed: Bootstrap seed.

    Returns:
        ``gap`` and each part with its ``estimate`` and 95% interval ``ci``.
    """
    hit = {n: np.array([r[n] > 0 for r in rows], float) for n in PROTOCOLS}
    answerable = np.array([r["answerable"] for r in rows], float)
    parts = {
        "gap": hit["random"] - hit["causal"],
        "answerability": (1 - answerable) * hit["random"],
        "pool_size": answerable * (hit["random"] - hit["size_matched"]),
        "composition": answerable * (hit["size_matched"] - hit["causal"]),
    }
    labels = _dense(clusters, len(rows))
    size = labels.max() + 1
    draws = np.random.default_rng(seed).integers(0, size, (resamples, size))
    ones = np.ones(len(rows))
    return {
        name: {
            "estimate": float(values.mean()),
            "ci": [
                float(x)
                for x in np.percentile(
                    _boot_means(values, ones, labels, draws), [2.5, 97.5]
                )
            ],
        }
        for name, values in parts.items()
    }


def query_covariates(
    corpus: DatedCorpus,
    post_ids: Sequence[str],
    post_texts: Mapping[str, str],
    fc_texts: Mapping[str, str],
) -> dict[str, np.ndarray]:
    """Per-query covariates of the gap, aligned with ``post_ids``.

    Returns:
        ``log_lag_days``: signed ``log1p`` of the days from the earliest dated gold
        fact-check to the post, positive when the gold is earlier, NaN when no gold
        is dated; ``overlap``: best token Jaccard overlap of the post with a gold
        text; ``cross_lingual``: a gold fact-check is in another language;
        ``rel_<type>``: some gold pair has that relationship (versus none has),
        for every type but the most common.
    """
    gold: dict[str, list[GoldPair]] = {}
    for pair in corpus.pairs:
        gold.setdefault(pair.post_id, []).append(pair)
    types = Counter(p.relationship for p in corpus.pairs if p.relationship)
    flags = [kind for kind, _ in types.most_common()[1:]]
    out = {
        name: np.zeros(len(post_ids))
        for name in ("log_lag_days", "overlap", "cross_lingual")
    } | {f"rel_{kind}": np.zeros(len(post_ids)) for kind in flags}
    for i, post_id in enumerate(post_ids):
        post, pairs = corpus.posts[post_id], gold.get(post_id, [])
        fcs = [corpus.fact_checks[p.fact_check_id] for p in pairs]
        times = [t for f in fcs if (t := earliest_time(f.instances)) is not None]
        post_time = earliest_time(post.instances)
        days = (
            (post_time - min(times)).total_seconds() / 86_400
            if times and post_time
            else math.nan
        )
        out["log_lag_days"][i] = math.copysign(math.log1p(abs(days)), days)
        text = post_texts.get(post_id, "")
        out["overlap"][i] = max(
            (jaccard(text, fc_texts.get(f.id, "")) for f in fcs), default=0.0
        )
        out["cross_lingual"][i] = any(f.language != post.language for f in fcs)
        for kind in flags:
            out[f"rel_{kind}"][i] = any(p.relationship == kind for p in pairs)
    return out


def covariate_effects(
    loss: Sequence[float] | np.ndarray,
    covariates: Mapping[str, np.ndarray],
    *,
    clusters: Sequence[int] | np.ndarray | None = None,
    resamples: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Linear regression of the per-query loss on the covariates.

    Queries with a NaN covariate are dropped and constant covariates left out. The
    intervals come from a cluster bootstrap, done as weighted least squares with each
    query weighted by how often its cluster was drawn; resamples where a covariate
    turns constant are skipped. With the random-minus-causal loss, lag and causal
    pool size are tied to answerability by construction, so their effects partly
    restate the answerability part of :func:`gap_decomposition`.

    Args:
        loss: Per-query loss, such as random minus causal hit.
        covariates: Name to per-query values, see :func:`query_covariates`.
        clusters: Cluster of each query, see :func:`summarise`.
        resamples: Bootstrap resamples.
        seed: Bootstrap seed.

    Returns:
        ``n`` queries used, ``dropped`` constant covariates, ``resamples`` kept and,
        per kept covariate and ``intercept``, ``coef`` and the 95% interval ``ci``.
    """
    y = np.asarray(loss, dtype=float)
    keep = np.all([np.isfinite(v) for v in covariates.values()], axis=0)
    names = [n for n, v in covariates.items() if np.ptp(v[keep]) > 0]
    x = np.column_stack([np.ones(keep.sum())] + [covariates[n][keep] for n in names])
    y = y[keep]
    labels = _dense(None if clusters is None else np.asarray(clusters)[keep], len(y))
    size = labels.max() + 1
    rng = np.random.default_rng(seed)

    def fit(w: np.ndarray) -> np.ndarray | None:
        root = np.sqrt(w)
        coef, _, rank, _ = np.linalg.lstsq(x * root[:, None], y * root, rcond=None)
        return coef if rank == x.shape[1] else None

    coef = fit(np.ones(len(y)))
    if coef is None:
        msg = "covariates are collinear"
        raise ValueError(msg)
    boot = [
        b
        for _ in range(resamples)
        if (b := fit(np.bincount(rng.integers(0, size, size), minlength=size)[labels]))
        is not None
    ]
    low, high = np.percentile(boot, [2.5, 97.5], axis=0)
    out: dict[str, Any] = {
        "n": int(keep.sum()),
        "dropped": [n for n in covariates if n not in names],
        "resamples": len(boot),
    }
    return out | {
        name: {"coef": float(c), "ci": [float(lo), float(hi)]}
        for name, c, lo, hi in zip(["intercept", *names], coef, low, high, strict=True)
    }


@dataclass(frozen=True, slots=True)
class TableCell:
    """One pool of one system and query set, pooled over seeds."""

    n_queries: int
    s10: float
    """Mean over seeds."""
    s10_low: float
    """Lowest bound of the per-seed intervals; their envelope, not a CI of the mean."""
    s10_high: float
    """Highest bound of the per-seed intervals."""
    p_holm: float | None
    """Largest p-value over seeds, Holm-adjusted; None for the causal pool."""


type TableKey = tuple[str, str, int, bool, str]
"""System, query set, margin days, answerable flag and pool."""


def results_table(rows: Sequence[ResultRow]) -> dict[TableKey, TableCell]:
    """Pool the rows of each system, query set, margin, flag and pool over seeds.

    Only size-matched pools differ by seed; the conservative pooling (widest
    interval, largest p-value) keeps them comparable with the others. The Holm
    family is every comparison with the causal pool that shares the answerable flag
    and the margin, so each table and each margin sensitivity run is corrected apart.

    Raises:
        ValueError: A seed appears twice in one cell, as after a repeated run.
    """
    groups: dict[TableKey, list[ResultRow]] = {}
    for r in rows:
        key = (r.system, r.query_set, r.margin_days, r.answerable_only, r.pool)
        groups.setdefault(key, []).append(r)
    for key, group in groups.items():
        if len({r.seed for r in group}) < len(group):
            msg = f"repeated seed in {key}; drop the older run"
            raise ValueError(msg)
    raw: dict[TableKey, float] = {}
    for key, group in groups.items():
        p_values = [r.p_vs_causal for r in group if r.p_vs_causal is not None]
        if p_values:
            raw[key] = max(p_values)
    adjusted: dict[TableKey, float] = {}
    for family_key in {(key[2], key[3]) for key in raw}:
        family = [key for key in raw if (key[2], key[3]) == family_key]
        adjusted |= dict(zip(family, holm([raw[k] for k in family]), strict=True))
    return {
        key: TableCell(
            n_queries=group[0].n_queries,
            s10=float(np.mean([r.s10 for r in group])),
            s10_low=min(r.s10_low for r in group),
            s10_high=max(r.s10_high for r in group),
            p_holm=adjusted.get(key),
        )
        for key, group in groups.items()
    }


def run_languages(
    corpus: DatedCorpus,
    specs: Sequence[str],
    build: Callable[[DatedCorpus, list[str]], ScoreFn],
    *,
    system: str,
    model_id: str,
    results: Path | None = None,
    margin_days: int = 0,
    rerank: Callable[[DatedCorpus, list[str]], Rescore] | None = None,
    texts: tuple[Mapping[str, str], Mapping[str, str]] | None = None,
    query_hits: Path | None = None,
) -> dict[str, Any]:
    """Run one system on the query set of each language spec.

    Args:
        corpus: Full dated corpus.
        specs: Languages; ``eng:3000`` samples 3000 of the posts with a gold fact-check,
            and ``pol+eng`` scores the ``pol`` query set against Polish and English
            fact-checks, where English gold counts too (the cross-lingual causal pool;
            its random and size-matched rows are drawn from the same wider pool).
        build: Language slice and query ids to the score function of the system.
        system: System name of the result rows.
        model_id: Model identifier of the result rows.
        results: CSV that the rows are appended to after each spec; none if omitted.
        margin_days: Margin of the causal pool, see :func:`evaluate_scores`.
        rerank: Language slice and query ids to the reranker of the system, if any.
        texts: Post and fact-check texts; given, each spec also reports the effects
            of :func:`query_covariates` on the per-query loss.
        query_hits: CSV that each spec's per-query hits are appended to, for the
            failure sample (:func:`append_query_hits`); none if omitted.

    Returns:
        A JSON-ready report: sizes, times, summaries and gap decompositions (one per
        seed) per spec, peak memory and, when both were run, the Polish-English
        difference in differences.
    """
    environment = collect_reproducibility_report()
    commit = environment.git_commit_hash + ("-dirty" if environment.git_dirty else "")
    out: dict[str, Any] = {"model": model_id, "hardware": environment.platform}
    by_lang: dict[str, tuple[list[dict[str, Any]], np.ndarray]] = {}
    for spec in specs:
        lang, _, size = spec.partition(":")
        languages = lang.split("+")
        sub = corpus.language_slice(languages[0], languages)
        # The query set stays monolingual, so a wider pool is a paired comparison.
        queries = sorted({p.post_id for p in corpus.language_slice(languages[0]).pairs})
        if size:
            pick = np.random.default_rng(0).choice(
                len(queries), int(size), replace=False
            )
            queries = [queries[i] for i in sorted(pick)]
        start = time.perf_counter()
        score_fn = build(sub, queries)
        rescore = rerank(sub, queries) if rerank else None
        build_seconds = time.perf_counter() - start
        run = run_system(sub, score_fn, queries, SEEDS, margin_days, rescore)
        clusters = gold_clusters(sub, queries)
        summaries = {
            seed: summarise(rows, clusters=clusters) for seed, rows in run.rows.items()
        }
        by_lang[lang] = (run.rows[SEEDS[0]], clusters)
        out[spec] = {
            "queries": len(queries),
            "pool": len(sub.fact_checks),
            "build_seconds": round(build_seconds, 1),
            "score_seconds": round(run.seconds, 1),
            "runs": list(summaries.values()),
            "gaps": [
                gap_decomposition(rows, clusters=clusters) for rows in run.rows.values()
            ],
        }
        if texts:
            rows = run.rows[SEEDS[0]]  # random and causal hits do not depend on seed
            covariates = query_covariates(sub, queries, *texts)
            covariates["log_pool"] = np.log1p([r["pool_size"] for r in rows])
            loss = [float(r["random"] > 0) - float(r["causal"] > 0) for r in rows]
            out[spec]["covariate_effects"] = covariate_effects(
                loss, covariates, clusters=clusters
            )
        out["peak_rss_mb"] = round(run.peak_rss_mb, 1)
        if query_hits:
            append_query_hits(
                run.rows[SEEDS[0]], query_hits, system=system, query_set=spec
            )
        if results:
            for seed, summary in summaries.items():
                append_results(
                    result_rows(
                        summary,
                        system=system,
                        model_id=model_id,
                        language=lang,
                        query_set=spec,
                        seed=seed,
                        git_commit=commit,
                        margin_days=margin_days,
                    ),
                    results,
                )
    if {"pol", "eng"} <= by_lang.keys():
        pol, eng = by_lang["pol"], by_lang["eng"]
        out["did_pol_vs_eng"] = did_interval(
            pol[0], eng[0], clusters_a=pol[1], clusters_b=eng[1]
        )
    return out
