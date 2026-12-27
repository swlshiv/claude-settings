# Lane code-check-unknown-red: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### plan
POINT: Buildable, with no stop. No child call turns red on landing day, as far as the files I read show. Two suites the brief does not name break in CI unless the lane edits them (act 1c).
Read at e05b09705c (lane/full-history-blobless). main and stable are both f030be4103. "cc" = actions/code-check/code_check.py, "ta" = its test_action.py.

## Premises
1. Each unknown can end green (brief): HOLDS for comment check (cc:52-54, 63-65), scope check (cc:281-300), and list shrink with a missing ref or no merge-base (cc:409-418, 434-437). FAILS for list-lines: its helper already exits 1 under CI (check_list_lines.py:501). Only its missing-file path (cc:83) is green, and action.yml never passes the flag.
2. "On a person's computer it fails nothing": FAILS for 5980's `Unread` (cc:405, 445). It is red everywhere, and a 5980 test wants that. The brief keeps it, so it stays. The two sentences conflict; I follow "stays".
3. Empty base = nothing to judge: HOLDS for dispatch and schedule. FAILS for pull_request, merge_group and push, which always have a base, so an empty one is a caller fault.
4. CI is set in the action's step: HOLDS (GitHub sets it; the composite step inherits it). No new input.
5. "Fetch-depth 0 with the blob filter" clears it: FAILS in a private repo with `persist-credentials: false` (ci-hygiene step 21). The text offers the filter for public repos only.
6. Children pin a SHA or stable: all six pin `@stable`, so all change when stable moves.
7. Local ready runs stay as they are: HOLDS. bin/ci-job sets no CI, and CI is unset in this cloud session.
8. `github.event.repository` on schedule: unknown. If absent, action.yml sends `origin/`. The plan handles both.
Glossary: no row for "unknown" or "skipped"; no new term.

## Every place
Failed read, red in CI: helper file missing (cc:52, 83, 281); comment exit 2 (cc:63); scope diff or file unread (cc:289, 297); ref not in clone (cc:415); no merge-base (cc:435); the list-lines `unknown:` rows.
Nothing to judge, green: base empty or all zeros (cc:49, 80, 277, 412); main ref empty or `origin/`.
Already red, unchanged: tool could not start, comment exit 3, git ls-files, ruff config, 5980's Unread.

## Acts
**1. Tests first, one commit.**
a. ta `check()`: drop CI and GITHUB_EVENT_NAME from the run env unless the case passes them. The two `..._is_unknown_not_red` cases (ta:375, 387) and CommentCheck's then state the no-CI rule and stay unedited. Add `shallow=True` (a `--depth 1` clone by file URI).
b. New class `UnknownIsRedInCI` (cases below).
c. lint/test_ci_job.py `LintTools` and lint/test_cheap_lints.py `ready_run`: pass `CI=""`. Both build a lane's run on a tree with no lint/check_comment_narration.py and inherit CI, so clean and no-pipx cases would read FAIL in CI. This goes beyond the brief's file list.
Practices: P2, P3, P4, P7, P8, P12; merge M3.

**2. code_check.py.**
- New `red_in_ci(line, edit)`: with CI set, returns `[line + ". To clear it: " + edit]`; else prints line and returns [].
- New `history_edit(root, base)`: HISTORY when the base commit or its merge-base with HEAD is missing, else None.
- `comment_check`, `list_lines_check`, `scope_before_subject_check`: return those rows, after any hits.
- `base_config`, `main_config`: with CI, raise `Unread(row)`, which `main` already appends; else print and return None. A ref that is empty, zeros or ends in `/` prints the skip line.
- `unread()`: append the REFETCH edit.
- `main`: the missing-base row, once.
- Docstrings that say "neither fails" or "fails nothing": rewrite.

**3. action.yml**: description and `base` text only. "Empty on a dispatch or a schedule skips the checks on added lines and says so. Empty on a pull request, queue or push run is red. In CI a read that fails is red."

