# Brief for a Plan agent: hats code build, PR 2 (the cloud merge role moves from a tag to a lease)

Repo: swlshiv/claude-settings (checkout C:\Users\ShivamSemwal\Clones\claude-settings; `git fetch origin main` and read origin/main with `MSYS_NO_PATHCONV=1 git show origin/main:<path>`; write nothing; run no test suite, no cheap-lints, no heavy command: the owner's rule for every agent, it wins over a general contract line; the PC is loaded).

## Read first, whole

- The plan: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-code-build-plan.md` (three PRs; its line numbers are from a19dd11466 and have moved).
- Its refuter: `...\ledger\group-plans\hats-code-build-plan-refuter.md` (verdict REVISE).
- On origin/main: docs/decisions/session-tiers.md, docs/decisions/lease.md, docs/decisions/standing-merge-grant.md, and the code PR 1 landed (PR 4256, merged 03:04 CST Dec 4, 2026: the triage lease proves the record-branch push and the page writer).

## The owner's words

- 19:24 CST Dec 3, 2026 (by Mac mail), on step:hats-code-build: "tell it to land this with its own subagents if all of its lanes are busy right now". The Sim Manager builds it with its own agents.
- 09:26 CST Dec 4, 2026, in the Sim Manager's chat, on question 96 (the plan's Q2), option 96b ("Any hat lease proves the standing role, and `lease/batch-runner` proves the batch merge"): "this shd be fine".
- An earlier ruling the plan cites (its P9; re-read it in decision `lease` on main and quote it with its time): the lease proves the merge role and the role file goes.

## Scope of PR 2, after the refuter (the Sim Manager's reading; say so if the code disagrees)

- IN: the cloud swap from tag to lease. A cloud session that holds a hat lease proves the standing role where a tag proves it today; `lease/batch-runner` proves the batch merge (`merge --role batch-runner` and the relayed-yes path). The tag proof STAYS as a second proof in this PR (it goes in PR 3), so no cloud session regresses.
- OUT (the refuter's section 2 and its first gap): the local half. No new `--head` refusal for a local lease holder, no own-repo limit, no session-link question (the plan's Q3). A check that only sessions taking a lease meet would punish the correct act. A local session with no role file merges as on main.
- OUT: the role file, the launcher and `self-role-claim` (PR 3); the "pass is owed" notice (its own item, the plan's Q1); `lane-step-dup` for local lanes (the plan's Q9, to the owner later). Name each as out in the plan so nothing is dropped silently.

## What the plan must settle, on today's origin/main

1. Every site that reads the cloud merge-role tag as proof (the plan names merge/merge.py `read_merge_record`, `local_role_allows_confirm`, the standing gates, `MERGE_ROLES`; hooks/guard_merge.py `role_proof_hit`, `STANDING_HOLDERS`, `_unproved_confirm`, `RECORD_WRITER_TIER`): file, symbol and line today; what each proves; and the smallest change that adds the lease as proof, calling PR 1's own lease read (one home, `hooks/lease.py` `holds`; name the function PR 1 added in guard_merge.py and reuse it; a second reader is a duplicate).
2. Which lease names exist under 96b (one per hat per repo: coordinator, batch-runner, consultant, triage) and which session id a cloud session's `lease take` records versus the id the merge tool and the guard see (the plan's P14 and its "which id an agent's take records" risk): read it from the code, or mark it unknown with the one measure that settles it.
3. The verdict table for PR 2 only: each act, main's verdict, the new verdict. No row may turn a main allow into a refuse in this PR. A row that turns a refusal into an allow is the point; list each and the mistake it could let through (a lane that takes the batch-runner lease from a misread task: the plan's Q6, one holder plus the merge gates plus the owner's lift; say whether that still holds on today's code).
4. Cost per call: git starts and the time budget when the lease is read at a merge or a guard call; what happens when the remote cannot be read (decision guard-hooks-fail-closed; rule verification-report-unknown-reads).
5. Tests first: the covering cases to extend (decision test-practices P12; name file and case), the red cases on main with a real bare remote as fixture (a cloud batch runner with a lease and no tag is refused on main and allowed after; another holder, a free lease and an unread remote are each refused; control: a cloud batch runner with a tag still passes; `CLAUDE_CODE_REMOTE_SESSION_ID` set must not lift a local gate), each with its `Case:` trailer (decision red-run-trailer-on-test-commits item 10).
6. Records rewritten in place in the same PR: session-tiers (the hat and merge-role lines), lease (Built and Not built), standing-merge-grant if it names the tag, and `.claude/CLAUDE.md` Standing grants where the Relayed yes bullet names the tag `cs-build:coordinator` and the batch runner (say exactly which sentences change and which stay; a grant line is the owner's text, so any change to its meaning is a question to him, not an edit).
7. Collisions with open PRs on merge/merge.py and hooks/guard_merge.py: PR 4285 (ready-rebuilds-pages: `rebuild_pages`, `page_only`, `relayed_head_holds`), PR 4282 (run-cancel guard), PR 4263 (scoped override), PR 4308 (lane-lint PASS post in merge.py `lane_lint`). Say which lines PR 2 touches and what order avoids a conflict.
8. Each remaining owner question in question form: Goal, Problem with its stake, Based on with its kind, a `Departs from: <what on main> — <what changes>` line, options with Gain and Lose, the recommended one first. Ask nothing the code or his rulings already answer.

Report: a plan of at most 80 lines, big rocks only, each claim with its file and line on origin/main, or marked unknown.
