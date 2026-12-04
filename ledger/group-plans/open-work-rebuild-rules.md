# Open-work sheet rules (Sim Manager)

The sheet is `ledger/claude-settings-open-work.md`. It holds open work only. The done sheet and the owner-decisions sheet hold the rest.

## The owner's words

- 23:47 CST Dec 3, 2026, on reading the sheet: "literally just look at this file holy fuck it's so long"; "it hasn't made any progress since nov 28 when it has a whole lane for guard splits? really?"
- 23:48 CST Dec 3, 2026: "in fact there's more guard split items again a few paragraphs down under just plain title header 'Guard split' lol"
- 23:50 CST Dec 3, 2026 (Mac id fb-2350-1): "closed items need proof before closing btw else it'll just close everything it's forgotten or that disagrees with potentially stlae rulings on main"
- 16:32 CST Nov 28, 2026: questions for the owner first, then the PRs in the works, then the lanes.

## Closing an item needs proof

- An item leaves the open sheet only with its proof written on its done line: a merged or closed PR read by REST (number, state, merge sha), or the owner's own quoted word with its time.
- Never close an item because it was lost track of, looks old, or seems to clash with a ruling on main. That ruling may be stale: bring it to the owner as a stale-decision question.
- An item with no proof stays open, with `proof missing` in its state field.
- An exact duplicate is not a close: one copy stays, and the other is listed as `duplicate of <id>`.
- Owed in code: the checked push (`lint/check_ledger.py`, PR 4251 and its follow-up) refuses a new done line that names no merged or closed PR and no owner word. Not built.

## Shape, in this order

1. A header of three lines.
2. `## Waiting on the owner`: each thing only he can clear, one line each.
3. `## In the works`: one line per PR open on GitHub now (PR, lane, what it is, state, next act).
4. One section per lane, and no second home for a lane: `## Sim Manager`, `## Roles lane`, `## Lane worker`, `## Guard split lane`, `## Machine lane`, `## Win-lint lane`, `## Mac lane`, `## Unowned`. Each holds its queue in feed order (relief rank first), then `Unplanned gripes:` and that lane's gripes.

## Line form

`- <id> <what, plain> | <lane or unowned> | <state> | <PR N or PR none>`

- One line per item. Keep every item id. Keep the owner's quotes and their times word for word.
- No history on an item line: no past review rounds, no past CI reads, no event log. A plan file under `ledger/group-plans/` is named, not pasted.
- When a PR merges or closes: the done line is written after a REST check, and the item's open line is deleted in the same edit.
- When an item's state changes, rewrite its line in place.

## Upkeep

- The pushed copy on branch `ledger/sim-manager` is the copy the owner reads on the Mac. Push after each merge log.
- Counts and states come from the GitHub REST API, never from the sheet's own words.