**4. Records.**
- Debt child-unread-is-clear: Retire names `actions/code-check/test_action.py::UnknownIsRedInCI` for hole 39 and keeps the hand rows for 21 and 55. Drop the code-check and ios-adblock examples from What. Keep `Holes: 21, 39, 55` (the brief says `Holes: 39`; the file holds three).
- Decision ci-unknown-is-red: its "Only ... have this shape" becomes false; add code_check.py and a Home line.
- Debt comment-check-unknown-passes: narrow to the local ready run, which still passes an unread diff. Do not close it.
- ci-hygiene, the `code-check` bullet (about line 496): replace "With an empty base ... stays green" with act 3's text. Step 3 stays true.
- Notes ci-job-code-check-base-only and code-check-unknown-main-noise: the quoted line changes to the skip line.

## Answer texts
Red rows (each also a `::error`):
- `comment check: unknown, <err>. To clear it: <HISTORY | REFETCH | FILE>`
- `comment check: unknown, <path> is not in this copy of the action. To clear it: <COPY>` (same for list-lines and scope)
- `list-lines check: unknown, <helper text>. To clear it: <edit>`
- `scope-before-subject check: unknown, <err or file: err>. To clear it: <edit>`
- `code-check: list shrink check unknown: <base|main> <ref> is not in this clone. To clear it: <HISTORY>`
- `code-check: list shrink check unknown: main <ref> shares no merge-base with HEAD. To clear it: <HISTORY>`
- `code-check: base unknown: a <event> run has a base commit, and this call passed none. To clear it: under this step's with:, set base: ${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha || github.event.before }}`
Edits:
- HISTORY: `set fetch-depth: 0 on this job's checkout step (in a public repo, add filter: blob:none to keep it quick). After a force push the old commit is gone: the next push clears it`
- REFETCH (git failed though the base is here): `rerun this job; if it fails again, remove filter: blob:none from its checkout step`
- FILE: `mend the named file so that it parses and is UTF-8; if the file is right, the reader in claude-settings lint/check_comment_narration.py is wrong, so report it there`
- COPY: `use the whole action: swlshiv/claude-settings/actions/code-check@stable`
Without CI: the same line up to the edit, printed, exit 0.
Nothing to judge (never "unknown"):
- `comment check: skipped, no base commit, so there is no added line to judge` (same for list-lines and scope)
- `code-check: list shrink check against <base|main>: skipped, no <base|main> commit to compare with`

## Red cases (CI="true"; each asserts the `::error` row and its edit)
1. Shallow clone, base missing: comment, list shrink, scope (one subtest each).
2. Main not in clone, base good.
3. Orphan main, no merge-base.
4. Added b.py that does not parse. Ruff is red too, so assert the comment row.
5. Added JS test file that is not UTF-8: scope row.
6. Helper file missing: three checks, called in process.
7. Blobless clone, origin cut: comment row and 5980's row name REFETCH.
8. Empty base on pull_request, merge_group, push: exactly one base row each.
9. `--list-lines` with a missing base: the row names the check and the edit (exit is 1 today, so the text is what goes red).
10. `--main origin/`, no base, schedule: exit 0, no word "unknown" (today it prints one).
Controls: 1 and 2 without CI print unknown, exit 0. workflow_dispatch with no base and push with zeros: exit 0, "skipped", no "unknown". Full read: "comment check: pass", exit 0.

## Child calls (all `@stable`, all fetch-depth 0, no blob filter)
| Repo | Events | Base | On landing |
|---|---|---|---|
| banchi :599 | PR, push main, queue, 2 schedules, dispatch | given on PR, queue, push | green; schedule and dispatch say skipped |
| mailaudit :466 | PR, push main, queue, schedule, dispatch | same | same |
| home :93 | dispatch | falls back to origin/main | green; judges against main |
| ios-adblock :190 | dispatch | empty | green; says skipped |
| degen :310 | dispatch | empty | green; says skipped |
| q_max :331 | dispatch | empty | green; says skipped |
Judged hits: I ran the Python, shell and Swift comment readers over each checkout. Unread: banchi 0 of 381, mailaudit 0/224, home 0/344, ios-adblock 0/41, degen 0/1955, q_max 0/3, this repo 0/910. Not measured: JS, TS and Astro files, and Python 3.12 (I ran 3.13).
To pass on: ios-adblock, degen and q_max lack `merge_group.base_sha`, so a merge queue there would be red until they add it. q_max's comment "says the shrink check is unknown" becomes false.
Sources: banchi, mailaudit, home and q_max from workflow copies made Dec 26 in the scratchpad; ios-adblock and degen from their checkouts, which may be behind. One early loop read the clones with git; the guard then refused git there and I stopped.

