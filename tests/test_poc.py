"""Tests for the BM25 proof of concept."""

import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import bm25s  # type: ignore[import-untyped]
import numpy as np
import pytest

from temporal_fact_checked_retrieval_eval.dataset import (
    DatedCorpus,
    FactCheck,
    GoldPair,
    Post,
)
from temporal_fact_checked_retrieval_eval.poc import (
    ResultRow,
    append_results,
    bm25_score_fn,
    causal_bm25_score_fn,
    covariate_effects,
    did_interval,
    evaluate_scores,
    gap_decomposition,
    gold_clusters,
    holm,
    paired_permutation_p,
    query_covariates,
    read_results,
    result_rows,
    results_table,
    run_languages,
    run_system,
    summarise,
    tokenize,
)


def _setup() -> tuple[DatedCorpus, dict[str, str], dict[str, str]]:
    fc_texts = {
        "f_early": "vaccine microchip claim debunked",
        "f_late": "election fraud claim debunked",
        "f_noise1": "moon landing hoax",
        "f_noise2": "flat earth theory",
        "f_noise3": "water fluoride plot",
    }
    fact_checks = {
        "f_early": FactCheck("f_early", (datetime(2024, 1, 1),)),
        "f_late": FactCheck("f_late", (datetime(2024, 6, 1),)),
        "f_noise1": FactCheck("f_noise1", (datetime(2023, 1, 1),)),
        "f_noise2": FactCheck("f_noise2", (datetime(2023, 2, 1),)),
        "f_noise3": FactCheck("f_noise3", ()),
    }
    posts = {
        "p_ok": Post("p_ok", (datetime(2024, 3, 1),)),
        "p_late": Post("p_late", (datetime(2024, 3, 1),)),
    }
    post_texts = {
        "p_ok": "vaccine microchip claim",
        "p_late": "election fraud claim",
    }
    pairs = (GoldPair("p_ok", "f_early"), GoldPair("p_late", "f_late"))
    return DatedCorpus(posts, fact_checks, pairs), fc_texts, post_texts


def _evaluate(post_ids: list[str], seed: int = 0) -> list[dict[str, Any]]:
    corpus, fc_texts, post_texts = _setup()
    score_fn = bm25_score_fn(corpus, fc_texts, post_texts)
    return evaluate_scores(corpus, score_fn, post_ids, seed=seed)


def test_causal_bm25_takes_statistics_from_the_causal_pool_alone() -> None:
    corpus, fc_texts, post_texts = _setup()
    early = Post("p_first", (datetime(2022, 1, 1),))  # predates every fact-check
    corpus = replace(corpus, posts=corpus.posts | {"p_first": early})
    queries = post_texts | {
        "p_ok": "vaccine vaccine microchip unseen",
        "p_first": "moon",
    }
    pool = ["f_early", "f_noise1", "f_noise2"]  # dated before p_ok
    alone = bm25s.BM25()
    alone.index([tokenize(fc_texts[f]) for f in pool], show_progress=False)
    expected = alone.get_scores(tokenize(queries["p_ok"]))
    at = [list(corpus.fact_checks).index(f) for f in pool]
    for texts in (fc_texts, fc_texts | {"f_late": "vaccine vaccine microchip"}):
        score = causal_bm25_score_fn(corpus, texts, queries)
        np.testing.assert_allclose(score("p_ok")[at], expected, rtol=1e-5)
        assert not score("p_first").any()


def test_tokenize_lowercases_words() -> None:
    assert tokenize("Hello, WORLD-wide 2024!") == ["hello", "world", "wide", "2024"]


def test_causal_pool_hides_later_gold_but_random_finds_it() -> None:
    rows = {r["post_id"]: r for r in _evaluate(["p_ok", "p_late"])}
    assert rows["p_ok"]["answerable"] is True
    assert rows["p_ok"]["causal"] == 1.0
    assert rows["p_late"]["answerable"] is False
    assert rows["p_late"]["random"] == 1.0
    assert rows["p_late"]["causal"] == 0.0


def test_size_matched_keeps_answerable_gold_and_pool_size() -> None:
    rows = _evaluate(["p_ok"], seed=3)
    assert rows[0]["size_matched"] == 1.0
    assert rows[0]["pool_size"] == 3  # f_early, f_noise1, f_noise2 are before the post


def test_summarise_means_and_interval() -> None:
    rows = _evaluate(["p_ok", "p_late"])
    out = summarise(rows, resamples=200)
    assert out["causal"]["all"]["s10"] == 0.5
    assert out["causal"]["answerable"]["s10"] == 1.0
    assert out["random"]["all"]["s10"] == 1.0
    low, high = out["causal"]["all"]["s10_ci"]
    assert low <= 0.5 <= high
    assert out["n"] == 2
    assert out["n_answerable"] == 1


