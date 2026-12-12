# Gripe loop

## Where the sheets live

The consultant works the owner's claude-settings gripes with Sim Manager, the session that holds the sheets. The sheets are plain files on branch `ledger/sim-manager`, under `ledger/`. They are never merged into main.

- `ledger/claude-settings-open-work.md`: the open sheet. Open gripes sit in its gripe section. Its open items were ported to roadmap steps (commit fb809fe8db, decision `open-work-to-roadmap`).
- `ledger/claude-settings-done-work.md`: the done sheet. Completed gripes go here. It is to be archived, not ported (decision `open-work-to-roadmap`; the archive is unchecked).
- `ledger/claude-settings-gripes-owner-decisions.md`: the owner-decisions sheet. It held gripes that needed the owner, with the owner's words by time. The owner retired it (21:46 CST Dec 5, 2026; decision `open-work-to-roadmap`). Its archive push waits on waiting-page item 991 (the owner's question on that push).

## Gripe ruling

Owner, 2026-11-22:

- **One gripe at a time** (23:16 CST). The consultant asks Sim Manager for the single top-ranked open gripe only.
- **Build what it can settle** (23:16 CST). Agents build a gripe only when the decision is clear, by the 23:34 CST test below, which governs. Lanes do not build gripes. The change merges to main. Sim Manager moves the gripe to the done sheet; the consultant then asks for the next gripe.
- **Three in work at most** (23:16 CST). At most three gripes are in work at once.
- **Owner-needed gripes** (23:16 CST). A gripe that needs the owner goes to the owner-decisions sheet, with the gripe and the consultant's questions. A gripe paused after work began names its branch, PR or commit in that sheet.
- **Gripe questions go only to that sheet** (23:24 CST, owner's option a on where questions go). Gripe questions never go to the page. Owner: "There is no claude-settings page to be managed at this time on this account nor am i asking for one." This narrows rule `questions-go-to-owner` for gripe questions only.
- **Build on a clear decision** (23:34 CST). Owner: "one clear fix is not the bar, just is one option with the context of the gripe make it a clear DECISION (so a slightttly lower bar)". The consultant builds a gripe when, with the gripe's context, the decision is clear, even if several fixes are possible. It lists that build under the report's Done label, so the owner can undo it. A gripe goes to the owner when the decision is not clear, or when the consultant parks it under the 23:36 CST bullet.
- **Park a gripe it should not fix** (23:36 CST). The consultant may park a gripe in the owner-decisions sheet when it judges the gripe one it should not fix on its own, even when the decision is clear. Owner: "i will allow u to decide if a gripe u get feels like one u shudnt fix (like its a bad gripe to fix on ur own even if it has a clear decision) then u can park it in for owner too".

## Why

- Gripes come with context. Owner: "the gripes come with context, you will be able to make informed decisions a good amount of the time to need no further ruling from me on."
- The owner has no claude-settings page to manage at this time on this account, so gripe questions wait in one sheet.
- The ruling gives no reason for the three-gripe cap or for the top-gripe-only pick.

## Rulings on gripes

The worktree-removal rule for the gripe "Worktree removed while its lane ran" is in the record `when-a-worktree-may-be-removed`.

## Ledger push ruling

Owner, 18:21 CST Dec 3, 2026, relayed by the Mac lane's mail:

- on 42a (the five rules, L1 to L5): "approved"
- on 42d (the holes review of 42a, with its SHAPE, CITE and L3 changes): "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long"
- "also ensure that it checks the pointers to the plan files that it has kept in its handoff that htey've been read recently so it's aware of what those plan files were to do"

Owner, 23:50 CST Dec 3, 2026 (Mac mail id fb-2350-1), on closing items: "closed items need proof before closing btw else it'll just close everything it's forgotten or that disagrees with potentially stlae rulings on main". The outcome: an item leaves the open sheet only on proof that it is done, never on the push's own say-so or on a ruling that may be stale.

The owner's earlier words that set the outcome, 09:33 CST Dec 2, 2026: "the size is A problem but just if u cut space doesn't mean u stay current, i thought i have very strong enfroced ruligns that all prose needs to always be rewritten/kept current, now, it's fair that if the entire file is like stale and shd just not be referenced that maybe thats a gap in my planning? a one time cleanup for now is for sure approved tho btw, i'd send a planner to determine a route though"

The outcome: text that a session keeps for itself stays current. A stale file is not something a session can lean on. For the open and done sheets and the gripes sheet, decision `open-work-to-roadmap` replaces this outcome once the port is done. Until then this outcome holds for those sheets too (not built).

## Retired

The checked ledger push is retired with its sheet (slice 5 of decision `lucidity-design`). Plan re-reads now live in decision `lucidity-design` Q3. The owner's "closed items need proof" ruling (23:50 CST Dec 3, this record) has no check on main now.

## Cost

- Ledger refs as no home: the filter in `_list_refs` runs on the ref list the slow path already reads, so it adds no git start (`hooks/test_feedback_inbox.py` `CostTests` pins the git starts per Stop).

## Exception and later route

- `ledger/sim-manager` is the named exception to decision `memory-is-never-a-rulings-only-home` (memory is never a ruling's only home), which bars a standing per-session record branch. A ledger ref is no home: `ruling_home._list_refs` drops each ref whose branch name, after `refs/heads/` or `refs/remotes/<remote>/`, starts with `LEDGER_REF_PREFIX` or with `archive/` plus it (the ledger branches and their archive copies, numbered ones included), so a closed note's file home, a memory `home:` line and a step home do not resolve on one. The match is anchored, not any path segment, so a lane branch such as `fix/ledger/x` keeps its homes. This is the Sim Manager's reading of decisions gripe-loop and memory-is-never-a-rulings-only-home, and the anchored match is the Sim Manager's pick after a refuter consult, not an owner ruling. Open point: a lane that names its branch `ledger/<slug>` would lose its homes.
- The planner measured on Dec 4 that the change refuses none of today's inbox items: 280 items, none closed, none with a home under `ledger/`, and no memory `home:` line that names a ledger path. Two open notes, fb-1010-1 and fb-1036-8, name the ledger as a home only in their text. No guard reads that text, so they need a hand rehome, which this change does not do.
- `hooks/question_form.py` `past_rulings` still reads `## Open gripes` bullets on the ledger sheets as past rulings. This change leaves it, and it is a separate question for the owner.
- The later route is 42c, the record branch or the page. The owner leans to it in the 42d words above. For the open and done sheets and the gripes sheet, decision `open-work-to-roadmap` picks the roadmap route once the port is done. Until then 42c holds for those sheets too (not built).

Kind: process
Home: rule:questions-go-to-owner
Landed 2026-11-22 (gripe rules). Ledger push ruled 2026-12-03 18:21 CST.
