# Messaging pull requests

Refuter: refuter claude-opus-5-6, 2026-12-23, revise
The named rows are fixed. Verdicts against main are checked in part (run a108df1e02a19f035).

Every pull request in swlshiv/claude-settings that touches session messaging, so each one stays referenceable. Messaging covers the git mailbox, the `mail wait` doorbell, SendMessage and send_message guards, the roster and session ids, read receipts, relays, and page and CI wakes (concept `messaging`).

The refuter read the list at 9d12a5c8640 and said revise. The 2026-12-17 refuter review covered an earlier version.

Date columns, one meaning each: a verdict table's Date is the PR's creation date (UTC). The Merged table's Merged column is the merge date (UTC). The Status tables' Merged and Closed columns give the time in CST.

Built 2026-12-06 by the messaging lane. Updated 2026-12-17 and 2026-12-23. The tables below keep their 2026-12-06 verdicts, except where a row names a later verdict and its reason. States come from the GitHub REST API, read 2026-12-23 at 17:01 CST. Candidates came from git history on main for the messaging files, a title and branch sweep of all PRs, and file lists for each unmerged one. Each unmerged PR was read against main a8fe8d5ff1 to 2312e1b6c2 and given one verdict:

- **Revive:** still wanted and not on main.
- **Landed:** main already does it, through another PR.
- **Drop:** superseded, ruled out, or an integration shell whose lanes merged elsewhere.
- **Unknown:** needs an owner ruling or a fact not on record.
- **Hold:** still wanted, but waits on a named owner ruling. Its PR is a draft and is not merged.

An "Off-area" reason marks a PR pulled in because it touches a shared file; it is not about messaging. #4438 merged on 2026-12-09 (19:04 CST). Its title is "Record the plan to move the waiting page off Claude artifacts", so it records the plan, not the move. The 2026-12-23 update did not measure whether the move landed (unmeasured). A page-wake PR marked moot under #4438 may not be needed once the move lands.

Counts at the 2026-12-06 sweep, not re-counted: 358 PRs. 177 merged; of the 181 unmerged: 49 revive, 24 landed, 108 drop, 0 unknown. Open drafts at the sweep: #3270, #3578. Both are closed without merge now: #3578 on 2026-12-21 14:59 CST, #3270 on 2026-12-23 15:46 CST (REST; see Status).

## Status on 2026-12-23

Read from the GitHub REST API on 2026-12-23. Times are CST; REST gives UTC, so CST is UTC minus 6 hours. Read times are given where they matter. Each PR number is glossed where it first appears in this section. Rows in the tables below marked "Now carried by" or "Revival" point here.

### Landed on main

| PR | Merged | Title | What it does |
|---|---|---|---|
| #4949 | 2026-12-17 02:34 CST | Narrow the push-report debt: a push to a draft PR now starts a watch | Records only. It narrows debt `push-report-before-checks`. A push to an open draft PR starts a watch, through main's draft watch. A push to a ready PR or to main starts no watch, by design. The debt stays open until the owner retires it. It replaces the port of #4606, the push-report revival, to main. See Dropped. |
| #5122 | 2026-12-20 03:25 CST | Messaging super PR: send guards, notification markup check and debts (merges ten PRs) | Replaces #4996. Its body lists the ten lane PRs it carries: #4947, #4960, #4963, #4969, #4973, #4974, #4977, #4978, #4982, #4983. Its file list adds decision `mailbox-core-waits`. The verdict changes for #1673, #2122, #2280, #2932, #3006, #3218 and #3484 come from it (see Landed through another PR). |
| #5151 | 2026-12-20 13:26 CST | Relay grants carry the owner's exact words; one send guard checks them (port of #4619) | Ports #4619 to main. A send whose first line is a `Grant:` line must quote words from the sender's feedback log. |
| #5155 | 2026-12-20 18:43 CST | The send reader reads a written body; what stays unreadable is refused (port of #4689) | Ports #4689 to main, as merge commit 101bbd0aab0 (per #4689's close note). A `mail send` whose body stays unreadable is refused. |

### Integration PR 4996, closed

PR 4996, "Messaging super PR: send guards, notification markup check and debts (merges ten PRs)", was an integration PR. It joined ten lane PRs into one. It covered the messaging work that is not mailbox-specific.

- At 2026-12-17 12:40 CST it was not a draft, mergeable and clean, at 1fc9933d75, with 131 commits (99 not merges, 32 merges). At 2026-12-19 14:37 CST it was open, a draft again, head `msg-super` at 58b16d3de7.
- It closed without merge at 2026-12-19 21:55 CST (REST). PR 5122 replaced it and merged to main at 2026-12-20 03:25 CST (REST).
- owner, 2026-12-17 08:52 CST (relayed by the messaging lane): merge the messaging PRs that are not mailbox-specific into one PR, close the old ones, and take it through a green ready run to the queue.
- Decision `mailbox-core-waits` came with PR 5122. It is on main now (REST file list; `origin/main` holds the file).

The ten lane PRs are listed in PR 5122's body, the one home for the list. All ten closed without a merge at 2026-12-17 09:00 CST (REST). PR 5122 carries them to main.

### Dropped since 2026-12-06

| PR | Closed | Title (REST) | Why, and what was done instead |
|---|---|---|---|
| #4611 | 2026-12-17 00:05 CST, not merged | Revive the CI alarm wake: every cap end on main wakes the batch runner (group 4) | Its cap-end alarm fires on a job that ends at its time cap. owner, 2026-12-13 23:30 CST: remove all time caps. That change is PR #4854 (Run every CI step under the hang shell and remove every time cap). PR #4854 merged 2026-12-20 06:41 CST (REST). Its title says it removes every time cap; that is unmeasured on main. Its close note says main already reads cancelled or timed-out jobs as not red, and reruns failed jobs once (`full-run-alarm.yml`). Not carried: the `!cancelled()` guard on the never-started flag step, and the single home for the cap reader. |
| #4688 | 2026-12-17 00:01 CST, not merged | Delete the push report's path-filter reader (group 4 follow-up b) | Its close note: the push report is not ported to main. Main's draft watch already starts a watch on a push to an open draft PR, so deleting the reader has no job on main. The debt narrowed in #4949 instead. |
| Port of #4606 to main | PR number unknown: this update read none | The brief named it "send guard push-report tests." PR #4606's REST title is "Revive the push report: a report after a push names the head's CI state (group 4)." #4606 merged 2026-12-11 21:11 CST into the old messaging branch only. | Stopped. PR 4949's body says the port was stopped under owner, 2026-12-11 18:53 CST: check main for overlap before a push. Main's draft watch does most of that job. Instead, PR 4949 narrowed the debt. |
| #4996 | 2026-12-19 21:55 CST, not merged | Messaging super PR: send guards, notification markup check and debts (merges ten PRs) | Replaced by #5122, merged 2026-12-20 03:25 CST. Its body says the first commit of #4996 held `Red-run: none` with no `Case:` line, which no later commit could clear. |
| #4614 | 2026-12-20 12:36 CST, not merged | Refuse a send naming a commit, PR or record that does not exist, on SendMessage and mail send (revives #2913) | Owner's pick on waiting card 1115, option a, 2026-12-20 12:36 CST: drop the made-up-reference check from the messaging revival. Head kept on `archive/msg-refs-resolve`. |
| #2913 | n/a: verdict only | Guard: message refs judge a PR word apart from its number | Verdict changed from Revive to Drop by the owner's pick on card 1115 (see #4614). |
| #3270 | 2026-12-23 15:46 CST, not merged | Each Send wakes the page writer, which exports the git copy (stacked on #3212) | Owner's grant, 2026-12-23 15:45 CST: "verify and then yes tag/close". Checked: the export-on-Send trigger is not on main, and base #3212 closed unmerged. Head kept on `archive/page-one-store-send-export`. Verdict changed from Revive to Drop. |
| #3578 | 2026-12-21 14:59 CST, not merged | waiting-page: list asks with no reply at wake (revives #2699) | Closed on the owner's grant of 2026-12-21 14:5x CST (per its close note). Its step open-asks-listed-at-wake is done on the record branch; main's stale_pages.py has no --asks. Verdict changed from Revive to Drop. |

### Old branch ports

#4619 and #4689 were merged or closed on the old messaging branch `claude/messaging-final-plan-76209d` (REST base). Their content reached main through PR 5151 and PR 5155 (see Landed on main). PR 4614 closed without merge (see Dropped).

### Old ledger PR

- PR 4442, "List every messaging pull request with a verdict", is the old ledger PR. It was a draft on main with merge conflicts, from the old messaging branch `claude/messaging-final-plan-76209d` (REST, 2026-12-17 12:40 CST). It is closed.
- This ledger replaces it. It is closed with a pointer to #5082. The old branch is copied to `archive/messaging-final-plan-76209d`. The old branch still exists on origin (REST, 2026-12-23). Its two ports have landed or closed (see Old branch ports), so it holds no open port.

### Held: group 1, the mailbox core