def test_summarise_rejects_empty() -> None:
    with pytest.raises(ValueError, match="no queries"):
        summarise([])


def test_permutation_p_detects_a_shift_and_accepts_equal_scores() -> None:
    zeros = [0.0] * 200
    ones = [1.0] * 200
    assert paired_permutation_p(ones, zeros, resamples=999) < 0.01
    assert paired_permutation_p(ones, ones, resamples=999) == 1.0


def test_summarise_reports_paired_tests() -> None:
    rows = [
        {"answerable": True, "random": 1.0, "size_matched": 1.0, "causal": 0.0}
        for _ in range(60)
    ]
    out = summarise(rows, resamples=100, permutations=499)
    assert out["tests"]["all"]["random_vs_causal"] < 0.05
    assert out["tests"]["answerable"]["size_matched_vs_causal"] < 0.05


def test_gold_clusters_join_posts_through_shared_fact_checks() -> None:
    corpus = DatedCorpus(
        {},
        {},
        tuple(
            GoldPair(post, fc)
            for post, fc in (
                ("a", "f1"),
                ("b", "f1"),
                ("b", "f2"),
                ("c", "f2"),
                ("d", "f3"),
            )
        ),
    )
    a, b, c, d, e = gold_clusters(corpus, ["a", "b", "c", "d", "e"])
    assert a == b == c
    assert len({a, d, e}) == 3


def test_cluster_bootstrap_is_wider_than_the_post_bootstrap() -> None:
    rows = [
        {
            "answerable": True,
            "random": 1.0,
            "size_matched": 1.0,
            "causal": float(i < 50),
        }
        for i in range(100)
    ]
    clusters = np.arange(100) // 10  # ten clusters of ten identical posts
    post = summarise(rows, resamples=500, permutations=99)
    clustered = summarise(rows, clusters=clusters, resamples=500, permutations=99)
    width = {
        name: np.diff(out["causal"]["all"]["s10_ci"])[0]
        for name, out in (("post", post), ("clustered", clustered))
    }
    assert clustered["causal"]["all"]["s10"] == 0.5
    assert width["clustered"] > 2 * width["post"]


def test_holm_matches_a_hand_computed_answer() -> None:
    assert holm([0.01, 0.04, 0.03, 0.5]) == pytest.approx([0.04, 0.09, 0.09, 0.5])


def test_gap_parts_add_up_to_the_random_to_causal_gap() -> None:
    def row(answerable: bool, *hits: float) -> dict[str, Any]:
        return {"answerable": answerable} | dict(
            zip(("random", "size_matched", "causal"), hits, strict=True)
        )

    rows = [
        row(False, 1.0, 0.0, 0.0),  # lost: no gold predates the post
        row(True, 1.0, 0.0, 0.0),  # lost to the smaller pool
        row(True, 0.5, 0.5, 0.0),  # lost to the earlier fact-checks
        row(True, 1.0, 1.0, 1.0),
    ]
    out = gap_decomposition(rows, resamples=50)
    parts = {name: out[name]["estimate"] for name in out}
    assert parts["gap"] == pytest.approx(sum(parts.values()) - parts["gap"])
    assert parts == {
        "gap": 0.75,
        "answerability": 0.25,
        "pool_size": 0.25,
        "composition": 0.25,
    }


def test_query_covariates_sign_the_lag_and_measure_overlap() -> None:
    corpus, fc_texts, post_texts = _setup()
    pairs = (
        GoldPair("p_ok", "f_early", "backlink"),
        GoldPair("p_late", "f_late", "backlink"),
        GoldPair("p_late", "f_noise1", "claimreview_schema"),
    )
    english = replace(corpus.fact_checks["f_noise1"], language="eng")
    corpus = replace(
        corpus, pairs=pairs, fact_checks=corpus.fact_checks | {"f_noise1": english}
    )
    out = query_covariates(corpus, ["p_ok", "p_late"], post_texts, fc_texts)
    # p_late's earliest gold is now f_noise1, 425 days before it
    assert out["log_lag_days"] == pytest.approx([np.log1p(60), np.log1p(425)])
    assert out["overlap"] == pytest.approx([3 / 4, 3 / 4])
    assert out["cross_lingual"].tolist() == [0, 1]
    assert out["rel_claimreview_schema"].tolist() == [0, 1]
    assert "rel_backlink" not in out


def test_covariate_effects_recover_a_slope_and_skip_unusable_columns() -> None:
    rng = np.random.default_rng(0)
    x = rng.normal(size=400)
    loss = 0.2 + 0.5 * x + rng.normal(scale=0.1, size=400)
    x[0] = np.nan
    out = covariate_effects(
        loss, {"x": x, "constant": np.ones(400)}, clusters=np.arange(400) // 4
    )
    assert (out["n"], out["dropped"]) == (399, ["constant"])
    assert out["x"]["coef"] == pytest.approx(0.5, abs=0.02)
    assert out["x"]["ci"][0] < 0.5 < out["x"]["ci"][1]


