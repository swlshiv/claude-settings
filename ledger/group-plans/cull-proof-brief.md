# Task brief: no-loss proof for the decision-record cull (Roles lane, 10:35 CST Nov 29 2026)

Goal: after the cull, the decision store holds only rulings in force. A planner reading a concept page meets no dead record, and no ruling in force is lost.

Act: one draft PR that deletes whole dead records only. It regenerates the concept pages (`lint/hook_catalog.py --concepts`) and re-points every cite of a culled slug. It stays a draft for the owner. No splits; those are phase three. No record-branch or ruled-store write; that is triage's lease.

Design a mechanical check that proves the cull loses nothing, and close these four holes the Nov 28 refuter found. Source: /Users/shivinate/Developer/claude-settings-group-plans/decisions-by-concept-plan.md lines 141-158; read them.
1. Line-verbatim matching (`lint/diff_moves.py` `take_move`) cannot pass a real split. Say whether this matters when the cull has no splits.
2. "Owner quote" is undefined. Define it mechanically, the way the code already finds owner words. Look at lint/ruled_store.py (whitespace-normalised substring, line 17), lint/hook_catalog.py `render_concept` and its ruling-head readers, and the guards that read owner quotes.
3. "A check's code is its Home" lets a quote vanish. Close it, or state a Departs-from line.
4. cull-rules.md says "The cull runs first. No file moves or renames during it." Pick 14a (owner 21:29 CST Nov 28, "approved") runs the cull second, after the pages. Name the clash, and say which governs: the later ruling. Say whether the "no moves" part still holds.

Read: docs/decisions/cull-rules.md, lint/diff_moves.py, lint/ruled_store.py, lint/hook_catalog.py, lint/check_silent_undo.py, and the existing check that reads `Drops-lines` trailers.

Rules that govern:
- No growth check and no size budget (owner 19:09 CST Nov 25).
- One record per question, and rewrite superseded text in place.
- One home per capability: extend an existing check before writing a new one.
- A new check is shown red first on a named old commit.

Output, 60 lines at most:
- the check's design: inputs, the owner-quote definition, the pass rule, and its home (which existing file it extends);
- each of the four holes, marked closed (how) or as a Departs-from line;
- the test cases, red then green;
- the cite re-point method;
- the proof command for the draft.
