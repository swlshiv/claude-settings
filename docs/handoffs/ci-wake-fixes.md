# Handoff: CI wake fixes, cloud session (final, 2026-12-24 12:10 CST; the owner is switching accounts)

## Waiting on the owner in this session
none here. On the page: item 1334 (may a third review follow a failed fix check after a passed round 2; unblocks debt fresh-review-round2-pass-stuck) and item 1294 (test-strategy-reset wording).

## Goal
Land the CI wake fix and the open CI and merge-queue follow-ups for claude-settings. Source: owner, before 2026-12-24 01:47 CST: "actually, we'll be moving you to the cloud so exit your worktree after ensuring it's all committed to github and come back to main for your port over". Owner, 2026-12-24 12:07 CST: "We are switching accounts so your cloud session will be coming to an end, please commit your handoff and any other unsaved work and provide me the prompt that will be able to resume you from somewhere else".

## Working premises
- P1 [ruling] fb-0147-3, the cloud lane flow, owner 2026-12-24 01:47 CST: "Work on a branch named lane/<slug>", "Open your PR as a draft from that branch with gh api", "When that run is green, merge it", "You can't delete a branch yet, so leave old ones alone." Steps: merge N --review-record --head <sha> --round 1:reviewer:sonnet:<verdict> --post; merge --role lane --step <slug> N --ready; merge N --confirm --head <sha>; the same confirm again once merged. Source: docs/decisions/merge-confirm-repo.md, docs/decisions/draft-until-reviewed.md. Checked 2026-12-24.
- P2 [ruling] fb-0147-4, mail, owner 2026-12-24 01:47 CST: "at the end of every turn, make sure ~/.claude/bin/mail wait is running in the background with a timeout of 7200000"; "Take a message (mail take <id>) before you act on it"; "Questions for me go to triage". Triage address: pc/macbook-pro-2-local/swlshiv-claude-settings/0c24f383-9422-41fc-b16f-87489b22c99d. Source: docs/decisions/session-messages.md. Checked 2026-12-24.
- P3 [measured] merge --ready refuses while the draft run is unfinished, on a conflict with main, and on a file clash with a ready PR. A ready mark starts a new CI run, and --confirm refuses until it is green. Source: this session's merge runs. Checked 2026-12-24.
- P4 [measured] A merge of main is committed first and pushed in a separate call. Source: this session. Checked 2026-12-24.
- P5 [measured] A builder may not push a test change; a test-author pushes it. Source: decision builders-cannot-edit-tests. Checked 2026-12-24.
- P6 [notes] The owner approved a fix for debt fresh-review-round2-pass-stuck in an earlier chat; his words were not found, so page item 1334 asks. Source: the port summary. Checked never.
- P7 [measured] `merge --role lane --step <slug>` runs alone, and again each time the lane changes. Source: this session. Checked 2026-12-24.
- P8 [assumed] GitHub dropped #5668 once because it was stacked on a PR still in the queue. Source: none. Checked never.

## Where things stand
- #5646 (CI wake fix, replaced #5605) merged as 26c290811. #5652 (no batch hint under a merge queue) merged as b07c5a69a. #5668 (a redirect glued to a word, lane:glued-plain-redirect) merged as 035bc6dbb. After-merge steps done for all three; main was green at 08:12 CST.
- No PR of this session is open. #5608 merged. #5601 (another session's): state unchecked since 07:24 CST.

## Work in flight
- None: no agent, no server, no check-in, no mail wait.

## Next steps
- One records PR: in decision ci-wait-reads-run-status, "would name a numbered PR" becomes "has a PR to read: a numbered PR, or the PR this session opened from the branch of a bare or branch ready call"; check and source three lines the prose judge called unbacked (gh-api-budget lines 45 and 67, session-tiers line 160, numbered at b07c5a69a); and file the known gap that both hooks misread PowerShell's `*>` redirect.
- On the answer to page item 1334, build the fix or correct decision pr-review-record. Triage mails the answer to the old session, so read the page or ask triage.
- Windows Stop-hook suite split: waits for the Windows test-jobs session (local_d8ecd140) to land its cuts.
- Generated-pages wording PR (eight fixes): owned by session local_34501ec4, state unchecked.

## Files and commands
- The old container's worktrees all hold merged work. Clean-up preview: python3 ~/.claude/janitor/sweep.py --root <repo> --attended --fast.