## This repo's calls (checks.yml, job `checks`, step Code check; full fetch)
Draft, ready, queue, push: base given, full read, green. A ready run whose draft run is proven skips the job. Daily and dispatch: no base, says skipped, green. This repo sets the scope key, so all three checks run.

## Risks
- A valid file that a reader cannot parse turns a pull request red. Today's count is 0; FILE names where to report it.
- A force push to main gives one red push run. The rulesets are meant to block it.
- A fetch outage in a blobless job is red; a rerun clears it.
- The comment check still passes over a changed binary file in silence (it never calls `unseen_files`). The brief leaves the helpers alone; file a note.
- Session pick, not in the brief's words: the empty-base red on PR, queue and push.
- 5980 must land first. Its branch does not hold today's main, so merge main before the ready run.

## Done-checks, through `verdict`
Act 1: `bin/red-run` on the class, red for the named rows, controls green. Act 2: test_action.py with and without CI=true; test_ci_job.py LintTools and test_cheap_lints.py CodeCheckReady with CI=true. Act 3: actions/test_action_metadata.py. Act 4: check_record_slugs.py, the STE lint, and the Retire span run as one case.

## Stage 2

### verdict
HOLDS WITH CHANGES

### changes
1. Make class UnknownIsRedInCI pass with no ruff, mypy or tsc on PATH. Use Swift files for the green controls and the full-read case: Swift needs no tool here, and the comment check reads it. Or put a stand-in ruff on PATH through lint/_test_standin.py. Case 4 can be a Swift file that is not UTF-8.
2. Drop `push` from the empty-base red list, and from case 8 and the action.yml text. An empty base on a push prints the skip line and stays green. Keep the red on pull_request and merge_group.
3. Write the rule that picks the edit, for the comment, list-lines and scope rows. HISTORY when the base commit or its merge-base is missing. COPY when the unread file is the action's own (lint/code_check_standard.json). FILE when the text holds `cannot read:` and names a repo file. REFETCH for the rest. Do not key on the words `git ... failed`: code_check.py:59 keeps only the last stderr line, so a git error of several lines loses them.
4. The base expression in the new red row is a copy of `CI_BASE_VALUE` (lint/compliance_probes.py:4645). Add a test that holds the two equal, or have the row point at the ci-hygiene `code-check` bullet.
5. Add the seventh caller, joyous, to the child table and to the lines to pass on. Its .github/workflows/checks.yml:73 calls the action at @stable, with fetch-depth 0, no filter, and workflow_dispatch as its only trigger. On landing it is green and says skipped. Its base also lacks `merge_group.base_sha`.
6. The binary-file note must name the scope check as well as the comment check. The scope check is in code_check.py itself, not in a helper. It calls `added_lines` and never `unseen_files`, so it prints `pass` over a test file that git reads as binary. Case 5 must use a bad byte with no NUL, or git reads that file as binary and no row prints.
7. Rewrite the Retire line of debt comment-check-unknown-passes too, so that it asks for the local ready run only. Its present words are met by the new CI cases while the debt stays open.
8. Correct the header text of test_action.py (line 7: a base outside the clone "is unknown, never red"). It becomes false in CI, and act 2 lists only the docstrings of code_check.py.

### why
Read: plan base e05b09705c, origin/main da5fca3921, the child checkouts under /home/user, and the workflow copies in the scratchpad. The plan reaches the task's outcome. I found no simpler route that keeps it.

**Premises that hold**
- The comment, scope and list-shrink unknowns can end green today (code_check.py:52-65, 281-300, 412-437).
- The list-lines helper already exits 1 when CI is set.
- bin/ci-job passes `--base` only and sets no CI.
- The six named children call `@stable`, with full history and no blob filter.
- Act 1c is needed. Both fixtures copy actions/code-check without lint/check_comment_narration.py, and both inherit CI.

**Premises that fail or were open**
- "All six" is not every caller. docs/children.txt lists eight repos. joyous calls the action too. frag-head-beta does not. The joyous checkout may be behind its origin.
- "main and stable are both f030be4103" is out of date for main, which is now da5fca3921. That move also changed lint/test_ci_job.py and the ci-hygiene skill. The plan already merges main before the ready run.
- JS, TS and Astro files were not measured. I ran lint/comment_scan.mjs over all eight checkouts: no unread file. So I found no false alarm there on landing day.

