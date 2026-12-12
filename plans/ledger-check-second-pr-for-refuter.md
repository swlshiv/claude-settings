# Brief: second PR of step open-sheet-stays-current

Repo swlshiv/claude-settings. The first PR merged as PR 4251 (faf855d15, 00:32 CST Dec 4, 2026): `lint/check_ledger.py` (rules L1 to L6, SHAPE, CITE, HANDOFF, UNKNOWN), `bin/push-ledger`, `lint/test_check_ledger.py`, decision `gripe-loop`. Earlier plans, in this folder: `keep-current-route-plan.md`, `ledger-push-rules-holes-plan.md`, `ledger-push-check-round1.md`, `ledger-push-check-round2.md`. Read each whole before you plan.

## The owner's words (all by Mac mail, CST)

- 18:12 Dec 3, 2026: the staleness check "jumps the whole order to merge first since the leader staying lucid is most important".
- 18:21 Dec 3: 42a "approved"; 42d "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long"; "also ensure that it checks the pointers to the plan files that it has kept in its handoff that htey've been read recently".
- 17:59 Dec 3: "it promised me both a one time cleanup of the open work list + a mechanized way to stop letting go stale".
- 23:41 Dec 3: "ask where it's open work file lives too so you can surface it here on the mac i want to check it myself" (the pushed copy was 6 h stale).
- 23:47 Dec 3: "literally just look at this file holy fuck it's so long".
- 23:50 Dec 3: "closed items need proof before closing btw else it'll just close everything it's forgotten or that disagrees with potentially stlae rulings on main".

Build nothing beyond these words and the list below without a question first.

## What this PR holds (the plan settles order and split)

