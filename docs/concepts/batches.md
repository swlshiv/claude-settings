# Concept: batches

Batches covers how lanes are batched and combined until the cutover. This page is split: its sibling, merging, covers how a pull request reaches main: who may merge, the merge tool's gates and mechanics, ready and draft, holds, red main, and branch cleanup. Each ruling that governs that work is a member below, by its id in the ruled store or by its decision record. The rulings list is not kept here. CI writes it to the branch `pages`: `git show origin/pages:docs/concepts/batches.md`.

## Members

- record: batch-freeze-lane-set
- record: no-merge-during-batch-ci
- record: express-batch
- ruling: own-self-merge-and-combine
- ruling: own-merge-or-combine-by-speed
- ruling: own-merge-or-hand-off-by-speed
- ruling: r55
- ruling: r65
- ruling: ow-18-q-max-past-rates-a
- ruling: ow-23-q-max-past-rates-a
- ruling: ow-24-q-max-past-rates-a
- ruling: ow-26-q-max-past-rates-a
- ruling: own-rolling-combine-train
- ruling: own-combine-tournament-idea
- ruling: own-767-a-combined-pr
- ruling: own-848-a-hand-built-docs-combine
- ruling: own-842-a-leave-out-fix-alone
- ruling: own-811-c-marker-line
- ruling: own-835-b-into-a
- ruling: own-826-a-now-build-b
- ruling: own-821-a
- ruling: prose-batch-order
- ruling: own-batch-runner-scales
- ruling: own-runner-merges-plan-order
- ruling: own-ready-by-priority
- ruling: own-817-a-priority-rows
- ruling: own-never-idle-order-ranks
- ruling: own-plan-is-the-one-queue
- ruling: merge-follows-review-386
- ruling: merge-follows-review-abc
- ruling: own-759-b-label-allow-entry
- ruling: lane-lint-read-only-no-label
- ruling: push-batch-held-is-a-refusal

## Rulings

<!-- concept-rulings:begin -->
<!-- concept-rulings:end -->
