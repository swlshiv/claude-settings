# Concept: child-repos

Built from commit 25fac6502a87231c9d14d8cf21f3ac97df5c9b62

Child repos covers what child repos inherit from claude-settings and how they sync. Each member says what a child repo's tree or CI must hold, or how a child departs from or catches up to claude-settings. A ruling that only names a child is not a member. Each ruling or record that governs this is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: child-cites-not-copies
- record: compliance-defined
- record: compliance-scope
- record: child-list
- record: session-tiers
- record: one-layout-every-repo
- record: repo-kind-and-caution
- record: uniform-over-variants
- record: same-check-kinds
- record: opt-in-ci-templates-composite
- record: all-repos-switch-together
- record: action-pins-follow-sessions
- record: one-shared-record-stamp
- record: private-repos-no-ci
- record: strict-run
- record: shared-savings-mandate
- record: worktree-setup-is-per-repo
- record: merge-practices
- ruling: r44
- ruling: r44-child-fix-lanes-scope
- ruling: r17
- ruling: r64
- ruling: own-720-b-d499-d833-stay
- ruling: ow-01-r42-part-2-the-mer
- ruling: own-820-c-five-repos
- ruling: own-821-a
- ruling: own-degen-home-switch-now
- ruling: own-act6-draft-prs-when-green
- ruling: own-web-merge-3564-child-repos
- ruling: own-ios-adblock-no-red-main-exemption
- ruling: coordinator-drop-pin-by-sha-followups
- ruling: lane-lint-follows-pins
- ruling: billing-drop-private-jobs
- ruling: r29

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 99c194d92f56300122255a5acb4f803838ed2fdc

Built from records commit 25fac6502a87231c9d14d8cf21f3ac97df5c9b62