1. Done lines need proof (his 23:50 word). A new line on the done sheet must name a merged or closed pull request of this repo, read by REST, or an owner time found on the owner-decisions sheet. The check already makes both reads (rule L3 reads PR states; the owner-time read exists for N12). A new done line with neither refuses. An item that leaves the open sheet (rule L5) must land on the done sheet with that proof, or be named in `--dropped id=reason`.
2. A home on a ledger ref no longer counts. `hooks/ruling_home.py` and `hooks/feedback_guard.py` (about line 187 before PR 4252; find it now) accept a ruling's home on the ledger branch. Under 42d the sheet is a working copy, not a home: a ruling's home is a record on main, a rule, or the repo's todo or debt store. Find every reader that accepts a ledger ref as a home, and what would start to refuse (count the inbox items of the Sim Manager's inbox that rest on such a home; the file is `~/.claude/handoffs/fcd74fd0-e16f-4087-8b1b-a1b41ce392eb.inbox.md`, read only).
3. The push happens on time (`step:ledger-push-is-timely`). The pushed copy went 6 h stale while the owner wanted to read it. Rule `outcomes-mechanize-rules` bars a timer or watcher that costs more than it saves and any read on every tool call. Plan the cheapest form that fits it: for example the Stop-time handoff check, which already runs, reads the sheet's file time against the last push recorded by `bin/push-ledger` and names the push as owed when the sheet changed and no push followed within a limit. State its cost.
4. The three sheets pass the check. The open sheet was rewritten on Dec 3 (one section per lane; item lines `- <id> <what> | <lane> | <state> | <PR>`); the done sheet and the owner-decisions sheet were not. Run `bin/push-ledger` in its preview form on the real folder `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work` (read only: no `--push`, no `--prune`) and report the problem counts by rule. Plan how each class is cleared: by a sheet edit (the Sim Manager does those), or by a change to the check where the check is wrong. No check may be loosened to make the sheets pass.
5. The old tool goes: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\push-ledger.py` is outside the repo; the Sim Manager deletes it after the first push by `bin/push-ledger` succeeds. Nothing to build; name it in the done condition.
6. Review nits left from PR 4251, to fix here: F10 (no test that a pruned plan is absent from the pushed tree), F11 (the owner-time remedy text), F12 (`startswith(b"#")` against the heading regex), N11 (untested).

## Limits

- No check accepts more than today.
- No new long-lived process; no read on every tool call; a log needs a named reader.
- The ledger branch is public: no secrets or personal data.

## Wanted back

A plan of 60 lines or fewer: the acts in order, files and symbols, the split into PRs if one is too big, the risks, questions for the owner (each with options), and the check that proves each act. Each claim about the code carries its file and symbol.


---

# Plan: second PR of step open-sheet-stays-current

## Brief, word for word

Plan the task in this brief file; read it whole first, then the four earlier plan files it names: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ledger-check-second-pr-brief.md

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (read `git show origin/main:<path>` after `git fetch -q origin main`; do not switch branches; main now holds PR 4251 at faf855d15). Read only. Run no test suite and never `cheap-lints` in any form. You may run `bin/push-ledger` from origin/main in its preview form only (no `--push`, no `--prune`) against the folder the brief names, once, through `verdict` or with its output sent to a file in your scratch space, and report its counts.

Give back the plan the brief asks for, 60 lines or fewer, each claim with file and symbol.

## Plan, word for word

**Plan: second PR of step open-sheet-stays-current (the ledger check)**

Split the work into three PRs (A, B, C) built at once, and merge A first. The preview refuses 201 problems: 160 L2, 38 SHAPE, 3 L5. All of them are on the open sheet or in the plans folder; the done and owner-decisions sheets pass. Change B would refuse 0 of today's inbox items.

**Premises**
- P1 [read] PR 4251 is on main with the check, `bin/push-ledger`, its tests and decision `gripe-loop`. Source: `git log origin/main` faf855d159. Checked 2026-12-04. Holds.
- P2 [notes] "L3 reads PR states". Source: brief item 1. **Fails in part.** `check_ledger.py` `open_prs` reads only the set of open PRs, so a merged or closed PR looks the same as a number that names no PR. The record lists this gap (`gripe-loop.md` Unguarded). The REST home is `hooks/reread_check.py` `read_pr_states`, which returns OPEN, CLOSED, MERGED, NOTPR or None and reads at most 24 ids (`PROOF_MAX_IDS`).
- P3 [notes] "The owner-time read exists". Source: brief item 1. **Holds for `--dropped` only.** Done lines call `has_cite(line, opened, decision_file)` with no owner sheet (`check_ledger.py` `problems`, CITE branch), so the check reads only the form of a time on a done line.
- P4 [notes] "`feedback_guard.py` about line 187 accepts a ledger home". Source: brief item 2. **Fails in part.** Line 193 is now the import. `Homes._form_reason` and `HOME_KINDS` refuse a ledger path for `[ruling]` and `[task]` before git is read. Three readers do accept one: a closed note's file home (`closed_problem` → `_held`), a memory `home:` line (`ruling_home.run`), and step homes (`guard_handoff.py:354`). All three go through `ruling_home.resolve_values`, whose slow path `_list_refs` reads every ref. Changing that one spot covers all three readers.
- P5 [notes] "`bin/push-ledger` records the last push". Source: brief item 3. **Fails.** It writes nothing locally (`bin/push-ledger` `main` only prints, then deletes pruned plans). Item 3 needs a new write.
- P6 [notes] "The pushed copy is 6 h stale". Source: owner 23:41. True then. The branch tip is now 39f8368fa6, pushed at 00:37 Dec 4 by the old `push-ledger.py`. That script still skips every rule.
- P7 [notes] "The done and owner-decisions sheets fail the check". Source: brief item 4. **Fails.** The preview finds 0 problems there: L6 compares only to the base, done lines get no shape check, and both sheets are exempt from L4.
- P8 [read] The Stop-time handoff check runs: `precompact_handoff.py` `run_nudge`, with `_unflagged_missing` blocking once per handoff file time. Holds.
- P9 [read] The pointer check (owner 18:21) runs only with `--handoff`, and that flag is optional (`bin/push-ledger` `main`). Leaving it out skips the check.

**Preview (measured).** I ran `python bin/push-ledger &lt;repo&gt; preview --folder ...\claude-settings-ledger-work` at faf855d159, about 00:40 CST. Output: `C:\Users\SHIVAM~1\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\preview.txt`.
- Counts: L2 160 (159 of them in the base tree), SHAPE 38, L5 3. L1, L3, L4, L6, CITE and UNKNOWN: 0.
- HANDOFF: unknown, because I passed no `--handoff`.
- The open sheet changed at 00:42 during the run, so the classes below come from the current file and are a snapshot.

**Clearing each class (item 4)**
- **SHAPE, a sheet edit:**
  - 9 bare "Unplanned gripes:" labels and 2 prose header lines: make them `##` headings or move them to the README.
  - About 20 `- **...**` bullets with no id, and 2 `- [split]` lines: give each an id, or move the words to the owner-decisions sheet.
  - step:cpu-queue-all-heavy-work has text after its PR field: move that text into the body.
  - step:daily-runs-red and step:triage-act have no body: add one. `ITEM_HEAD` requires a body, and that stays.
