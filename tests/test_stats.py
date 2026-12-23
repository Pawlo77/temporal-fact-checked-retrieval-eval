"""Tests for corpus summary statistics."""

import csv
import math
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    FactCheck,
    GoldPair,
    Post,
)
from temporal_fact_checked_retrieval_eval.dataset.synthetic import make_synthetic_corpus
from temporal_fact_checked_retrieval_eval.poc import append_query_hits
from temporal_fact_checked_retrieval_eval.protocols import build_causal_pool
from temporal_fact_checked_retrieval_eval.stats import (
    causal_pool_sizes,
    claim_overlaps,
    cohen_kappa,
    corpus_summary,
    cross_overlap,
    earlier_top,
    gold_gap_days,
    kendall_tau,
    normalise_text,
    ranking_change,
    same_day_pairs,
    sample_failures,
    sample_pairs,
    text_stats,
    text_summary,
    token_lengths,
)


def _corpus() -> DatedCorpus:
    posts = {
        "p1": Post("p1", (datetime(2024, 3, 1, 12),), "pl"),
        "p2": Post("p2", (datetime(2024, 3, 1, 8), datetime(2024, 4, 1)), "pl"),
        "p3": Post("p3", (datetime(2024, 1, 1),), "en"),
    }
    fact_checks = {
        "f1": FactCheck("f1", (datetime(2024, 2, 1),), "pl"),
        "f2": FactCheck("f2", (datetime(2024, 3, 1, 9),), "pl"),
        "f3": FactCheck("f3", (), "pl"),
        "f4": FactCheck("f4", (datetime(2024, 5, 1),), "en"),
    }
    pairs = (
        GoldPair("p1", "f1"),  # fc 29 days before the post
        GoldPair("p1", "f2"),  # fc 3 h before, same day
        GoldPair("p2", "f2"),  # post 1 h before the fc, same day
        GoldPair("p3", "f4"),  # fc after the post
    )
    return DatedCorpus(posts=posts, fact_checks=fact_checks, pairs=pairs)


def test_counts_and_balance() -> None:
    s = corpus_summary(_corpus())
    assert (s["posts"], s["fact_checks"], s["pairs"]) == (3, 4, 4)
    assert s["dated_fact_checks"] == 3
    assert s["multi_instance_posts"] == 1
    assert s["gold_per_post_mean"] == 4 / 3
    assert s["gold_per_post_median"] == 1
    assert (s["posts_gold_1"], s["posts_gold_2"], s["posts_gold_3plus"]) == (2, 1, 0)
    assert s["fc_linked_share"] == 3 / 4


def test_order_ties_and_answerable() -> None:
    s = corpus_summary(_corpus())
    assert s["post_first_pairs"] == 2
    assert s["same_day_pairs"] == 2
    assert s["answerable_pairs_m0"] == 2
    assert s["answerable_pairs_m1"] == 1
    assert s["answerable_pairs_m7"] == 1
    assert s["answerable_posts_m0"] == 1
    assert s["answerable_post_share_m0"] == 1 / 3


def test_language_slice_is_monolingual() -> None:
    s = corpus_summary(_corpus(), language="pl")
    assert (s["posts"], s["fact_checks"], s["pairs"]) == (2, 3, 3)
    assert s["answerable_posts_m0"] == 1


def test_empty_corpus() -> None:
    empty = DatedCorpus(posts={}, fact_checks={}, pairs=())
    s = corpus_summary(empty)
    assert s["pairs"] == 0
    assert s["gold_per_post_mean"] == 0.0
    assert s["answerable_post_share_m0"] == 0.0


def test_normalise_text_folds_case_width_urls_and_spaces() -> None:
    full_width_who = "\uff57\uff48\uff4f"
    raw = f"  Szczepionki  ZABIJAJĄ!\nhttps://t.co/AbC123 {full_width_who}  "
    assert normalise_text(raw) == "szczepionki zabijają! who"


def test_normalise_text_makes_reposts_equal() -> None:
    a = "Fake news www.example.com/x  about 5G"
    b = "fake NEWS about 5g http://other.org"
    assert normalise_text(a) == normalise_text(b)


