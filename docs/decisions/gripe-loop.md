# Gripe loop and the checked ledger push

## Where the sheets live

The consultant works the owner's claude-settings gripes with Sim Manager, the session that holds the sheets. The sheets are plain files on branch `ledger/sim-manager`, under `ledger/`. `bin/push-ledger` pushes them. They are never merged into main.

- `ledger/claude-settings-open-work.md`: the open sheet. Open gripes sit in its gripe section.
- `ledger/claude-settings-done-work.md`: the done sheet. Completed gripes go here.
- `ledger/claude-settings-gripes-owner-decisions.md`: the owner-decisions sheet. Gripes that need the owner go here, with the owner's words by time.

The branch also holds `README.md`, `ledger/group-plans/` and `ledger/handoff/`. The push check allows only those (rule L1, below).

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

- on 42a (the five rules, L1 to L5 below): "approved"
- on 42d (the holes review of 42a, with its SHAPE, CITE and L3 changes): "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long"
- "also ensure that it checks the pointers to the plan files that it has kept in its handoff that htey've been read recently so it's aware of what those plan files were to do"

The owner's earlier words that set the outcome, 09:33 CST Dec 2, 2026: "the size is A problem but just if u cut space doesn't mean u stay current, i thought i have very strong enfroced ruligns that all prose needs to always be rewritten/kept current, now, it's fair that if the entire file is like stale and shd just not be referenced that maybe thats a gap in my planning? a one time cleanup for now is for sure approved tho btw, i'd send a planner to determine a route though"

The outcome: text that a session keeps for itself stays current. A stale file is not something a session can lean on.

## Ledger push rules

`bin/push-ledger` runs the check before it commits, and refuses the push when the check returns a problem. Each refusal names the rule, the file and line, and the remedy (`lint/test_check_ledger.py` `CliTests`). Each rule's red tests sit in the class named after it.

- **SHAPE**, the item-line form (`ShapeTests`). Every line of the open sheet that is not blank or a heading is an item line: `- <id> <body> | <lane> | <state> | PR <field>`.
  - id: one token. A letter or digit, then letters, digits, `.`, `:`, `_` or `-`.
  - body: any text. It may hold `|`, backticks, `#` or quotes. The check reads the tail from the end of the line.
  - tail: the last three ` | ` fields. Lane and state hold no `|`. The last field is `PR <field>`.
  - PR field: `none`; `<n>`, a PR of this repo; or `<repo>#<n>`, a PR of another repo, which is not judged. A list joins with `, `.
  - Refused: a prose line, an indented sub-bullet, a code fence, an item with no id, and an item with no PR field or an empty one.
  - The done sheet is free bullets. Each id is the first token of a bullet, and its cite sits on that line. The check does not shape-check it.
- **L1**, the allowed files (`AllowedSetTests`). Allowed: `README.md`, the three sheets, `ledger/group-plans/**` (its `restart/` folder included), and `ledger/handoff/` for the files named in one constant list, six now. Any other file refuses.
- **L2**, a plan that no item names (`PlanTests`). A plan under `ledger/group-plans/` that no open item line names refuses. The remedy is `--prune`, which deletes it. `restart/` is exempt.
- **L3**, a PR that is not open (`PrReadTests`). An open item whose PR field names a PR of this repo that is not open refuses. The open set comes from `merge --reviewed --json`, read once per push.
- **L4**, the byte ratchet (`RatchetTests`). A line over 2,000 bytes, or a file over 87,500 bytes, may not grow against the base tree. A shrink passes. A new long line counts as growth. Line 0 stands for the whole file. The done sheet and the owner-decisions sheet are exempt (see Readings).
- **L5**, ids kept (`IdTests`). Every item id open at the base is, at the head, in the open sheet or the done sheet, or named in `--dropped id=reason`. The reasons go into the commit message, with their count.
- **CITE**, a reason for a move (`IdTests`). An id that moves to done, and each `--dropped` reason, carries a cite: `PR <n>` of this repo that is not open, `decision <slug>`, or `owner <time>`, such as `owner 18:21 CST Dec 3`. Without one the push refuses. The check reads the form of the cite. It does not look the slug or the time up.
- **HANDOFF**, pointers in the handoff (`HandoffTests`). With `--handoff <path>`, each plan under `ledger/group-plans/` that the session handoff names must have been read by that session since its last compaction. A read is a Read tool call on that file, after the last `compact_boundary` in the session's transcript. With no boundary, it counts from the start. A shell `cat` and a quoted plan name are not reads. An unread pointer refuses. The remedy: read it, or drop the pointer from the handoff. The transcript and boundary lookup reuses `hooks/precompact_handoff.py` `find_transcript` and `_boundary_lines`, and does not copy them.
- **UNKNOWN**, a failed merge read (`PrReadTests`). A failed `merge --reviewed --json` read, or unreadable output, is UNKNOWN and refuses. The remedy is "retry". A failed read never counts as clear.

## Readings (Sim Manager's, not owner rulings)

The owner did not rule these three. They are Sim Manager's readings.

- `ledger/handoff/` is kept for the named list in L1, not for any file.
- "Read recently" means read since the session's last compaction. A compaction is when a session loses what a plan was for.
- The done sheet and the owner-decisions sheet are exempt from L4. The owner's words live in the owner-decisions sheet. The done sheet only grows.

## Cost

The check runs once per push, inside `bin/push-ledger`, before the commit. It is not a hook, a timer or a new process. `lint/test_check_ledger.py` `CostTests` pins a clean push at one git process and one merge-tool read. The transcript scan is not pinned.

- Files read: the head folder (the sheets and the plan files), the base tree through one git read, and, with `--handoff`, the handoff file and its session transcript.
- Git starts: one, for the base read.
- Merge-tool read: one, `merge --reviewed --json`.
- Transcript scan: one, only with `--handoff`.

## Unguarded

- Narrative packed into an item line, up to the 2,000-byte line limit. SHAPE and L4 pass it.
- A session that stops pushing. No rule watches push age.

## Old script, exception and later route

- The old untracked `push-ledger.py`, outside the repo, is deleted by Sim Manager when this merges. No guard is built for it.
- `ledger/sim-manager` is the named exception to decision `memory-is-never-a-rulings-only-home` (memory is never a ruling's only home), which bars a standing per-session record branch. A ledger path still counts as a ruling home, because the ruling-home hook resolves a home on any branch's tree. The planned change to that hook is a second PR, not this one.
- The later route is 42c, the record branch or the page. The owner leans to it in the 42d words above.

Kind: process
Home: lint/check_ledger.py
Home: bin/push-ledger
Landed 2026-11-22 (gripe rules). Ledger push ruled 2026-12-03 18:21 CST.
