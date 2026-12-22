# Docs-only pull requests skip the full review

## The ruling

A pull request that changes only prose or docs, and touches no rule, guard, check or product code, gets no full review. Report its PR and its CI verdict. A record in it that files an owner ruling gets the short round below. A change that can move a verdict gets a full review.

The exemption is its own ruling and sits outside the review table, which has one row for every change. It is the one change type that owes no round. The merge tool reads it as `Kind: docs-only`, and `--review-record` refuses it for a diff with a non-docs file. Owner, 2026-12-11 13:27 CST, page item 1065, picked option a (ruling `own-1065-a-docs-only-own-ruling`): "Keep the exemption, as its own ruling outside the review table". CI runs no check on whether a docs change is right; it checks form only. The owner asked about that on 2026-12-07 20:22 CST and kept the exemption.

Sources: owner, 2026-09-26 (no reviewer for a docs-only PR); owner, 2026-11-04 07:56 CST (waiting-page item 205 b, a short read for a record that files an owner ruling). The second ruling's source is the coordinator's brief. The waiting page is not in this repo.

Why: a full review of a change that simple is wasted. A record that files an owner ruling can still misstate the ruling. `roles-solo-reviews-logic-diffs-only` says the same for a run with one lane. This record extends it to every other session role.

## The round

When the brief says the change files an owner ruling, round 1 checks two things only. It checks that the record matches the ruling's meaning, read by the ruling's id and date; a record of a grant must also match his exact words. It also checks that the record contradicts no older ruling on the same question. The report stays under about 10 lines (the coordinator's brief for waiting-page item 205 b).

The review log is one `Round` line and carries no `Kind` line. It is never `docs-only`.

A FAIL follows rule `roles-review-cap-three` (the three-round cap). A PR that also changes a rule, guard, check or code gets a full review, not this two-check round.

Not taken: "skip the reviewer, flag a clash"; "as today" (no round for a record that files an owner ruling).

## The cost

One reviewer run per record that files an owner ruling. No new process, file or timer. Round 1 runs the reviewer's round-1 model, sonnet today (the reviewer row of decision `agent-model-cap`, the model-per-role table).

Kind: process
Home: rule:roles-solo-reviews-logic-diffs-only
