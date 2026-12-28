# Concept: install-stable

Built from commit b641edd448be8c19bacea36dc2fb4c56c0e29929

Install-stable covers install, the stable branch, and pins. It says how a session gets claude-settings onto a machine and keeps it fresh, which commit it follows (stable or main), and how tool, action and version pins are set and kept in step. Each ruling or record that governs those things is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: stable-branch
- record: stable-fallback-warn
- record: merge-reinstalls-from-main
- record: stale-install-cost
- record: fast-forward-clean-start
- record: follow-main-checkouts
- record: install-hooks-whole
- record: install-manifest-prunes
- record: install-refuses-linked-tree
- record: copy-mode-overwrites-no-backup
- record: cloud-start-hooks-run-fresh
- record: install-sh-stays-off-windows
- record: post-merge-hook-is-a-fallback
- record: mods-install-via-marketplace
- record: cloud-mods-before-launch
- record: tool-pins
- record: action-pins-follow-sessions
- record: ci-pins-newest-interpreter
- record: dependabot-security-only
- record: config-lands-after-its-reader
- ruling: stable-follows-main-every-merge
- ruling: point-everyone-at-main
- ruling: own-771-b-not-yet
- ruling: own-720-b-d499-d833-stay
- ruling: own-reinstall-allow-a
- ruling: own-reinstall-no-review
- ruling: own-reinstall-backoff-b
- ruling: own-ls-remote-per-prompt-a
- ruling: coordinator-drop-pin-by-sha-followups
- ruling: lane-lint-follows-pins
- ruling: own-727-a-pin-tree-drop-pinned
- ruling: own-834-b-pins-newest-passing
- ruling: own-degen-dependabot-cooldown-keep
- ruling: r11
- ruling: r42
- ruling: r44
- record: all-jobs-passed-pins-stable

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 20732f0e6ef26625a3a7f0f1d1ea967b2a46cfab

Built from records commit b641edd448be8c19bacea36dc2fb4c56c0e29929