def test_text_stats_counts_lengths_and_duplicate_groups() -> None:
    texts = ["a b c", "A  b c http://x.io", "d e", "f", "d e"]
    assert text_stats(texts) == {
        "count": 5,
        "tokens_median": 2.0,
        "tokens_p90": 3.0,
        "duplicate_groups": 2,
        "duplicated_texts": 4,
    }


def test_cross_overlap_is_share_of_a_found_in_b_after_normalising() -> None:
    a = ["x y", "z", "Q"]
    b = ["X  y http://t.co/1", "w"]
    assert cross_overlap(a, b) == 1 / 3
    assert cross_overlap([], b) == 0.0


def test_text_summary_compares_posts_with_the_claim_alone() -> None:
    corpus = DatedCorpus(
        posts={k: Post(k, ()) for k in ("p1", "p2", "p3")},
        fact_checks={k: FactCheck(k, ()) for k in ("f1", "f2")},
        pairs=(GoldPair("p1", "f1"), GoldPair("p2", "f1"), GoldPair("p3", "f2")),
    )
    out = text_summary(
        corpus,
        {"p1": "Same TEXT", "p2": "other", "p3": ""},
        {"f1": "same text and a title", "f2": "a title"},
        {"f1": "same text", "f2": ""},
    )
    assert out["post_text"]["count"] == 3
    assert out["fact_check_text"]["count"] == 2
    # p3 and f2 are both empty: missing text is not a copy
    assert out["identical_pairs"] == 1
    # merged into corpus_summary output, so its count keys must survive
    assert not out.keys() & corpus_summary(corpus).keys()


def test_token_lengths_count_words_of_the_normalised_text() -> None:
    assert token_lengths(["A b  C", "https://t.co/x", "one https://t.co/x two"]) == [
        3,
        0,
        2,
    ]


def test_sample_pairs_is_fixed_by_the_seed_whatever_the_pair_order() -> None:
    corpus = make_synthetic_corpus()
    shuffled = replace(corpus, pairs=corpus.pairs[::-1])
    sample = sample_pairs(corpus, 20, seed=0)
    assert sample == sample_pairs(shuffled, 20, seed=0)
    assert len(set(sample)) == 20
    assert sample != sample_pairs(corpus, 20, seed=1)
    assert len(sample_pairs(corpus, 10_000, seed=0)) == len(corpus.pairs)


def test_sample_failures_spreads_over_systems_and_takes_each_post_once(
    tmp_path: Path,
) -> None:
    def rows(*hits: tuple[str, float, float]) -> list[dict[str, Any]]:
        return [
            {"post_id": p, "answerable": p != "u"}
            | {"random": r, "size_matched": r / 2, "causal": c}
            for p, r, c in hits
        ]

    path = tmp_path / "hits.csv"
    failing = [("a", 1.0, 0.0), ("b", 1.0, 0.0), ("c", 1.0, 0.0), ("u", 1.0, 0.0)]
    append_query_hits(rows(*failing), path, system="bm25", query_set="pol")
    append_query_hits(
        rows(("a", 1.0, 0.0), ("d", 1.0, 0.0), ("e", 1.0, 1.0)),
        path,
        system="e5",
        query_set="pol",
    )
    append_query_hits(rows(("x", 1.0, 0.0)), path, system="e5", query_set="pol+eng")
    with path.open(newline="", encoding="utf-8") as handle:
        hits = list(csv.DictReader(handle))
    assert [hits[6][k] for k in ("random", "size_matched", "causal")] == ["1", "1", "1"]
    picked = sample_failures(hits, "pol", 2, seed=0)
    assert [system for system, _ in picked] == ["bm25", "e5"]
    assert picked == sample_failures(hits, "pol", 2, seed=0)
    every = [post for _, post in sample_failures(hits, "pol", 10, seed=0)]
    assert sorted(every) == ["a", "b", "c", "d"]  # "a" once; "u" is unanswerable


def test_cohen_kappa_matches_a_hand_computed_answer() -> None:
    assert cohen_kappa(["x", "x", "y", "y"], ["x", "y", "y", "y"]) == pytest.approx(0.5)
    assert math.isnan(cohen_kappa(["x", "x"], ["x", "x"]))


