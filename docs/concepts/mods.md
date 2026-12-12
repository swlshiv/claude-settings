# Concept: mods

Mods covers the mods and plugins that change Claude's interface or behaviour. A record or ruling belongs here when its subject is a mod in `mods/` or a plugin: its limits, install route, model-call route, commands, and the deferred and declined list. A hook script is not on this page, even when a mod wraps it. Each ruling or record that governs a mod or plugin is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: decision-watch-mod-limits
- record: session-board-mod-limits
- record: desktop-statusline-mod-limits
- record: plain-diff-mod-limits
- record: start-lane-mod
- record: mods-deferred-table
- record: mods-install-via-marketplace
- record: mods-no-cli-key-headless
- record: safe-stop-queues-one-prompt
- record: usage-brake
- record: adoptions-declined-2026-09-28
- ruling: r41

## Rulings

<!-- concept-rulings:begin -->
Built from store commit f7d7f3c5c9ff3711fb9b2bf9e5257042de275eb4

Built from records commit 66314ec18266ab9ac544e5c1f7c053d41d14133d

- owner, 2026-11-11T13:36:00-06:00: `"r41 yes on all; tell me how my mods and skills work ... are they even good to keep around anymore, are they under the right folders/locations; no transcript; i also frankly dont see some mods that i do see on local claude like the weather context thing"` — store r41, step decision-watch-finds-transcript
- record, 2026-10-14: decision-watch runs as a mod, on the app's own login, ruling text: `The decision watch runs as a mod on the app's own login, so an expired CLI login no longer silences it.` — decision-watch-mod-limits, no step
- record, no date: session-board keeps small records, ruling text: `` The session-board mod (`mods/session-board`, commands `/board` and `/safe-stop`) gives one view of all sessions and a safe stopping point, with no typing of… `` — session-board-mod-limits, no step
- record, 2026-10-21: desktop-statusline refreshes each minute and reads git only when due, ruling text: `` The desktop-statusline mod (`mods/desktop-statusline`) shows a band on the desktop surface. `` — desktop-statusline-mod-limits, no step
- record, no date: plain-diff sends a diff to a model only past the secret filter, ruling text: `` The plain-diff mod (`mods/plain-diff`, command `/plain-diff`) sends a diff to `$.model.complete` only for a file that passes the secret filter. `` — plain-diff-mod-limits, no step
- record, no date: start-lane starts a session from installed code, so a woken turn can start a lane, ruling text: `` Owner ruling, 16:41 CST Dec 10, 2026 (ruling `own-4481-start-lane-open-to-any-session`), typed in chat to the remote-control-start lane. `` — start-lane-mod, no step
- record, no date: Mods on the deferred list, with status and reason, ruling text: `These mods stay deferred recordings on the repo.` — mods-deferred-table, no step
- record, no date: Mods install from the claude-settings GitHub marketplace, with no installer step, ruling text: `` The shared `settings.json` declares one marketplace, `claude-settings`, from the GitHub repo `swlshiv/claude-settings`, with `autoUpdate` set to true. `` — mods-install-via-marketplace, no step
- record, no date: Mods make model calls with `$.model.complete`, with no CLI key, ruling text: `No CLI API key for headless runs.` — mods-no-cli-key-headless, no step
- record, no date: /safe-stop queues one prompt, ruling text: `` `/safe-stop` is a command of the session-board mod (`session-board-mod-limits`, session-board keeps small records). `` — safe-stop-queues-one-prompt, no step
- record, 2026-12-06: Usage brake: 88% no big work, 90% no new sessions, 92% wind-down, 95% hard stop, ruling text: `Owner, 2026-12-06 14:51 CST, typed in the usage-brake lane: "thresholds lik 85%, 88%, 90%, 92%, and 95%".` — usage-brake, no step
- record, no date: Adoptions declined on 2026-09-28, ruling text: `The owner declined each candidate below.` — adoptions-declined-2026-09-28, no step
<!-- concept-rulings:end -->
