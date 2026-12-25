# Concept: hook-plumbing

Built from commit b2006f9153f49ce9d4cf783d79115762b56b449b

Hook plumbing covers hook wiring, the transcript reader, the hook catalog, and judges. A record or ruling is a member when its subject is how a hook is wired (event, matcher, filter, type, input fields, exit code, hook-file install), the shared modules hook checks import, the hook catalog, or how a model judge is wired, fed, authed, batched or fails. What a judge or guard refuses goes to its own concept. Each ruling or record that governs this subject is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: hooks-share-the-transcript-reader
- record: tool-names-one-table
- record: hook-inputs-carry-token-counts
- record: hook-catalog-page
- record: catalog-cells-never-cut
- record: hook-if-filters
- record: config-watch-fast-exit
- record: start-session-not-pretooluse
- record: start-checks-after-call
- record: checks-share-the-clause-parser
- record: haiku-prompt-hooks
- record: judge-fail-alert
- record: session-title-status
- record: reply-judge-samples-never-refuses
- record: stop-guardrail-became-a-command-hook
- record: cloud-start-hooks-run-fresh
- record: install-hooks-whole
- record: guard-hooks-fail-closed
- record: ste-guard-fixes-not-nags
- record: question-reviewer-agent-hook
- record: prompt-rule-ids-have-anchors
- record: owner-feedback-inbox
- ruling: r11
- ruling: own-809-reopen-hook-card
- ruling: own-3381-a
- ruling: model-call-setup-everywhere
- ruling: model-judge-key-541b
- ruling: r38
- ruling: own-664-a-retry-each-stop
- ruling: own-665-a-cap-20
- ruling: own-666-a-check-then-mark
- ruling: guard-imports-fail-closed
- ruling: stall-watch-exceptions-180a
- ruling: watchers-log-reader-249b
- ruling: r41
- record: outsider-fixed-numbers

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 321f3c3387097b3f718a2445a617fed1159510cc

Built from records commit b2006f9153f49ce9d4cf783d79115762b56b449b

