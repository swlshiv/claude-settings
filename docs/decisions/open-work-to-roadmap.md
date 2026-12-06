# Open and done work move to roadmap steps

## Ruling

Owner, 18:04 CST Dec 5, 2026, relayed by the Sim Manager session. He approved this pick, word for word: "a (recommended): Mac triage ports the open-work sheet into roadmap steps once, by a script with a dry-run count first. Windows then files new work as steps through triage, using the Mac lane's mail, and the ledger sheet is archived. Gain: one store, shown on the page, with no second channel. Lose: Windows gives up its own sheet, and the port is a big one-time write that needs review."

He then added: "approved / windows will then just have the few items it needs to feed its lanes at any given moment and/or can reference the results in git to know what needs to go next, killing both its open work and closed work markdowns."

Owner, 18:16 CST Dec 5, 2026, relayed by the Sim Manager session. This is a paraphrase, not his typed words: the gripes sheet ports with the open-work sheet into roadmap steps. PR 4347 (branch `ledger-push-timely`) closes unmerged after its branch is archived. Not built: there is no port yet, and PR 4347 is still open.

## Scope

Three sheets. The open sheet and the done sheet: `ledger/claude-settings-open-work.md` and `ledger/claude-settings-done-work.md` (18:04 CST). The gripes sheet (18:16 CST paraphrase). The paraphrase names no file. It is read as `ledger/claude-settings-gripes-owner-decisions.md`, the only ledger file with gripes in its name. Not covered: `ledger/group-plans/`, `ledger/handoff/`, and every other ledger file.

## What changes

- Mac triage ports the open sheet's items, and the gripes sheet's items, into roadmap steps, once, by a script. The script prints a dry-run count first.
- The done sheet is archived, not ported. The open sheet is archived after the port. The ruling does not say what happens to the gripes sheet after the port.
- New work is filed as roadmap steps through triage, using the Mac lane's mailbox.
- Windows keeps only the few items its lanes need at a given time. It reads results from git to see what goes next.

## Status

Not built. There is no port yet. Until the port lands, the sheets and the rules that read them stay as their records say: decision `gripe-loop`, decision `check-before-add` and decision `search-claim-matches-search`.

Not owner rulings. These are the Sim Manager's plan and Windows' answer, 18:08 CST Dec 5, 2026 (Windows mailbox message 9ba824449e74):

- After the port, Windows pushes both sheets to `archive/ledger-sim-manager`. There is no plain delete. `ledger/sim-manager` stays until that push succeeds.
- Until the port, Windows files new work to triage by mailbox.

## Open point

The Why bullet in decision `gripe-loop` says the owner has no claude-settings page to manage. The gain in the pick says steps are "shown on the page". The 23:24 CST Nov 22 bullet in decision `gripe-loop` keeps gripe questions off the page. The owner has not said which holds after the port.

Kind: process
Home: skills/roadmap/SKILL.md
