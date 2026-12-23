---
title: "Failure codebook"
type: handbook
domain: vault
parent: "[[temporal-fact-checked-retrieval-eval]]"
tags: [handbook, annotation, codebook]
created: 2026-12-13
updated: 2026-12-23
related:
  - "[[2026-11-28-phase2-and-core|Phase 2 and core plan]]"
  - "[[Topic research]]"
---
# Failure codebook

Codes for 50 queries that have an earlier gold fact-check, find a gold fact-check in the random pool and miss it in the causal pool. Status: **draft of 2026-12-23, waiting for the team's approval**. Freeze it (no more edits) before anyone codes a row.

In these queries the system found a gold fact-check in the random pool, normally one published after the post (`later_gold`), and has no earlier one (`missed_gold`) in the causal top 10. With `e5+bge` the found one can be earlier: the causal pool sends other candidates to the reranker. The codes say why the earlier one was missed.

Ask the questions in this order and stop at the first yes. One code per query: type its number in `code`; the names show beside the cell.

| Order | Code | Question |
|---|---|---|
| 1 | timestamp_error | Does the page of `missed_gold` show that it was published after the post? Check only entries marked "dataset"; those marked "page" are already read. |
| 2 | missing_label | Does a fact-check in `other_earlier` check the same claim, so that it should also be gold? Write its number in `note`. |
| 3 | multimodal_only | Does `post_text` alone state no checkable claim, whatever `image_text` holds? |
| 4 | narrative_drift | Does `missed_gold` differ from the post in a person, place, number or event, so that its verdict would not settle the post? |
| 5 | buried_claim | Is more than half of `post_text` about other claims or unrelated matter? |
| 6 | different_wording | Does `missed_gold` replace a name, number or key phrase of the post's claim with other words, or leave it out? Inflected forms of a word count as the same word. |
| 7 | ranking | None of the above: the names, numbers and key phrases match, but the system ranked other fact-checks higher. |

## Rules

1. Work alone: each annotator fills their own workbook and does not discuss rows until both are done.
2. "Earlier" means before `post_time_utc`. A date without a time, from the sheet or a page, counts as the end of its day.
3. "Same claim" means that the fact-check's verdict would also settle the post. The same topic is not enough. Read the post's claim from `post_text`, or from `image_text` if `post_text` has none.
4. With several fact-checks in `missed_gold`, judge the one with the lowest `bm25_rank`; a number beats "no match", and if all are "no match", judge the first. The rank is BM25's in the causal pool, shown before each entry; it can be 10 or better when `system` is not `bm25`. Use `timestamp_error` only if all of them were published after the post.
5. `other_earlier` holds the top 5 BM25 matches without the gold fact-checks, whatever the `system`, so `missing_label` is a lower bound. Judge only what the sheet and its links show; do not search the web.
6. If a page is dead, use the date in the sheet and write "dead link" in `note`.
7. If two codes seem equal, take the earlier one in the table and say why in `note`.
8. Code by hand: no LLM, chatbot or other AI tool may fill in, suggest or check a code.