- Group 1 is #4607, "Revive the mailbox core: mail status, cloud route by mail send, feedback guard counts mail send". It merged 2026-12-11 15:58 CST into the old messaging branch only, as merge commit 8dda3443866.
- Its body names three old PRs it carries: #3137 (mail status read receipt), #2890 (cloud to cloud by mail send) and #3211 (feedback guard counts a mail send).
- The lane reads PR 4607 as the mailbox core. Triage has not checked that reading. The lane later called that narrowing an over-read (roadmap step `messaging-via-git-goes-to-the-ro`).
- The lane's HOLD reading came from the parent lane's relayed ask of 12:08 CST Dec 17.
- It is rebuilt for main in #5082, the HOLD draft PR (branch `msg-mailbox-core-hold`). #5082 is still an open draft on 2026-12-23 (REST).
- That branch holds `mail status`, the cloud route and the guard part (row #3211, step `mail-guards-read-send-message`): the feedback and report guards count a `mail send`, read through the send reader that PR 5122 put on main.
- owner, 2026-12-16 23:45 CST: the git-mailbox part of the messaging work waits until all else lands. Messaging work that is not specific to the git mailbox may fetch main and resume from main. Ruling record: `own-messaging-split-mailbox-waits`. Decision `mailbox-core-waits`, which came with PR 5122, holds what the owner ruled. It is on main now.

## Revive: messaging

| PR | Date | Title | Verdict reason |
|---|---|---|---|
| #1502 | 2026-11-12 | Report guard: a report after a push names the head's CI state | Report after a push names the head's CI state; debt push-report-before-checks; stack tip #2167. Now carried by #4606 (old branch only; port to main stopped; see Status) |
| #1585 | 2026-11-19 | push report: a failed branch read or an unnamed head reads unknown | Push-report stack: a failed read says "unknown"; carried by #2167. Now carried by #4606 (old branch only; see Status) |
| #2129 | 2026-11-19 | Push report: first-push head, path filters, lagging PR, CI-only rewrite | Push-report stack; carried by #2167. Now carried by #4606 (old branch only; see Status) |
| #2167 | 2026-11-19 | Read a workflow's path filters toward a wait when their form is unclear | Tip of the push-report stack; round 3 PASS; debt push-report-before-checks. Now carried by #4606 (old branch only; see Status) |
| #2688 | 2026-11-15 | Trial brief questions-reach-page cites triage by role, not a session id | Trial brief questions-reach-page.md names a session id (r22, own-819-b); needs a rewrite |
| #2875 | 2026-11-19 | One wake for a CI alarm on a push to main | ci-alarm comments on the merged PR, no issue (R53); carried by #2920. Revival #4611 closed unmerged 2026-12-17, dropped (see Status) |
| #2890 | 2026-11-15 | Cloud-to-cloud messages go through the mailbox (mailbox-all-messages) | Cloud to cloud by mail send; ruling mailbox-replaces-send-message; step mailbox-all-messages, n23. Now carried by #4607 (group 1, HOLD; see Status) |
| #2920 | 2026-11-19 | CI alarm: every cap end on main wakes the batch runner | A cap-end run wakes the batch runner, no issue (R53); round 3 PASS; cherry-pick. Revival #4611 closed unmerged 2026-12-17, dropped (see Status) |
| #3040 | 2026-11-19 | Debts from the relay-grant-words review (step page-wakes-and-relays, item 5) | Two debts from #3038's review; rides with #3038. The rule is on main through #5151 (2026-12-20 13:26 CST). Whether these two debts are on main is unmeasured. |
| #3100 | 2026-11-19 | session-messages: line 6 says the true status now | Fix the session-messages.md status line; step session-messages-status-line |
| #3137 | 2026-11-19 | mail status: a sender reads whether its message was taken | mail status &lt;id> read receipt; ruling mail-read-receipt; step mail-read-receipt, n23. Now carried by #4607 (group 1, HOLD; see Status) |
| #3211 | 2026-11-19 | The feedback guard counts a mail send as a send (mail-guards-read-send-message) | Feedback guard counts mail send as a send; step mail-guards-read-send-message, n23. Now carried by #4607 (group 1, HOLD; see Status) |

## Revive: page wakes, moot if #4438 lands

#4438 merged on 2026-12-09 as a plan record. The 2026-12-23 update did not measure whether its move landed (unmeasured), so these rows keep their 2026-12-06 verdicts.

| PR | Date | Title | Verdict reason |
|---|---|---|---|
| #2827 | 2026-11-19 | The writer's wake runs the open-asks end check on a fresh asks save (step open-asks-listed-at-wake, wiring) | Verdict open: no owner ruling on record. The page writer now comes from the triage lease (#4256 and #4408, merged on main), so this wiring may be moot. Closed unmerged (2026-11-19, REST). |
| #2927 | 2026-11-19 | Artifact guards 5/5: read Mac artifact calls in the feedback guard and page note | local_time.py page_note also reads Mac db_get of answers; step artifact-guard-matcher-names (artifact-specific) |
| #2953 | 2026-11-19 | Only the page writer watches the waiting page (page-wakes-and-relays, item 1) | R18 point 1: only the page writer watches; step page-wakes-and-relays (artifact-specific) |
| #2965 | 2026-11-15 | Page-form rule applies in every repo's page writer session (step page-feedback-to-template) | Page-form rule in any repo; step page-feedback-to-template; moot if #4438 lands |

## Revive: off-area

| PR | Date | Title | Verdict reason |
|---|---|---|---|
| #1432 | 2026-11-19 | One-home check: copies, rewords, child exceptions, paraphrase pass | Off-area: one-home check (COPY001, STALE006); step one-home-check |
| #1470 | 2026-11-12 | Waiting-page write guard: closing an item without n counts after a read-back; failed sends don't count | Off-area: close-with-no-n false block; decision cull-guard-wrong-refusals |
| #1589 | 2026-11-12 | Gloss record ids in decisions and name each linked debt | Off-area: gloss sweep of record-id cites; step records-gloss-link-sweep |
| #1705 | 2026-11-12 | Model-name report guard skips code spans and reads each agent's served model | Off-area: mask code spans in the Done model-name check |
| #1751 | 2026-11-13 | Review records carry a tool-only stamp; a PASS record needs lane-lint | Off-area: tool-only Stamp on review records; step review-record-provenance |
| #1919 | 2026-11-12 | Model-name report guard reads a full model id in Done as its short name | Off-area: read a full model id in Done as its short name; step report-guard-role-default-model |
| #2031 | 2026-11-12 | A task-notification wake starts a spawn window only after a landed turn | Off-area: the Unstarted-check window admits a task-notification; re-cut with #2010 |
| #2050 | 2026-11-12 | A ruling cite with its time passes the narration check's date pattern | Off-area: DatedText exempts an owner time cite; cherry-pick |
| #2178 | 2026-11-12 | Guard: refuse a push whose sent commits fail the lane lint's fast range checks (lane-lint-push) | Off-area: refuse a push that fails the lane lint's fast checks; step lane-lint-before-push |
| #2677 | 2026-11-19 | Export check finds the real page writer; report guard refuses a handoff-only "from now on" promise | Off-area: promise guard for a "from now on" line kept only in a handoff |
| #2728 | 2026-11-19 | Model calls that cannot authenticate are no longer quiet (carries #1318) | Off-area: claude -p model-call auth check; step model-call-auth-check |
| #3078 | 2026-11-15 | Every guard refusal names a Remedy, each proved by a probe (step refusal-names-way-out) | Off-area: each guard remedy passes its own guard; step refusal-names-way-out |
| #3209 | 2026-11-19 | builder-diff judges an auto-committed strategy merge or pull (rebuild) | Off-area: builder-diff judge; round 3 PASS and lane lint PASS; closed for age Nov 19; holds #2322; open-work item R-bd |
| #3248 | 2026-11-19 | Resume guard: refuse a resume of a finished agent whose worktree is gone; review log after each round (replaces #2771) | Off-area: resume guard; review round 2 PASS; closed for age in the Nov 19 stale-draft run; holds #1917 and #2147 |
| #3253 | 2026-11-19 | A reader of origin/roadmap fetches it before its verdict | Off-area: bounded fetch of origin/roadmap before verdicts; step roadmap-ref-fresh-before-verdict |
| #3265 | 2026-11-19 | Lane lint follows the pinned trees (rebuild of the pinned-lint chain top) | Off-area: lane lint follows pinned trees; ruling own-727-a; step lane-lint-runs-local-tools |

## Landed through another PR

| PR | Date | Title | Verdict reason |
|---|---|---|---|
| #1673 | 2026-11-12 | A send that forecasts a check's verdict needs its run or a cite | Ported to main by #4978, carried by #5122 (merged 2026-12-20 03:25 CST). Was Revive. Step verdict-claim-needs-run. |
| #2122 | 2026-11-12 | A lane messages its agents by name, never by bare id | Ported by #4974, carried by #5122. Was Revive. Step agent-name-on-spawn. |
| #3484 | 2026-11-19 | message-time-from-clock: read header stamps with no separator | Ported by #4974, carried by #5122. Was Revive. Step message-time-from-clock. |
| #2280 | 2026-11-12 | Refuse fake notification markup in the last reply | Ported by #4960 (which revives #2280 and #3218), carried by #5122. Was Revive. Step no-self-written-notification. |
| #3218 | 2026-11-15 | The feedback guard counts a repeated heading with the same time and quote as one message (step inbox-dup-heading-merge) | Ported by #4960, carried by #5122. Was Revive. Step inbox-dup-heading-merge. |
| #2932 | 2026-11-19 | A coordinator's pick cites a ruling before send_message carries it | Ported by #4982, carried by #5122. Was Revive. Step pick-ack-past-ruling. |
| #3006 | 2026-11-19 | One home per answer: the Stop guard keeps options off chat once the page has the question (page-wakes-and-relays, item 3) | Ported by #4947, carried by #5122. Was Revive. |
| #3038 | 2026-11-19 | A relayed grant carries the owner's exact words; the sender's guard checks them (page-wakes-and-relays, item 5) | Ported by #4619 as #5151 (merged 2026-12-20 13:26 CST). Was Revive. |
| #639 | 2026-10-28 | o13 lane A: gate becomes guard or check, try becomes round | Off-area: rename on main (#780, #792) |
| #1061 | 2026-11-02 | Every refusal cites its rule: the cite check reaches judge hooks, merge.py and the guard-crash refusal | Off-area: on main via #1103 |
| #1293 | 2026-11-06 | Allow the Relayed Grant act in auto mode (item 267) | Merged in #1300: "Relayed Grant" entry in settings.json |
| #1295 | 2026-11-06 | page_grant.py proves fetch provenance; pin each Relayed Grant clause | Merged in #1300: page_grant.py provenance |
| #1349 | 2026-11-14 | Watchers: name the three exceptions and state each cost (items 180 a, 248 b) | Off-area: rebuilt as testing/cost_probe.py |
| #1364 | 2026-11-07 | settings: allow send_message (item 301 a) | settings.json allows the remote send_message tool |
| #1443 | 2026-11-12 | Export the waiting page's receipts collection, from one list | Receipts export is on main via #3468 (export_page.py COLLECTIONS, layout.py) |
| #1586 | 2026-11-12 | Past-ruling label reads every item number; page writer label matches its session id | Past-ruling label reads the verdict field (call_judge.py); writer match is #3529 |
| #1736 | 2026-11-08 | Flag run-state history in comments: red, green, pass or fail on main, the head or the base | Off-area: HistoryPhrase.RUN on main (in #2449) |
| #1879 | 2026-11-12 | Flag run-state history in comments: red, green, pass or fail on main, the head or the base | Off-area: same as #1736 |
| #1942 | 2026-11-12 | Model-name test: a reviewer named from before a compaction still matches | Merged in #3958 |
| #1981 | 2026-11-12 | Refuse a decision's cost line that names a file no test pins | Off-area: merged in Batch 104 (#2814) |
| #1992 | 2026-11-12 | Close the five gaps in the cost-pin check | Off-area: merged in Batch 104 (#2814) |
| #2152 | 2026-11-12 | Cost-pin check reads exact counts in Cost sentences | Off-area: cost-pin reader on main via #2669 |
| #2661 | 2026-11-16 | project-ops: the roster lives on the record branch, triage writes it | Roster on the record branch, written by triage, via #3191 |
| #2721 | 2026-11-16 | Export the waiting page's receipts collection, from one list (carry of #1443) | Carry of #1443; landed via #3468 |
| #2781 | 2026-11-15 | Repeat judge skips the item's own home and message, and a mark never blocks | inbox_candidates and inbox_refs in feedback_guard.py (#3435) |
| #2843 | 2026-11-12 | ci_wake: a draft run never reads green | ci_wake green only on all-jobs-passed (#3833) |
| #2846 | 2026-11-19 | ci_wake: a draft run never reads green | Same as #2843 (#3833) |
| #2865 | 2026-11-18 | Match a cloud-label page writer in the waiting export check | Rebuilt as #3529 |
| #3057 | 2026-11-15 | Decision session-tiers names the consultant as a sixth session role | Merged in #2670: the consultant is named |
| #3076 | 2026-11-19 | The feedback inbox skips echoes of commands the owner ran | Merged in #3701: is_bash_input_echo |
| #3084 | 2026-11-19 | Consultant role is placed in the side-session list and role lists (step consultant-role-placement) | On main: the consultant is named in the rules and roster |
| #3691 | 2026-11-21 | Inbox counts claude-artifacts read-backs | Replaced by #3752, merged |
| #4599 | 2026-12-10 | One reader for the text a send carries: SendMessage, send_message and mail send | Merged to the old branch only. Title matches #4963, which #5122 carries. Unchecked against main. |
| #4615 | 2026-12-11 | A coordinator's pick cites a ruling or says no ruling found, on SendMessage and mail send (revives #2932) | Merged to the old branch only. Title matches #4982, which #5122 carries. Unchecked against main. |
| #4616 | 2026-12-11 | Header time stamps with no separator or in brackets; a lane's SendMessage by bare agent id (revives #3484 and #2122) | Merged to the old branch only. Title matches #4974, which #5122 carries. Unchecked against main. |
| #4618 | 2026-12-11 | A send that forecasts a check's verdict needs its run or a cite, on SendMessage and mail send (revives #1673) | Merged to the old branch only. Title matches #4978, which #5122 carries. Unchecked against main. |
| #4619 | 2026-12-11 | Relay grants carry the owner's exact words; one send guard checks them (revives #3038, #3040) | Ported to main by #5151 (see Status). |
| #4633 | 2026-12-11 | Messaging group 5: notification-markup Stop check and repeated-heading merge (revives #2280, #3218; replaces #4600) | Merged to the old branch only. Title matches #4960, which #5122 carries. Unchecked against main. |
| #4689 | 2026-12-12 | Read a body the same command writes; refuse a mail send body that stays unreadable (relay check) | Ported to main by #5155 (see Status). |
| #4960 | 2026-12-17 | Refuse self-written notification markup; count a repeated feedback heading once (port of #4633) | Carried to main by #5122 (its body lists it). |
| #4963 | 2026-12-17 | Add one shared reader for the text of a send | Carried to main by #5122 (its body lists it). |
| #4974 | 2026-12-17 | Port the stamp-form and bare agent id send guards onto main | Carried to main by #5122 (its body lists it). |
| #4978 | 2026-12-17 | Port the verdict-claim send guard onto main | Carried to main by #5122 (its body lists it). |
| #4982 | 2026-12-17 | Port the pick-cite send guard onto main | Carried to main by #5122 (its body lists it). |
| #4602 | 2026-12-10 | Waiting page: calmer overview strip, a comment is not a sent answer, two Undos, Copy keeps typed text | Landed through #4847 (merged 2026-12-20). The rule is on main: skills/waiting-page/tests/page.test.mjs lines 4922 to 4935. Its last comment: wrapped into #4847 (owner, 21:52 CST Dec 13). |
| #4685 | 2026-12-12 | Waiting page: calmer strip, receipt row, quiet chip, a comment is not a sent answer | Landed through #4847 (merged 2026-12-20). The rule is on main: skills/waiting-page/tests/page.test.mjs lines 4922 to 4935. Replaced by #4776, which was wrapped into #4847. |
| #4776 | 2026-12-13 | Waiting page: calmer strip, replies strip, floating Ask, and a comment is not a sent answer | Landed through #4847 (merged 2026-12-20). The rule is on main: skills/waiting-page/tests/page.test.mjs lines 4922 to 4935. Its last comment: wrapped into #4847 (owner, 21:52 CST Dec 13). |
| #4471 | 2026-12-07 | Mail: one message builder, and a host-less page address for the page writer | Landed through #4484 (merged 2026-12-08). The page writer adds its address with mail wait --also (bin/mail on main). Its message builder is on main too (hooks/mail.py, build_message). |

## Drop

| PR | Date | Title | Verdict reason |
|---|---|---|---|
| #406 | 2026-10-13 | Batch oct13k: 5 lanes | Batch shell; lanes merged on their own |
| #409 | 2026-10-14 | Batch oct13m: hook wave 2, guard audit high, stall gap, wsl record fix | Batch shell; lanes merged on their own |
| #418 | 2026-10-14 | Batch oct14e: win-defects, bg-end-condition, hook-catalog | Batch shell, replaced |
| #680 | 2026-10-27 | Batch: override reaches every gate (c80+c85) | Batch shell; lane #679 merged |
| #689 | 2026-10-27 | Batch: CI reads by REST, clickable picks, safe scratch deletes, quiet limits, repo kind and caution | Batch shell; lanes #684-#688 merged |
| #920 | 2026-11-01 | Batch 40: integration of 9 lanes | Batch 40 shell; lanes merged on their own |
| #921 | 2026-11-01 | Batch 40: integration of 8 lanes | Batch 40 shell, round 2 |
| #922 | 2026-11-01 | Batch 40: integration of 7 lanes | Batch 40 shell, round 3; merged through #923 |
| #1102 | 2026-11-02 | Batch 69: 3 lanes | Batch shell; lanes merged via #1103 |
| #1106 | 2026-11-10 | One-home check: copies, rewords, child exceptions, paraphrase pass | Replaced by #1432; 470-file stale head |
| #1267 | 2026-11-05 | Batch 18: keep a relayed page answer until done | Batch shell; its lane #1266 merged |
| #1294 | 2026-11-06 | github-route-claims: one measured table of GitHub routes in cloud | Superseded by #1310, landed through #1341 |
| #1318 | 2026-11-12 | Model calls that cannot authenticate are no longer quiet | Superseded by #2728 |
| #1386 | 2026-11-19 | Export check fires for a labelled page writer; promise guard for handoff-only promises | Superseded by #2677; label half landed in #3529 |
| #1422 | 2026-11-10 | Relay past-ruling check retries once on a model timeout | Off-area: fixed judge budget moot (rulings 86e, 92); retry-once unbuilt, step judge-timeout-retries-once |
| #1465 | 2026-11-12 | Close the receipts lane's four low review findings | Four fixes stacked on #1443's lazy design; main kept a plain tuple |
| #1535 | 2026-11-07 | Guard asks before a lane PR goes ready | Contradicts ruling Q2 (a lane marks its own PR ready); lane_ready_hit on main |
| #1554 | 2026-11-12 | Past-ruling judge runs before an owner-question send and alone on a page item write | Carried by #2740, then #3206 (see #3206) |
| #1614 | 2026-11-12 | Page-note capture reads list and query too; the skill says one thing about writes to answers | Decision owner-feedback-inbox rules page-note on get of answers only |
| #1631 | 2026-11-19 | draft-pr guard: a ready mark asks unless the PR is the integration PR or the session is proven no lane | Replaces #1535; same reason |
| #1690 | 2026-11-08 | Model-name report guard skips code spans and reads each agent's served model | Replaced by #1705 |
| #1766 | 2026-11-12 | Relay past-ruling check gets 25 s + 15 s inside a 50 s Stop hook | Off-area: Stop-hook timing moot under the 600 s row (rulings 86e, 92) |
| #1798 | 2026-11-08 | Guard: a message to a running agent stays inside its role | Replaced by #1805 |
| #1805 | 2026-11-19 | Guard: a message to a running agent stays inside its role | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): replaced by #4449 (mid-task guard loosened); tagged replaced |
| #1849 | 2026-11-19 | Guard: message-role-scope stops refusing ordinary orchestrator messages | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): replaced by #4449 (mid-task guard loosened); tagged replaced |
| #1864 | 2026-11-08 | Guard: a message to another session names only refs that exist | Superseded by #2913 |
| #1870 | 2026-11-08 | Batch 64: 60 lanes | Batch 64 shell; lanes merged via batch-64m (#2046) |
| #1886 | 2026-11-08 | Batch 64c: 63 lanes | Batch 64c shell; lanes merged via #2046 |
| #1888 | 2026-11-12 | Lint slot review fixes; install suite runs no longer share /tmp files | Off-area: base #1843 closed; #4432 removes the time bound |
| #1901 | 2026-11-08 | Batch 64d: 61 lanes | Batch 64d shell; lanes merged via #2046 |
| #1909 | 2026-11-10 | A review round written inside or beside a decision gloss passes the narration check | Carried by #2050 |
| #1910 | 2026-11-08 | Batch 64e: 60 lanes | Batch 64e shell; lanes merged via #2046 |
| #1917 | 2026-11-12 | Refuse a SendMessage resume of a finished reviewer | Superseded by #3248 (also closed unmerged) |
| #1925 | 2026-11-08 | Batch 64f: 61 lanes | Batch 64f shell; lanes merged via #2046 |
| #1936 | 2026-11-08 | Batch 64g: 59 lanes | Batch 64g shell; lanes merged via #2046 |
| #1938 | 2026-11-19 | Close the pinned-lint review notes | Off-area: pinned-lint notes stack; replaced by #3265 |
| #1944 | 2026-11-08 | Batch 64h: 57 lanes | Batch 64h shell; lanes merged via #2046 |
| #1955 | 2026-11-08 | Batch 64i: 55 lanes | Batch 64i shell; lanes merged via #2046 |
| #1965 | 2026-11-08 | Batch 64: 30 lanes | Batch 64 shell; rebuilt and merged as #2046 |
| #1991 | 2026-11-08 | Batch 64: 27 lanes | Batch 64 shell; merged as #2046 |
| #2010 | 2026-11-12 | A peer wake starts a spawn window only after a landed turn | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): main pins the opposite; step peer-wake-starts-window closes |
| #2036 | 2026-11-10 | Report guard: a PR source needs #; a peer message after a reply starts a fresh landing window | Replaced by #2428 |
| #2077 | 2026-11-08 | Guard: refuse a push whose sent commits fail the lane lint's fast range checks (lane-lint-push) | Superseded by #2178 |
| #2078 | 2026-11-08 | A lane messages its agents by name, never by bare id | Replaced by #2122 |
| #2147 | 2026-11-12 | Resume guard: judge sends from spawned agents and sends to Workflow agents | Superseded by #3248 |
| #2155 | 2026-11-08 | Batch 65: 73 lanes | Batch 65b shell; lanes merged via batch-65g (#2236) |
| #2159 | 2026-11-08 | Batch 65: 72 lanes | Batch 65c shell; lanes merged via #2236 |
| #2170 | 2026-11-08 | Batch 65: 62 lanes | Batch 65d shell; lanes merged via #2236 |
| #2190 | 2026-11-12 | Relayed Grant also covers settings and permission changes | Superseded by #2567's owner-ruled settings entry |
| #2202 | 2026-11-08 | Batch 65e: 60 lanes | Batch 65e shell; lanes merged via #2236 |
| #2215 | 2026-11-08 | Batch 65f: 54 lanes | Batch 65f shell; lanes merged via #2236 |
| #2235 | 2026-11-10 | Guard: a message to another session names only refs that exist | Superseded by #2913 |
| #2246 | 2026-11-08 | waiting-page: list asks with no reply at wake | Superseded by #2268, #2699, #3578 |
| #2265 | 2026-11-12 | Guard: message refs judge a PR word apart from its number | Superseded by #2913 |
| #2268 | 2026-11-12 | waiting-page: list asks with no reply at wake | Replaced by #2699, now #3578 |
| #2273 | 2026-11-12 | Guard: refuse a hand-off to a batch runner for a PR with no review record at its live head (lane-lint-send) | Premise ended by the "everyone merges" ruling (Nov 16) |
| #2316 | 2026-11-08 | Batch 66: integration of 23 lanes | Batch shell; lanes on main via #2361 |
| #2322 | 2026-11-13 | builder-diff judges an auto-committed strategy merge or pull (replay) | Superseded by #3209 (also closed); now item R-bd |
| #2333 | 2026-11-09 | Batch 66: integration of 21 lanes | Batch shell; lanes on main via #2361 |
| #2349 | 2026-11-09 | Batch 66: integration of 20 lanes | Batch shell; lanes on main via #2361 |
| #2368 | 2026-11-09 | Batch 67: 30 lanes on top of batch 66 | Batch shell; lanes merged via #2397 |
| #2369 | 2026-11-09 | Batch 67: 29 lanes on top of batch 66 | Batch shell; lanes merged via #2397 |
| #2370 | 2026-11-09 | Batch 67: 28 lanes on top of batch 66 | Batch shell; lanes on main via #2397 |
| #2376 | 2026-11-09 | Batch 67: 27 lanes on top of batch 66 | Batch shell; lanes on main via #2397 |
| #2417 | 2026-11-09 | Batch 68: 30 lanes | Batch 68d shell; lanes merged via batch-68i (#2449) |
| #2426 | 2026-11-09 | Batch 68: 27 lanes | Batch 68 shell, superseded by #2449 |
| #2428 | 2026-11-12 | Report guard: a PR source needs #; a peer message after a reply starts a fresh landing window | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): no step or ruling asks for it |
| #2441 | 2026-11-09 | Batch 68: 27 lanes | Batch 68 shell, superseded by #2449 |
| #2506 | 2026-11-10 | Batch 71: 12 lanes | Batch 71 shell; lanes merged via batch-71c (#2510) |
| #2507 | 2026-11-10 | Batch 71b: 11 lanes | Batch 71b shell; lanes merged via #2510 |
| #2550 | 2026-11-10 | Batch 72: 40 lanes | Batch 72h shell; lanes merged via batch-72j (#2553) |
| #2551 | 2026-11-10 | Batch 72: 39 lanes | Batch 72i shell; lanes merged via #2553 |
| #2602 | 2026-11-11 | Batch 82c: six released lanes, under the owner's one-time freeze exception | Batch 82c shell; lanes merged via #2604, #2615 |
| #2603 | 2026-11-12 | Batch 82d: five released lanes, under the owner's one-time freeze exception | Batch 82d shell; lanes merged via #2604, #2615 |
| #2621 | 2026-11-12 | Batch 89 | Batch shell; lanes merged on their own |
| #2699 | 2026-11-19 | waiting-page: list asks with no reply at wake (carry of #2268) | Replaced by #3578 |
| #2740 | 2026-11-19 | Past-ruling judge runs before an owner-question send and alone on a page item write (carry of #1554) | Superseded by #3206 |
| #2810 | 2026-11-12 | The writer's wake runs the open-asks end check (step open-asks-listed-at-wake, wiring) | Superseded by #2827 |
| #2833 | 2026-11-13 | Guard: a message to another session names only refs that exist | Superseded by #2913 |
| #2854 | 2026-11-15 | Waiting page: a stood pick goes with Send only after the owner pressed it | Superseded by #3472, #3479 |
| #2876 | 2026-11-15 | Guard the bracket-header stamp on send_message | Superseded by #3484 |
| #2983 | 2026-11-15 | Guard: lane-start-checks-open-pr refuses a step start when an open PR names the step | Superseded by decision spawn-searches-existing-builds |
| #3046 | 2026-11-13 | Batch 115 | Batch 115 shell; #2990, #2992 merged in #3112 |
| #3067 | 2026-11-13 | Batch 117 | Batch 117 shell; lanes merged in #3080, #3112 |
| #3107 | 2026-11-13 | Batch 121 | Batch shell; lanes merged on their own |
| #3124 | 2026-11-19 | The page writer is found by its triage tag, not a fixed session id | Page writer is now the triage lease holder (own-997-a); fixed-id key gone |
| #3197 | 2026-11-19 | Page writer label matched as a whole id token (replaces #1784) | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): replaced by #4256, #4408 (triage lease is the page writer); tagged replaced |
| #3206 | 2026-11-19 | The past-ruling judge runs on owner-question sends and page item writes, and carries rules S1 to S4 (rebuild) | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): tried and dropped (Nov 23 gripes list); step past-ruling-on-send closes |
| #3215 | 2026-11-19 | Each batch merge mails every cloud session to refresh (merge-mail-refreshes-sessions) | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): replaced by #3487 (refresh through the start check); tagged replaced |
| #3283 | 2026-11-14 | Lane cards: update_trigger with ask_owner is refused in a lane (R13 point 4, stacked on #3236) | Replaced by #3328 |
| #3288 | 2026-11-14 | Back off when the GitHub quota runs low (step gh-quota-budget) | Off-area: held after round 3, parked by owner item 794 c |
| #3307 | 2026-11-14 | Combined PR: group 3 (8 lanes) | Combined shell; lanes merged in #3435 |
| #3313 | 2026-11-14 | combine-g1: combined PR of waiting reviewed lanes | Combined shell; chain ends in #3435 |
| #3314 | 2026-11-14 | combine-g1b: combined PR of waiting reviewed lanes (no #3231) | Combined shell; chain ends in #3435 |
| #3315 | 2026-11-14 | combine-g1c: second combined PR of waiting reviewed lanes | Combined shell; chain ends in #3435 |
| #3328 | 2026-12-07 | Lane cards: update_trigger with ask_owner is refused in a lane; a lane's refusal gets the lane offer line (R13 points 3, 4, stacked on #3236) | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): replaced by #4449 (busy judge off); tagged replaced and closed |
| #3332 | 2026-11-19 | Combine d1: 33 reviewed PRs (batch) | Combine batch shell on a stale base; members #3137, #3211 revived one by one under n23 |
| #3356 | 2026-11-14 | combine-g1d: combined PR of waiting reviewed lanes (rebuild of #3314) | Combined shell; chain ends in #3435 |
| #3363 | 2026-11-14 | Combined PR g1e: 31 reviewed lanes on main bedbce7b5c80 | Combined shell; chain ends in #3435 |
| #3373 | 2026-11-14 | Combined PR g1f: 30 reviewed lanes on main bedbce7b5c80 | Combined shell; chain ends in #3435 |
| #3393 | 2026-11-14 | Combined PR g1g: 27 reviewed lanes on main 4db2a9cf3c10 | Combined shell; chain ends in #3435 |
| #3406 | 2026-11-14 | Combined PR g1h: 23 reviewed lanes on main 0806bf59d284 | Combined shell; chain ends in #3435 |
| #3418 | 2026-11-14 | Combined PR g1i: 21 lanes on main dff2cf430350 (fresh review chain) | Combined shell; chain ends in #3435 |
| #3459 | 2026-11-19 | Add lane check to the coordinator's wake recipe | Superseded by merge --idle-lanes and the stall check |
| #3486 | 2026-11-15 | waiting-page: triage writes the receipt for a chat answer with no answers doc | Main settles chat-answer receipts the opposite way (SKILL.md) |
| #3599 | 2026-11-17 | Set page-writer key to triage 9 | Stale rotation; page-writer is now "none" |
| #3635 | 2026-11-19 | Red cases for the role-limit guard on send_message | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): test-only cases for a guard never built |
| #4130 | 2026-12-07 | Ready pass: read the clash first and hold a per-machine lock | Dropped by owner ruling own-1070-a (page item 1070, Dec 7): replaced by commit e00a7877c5 (clash-first half); lock half dropped; tagged replaced and closed |
| #4442 | 2026-12-06 | List every messaging pull request with a verdict | Replaced, not on main: this list is on messaging-pr-list, and #5584 (the draft that adds it to main) is open. |
| #4517 | 2026-12-08 | Put the mail check bounds and the local_time hook timeout in the fixed-limits table | On main: hooks/limits.json has the mail-fetch-seconds and mail-grep-seconds rows (#4541, merged). |
| #4600 | 2026-12-10 | Messaging group 5: notification-markup Stop check and repeated-heading merge (revives #2280, #3218) | On main: the repeated-heading merge is in hooks/feedback_guard.py (a heading repeated with the same stamp and quote is one message). The notification-markup rule is lint/report_guard.py, rule no-self-written-notification (#5122 carries #4960). |
| #4613 | 2026-12-11 | A send that forecasts a check's verdict needs its run or a cite, on SendMessage and mail send (revives #1673) | On main: hooks/guard_send_verdict.py holds the verdict-claim rule (#4978, carried by #5122). |
| #5227 | 2026-12-21 | One shared UTF-8 stream helper for every tool, with a check | On main: bin/mail imports utf8_streams, the one home (hooks/utf8_streams.py), from #5336. |
| #2955 | 2026-11-19 | Each waiting-page item names who wakes (page-wakes-and-relays, item 2) | Drop: superseded by the owner ruling of 17:36 CST Dec 6 (docs/decisions/questions-go-to-owner.md, line 34, on main). Its close note of 2026-12-11 says so. |
| #3205 | 2026-11-15 | The waiting page draws an item's `wakes` (stacked on #2955; page-wakes-and-relays, item 2) | Drop: closed by triage under the owner's stale-drafts rulings (R45 part 2). It needed #2955, which is dropped. |
| #1908 | 2026-11-09 | A reviewer spawn names its pull request, so each round's record can post | Drop: replaced by #2364, which also closed unmerged (2026-11-12, REST). #2364 has no close note; its last comment is a review record. |
| #1784 | 2026-11-19 | Match the page writer label by its id, so the export check fires for the real writer | Drop: its replacement #3197 is dropped. The triage lease decides the page writer (#4256 and #4408, merged on main). Closed unmerged; its last comment is a review record. |
| #2047 | 2026-11-12 | Read the page writer from the waiting page's own meta | Drop: the page writer comes from the triage lease (#4256 and #4408, merged on main). Closed unmerged; its last comment is a review record. |
| #2055 | 2026-11-15 | Take the export check's page writer only from the exported page | Drop: closed by triage under the owner's stale-drafts rulings (R45 part 2). The page writer comes from the triage lease (#4256 and #4408, merged on main). |
| #4684 | 2026-12-12 | Plan: lane-message scope check (step route-reads-lane-scopes) | Dropped: closed by its lane because another lane had the work (owner, 2026-12-13: another lane is already working this out). The plan is on branch claude/route-lane-scopes-050314, not on main. docs/plans/coordinator-role.md line 27 on main still lists route-reads-lane-scopes as open: stale. |
| #5580 | 2026-12-23 | Record the working cloud ready mark and the cloud CI wake | Replaced by #5588 (open draft). #5588 covers the ready mark, the CI wake and the closed debt, and holds this pull request's note. |
| #4444 | 2026-12-06 | Hold an idle lane while its merge is inside the CI wake watch window | Owner ruled on 2026-12-06 16:34 CST (relayed) that the idle-lane time hold is not built. The code stays on archive/idle-lanes-hold-window. |
| #5480 | 2026-12-23 | Let the phone page send picks, asks, read marks, Undo and Withdraw | Replaced by #5502 (merged 2026-12-23 14:39 UTC, same change). Closed unmerged. |
| #3197 | 2026-11-13 | Page writer label matched as a whole id token (replaces #1784) | Drop: replaced by #4256 and #4408 (the triage lease decides the page writer, both merged on main). Closed under owner ruling own-1070-a (page item 1070, 20:14 CST Dec 7). |

## Merged

Swept to 2026-12-06, plus #4949 (added 2026-12-17) and the rows dated 2026-12-23. On 2026-12-23, PRs #4432 to #4949 and every later PR were swept by title and changed file names (REST). That sweep left out PRs that touch only the page, and CI-wake PRs that touch no messaging path, so this table may still miss some. Dates in this table are UTC. Owner, 2026-12-23 16:05 CST: the read-only half of the chat view is granted. #5579 merged to main under that grant (merge commit 98244440cc4).

| PR | Merged | Title | Area |
|---|---|---|---|
| #5639 | 2026-12-24 | Wake mail wait on open mail no waiter has named | mailbox |
| #5615 | 2026-12-24 | Retry a mail send or take that loses the ref race | mailbox |
| #5592 | 2026-12-24 | Note: chat view page review nits | chat-view |
| #5579 | 2026-12-24 | Read-only chat view of the git mailbox on the page Worker (slice a) | chat-view |
| #5575 | 2026-12-24 | A session can answer the session that messaged it | roster |
| #5535 | 2026-12-23 | The hosted page stops showing a pick as sent once its mail is gone | receipt |
| #5511 | 2026-12-23 | Phone Worker: GET /mail says whether a sent mail is open, taken or gone | receipt |
| #5502 | 2026-12-23 | Let the phone page send picks, asks, read marks, Undo and Withdraw | waiting-page |
| #5472 | 2026-12-23 | Cite the git mailbox facts in the chat view section | chat-view |
| #5420 | 2026-12-23 | intercom: pick recipients and send from the pane | intercom |
| #5413 | 2026-12-23 | Take kind undo at the Worker's POST /send | mailbox |
| #5402 | 2026-12-23 | Wake the session when the merge queue drops a PR | ci-wake |
| #5348 | 2026-12-22 | Add the phone Worker's undo route | mailbox |
| #5343 | 2026-12-22 | Let the Worker send route write an ask | mailbox |
| #5336 | 2026-12-22 | One shared UTF-8 stream helper for every tool, with a check | mailbox |
| #5316 | 2026-12-22 | Waiting page: reply from a row of the New replies strip | waiting-page |
| #5290 | 2026-12-23 | Draft the chat view plan (not granted) | chat-view |
| #5388 | 2026-12-22 | Waiting-page Worker: read the store fresh, mail before view | page-wake |
| #5382 | 2026-12-22 | Mail take applies the phone's undo, withdraw and unwithdraw | mailbox |
| #5363 | 2026-12-22 | Capture: mail take writes a phone answer into the store first | mailbox |
| #5297 | 2026-12-22 | Mailbox tests: listing cases no longer depend on the mail time limits | mailbox |
| #5284 | 2026-12-22 | session-board: /intercom pane, and messages read as the owner | intercom |
| #5230 | 2026-12-21 | Relay check reads every copy of a sender chat in several project folders | relay |
| #5229 | 2026-12-21 | Relay sender guard judges every lead the receiver refuses | relay |
| #5226 | 2026-12-21 | Fix wording nits in the label-wrapper debt and the send-text notes | sendmessage-guard |
| #5212 | 2026-12-21 | A session judges itself a lane by its checkout, beside its tags (slice 4, part 1) | sendmessage-guard |
| #5206 | 2026-12-21 | Add code cites to six send reader records | sendmessage-guard |
| #5163 | 2026-12-20 | A forwarded send is not judged as a typed time | sendmessage-guard |
| #5155 | 2026-12-21 | The send reader reads a written body; what stays unreadable is refused (port of #4689) | sendmessage-guard |
| #5149 | 2026-12-20 | The guard refuses a header time typed by hand | sendmessage-guard |
| #5122 | 2026-12-20 | Messaging super PR: send guards, notification markup check and debts (merges ten PRs) | sendmessage-guard |
| #5151 | 2026-12-20 | Relay grants carry the owner's exact words; one send guard checks them (port of #4619) | relay |
| #5098 | 2026-12-20 | Wake sessions on every finished CI run | ci-wake |
| #5077 | 2026-12-20 | The clock fills the time marks in send calls | sendmessage-guard |
| #5017 | 2026-12-20 | Count a relayed override only when its quote equals one whole owner record | relay |
| #5064 | 2026-12-19 | session-board: /intercom groups sessions by repo and takes a to filter | intercom |
| #5025 | 2026-12-19 | session-board: /intercom, one typed message to every local session | intercom |
| #4949 | 2026-12-17 | Narrow the push-report debt: a push to a draft PR now starts a watch | ci-wake |
| #4904 | 2026-12-17 | File a debt: start_session and SendMessage briefs skip the prior-work check | sendmessage-guard |
| #4878 | 2026-12-23 | Record the debt: a mail waiter outlives an app restart on Windows | mailbox |
| #4754 | 2026-12-13 | Notes from the roster-from-leases lane | roster |
| #4694 | 2026-12-12 | Merge-queue wake: the watch wakes the session on a queue result (step merge-queue-one-day-trial-for-ev) | ci-wake |
| #4654 | 2026-12-14 | A relayed (quoted) owner question reaches the page writer in the same turn | relay |
| #4643 | 2026-12-13 | Roster derived from the hat leases | roster |
| #4640 | 2026-12-12 | Feedback inbox Stop check: a page answer clears a queued page send | waiting-page |
| #4634 | 2026-12-12 | Debt: a session cannot read a peer's tags | roster |
| #4625 | 2026-12-13 | Question path: a queued send clears on a reply or a fired check-in plus escalation | sendmessage-guard |
| #4622 | 2026-12-11 | Notes: open findings from the message-guards PRs | sendmessage-guard |
| #4607 | 2026-12-11 | Revive the mailbox core: mail status, cloud route by mail send, feedback guard counts mail send | mailbox (old branch only; group 1, HOLD, rebuilt in #5082) |
| #4603 | 2026-12-11 | Worker slice 1: mail message builder and the Send route (not deployed) | mailbox |
| #4590 | 2026-12-11 | A Stop check refuses a reply over one line on a relay turn | relay |
| #4574 | 2026-12-10 | Waiting page: new question card, reply thread, a Send per card | waiting-page |
| #4558 | 2026-12-09 | Fix the known review nits of the mail and local_time limit rows | mailbox |
| #4541 | 2026-12-09 | Put the mail check bounds and the local_time hook timeout in the fixed-limits table | mailbox |
| #4526 | 2026-12-11 | A queued send clears on the target's reply or a fired check-in plus one escalation | sendmessage-guard |
| #4508 | 2026-12-08 | Mail check: 10 s bounds, skip the failing Windows credential helper, 60 s hook timeout | mailbox |
| #4495 | 2026-12-07 | Waiting page: tell the home step's lane of an answer, and record the send | waiting-page |
| #4484 | 2026-12-08 | Mail: one message builder, and mail wait --also for the page writer's address | mailbox |
| #4484 | 2026-12-08 | Mail: one message builder, and mail wait --also for the page writer's address | mailbox |
| #4450 | 2026-12-10 | One remedy line names every send tool in the feedback guard's three refusals | sendmessage-guard |
| #4431 | 2026-12-06 | File three notes on the CI wake merge watch review | notes |
| #4420 | 2026-12-06 | Watch the push run of a merge commit and wake on a new break | ci-wake |
| #4408 | 2026-12-06 | Records: the page writer is whoever holds the triage lease | page-wake |
| #4399 | 2026-12-06 | In service: the owner turns a stale guard or hook off by name | sendmessage-guard |
| #4382 | 2026-12-06 | Session rows: coordinator and triage to sonnet high, consultant to opus medium <!-- model-row-ok: history of what a past PR changed --> | relay |
| #4365 | 2026-12-05 | Docs: notes and cite fixes from the PR 4326 review | notes |
| #4345 | 2026-12-05 | File the review notes from the Prior work check and the scoped override | notes |
| #4328 | 2026-12-05 | Prompt rule-id check reads agent files and brief templates (tests) | roster-ids |
| #4326 | 2026-12-05 | Judge calls wait the time left of the 600 s hook limit, and log each call | sendmessage-guard |
| #4316 | 2026-12-05 | File owed review notes of nine merged PRs | notes |
| #4282 | 2026-12-05 | Refuse a CI run cancel while a step just finished | ci-wake |
| #4277 | 2026-12-04 | Judge hooks move to the app's 600 s limit (86e), part 1 | sendmessage-guard |
| #4263 | 2026-12-05 | Scoped override: the offer names the refused rule (part 1) | sendmessage-guard |
| #4257 | 2026-12-04 | Filter three hooks with if so fewer start per call | ci-wake |
| #4256 | 2026-12-04 | Triage lease proves the record-branch push and the page writer | page-wake |
| #4251 | 2026-12-04 | Checked ledger push: refuse a stale open sheet (ruling 42d) | record |
| #4234 | 2026-12-04 | Mail send and read sync at the transfer bound | doorbell |
| #4232 | 2026-12-04 | Rewrite the private-repo CI record as how CI works in a paid repo | record |
| #4195 | 2026-12-03 | Notes from the Mac lane, Dec 2-3 | notes |
| #4194 | 2026-12-03 | Cut plain hook stdout at prompt and session start | roster-ids |
| #4181 | 2026-12-03 | Mail: take reads at the transfer bound, read &lt;id> finds a taken message | doorbell |
| #4176 | 2026-12-03 | One hook-message helper: remedy first, cut additionalContext at its row | mailbox |
| #4173 | 2026-12-03 | File the fixed-number scan's open findings as a debt and notes | notes |
| #4169 | 2026-12-02 | Start gh through resolve_program; find a matrix job's cap by its check name | ci-wake |
| #4157 | 2026-12-02 | Hold a feedback-inbox repo item that the owner paused | relay |
| #4155 | 2026-12-02 | Refuse a bare local id in a brief, and keep bash off the WSL launcher | roster-ids |
| #4150 | 2026-12-02 | Handoff drop check lets merged history leave; step and lane lines keep descriptions | mailbox |
| #4135 | 2026-12-01 | Inbox Stop check defers its block during the audit hold | relay |
| #4129 | 2026-12-02 | Search-claim guard: the send side | sendmessage-guard |
| #4094 | 2026-11-29 | Add the messaging concept page | record |
| #4067 | 2026-11-29 | CI wait Stop: cancel line, app watcher signal, every check-in tool named (R-ciw part 2) | ci-wake |
| #4043 | 2026-11-29 | Name the page-writer key when the page writer is unknown | page-wake |
| #4029 | 2026-11-29 | Roster and own-session reads accept a local session id | roster-ids |
| #4019 | 2026-11-27 | Drop the old owner name from matchers and grants | ci-wake |
| #4018 | 2026-11-27 | Repo owner moves to the swlshiv org | mailbox |
| #3997 | 2026-11-26 | A repo with no page writer says none; the Stop check asks for no send | sendmessage-guard |
| #3990 | 2026-11-26 | Past-ruling check sends only the rulings that share words with the question | sendmessage-guard |
| #3929 | 2026-11-26 | The consultant-speaks-for-the-owner ruling gets a home | relay |
| #3892 | 2026-11-29 | A desktop session's delivered message counts as a send | sendmessage-guard |
| #3838 | 2026-11-24 | A local session refreshes its copy of stable in the middle of a session | mailbox |
| #3833 | 2026-11-24 | CI wake says green only on the real run | ci-wake |
| #3820 | 2026-11-24 | Test: a proven head carries over a heal commit under a required list | relay |
| #3815 | 2026-11-23 | Red tests: wake the CI watch at a failed job, with its failing lines | ci-wake |
| #3783 | 2026-11-22 | Remind at Stop of the earliest open goal PR with no lint running | ci-wake |
| #3763 | 2026-11-22 | Pick guard accepts a send that failed with session_inactive | sendmessage-guard |
| #3755 | 2026-11-21 | Add red cases for the override lift notice | sendmessage-guard |
| #3752 | 2026-11-21 | Inbox counts claude-artifacts read-backs | relay |
| #3723 | 2026-11-20 | Add six review nits as notes | notes |
| #3718 | 2026-11-20 | ci_wake test stub refuses non-GET reads in every case | ci-wake |
| #3717 | 2026-11-19 | File goal debts and dropped steps | notes |
| #3716 | 2026-11-19 | ci_wake reads PR files with GET | ci-wake |
| #3713 | 2026-11-19 | File five queued steps | notes |
| #3701 | 2026-11-20 | Inbox: red cases for bash-input echoes and bare pastes | relay |
| #3679 | 2026-11-19 | CI wait: a repo with no workflow opens no wait (tests only) | mailbox |
| #3662 | 2026-11-18 | Outbox drain: file 70 more K notes into docs/notes | notes |
| #3647 | 2026-11-18 | Outbox drain: file 342 J notes into docs/notes | notes |
| #3645 | 2026-11-18 | Triage outbox: file 415 verified notes, one file per note | notes |
| #3639 | 2026-11-18 | Standing merge role: a start-up hook records it from the roster, and the install refresh fetches the roster branch | roster-ids |
| #3632 | 2026-11-18 | Set page-writer key to triage 11 | page-wake |
| #3630 | 2026-11-18 | Pin the widening meaning: a tool-wide change is never flagged | relay |
| #3571 | 2026-11-16 | Point page-writer at the new triage session | page-wake |
| #3560 | 2026-11-16 | Sessions get the roster at start | roster-ids |
| #3550 | 2026-11-17 | Cloud refresh switches a whole install generation by one link rename | mailbox |
| #3529 | 2026-11-16 | Match a cloud-label page writer in the waiting export check | page-wake |
| #3510 | 2026-11-16 | Allow a batch runner to merge on a consultant-relayed owner yes | relay |
| #3499 | 2026-11-15 | Tests: fixture-built labelled repo; caller GH_REPO pinned out of ci_wake cases | ci-wake |
| #3469 | 2026-11-17 | The waiting-page writer prints the page link in chat (skill line + Stop check) | page-wake |
| #3468 | 2026-11-16 | Export holds every receipt (sixth waiting collection, append-only) | receipt |
| #3449 | 2026-11-16 | Writer lists comment threads awaiting its reply at each wake | page-wake |
| #3440 | 2026-11-15 | merge --ready pushes a merge of main into a lane draft that lacks its tip | relay |
| #3352 | 2026-11-14 | A lane brief naming a session id is refused (step brief-ids-from-roster) | roster-ids |
| #3310 | 2026-11-15 | Teach the role tags the consultant; read it as owner-facing | relay |
| #3308 | 2026-11-18 | The Relayed Grant allow entry says a routed closed item counts | relay |
| #3255 | 2026-11-15 | Roster template: add the arbiter line (step role-gaps-from-ranking, gap 2) | roster-ids |
| #3238 | 2026-11-14 | Watchers: pin each mechanism's cost, name the exceptions | doorbell |
| #3224 | 2026-11-15 | Waiting page: a routed answer closes its item; the step or debt carries the work | relay |
| #3119 | 2026-11-13 | Batch 125 | doorbell |
| #3114 | 2026-11-13 | Mail wait: name every new message; run mail read before each start | doorbell |
| #3112 | 2026-11-13 | Batch 122 | doorbell |
| #3093 | 2026-11-13 | The pick guard learns the page writer in a cloud session | page-wake |
| #3080 | 2026-11-13 | Batch 119 | mailbox |
| #2990 | 2026-11-13 | Add mail wait: a background mail doorbell for idle sessions | doorbell |
| #2860 | 2026-11-18 | Each failing job wakes the batch runner as it fails | page-wake |
| #2849 | 2026-11-13 | Mailbox default: settings.json names the store; the Mac hold is lifted | mailbox |
| #2848 | 2026-11-17 | Archiving scope: whoever starts a session archives it; a lane pushes its handoff to the record branch | relay |
| #2814 | 2026-11-12 | Batch 104 | mailbox |
| #2670 | 2026-11-13 | Decision session-tiers names the consultant as a sixth role; a ruled step with no lane is the coordinator's queue | relay |
| #2651 | 2026-11-12 | Batch 101 | mailbox |
| #2639 | 2026-11-12 | Batch 95 | sendmessage-guard |
| #2615 | 2026-11-12 | Batch 88 | mailbox |
| #2604 | 2026-11-12 | Batch 82e: four released lanes, under the owner's one-time freeze exception | ci-wake |
| #2593 | 2026-11-12 | Start the CI wake on the cloud's MCP ready call | ci-wake |
| #2567 | 2026-11-10 | Batch 73: 22 lanes | doorbell |
| #2553 | 2026-11-10 | Batch 72: 38 lanes | mailbox |
| #2552 | 2026-11-12 | mail send: never report sent without the file in the pushed tree | mailbox |
| #2547 | 2026-11-10 | Record owner ruling: one route for session messages | mailbox |
| #2544 | 2026-11-10 | Mailbox status: the build is on main | mailbox |
| #2519 | 2026-11-10 | Make bin/mail read and write UTF-8 on any pipe, retire two mailbox debts | mailbox |
| #2510 | 2026-11-10 | Batch 71c: 9 lanes | mailbox |
| #2489 | 2026-11-10 | Pick guard learns the page writer from the repo layout in a cloud session | page-wake |
| #2484 | 2026-11-10 | Mailbox record: fix stale claims, cross-account plan, cloud round trip | mailbox |
| #2479 | 2026-11-10 | waiting-page: list answers with no receipt from the item's owner | receipt |
| #2449 | 2026-11-09 | Batch 68: 26 lanes | ci-wake |
| #2361 | 2026-11-09 | Batch 66: integration of 19 lanes | sendmessage-guard |
| #2261 | 2026-11-09 | Refuse SendMessage to a session_ id (rule sendmessage-session-id) | sendmessage-guard |
| #2249 | 2026-11-09 | A relayed merge yes binds to the PR head (merge --confirm --head) | relay |
| #2236 | 2026-11-08 | Batch 65g: 52 lanes | mailbox |
| #2046 | 2026-11-08 | Batch 64: 27 lanes (rebuild of #1991) | relay |
| #1772 | 2026-11-08 | Debts and notes from the three review rounds of the git mailbox (PR 1371) | mailbox |
| #1544 | 2026-11-08 | ci-wake: re-list once even past the deadline, so a late run is never read green | ci-wake |
| #1519 | 2026-11-08 | ci_wake: a refused re-list reads unknown, never green | ci-wake |
| #1459 | 2026-11-08 | ci_wake: read #N selectors, exported GH_REPO, and every run that ends | ci-wake |
| #1447 | 2026-11-10 | Refuse a send_message whose header time is off the clock | sendmessage-guard |
| #1433 | 2026-11-08 | Allow coordinator-relayed and batch-runner merges in auto mode | relay |
| #1380 | 2026-11-07 | Auto mode: ordinary send_message hand-offs pass (item 315 b) | sendmessage-guard |
| #1372 | 2026-11-07 | settings: allow send_message (item 301 a), rebuilt from #1364 | sendmessage-guard |
| #1371 | 2026-11-08 | Session messages: git mailbox, failed sends stop counting | mailbox |
| #1341 | 2026-11-06 | Batch 35: github-route-claims-2 (#1310) | ci-wake |
| #1326 | 2026-11-08 | Session messages: failed sends stop counting, and the messaging decision draft | sendmessage-guard |
| #1301 | 2026-11-06 | Waiting page: a full wake thread starts a new one, and a failed wake shows its code | page-wake |
| #1300 | 2026-11-06 | Batch 31: Relayed Grant allow entry with page_grant provenance (item 267) | relay |
| #1299 | 2026-11-06 | Relayed Grant entry + page_grant provenance (replaces #1293, #1295) | relay |
| #1287 | 2026-11-06 | Stop check: the page writer exports the waiting copy after a page write | page-wake |
| #1272 | 2026-11-05 | Batch 20: map tested-by line, Park tells the relay receiver | relay |
| #1271 | 2026-11-05 | Waiting page: a Park tells the waiting receiver before the close drops lane | relay |
| #1266 | 2026-11-05 | Keep a relayed page answer until the receiving session reports done | relay |
| #1259 | 2026-11-05 | Batch 15: #1257 #1258 | relay |
| #1258 | 2026-11-05 | owner-word-relay: a relayed grant is read from the page by the receiving session | relay |
| #1115 | 2026-11-04 | Let a coordinator send its own batch runner a merge go | sendmessage-guard |
| #1103 | 2026-11-02 | Batch 69: 3 lanes | sendmessage-guard |
| #1025 | 2026-11-02 | Feedback guard: chat grants, chat answers to page items, and closed notes need a home | relay |
| #983 | 2026-11-02 | Owner feedback about another repo reaches that repo's triage | relay |
| #940 | 2026-11-01 | Feedback inbox block names the file, heading and item form; skip peer-session frames (bandaid) | sendmessage-guard |
| #923 | 2026-11-01 | Batch 40: integration of 6 lanes | ci-wake |
| #903 | 2026-11-01 | Never save an agent hand-back to the feedback inbox (title reworded to current terms) | relay |
| #891 | 2026-10-31 | Auto mode allows owner PR housekeeping and owner session messages | sendmessage-guard |
| #889 | 2026-10-31 | c104: a waiting-page note lands in the feedback inbox | relay |
| #888 | 2026-11-01 | Feedback guard: block a chat answer to a page item that was not sent to the page writer | sendmessage-guard |
| #809 | 2026-10-29 | Waiting page: the writer keeps the page on main's code at each wake | page-wake |
| #789 | 2026-10-28 | Batch 14: c193, c201 L0 | receipt |
| #746 | 2026-10-28 | o13 lane A: rename gate to guard or check, and try to round (replaces #639) | sendmessage-guard |
| #691 | 2026-10-27 | Batch: the CI-read hook reads checks by REST (c114) | ci-wake |
| #685 | 2026-10-27 | ci_wake: read the PR by REST, so cloud sessions see CI | ci-wake |
| #683 | 2026-10-27 | Batch: override reaches every gate, repo colours, waiting page final look | sendmessage-guard |
| #663 | 2026-10-27 | Batch oct27b: ten lanes (o13 lane B, c89, c69, c93, o17, o2, o18, c97, c98, d10) | sendmessage-guard |
| #662 | 2026-10-27 | Waiting page: a save sends a comment to Claude | sendmessage-guard |
| #649 | 2026-10-27 | Batch oct26l: override lifts the message judge, record move, designer agents, c75, c79, c81 | sendmessage-guard |
| #645 | 2026-10-27 | SendMessage judges: an override lifts the wording judge (title reworded to current terms) | sendmessage-guard |
| #638 | 2026-10-27 | Rename grant, override, record, finding and refuse words (o13 lane C) | sendmessage-guard |
| #586 | 2026-10-26 | Batch oct26: cloud lanes and the merge tool on REST | sendmessage-guard |
| #579 | 2026-10-26 | Point the ci_wake folder-repo fixture at the merged home repos | ci-wake |
| #566 | 2026-10-23 | Batch 3: rejoined lanes, ste-lint import path, janitor fast sweep, temp sweep, CI time caps | sendmessage-guard |
| #561 | 2026-10-22 | Batch 3: ruff and ShellCheck in CI | sendmessage-guard |
| #553 | 2026-10-21 | ci_wake: start only on gh pr ready | ci-wake |
| #552 | 2026-10-21 | Batch: hooks load the guard family only with work; decision-watch finds Python once | ci-wake |
| #535 | 2026-10-21 | hooks: exit before python where stall_watch, sim_boot_record and ci_wake do nothing | ci-wake |
| #526 | 2026-10-20 | ci_wake: pin every gh call to the PR repo, and watch no repo without CI | ci-wake |
| #524 | 2026-10-20 | Batch oct19i: helper programs start with no window | sendmessage-guard |
| #511 | 2026-10-18 | Batch: narration cuts, homed test-only rulings, stall lists every descendant | sendmessage-guard |
| #510 | 2026-10-18 | Batch: one question per decision, stall report names the job | ci-wake |
| #507 | 2026-10-18 | Cull batch 5: decision pass 4, debts to notes, rot fixes | ci-wake |
| #506 | 2026-10-18 | Cull batch 4: decision pass 3, debts to notes | sendmessage-guard |
| #505 | 2026-10-18 | Cull batch 3: decision pass 2 and holes to notes | sendmessage-guard |
| #502 | 2026-10-17 | Cull batch 2B: debt sweep to the notes tier, hook history comments shortened | sendmessage-guard |
| #500 | 2026-10-17 | Cull batch 1B: today's rulings and notes file, hook history comments | ci-wake |
| #490 | 2026-10-17 | Batch oct17i: guard, hook and lint debts, protections 6 and 8 | sendmessage-guard |
| #476 | 2026-10-17 | Batch oct17e: prose lint, audits, install retry | sendmessage-guard |
| #454 | 2026-10-16 | CI-wake: a skipped draft run is no run; list again until a real run | ci-wake |
| #451 | 2026-10-16 | Batch: CI waits read the run status; an agent can cd back home | ci-wake |
| #441 | 2026-10-15 | Test merges: lint, hooks, janitor, gates, and debts (batch-oct15c) | sendmessage-guard |
| #440 | 2026-10-15 | Test cuts: misc, guard, and their debts (batch-oct15b) | ci-wake |
| #437 | 2026-10-15 | Batch: SendMessage tests free of runner speed; hold rule for unsafe changes after round 3 | sendmessage-guard |
| #435 | 2026-10-14 | Batch: guard timing, impeccable reader, holes to debts, ask-alone, fb done, install refuse, reader timeout, 2 records | sendmessage-guard |
| #433 | 2026-10-14 | Batch oct14t: feedback capture ends by itself, probe text fixes | sendmessage-guard |
| #419 | 2026-10-14 | Batch oct14f: win-defects, hook-catalog | ci-wake |
| #417 | 2026-10-14 | Batch oct14c: judge scope, judge context, stash pathspec, prompt on stdin, skills refresh | sendmessage-guard |
| #410 | 2026-10-14 | Batch oct13n: hook wave 2, stall gap, wsl record fix | ci-wake |

## Open on 2026-12-23

Open draft PRs, read from the GitHub REST API on 2026-12-23. Dates are the creation dates, in UTC. A row with no verdict has not been read against main yet.

| PR | Date | Title | Verdict reason |
|---|---|---|---|
| #5082 | 2026-12-19 | HOLD: git mailbox core: mail status and the cloud route by mail send (do not ready or enqueue) | Hold. See Status. |
| #5588 | 2026-12-23 | The records say what is proven about cloud sessions | No verdict yet. Carries #5580's ready mark, CI wake and closed debt. |

