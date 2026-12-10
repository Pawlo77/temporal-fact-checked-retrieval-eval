"""Tests for corpus summary statistics."""

from dataclasses import replace
from datetime import datetime

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    FactCheck,
    GoldPair,
    Post,
)
from temporal_fact_checked_retrieval_eval.dataset.synthetic import make_synthetic_corpus
from temporal_fact_checked_retrieval_eval.stats import (
    corpus_summary,
    cross_overlap,
    normalise_text,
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
