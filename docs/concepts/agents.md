# Concept: agents

Agents covers a spawned agent's role, brief, standing rules, tools and model. The agent is a builder, test-author, reviewer, Explore, Plan, record-writer, designer, design reviewer or refuter. The page covers four things about it: its scope limits, what its brief must carry and what it must not, the standing rules and tools it gets, and its model and effort. Session powers are on the roles page. Process cleanup, waits and review-gate counting are on their own pages. Each ruling or record that governs those four things is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: agent-model-cap
- record: agents-get-standing-rules
- record: agent-no-remote-tools
- record: agent-powershell-tool
- record: design-agents
- record: plan-refuter
- record: plan-needs-refuter
- record: builders-cannot-edit-tests
- record: blind-briefs-use-a-template
- record: brief-claim-has-probe
- record: brief-destructive-git
- record: brief-ids-in-roster
- record: lane-brief-from-step
- record: spawn-searches-existing-builds
- record: workflow-args-shape-check
- record: scratchpad-owner
- record: scratchpad-commit-msg-owner
- record: an-agent-outside-its-home-tree-must-stop
- record: agent-worktree-discard-is-noted
- ruling: r8
- ruling: r33
- ruling: own-747-role-layout
- ruling: own-755-a-builder-by-kind
- ruling: own-756-design-reviewer-sonnet
- ruling: own-776-a-design-reviewer-lines
- ruling: own-758-b-third-try-builder-row
- ruling: own-round3-builder-sonnet
- ruling: own-r3-reviewer-sonnet-high
- ruling: refuters-all-sonnet-for-now
- ruling: challenger-page-case-against
- ruling: challenger-places-284
- ruling: refuter-is-the-glossary-word
- ruling: coordinator-spawns-refuter
- ruling: explore-veto-override
- ruling: own-761-d-task-scoped-opus
- ruling: owner-haiku-word-no-floor
- ruling: own-spawn-model-below-role-pick
- ruling: r31
- ruling: builder-test-comments
- ruling: r36
- ruling: resume-any-finished-409a
- ruling: resume-rule-wording
- ruling: reviewer-brief-blind-279
- ruling: reviewer-brief-unread-299
- ruling: keep-2886-spawn-check
- ruling: own-brief-checks-lane-a
- ruling: own-819-b-slug-or-role
- ruling: own-ids-by-harness-roster
- ruling: own-search-before-spawn
- ruling: ack-check-reads-briefs
- record: agent-tree-scratch
- record: readonly-agent-moves-no-checkout

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 1bcbbdca136fda567a23207971fe27a4ae98e964

