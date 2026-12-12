# Concept: install-stable

Install-stable covers install, the stable branch, and pins. It says how a session gets claude-settings onto a machine and keeps it fresh, which commit it follows (stable or main), and how tool, action and version pins are set and kept in step. Each ruling or record that governs those things is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: stable-branch
- record: stable-fallback-warn
- record: merge-reinstalls-from-main
- record: stale-install-cost
- record: install-hooks-whole
- record: install-manifest-prunes
- record: install-refuses-linked-tree
- record: copy-mode-overwrites-no-backup
- record: cloud-start-hooks-run-fresh
- record: install-sh-stays-off-windows
- record: post-merge-hook-is-a-fallback
- record: mods-install-via-marketplace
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
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 365b2048e7a887bae76ea2b8afdf88b13ede5985

- 2026-11-16T12:59:00-06:00, store text: `Owner rulings, 12:59 CST Nov 16, relayed by the consultant at 12:59 CST (not read by triage; not owner-typed to triage): keep stable matching main for now, as a…` — store stable-follows-main-every-merge, step github-billing-blocks-ci
- 2026-11-16T12:52:00-06:00, store text: `Owner word, 12:50 CST Nov 16, relayed by the consultant at 12:52 CST (not read by triage; not owner-typed to triage): point everyone at main rather than stable,…` — store point-everyone-at-main, step github-billing-blocks-ci
- 2026-11-16T00:13:00-06:00, store text: `Coordinator pick a, 00:13 CST Nov 16, answering triage 8's flag: drop the mailaudit and q_max pin-by-SHA follow-ups.` — store coordinator-drop-pin-by-sha-followups, step push-skip-text-says-stable
- 2026-11-15T11:57:48-06:00, store text: `` Owner, page item 727 (pick-1938-pin-design), option a "Keep `pin_tree`, port the per-step pins onto it, drop `--pinned` (coordinator's pick)", saved 11:57:48 CS… `` — store own-727-a-pin-tree-drop-pinned, step lane-lint-runs-local-tools
- 2026-11-15T11:33:40-06:00, store text: `Owner, page item 871 (pick-reinstall-no-backoff), option b, "Build a backoff in a follow-up lane now", saved on the page at 11:33 CST Nov 15 (2026-11-15T17:33:4…` — store own-reinstall-backoff-b, step merge-mail-refreshes-sessions
- 2026-11-15T11:33:40-06:00, store text: `Owner, page item 870 (pick-ls-remote-per-prompt), option a,…` — store own-ls-remote-per-prompt-a, step merge-mail-refreshes-sessions
- 2026-11-15T08:43:00-06:00, store text: `Consultant's pick, not owner-typed, undoable, under the owner's 20:18 CST Nov 14 words (consultant message stamped 08:44 CST Nov 15 by its own clock, relayed to…` — store own-degen-dependabot-cooldown-keep, step degen-pins-newest
- 2026-11-14T18:37:37-06:00, store text: `Owner, page item 834 (pick-pin-audit-cooldown), option b, saved on the page at 18:37 CST Nov 14 with no note: a lane keeps taking the newest version that passes…` — store own-834-b-pins-newest-passing, step degen-pins-newest
- 2026-11-13T20:16:00-06:00, store text: `Owner 20:16 CST Nov 13, relayed by the consultant (chat; triage did not see it): option a.` — store own-reinstall-allow-a, step reinstall-from-stable-allow
- 2026-11-13T20:15:00-06:00, store text: `Owner between 20:13 and 20:17 CST Nov 13 (runner 10 read the clock at 20:17; the box gives no timestamp), typed as free text in runner 10's question box, relaye…` — store own-reinstall-no-review, step reinstall-from-stable-allow
- 2026-11-13T19:58:00-06:00, store text: `Owner 19:58 CST Nov 13, page item 771, option b "Not yet": nobody runs protect.py on stable for now.` — store own-771-b-not-yet, step stable-ruleset-protect-test
- 2026-11-13T18:24:00-06:00, store text: `Owner 18:24 CST Nov 13, page item 720 b: not yet. q_max decisions D-499 (child guard) and D-833 (pinned-lint lock) stay until the stable branch exists (R44).` — store own-720-b-d499-d833-stay, step child-repo-gap
- 2026-11-13T11:53:55-06:00, store text: `Owner 2026-11-13 11:53 CST, item 714 b: lane lint follows the pinned trees, and child repos change too.` — store lane-lint-follows-pins, step lane-lint-runs-local-tools
- 2026-11-11T14:05:00-06:00, store text: `**R44.` — store r44, step child-repo-gap
- 2026-11-11T13:39:00-06:00, store text: `**R42.` — store r42, step merge-flow-after-anthropic
- 2026-11-10T16:00:00-06:00, store text: `**R11.** Owner 16:00 CST Nov 10:…` — store r11, step hook-catalog-whole
- record, 2026-11-12: The stable branch follows each green push run of main, ruling text: `` Sessions and installers run from a branch named `stable` on origin. `` — stable-branch, no step
- record, 2026-11-12: Installers and the merge tool fall back to main when stable is missing, ruling text: `Orchestrator pick, not an owner ruling, recorded 2026-11-12 15:27 CST under R42 part 2.` — stable-fallback-warn, no step
- record, 2026-10-15: Each merge reinstalls from the main checkout, ruling text: `` The links in `~/.claude` point at one pinned checkout. `` — merge-reinstalls-from-main, no step
- record, 2026-11-17: The stale-install check reads no origin on a prompt, ruling text: `A cloud prompt makes no network call (owner, 2026-11-17 09:34 CST).` — stale-install-cost, no step
- record, 2026-10-15: An install never shows a session a half-copied hook, ruling text: `No running session judges a call with a missing, short or mixed set of hook files.` — install-hooks-whole, no step
- record, 2026-11-01: An install removes only what it recorded, ruling text: `Coordinator brief, lane install-drops-retired-files (2026-11-01): each install removes a file it landed earlier that main no longer ships.` — install-manifest-prunes, no step
- record, 2026-10-15: The installer refuses a linked worktree, except the live pin, ruling text: `The installer refuses a linked worktree.` — install-refuses-linked-tree, no step
- record, no date: Copy mode overwrites and keeps no backup, ruling text: `Owner: in copy mode, an installer overwrites its own old copy and keeps no backup.` — copy-mode-overwrites-no-backup, no step
- record, 2026-11-03: Cloud start hooks run the code install.sh just copied, ruling text: `` In a cloud session, `install.sh --cloud` runs the repo's startup hooks itself, after it has copied them into `~/.claude`. `` — cloud-start-hooks-run-fresh, no step
- record, 2026-10-21: install.sh stays off Windows, install.ps1 is the Windows installer, ruling text: `` `install.sh` does nothing on Windows. `` — install-sh-stays-off-windows, no step
- record, 2026-10-22: The post-merge hook exists only while symlinks fail, ruling text: `` Owner, 2026-10-22: `install.ps1` writes its git post-merge hook only when it installs a copy, not a link. `` — post-merge-hook-is-a-fallback, no step
- record, no date: Mods install from the claude-settings GitHub marketplace, with no installer step, ruling text: `` The shared `settings.json` declares one marketplace, `claude-settings`, from the GitHub repo `swlshiv/claude-settings`, with `autoUpdate` set to true. `` — mods-install-via-marketplace, no step
- record, 2026-11-25: A repo states each tool's version once; its CI and its machines match it, ruling text: `Owner, 2026-11-25, typed in the consultant's chat unless said:` — tool-pins, no step
- record, 2026-10-26: CI pins of claude-settings actions follow the session's tools, ruling text: `Owner, 2026-10-26 (gripe on the degen Duo batch): "doesn't this just mean CI is old? why would we conform".` — action-pins-follow-sessions, no step
- record, 2026-11-24: CI pins the newest Python that passes its checks, ruling text: `Owner, 2026-11-24 20:38 CST, typed in the consultant's chat, agreeing to the pick "CI pins the newest Python that passes its checks":` — ci-pins-newest-interpreter, no step
- record, 2026-10-16: Dependabot runs security updates only, ruling text: `Owner, 2026-10-16: security updates only.` — dependabot-security-only, no step
- record, no date: A merge config change that needs new tool code lands in two pull requests, ruling text: `A pull request may change the merge config alone when the merge tool on the stable branch already reads each value and key it adds.` — config-lands-after-its-reader, no step
- record, no date: The all-jobs-passed action pins `@stable`, ruling text: `Typed in the Sim Manager's chat, Dec 3 2026:` — all-jobs-passed-pins-stable, no step
<!-- concept-rulings:end -->