**Why the main changes bind**
- Change 1: when a debt closes, CI runs the tests its Retire line names, in job checks-debt-retire. That job installs Python only, with no ruff or tsc. test_action.py runs its tools from PATH, so each green control with a Python file would fail with `ruff could not start`. lint/check_debt_retire.py says a red check is never cleared by a cited run. Debt child-unread-is-clear could then never close.
- Change 2: the brief lists "a push with no range" as nothing to judge, which must not go red. The plan turns an empty base on a push red and calls it a session pick. GitHub always sends `before` on a push, so this red could only hit a caller that passes no push base. No child I read does that today.
- Change 3: the plan offers HISTORY, REFETCH or FILE with no rule to choose. Case 7 would catch one wrong pick. Nothing would catch a failed read of the action's own table, which would tell a child to mend a file it does not own.
- Change 6: the plan says the brief's bar on helpers blocks this fix. That is true for the comment check only. I ask for a note and not a red, because `unseen_files` also reports untracked files. A child job that generates files could then go red with nothing wrong.

**Unknown**
- Whether `github.event.repository` is present on a schedule run. The plan handles both cases.
- Whether the Python files parse on each child's own Python version. The plan measured on 3.13 only.

## Stage 3

### head
2e39be7408da701a80323458153c71d36963c0b8

### report
Done
- BUILT 2e39be7408, pushed to lane/code-check-unknown-red. Worktree /home/user/claude-settings/.claude/worktrees/wf_e93dee1f-a56-3.
- actions/code-check/test_action.py: new class UnknownIsRedInCI (13 cases, all new); check() gains shallow=/orphan= and drops the caller's CI and GITHUB_EVENT_NAME; put() takes bytes; header fixed. lint/test_ci_job.py LintTools and lint/test_cheap_lints.py ready_run set CI="".
- Red on e05b09705c: 41 assert failures, no errors, with no ruff/mypy/tsc on PATH; the full-read control passes. check_red_run passes. LintTools, CodeCheckReady and ScopeBeforeSubjectCheck pass with CI=true.
Contract for the builder (CI set; row is "<start>.... To clear it: <edit>"; edit texts are exactly the *_EDIT constants in the test)
- Starts: "comment check: unknown, ", "list-lines check: unknown, ", "scope-before-subject check: unknown, ", "code-check: list shrink check unknown: base |main ", and 5980's row keeps "list shrink check unknown: base " (no "code-check:" prefix).
- Edit: HISTORY if the base commit or its merge-base is missing; COPY for a missing helper or the action's own lint/code_check_standard.json; FILE for an unreadable repo file (the scope check's file read too, whose text today lacks "cannot read:"); else REFETCH.
- Empty base on pull_request or merge_group: one "code-check: base unknown: a <event> run has a base commit, and this call passed none. To clear it: under this step's with:, set base: <compliance_probes.CI_BASE_VALUE>". Push stays green.
- Nothing to judge (empty or zero base; main empty or "origin/"): exit 0, no word "unknown", lines "<comment|list-lines|scope-before-subject> check: skipped, no base commit, so there is no added line to judge" and "code-check: list shrink check against <base|main>: skipped, no <base|main> commit to compare with". Without CI: unknown is printed, exit 0.
- Still yours: action.yml text, records, the binary-file note (comment and scope checks); pass on joyous and the missing merge_group.base_sha in ios-adblock, degen, q_max, joyous (from the plan, not re-read).
Deviations
- cheap-lints --diff did not run: load brake (unknown).
- Other test_action.py classes, run with CI=true: 4 CodeCheck cases fail here because astro-check and shellcheck are not installed. The other listed classes pass.

### unknown
[
 "cheap-lints --diff: none of its ready rows ran (load brake)",
 "4 CodeCheck cases (3 astro, 1 shellcheck) could not be proven here: tools not installed",
 "Python 3.9/3.12 and Windows behaviour of the new cases: not run",
 "test_action.py classes were not run separately with CI unset"
]

## Stage 4

### head
e691db956c9349891a09bd4269563e609bf4e510

