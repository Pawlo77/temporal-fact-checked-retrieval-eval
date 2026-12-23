"""Descriptive statistics of a dated corpus: class balance, order, answerability."""

import math
import random
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import datetime, time, timedelta
from itertools import combinations
from statistics import median
from typing import Any

import numpy as np

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    GoldPair,
    earliest_time,
)
from temporal_fact_checked_retrieval_eval.poc import (
    holm,
    jaccard,
    paired_permutation_p,
    tokenize,
)

_URL = re.compile(r"(?:https?://|www\.)\S+")
"""URLs differ between reposts of one text, so they are dropped before hashing."""


def normalise_text(text: str) -> str:
    """Fold width and case, drop URLs and collapse whitespace, for duplicate checks."""
    text = _URL.sub(" ", unicodedata.normalize("NFKC", text).casefold())
    return " ".join(text.split())


def token_lengths(texts: Sequence[str]) -> list[int]:
    """Word-token count of each normalised text."""
    return [len(tokenize(normalise_text(t))) for t in texts]


def text_stats(texts: Sequence[str]) -> dict[str, float]:
    """Count, token length (median, p90) and duplicates of normalised ``texts``.

    Returns:
        ``duplicate_groups``: normalised texts that occur more than once;
        ``duplicated_texts``: texts in those groups.
    """
    normalised = [normalise_text(t) for t in texts]
    lengths = token_lengths(texts)
    repeats = [n for n in Counter(normalised).values() if n > 1]
    return {
        "count": len(texts),
        "tokens_median": float(np.median(lengths)),
        "tokens_p90": float(np.percentile(lengths, 90)),
        "duplicate_groups": len(repeats),
        "duplicated_texts": sum(repeats),
    }


def cross_overlap(a: Sequence[str], b: Sequence[str]) -> float:
    """Share of ``a`` whose normalised text also occurs in ``b``; 0 for empty ``a``."""
    seen = {normalise_text(t) for t in b}
    return sum(normalise_text(t) in seen for t in a) / len(a) if a else 0.0


def claim_overlaps(
    corpus: DatedCorpus, post_texts: Mapping[str, str], claims: Mapping[str, str]
) -> list[float]:
    """Word overlap (Jaccard) of the post and the gold claim of every pair."""
    return [
        jaccard(
            normalise_text(post_texts.get(p.post_id, "")),
            normalise_text(claims.get(p.fact_check_id, "")),
        )
        for p in corpus.pairs
    ]


def gold_gap_days(corpus: DatedCorpus) -> list[float]:
    """Days from the post to the fact-check per dated gold pair, negative if earlier."""
    times = (
        (
            earliest_time(corpus.posts[p.post_id].instances),
            earliest_time(corpus.fact_checks[p.fact_check_id].instances),
        )
        for p in corpus.pairs
    )
    return [(fc - post) / timedelta(days=1) for post, fc in times if post and fc]


def causal_pool_sizes(corpus: DatedCorpus, post_ids: Sequence[str]) -> np.ndarray:
    """Number of fact-checks dated before each post; the posts must be dated."""
    checked = [earliest_time(f.instances) for f in corpus.fact_checks.values()]
    posted = [earliest_time(corpus.posts[k].instances) for k in post_ids]
    return np.searchsorted(
        np.sort(np.array([t for t in checked if t], dtype="datetime64[us]")),
        np.array(posted, dtype="datetime64[us]"),
    )


def text_summary(
    corpus: DatedCorpus,
    post_texts: Mapping[str, str],
    fc_texts: Mapping[str, str],
    claims: Mapping[str, str],
) -> dict[str, object]:
    """Text statistics of posts and fact-checks, and the counts of copied pairs.

    ``near_copy_pairs`` holds, per threshold, the pairs whose post and claim are not
    identical but share more than that part of their words (Jaccard overlap).

    Args:
        corpus: Corpus or slice whose items are summarised; missing texts count
            as empty.
        post_texts: Post id to text.
        fc_texts: Fact-check id to the text that is retrieved (claim and title).
        claims: Fact-check id to the claim alone; a post never repeats claim and
            title together, so identical pairs are judged on the claim.
    """
    identical = [
        bool(post := normalise_text(post_texts.get(p.post_id, "")))
        and post == normalise_text(claims.get(p.fact_check_id, ""))
        for p in corpus.pairs
    ]
    overlaps = claim_overlaps(corpus, post_texts, claims)
    return {
        "post_text": text_stats([post_texts.get(k, "") for k in corpus.posts]),
        "fact_check_text": text_stats([
            fc_texts.get(k, "") for k in corpus.fact_checks
        ]),
        "identical_pairs": sum(identical),
        "near_copy_pairs": {
            str(limit): sum(
                o > limit and not same
                for o, same in zip(overlaps, identical, strict=True)
            )
            for limit in (0.3, 0.5, 0.7)
        },
    }


