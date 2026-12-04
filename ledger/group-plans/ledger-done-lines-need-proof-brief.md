# Brief: PR A of the second staleness work: a done line needs proof

Repo swlshiv/claude-settings. Step `step:open-sheet-stays-current`. Plan `ledger-check-second-pr-plan.md` and its refuter verdict `ledger-check-second-pr-plan-refuter.md` (revise; taken here), both in this folder. Read both whole first. This brief covers PR A only. PR B (ledger refs stop counting as a home) and PR C (the push is named as owed) have their own briefs later.

## The owner's words (by Mac mail)

- 23:50 CST Dec 3, 2026 (Mac id fb-2350-1): "closed items need proof before closing btw else it'll just close everything it's forgotten or that disagrees with potentially stlae rulings on main"
- 18:21 CST Dec 3, 2026: 42a "approved"; 42d "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long".

Build nothing beyond these words and this brief without a question first.

## What to build (files: `lint/check_ledger.py`, `lint/test_check_ledger.py`, `hooks/reread_check.py` only where step 2 needs it, decision `gripe-loop`)

1. A new done entry needs proof. The unit is a new done bullet together with its continuation lines (a line of the done sheet that no base line starts, grouped under its bullet; the done sheet holds lines that are neither bullets nor headings, and each must not need its own cite). Each new entry must name either:
   - `PR <n>` of this repo whose REST state is MERGED or CLOSED. A number that names no pull request, or an OPEN one, refuses (CITE). A read that fails refuses as UNKNOWN, never as a pass.
   - or `owner <h:mm>` where that time AND its date stand on one line of the owner-decisions sheet at the head (the Sim Manager's pick on the plan's Q2: a time alone matches about 1 time in 4 by chance: 356 of 1,440 clock times are on that sheet).
   A decision cite no longer proves a done entry.
2. The REST read has one home: `hooks/reread_check.py` `read_pr_states` (it returns OPEN, CLOSED, MERGED, NOTPR or None, and reads at most `PROOF_MAX_IDS` ids). Extend it with optional `max_ids`, a budget and the repo, keeping today's defaults for its present callers; pass this repo by name (see the reason at `THIS_REPO` in check_ledger.py). A push that cites more ids than it can read gets UNKNOWN for the rest, never a pass.
3. Rule L5, an item that leaves the open sheet: it passes only when a done entry that holds its id has the proof of step 1 (today any done line with the id and any cite passes, old base lines and decision cites included), or when `--dropped id=reason` names it. A `--dropped` reason for an id accepts a PR of this repo (merged or closed, by the same read) or an owner time with its date; it no longer accepts `decision <slug>` (the Sim Manager's pick on Q1, inside his 23:50 words "disagrees with potentially stlae rulings on main"). A dropped plan path keeps today's cites.
4. The L5 wording fix: an id that is still on the open sheet in a line that SHAPE refuses is told to fix the line's form, not to move or drop the id. SHAPE still refuses it: nothing is loosened.
5. Review leftovers of PR 4251: F12 (`lost_lines` uses the `HEADING` pattern in place of `startswith(b"#")`); F10 (a test that a pruned plan is absent from the pushed tree); N11 (the L2 remedy test also asserts `--dropped`); F11 (the remedy text for an owner time says the time and date must be on the owner-decisions sheet).
6. Text appended to an existing done line is not a new entry (rule L6 reads it as growth).

## Limits

- No check accepts more than today, and no existing done line is re-judged: only entries new against the base.
- Cost: state it in the record and pin it by test: one REST read per new cited PR, within the read's budget; no new process, timer or log.
- The ledger branch is public.

## Tests (decision test-practices: extend before add; each red shown by the red-run tool and red for its named cause)

- Rows for merged, closed, not-a-PR, open and unknown in `test_id_moved_to_done_with_not_open_pr_passes`.
- Re-point `test_done_cite_with_real_decision_passes` red then green, citing his 23:50 words.
- Done-entry rows in the `test_owner_cite_time_*` cases: time with its date on one owner-sheet line passes; time alone refuses.
- A continuation line under a new bullet needs no cite of its own; appended text on an old line is not a new entry.
- The L5 cases: an id leaving with only an old base done line refuses; with a new proven entry passes; `--dropped id=decision <slug>` refuses.
- F10, N11, F12 as above. CostTests: the REST read count.

## Records

Decision `gripe-loop`: the proof rule with his 23:50 words and time; the two picks marked "the Sim Manager's pick, not an owner ruling"; the Unguarded list updated; the cost sentence pinned the way `check_cost_pins` reads it. PR body: `Rules checked: gripe-loop — no change` if the rules-and-records step asks and the citing rule sentences still hold.

## Done when

Each new case is red on main and green on the branch; `python3 lint/test_check_ledger.py` passes whole on Windows; the Linux-only traps of PR 4251 are checked alone before any slot ask: "Layout fixture suite", "Layout readers hold no record path", "No-window spawn check", "Checked ledger push fixture suite", "Windows split guard", "Scope detector fixture suite", "Cost line pins".