def test_did_interval_is_the_difference_of_penalties() -> None:
    pl = [{"random": 1.0, "causal": 0.0}] * 50 + [{"random": 1.0, "causal": 1.0}] * 50
    en = [{"random": 1.0, "causal": 0.0}] * 20 + [{"random": 1.0, "causal": 1.0}] * 80
    out = did_interval(pl, en, resamples=300)
    assert out["estimate"] == pytest.approx(-0.30)
    assert out["ci"][0] < -0.30 < out["ci"][1]


def test_evaluate_scores_uses_the_given_scores_under_every_pool() -> None:
    corpus, _, _ = _setup()
    order = list(corpus.fact_checks)

    def oracle(post_id: str) -> np.ndarray:
        gold = {p.fact_check_id for p in corpus.pairs if p.post_id == post_id}
        return np.array([1.0 if f in gold else 0.0 for f in order])

    rows = {
        r["post_id"]: r for r in evaluate_scores(corpus, oracle, ["p_ok", "p_late"])
    }
    assert rows["p_ok"]["causal"] == 1.0
    assert rows["p_late"]["random"] == 1.0
    assert rows["p_late"]["causal"] == 0.0


@pytest.mark.parametrize(("margin_days", "hit"), [(0, True), (1, False)])
def test_margin_drops_fact_checks_too_close_to_the_post(
    margin_days: int, hit: bool
) -> None:
    corpus = DatedCorpus(
        {"p": Post("p", (datetime(2024, 3, 1, 12),))},
        {"f": FactCheck("f", (datetime(2024, 3, 1),))},
        (GoldPair("p", "f"),),
    )
    (row,) = evaluate_scores(
        corpus, lambda _post_id: np.ones(1), ["p"], margin_days=margin_days
    )
    assert row["answerable"] is hit
    assert row["causal"] == float(hit)