- 2026-11-18T19:03:00-06:00, store text: `Owner ruling, chat 19:03 CST Nov 18, relayed by the consultant at 21:12 CST (word for word; triage did not read the chat).` — store owner-haiku-word-no-floor, step owner-model-word-no-floor-guard
- 2026-11-16T00:04:00-06:00, store text: `Owner, typed in the consultant's chat at 00:04 CST Nov 16, relayed by the consultant, answering page item 915: "B".` — store own-round3-builder-sonnet, step roles-third-round-builder-sonnet
- 2026-11-15T18:18:00-06:00, store text: `Owner words, 18:18 CST Nov 15 (RELAYED, verbatim as the consultant relayed them, typos kept):…` — store own-search-before-spawn, step spawn-searches-existing-builds — newer ruling: own-spawn-check-exempt-list
- 2026-11-15T13:30:00-06:00, store text: `Owner chat, verbatim 13:30 CST Nov 15, relayed by the consultant (RELAYED, not typed to triage; note the owner says "lean", so this is a lean, not a firm pick):…` — store own-ids-by-harness-roster, step session-roster-at-start
- 2026-11-15T01:21:43-06:00, store text: `Coordinator's pick, not the owner's, undoable, relayed 01:21 CST Nov 15 (lane spawn-model-below-role).` — store own-spawn-model-below-role-pick, step spawn-model-below-role
- 2026-11-14T00:21:40-06:00, store text: `Owner, saved on the waiting page 00:19 CST Nov 14 (06:19:47Z), item 819, pick b: a brief names a slug or role only; the lane looks the id up in the roster (R22 …` — store own-819-b-slug-or-role, step brief-ids-from-roster
- 2026-11-13T20:39:00-06:00, store text: `Owner 20:39 CST Nov 13, relayed by the consultant (triage did not see it): option A to the consultant's 20:37 question.` — store own-brief-checks-lane-a, step lane-lint-bg-timeout
- 2026-11-13T18:24:00-06:00, store text: `Owner 18:24 CST Nov 13, page item 776 a: edit CLAUDE.md lines 22-23 to say the design reviewer runs Sonnet high, with the model table (decision agent-model-cap)…` — store own-776-a-design-reviewer-lines, step model-layout-to-table
- 2026-11-13T14:24:00-06:00, store text: `` Owner 14:24 CST, page item 758 b: run the builder's third try (after a round 2 FAIL, brief carries `Round 3 of 3`) on the builder's own row, Sonnet, not Opus. `` — store own-758-b-third-try-builder-row, step model-layout-to-table
- 2026-11-13T14:21:00-06:00, store text: `Owner 14:21 CST Nov 13, relayed by the retrospective, on page item 761 option d: "agreed".` — store own-761-d-task-scoped-opus, step opus-ask-grants-one-spawn
- 2026-11-13T14:05:00-06:00, store text: `Owner 14:05 CST Nov 13, relayed by the retrospective, on being prompted for Opus:…` — store own-r3-reviewer-sonnet-high, step model-layout-to-table
- 2026-11-13T14:01:00-06:00, store text: `Owner 14:01 CST Nov 13, item 755 (pick-builder-effort), typed "approved on ur builder suggestoins" = option a as posted: builder effort follows the lane kind, h…` — store own-755-a-builder-by-kind, step model-layout-to-table
- 2026-11-13T14:01:00-06:00, store text: `Owner 14:01 CST Nov 13, item 756 (pick-designer-reviewer-effort): "for design reviewer move it to sonnet high".` — store own-756-design-reviewer-sonnet, step model-layout-to-table
- 2026-11-13T13:51:36-06:00, store text: `Owner 13:51 CST Nov 13, typed on the page as "none of these" on item 747 (pick-coordinator-triage-effort): coordinator sonnet high, arbiter opus medium, consult…` — store own-747-role-layout, step role-gaps-from-ranking
- 2026-11-13T12:11:00-06:00, store text: `Owner 2026-11-13 12:11 CST, page item 712 (drain-2886-keep-or-close), pick a: keep #2886 and #2693.` — store keep-2886-spawn-check, step brief-write-needs-writer
- 2026-11-12T21:59:00-06:00, store text: `Owner 21:59 CST Nov 12: An owner override lifts the Explore model veto for a spawn he names, matching rule roles-sonnet-is-the-ceiling.` — store explore-veto-override, step role-model-explore-veto-offer
- 2026-11-12T21:59:00-06:00, store text: `Owner 21:59 CST Nov 12: A builder may change a test file when the diff changes comments only, proven by the language's own parser or tokenizer.` — store builder-test-comments, step builder-test-comment-edit
- 2026-11-12T15:22:18-06:00, store text: `Owner page save, 15:22 CST Nov 12, item 644 (pick-check-briefs-too), pick b: the check that a pick acknowledges a past ruling also reads lane briefs and agent m…` — store ack-check-reads-briefs, step pick-ack-past-ruling
- 2026-11-12T09:18:00-06:00, store text: `Coordinator, 09:18 CST Nov 12 (not an owner ruling): 409 a's own words first ("Resume a finished agent by name, unless its worktree is gone."), then the guard's…` — store resume-rule-wording, step record-after-each-round
- 2026-11-11T12:49:00-06:00, store text: `**R36.` — store r36, step agent-output-terse-line
- 2026-11-11T11:09:00-06:00, store text: `**R33.` — store r33, step model-table-one-home
- 2026-11-11T11:02:00-06:00, store text: `**R31.` — store r31, step merge-conflict-mixed-roles
- 2026-11-10T15:44:00-06:00, store text: `**R8.** Owner 15:44 CST Nov 10: "on #1 -- A seems best".` — store r8, step model-table-one-home
- 2026-11-09T13:09:33-06:00, store text: `Owner 2026-11-09 13:09 CST, page item 460 (coordinator-refuter-spawn), pick a: add the refuter in #2123.` — store coordinator-spawns-refuter, step coordinator-refuter-spawn
- 2026-11-08T06:11:00-06:00, store text: `Owner, page item 409 (resume-any-finished-agent), pick a at 06:11 CST Nov 8: rule roles-resume-by-name reads…` — store resume-any-finished-409a, step resume-finished-reviewer-no-tree
- 2026-11-06T15:24:00-06:00, store text: `Owner, page item 299 (reviewer-brief-unread), no letter picked (choice none) at 15:24 CST Nov 6, note:…` — store reviewer-brief-unread-299, step reviewer-brief-blind
- 2026-11-06T13:59:40-06:00, store text: `Owner page answer to item 289 (debate-model-tiers), 2026-11-06 13:59 CST, choice none with note: "for now let's do sonnet for all".` — store refuters-all-sonnet-for-now, step challenger-page-against
- 2026-11-06T13:08:48-06:00, store text: `Owner page answer to item 284 (challenger-more-places), 2026-11-06 13:08 CST: picks a, b and c. (a) a blind Sonnet writes the best case against the pick on each…` — store challenger-page-case-against, step challenger-page-against
- 2026-11-06T13:08:48-06:00, store text: `Owner page answer to item 282 (debate-glossary-word), 2026-11-06 13:08 CST: pick b, "refuter" (options were challenger, refuter, devil's advocate).` — store refuter-is-the-glossary-word, step debate-glossary-word
- 2026-11-06T13:08:00-06:00, store text: `Owner, page item 284 (challenger-more-places), picks a, b and c at 13:08 CST Nov 6: a, best case against the pick; b, check ruling-based skips (a Sonnet confirm…` — store challenger-places-284, step check-line-reader
- 2026-11-06T12:43:00-06:00, store text: `Owner, page item 279 (debate-adopt), picks a, b and d at 12:43 CST Nov 6: a, blind reviewer brief; b, replay cases for each judge; d, blind plan refuter (c, gua…` — store reviewer-brief-blind-279, step reviewer-brief-blind
- record, 2026-10-26: Agent model cap, ruling text: `Each agent role runs the model and effort of its row in the table below.` — agent-model-cap, no step
- record, 2026-10-12: Every spawned agent gets the standing rules at start, ruling text: `Owner, 2026-10-12: a SubagentStart hook injects the standing rules, so a brief need not retype them.` — agents-get-standing-rules, no step
- record, no date: Which tools an agent may call, ruling text: `An agent never starts, messages, tags or archives a session.` — agent-no-remote-tools, no step
- record, no date: An agent runs PowerShell with the PowerShell tool, ruling text: `With Claude Code's PowerShell tool.` — agent-powershell-tool, no step
- record, 2026-11-04: Design agents, ruling text: `Owner, 2026-11-04 07:56 CST (Cockpit item 204 a): the design reviewer runs beside review round 1, on the first built head, so design fixes ride the normal revie…` — design-agents, no step
- record, 2026-11-06: A plan gets a refuter, ruling text: `Owner, 2026-11-06 12:43 CST, waiting-page item 279, pick d.` — plan-refuter, no step
- record, 2026-11-06: Records in the plans home need a refuter line, ruling text: `Ruling: coordinator, 2026-11-06 12:37 CST, pick a.` — plan-needs-refuter, no step
- record, 2026-11-01: Builders cannot edit tests, ruling text: `A builder that cannot pass a test must not delete, skip or rewrite it.` — builders-cannot-edit-tests, no step
- record, 2026-10-26: A blind design brief is built from a template, ruling text: `Owner, 2026-10-26 22:58 CDT, on the mailaudit Duo mockups: "not a single one of them tried to break the mold".` — blind-briefs-use-a-template, no step
- record, 2026-11-07: A brief's claim about main carries the probe that showed it, ruling text: `` Rule `brief-claim-has-probe` in `hooks/guard_brief.py` refuses an Agent or Task brief to a builder or a test-author that claims what main passes or refuses for … `` — brief-claim-has-probe, no step
- record, 2026-11-08: A spawn brief never orders a working-tree discard, ruling text: `` Rule `brief-destructive-git` in `hooks/guard_brief.py` refuses an Agent, Task or Workflow spawn to a writing role whose brief orders a working-tree discard (rul… `` — brief-destructive-git, no step
- record, 2026-11-13: A brief names a slug or a role, never a session id; every session knows the right ids from the harness, ruling text: `` Two rules in `hooks/guard.py` keep a hand-typed session id out of a message. `` — brief-ids-in-roster, no step
- record, 2026-11-13: Target scope: every agent brief is built from its step and checked against the step's rulings, ruling text: `Owner, 2026-11-13 13:37 CST (step brief-from-step, the roadmap step that builds the brief tool).` — lane-brief-from-step, no step
- record, 2026-11-15: A spawn names the prior work it searched, unless exempt or blind, ruling text: `` Rule `spawn-searches-existing-builds` (the search-before-spawn rule), checked by `hooks/guard_brief.py` `spawn_search_check`, refuses a spawn whose brief has no… `` — spawn-searches-existing-builds, no step
- record, 2026-11-10: A Workflow call never runs with a placeholder as its args, ruling text: `` The guard refuses a `Workflow` call whose `args` is a placeholder (rule `workflow-args-shape-check`). `` — workflow-args-shape-check, no step
- record, 2026-11-23: An agent runs only its own read copy of a scratchpad file, and never overwrites another agent's, ruling text: `` The rule `scratchpad-owner` in `hooks/guard.py` refuses when an agent runs a scratchpad file that another agent of its session wrote, writes over it, removes it… `` — scratchpad-owner, no step
- record, no date: An agent commits the message it wrote itself, never a file from the shared scratchpad, ruling text: `` The guard refuses a `git commit` from an agent's call when a `-F` or `--file` message file (not `-`) resolves, by real path, into any session's scratchpad. `` — scratchpad-commit-msg-owner, no step
- record, 2026-09-06: An agent outside its home tree must stop, ruling text: `Each session writes only inside its own checkout.` — an-agent-outside-its-home-tree-must-stop, no step
- record, 2026-10-03: A discard or remove in a worktree, ruling text: `` Owner rulings: 2026-10-03 (the agent-owned worktree), 2026-10-11 ("Allow per-file", the untracked link), 2026-10-17 11:40 CDT (the per-file allow outside `.clau… `` — agent-worktree-discard-is-noted, no step
- record, no date: An agent's scratch files go in the scratchpad, never in a git folder, ruling text: `Owner, 22:49 CST Dec 2, 2026 (gripe fix, item 1 of 62a): refuse the write, and point the agent to the session scratchpad.` — agent-tree-scratch, no step
- record, no date: A read-only agent moves no checkout it does not own, ruling text: `` Rule `readonly-shell-write` in `hooks/guard_readonly.py` also refuses a git verb that changes files or a branch, run by a read-only agent in a folder it did not… `` — readonly-agent-moves-no-checkout, no step
<!-- concept-rulings:end -->
