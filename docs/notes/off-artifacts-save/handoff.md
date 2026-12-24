# Handoff: off-artifacts lane, in the cloud

The Mac's full handoff, with every older ruling, premise and command: docs/notes/off-artifacts-handoff.md on branch page-mail-timing-brief (origin). A saved copy of this file and of the round 3 design files: branch lane/off-artifacts-save (origin), folder docs/notes/off-artifacts-save/.

Safe stop asked by the session-board plugin at 06:19 CST Dec 24: finish or park, no new work and no new agent until the owner or the plugin resumes it. The usage brake reads the seven-day limit: 85% at 05:10 CST; 82% refuses Workflow, 88% refuses new builds.

## Waiting on the owner in this session

- Page items open with no answer (triage, 01:16 CST Dec 24): 1263 (device key place, blocks the key screen), 1264 (Home Screen first; the lane takes option a, the page has no answer), 1080 (retire the old checks), 1101 (GitHub App scope, needed before deploy; his note "status?"), 1114 (store pick; his note "ok let me know and then resurface th equestion").
- Deploy grant and his hand acts (page item 1099): later. Nothing blocks the build.
- Owed to triage, not sent: the build grant for "page_grant --mail", the page grant's mail mode (its build also waits for the App and probe U1); the "F6/F4 view question" (keep-both recommended; read the Mac handoff first, it may be stale).

## Goal

"is it time to graduate off of claude artifacts then for the page itself and move somewehre more durable" (owner, 12:52 CST Dec 6). This lane owns the whole page loop.

## Working premises

