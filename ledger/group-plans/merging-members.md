# merging: member edits, and the new batches page

Source: Sonnet re-audit, 09:04 CST Nov 29 2026, of origin/main 97240a5c. That run read 38,969 B on the page as it then stood.
This file lists edits to the `## Members` of `docs/concepts/merging.md` on origin/main. It is not a full list.

## merging

Purpose: how a PR reaches main. That covers who may merge, the merge tool's gates and mechanics, ready and draft, holds, red main, and branch cleanup. Batch and combine rulings go to `batches`. These go elsewhere: review-record content, guard command shapes, role powers, CI jobs and installs.

Drop these members:
- ruling: own-consultant-builder-hat, own-obey-consultant
- ruling: any-filter-after-lane-lint, narrated-tail-any-filter, own-715-c-guard-replay, own-788-b-interim-review-later
- ruling: own-review-any-model, own-858-a-fix-verifier-ends-review, own-2701-record-cover-pick, own-3020-fix-pass-stands-a, own-762-a-hand-post-stopgap, own-764-b-fail-only-record, own-774-b-record-form-grant, own-832-a-merge-3005-as-is, record-first-needs-shas, past-head-fail-own-commit, fresh-chain-no-second-fix-check, fresh-record-after-lint-edit, r7
- record: docs-only-prs-skip-review
- ruling: own-827-c-owner-merged-degen, own-905-a-banchi-1106-pin, own-reinstall-no-review, merge-route-park-reopen

Add these records: merge-lock, records-index-at-merge, ready-mcp-mark-guard, merge-confirm-repo, config-lands-after-its-reader, pr-ledger, merge-deletes-batch-lanes, silent-undo-check-design, private-repos-no-ci, merge-phase-timing

Add these rulings: own-812-a-judge-suite-runs, lane-lint-checks-job-only, pr-ledger-stack-by-base-ref

Move these members from merging to batches, so they leave merging. Keep own-self-merge-and-combine, own-merge-or-combine-by-speed and own-merge-or-hand-off-by-speed on both pages.
- record: batch-freeze-lane-set, no-merge-during-batch-ci
- ruling: r55, r65, ow-18-q-max-past-rates-a, ow-23-q-max-past-rates-a, ow-24-q-max-past-rates-a, ow-26-q-max-past-rates-a
- ruling: own-rolling-combine-train, own-combine-tournament-idea, own-767-a-combined-pr, own-848-a-hand-built-docs-combine, own-842-a-leave-out-fix-alone, own-811-c-marker-line, own-835-b-into-a, own-826-a-now-build-b, own-821-a, prose-batch-order
- ruling: own-batch-runner-scales, own-runner-merges-plan-order, own-ready-by-priority, own-817-a-priority-rows, own-never-idle-order-ranks, own-plan-is-the-one-queue, merge-follows-review-386, merge-follows-review-abc
- ruling: own-759-b-label-allow-entry, lane-lint-read-only-no-label, push-batch-held-is-a-refusal

The audit wrote the four `ow-*` ids short, as ow-18, ow-23, ow-24 and ow-26. Match each by its prefix to the id on the current page. Drop or move only an id the page actually lists, and name any you cannot match.

## batches (new page, `docs/concepts/batches.md`)

Purpose: how lanes are batched and combined until the cutover. This page is the sibling of merging; each names the other on line 3, the way guards and guard-overrides do.

Members:
- record: batch-freeze-lane-set, no-merge-during-batch-ci, express-batch
- ruling: own-self-merge-and-combine, own-merge-or-combine-by-speed, own-merge-or-hand-off-by-speed
- ruling: every id in the "Move" list above

## roles (one add)

Add `- ruling: own-obey-consultant` to `docs/concepts/roles.md`, unless the page already lists it.

## Merge order

This PR drops review rulings from merging. It merges only after the review page (`concept-review`) is on main.
