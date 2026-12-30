# Concept: mods

Built from commit f83dd42e8ff0c4d9309a83fd83c3b62793c208d2

Mods covers the mods and plugins that change Claude's interface or behaviour. A record or ruling belongs here when its subject is a mod in `mods/` or a plugin: its limits, install route, model-call route, commands, and the deferred and declined list. A hook script is not on this page, even when a mod wraps it. Each ruling or record that governs a mod or plugin is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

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
- record: session-messages
- record: intercom
- record: cloud-mods-before-launch
- ruling: own-delete-decision-watch
- ruling: r41

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 99600eadc33cbd209d401f4ee41d8d894a5c9d41

Built from records commit f83dd42e8ff0c4d9309a83fd83c3b62793c208d2

- owner, 2026-12-22T23:13:00-06:00: `"Delete it"` — store own-delete-decision-watch, step mods-earn-their-cost
- owner, 2026-11-11T13:36:00-06:00: `"r41 yes on all; tell me how my mods and skills work ... are they even good to keep around anymore, are they under the right folders/locations; no transcript; i also frankly dont see some mods that i do see on local claude like the weather context thing"` — store r41, step decision-watch-finds-transcript
- record, no date: session-board keeps small records, ruling text: `` The session-board mod (`mods/session-board`, commands `/board`, `/brake`, `/safe-stop` and `/intercom`) gives one view of all sessions and a safe stopping point… `` — session-board-mod-limits, no step
- record, 2026-10-21: desktop-statusline refreshes each minute and reads git only when due, ruling text: `` The desktop-statusline mod (`mods/desktop-statusline`) shows a band on the desktop surface. `` — desktop-statusline-mod-limits, no step
- record, no date: plain-diff sends a diff to a model only past the secret filter, ruling text: `` The plain-diff mod (`mods/plain-diff`, command `/plain-diff`) sends a diff to `$.model.complete` only for a file that passes the secret filter. `` — plain-diff-mod-limits, no step
- record, no date: start-lane starts a session from installed code, so a woken turn can start a lane, ruling text: `` Owner ruling, 16:41 CST Dec 10, 2026 (ruling `own-4481-start-lane-open-to-any-session`), typed in chat to the remote-control-start lane. `` — start-lane-mod, no step
- record, no date: Mods on the deferred list, with status and reason, ruling text: `These mods stay deferred recordings on the repo.` — mods-deferred-table, no step
- record, no date: Mods install from the claude-settings GitHub marketplace, with no installer step, ruling text: `` The shared `settings.json` declares one marketplace, `claude-settings`, from the GitHub repo `swlshiv/claude-settings`, with `autoUpdate` set to true. `` — mods-install-via-marketplace, no step
- record, no date: Mods make model calls with `$.model.complete`, with no CLI key, ruling text: `No CLI API key for headless runs.` — mods-no-cli-key-headless, no step
- record, no date: /safe-stop queues one prompt, ruling text: `` `/safe-stop` is a command of the session-board mod (`session-board-mod-limits`, session-board keeps small records). `` — safe-stop-queues-one-prompt, no step
- record, 2026-12-27: Usage brake: 82% no Workflow, 85% no new sessions, 88% wind-down, 92% saving step, 96% hardstop, ruling text: `Owner, 2026-12-27 19:06 CST, typed in the mods-work lane: "go", to "set your brake numbers once for Mac and cloud" by the session-board mod reading them from th…` — usage-brake, no step
- record, 2026-12-22: Adoptions declined on 2026-09-28, ruling text: `The owner declined each candidate below.` — adoptions-declined-2026-09-28, no step
- record, 2026-11-06: Messages to and from sessions, in a form any harness can carry, ruling text: `Owner asks ask-mw5b3m9hl0 (2026-11-06 12:27 CST) and ask-mw5a0ekdlv (11:56 CST).` — session-messages, no step
- record, 2026-12-17: Intercom: one typed message reaches every local session, ruling text: `owner, 2026-12-17 08:33 CST: Build route A for this ask.` — intercom, no step
- record, 2026-12-24: A cloud session waits for its mods before the first turn, ruling text: `Owner, 2026-12-24, the brief of step cloud-mods-before-launch:…` — cloud-mods-before-launch, no step
<!-- concept-rulings:end -->
