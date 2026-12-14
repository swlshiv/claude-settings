# Concept: reports

Reports covers the report shape, the labels, and the pace numbers. It holds each ruling or record that fixes the shape, labels, lines, times or pace numbers of a session's final report, or the reply form. Each ruling or record that governs those is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: guard-remedy-not-to-owner
- record: pace-numbers-reader
- record: local-time-central
- record: reply-judge-samples-never-refuses
- record: rewrite-cite-predates-ruling
- record: mistake-means-missing-guard
- record: precompact-handoff
- ruling: own-795-a-stylisms-table
- ruling: own-800-stylisms-two-keeps
- ruling: own-807-a-stylisms-sign
- ruling: own-recovered-label-first-b
- ruling: r10
- ruling: r20
- ruling: r36
- record: clock-fill-mark-only
- record: keep-going-check-one-concept
- record: cut-lists-end-with-total
- record: page-reply-in-proportion

## Rulings

<!-- concept-rulings:begin -->
Built from store commit eca8fd9c7cef87fee18ba1d9322befc6d35e0df6

Built from records commit dfe3291aa2f521df9135e551c95f42005f91effe

- owner, 2026-11-13T22:28:32-06:00: `"A: Sign the six changes; a new lane edits the style file, with a red test first where a check cites a rule (recommended)"` — store own-807-a-stylisms-sign, step stylisms-rules-table
- owner, 2026-11-13T22:25:52-06:00: `"dont drop that - i always prefer claude to do everything that it can for me , for me, i wanna always be lazy | i disagree on: CHANGE style-press-has-link: move to the waiting-page skill; the guard stays too, i prefer links/images in line where possible"` — store own-800-stylisms-two-keeps, step stylisms-rules-table
- owner, 2026-11-13T21:39:11-06:00: `"i thought an audit was already done somewhere in a plan somewhere maybe?"` — store own-795-a-stylisms-table, step stylisms-rules-table
- owner, 2026-11-11T12:49:00-06:00: `"how much should our [agents] be allowed to just "type"; im assuming the brief kinda needs to have a line in terms of how much to talk ... keep verbiage to a minimum something like that? or it's mechanized? unsure i'm deferring to you"` — store r36, step agent-output-terse-line
- owner, 2026-11-10T17:17:00-06:00: `"I told you several earlier lane lint runs ; . They did not. Every run exited 1, and I misread my own echo exit code as the lint's; . Rule tokens-run-through-verdict is enforced by nothing on main (only quoted in a guard_stream.py remedy). (1) A ;  claim in a report or a message to a parent cites a verdict line from this session's verdict log. The report guard refuses an uncited claim, remedy"` — store r20, step pass-claim-cites-verdict
- owner, 2026-11-10T15:44:00-06:00: `"i never want my hook to have one spew out the whole thing again after -- as i fixed long ago in how the done deviations inputneeded hook works, that should be viewed as a best practice for other hooks that make you regurgitate output again; post only the corrected lines ... Never send the report again; i really dislike when the hook makes my sesison repeat everyhting and add an edit in to the output, i really want that each of these hooks/guards only adds the necessary additional text"` — store r10, step refusal-ends-short-fix-line
- Owner page answer to item 860 (choice b, widens: true), given to triage in the helper brief 11:36 CST (not read by triage in the answers record)., 2026-11-15T11:34:32-06:00, store text: Owner, page item 860 (pick-recovered-label-first-form), option b, "Accept the label-first form too": the Recovered guard in lint/report_guard.py accepts the label-first carry form as well as the bullet form. The option carried widens: true, and the owner chose it knowingly. No note. ACT COVERED: a follow-up change to the guard after PR 3456 merged (earlier today) that accepts the label-first form. Covers that guard and that act only. Lane starts are the coordinator's; triage started nothing at filing. Item owner: lane recovered-guard-remedy (session_013NEJKzx6PD7bcXBgrwfy8h) via the coordinator. Answer time 11:34:32 CST Nov 15 (2026-11-15T17:34:32Z). — store own-recovered-label-first-b, step recovered-guard-remedy
- record, 2026-11-07: A Stop refusal's steps live in this record, not in chat, ruling text: `Question: where does a Stop refusal's remedy live when the owner sees the refusal in chat?` — guard-remedy-not-to-owner, no step
- record, no date: The four pace numbers and where each is read, ruling text: `` The pace-numbers rule (`reports-batch-pace-numbers`, in the `shiv-stylisms` output style) gives four numbers after each merge, as OTHER items under Done. `` — pace-numbers-reader, no step
- record, 2026-10-12: Sessions speak times in US Central, ruling text: `Owner, 2026-10-12: a session tells the owner times in US Central (America/Chicago), DST-aware, 24-hour clock.` — local-time-central, no step
- record, 2026-10-12: The reply judge reads every reply and never refuses, ruling text: `` The Stop reply judge is `hooks/reply_judge.py`, a command hook (owner ruling 2026-10-12), because a prompt hook cannot exit on a field in code. `` — reply-judge-samples-never-refuses, no step
- record, 2026-11-01: A reply never says a record was rewritten for a ruling it predates, ruling text: `` The report guard (`lint/report_guard.py`) checks each landed turn's reply. `` — rewrite-cite-predates-ruling, no step
- record, 2026-11-06: A mistake Claude made means a guard is missing, ruling text: `Owner, 2026-11-06 11:38 CST: AI sometimes assumes it broke something by accident.` — mistake-means-missing-guard, no step
- record, 2026-11-24: Checkpoints keep the handoff current, ruling text: `Auto-compact drops detail.` — precompact-handoff, no step
- record, no date: The Central clock fill builds only the fill mark, ruling text: `The owner ruled 40a on question 40.` — clock-fill-mark-only, no step
- record, no date: Keep-going check: one concept, ruling text: `The keep-going check is one concept: a Stop check that reads a session's report and acts when the report leaves queued work unstarted.` — keep-going-check-one-concept, no step
- record, no date: A list cut for a reader ends with its total, ruling text: `Owner, 14:10 CST Dec 12, 2026: one helper cuts a list and ends it with its total, a check fails a list cut by hand, and the old places are fixed in place.` — cut-lists-end-with-total, no step
- record, no date: A reply to the owner on the page is in proportion to his comment, ruling text: `` Owner, 21:31 CST Dec 11, 2026, waiting-page chat, "approved" on option a: a model judge reads each write of a page item's `reply` beside the owner's latest comm… `` — page-reply-in-proportion, no step
<!-- concept-rulings:end -->
