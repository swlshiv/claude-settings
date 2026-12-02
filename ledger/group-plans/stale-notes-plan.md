# Stale session-local notes: brief and plan (Plan opus, 09:03 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; read main with `git show origin/main:<path>`). Before you answer how the repo works, read docs/map/ first.

Outcome: a session never acts on a note that was true when written and went stale later. The owner's words (08:52 CST Dec 2, 2026): "isn't the fault here basically something about keeping old history rather than rewriting/ignoring/deleting what's no longer relevant? you basically had access to stale notes atop ur handoff which weren't stale to start with but got stale overtime but still had the ability to refernce them, ask an opus planner what to do about this and take it through a refuter and bring it to me".

The two incidents (both Dec 2, 2026, a long-running planner session called the Sim Manager, which keeps a ledger outside main and feeds four lane sessions):
1. About 03:00 CST it told a lane that a builder's comment-only edit of a test stays refused. Source: an old line in its own ledger sheet. The decision on main (docs/decisions/builders-cannot-edit-tests.md line 18, owner 2026-11-18 15:50) says such an edit is allowed. Withdrawn 03:07.
2. About 05:00 CST it told a lane that a cancelled lane-touched-tests run is not part of a merge's proof. Source: its own earlier note. The merge tool (merge/merge.py) refused the confirm on that cancelled run (rule git-never-merge-failing-ci).
In both, a session-local note stood in for the record on main and nothing marked the note as old.

Where such notes live (read these, sizes matter):
- The session handoff: C:\Users\ShivamSemwal\.claude\handoffs\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb.md (about 10,000 tokens; rewritten whole at each compaction; premises carry `Source:` and `Checked <date|never>`; rules in hooks/precompact_handoff_prompt.md and docs/decisions/precompact-handoff.md, docs/decisions/premise-format.md).
- The ledger sheets (plain files, pushed to branch ledger/sim-manager): C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md (read its size and its line that starts `- **NIGHT RUN, Dec 1`: one line that only ever grows, appended at each event), claude-settings-done-work.md, ledger/handoff/sim-manager-handoff.md (a Nov 29 handoff with a correction section stacked on top), ledger/group-plans/ (33 plan files).
- Lane notes folders (side-session-notes) and docs/notes/ on main.

Task: say what should change so stale session-local text cannot be acted on, at the least cost. Weigh at least these routes and pick: (a) rewrite-in-place discipline for the ledger (no append-only lines; a dated event log is history, which git keeps) with a check that enforces it; (b) a rule or guard that a word to a lane which states what a rule, guard or tool does must rest on a read of the record or code on main in this session (the repo already has guard `search-claim-matches-search` for Sheet check lines: hooks/, decision search-claim-matches-search; extend that home before building a second); (c) expiry or a `Checked` stamp on ledger lines like the handoff premises have; (d) delete the ledger's copies of anything main holds and keep pointers by id only. Say which existing rules already demand this and why they did not hold here (root CLAUDE.md: speak-rewrite-superseded-in-place, verification-report-unknown-reads "Verify a claim before you rely on it", building-memory-is-short-term, git-one-record-per-question, tokens-never-load-whole-doc).

Rulings to weigh as arguments, not walls: outcomes-mechanize-rules (tracking reads on demand, never on every tool call; a watcher must cost less than what it watches; state each cost: process starts, files read, how often); building-guard-needs-incident (met: the two incidents); building-one-home-per-capability; guard-guards-mistakes-only; the owner's standing order fb-0912-1 (after each compaction re-read the ledger handoff and all 33 plan files whole, about 77,000 tokens): say whether your route makes that order unnecessary.
Failure classes: a guard that false-alarms on honest words is spent; a rule with no check is the fallback, not the enforcement; never weaken a test.

