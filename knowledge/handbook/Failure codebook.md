---
title: "Failure codebook"
type: handbook
domain: vault
parent: "[[temporal-fact-checked-retrieval-eval]]"
tags: [handbook, annotation, codebook]
created: 2026-12-13
related:
  - "[[2026-11-28-phase2-and-core|Phase 2 and core plan]]"
  - "[[Topic research]]"
---
# Failure codebook

Codes for the 50 queries that find a gold fact-check in the random pool and miss it in the causal pool. Status: **draft**, to be revised for a new sample (task F4 of [[2026-12-23-phase2-feedback-response]]); do not code with it yet. Freeze it (no more edits) before anyone codes a row.

Ask the questions in this order and stop at the first yes. One code per query.

| Order | Code | Question |
|---|---|---|
| 1 | timestamp_error | Does the live page show that a gold fact-check was published before the post, although the dataset dates it later? |
| 2 | multimodal_only | Does `post_text` state no checkable claim, so that the claim must be in the image or video (see `image_text` and the gold fact-check)? |
| 3 | lexical_leakage | Is a gold fact-check dated before the post, but a later gold one shares a distinctive phrase or number with the post that the earlier one lacks? |
| 4 | missing_label | Does an earlier fact-check in the post's language, not labelled gold, check the same claim? |
| 5 | cross_lingual_only | Does an earlier fact-check check the same claim, but only in another language? |
| 6 | narrative_drift | Does an earlier fact-check cover an older version of the story, with a different person, place, number or event? |
| 7 | answerability | None of the above: no earlier fact-check covers the claim. |

## Rules

1. Work alone: each annotator fills their own workbook and does not discuss rows until both are done.
2. "Earlier" means before `post_time_utc`. A fact-check stamped 00:00 has a date but no time: open its page when it falls on the day of the post.
3. "Same claim" means that the fact-check's verdict would also settle the post. The same topic is not enough.
4. The two `earlier_` columns hold the top 5 BM25 matches without the gold fact-checks, so they can miss one: `missing_label` and `cross_lingual_only` are lower bounds. Judge only what the sheet and its links show; do not search the web.
5. If a page is dead, use the dataset date and write "dead link" in `note`.
6. If two codes seem equal, take the earlier one in the table and say why in `note`.
7. Code by hand: no LLM, chatbot or other AI tool may fill in, suggest or check a code.
