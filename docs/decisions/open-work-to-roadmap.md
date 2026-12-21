# Open and done work move to roadmap steps

## Ruling

Owner, 18:04 CST Dec 5, 2026, relayed by the Sim Manager session. He approved this pick, word for word: "a (recommended): Mac triage ports the open-work sheet into roadmap steps once, by a script with a dry-run count first. Windows then files new work as steps through triage, using the Mac lane's mail, and the ledger sheet is archived. Gain: one store, shown on the page, with no second channel. Lose: Windows gives up its own sheet, and the port is a big one-time write that needs review."

He then added: "approved / windows will then just have the few items it needs to feed its lanes at any given moment and/or can reference the results in git to know what needs to go next, killing both its open work and closed work markdowns."

Owner, 18:16 CST Dec 5, 2026: he typed "yes correct approved" to this option. The Sim Manager session relayed it at 18:28 CST. The option, word for word: "a (recommended): the gripes sheet ports to triage as well. Gripes become steps, or notes and debts, and the sheet is archived. Then PR 4347 closes unmerged, with its branch archived. Gain: no sheet left behind, and one store. Lose: Windows loses its gripes log, so gripes reach triage by mail."

Owner, 21:46 CST Dec 5, 2026, typed in the Sim Manager session's chat and relayed by the Sim Manager session. Word for word: "very weird a ruling was made on suhch a temporal file... delete that ruling and yes retire the gripes file"

Reading, not owner words: "the gripes file" means the owner-decisions sheet, `ledger/claude-settings-gripes-owner-decisions.md` (waiting-page item 989's wording). This is the first reading.

It answers waiting-page item 989 (the owner's question on solved gripes whose cause was a non-compliant repo), pick a: "such findings become repo notes and the gripes decisions sheet is archived". The owner-decisions sheet is retired. Its archive push waits on nothing. The owner answered waiting-page item 991 (21:47 CST Dec 5, 2026), on the work tool and work item names in the old ledger sheets: they are not a privacy concern, so there is no scrub (decision `public-paths-no-scrub`).

Sim Manager's reading of 18:16, file not named by owner: every gripes file on the ledger. The open gripes port as open-work rows. The owner-decisions sheet is retired (21:46 CST, above). Not built.

## Scope

The open sheet and the done sheet: `ledger/claude-settings-open-work.md` and `ledger/claude-settings-done-work.md` (18:04 CST). The gripes sheet (18:16 CST option). Sim Manager's reading of 18:16, file not named by owner: every gripes file on the ledger, the open gripes. The owner-decisions sheet (`ledger/claude-settings-gripes-owner-decisions.md`) is retired (21:46 CST). Not covered: `ledger/group-plans/`, `ledger/handoff/`, and every other ledger file.

## What changes

- Mac triage ports the open sheet's items into roadmap steps, once, by a script. The script prints a dry-run count first (18:04 CST).
- The gripes sheet ports to triage as well. Gripes become steps, or notes and debts, and the sheet is archived (18:16 CST option).
- The open sheet is archived after the port (18:04 CST).
- Reading, not owner words: the done sheet is archived, not ported.
- New work is filed as roadmap steps through triage, using the Mac lane's mailbox.
- Windows keeps only the few items its lanes need at a given time. It reads results from git to see what goes next.

## Status

Built in part. The open sheet is ported: commit fb809fe8db on the `roadmap` ref (19:20 CST Dec 5, 2026) wrote it into 572 roadmap steps. The open, done and owner-decisions sheets have an archive copy: `archive/ledger-sim-manager` and `ledger/sim-manager` both point at commit c2cfc5c3c0 (read 17:50 CST Dec 21, 2026). PR 4347 (branch `ledger-push-timely`) closed unmerged at 18:25 CST Dec 5, 2026, after its branch was archived as `archive/ledger-push-timely` (e0fcf7169f). The sheets and the rules that read them stay as their records say, until their own steps retire them: decision `gripe-loop`, decision `check-before-add` and decision `search-claim-matches-search`. The Sim Manager's and Windows' archive plan is not an owner ruling. It is in note `windows-archive-plan`. The owner-decisions sheet is retired (21:46 CST, above).

## Open point

The Why bullet in decision `gripe-loop` says the owner has no claude-settings page to manage. The gain in the pick says steps are "shown on the page". The 23:24 CST Nov 22 bullet in decision `gripe-loop` keeps gripe questions off the page. The owner has not said which holds after the port.

Kind: process
Home: skills/roadmap/SKILL.md