def corpus_summary(
    corpus: DatedCorpus,
    *,
    language: str | None = None,
    margins_days: tuple[int, ...] = (0, 1, 7),
) -> dict[str, float]:
    """Summarise ``corpus``, optionally as the monolingual slice of ``language``.

    Args:
        corpus: The dated corpus.
        language: Keep only posts and fact-checks of this language and the pairs
            between them; None keeps everything.
        margins_days: A pair is answerable at margin m when the fact-check is
            earlier than the post by more than m days.

    Returns:
        Counts, gold links per post, share of fact-checks with a linked post,
        pair order (post first, same day), and answerable pairs and posts per
        margin (``_m<days>`` keys). Posts with no pair are excluded from the
        answerable post share.
    """
    sub = corpus if language is None else corpus.language_slice(language)
    posts, fcs, pairs = sub.posts, sub.fact_checks, sub.pairs
    per_post = Counter(p.post_id for p in pairs)
    timed: list[tuple[str, datetime, datetime]] = []
    for p in pairs:
        pt = earliest_time(posts[p.post_id].instances)
        ft = earliest_time(fcs[p.fact_check_id].instances)
        if pt is not None and ft is not None:
            timed.append((p.post_id, pt, ft))
    out: dict[str, float] = {
        "posts": len(posts),
        "fact_checks": len(fcs),
        "pairs": len(pairs),
        "dated_fact_checks": sum(bool(f.instances) for f in fcs.values()),
        "multi_instance_posts": sum(len(p.instances) > 1 for p in posts.values()),
        "multi_instance_fact_checks": sum(len(f.instances) > 1 for f in fcs.values()),
        "gold_per_post_mean": sum(per_post.values()) / len(per_post)
        if per_post
        else 0.0,
        "gold_per_post_median": median(per_post.values()) if per_post else 0.0,
        "posts_gold_1": sum(n == 1 for n in per_post.values()),
        "posts_gold_2": sum(n == 2 for n in per_post.values()),
        "posts_gold_3plus": sum(n >= 3 for n in per_post.values()),
        "fc_linked_share": (
            len({p.fact_check_id for p in pairs}) / len(fcs) if fcs else 0.0
        ),
        "post_first_pairs": sum(pt < ft for _, pt, ft in timed),
        "same_day_pairs": sum(pt.date() == ft.date() for _, pt, ft in timed),
    }
    for days in margins_days:
        hits = {i for i, pt, ft in timed if ft < pt - timedelta(days=days)}
        out[f"answerable_pairs_m{days}"] = sum(
            ft < pt - timedelta(days=days) for _, pt, ft in timed
        )
        out[f"answerable_posts_m{days}"] = len(hits)
        out[f"answerable_post_share_m{days}"] = (
            len(hits) / len(per_post) if per_post else 0.0
        )
    return out


def sample_pairs(corpus: DatedCorpus, n: int, *, seed: int) -> list[GoldPair]:
    """Up to ``n`` gold pairs drawn without replacement; the seed alone fixes them.

    Pairs are sorted by post and fact-check id first, so the sample does not depend
    on the order the loader read them in.
    """
    pairs = sorted(set(corpus.pairs), key=lambda p: (p.post_id, p.fact_check_id))
    rng = random.Random(seed)  # nosec B311 - seeded for a manual audit, not security
    return rng.sample(pairs, min(n, len(pairs)))


def same_day_pairs(corpus: DatedCorpus) -> list[GoldPair]:
    """Gold pairs behind the posts whose only earlier gold is a same-day date.

    A fact-check stamped 00:00 has a date but no time, so it counts as earlier than any
    post of its day. Posts with another earlier gold fact-check are left out.
    """
    earlier: dict[str, list[tuple[GoldPair, bool]]] = {}
    for pair in corpus.pairs:
        posted = earliest_time(corpus.posts[pair.post_id].instances)
        checked = earliest_time(corpus.fact_checks[pair.fact_check_id].instances)
        if posted and checked and checked < posted:
            date_only = checked == datetime.combine(posted.date(), time())
            earlier.setdefault(pair.post_id, []).append((pair, date_only))
    return [
        pair
        for found in earlier.values()
        if all(date_only for _, date_only in found)
        for pair, _ in found
    ]


def earlier_top(
    corpus: DatedCorpus, post_id: str, scores: np.ndarray, k: int
) -> list[str]:
    """Ids of the ``k`` best-scored fact-checks dated strictly before the post."""
    posted = earliest_time(corpus.posts[post_id].instances)
    ids = list(corpus.fact_checks)
    top: list[str] = []
    for i in np.argsort(-scores, kind="stable"):
        checked = earliest_time(corpus.fact_checks[ids[i]].instances)
        if len(top) == k or scores[i] <= 0:
            break
        if posted and checked and checked < posted:
            top.append(ids[i])
    return top