Report, at most 40 lines: the cause in one paragraph (confirm or correct the owner's reading with evidence, file:line); the route you pick and why the others lose; each change with its home (file:symbol), its cost, and the red test that proves it; what is deleted or rewritten in the ledger now, one time; risks and false alarms; open questions for the owner as options with a recommendation.

## Plan, word for word

**Cause.** The owner's reading is half right: the ledger does keep history it should rewrite, but neither wrong word came from a note that "went stale over time".
- **Incident 1.** The source is `ledger/group-plans/claude-settings-gripes-facts.md:228` ("CLOSE WITHOUT A BUILD ... loosening would reverse a ruling"). It reached the ledger branch on Nov 29 12:43 (`fef7d45c8b`), 11 days after main allowed the edit (`52b2d0b2b6`, Nov 18 22:23, `docs/decisions/builders-cannot-edit-tests.md:18`). It was a paraphrase of main that was already false when written.
- **Incident 2.** The ledger held the true fact twice, both inside `claude-settings-open-work.md:90`: the 14:56 Dec 1 entry and "REFUSED 02:07 Dec 2", each a confirm refused on a cancelled lane-touched-tests job. I did not find the 05:00 word itself in the sheet. My inference is that it came from the true note "draft-only, outside checks.yml" (same line, 02:07 entry; handoff P16), stretched into a claim about the merge tool.
- **Shared cause.** A word about what a rule or tool does went to a lane with no read of main in that session. The volume made it worse: line 90 is 126,399 bytes of a 430,100-byte sheet, so it cannot be read as "one record".

**Route picked: (b) as the enforcement, (a) as a one-time cleanup plus a small cap, (d) one time with no check; (c) rejected.**
- **(a) alone loses.** It would have stopped neither incident; it only shrinks the haystack.
- **(c) loses.** The ledger has 559 sheet lines and 149 plan files (1,325,557 bytes) to stamp. In the session handoff, 12 of 22 stamps already read `Checked never`, which the stamp guard passes, so a stamp does not force a read.
- **(d) has no mechanical check.** A paraphrase cannot be told from a pointer, so it stays a one-time delete and a fallback rule.

**Why the existing rules did not hold.** All five are prose with no check on this surface.
- `speak-rewrite-superseded-in-place` is enforced only on the session handoff (`handoff-too-big`, prompt step 4), never on the ledger.
- `verification-report-unknown-reads` has no hook on a send.
- `building-memory-is-short-term` names memory files; the ledger is memory under another name.
- `git-one-record-per-question` covers records on main, so ledger copies escape it.
- `tokens-never-load-whole-doc` is contradicted by fb-0912-1 (77,000 tokens whole) and cannot be obeyed for a 126 KB line.
- The handoff's own line 8 ("READ THE RECORD ON MAIN") was written after the incidents and is also prose.

**Changes.**
1. **`Main check:` line, in the existing search-claim home.**
   - Form: `Main check: <path on main>[:line] -> <what it says>`.
   - Home: `lint/search_claims.py` (a new claim parser beside `sheet_check_claim`), `lint/report_guard.py:search_claim_problem` (Stop side), `hooks/guard_search_claim.py:hit` (send side). The decision `search-claim-matches-search` is rewritten in place to hold both forms.
   - Backing: a read-type call on that path after the last `compact_boundary`, by the session or an agent it spawned. Reuse `hooks/precompact_handoff.py:backed_premises`; do not write a second evidence reader. A `ledger/` path backs nothing.
   - Cost: one regex on a send with no cue. On a send with the line, it shares the one transcript read the Sheet check already makes. No process, file, log or timer.
2. **Demand side for that line.**
   - Fallback: lanes refuse a rule word with no `Main check:` line, as they already refuse a feed with no `Sheet check:`.
   - Mechanical arm, built only after a measure: a send that states a standing verdict outside quotes, fences and blockquotes ("stays/kept refused", "is no proof", "the guard/merge tool refuses/allows") and carries no line is refused. The remedy is one read plus one line.
   - Step 0: replay the arm over this session's past sends (the 47 MB transcript), label up to 50 hits, and build it only if honest words rarely arm.
3. **Sheet line cap, `sheet-line-grows`.**
   - Home: `hooks/guard_handoff.py`, beside `handoff-too-big`, with the path taken from `search_claims.SHEET_FILE_RE`.
   - Rule: an Edit or Write that leaves a sheet line over 2,000 bytes and longer than before is refused; a shrinking edit passes.
   - Cost: a path compare for other files; one read of the sheet per sheet edit.

**Red tests** (a test-author writes them, in `tests/guard/s43860-search-claim-send.py` and `lint/test_report_guard_sheet_check.py`):
- R1: the 03:05 word replayed with no read of the decision is denied.
- R2: "a cancelled touched run is no proof" with no line is denied.
- R3: a line whose read sits before the compact boundary is denied.
- R4: a line that names a `ledger/` path is denied.
- Allow cases: line plus a read after the boundary; a read by a spawned Explore agent; a merge-tool refusal relayed word for word in a blockquote; the past-tense report "PR 4145 confirm refused by the merge tool".
- Cost pin: a send with no cue opens no transcript.
- Cap: an append to line 90 is denied; a shrinking rewrite is allowed.

**Ledger, one time.**
- **Open sheet.** Rewrite line 90 and the other 20 lines over 2,000 bytes (209,781 bytes together, 49% of the sheet) to current state: one line per open PR with head and next act. Git on `ledger/sim-manager` keeps the log.
- **Ledger handoff.** Delete `ledger/handoff/sim-manager-handoff.md`. It is the Mac session's Nov 29 handoff with a "Windows restart" section at line 17 that "corrects lines below". Fold its still-true lines into the session handoff first.
- **Plan files.** Fix `gripes-facts.md:228` to a pointer (`see decision builders-cannot-edit-tests`). One Explore pass over `group-plans/` then deletes plans whose PR merged and replaces rule paraphrases with slugs.

**fb-0912-1.** This route makes it unnecessary. The handoff re-read is already forced by `handoff-unread`. A plan file is read whole only before a word that rests on it. The order also did not prevent incident 1: the stale file was reachable either way.

**Risks and false alarms.**
- The verdict-phrase arm is the one part that can fire on honest words, which is why step 0 gates it.
- A path-only match does not prove the right line was read. R1 forces a read of the cited file, not of the correct record.
- A lane's relayed read does not count, by design, as with Sheet check.
- The since-compaction test makes a long session re-read after each compaction: one Read per rule word.

**Open questions for the owner.**
1. Demand side: (a) lanes refuse plus the measured arm (recommended); (b) lanes refuse only; (c) judge every `path:line` cite in a send, which refuses honest relays.
2. fb-0912-1: (a) replace it with "read a plan before a word that rests on it" (recommended); (b) keep it.
3. Line cap: (a) build it at 2,000 bytes (recommended); (b) one-time cleanup only.
4. Ledger handoff: (a) delete after the fold (recommended); (b) keep it as a pointer.

## Refuter verdict (opus, 09:13 CST Dec 2, 2026): HOLDS WITH CHANGES (revise)

- The one-time cleanup carries most of the gain. The `Main check:` line would not have stopped either incident: it is opt-in, and incident 1's chain cited a real line on main (`red-run-trailer-on-test-commits:32`, about mutation tests) that a read would have backed.
- The verdict-phrase arm matches phrasing, not truth: all 12 sampled transcript hits were honest; incident 2's words did not match it.
- Reuse of `backed_premises` fails (hooks/precompact_handoff.py:868; its docstring says agent records are no evidence): the allow case for a spawned Explore needs `agent_searches`.
- The cap watches Edit and Write (14 calls on the sheet) and not the real write path, shell heredocs (274 calls). 21 sheet lines are over 2,000 bytes; several are dense single items, not logs (lines 171, 371, 409, 465).
- Incident 2's cause is UNKNOWN, not a stale note: the fact was true in the ledger and in the session's own send of 14:21 CST Dec 1 (transcript line 14104). A fact misremembered. Neither route fixes it.
- Incident 1's cause holds (pushed Nov 29 in fef7d45c8b; main allowed the edit Nov 18 in 52b2d0b2b6); when the line was written is unknown.
- Changes: (1) make the cleanup plus pointers by slug the primary act; (2) demote or drop the `Main check:` line; if kept, back it with `agent_searches` and a line match; (3) drop R1 and R2 unless step 0 passes; (4) the cap needs a shell arm or is dropped; (5) fb-0912-1 becomes unnecessary only after the plan-file purge.
