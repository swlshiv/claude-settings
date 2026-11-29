**Cull no-loss proof plan (PARTIAL: the check and the draft are planned; the dead list comes from the audit lanes)**

Home for the check: a new "lost quote" read added to `lint/check_silent_undo.py` (the check that already catches dropped work and reads `Drops-lines` trailers). It lands in its own PR first, because the cull draft may only delete. Files: `lint/check_silent_undo.py`, `lint/test_check_silent_undo.py`, `docs/decisions/silent-undo-check-design.md`.

**Premises** (format from decision `premise-format`; all checked 2026-11-29 at 8dc2126d70)
- P1 [read] `take_move` matches whole lines exactly. Source: lint/diff_moves.py:49. **Holds.**
- P2 [read] The ruled store matches text with whitespace collapsed. Source: lint/ruled_store.py:17, `_norm` :293. **Holds.**
- P3 [notes] Cull-rules says "a check's code is its Home". **Fails as worded.** The record says "Delete a decision ... that a guard or check fully enforces" (cull-rules.md, Ruling bullet 1). The hole is still real: 27 records name `Home: hooks/guard.py`.
- P4 [ruling] "The cull runs first. No file moves or renames during it." Source: cull-rules.md, bullet 4. **Holds.**
- P5 [ruling] Pick 14a (owner 21:29 CST Nov 28, "approved") runs the cull after the pages. Home: NO HOME YET. It is not on main, and not in the store at 38366d1a5f. **Holds as a ruling, with no home.**
- P6 [ruling] No growth check and no size budget. Source: guard-split-by-family.md:12. **Holds.** The read caps nothing.
- P7 [measured] No store entry's `lands_in` path names a record (2 entries have one, both CLAUDE.md). So a delete reopens no entry. **Holds.**
- P8 [measured] None of the 23 record deletes in main's history lost an owner quote under the rule below. So no old commit can show the red; test cases on the old check code carry it. **Holds.**
- P9 [notes] A dead list exists. **Unknown.** cull-audit-brief.md is only the brief.

**The check**
- **Inputs:** the range's old and new trees (check_silent_undo.py `check` :943), each record file the range deletes whole, and that record's `Home:` file at head.
- **Owner quote:** a span in straight or curly double quotes, outside code spans and fences. It must sit in a unit (one paragraph, list item or table row) that matches question_form.py `_OWNER_DATE` (:2725) or answered_claims.py `OWNER_CITE` (:50). Both are imported, not copied. This excludes 1619cf09eb's placeholder `"Challenger"`, which has no date.
- **A quote survives** when its text, with whitespace collapsed (ruled_store.py `_norm` :293) and curly quotes folded to straight, appears in one of these at head:
  - a record file, but not notes, the old notes file or tests;
  - CLAUDE.md;
  - the deleted record's `Home:` file;
  - a concept page, outside its generated block.
  - A quote under 3 words must also share its date or HH:MM with the unit it survives in.
- **Pass rule:** every owner quote of every deleted record survives. Cost: runs only when the range deletes a record; one `git show` per deleted record, one `cat-file --batch`. No process stays running and no file is written.
- **Escape:** a plain `Drops-lines` path reason (`allowed` :161, `judge` :189) does not excuse a lost quote. Otherwise the check's own remedy text would defeat it. The only excuse is `Drops-lines: <path> -- superseded by <slug>`, and the read checks that `<slug>` is a record at head with a later owner date.

**The four holes**
1. **Closed (no effect on the cull).** The read matches substrings over collapsed text and never uses `take_move`. A quote wrapped onto new lines still passes, so phase-three splits can reuse it. Quotes lost by editing a kept file are not judged.
2. **Closed.** "Owner quote" is defined above, using the code's existing owner-date readers.
3. **Closed, no Departs-from line.** Only the named `Home:` file counts among code files. A record whose quote is not there stays. This matches cull-audit-brief.md line 10.
4. **Clash named.** cull-rules bullet 4 says the cull runs first; pick 14a (the later ruling) runs it after the pages, and 14a governs the order. "No file moves or renames" still holds: the proof refuses any rename row. The draft rewrites that bullet in place to cite 14a.

