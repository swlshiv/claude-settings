# Lane rules-lines-uncommitted: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### head
e86b89720ac1904df0bde435e61105fa73f4b4f2

### report
Done:
- BUILT (tests only), pushed to lane/rules-lines-uncommitted (5020ac4f91, e86b89720a), base da5fca3921. Worktree: /home/user/claude-settings/.claude/worktrees/wf_bccc385a-a12-1.
- New class LinesUncommitted (lint/test_compliance_probes.py): 7 red on da5fca3921 by assert, clean/test/note/ignored/renamed-test control green. `Repo.write` gained `stage=False`.
- Extended the cheap-lints owed-lines case (lint/test_cheap_lints.py): with an uncommitted rule file the owed lines still print. A mutant that exits 2 there turns it red (1 failed).
- Checks: classes CheapLints and AlignedLines pass; check_red_run passes; cheap-lints --diff 53/53 (run before the second commit, which renames one case).

Builder contract:
- probe_lines: run one `git status`. A staged, unstaged or untracked (not ignored) rule file or decision record, a deleted record included, gets exactly one stderr line that contains "not committed" and each path. Exit 2.
- Paths are plain: no git quotes, no `->`; a rename names the new path; list every file inside a new folder (`-uall`).
- Name no unchanged, test or note file. The committed lines still print on stdout. Otherwise exit 0 with no output. State what an empty answer means in the usage text.
- bin/cheap-lints `print_owed_lines` drops all lines on a non-zero exit. It must still print them on exit 2 and keep "not read" for a base it cannot read. This file is outside the brief's "that function only".

Deviations:
- Two commits: the first push missed one unstaged edit, so its Case line names `test_a_deleted_record_is_named`, which the second commit adds. No force push.
- A deleted rule file has no case: it owes no line. The builder may choose either answer.

Next:
- Debt rules-lines-miss-uncommitted is not on main, so the parent rewrites its Retire line to name class LinesUncommitted.

### unknown
[
 "Windows result of the new cases",
 "Whether the whole lint/test_compliance_probes.py and test_cheap_lints.py files pass in CI: only the touched classes and AlignedLines ran here"
]

## Stage 2

### head
bb17c0b5c963bbfe1bb3a003338ef5386c243ebc

### report
Done:
- BUILT, bb17c0b5c9 on lane/rules-lines-uncommitted (origin/main 09fdbcf4e1 merged in first, clean). Worktree /home/user/claude-settings/.claude/worktrees/wf_bccc385a-a12-2.
  - lint/compliance_probes.py `probe_lines`: one `git status`. Uncommitted rule files and records are named on one stderr line, exit 2. The committed lines still print.
  - `main_lines`: the usage text says what an empty answer means.
  - bin/cheap-lints `print_owed_lines`: still prints the lines on that exit 2. It keeps "not read" for other failures.
  - Debt rules-lines-miss-uncommitted: the Retire line names class LinesUncommitted.
- Checks: LinesUncommitted, AlignedLines, AlignedTemplate PASS; CheapLints PASS.
- cheap-lints --diff origin/main: no fail, but only 32 of 54 passed; the rest are unknown. A rerun did not run (load brake).
- A deleted rule file is not named, since it owes no line.

Deviations:
- bin/cheap-lints is outside the brief's "that function only"; the test-author's contract needs it.

Next:
- The draft PR's CI run has to prove the unknown checks.
- Limit, not tested: with an uncommitted rule file, the committed lines are still judged against the working-tree text, so they can be wrong until the commit. Exit 2 flags that state.

### unknown
[
 "cheap-lints --diff: Comment narration, Git argument lists, Glossary homes, Retired names and its fixture suite, Silent undo, Ruling kind, Mod version bump, Stable readers (no verdict line)",
 "cheap-lints --diff: the checks-10, checks-11 and checks-3 rows (ci-job printed no line). The log shows the live checkout's bin/ci-job path missing mid-run",
 "cheap-lints --diff rerun did not run: 5-minute load 4.11 per CPU, limit 4.0"
]

## Stage 3

### head
bb17c0b5c963bbfe1bb3a003338ef5386c243ebc

### verdict
PASS

### findings
[
 {
  "gap": "F1 [Nit] Silent failure: cheap-lints drops the new warning",
  "file": "bin/cheap-lints:62-69",
  "problem": "On exit 2 with an uncommitted rule file, print_owed_lines prints only the committed lines from stdout. It drops the stderr line that names the uncommitted files. With no committed line it prints nothing, so a cheap-lints run before the commit still reads as 'no line is owed'. The answer there is the same as on main, and brief point 4 asks callers to keep their answer. Found by reading the code.",
  "fix": "Also print done.stderr, the one 'lines: not committed ...' line, in the exit 2 branch.",
  "blocks": false
 },
 {
  "gap": "F2 [Nit] other: merge in progress is named although it will owe nothing",
  "file": "lint/compliance_probes.py:2780-2797",
  "problem": "Probe on this head: in a `merge --no-commit` of the base, a rule file that only the base changed gives exit 2 and 'not committed ... docs/rules/a.md'. After the merge commit, base...HEAD does not hold that file, so it owes no line. The state lasts only until the commit.",
  "fix": "Keep it as a named limit, or skip files equal to the base ref's copy.",
  "blocks": false
 },
 {
  "gap": "F3 [Nit] other: a mode-only change is named",
  "file": "lint/compliance_probes.py:2792",
  "problem": "Probe on this head: chmod +x on an unchanged docs/rules/a.md gives exit 2 and says its lines are missing. diff_changes leaves a mode change out, so it would owe none. This is unlikely in normal work.",
  "fix": "Leave as is, or note it.",
  "blocks": false
 },
 {
  "gap": "F4 [Nit] other: the paid debt stays open",
  "file": "docs/debts/rules-lines-miss-uncommitted.md:7",
  "problem": "This head meets the Retire condition, but the record is only reworded, so main will list a paid gap as an open debt. The brief asked for the rewrite. A debt closes when its file is deleted (decision debt-close-runs-retire).",
  "fix": "Delete the debt file, here or in the parent's debt-closing pull request, so that its Retire check runs.",
  "blocks": false
 }
]

### unknown
[
 "Checks that did not run locally: the builder reports only 32 of 54 cheap-lints passed and the rest unknown. The draft PR's CI run has to prove them.",
 "I replayed no suite. I relied on the recorded red runs on da5fca3921 and the builder's recorded PASS for LinesUncommitted, AlignedLines, AlignedTemplate and CheapLints.",
 "Probes on this head (red-run): a clean linked checkout, a nested folder under .claude/worktrees, a clean submodule and a dirty submodule each gave exit 0 with no output. A clean CI checkout follows from the clean case. No CI action calls the lines mode; the only code caller found is bin/cheap-lints.",
 "Builder's named limit, not tested: with an uncommitted rule file, the committed lines are judged against the working-tree text.",
 "Review was by Sonnet 5.6 (claude-sonnet-5-6), round 1."
]

