# Build brief: the checked ledger push (step:open-sheet-stays-current, ruling 42d)

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (public; no secrets or personal data). Branch slug: `ledger-push-check`. One draft PR.

## Ruling (owner, 18:21 CST Dec 3, 2026, by the Mac lane's mail 896986ad1ea8, word for word)
- on 42a: "approved"
- on 42d: "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long"
- "also ensure that it checks the pointers to the plan files that it has kept in its handoff that htey've been read recently so it's aware of what those plan files were to do"
Build exactly this. Add nothing beyond it; where a choice is needed and this brief does not make it, stop and report the choice.

## Read first, whole
- `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\keep-current-route-plan.md` (42a: rules L1 to L5, and its refuter's five changes at the end)
- `...\group-plans\ledger-push-rules-holes-plan.md` and `...\group-plans\ledger-push-rules-holes-plan-refuter.md` (what 42d adds, and the refuter's two gaps)
- `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\push-ledger.py` (the untracked script this replaces; keep its no-worktree, no-index, no-GIT-variable way of committing)
- The real sheets, for shape only, in pages: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md`, `claude-settings-done-work.md`
- In the repo: docs/map/, docs/decisions/gripe-loop.md, docs/decisions/memory-is-never-a-rulings-only-home.md, merge/merge.py (`--reviewed --json`, the PR-number parse near :2122), hooks/precompact_handoff.py (how it finds a session's transcript and its compaction boundaries)

## What to build (PR 1)
1. `lint/check_ledger.py` with `problems(folder, base_tree, ...)`, and `bin/push-ledger`, which calls it before `commit-tree` and refuses the push when it returns any problem. Each refusal names the rule, the file and line, and the remedy.
2. The rules:
   - L1: a file outside the allowed set refuses. Allowed: `README.md`, the three sheets, `ledger/group-plans/**` (its `restart/` folder included), and `ledger/handoff/` for files named in one constant list (start with the six there now).
   - L2: a plan file under `group-plans/` that no line of the open sheet names refuses; `--prune` deletes it. `restart/` is exempt.
   - L3, in its 42d form: an open item whose PR field names a PR of this repo that is not open refuses. Take the open set from the merge tool's existing list (`merge --reviewed --json`), one read per push. A failed read is UNKNOWN and refuses, with "retry" as the remedy. The PR field names its repo when the PR is another repo's, and such a PR is not judged.
   - L4: a byte ratchet. A line over 2,000 bytes, or a file over 87,500 bytes, may not grow against the base tree; a shrink passes. Exempt from L4: `claude-settings-done-work.md` and `claude-settings-gripes-owner-decisions.md` (the owner's words live there).
   - L5: every item id open at the base is, at the head, in the open sheet or the done sheet, or named in `--dropped id=reason`. The reasons go into the commit message with their count.
   - Shape: every non-blank, non-heading line of the open sheet parses as an item line (a leading `- `, an id, a body, and the fixed tail ` | lane | state | PR <field>`), or the push refuses. Settle the exact form from the real sheet's item lines and state it in the tool's help text and in the record.
   - Cite: each id that moves to done, and each `--dropped` reason, carries a cite: a not-open PR of this repo, a decision slug, or an owner time. Without one the push refuses.
   - Handoff pointers (his added words): with `--handoff <path>`, each plan file under `group-plans/` that the session handoff names must have been read by that session since its last compaction (a Read tool call on that file in the session's transcript after the last `compact_boundary`; with no boundary, since the start). An unread pointer refuses; the remedy is "read it, or drop the pointer from the handoff". Reuse hooks/precompact_handoff.py's transcript and boundary lookup; do not copy it. "Recently" is read as "since the last compaction" because a compaction is when the session loses what a plan was for; that reading is the Sim Manager's and is told to the owner.
3. `lint/test_check_ledger.py`, written first by the test-author and shown red: one case per rule that refuses, and its passing twin; the UNKNOWN read; the two L4 exemptions; a `--dropped` with and without a cite; a handoff pointer read before the boundary (refused) and after it (passes); a cost pin (a clean push starts exactly N git processes and one merge-tool read). Fixtures are small made-up sheets, never the real ledger.
4. Records: rewrite docs/decisions/gripe-loop.md in place so it says where the lists live now and holds the rules above, with the owner's words and time; name `ledger/sim-manager` as the named exception to decision memory-is-never-a-rulings-only-home, and 42c (the record branch or the page) as the later route, in his words. State the cost in the record: one run per push; files read; git starts; one merge-tool read; one transcript scan when `--handoff` is given.
5. The old `push-ledger.py` is outside the repo; the Sim Manager deletes it when this merges. Say so in the record. Build no guard for it.

## Not in this PR
- The `hooks/ruling_home.py` and `hooks/feedback_guard.py:187` change of the 42a plan (a home on a ledger ref no longer counts). It is a second PR, after a list of live homes that point at ledger paths.
- Any cleanup of the real sheets. The Sim Manager brings them to the form after the tool exists.

## Failure classes
A limit met by deleting true open items; a check that only moves stale text somewhere unchecked; a rule with no red test; a refusal whose printed remedy that same tool refuses; a scanner fooled by `|` or backticks inside an item body.

## Done check
`verdict python -m pytest lint/test_check_ledger.py -q` passes; `bin/cheap-lints` passes on the diff; `bin/push-ledger <repo> "<msg>"` with no `--push` prints the problems for the real ledger folder without pushing.

## Report
30 lines or fewer: what was built, the item-line form chosen, each choice this brief did not make, the red run's proof, what is unverified.