- owner, 2026-11-16T12:59:00-06:00: `"Just keep stable matching main for now then if that's easiest / Probably is easiest; Like keep that as a match every time main merges stable goes ahead too"` — store stable-follows-main-every-merge, step github-billing-blocks-ci
- owner, 2026-11-16T12:52:00-06:00: `"We should point everyone at main rather htan stable temporarily for this time."` — store point-everyone-at-main, step github-billing-blocks-ci
- owner, 2026-11-15T11:33:40-06:00: `"b"` — store own-reinstall-backoff-b, step merge-mail-refreshes-sessions
- owner, 2026-11-15T11:33:40-06:00: `"a"` — store own-ls-remote-per-prompt-a, step merge-mail-refreshes-sessions
- owner, 2026-11-15T08:43:00-06:00: `"Degen dependabot cooldown: keep."` — store own-degen-dependabot-cooldown-keep, step degen-pins-newest
- owner, 2026-11-13T20:16:00-06:00: `"My sessions shudda known better the rignt answer is obviously a: add an allow rule for exactly the reinstall command."` — store own-reinstall-allow-a, step reinstall-from-stable-allow
- owner, 2026-11-13T20:15:00-06:00: `"all sessions, now, insta merged to main no review needed"` — store own-reinstall-no-review, step reinstall-from-stable-allow
- owner, 2026-11-13T19:58:00-06:00: `"Not yet"` — store own-771-b-not-yet, step stable-ruleset-protect-test
- owner, 2026-11-13T18:24:00-06:00: `"b"` — store own-720-b-d499-d833-stay, step child-repo-gap
- owner, 2026-11-13T11:53:55-06:00: `"change child repos too"` — store lane-lint-follows-pins, step lane-lint-runs-local-tools
- owner, 2026-11-11T14:05:00-06:00: `"on r44 yea agreed A build all 3; i don't want it to be that the repoos like Q_max have adopted a ton of old rules and they just stick in them and claude-settings comes and is unable to bring that lift immediately; audits feel more like one-timey than they are mechanical ... i'd allow for example one quick scan of a part of q_max"` — store r44, step child-repo-gap
- owner, 2026-11-11T13:39:00-06:00: `"a report is still just a report yanno that's something for me to read rather than something to act upon; Redesigning source control at Anthropic; A proper merge queue, for example, doesn't make much sense at agent scale; lanes compete more for the machine isn't a real problem on cloud sessions where each spawns its own machine right? and then it is true for local machines though (which is why we have load brakes for local right; r42 part 2: i'm pretty open to this radical approach -- A; A seems fine; none of the child repos are running rihgt now -- so if that makes A easier to do right now tha"` — store r42, step merge-flow-after-anthropic
- owner, 2026-11-10T16:00:00-06:00: `"A -- but also i kinda meant how when questions reach triage, do the pre tool question use stuff run on it just like it would when uqestions used to come in line in the chats?; runs on; /effort medium; its weird a lane can be spawned without its brief first preprovided; maybe we enforce cloud sessions to restart often mechanically based on certain conditions like certain items landing on main; yes sorry i meant reinstall not restart i agree"` — store r11, step hook-catalog-whole
- Coordinator message to triage 8, 00:13 CST Nov 16; filed by triage 8, 2026-11-16T00:13:00-06:00, store text: Coordinator pick a, 00:13 CST Nov 16, answering triage 8's flag: drop the mailaudit and q_max pin-by-SHA follow-ups. Step child-ci-actions-follow-stable cites the owner's R44 A (14:05 CST Nov 11, "yea agreed A build all 3"): @stable is the ruled form for child repos, and the line in decision push-skip-on-proven-tree that says child repos pin by SHA is the stale text that step push-skip-text-says-stable fixes. mailaudit's @stable pins and its tests 3a and 3c match the ruling. Not owner-typed; undoable. — store coordinator-drop-pin-by-sha-followups, step push-skip-text-says-stable
- waiting/answers/pick-1938-pin-design.json (2026-11-15T17:57:48Z = 11:57:48 CST Nov 15, choice a, optionId archive, no note). Owner; filed by triage., 2026-11-15T11:57:48-06:00, store text: Owner, page item 727 (pick-1938-pin-design), option a "Keep `pin_tree`, port the per-step pins onto it, drop `--pinned` (coordinator's pick)", saved 11:57:48 CST Nov 15: ste-lint under --lint runs the pinned copy through main's `pin_tree` (a git archive); PR #1938's worktree machinery, signal cleanup and dead-run sweep are not used; the `--pinned` flag set by merge's ready check is dropped. The item text adds, from the retrospective (12:15 CST Nov 13, undoable): `pin_tree` first resolves a moving ref (the stable branch CI uses) to its commit, then archives it; the lane keeps exit 3 on a stale pin and compares to the stable branch head when it resolves. The owner did not veto those additions. Covers the act a names, no variant. — store own-727-a-pin-tree-drop-pinned, step lane-lint-runs-local-tools
- waiting/answers/pick-pin-audit-cooldown.json (00:37:37Z Nov 15 = 18:37:37 CST Nov 14, choice b, optionId newest-passing, no note). Owner., 2026-11-14T18:37:37-06:00, store text: Owner, page item 834 (pick-pin-audit-cooldown), option b, saved on the page at 18:37 CST Nov 14 with no note: a lane keeps taking the newest version that passes its checks, as degen #704 did, with no new waiting period (root rule verification-newest-that-passes). Option a (a lane skips any version under 7 days old) is not chosen. The `cooldown: default-days: 7` in degen's .github/dependabot.yml binds dependabot's own PRs only (runner 11's read, unchecked by triage). The ruling covers pin audits by a lane; it adds no waiting period and edits no rule. It does not say whether the dependabot setting itself should stay; that is degen's own file. Nothing waited on this item: #704 needs no change for it. — store own-834-b-pins-newest-passing, step degen-pins-newest
- record, 2026-11-12: Installers and the merge tool fall back to main when stable is missing, ruling text: `Orchestrator pick, not an owner ruling, recorded 2026-11-12 15:27 CST under R42 part 2.` — stable-fallback-warn, no step
- record, 2026-10-15: Each merge reinstalls from the main checkout, ruling text: `` The links in `~/.claude` point at one pinned checkout. `` — merge-reinstalls-from-main, no step
- record, 2026-11-17: The stale-install check reads no origin on a prompt, ruling text: `A cloud prompt makes no network call (owner, 2026-11-17 09:34 CST).` — stale-install-cost, no step
- record, 2026-11-12: A session fast-forwards its own clean checkout to origin/main, ruling text: `Owner, 2026-11-12 21:59 CST: at session start, a session fast-forwards its own clean checkout to origin/main.` — fast-forward-clean-start, no step
- record, no date: A listed checkout follows origin/main and runs that repo's after-main, ruling text: `Owner, 14:22 CST Dec 27, 2026, relayed by his Mac session: "Have that be mechanized if possible please".` — follow-main-checkouts, no step
- record, 2026-10-15: An install never shows a session a half-copied hook, ruling text: `No running session judges a call with a missing, short or mixed set of hook files.` — install-hooks-whole, no step
- record, 2026-11-01: An install removes only what it recorded, ruling text: `Coordinator brief, lane install-drops-retired-files (2026-11-01): each install removes a file it landed earlier that main no longer ships.` — install-manifest-prunes, no step
- record, 2026-10-15: The installer refuses a linked worktree, except the live pin, ruling text: `The installer refuses a linked worktree.` — install-refuses-linked-tree, no step
- record, no date: Copy mode overwrites and keeps no backup, ruling text: `Owner: in copy mode, an installer overwrites its own old copy and keeps no backup.` — copy-mode-overwrites-no-backup, no step
- record, 2026-11-03: Cloud start hooks run the code install.sh just copied, ruling text: `` In a cloud session, `install.sh --cloud` runs the repo's startup hooks itself, after it has copied them into `~/.claude` (`START_CMDS` and `start_entry_watchdog… `` — cloud-start-hooks-run-fresh, no step
- record, 2026-12-15: install.sh is the one installer on every platform, ruling text: `owner, 2026-12-15 11:12 CST: install.sh is the one installer on every platform: Mac, Linux, cloud and Windows, with no post-merge hook.` — install-sh-stays-off-windows, no step
- record, 2026-12-15: No installer writes a post-merge hook, ruling text: `` owner, 2026-12-15 11:12 CST: no installer writes a git post-merge hook. install.sh is the one installer on every platform (decision `install-sh-stays-off-window… `` — post-merge-hook-is-a-fallback, no step
- record, no date: Mods install from the claude-settings GitHub marketplace, with no installer step, ruling text: `` The shared `settings.json` declares one marketplace, `claude-settings`, from the GitHub repo `swlshiv/claude-settings`, with `autoUpdate` set to true. `` — mods-install-via-marketplace, no step
- record, 2026-12-24: A cloud session waits for its mods before the first turn, ruling text: `Owner, 2026-12-24, the brief of step cloud-mods-before-launch:…` — cloud-mods-before-launch, no step
- record, 2026-11-25: A repo states each tool's version once; its CI and its machines match it, ruling text: `Owner, 2026-11-25, typed in the consultant's chat unless said:` — tool-pins, no step
- record, 2026-10-26: CI pins of claude-settings actions, ruling text: `Owner, 2026-10-26 (gripe on the degen Duo batch): "doesn't this just mean CI is old? why would we conform".` — action-pins-follow-sessions, no step
- record, 2026-11-24: CI pins the newest Python that passes its checks, ruling text: `Owner, 2026-11-24 20:38 CST, typed in the consultant's chat, agreeing to the pick "CI pins the newest Python that passes its checks":` — ci-pins-newest-interpreter, no step
- record, 2026-10-16: Dependabot runs security updates only, ruling text: `Owner, 2026-10-16: security updates only.` — dependabot-security-only, no step
- record, no date: A merge config change that needs new tool code lands in two pull requests, ruling text: `A pull request may change the merge config alone when the merge tool on the stable branch already reads each value and key it adds.` — config-lands-after-its-reader, no step
- record, no date: The all-jobs-passed action pins `@stable`, ruling text: `Typed in the Sim Manager's chat, Dec 3 2026:` — all-jobs-passed-pins-stable, no step
- unknown: record stable-branch has no ruling section
<!-- concept-rulings:end -->