def test_kendall_tau_matches_hand_computed_answers() -> None:
    ranks = np.array([1.0, 2.0, 3.0, 4.0])
    assert kendall_tau(ranks, np.array([1.0, 2.0, 4.0, 3.0])) == pytest.approx(4 / 6)
    assert kendall_tau(ranks, np.array([1.0, 2.0, 3.0, 3.0])) == pytest.approx(
        5 / math.sqrt(30)
    )
    assert math.isnan(kendall_tau(ranks, np.ones(4)))


@pytest.mark.parametrize(("block", "significant"), [(1, True), (50, False)])
def test_ranking_change_needs_enough_clusters_to_call_a_reversal_significant(
    block: int, significant: bool
) -> None:
    first = np.arange(100) < 50
    hits = {
        "a": np.column_stack([np.ones(100), np.zeros(100)]),
        "b": np.column_stack([first, first]).astype(float),
    }
    out = ranking_change(hits, np.arange(100) // block, resamples=50)
    (pair,) = out["pairs"]
    assert out["tau"] == -1.0
    # With two clusters, resamples that tie the systems have no tau and are dropped.
    assert out["ci"] == [-1.0, -1.0]
    assert (pair["random_diff"], pair["causal_diff"]) == (0.5, -0.5)
    assert pair["reversed"]
    assert pair["significant"] is significant


def test_same_day_pairs_keeps_posts_that_rest_on_a_date_without_a_time() -> None:
    posted = datetime(2024, 3, 1, 12)
    checked = {
        "midnight": datetime(2024, 3, 1),
        "timed": datetime(2024, 3, 1, 9),
        "day_before": datetime(2024, 2, 29),
        "later": datetime(2024, 3, 2),
    }
    gold = {
        "unsure": ("midnight", "later"),
        "sure": ("midnight", "day_before"),
        "timed": ("timed",),
        "unanswerable": ("later",),
    }
    corpus = DatedCorpus(
        posts={p: Post(p, (posted,), "pl") for p in gold},
        fact_checks={f: FactCheck(f, (t,), "pl") for f, t in checked.items()},
        pairs=tuple(GoldPair(p, f) for p, ids in gold.items() for f in ids),
    )
    assert same_day_pairs(corpus) == [GoldPair("unsure", "midnight")]


def test_earlier_top_skips_later_undated_and_unmatched_fact_checks() -> None:
    corpus = _corpus()  # p1 is posted on 1 March 12:00; f3 is undated, f4 later
    scores = {"f1": 1.0, "f2": 2.0, "f3": 3.0, "f4": 4.0}
    ranked = np.array([scores[f] for f in corpus.fact_checks])
    assert earlier_top(corpus, "p1", ranked, 5) == ["f2", "f1"]
    assert earlier_top(corpus, "p1", ranked, 1) == ["f2"]
    assert earlier_top(corpus, "p1", ranked * 0, 5) == []


def test_gold_gap_is_positive_when_the_fact_check_is_later() -> None:
    gaps = gold_gap_days(_corpus())
    assert gaps == pytest.approx([-29.5, -3 / 24, 1 / 24, 121.0])


def test_causal_pool_sizes_match_the_pools_themselves() -> None:
    for corpus in (_corpus(), make_synthetic_corpus()):
        ids = [k for k, p in corpus.posts.items() if p.instances]
        sizes = [len(build_causal_pool(corpus, corpus.posts[k])) for k in ids]
        assert causal_pool_sizes(corpus, ids).tolist() == sizes


def test_near_copies_are_counted_apart_from_identical_texts() -> None:
    posts = {"p1": "The moon is made of cheese!", "p2": "a b c", "p3": "x y"}
    claims = {"f1": "the moon is made of cheese!", "f2": "a b c d", "f4": "z"}
    corpus = _corpus()
    assert claim_overlaps(corpus, posts, claims) == pytest.approx([1.0, 0, 3 / 4, 0])
    summary = text_summary(corpus, posts, claims, claims)
    assert summary["identical_pairs"] == 1
    assert summary["near_copy_pairs"] == {"0.3": 1, "0.5": 1, "0.7": 1}
