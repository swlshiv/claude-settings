# Triage handoff, 2026-12-30 14:50 CST

From session_017No8sevQdBeDWAJ3Ggdver (old account). "Owner" words are quoted with their time. The rest is this session's notes: check before you act.

## Goal
"You are taking over triage and the waiting-page writer role for swlshiv/claude-settings." (owner, 2026-12-27 13:50 CST)

## Waiting on the owner
- Page 1446: should the guard refuse other commands (dd, touch, inline python) that change live files after a cd? step:frozen-path-after-cd. Relay the answer to local_4d5e8286-9e6f-43a3-b01f-95a8880b48ad via pc/macbook-pro-2-local/swlshiv-claude-settings/1fdd9747-d013-4b67-a1fc-a4098f0cc232.
- Page 1445: build the shorter audit? Saving is about a sixth, not half; recommended No. Mac d93bb859 holds any build.
- Page 1434 (switch this page): his deploy, then the Status tab, then his yes. Exact command: page-moves-off-artifacts.md.
- Page 1438: PowerShell GitHub login.
- Page 1441: he said "ok go test D" (git-mail wake test). git-mail was enabled but not installed in cloud (2026-12-28). A new account builds a new setup copy, so check whether git-mail now loads before asking anything.
- Pages 1262, 1347, 1388, 1389, 1418: open cards.
- Card not yet written: how home's CI should read ios-adblock (recommended: the Actions access setting; no session switches it on without his yes). Text: mail bd8a73343eab to cloud/session_017No8sevQdBeDWAJ3Ggdver, and child-repo-pass.md. Write it as card 1447.
- Page 1440 closed ("i alrdy did"). Page 1443 closed: keep the Reset button showing.
- "restore the 3 read marks" (2026-12-27 19:08); no answer, likely moot.

## His rulings and asks still open
- "Start no new building work until I say so." Named builds since then, by card pick or ask.
- Same-files clash (card 1414 G): "I definitely want this addressed", "sounds good, mechanize the process further then". Parts one and two merged (#6061, #6069); three and four open. His pick grants the exception to no tracking on every tool call.
- Ask box files: "I should be allowed to send screenshots here in this blurb (like take images/fiels not just text)". Merged as PR 6068; the page publish is owed, then tell him (promised).
- Close button only after a reply: "I get "that answers it" option for questoins i've never heard back from you yet on" (step:that-answers-it-needs-a-reply; check the lane file page-ask-takes-images.md for whether it is built).
- Briefs gap: "Mechanically a lot of work went into improving briefs, it seems like not enough. This is a mechanical gap, not something you're to improvise better / memorize. It's to be fixed." Fixed (#6053).
- Faster audit, card 1431: "Have it fix the gaps in the audit first. Then, even if the savings are marginable IF there's a way to mechanically get the audit done marginally faster let's do it?" Speed-up is page 1445.
- Restarts, card 1441: "I strongly disagree with setting a limitaiton to the restarts. Get me some ideas on this please. also Why is it 2 hours btw?" Answered on the card.
- Card 1434: "Can't we first have the other page built in full in parallel? So wiht the status/deisgns tabs live and i guess a way to keep it locked in sync with the main page till the switchovers apporved? (also verify that hte page it uses is the exact same page code ie you two havent strayed apart and if yall have address it)"
- Card 1427: "Fix this mechanically, keep them in one area, if we don't have an area for it, we need to set up an area." (#6070 merged; #6073 open).
- Never write `dismissed` (a read mark) "without his word".

## Page facts
- Old page https://claude.ai/artifact/MVCD3K3cQUZFi4g5VBAbYS (not readable from the new account). Its data was exported to waiting/ on this branch on 2026-12-30.
- 36 closed cards and 15 read marks were already missing from it (debt docs/debts/rebuild-refused-by-page-guards.md).
- Next card number 1447.
- Answers kept until the work is done: audit-test-medium-effort, audit-at-medium-effort, refuse-false-verified-line (built, #6016), behind-main-line-for-lanes (built, #6052), lanes-clash-planned-files, switch-claude-settings-page. Drop the two built ones on the next page write and tell him.
- Card writes need: Goal, Problem (stake), Based on, "Departs from: main ...", Waiting on, with no card or PR number in those lines; one-sentence how, gain, lose and source; rank, rankWhy, rankAt.

## Steps queued and not started (roadmap/data/steps/)
verified-line-was-run (mostly covered by #6016, #6059), card-answers-into-records, ready-runs-code-check, queued-claim-has-record, enqueued-claim-reads-timeline, lane-brings-main-in-when-behind (only the telling is built), builder-role-mark-main-clone, status-tab-rebuild-refresh, page-reply-matches-its-card, pace-brake-count-reads-text.

## Findings with no home yet (file each as a note or debt)
- settings.json.bak copies pile up in the Mac's claude-settings-live.
- #6053's first queue run flaked in hooks/test_stall_watch.py case 14 and skills/waiting-page/test_stale_pages.py.
- Prose judge, unsent flags: #5999 (6 lines in the two CLAUDE.md files and records); #6069 docs/debts/merge-remedy-hits-role-refusal.md:3.
- Reply judge leftovers: stray "Code" at hooks/test_reply_judge.py:1362; unused older_rules(); unbacked lines in reply-judge-mixed-miskeyed.md:3, act-in-place.md:38, cant-claim-needs-probe.md:40.

## Mail
- Unanswered mail sits in the mailbox repo under repo/swlshiv-claude-settings and repo/swlshiv-claude-settings/triage: 1 and 43 messages on 2026-12-30, most from sessions on pc/ssem-dpromax16, several of them requests. None was taken.
- Mail 99dc71cdc96f: publish the page with declare_capabilities (`assets`) first.
- A Mac session reported the old page behind main's page.html; a rebuild fixes that.

## Status build
At each Status build: roadmap build.py with --live, --items-from, --status-json, then export (mail 1772b85875bd). The off-artifacts lane needs the live file's session list and landed pulls.