- owner, 2026-11-15T01:43:00-06:00: `"a"` — store own-3381-a, step start-session-not-pretooluse
- owner, 2026-11-14T00:12:37-06:00: `"Reopen 809. Fix: the Claude desktop app shows an "Allow Claude to start the session?" card on every mcp__ccd_session__start_session call, even in Bypass mode, because our guard hook lists that tool."` — store own-809-reopen-hook-card, step start-session-not-pretooluse
- owner, 2026-11-13T10:57:51-06:00: `"accepted pick; A: Try again at each stop"` — store own-664-a-retry-each-stop, step judge-replay-corpus
- owner, 2026-11-13T10:57:51-06:00: `"accepted pick; A: Cap at 20"` — store own-665-a-cap-20, step judge-replay-corpus
- owner, 2026-11-13T10:57:51-06:00: `"accepted pick; A: Check first, then mark"` — store own-666-a-check-then-mark, step judge-replay-corpus
- owner, 2026-11-12T11:59:00-06:00: `"we can make it a network secret and/or store the key somewhere that keeps it hidden but still callable im open to ideas if you're worried about key safety"` — store model-judge-key-541b, step model-call-auth-check
- owner, 2026-11-11T13:36:00-06:00: `"r41 yes on all; tell me how my mods and skills work ... are they even good to keep around anymore, are they under the right folders/locations; no transcript; i also frankly dont see some mods that i do see on local claude like the weather context thing"` — store r41, step decision-watch-finds-transcript
- owner, 2026-11-11T13:00:00-06:00: `"a model's meaning match, no glossary; yes on the fix !"` — store r38, step repeat-judge-never-blocks
- owner, 2026-11-10T16:00:00-06:00: `"A -- but also i kinda meant how when questions reach triage, do the pre tool question use stuff run on it just like it would when uqestions used to come in line in the chats?; runs on; /effort medium; its weird a lane can be spawned without its brief first preprovided; maybe we enforce cloud sessions to restart often mechanically based on certain conditions like certain items landing on main; yes sorry i meant reinstall not restart i agree"` — store r11, step hook-catalog-whole
- owner, 2026-11-08T03:12:00-06:00: `"Coordinator ruling, 2026-11-08 03:12 CST: "fail-open imports of reread_check and proc_env break decision install-hooks-whole; fix them". The 04:29 CST fold-in adds the precompact_handoff import."` — store guard-imports-fail-closed, step bg-tail-loses-verdict
- owner, 2026-11-06T12:19:00-06:00: `"pick a"` — store stall-watch-exceptions-180a, step watchers-plan-lanes
- owner, 2026-11-06T11:43:00-06:00: `"An API key is an option, not the first route"` — store model-call-setup-everywhere, step model-call-auth-check
- owner, 2026-11-04T07:00:00-06:00: `"Name a reader for each"` — store watchers-log-reader-249b, step watchers-plan-lanes
- record, no date: Hooks share the transcript reader, ruling text: `` The Stop hooks read the transcript through one module, `lint/_transcript.py`. `` — hooks-share-the-transcript-reader, no step
- record, no date: Each act has one name on top, and its platform parts sit one level below, ruling text: `` Owner, 16:50 CST Dec 24, 2026 (ruling `own-tool-name-translator`): "expand its scope after it solves it to have all kinds of "derived translator… `` — tool-names-one-table, no step
- record, 2026-10-13: One generated page lists every hook, judge, mod and skill, ruling text: `` `docs/catalog.md` lists every hook, judge, mod and skill. `` — hook-catalog-page, no step
- record, no date: Catalog cells are never cut, ruling text: `` The cell cap in `docs/catalog.md` sits above the longest cell, so no cell is cut. `` — catalog-cells-never-cut, no step
- record, 2026-10-21: The hook `if` field filters three hooks, by glob forms, ruling text: `Owner, 2026-10-21.` — hook-if-filters, no step
- record, no date: "Check now." — config-watch-fast-exit, no step
- record, no date: "One shared module." — config-watch-fast-exit, no step
- record, 2026-10-21: "A missing shared module." — config-watch-fast-exit, no step
- record, 2026-10-20: "First sight." — config-watch-fast-exit, no step
- record, no date: "The cause." — start-session-not-pretooluse, no step
- record, no date: "The proof." — start-session-not-pretooluse, no step
- record, 2026-12-23: "The audit." — start-session-not-pretooluse, no step
- record, no date: "The test." — start-session-not-pretooluse, no step
- record, 2026-12-04: The start checks run in the started session, ruling text: `Every started session runs two checks on itself.` — start-checks-after-call, no step
- record, 2026-11-08: Checks share the clause parser, ruling text: `` The checks that read prose by sentence and clause use one module, `lint/_clause.py`. `` — checks-share-the-clause-parser, no step
- record, 2026-10-07: Haiku prompt hooks, ruling text: `**Prompt hooks judge rules that no script can parse.** Each refuses the call when it finds a breach (owner ruling 2026-10-07).` — haiku-prompt-hooks, no step
- record, 2026-12-16: A failed judge call shows the owner one shared alert, ruling text: `Kind: build Plan: docs/decisions/judge-fail-alert.md#what-it-means (all) Home: hooks/decision_watch.py` — judge-fail-alert, no step
- record, 2026-12-13: A session title opens with a code that says whether the owner must act, then the repo and the kind of work, ruling text: `Each ruling is stated once, with its date.` — session-title-status, no step
- record, 2026-10-12: The reply judge reads every reply and never refuses, ruling text: `` The Stop reply judge is `hooks/reply_judge.py`, a command hook (owner ruling 2026-10-12), because a prompt hook cannot exit on a field in code. `` — reply-judge-samples-never-refuses, no step
- record, no date: "The script's two callers' routes." — stop-guardrail-became-a-command-hook, no step
- record, no date: "The trigger is an ACTUAL on-disk change to a protected path." — stop-guardrail-became-a-command-hook, no step
- record, no date: "Criteria." — stop-guardrail-became-a-command-hook, no step
- record, no date: "The keyword net is triage, not a verdict." — stop-guardrail-became-a-command-hook, no step
- record, no date: "The judge subprocess is isolated." — stop-guardrail-became-a-command-hook, no step
- record, no date: "The `why` field is capped, cleaned, and attributed." — stop-guardrail-became-a-command-hook, no step
- record, no date: "Per-incident, per-session cap." — stop-guardrail-became-a-command-hook, no step
- record, no date: "UNKNOWN, never silence." — stop-guardrail-became-a-command-hook, no step
- record, 2026-11-03: Cloud start hooks run the code install.sh just copied, ruling text: `` In a cloud session, `install.sh --cloud` runs the repo's startup hooks itself, after it has copied them into `~/.claude` (`START_CMDS` and `start_entry_watchdog… `` — cloud-start-hooks-run-fresh, no step
- record, 2026-10-15: An install never shows a session a half-copied hook, ruling text: `No running session judges a call with a missing, short or mixed set of hook files.` — install-hooks-whole, no step
- record, 2026-10-12: Guard hooks fail closed, ruling text: `Owner, 2026-10-12: a guard whose script or python is missing refuses the call.` — guard-hooks-fail-closed, no step
- record, 2026-10-22: No STE hook runs on a write; CI carries the lint, ruling text: `` Owner, 2026-10-22 10:10 CDT: `settings.json` wires no STE write guard (`ste_gate.py`) and no markdown sweep (`md_sweep.py`). `` — ste-guard-fixes-not-nags, no step
- record, 2026-10-22: Code, then one Opus call, reviews each question before the owner sees it, ruling text: `Owner rulings, 2026-10-22 10:18 CDT:` — question-reviewer-agent-hook, no step
- record, no date: A rule id that a prompt names must have an anchor, ruling text: `Question: does every rule id that a judge prompt names have a home anchor?` — prompt-rule-ids-have-anchors, no step
- record, no date: "Capture." — owner-feedback-inbox, no step
- record, 2026-11-01: "Notices." — owner-feedback-inbox, no step
- record, no date: "Burst." — owner-feedback-inbox, no step
- record, no date: "Jot, not solve." — owner-feedback-inbox, no step
- record, no date: "Spare items." — owner-feedback-inbox, no step
- record, 2026-10-26: "Kinds and homes." — owner-feedback-inbox, no step
- record, no date: "The guard." — owner-feedback-inbox, no step
- record, 2026-10-30: "Pages." — owner-feedback-inbox, no step
- record, 2026-11-01: "Repos." — owner-feedback-inbox, no step
- record, 2026-11-02: "Page filing." — owner-feedback-inbox, no step
- record, no date: "Page answer clears a queued send." — owner-feedback-inbox, no step
- record, 2026-11-11: "Repeats." — owner-feedback-inbox, no step
- record, 2026-11-02: "Closing an item." — owner-feedback-inbox, no step
- record, no date: "An answered question needs a reply." — owner-feedback-inbox, no step
- record, no date: "The audit hold defers the block." — owner-feedback-inbox, no step
- record, no date: "No silent loss." — owner-feedback-inbox, no step
- record, no date: "Compaction." — owner-feedback-inbox, no step
- record, 2026-12-12: Only an outsider's or the owner's number may stop or alter a run, or a self-set size limit with his cited approval, ruling text: `owner, 2026-12-12 14:10 CST: Static counts that cut a run are banned.` — outsider-fixed-numbers, no step
- unknown: record hook-inputs-carry-token-counts has no ruling section
<!-- concept-rulings:end -->