def test_results_round_trip_and_second_append_adds_no_header(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    first = ResultRow(
        system="bm25",
        model_id="bm25s",
        language="pol",
        pool="causal",
        margin_days=0,
        query_set="pol:200",
        n_queries=200,
        s10=1 / 3,
        mrr=0.1,
        answerable_only=False,
        seed=0,
        git_commit="abc123",
        s10_low=0.25,
        s10_high=0.4,
        p_vs_causal=None,
    )
    second = replace(first, pool="random", p_vs_causal=0.01)
    append_results([first], path)
    append_results([second], path)
    assert read_results(path) == [first, second]
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3
    old = tmp_path / "old.csv"
    old.write_text("system,model_id\n", encoding="utf-8")
    with pytest.raises(ValueError, match="another results header"):
        append_results([first], old)


def test_results_table_pools_seeds_and_corrects_each_flag_apart() -> None:
    base = ResultRow(
        system="bm25",
        model_id="bm25s",
        language="pol",
        pool="size_matched",
        margin_days=0,
        query_set="pol",
        n_queries=10,
        s10=0.4,
        mrr=0.3,
        answerable_only=False,
        seed=0,
        git_commit="abc123",
        s10_low=0.3,
        s10_high=0.5,
        p_vs_causal=0.01,
    )
    rows = [
        base,
        replace(base, seed=1, s10=0.6, s10_low=0.2, s10_high=0.7, p_vs_causal=0.02),
        replace(base, pool="random", p_vs_causal=0.04),
        replace(base, pool="causal", p_vs_causal=None),
        replace(base, answerable_only=True, p_vs_causal=0.04),
        replace(base, margin_days=1, p_vs_causal=0.04),
    ]
    table = results_table(rows)
    matched = table["bm25", "pol", 0, False, "size_matched"]
    assert (matched.s10, matched.s10_low, matched.s10_high) == pytest.approx((
        0.5,
        0.2,
        0.7,
    ))
    assert matched.p_holm == pytest.approx(0.04)  # max over seeds 0.02, times 2 tests
    assert table["bm25", "pol", 0, False, "random"].p_holm == pytest.approx(0.04)
    assert table["bm25", "pol", 0, True, "size_matched"].p_holm == pytest.approx(0.04)
    assert table["bm25", "pol", 0, False, "causal"].p_holm is None
    assert table["bm25", "pol", 1, False, "size_matched"].p_holm == pytest.approx(0.04)
    with pytest.raises(ValueError, match="repeated seed"):
        results_table([base, base])


def test_result_rows_gives_one_row_per_pool_and_answerable_flag() -> None:
    summary = summarise(
        _evaluate(["p_ok", "p_late"]),
        resamples=10,
        permutations=9,
    )
    rows = result_rows(
        summary,
        system="bm25",
        model_id="bm25s",
        language="pol",
        query_set="pol",
        seed=2,
        git_commit="abc123",
    )
    by_key = {(r.pool, r.answerable_only): r for r in rows}
    assert len(rows) == len(by_key) == 6
    assert by_key["causal", False] == ResultRow(
        system="bm25",
        model_id="bm25s",
        language="pol",
        pool="causal",
        margin_days=0,
        query_set="pol",
        n_queries=2,
        s10=0.5,
        mrr=0.5,
        answerable_only=False,
        seed=2,
        git_commit="abc123",
        s10_low=summary["causal"]["all"]["s10_ci"][0],
        s10_high=summary["causal"]["all"]["s10_ci"][1],
        p_vs_causal=None,
    )
    assert (
        by_key["random", True].p_vs_causal
        == summary["tests"]["answerable"]["random_vs_causal"]
    )
    answerable = by_key["causal", True]
    assert (answerable.n_queries, answerable.s10, answerable.mrr) == (1, 1.0, 1.0)
    assert by_key["random", False].s10 == 1.0


def test_run_system_scores_every_seed_and_measures_the_run() -> None:
    corpus, _, _ = _setup()
    post_ids = ["p_ok", "p_late"]

    def flat(_post_id: str) -> np.ndarray:
        time.sleep(0.01)
        return np.zeros(len(corpus.fact_checks))

    run = run_system(corpus, flat, post_ids, (0, 1, 2))
    assert run.rows == {
        seed: evaluate_scores(corpus, flat, post_ids, seed=seed) for seed in (0, 1, 2)
    }
    assert run.seconds >= 0.05  # six scoring calls of 10 ms each
    assert 10 < run.peak_rss_mb < 1_000_000


def test_run_languages_samples_reports_and_appends_rows(tmp_path: Path) -> None:
    corpus, fc_texts, post_texts = _setup()
    polish = DatedCorpus(
        {k: replace(p, language="pol") for k, p in corpus.posts.items()},
        {k: replace(f, language="pol") for k, f in corpus.fact_checks.items()},
        corpus.pairs,
    )
    path = tmp_path / "new" / "results.csv"
    out = run_languages(
        polish,
        ["pol", "pol:1"],
        lambda sub, _queries: bm25_score_fn(sub, fc_texts, post_texts),
        system="bm25",
        model_id="bm25s",
        results=path,
    )
    assert out["pol"]["queries"] == 2
    assert out["pol:1"]["queries"] == 1
    assert len(out["pol"]["runs"]) == 3
    assert out["pol"]["runs"][0]["causal"]["all"]["s10"] == 0.5
    rows = read_results(path)
    assert len(rows) == 36  # 2 query sets x 3 seeds x 3 pools x 2 answerable flags
    assert {(r.language, r.query_set) for r in rows} == {
        ("pol", "pol"),
        ("pol", "pol:1"),
    }


def test_rerank_takes_each_pools_own_top_and_scores_each_pair_once() -> None:
    # The 100 newest fact-checks fill the full pool's first-stage top, so the early
    # gold reaches the reranker only from the causal pool's own top.
    late = {
        f"late{i}": FactCheck(f"late{i}", (datetime(2024, 6, 1),)) for i in range(100)
    }
    early = {f: FactCheck(f, (datetime(2024, 1, 1),)) for f in ("gold", "noise")}
    corpus = DatedCorpus(
        {"p": Post("p", (datetime(2024, 3, 1),))},
        late | early,
        (GoldPair("p", "gold"),),
    )
    first = np.array([2.0] * 100 + [1.0, 1.5])
    scored = []

    def gold_first(_post_id: str, candidates: np.ndarray) -> np.ndarray:
        scored.extend(candidates.tolist())
        return (candidates == 100).astype(float)

    run = run_system(corpus, lambda _post_id: first, ["p"], (0, 1), rescore=gold_first)
    for rows in run.rows.values():
        assert rows[0]["causal"] == 1.0
        assert rows[0]["random"] == 0.0
    assert len(scored) == len(set(scored))


def test_run_languages_keeps_the_query_set_for_a_wider_pool() -> None:
    corpus, fc_texts, post_texts = _setup()
    mixed = DatedCorpus(
        {k: replace(p, language="pol") for k, p in corpus.posts.items()},
        {
            k: replace(f, language="eng" if k == "f_late" else "pol")
            for k, f in corpus.fact_checks.items()
        },
        corpus.pairs,
    )
    out = run_languages(
        mixed,
        ["pol", "pol+eng"],
        lambda sub, _queries: bm25_score_fn(sub, fc_texts, post_texts),
        system="bm25",
        model_id="bm25s",
    )
    assert out["pol"]["queries"] == out["pol+eng"]["queries"] == 1
    assert (out["pol"]["pool"], out["pol+eng"]["pool"]) == (4, 5)