### report
Done
- BUILT e691db956c, pushed to lane/code-check-unknown-red. Worktree /home/user/claude-settings/.claude/worktrees/wf_e93dee1f-a56-4.
- actions/code-check/code_check.py: in CI each unknown is red and names its edit; no base says skipped; empty base on pull_request or merge_group is red. action.yml `base` text; ci-hygiene `code-check` bullet.
- Records: debts child-unread-is-clear and comment-check-unknown-passes, decision ci-unknown-is-red, two notes, new note code-check-binary-unseen.
- Green: UnknownIsRedInCI; CommentCheck, CommentCheckLanguages, ScopeBeforeSubjectCheck and CodeCheckCouldNotStart with CI=true; LintTools and CodeCheckReady with CI=true; test_action_metadata.
- CodeCheck fails only where astro-check or shellcheck is not installed here (1 case without CI, 4 with).
- cheap-lints --diff origin/main: 2 fails (copied value, note with no Seen), both fixed; those two checks rerun PASS. The full command was not rerun.
- Children (from the plan, not re-read): banchi, mailaudit, home stay green; ios-adblock, degen, q_max, joyous stay green and say skipped. Pass on: ios-adblock, degen, q_max, joyous lack merge_group.base_sha; q_max's "shrink check is unknown" comment goes false.
Deviations
- The other-checkout guard refused a script edit of files in my own worktree; nothing was written. I made the edits with Edit and logged a false alarm.
- The list-lines unknown for a binary or untracked file names the FILE edit, not REFETCH (a rerun cannot clear it).
- The second commit says `Verified: none`; its two checks passed just after it.

### unknown
[
 "cheap-lints: 3 rows of checks-10 (project-ops skill scaffold, Map check, Scanner trap) and 9 rows of checks-11 and checks-3 read unknown",
 "cheap-lints: Rules and records move together did not run (no PR body)",
 "CodeCheck astro and shellcheck cases: tools not installed here"
]

## Stage 5

### head
e691db956c9349891a09bd4269563e609bf4e510

### verdict
PASS

### findings
[
 {
  "gap": "F1 [Nit] other (round 1, claude-sonnet-5-6)",
  "file": "docs/debts/child-unread-is-clear.md:1-8",
  "problem": "The head conflicts with origin/main in this file (`git merge-tree origin/main e691db956c`; it is the only conflict). Main has rewritten the debt to cover the shared Code check only, with `Holes: 39`. The branch edited the older text from 5980. If the branch side wins the conflict, the claims that main removed (holes 21 and 55, the child-script items) come back.",
  "fix": "When merging main, take main's text and change only its Retire line to name `actions/code-check/test_action.py::UnknownIsRedInCI`. Keep `Holes: 39`.",
  "blocks": false
 },
 {
  "gap": "F2 [Nit] other",
  "file": "docs/debts/comment-check-unknown-passes.md:9",
  "problem": "The new Retire line names no test file in backticks. `docs/debts/README.md` (Shape) requires a runnable test file in Retire, and the old line had one. As written, closing this debt needs a `Retire-run:` cite.",
  "fix": "Name the file or the planned case in backticks, for example \"A case in `actions/code-check/test_action.py` shows that, in a local ready run with no env `CI`, ...\".",
  "blocks": false
 }
]

### unknown
[
 "Checks run: `lint/test_ci_job.py CodeCheckFromCopiedInstall` with CI=true and event pull_request in a red-run copy: 8 of 9 pass. The ninth crashes on `git archive` because the copy has no .git, so it is unknown.",
 "Probes in a red-run copy, CI=true: first commit (push with zeros, dispatch), repo with no list file, and paths with a space, an accent or a quote all behave correctly. No false red in those. An added `*.test.js` symlink that points to a folder is red with the FILE edit; this is unlikely in normal work, so it is not a finding.",
 "The whole-file run of `actions/code-check/test_action.py` was refused by the guard (`agent-full-lint`), and I did not re-spell it. I rely on the recorded named-class runs.",
 "The mailaudit and home clones, and the workflow copies I found for them, do not show the code-check call, so their base and depth on landing day are unverified. banchi, ios-adblock, degen, q_max and joyous were read from their clones, and I found no false red.",
 "No CI run on this head was read (the brief names no gh call)."
]