def sample_failures(
    hits: Sequence[Mapping[str, str]], language: str, n: int, *, seed: int
) -> list[tuple[str, str]]:
    """Up to ``n`` answerable queries of ``language`` with a random hit, causal miss.

    Draws round-robin over the systems (not system families), so each gets an even
    share, and takes a post at most once; repeated hits rows count once. ``hits``
    are rows of the per-query hits file; the language is the query set before any
    ``:`` size, so ``pol+eng`` is not ``pol``.

    Returns:
        ``(system, post_id)`` pairs in draw order.
    """
    failing = sorted({
        (h["system"], h["post_id"])
        for h in hits
        if h["query_set"].partition(":")[0] == language
        and h["answerable"] == "1"
        and h["random"] == "1"
        and h["causal"] == "0"
    })
    rng = random.Random(seed)  # nosec B311 - seeded for a manual annotation sample
    systems = sorted({system for system, _ in failing})
    queues = {}
    for system in systems:
        posts = [post for s, post in failing if s == system]
        queues[system] = rng.sample(posts, len(posts))
    picked: list[tuple[str, str]] = []
    seen: set[str] = set()
    while len(picked) < n and any(queues.values()):
        for system in systems:
            queue = queues[system]
            while queue and queue[-1] in seen:
                queue.pop()
            if queue and len(picked) < n:
                post = queue.pop()
                seen.add(post)
                picked.append((system, post))
    return picked


def cohen_kappa(a: Sequence[str], b: Sequence[str]) -> float:
    """Cohen's kappa of two annotators' codes; NaN when chance agreement is 1."""
    if len(a) != len(b) or not a:
        msg = "kappa needs two equally long, non-empty code lists"
        raise ValueError(msg)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / len(a)
    count_a, count_b = Counter(a), Counter(b)
    chance = sum(count_a[c] * count_b[c] for c in count_a) / len(a) ** 2
    return (observed - chance) / (1 - chance) if chance < 1 else math.nan


def kendall_tau(a: np.ndarray, b: np.ndarray) -> float:
    """Kendall's tau-b of two score lists; NaN when all scores of one list tie."""
    i, j = np.triu_indices(len(a), 1)
    x, y = np.sign(a[i] - a[j]), np.sign(b[i] - b[j])
    untied = np.count_nonzero(x) * np.count_nonzero(y)
    return float((x * y).sum() / math.sqrt(untied)) if untied else math.nan


def ranking_change(
    hits: Mapping[str, np.ndarray],
    clusters: np.ndarray,
    *,
    resamples: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Compare the system ranking by S@10 under the random and the causal pool.

    Args:
        hits: System to its 0/1 hits, one row per query and the columns random and
            causal; all systems share the queries and their order.
        clusters: Dense cluster label of each query (``gold_clusters``).
        resamples: Cluster-bootstrap resamples, shared by all systems.
        seed: Seed of the bootstrap and the permutation tests.

    Returns:
        ``tau`` (tau-b) with its 95% interval ``ci`` over the resamples where it is
        defined, and ``pairs``: per system pair the S@10 difference and the
        Holm-adjusted p-value under each pool, ``reversed`` when the differences have
        opposite signs, and ``significant`` when both then have p < 0.05. The Holm
        family is every pair under both pools.
    """
    size = int(clusters.max()) + 1
    # System x pool x cluster; all systems share the queries, so sums rank as means.
    sums = np.array([
        [np.bincount(clusters, column, size) for column in matrix.T]
        for matrix in hits.values()
    ])
    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(resamples):
        drawn = sums @ np.bincount(rng.integers(0, size, size), minlength=size)
        boot.append(kendall_tau(drawn[:, 0], drawn[:, 1]))
    defined = [tau for tau in boot if not math.isnan(tau)]
    total = sums.sum(axis=2)
    names = list(hits)
    pairs = list(combinations(range(len(names)), 2))
    adjusted = holm([
        paired_permutation_p(sums[a, pool], sums[b, pool], seed=seed)
        for a, b in pairs
        for pool in (0, 1)
    ])
    rows = []
    for n, (a, b) in enumerate(pairs):
        random_diff, causal_diff = (total[a] - total[b]) / len(clusters)
        p_random, p_causal = adjusted[2 * n : 2 * n + 2]
        is_reversed = bool(random_diff * causal_diff < 0)
        rows.append({
            "systems": (names[a], names[b]),
            "random_diff": float(random_diff),
            "causal_diff": float(causal_diff),
            "p_random": p_random,
            "p_causal": p_causal,
            "reversed": is_reversed,
            "significant": is_reversed and max(p_random, p_causal) < 0.05,
        })
    return {
        "tau": kendall_tau(total[:, 0], total[:, 1]),
        "ci": [float(x) for x in np.percentile(defined, [2.5, 97.5])]
        if defined
        else [math.nan, math.nan],
        "pairs": rows,
    }
