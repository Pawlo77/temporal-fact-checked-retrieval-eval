"""Tests for the dated-corpus adapter."""

from temporal_fact_checked_retrieval_eval.dataset.synthetic import make_synthetic_corpus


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