**Tests** (in lint/test_check_silent_undo.py; red on 8dc2126d70 through `bin/red-run`, green after the build; test-practices P2 and P3; P4 for messages that name one cause; P7: each case first asserts the reader found the quote)
- Red:
  - a lost quote;
  - a quote missing from the `Home:` file;
  - a short quote with no matching date;
  - a quote surviving only in docs/records.md, a note or a test;
  - a quote surviving only in another file the same PR deletes;
  - a plain `Drops-lines` reason (no excuse).
- Green (cases the rule allows, test-practices P11):
  - a quote rewrapped in another record;
  - a curly-quoted span that survives with straight quotes;
  - the quote in the `Home:` file's docstring;
  - the "Challenger" placeholder;
  - a valid `superseded by` excuse;
  - an edit with no file deleted.
- Real-data control (test-practices P8): replay e2202e03aa ("Fix the hook" kept). All 23 past deletes give 0 findings.
- Mutant: drop the `Home:` file from the places searched, and the "missing from Home" case must go red.

**Acts**
1. **Check PR.** Test-author, then builder, then a reviewer (it changes a check's verdict). It merges on a green run or lane-lint PASS (merge-practices M3).
2. **Dead list from the audits, then keep these records out of the cull:**
   - any record whose path is named in non-test code (38 paths);
   - any record named in a store `supersedes` ref;
   - any record whose delete raises a reversal finding;
   - the always-kept list in cull-audit-brief.md.
3. **Draft PR, in this order of commits:**
   - deletes plus the `- record:` lines removed from concept pages (`run_concepts` refuses a deleted member, hook_catalog.py:1137);
   - `hook_catalog.py --concepts`;
   - cite re-points;
   - the cull-rules bullet rewrite.
   - After any merge of main, regenerate the pages; never merge them by union (merge-practices M7).

**Re-pointing cites**
- For each culled slug, run `git grep -n -w -F` over tracked Markdown. Leave out docs/records.md (the merge tool rebuilds it) and the generated blocks.
- Rewrite each hit to the record's live home:
  - superseded: the newer record's slug;
  - fully enforced by code: `file.py` `function` (stale_cites checks the name);
  - finished act: the commit, with a short plain name.
- STALE001 catches any path cite left over.
- Hits in docs/debts/notes.md cannot be edited, because that file takes deletes only. Keep that record.

**Proof for the draft** (each through `verdict`)
- `python3 lint/check_silent_undo.py --upstream origin/main --head HEAD --strict`
- `python3 lint/hook_catalog.py --check`
- `python3 lint/stale_cites.py --range origin/main...HEAD`
- `git diff --name-status -M origin/main...HEAD -- docs/decisions` shows only D rows.
- No `Drops-lines:` line in `origin/main..HEAD`.
- The per-slug residue grep prints nothing.

**Risks**
- Only about 550 of 1902 owner-marked units carry a quote (measured). Owner rulings with no quote marks rest on the audit's judgement, not on the check.
- The read runs on every PR and in the merge tool. Measured false-alarm rate on past deletes: 0 of 23.
- A date written in another format makes a short quote fail. That keeps the record, so nothing is lost.

**Input needed** (none blocks the work)
- **Pick 14a's home:** triage files it in the store, or the draft's rewrite of cull-rules is its home. Recommend the rewrite. It files an owner ruling, so it needs a reviewer.
- **Cull-rules' "Time box: Monday 2026-10-19"** looks stale. It is unmeasured whether anything still reads it. Recommend deleting it with your grant.
- **The `superseded by` excuse versus no excuse at all.** Recommend the excuse: without it, no record that was replaced could ever be deleted, which is stricter than cull-rules (test-practices P11).
- **Cites of culled slugs in child repos:** unknown. Checking them is work in another repo, so I need your word first.

**Unstarted:** the dead-list audits; the cite-form extension of STALE001 for "decision `slug`" cites, which today needs a grep.

No background tasks were started.