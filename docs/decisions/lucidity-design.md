# Lucidity: the owner and the leader see what waits, how it relates, and what is stale

## Status

Design, filed before any build. Owner picks Q1 to Q5 (below) are open. Nothing here is built.

## The ruling

Owner words, 2026-12-06 CST, verbatim:

- 12:56: "i find it rare/hard-to-believe that triage is proactively always seieng how questions relate to other questions, how prioritization of this item falls under this, what questions should be grouped and why, it's part of my whole gripe on lucidity ... there's probs shared savings there"
- 13:06: "im pretty sure general lucidity fits our notions of enforcement and prior work and parallelism and im sure there's a concept that fits all of this after which it then mechanizes after?" He said "correct" to a check the page writer runs, requiring each open item to have a rank, a group or "stands alone", with a reason.
- 13:06: "parked/unparked items seem to have no date associated w them nor anything that kinda mentions if they grew stale while parked or are pressing and ought to be unparked?"
- 13:08: "that's just a rule so reality is it still needs mechanization does it not"

Earlier, same gripe: the leader staying lucid (owner, 18:12 Dec 3); a close needs proof (23:50 Dec 3); text a session keeps for itself stays current (09:33 Dec 2).

## The design

1. **One concept.** `docs/concepts/lucidity.md` holds the outcomes: the owner and the leading session can see what waits, how items relate, what comes first, what is already built or decided, and what has gone stale. It indexes records that stay in their own homes (decisions `shared-savings-mandate`, `check-before-add`, `gripe-loop`, `page-check-at-export`). It is not a second home for any rule.
2. **Placement is held at write time.** A Stop check blocks one turn at most (`hooks/feedback_guard.py`, `stop_hook_active`), so a Stop hold is only a nudge. The hold is rule `item-placed` in `hooks/question_form.py`, beside `stops_hit`. It refuses an item `set` that is not closed, not a ruling, and has none of: `rank` with `rankWhy`, `group`, or `alone`. The guard judges new writes only, so no backfill is needed in any repo's page.
3. **The page shows what is not placed.** `placementProblem` in `skills/waiting-page/page.html` is the one test. The card draws a "not placed" warning. Export runs it once and prints `not placed <n>` as a note.
4. **Placement stays current.** The writer stamps `meta/page.placed` when it judges the whole set. The page shows "N arrived since placed" and names "triage's order" in the tier key only when the tier holds a ranked item. This absorbs step `tier-key-claims-only-when-ranked`.
5. **Parked lines carry a date and a signal.** Each parked entry gets `at` and, when the writer finds the step file, `step`. `parked_mode` in `skills/waiting-page/stale_pages.py` is the one judge: `parked-stale`, `parked-pressing` (the step changed after `at`), `parked-undated`. The page draws the age and the writer's `signal`, and judges nothing. The id guard (refuse a parked line with no id, a non-slug id or a repeated id) is built in the same slice. This absorbs step `parked-line-id-guard`.
6. **The Windows ledger checks retire with their sheet.** Their outcomes move to the concept. `lint/check_ledger.py` and its CI step are deleted once step `group-plans-to-record-branch` lands and the archive branch is pushed fresh.

## Limits

- The guard proves a placement exists at write time, not that it is current or good. The page's "arrived since placed" line shows the gap.
- The guard cannot read the stored `groups/<slug>.why`; a blank one shows on the page only.
- Old unplaced items are shown, not refused, until they close.
- Known hole, to file as a debt with its retire test in slice 1: a pushed copy clears the Stop check for a held picture (`export_check`, `_cleared`).

## Slices

1. Records: concept page, this decision's finished form, the debt. 2. Page screen (designer, builder, design reviewer). 3. Guard `item-placed` and export note (test-author, builder, reviewer). 4. Parked lines and id guard. 5. Ledger delete.

Cost (rule `outcomes-mechanize-rules`): the guard rule runs inside the guard process already running; the export note adds one Chromium start per export within `CHECK_BUDGET`; `parked_mode` adds one `git log` per wake while lines are parked. No timer, no new log, no new process kind.

Kind: process
Home: rule:outcomes-mechanize-rules
