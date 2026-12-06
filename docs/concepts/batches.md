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
Built from store commit a99f6ab77ea655fdcb2961beb522b1cf1de08380

Built from records commit 25af72ec0490a3f700d945d262de99df3a016a91

- owner, 2026-11-15T18:24:00-06:00: `"this is correct. kind of. remember its either or depending on whats faster which is the isntruction u messaged batch runber a while ago, it applies conceptually here too"` — store own-merge-or-hand-off-by-speed, step lane-merges-own-pr-code
- owner, 2026-11-15T14:12:00-06:00: `"x and y together was about doing either combinations or merging things alone and not having u decide only one route and instead either route is good u just need to judge off the outcome of speed so what the current situation decides whether to do x or y | kill these 7 after getting their handoff and hand them to ur subagents to resume"` — store own-merge-or-combine-by-speed, step rewrite-merge-decisions-for-lane-merge
- owner, 2026-11-15T11:15:00-06:00: `"the combines by hand r definitely probs right j think ure misunderstanding by saying it's x or y and im saying x and y together is best"` — store own-self-merge-and-combine, step rewrite-merge-decisions-for-lane-merge — newer ruling: own-merge-or-combine-by-speed
- owner, 2026-11-15T02:38:00-06:00: `"runner 10 never idles while any PR reads done; an order only ranks, it never holds"` — store own-never-idle-order-ranks, step owner-accepts-held-negative
- owner, 2026-11-14T20:15:00-06:00: `"i enver ruled against by hand PRs like that i thought but anyways A"` — store own-848-a-hand-built-docs-combine, step combine-train-tool
- owner, 2026-11-14T16:30:57-06:00: `"a"` — store own-842-a-leave-out-fix-alone, step page-grant-closed-item-leftovers
- owner, 2026-11-14T14:56:00-06:00: `"835 approved b into a"` — store own-835-b-into-a, step review-carries-by-tree
- owner, 2026-11-14T02:36:00-06:00: `"A is fine"` — store own-821-a, step tci-11-qmax-shards
- owner, 2026-11-14T02:14:00-06:00: `"can’t we do a while work on building b"` — store own-826-a-now-build-b, step combine-train-tool
- owner, 2026-11-14T01:52:00-06:00: `"marking a pr ready isntantly needs some thought behind it though because depending on the priority it can hog the CI from lanes that need it first | the number of slots cant be a static number btw it can change yk"` — store own-ready-by-priority, step batch-runner-rolling-train
- owner, 2026-11-14T00:21:40-06:00: `` "A: Extend both allow entries to name `merge <pr> --confirm --head <sha> [--priority-rows <file>]`" `` — store own-817-a-priority-rows, step priority-vs-merge-order
- owner, 2026-11-13T23:40:00-06:00: `"C: Add a combined-PR marker line the cross rule reads; rewrite lanes-run-no-full-ci-job to match"` — store own-811-c-marker-line, step lane-lint-names-clashing-open-pr
- owner, 2026-11-13T21:48:00-06:00: `"it should be sorta continuous tho, ie yes u do all this and atop it lane prs keep getting combined and batching and batching basically having u become a true scaling machine - if u find this idea sound relay it to retro and ask for it to be part of how a batch runner is briefed and or operates standingly shd this be sound thinking | 21:52 CST: "i think yes a batch can close but lets say theres batch 1 in ci, batch 2 waiting for the batch 1 to merge in so it can merge, batch 3 waiting for batch 2, batch 4 waiting for batch 3 — so forth, i do think theres a case that batch 3 and batch 4 also take the time to just combine too even if they did run their lints like fuck it combine again given theres time till ci finishes on main, maybe not batch 2 tho bc its next in line — does that make sense? how the scale can be super strong in a sense" | 21:54 CST: "and remember with thsse batches too theres sitll the basicer stuff like combining prs etc like theres levels to this and all should happen via batch runners sub agents like a well defined train / i think tbis will truly cure the drain issues and wait" | 22:02 CST: "i agree, it cna then re adjust after the tournament ends to the latest main, but theres no point in crashing the whole pyramid halfway just cuz main moved in the interim (tho maybe later batches should take in the assumption that the batch ahead of it will merge to main so its less complex ? or no? i figured that doesnt matter bc theres two things going on, one is just diffing one pr against the other to combine them which indont think matters against main right, its just the one that simulates merging tk main that part?""` — store own-rolling-combine-train, step batch-runner-rolling-train
- owner, 2026-11-13T21:45:00-06:00: `"send subagents to take two large batched PRs and run dry runs, then repeat: 4 subagents with 2 big batch PRs each means 8 combine to 4, then combine further, combining our merge queues further and further while a run is already in CI"` — store own-combine-tournament-idea, step combine-tournament
- owner, 2026-11-13T21:06:00-06:00: `"decision standing-merge-grant: "a batch runner runs every merge under the coordinator's grant" (owner, 2026-11-01 21:34 CST)"` — store own-runner-merges-plan-order, step runner-merges-plan-order-grant
- owner, 2026-11-13T20:39:00-06:00: `"and in general more should be batching the batch runner needs to be using more sub agents i think and eating more together it feels it needs to scale"` — store own-batch-runner-scales, step batch-runner-scales
- owner, 2026-11-13T18:24:00-06:00: `"b"` — store own-759-b-label-allow-entry, step batch-label-setter
- owner, 2026-11-13T15:34:32-06:00: `"yup A is good"` — store own-767-a-combined-pr, step backlog-drain
- owner, 2026-11-13T11:24:00-06:00: `"when it's faster"` — store prose-batch-order, step backlog-drain
- owner, 2026-11-12T17:09:00-06:00: `"a (recommended): rea"` — store r65, step busy-file-stacked-batches
- owner, 2026-11-12T13:49:00-06:00: `"Merge Tool Read Checks"` — store ow-24-q-max-past-rates-a, step batch-label-setter
- owner, 2026-11-12T13:45:00-06:00: `"needs to join the express list"` — store ow-23-q-max-past-rates-a, step merge-batch-split-and-pipeline
- owner, 2026-11-12T13:20:00-06:00: `"this is good, it can be an active nudger / checker against coordinator too right; Express lane, and cancel a running batch for it too"` — store ow-18-q-max-past-rates-a
- owner, 2026-11-12T13:19:00-06:00: `"i think in general we heavily prioritize these merge actions (bringing them all express way to main before letting other work get in its way, like even if there's a batch rn looking to go to main it waits; Express lane, and cancel a running batch for it too; that needs to join the express list; CI fixes need to be right up there in the express lane with the merging fixes given they go hand in hand"` — store r55, step busy-file-stacked-batches
- owner, 2026-11-10T01:07:00-06:00: `"merge --lane-lint stays read-only, so the batch label write moves out of part 1."` — store lane-lint-read-only-no-label, step backlog-drain
- owner, 2026-11-09T13:38:00-06:00: `"The coordinator chose a refusal, not an ask."` — store push-batch-held-is-a-refusal, step lane-push-frozen-in-batch
- owner, 2026-11-07T22:25:43-06:00: `"a, b, c"` — store merge-follows-review-abc, step pr-backlog-clear
- owner, 2026-11-07T22:25:00-06:00: `"a, b, c"` — store merge-follows-review-386, step merge-builds-batches
- Coordinator message to triage 22:57 CST Nov 13 (relayed); filed by triage., 2026-11-13T22:59:00-06:00, store text: Owner 22:55 CST Nov 13 (relayed by the coordinator, from the consultant; triage did not see it): the wave-plan file on origin/roadmap is the one queue. It shows what is in CI, what is next in line, what is folding, and each lane row with its tracker and path. It is current at each merge. Runner 10 sends triage its fold state at each merge; triage updates the plan. — store own-plan-is-the-one-queue
- plans/owner-rulings-2026-11-12.md@roadmap, bullet 26, 2026-11-12T14:05:00-06:00, store text: 14:05 CST (via retrospective, plan fbc11be): CI wall-time fixes join R55 express beside the merge-flow steps. Home: decision no-merge-during-batch-ci. CLOSED by the Dec 6 back-date sweep (own-ruled-entries-close-when-record-lands-a part 3): a duplicate of the 14:05 clause in r55. — store ow-26-q-max-past-rates-a
- record, 2026-11-13: A batch's lane set freezes when its build starts, ruling text: `The batch runner freezes a batch's lane set when the build starts.` — batch-freeze-lane-set, no step
- record, 2026-11-16: No merge while a batch's CI runs, ruling text: `` State: live until the cutover (decision `all-repos-switch-together`). `` — no-merge-during-batch-ci, no step
- record, 2026-11-12: Ready express lanes share one express batch, ruling text: `Express lanes that are ready at the same time go to main in one express batch, ahead of every other lane (ruling R65).` — express-batch, no step
<!-- concept-rulings:end -->