- P1 [ruling] fb-0112-1, standing, owner 01:12 CST Dec 24: "Work on a branch named lane/<slug>, where <slug> is a short name for your task (32 characters or fewer)."; "Open your PR as a draft from that branch with gh api and -F draft=true"; "The description must name your session. Get it right the first time: you can't edit it yet."; "Let CI run the tests and lint. If the change needs a review, get one from a fresh agent, then record it: ~/.claude/bin/merge <pr> --review-record --head <sha> --round <n>:reviewer:<model>:<PASS or FAIL> --post"; "Mark it ready: ~/.claude/bin/merge --role lane --step <slug> <pr> --ready"; "When that run is green, merge it: ~/.claude/bin/merge <pr> --confirm --head <sha>"; "Run the same command again once the PR shows as merged"; "The <slug> must be the same in the branch and in --step. Run these from the checkout that is on that branch. You can't delete a branch yet, so leave old ones alone."; "Check for mail: ~/.claude/bin/mail read. Take a message (mail take <id>) before you act on it."; "at the end of every turn, make sure ~/.claude/bin/mail wait is running in the background with a timeout of 7200000, even while CI or other work is running. It wakes you when mail arrives, then stops. Handle the mail, then start it again."; "Questions for me go to triage, which writes my waiting page"; "Get <triage id> from: ~/.claude/bin/lease show triage". Since #5628 merged, a cloud session may edit a description (decision gh-write-cloud; done once, on #5675). Source: docs/decisions/session-tiers.md, "Lane role". Checked 2026-12-24 01:12 CST.
- P2 [notes] His message of 01:12 CST Dec 24 ended the pause of 22:26 CST Dec 23. Source: this chat. Checked 2026-12-24 01:12 CST.
- P3 [ruling] Page item 1324 yes: the store writer makes the same Opus question check. Source: `roadmap/rulings/own-new-page-runs-question-check.json` on origin/roadmap. Checked 2026-12-24 01:23 CST.
- P4 [ruling] Page item 1325 yes, at 01:22 CST Dec 24: "The lane puts each mockup in the design folder and builds the tab before the switch". Source: `roadmap/rulings/own-new-page-designs-tab-built-now.json` on origin/roadmap. Checked 2026-12-24 01:23 CST.
- P5 [measured] Merge steps here, all in the background: `--ready` needs the draft run finished and no clash with another ready pull request. Each merge call: first switch to the pull request's branch in a call of its own; before a confirm, record the step in a call of its own (`merge --role lane --step <slug>`, "--role stands alone") and let it end. One merge call at a time per checkout, no branch switch while one or a test runs. A push to a ready, green pull request is refused: first `gh api -X POST repos/swlshiv/claude-settings/pulls/<n>/ccr/convert_to_draft`. Source: runs on #5636, #5637, #5673, #5678. Checked 2026-12-24 02:33 CST.
- P6 [measured] The page suite needs a browser this container lacks: run with CI=1, NODE_PATH=/opt/node-tools/node_modules and NODE_OPTIONS="--require <scratchpad>/r3/browser.cjs" (or shim/browser.cjs), whose createRequire path must name a live checkout. A plain run skips every case. Source: 1836 of 1836 passed on 70fb5e8d36; 76 hosted cases on ee20552091. Checked 2026-12-24 02:12 CST.
- P7 [measured] Guards here: EnterWorktree only for worktrees; no cd or git -C into another checkout; long calls and any `verdict` or `merge` call go in the background while work runs; a message or body file must exist before the call; a Workflow agent() call needs a literal `Prior work:` line and its role's model. "none found" cannot pass in the cloud: name real prior work, and the unknown source. A fix verifier's brief starts with the line `Fix check`; a third build starts with `Round 3 of 3`. A brief never tells an agent to get round a refusal. This handoff is written with the Write tool only. Source: refusals here; decision agent-model-cap; agents/reviewer.md. Checked 2026-12-24 02:06 CST.
- P8 [measured] A queue group run takes about 27 to 60 minutes. Source: merge_group runs. Checked 2026-12-24 02:35 CST.
- P9 [measured] GitHub reads a branch that shares several merge bases with main as conflicting, though local git merges it (#5678: 3 bases, each alone conflicts). Merge main into the branch first. The queue also dropped #5640 (twice) and #5636 (once) while each carried another queued pull request's commits. Source: git merge-tree per base, issue events. Checked 2026-12-24 05:46 CST.
- P10 [notes] Settled older facts (Cloudflare Worker host, no passkey, limits, App facts): the Mac handoff's P1 to P16. Source: docs/notes/off-artifacts-handoff.md. Checked never.
- P11 [notes] Ultracode is on: use the Workflow tool for substantive work, unless the usage brake refuses it. Source: compaction summary. Checked never.
- P12 [read] The settled Designs design for round 3: scratchpad/designs-round3-final.md (planner and refuter, Opus). A `/state` read is drawn only with its mockups, or after 5 s; mockups held by file@commit; "GET /frame" stays, and draws the mockup in a `data:` frame, so no second Worker. Source: that file. Checked 2026-12-24 05:18 CST.

## Where things stand

- Checkout: /home/user/claude-settings/.claude/worktrees/off-artifacts, on lane/store-writer-review, clean, nothing unpushed.
- Merged, after-merge steps done: #5634, #5637 (80ea64383), #5648 (3e3d7c4e3). Triage republished the live page with #5637 at 05:25 CST.
- Query for the lane's pull requests: `gh api 'repos/swlshiv/claude-settings/pulls?state=open&per_page=100'`, those whose body names session_01CTP6d3Rhxkv3AhU7BZrgfU.
- #5678, lane/store-writer-review, d0db02de78ef5615fd00d6117b6023c02acd52d4 (question check, item 1324): all reviews recorded, draft run green 06:18 CST, `--ready` running (job btj1zv4c3). Next: green ready run, step, confirm. It holds, so it also lands: #5635 (store writer proofs, 8c428b58e6; dropped from the queue on a sim-test 20 s timeout), #5640 (undone take, ee20552091), #5636 (hosted address, d8f8e2fca9), #5673 (store writer question checks, 865958665b). Do not queue those four. After it merges, run each one's after-merge confirm if GitHub marks it merged.
- In the merge queue, next act the same confirm again once merged, from its own branch: #5675 (lane/workflow-agents-seen, 2d196f617a3058bd34e57b28f252b16755e47bab, two readers see workflow agents), #5653 (local branch worker-design-route, 8beafe835973800c96ed0cb72536fb0906375e4f, Worker returns one mockup), #5674 (lane/page-loop-notes, a83e3becbecebe72f2ccab3ee771acecbb5fe6a2, two notes).
- #5665, draft, lane/hosted-designs-tab (Designs tab on the hosted page, item 1325): rounds 1 and 2 FAIL recorded (round 2 at 96fe084151888431d9342dde31be3362afdbfa65). Red cases at 17baee72008121e7ef7984e11cea6c892fe8fc36; the builder pushed 960b87d78a at 06:13 CST and still runs. Next: its report, merge main in, reviewer `Round 3 of 3` and design-reviewer, the full page suite, then ready and the queue once #5653 merged. If round 3 fails: the net-value check, no round 4.
- Nits left, "F8 to F13", from #5636: F8 a case for `switching` in page_link_check (two account links, write A then B, reply names B); F9 a note file (a mistyped hosted-origin in another repo is not reported); F13 a total-time `timeout=120` in hooks/test_question_form.py.

## Work in flight

- step:worker-slice-2, the slice 2 build of the hosted page: all pull requests above.
- Agent aeb6eb65c8ef304b5: the round 3 builder of #5665 ("Round 3 of 3"). Its worktree: .claude/worktrees/agent-aeb6eb65c8ef304b5.
- Job btj1zv4c3: `--ready` of #5678.
- Job bacdybh4g: `mail wait`, started 05:41 CST, ends by 07:41 CST; start it again then.
- Check-in 3c4605ba at 06:27 CST: #5678 and the queue. No server runs.
- Sent to triage, no reply: 54a95cde401e (step:git-write-after-failed-switch, refuse a git write beside a branch switch; step:item-search-prs-by-rest, item-search reads pull requests by REST in the cloud) and e34100b76a7a (step:merge-refuses-stacked-queue, the merge tool refuses to queue a stacked pull request; its cause may be the several merge bases of P9).
- lane:workflow-agents-seen, #5675 above. Roadmap step:case-new-misses-workflow-agent-search asks for its first half; prior work #3901 and #5555, both closed.
- lane:off-artifacts, this lane, which owns the whole page loop.

## Next steps

1. Land #5678, #5675, #5653, #5674: confirm, then the same confirm after each merge; copy the `pace:` lines into the report.
2. Finish #5665 (above).
3. Tell triage when items 1324 (after #5678 merges) and 1325 (after #5665 merges) are done, as it asked.
4. Then page notes to the inbox (docs/notes/switch-safeguards-plan.md, PR 5), after #5640's code is on main.
5. Close #5611 and #5613 once #5678 merges, if GitHub has not.
6. Correct note queue-drop-no-reason with P9.
7. Before cutover: the "iPhone Safari" check of mockups (script nonce in srcdoc, full size), 1101, 1080, the deploy grant.

## Files and commands

- docs/decisions/page-moves-off-claude-artifacts.md; skills/waiting-page/ (page.html, store_write.py, host/core.mjs); bin/mail; lint/layout.py; hooks/call_judge.py; hooks/override.py.
- Round 3 files in the scratchpad: designs-round3-{final,task,plan,refuter}.md, designs-round2.md. "Rules checked" lines a branch owes: `python3 lint/compliance_probes.py lines . --base origin/main`.
- Specs: docs/notes/switch-safeguards-plan.md as revised by docs/notes/cloud-helper-handback.md (both on page-mail-timing-brief).
- Review record: `~/.claude/bin/merge <pr> --review-record --head <40hex> --round 1:reviewer:sonnet:VERDICT [--round 2:...] [--fix-check OLDHEAD40:reviewer:sonnet:VERDICT] --net-value "not owed" --post`. The rounds start at 1. A fix check needs the old head's own record posted first.
- Triage: pc/macbook-pro-2-local/swlshiv-claude-settings/0c24f383-9422-41fc-b16f-87489b22c99d. This session: cloud/session_01CTP6d3Rhxkv3AhU7BZrgfU.
- Scratchpad: /tmp/claude-0/s/189281609060/scratchpad.
