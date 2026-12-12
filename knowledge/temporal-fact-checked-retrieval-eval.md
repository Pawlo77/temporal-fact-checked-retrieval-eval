---
title: "temporal-fact-checked-retrieval-eval"
type: map
domain: index
tags: [moc, temporal-fact-checked-retrieval-eval]
created: 2026-01-01
updated: 2026-12-12
---
# temporal-fact-checked-retrieval-eval

Causal (time-respecting) evaluation of previously fact-checked claim retrieval on MultiClaim, with a Polish focus and an English control. The repository is also an Obsidian vault.

Start here: [[2026-10-27-temporal-retrieval-eval|Project plan]]. Dashboard: [[Dashboard]]. Open items: [[Fixed issues]]. Literature: [[Research]].

> [!note] State of the code
> Core phase: BM25, two dense encoders and a reranker run under the random, size-matched and causal pools, for Polish, English and the cross-lingual pool. Open tasks and results so far: [[2026-11-28-phase2-and-core|Phase 2 and core plan]].

## Components

| Note | Role |
|---|---|
| [[2026-10-27-temporal-retrieval-eval\|Project plan]] | Enhanced project: protocol, systems, gap decomposition, deliverables |
| [[2026-11-28-phase2-and-core\|Phase 2 and core plan]] | Current schedule, done marks and dated results |
| [[Original Task]] | The assigned brief |
| [[Research]] | Verified paper notes by area: claim retrieval, temporal evaluation, methodology, models |
| [[Cluster ops]], [[EDEN guide]] | EDEN cluster: access, hardware, storage, Slurm, GPU jobs, rules |

## Flow

1. Load the dated MultiClaim corpus from `data/raw` (access and layout: `data/README.md`).
2. Build the pools: random, strict causal and size-matched random; cluster-expanded causal is planned.
3. Run BM25, dense, cross-lingual and reranking systems under each protocol ([[Cluster ops]]).
4. Report Success@10 and MRR with a cluster bootstrap, decompose the gap, compare the system rankings and code 50 failing queries ([[Language scope]]).

## Invariants

- No MultiClaim text and no id lists enter git or any release, at the dataset authors' request; `scripts/release_check.py` checks it.
- Errors are reported in aggregate; no ranked list of outlets or authors.
- A query counts as answerable only when a gold fact-check predates the post.
- `make check` is the exit criterion: tests, all hooks and the vault check.

## Concepts

## Decisions

## Research

Literature on one question: how much retrieval performance survives a time-respecting index. Index and corrections: [[Research]], [[Literature corrections]].

## Plans

[[2026-11-28-phase2-and-core|Phase 2 and core plan]] · [[2026-10-27-temporal-retrieval-eval|Project plan]] (context: [[Topic research]] · [[Language scope]] · [[LLM selection]] · [[Risk register]] · [[Literature corrections]])

## Handbook

[[Original Task]] · [[Course grading and report]] · [[Cluster ops]]

## Generated

[[Modules]] · [[Public API]]
