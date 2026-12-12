# Concept: batches

Batches covers how lanes are batched and combined until the cutover. This page is split: its sibling, merging, covers how a pull request reaches main: who may merge, the merge tool's gates and mechanics, ready and draft, holds, red main, and branch cleanup. Each ruling that governs that work is a member below, by its id in the ruled store or by its decision record. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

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
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 25af72ec0490a3f700d945d262de99df3a016a91

- 2026-11-15T18:24:00-06:00, store text: `Owner words, verbatim as relayed (RELAYED, not read by triage as typed), on the consultant's option a ("Any session merges its own PR through the merge tool"): …` — store own-merge-or-hand-off-by-speed, step lane-merges-own-pr-code
- 2026-11-15T14:12:00-06:00, store text: `Owner, verbatim 14:12 CST Nov 15, relayed by the consultant (RELAYED, not typed to triage):…` — store own-merge-or-combine-by-speed, step rewrite-merge-decisions-for-lane-merge
- 2026-11-15T11:15:00-06:00, store text: `Owner's words, verbatim, 11:15 CST Nov 15, via the consultant (ruling own-consultant-speaks-for-owner; typos kept):…` — store own-self-merge-and-combine, step rewrite-merge-decisions-for-lane-merge — newer ruling: own-merge-or-combine-by-speed
- 2026-11-15T02:38:00-06:00, store text: `Consultant 02:38 CST Nov 15 (standing rule, relayed by the coordinator at 02:40 CST; the consultant's pick under the owner's 20:18 CST Nov 14 words, NOT owner-t…` — store own-never-idle-order-ranks, step owner-accepts-held-negative
- 2026-11-14T20:15:00-06:00, store text: `Owner 20:15 CST Nov 14, in chat, picked a on page item 848 (pick-hand-built-docs-combine), relayed by the consultant at 20:16 CST:…` — store own-848-a-hand-built-docs-combine, step combine-train-tool
- 2026-11-14T16:30:57-06:00, store text: `Owner, page item 842 (pick-3418-closed-grant-members), option a, saved on the page at 16:30 CST Nov 14 with no note: leave #3224 and #3308 out of the combined P…` — store own-842-a-leave-out-fix-alone, step page-grant-closed-item-leftovers
- 2026-11-14T14:56:00-06:00, store text: `Owner, page item 835 (pick-review-carry-by-tree), in chat to the consultant at 14:56 CST Nov 14, as the consultant relayed it at 14:58: "835 approved b into a".` — store own-835-b-into-a, step review-carries-by-tree
- 2026-11-14T02:36:00-06:00, store text: `Owner 02:36 CST Nov 14, answering item 821 (pick-qmax-batch-of-one) in chat; it did not land on the page (answers store held no doc for it), so triage read it f…` — store own-821-a, step tci-11-qmax-shards
- 2026-11-14T02:14:00-06:00, store text: `Owner 02:14 CST Nov 14, answering item 826 (pick-pause-combine-tournament) in chat; it did not land on the page, so triage read it from the consultant's relay (…` — store own-826-a-now-build-b, step combine-train-tool
- 2026-11-14T01:52:00-06:00, store text: `Owner 01:52 CST Nov 14 (typed in the consultant chat, relayed 01:53 CST): marking a PR ready instantly needs thought, because by priority it can hog CI from lan…` — store own-ready-by-priority, step batch-runner-rolling-train
- 2026-11-14T00:21:40-06:00, store text: `Owner, saved on the waiting page 00:19 CST Nov 14 (06:19:47Z), item 817, pick a: extend both allow entries ("Relayed Merge Yes" and "Batch Runner Merge", settin…` — store own-817-a-priority-rows, step priority-vs-merge-order
- 2026-11-13T23:40:00-06:00, store text: `Owner, saved on the waiting page 23:38 CST Nov 13, item 811, pick c: add a combined-PR marker line that the cross rule reads, and rewrite decision lanes-run-no-…` — store own-811-c-marker-line, step lane-lint-names-clashing-open-pr
- 2026-11-13T22:59:00-06:00, store text: `Owner 22:55 CST Nov 13 (relayed by the coordinator, from the consultant; triage did not see it): the wave-plan file on origin/roadmap is the one queue.` — store own-plan-is-the-one-queue
- 2026-11-13T21:48:00-06:00, store text: `Owner 21:48 CST Nov 13, in runner 10's chat, relayed by the consultant at 21:49 (triage did not see it; the retrospective agrees): the combining should be sort …` — store own-rolling-combine-train, step batch-runner-rolling-train
- 2026-11-13T21:45:00-06:00, store text: `Owner 21:45 CST Nov 13, in runner 10's chat, relayed by the consultant (triage did not see it): an idea, not a ruling on a rule.` — store own-combine-tournament-idea, step combine-tournament
- 2026-11-13T21:06:00-06:00, store text: `Consultant 21:07 CST Nov 13: the owner did not grant "merge every clear PR with no per-PR go".` — store own-runner-merges-plan-order, step runner-merges-plan-order-grant
- 2026-11-13T20:39:00-06:00, store text: `Owner 20:39 CST Nov 13, relayed by the consultant (triage did not see it): more should be batching; the batch runner should use more sub-agents and combine more…` — store own-batch-runner-scales, step batch-runner-scales
- 2026-11-13T18:24:00-06:00, store text: `Owner 18:24 CST Nov 13, page item 759 b (re-picked after the item was reopened with relabelled options): add one settings.json autoMode.allow entry named…` — store own-759-b-label-allow-entry, step batch-label-setter
- 2026-11-13T15:34:32-06:00, store text: `Owner 15:33 CST Nov 13, to the retrospective: "yup A is good" (page item 767 a), built on his 15:31 words that merges, batches and individual lanes were never e…` — store own-767-a-combined-pr, step backlog-drain
- 2026-11-13T11:24:00-06:00, store text: `Owner 11:19 and 11:24 CST Nov 13, in runner 10 chat, relayed by the retrospective 11:25 CST: prose and code stay in separate batches "when it's faster".` — store prose-batch-order, step backlog-drain
- 2026-11-12T17:09:00-06:00, store text: `**R65.` — store r65, step busy-file-stacked-batches
- 2026-11-12T14:05:00-06:00, store text: `14:05 CST (via retrospective, plan fbc11be): CI wall-time fixes join R55 express beside the merge-flow steps.` — store ow-26-q-max-past-rates-a
- 2026-11-12T13:49:00-06:00, store text: `13:49 CST, page save: 618 b (widen the "Merge Tool Read Checks" allow text to name the batch label write); 617 a (accepted pick, lane audit).` — store ow-24-q-max-past-rates-a, step batch-label-setter
- 2026-11-12T13:45:00-06:00, store text: `13:45 CST, via retrospective: the auto-build half of merge-batch-split-and-pipeline (batch N+1 built on a running batch N) "needs to join the express list".` — store ow-23-q-max-past-rates-a, step merge-batch-split-and-pipeline
- 2026-11-12T13:20:00-06:00, store text: `13:20 CST, chat (relayed by the retrospective 13:21 CST): R54 pick a, "this is good, it can be an active nudger / checker against coordinator too right" (step c…` — store ow-18-q-max-past-rates-a
- 2026-11-12T13:19:00-06:00, store text: `**R55.` — store r55, step busy-file-stacked-batches
- 2026-11-10T01:07:00-06:00, store text: `Coordinator 01:07 CST Nov 10 (not the owner), filed only as a bullet in docs/decisions/pr-ledger.md in the diff of #1561 (unmerged):…` — store lane-lint-read-only-no-label, step backlog-drain
- 2026-11-09T13:38:00-06:00, store text: `Coordinator choice (time not given; time here is PR 2463's creation, 13:38 CST Nov 9; incident 05:12-05:25 CST Nov 9):…` — store push-batch-held-is-a-refusal, step lane-push-frozen-in-batch
- 2026-11-07T22:25:43-06:00, store text: `Owner page answer to item 386 (merge-follows-review), 2026-11-07 22:25 CST (answer time 04:25:43Z Nov 8; the triage reply says 22:28 CST): picks a, b and c. (a)…` — store merge-follows-review-abc, step pr-backlog-clear
- 2026-11-07T22:25:00-06:00, store text: `Owner, page item 386 (merge-follows-review), picks a, b and c at 22:25 CST Nov 7: a, the merge tool builds each batch from PR state; b, a lane's findings ride i…` — store merge-follows-review-386, step merge-builds-batches
- record, 2026-11-13: A batch's lane set freezes when its build starts, ruling text: `The batch runner freezes a batch's lane set when the build starts.` — batch-freeze-lane-set, no step
- record, 2026-11-16: No merge while a batch's CI runs, ruling text: `` State: live until the cutover (decision `all-repos-switch-together`). `` — no-merge-during-batch-ci, no step
- record, 2026-11-12: Ready express lanes share one express batch, ruling text: `Express lanes that are ready at the same time go to main in one express batch, ahead of every other lane (ruling R65).` — express-batch, no step
<!-- concept-rulings:end -->