- **L5, the check's words are wrong.** All 3 come from SHAPE. `kept` counts only lines that parse, so an id that is still on the sheet is told to move or drop. Fix in PR A: count an id-bearing bullet still on the open sheet as kept. SHAPE still refuses it, so nothing is loosened.
- **L2, a sheet act; the check is right.** Name each live plan in its item. Remove the rest with `--prune` plus `--dropped &lt;path&gt;=&lt;cite&gt;` (see Q2).

**PR A: the check** (`lint/check_ledger.py`, `lint/test_check_ledger.py`, decision `gripe-loop`)
1. A new done line is a non-blank, non-heading line of the done sheet that no base line starts (the inverse of `lost_lines`). Each new line needs proof:
   - `PR &lt;n&gt;` whose REST state is MERGED or CLOSED. NOTPR or OPEN refuses as CITE. None refuses as UNKNOWN.
   - Or `owner &lt;h:mm&gt;`, where that time is on the owner-decisions sheet at the head.
   - A decision cite no longer proves a done line, because the brief names only these two.
2. Extend `reread_check.read_pr_states` with optional `max_ids`, `budget` and repo, keeping today's defaults. Pass this repo by name: `_goal_pr_state` builds `repos/{owner}/{repo}`, which gh fills from GH_REPO first. That is the reason given at `THIS_REPO`.
3. The L5 wording fix. Then the review leftovers:
   - F12: `lost_lines` uses `HEADING` in place of `startswith(b"#")`.
   - F11: the `shape_remedy` and L5 remedy texts say the time must be on the owner-decisions sheet. I could not find the F11 review text, so the exact ask is unknown; this is planned from the brief's one line.
- Tests, by extending existing cases (test-practices P12):
  - Rows for merged, closed, NOTPR, open and unknown in `test_id_moved_to_done_with_not_open_pr_passes`.
  - Re-point `test_done_cite_with_real_decision_passes`, red then green, under the owner's 23:50 word (`outcomes-tests-are-statements`).
  - Done-line rows in `test_owner_cite_time_*`.
  - A `#3354 closed` row in `test_deleted_done_line_refused`.
  - N11: `test_unnamed_plan_refused_and_remedy_names_prune` also asserts `--dropped`.
  - F10: `test_clean_push_with_prune_removes_the_plan` lists the origin tree and asserts the plan is absent.
  - CostTests: one git process, one merge-tool read, and one REST read per new cited PR.
- Proof: each case is red on faf855d159 through `bin/red-run` and fails for its named cause (P2, P3), then green on the head. Then a green PR run or a lane-lint PASS.

**PR B: ledger refs stop counting as a home** (`hooks/ruling_home.py`, docstring of `hooks/feedback_guard.py`, `hooks/test_ruling_home.py`, `hooks/test_feedback_inbox.py`, item 6 of decision `memory-is-never-a-rulings-only-home`, the "Old script" section of `gripe-loop`)
- `_list_refs` drops `refs/heads/ledger/*` and `refs/remotes/*/ledger/*`. The constant `LEDGER_REF_PREFIX` lives in `ruling_home`. `bin/push-ledger` builds `BRANCH` from it (it already puts `hooks/` on its path, `bin/push-ledger:20`). `REMEDY` says so.
- What would start to refuse:
  - The Sim Manager's inbox holds 280 items (164 note, 67 question, 21 ruling, 28 standing). None is `[closed]`, and none has a home word under `ledger/`.
  - `home:` lines that name a ledger path, across all project memory folders: 0.
  - Two open notes, fb-1010-1 and fb-1036-8, name the ledger as a home only in their text. No guard reads that text, so they need a hand rehome.