- owner, 2026-11-16T11:20:00-06:00: `"was billing working for a bit and then it stopped? im convinced billing is just bugged ongithub. literally just drop any and all private runner jobs that could cost money and merge without it - see that change through to the end and land it. mandatory."` — store billing-drop-private-jobs, step github-billing-blocks-ci
- owner, 2026-11-15T19:23:00-06:00: `"ok ill do that press. and then this means things land faster yea? have the child repos batch runner implement it for them too then too"` — store own-web-merge-3564-child-repos, step merge-on-lint-pass-child-repos
- owner, 2026-11-15T11:03:00-06:00: `` "ios-adblock red-main exemption: none, so `git-red-main-reverts` holds." `` — store own-ios-adblock-no-red-main-exemption, step child-repos-decision-claude-md-gap
- owner, 2026-11-14T02:36:00-06:00: `"A is fine"` — store own-821-a, step tci-11-qmax-shards
- owner, 2026-11-14T00:21:40-06:00: `"C: Extend it to all five repos now (recommended by the consultant)"` — store own-820-c-five-repos, step mutation-report-child-adoption
- owner, 2026-11-13T22:13:32-06:00: `"ya switch degen now (and home repo too)"` — store own-degen-home-switch-now, step merge-flow-after-anthropic
- owner, 2026-11-13T18:24:00-06:00: `"b"` — store own-720-b-d499-d833-stay, step child-repo-gap
- owner, 2026-11-13T16:10:28-06:00: `"if main gets green then it can already open the draft pr"` — store own-act6-draft-prs-when-green, step merge-flow-after-anthropic
- owner, 2026-11-13T11:53:55-06:00: `"change child repos too"` — store lane-lint-follows-pins, step lane-lint-runs-local-tools
- owner, 2026-11-12T16:01:00-06:00: `"just update the ci-hygiene skill for now, ill bring other repos in compliance only if there's free time on the runners"` — store r64, step ci-hygiene-once-per-batch
- owner, 2026-11-11T14:05:00-06:00: `"on r44 yea agreed A build all 3; i don't want it to be that the repoos like Q_max have adopted a ton of old rules and they just stick in them and claude-settings comes and is unable to bring that lift immediately; audits feel more like one-timey than they are mechanical ... i'd allow for example one quick scan of a part of q_max"` — store r44, step child-repo-gap
- owner, 2026-11-11T14:05:00-06:00: `"not recorded (coordinator relay)"` — store r44-child-fix-lanes-scope, step child-repo-gap
- owner, 2026-11-11T10:22:00-06:00: `"it would be optimal if something identified shared savings opportunities like this in a sense across my repos retroactively and proactively;  (file it after R28's deeper audit). Today lint/find_copies.py finds only word-for-word copies of this repo's files, and only in the compliance check; the plan refuter reads only its own repo. 1. Looking back: at each compliance check, a meaning match finds the same job built twice across repos. Each find goes to this repo's triage as a candidate for one shared home. 2. Looking ahead: the plan refuter asks"` — store r29, step shared-job-finder
- owner, 2026-11-10T16:25:00-06:00: `"repos that have no CI need to get an easy exemption so that they can still call claude-settings but basically things that need CI don't pertain to them -- how can that become a thing?; this is approved and sounds better than allowing no ci"` — store r17, step no-ci-starter
- Coordinator message to triage 8, 00:13 CST Nov 16; filed by triage 8, 2026-11-16T00:13:00-06:00, store text: Coordinator pick a, 00:13 CST Nov 16, answering triage 8's flag: drop the mailaudit and q_max pin-by-SHA follow-ups. Step child-ci-actions-follow-stable cites the owner's R44 A (14:05 CST Nov 11, "yea agreed A build all 3"): @stable is the ruled form for child repos, and the line in decision push-skip-on-proven-tree that says child repos pin by SHA is the stale text that step push-skip-text-says-stable fixes. mailaudit's @stable pins and its tests 3a and 3c match the ruling. Not owner-typed; undoable. — store coordinator-drop-pin-by-sha-followups, step push-skip-text-says-stable
- plans/owner-rulings-2026-11-12.md@roadmap, bullet 1, 2026-11-12T09:42:00-06:00, store text: Q1, 09:42 CST: option a. All repos, the child repos too, switch to per-lane merge together; each child repo — store ow-01-r42-part-2-the-mer
- record, 2026-11-02: A child repo names a claude-settings record and never copies it, ruling text: `Owner, 2026-11-02 10:41 CST, ruling fb-1041-2 ("Stop rule churn and drift in the other repos"):` — child-cites-not-copies, no step
- record, 2026-10-31: A claude-settings rule wins over a child repo's text, ruling text: `Owner, 2026-10-31 15:04 CDT, waiting-page item 104: a claude-settings rule wins over a child repo's text on the same question, unless that text names the rule a…` — compliance-defined, no step
- record, 2026-12-21: The compliance check covers everything claude-settings makes or does, ruling text: `No check proves that every one of these holds.` — compliance-scope, no step
- record, no date: The child list is one file, read only through its reader, and holds names only, ruling text: `` Owner ruling, 14:27 CST, Nov 25, 2026, relayed by the coordinator: `private repo names and ids may appear in this public repo`. `` — child-list, no step
- record, 2026-11-02: "Child repos." — session-tiers, no step
- record, 2026-11-10: "Session roles" — session-tiers, no step
- record, 2026-11-10: "Plain names" — session-tiers, no step
- record, 2026-11-10: "Rounds are numbered by the review they answer" — session-tiers, no step
- record, 2026-11-10: "Roles are hats" — session-tiers, no step
- record, 2026-10-30: "A coordinator in another repo" — session-tiers, no step
- record, 2026-12-25: "Load off the banchi local session" — session-tiers, no step
- record, 2026-11-02: "Where a ruling lands." — session-tiers, no step
- record, no date: "Who starts which session" — session-tiers, no step
- record, 2026-10-29: "Compaction of standing sessions" — session-tiers, no step
- record, no date: "No coordinator succession" — session-tiers, no step
- record, no date: "Coordinator." — session-tiers, no step
- record, 2026-11-24: "Triage." — session-tiers, no step
- record, 2026-10-31: "A fork's own page and record branch" — session-tiers, no step
- record, 2026-10-31: "First triage makes the page" — session-tiers, no step
- record, 2026-11-03: "Lane." — session-tiers, no step
- record, 2026-11-08: "Lane model" — session-tiers, no step
- record, 2026-12-21: "Lane start and effort" — session-tiers, no step
- record, 2026-11-25: "Overlapping files." — session-tiers, no step
- record, 2026-11-03: "Merge duties" — session-tiers, no step
- record, 2026-11-13: "Rolling combine train" — session-tiers, no step
- record, 2026-11-20: "Merge alone or combine, by the situation" — session-tiers, no step
- record, 2026-10-29: "Arbiter" — session-tiers, no step
- record, 2026-10-29: "Merge grant" — session-tiers, no step
- record, 2026-11-02: "Lane the owner starts." — session-tiers, no step
- record, 2026-11-02: "Who started a session decides its merge path" — session-tiers, no step
- record, 2026-11-02: "A coordinator starts lanes" — session-tiers, no step
- record, 2026-11-12: "A lane's handoff" — session-tiers, no step
- record, no date: "Wrong session." — session-tiers, no step
- record, 2026-11-15: "Delegation duties" — session-tiers, no step
- record, 2026-12-22: "Role text in a brief" — session-tiers, no step
- record, 2026-11-10: "Work follows size" — session-tiers, no step
- record, 2026-11-16: "A spawner builds what the owner asks, and lands it on main" — session-tiers, no step
- record, 2026-11-10: "The owner talks in two places" — session-tiers, no step
- record, 2026-10-29: "Triage feeds the lanes" — session-tiers, no step
- record, 2026-10-29: "No owner step for work he signed off" — session-tiers, no step
- record, 2026-10-29: "Opus grants live on the roadmap step" — session-tiers, no step
- record, no date: "Role lease for the cloud merge role, option 96b" — session-tiers, no step
- record, no date: "Option 104b, the safety hole" — session-tiers, no step
- record, 2026-10-29: "Coordinator or batch runner" — session-tiers, no step
- record, 2026-10-30: "Trust card" — session-tiers, no step
- record, 2026-11-02: "Lane closes after records" — session-tiers, no step
- record, 2026-11-03: "Lane one topic" — session-tiers, no step
- record, 2026-11-08: "Lane step dup" — session-tiers, no step
- record, 2026-10-22: One layout for every repo, ruling text: `Every repo keeps each kind of file in the same place.` — one-layout-every-repo, no step
- record, 2026-10-27: A repo names its app kind and its caution level, ruling text: `Owner, 2026-10-27 00:30 and 00:31 CDT, roadmap step c115: about 1 in 5 home sessions refuse to log in to the owner's own Home Assistant or KEF speakers.` — repo-kind-and-caution, no step
- record, 2026-10-27: A repo matches a shared format; the shared tool never grows a second form, ruling text: `Owner, 2026-10-27 12:51 CDT, topic t18 (one home, then variants): when a repo differs from a shared format, the repo changes to match it.` — uniform-over-variants, no step
- record, 2026-10-30: Every repo runs the same kinds of checks, ruling text: `Owner, 2026-10-30 15:03 CDT, waiting item 87: every owner repo runs the same kinds of checks, judged by the same outcomes.` — same-check-kinds, no step
- record, 2026-08-29: Opt-in CI templates are composite actions, ruling text: `` Ten templates any repo can adopt live in one home and one shape: a composite action under `actions/<name>/`, or a plain file where the template is no CI step. `` — opt-in-ci-templates-composite, no step
- record, 2026-12-16: Every child repo uses per-lane merge, ruling text: `Owner, 2026-12-16 21:01 CST, typed in chat: "the cutover shouldn't be at thing get rid of it all repos should be good ... its super stale get rid of it please".` — all-repos-switch-together, no step
- record, 2026-10-26: CI pins of claude-settings actions, ruling text: `Owner, 2026-10-26 (gripe on the degen Duo batch): "doesn't this just mean CI is old? why would we conform".` — action-pins-follow-sessions, no step
- record, no date: One shared parser, not four claim tools, ruling text: `One shared parser in claude-settings numbers every repo's records, in two shapes: the number in frontmatter, or in frontmatter and the filename.` — one-shared-record-stamp, no step
- record, 2026-11-28: How CI works in a private (paid) repo, ruling text: `This record says how CI works in a private (paid) repo.` — private-repos-no-ci, no step
- record, no date: Shared savings: the owner's mandate in his words, ruling text: `The owner confirmed the summary this outline comes from.` — shared-savings-mandate, no step
- record, 2026-12-22: Session setup is one shared command, and each repo builds on it, ruling text: `Owner, 2026-12-22 23:08 CST (relayed): a repo's worktree setup "should've just pointed to claude-settings for this".` — worktree-setup-is-per-repo, no step
- record, 2026-11-06: Merging practices that held up in more than one repo, ruling text: `` Owner, page item 150, pick a, 2026-11-06 12:58 CST ("Build the small proof"): decision `test-practices` stays the testing chapter. `` — merge-practices, no step
- unknown: record strict-run has no ruling section
<!-- concept-rulings:end -->
