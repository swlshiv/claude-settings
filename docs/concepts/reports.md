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

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 260cf0a6d07a14137e7c14e02d70b5205a504aa3

- 2026-11-15T11:34:32-06:00, store text: `Owner, page item 860 (pick-recovered-label-first-form), option b, "Accept the label-first form too": the Recovered guard in lint/report_guard.py accepts the lab…` — store own-recovered-label-first-b, step recovered-guard-remedy
- 2026-11-13T22:28:32-06:00, store text: `Owner, saved on the waiting page 22:28 CST Nov 13, item 807, pick a: sign the six changes to the reply-style rules; a new lane edits output-styles/shiv-stylisms…` — store own-807-a-stylisms-sign, step stylisms-rules-table
- 2026-11-13T22:25:52-06:00, store text: `Owner, saved on the waiting page 22:24 CST Nov 13, item 800, "none of these" with a note. (1) Keep style-offer-screen-takeover, not drop:…` — store own-800-stylisms-two-keeps, step stylisms-rules-table
- 2026-11-13T21:39:11-06:00, store text: `Owner 21:39 CST Nov 13, page item 795, choice a: have a lane draft a table first, each rule with keep, change or drop, the evidence, and a recommendation.` — store own-795-a-stylisms-table, step stylisms-rules-table
- 2026-11-11T12:49:00-06:00, store text: `**R36.` — store r36, step agent-output-terse-line
- 2026-11-10T17:17:00-06:00, store text: `**R20.` — store r20, step pass-claim-cites-verdict
- 2026-11-10T15:44:00-06:00, store text: `**R10.** Owner 15:44 CST Nov 10:…` — store r10, step refusal-ends-short-fix-line
- record, 2026-11-07: A Stop refusal's steps live in this record, not in chat, ruling text: `Question: where does a Stop refusal's remedy live when the owner sees the refusal in chat?` — guard-remedy-not-to-owner, no step
- record, no date: Pace numbers two and three come from the session transcript, ruling text: `` Numbers two and three of the pace-numbers rule (`reports-batch-pace-numbers`, root CLAUDE.md) come from the session transcript. `lint/pace_numbers.py` reads the… `` — pace-numbers-reader, no step
- record, 2026-10-12: Sessions speak times in US Central, ruling text: `Owner, 2026-10-12: a session tells the owner times in US Central (America/Chicago), DST-aware, 24-hour clock.` — local-time-central, no step
- record, 2026-10-12: The reply judge reads every reply and never refuses, ruling text: `` The Stop reply judge is `hooks/reply_judge.py`, a command hook (owner ruling 2026-10-12), because a prompt hook cannot exit on a field in code. `` — reply-judge-samples-never-refuses, no step
- record, 2026-11-01: A reply never says a record was rewritten for a ruling it predates, ruling text: `` The report guard (`lint/report_guard.py`) checks each landed turn's reply. `` — rewrite-cite-predates-ruling, no step
- record, 2026-11-06: A mistake Claude made means a guard is missing, ruling text: `Owner, 2026-11-06 11:38 CST: AI sometimes assumes it broke something by accident.` — mistake-means-missing-guard, no step
- record, 2026-11-24: Checkpoints keep the handoff current, ruling text: `Auto-compact drops detail.` — precompact-handoff, no step
- record, no date: The Central clock fill builds only the fill mark, ruling text: `The owner ruled 40a on question 40.` — clock-fill-mark-only, no step
- record, no date: Keep-going check: one concept, ruling text: `The keep-going check is one concept: a Stop check that reads a session's report and acts when the report leaves queued work unstarted.` — keep-going-check-one-concept, no step
<!-- concept-rulings:end -->