- Tests: extend `case_deleted_path_and_unpushed_branch` (`test_ruling_home.py:582`) with a file that exists only on `ledger/x` (refuses), next to the unpushed branch (still resolves, P11). Extend `case_closed_note_with_a_home_passes` with a home that exists only on the ledger branch (blocks).
- Proof: red on faf855d159, green on the head.

**PR C: the push happens on time** (`bin/push-ledger`, `hooks/precompact_handoff.py`, `hooks/test_precompact_handoff.py`, CliTests, decisions `precompact-handoff` and `gripe-loop`)
- After a push the remote accepts, and only with `--handoff`, `bin/push-ledger` writes `~/.claude/state/handoff/&lt;session_id&gt;.ledger.json` holding the folder and the push time. It stays local, never on the public branch.
- In `run_nudge`, next to `_unflagged_missing`: when that file exists, read the time of each of the three sheets. If the newest sheet is newer than the push and the push is older than the limit (Q3), block once per that sheet time (key `ledger_mtime` in the existing `nudge.json`). The block names `bin/push-ledger` and the folder, which also answers the owner's 23:41 ask for where the open-work file lives.
- Cost:
  - Each Stop, in any session: one file-exists check. When the file is absent, nothing more.
  - In the session that pushed: one small JSON read and 3 file-time reads.
  - Writes: one small file per accepted push, about 2.7 an hour (the measure in `keep-current-route-plan`).
  - No new process, timer or log. The reader is this Stop check.
- Tests: extend `case_nudge` with an injected clock (P5). A push that is owed blocks once. The same sheet time stays silent. No state file costs one file-exists check, and a test pins that. In CliTests, a refused push writes no file.

**Order**
- Start three lanes at once.
- Merge A first. This follows the owner's 18:12 "merge first", and L6 is append-only, so a weak done cite written before A lands stays forever.
- Then the Sim Manager clears the open sheet and plans under A, runs the first checked `--push`, and deletes `push-ledger.py`.
- Done means: all three PRs merged, one checked push accepted, and the old script deleted.
- Each PR merges alone through the merge tool (merge-practices M3). A fix to a review finding gets a fix verifier (M6).

**Risks**
- A cleanup push that cites more than 24 PRs gets UNKNOWN unless A's step 2 raises `max_ids`.
- "The staleness check" in the 18:12 word may mean PR C. That would change only the merge order.
- A push without `--handoff` gets no reminder (Q4).
- The 276 KB done sheet only grows. Making it shorter is not on this list.
- The old script keeps pushing unchecked until the cleanup ends.

**Input Needed** (none blocks; the lanes build the parts no answer changes)
- **Q1.** Should a `--dropped &lt;id&gt;` reason still accept `decision &lt;slug&gt;`?
  - (a) Yes, as today.
  - (b) No: PR or owner time only, as for done lines. Recommended, because the 23:50 word names "stale rulings on main".
  - A dropped path keeps the decision cite either way.
- **Q2.** The owner-decisions sheet holds 356 of the 1,440 possible clock times, so a guessed `owner h:mm` passes about 1 time in 4. This affects done lines and all 159 plan drops.
  - (a) Keep time only.
  - (b) Require the time and the date on one line of the owner-decisions sheet. Recommended.
- **Q3.** How old may a push get before the Stop check names it as owed?
  - (a) 30 min. Recommended.
  - (b) 60 min.
  - (c) 2 h.
- **Q4.** Should `--push` require `--handoff`?
  - (a) Yes. Recommended: without it, the pointer check and the push reminder never run.
  - (b) Keep it optional.
- **Q5.** Which refs may hold a home?
  - (a) Every ref except ledger refs. Recommended, as the brief says.
  - (b) Main and the record branch only. Departs from: item 6 of decision `memory-is-never-a-rulings-only-home` ("some branch") and the test case at `test_ruling_home.py:582`.
- **Q6.** Does text added to the end of an existing done line count as a new line?
  - (a) No. Recommended, because L6 reads it that way.
  - (b) Yes: the added text needs proof too.

The preview finished, and no background task is still running.
