"""Tests for the dated-corpus adapter."""

from datetime import datetime

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    FactCheck,
    earliest_time,
)
from temporal_fact_checked_retrieval_eval.dataset.synthetic import make_synthetic_corpus
from temporal_fact_checked_retrieval_eval.protocols import build_causal_pool


def test_language_slice_keeps_one_language_and_its_pairs() -> None:
    corpus = make_synthetic_corpus(seed=1)
    sliced = corpus.language_slice("pl")

    assert sliced.posts
    assert {p.language for p in sliced.posts.values()} == {"pl"}
    assert {f.language for f in sliced.fact_checks.values()} == {"pl"}
    expected = tuple(
        p
        for p in corpus.pairs
        if corpus.posts[p.post_id].language == "pl"
        and corpus.fact_checks[p.fact_check_id].language == "pl"
    )
    assert sliced.pairs == expected


def test_cross_lingual_slice_pools_earlier_fact_checks_of_both_languages() -> None:
    corpus = make_synthetic_corpus(seed=1)
    sliced = corpus.language_slice("pl", fact_check_languages={"pl", "en"})

    assert {p.language for p in sliced.posts.values()} == {"pl"}
    assert {f.language for f in sliced.fact_checks.values()} == {"pl", "en"}
    english_in_pools = False
    for post in sliced.posts.values():
        post_time = earliest_time(post.instances)
        earlier = {
            f.id
            for f in corpus.fact_checks.values()
            if f.language in {"pl", "en"}
            and post_time is not None
            and (t := earliest_time(f.instances)) is not None
            and t < post_time
        }
        pool = set(build_causal_pool(sliced, post))
        assert pool == earlier
        english_in_pools |= any(corpus.fact_checks[f].language == "en" for f in pool)
    assert english_in_pools


def test_page_times_replace_dates_and_a_bare_date_moves_to_the_end_of_its_day() -> None:
    day = datetime(2021, 1, 20)
    dates = {"read": day, "bare": day, "timed": day.replace(hour=9)}
    corpus = DatedCorpus(
        posts={},
        fact_checks={k: FactCheck(k, (d,)) for k, d in dates.items()},
        pairs=(),
    )
    page = datetime(2021, 2, 2, 16, 26)
    out = corpus.with_page_times({"read": page}).fact_checks
    assert {k: f.instances for k, f in out.items()} == {
        "read": (page,),
        "bare": (datetime(2021, 1, 20, 23, 59, 59),),
        "timed": (day.replace(hour=9),),
    }
