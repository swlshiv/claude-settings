#!/usr/bin/env python3
"""Guard for the one required check of .github/workflows/checks.yml: the `all-jobs-passed` job.

Branch protection requires that one check (actions/all-jobs-passed). It fails on a needed job that failed, was
cancelled or was skipped, so every job all-jobs-passed needs must run on a pull_request. This file proves:
all-jobs-passed needs exactly the jobs that run there, derived from the file and not from a copied list; only the shard
jobs (test_windows_split.SHARD_VAR) and the macOS jobs (daily and dispatch only) stay off it; a needed job has no job-level
if; the job's shape, its own if (a ready pull_request, or a draft run scoped fast with pr_full "false") and its checkout pin;
the action's pin form (`@stable` only, ruling 68b); scope runs on a draft PR too (the draft run is the fast-PR form); and
ci-done needs all-jobs-passed.

Stdlib only, no PyYAML. CHECKS_YML overrides the path (red runs on a scratch copy).
Run with:  python3 lint/test_all_jobs_passed.py -v
The rules live in lint/all_jobs_passed_rules.py. A child repo's workflow is checked with:
python3 lint/all_jobs_passed_rules.py --workflow PATH
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_windows_split import CHECKS, CHECKS_DEBT_JOB, CHECKS_JOB, LINUX_GUARD_JOBS, MACOS_JOBS, all_jobs, eval_value, eval_with, job_if_of, yaml_scalar  # noqa: E402  the one home of the checks.yml path, the job names and the guard shards
from test_windows_split import ALL_JOBS_PASSED_JOB, INSTALL_JOBS, LINT_FAMILY, PUSH_OFF_SHARDS, RECORDS_ONLY_CONDITION, SHORT_RUN_OUTPUT, SUITE_FLAG, short_run_heavy_jobs, unwrap  # noqa: E402  the one home of the rollup job name, the install checkout jobs, the lint family, the shard list, the records-only skip, the short run output and the suite flags
from all_jobs_passed_rules import (ALL_JOBS_PASSED_USES, COMMENT_DELTA_CLAUSE, DELTA_CLAUSES, PR_FULL_CLAUSE, QUEUE_DEFERRED_JOB,  # noqa: E402  the one home of the rules
                                   SHORT_RUN_CLAUSE, all_problems,
                                   child_problems, ci_done_problems, needs_of, needs_problems, off_problems, scope_if_problems,
                                   scope_skips_map, scope_skips_problems, shape_problems, short_run_jobs, split_jobs, step_with, steps_problems,
                                   steps_part, without_short_run)
from workflow_steps import LINUX_HOOK_JOBS, job_block, step_blocks, step_key  # noqa: E402  the one home of the job parser and the hook job list
from test_windows_split import MERGE_CONFIG  # noqa: E402  the one home of the merge config path (.github/stamp.json)
from all_jobs_passed_rules import FAN_IN, job_key  # noqa: E402  the one home of the comment job's name (ci-done), and of a job-level key's value
from test_windows_split import NIGHTLY_SKIP_JOB, PUSH_SKIP_JOB, check_row_name  # noqa: E402  the one home of the bookkeeping job names, and of the map from a job id to its check name
import test_ci_scope as scope  # noqa: E402  the one home of the scope script's run (a scratch repo, then ci-scope.sh)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  test-temp-standard: teardown removes the run folder (testing/tracked_tree.py)
from test_ci_scope import NO_RULES, PLAIN_RULES, PR_FULL, QUEUE_RULES, run as scope_run  # noqa: E402  the scope script's one harness and its rule texts (lint/test_ci_scope.py)
sys.path.append(os.path.join(HERE, "..", "hooks"))  # append: the Git Bash lookup's module (hooks/git_bash.py), after lint's own modules
from git_bash import find_git_bash  # noqa: E402  the one home of the Git Bash lookup (hooks/git_bash.py); a bare "bash" can be the WSL launcher on Windows
from all_jobs_passed_rules import reads_pr_full, without_pr_full  # noqa: E402  the one home of the fast-PR clause readers (all_jobs_passed_rules.py)
from all_jobs_passed_rules import READY_CLAUSE  # noqa: E402  the one home of the lint family's ready-run clause
import all_jobs_passed_rules as rules_home  # noqa: E402  the module itself: a case reads queue_proof_jobs off it, so a missing name fails an assert, not the import

PIN = "08c6903cd8c0fde910a37f88322edcfb5dd907a8"
# The accepted all-jobs-passed if, read from its one home (all_jobs_passed_rules.ALL_JOBS_PASSED_IF), so this file's fixtures and the rules
# never hold two copies of the form. The rollup cases below read the real checks.yml, not this fixture.
ROLLUP_IF = rules_home.ALL_JOBS_PASSED_IF
# A minimal checks.yml that passes. Its comment openers sit inside quotes and in a block body, a lone quote sits in
# text, and a trailing comment follows a value: each must read as the value it is, not as a defect.
GOOD = """jobs:
  scope:
    if: ${{ !cancelled() }}
    runs-on: ubuntu-latest
    steps:
      - run: echo scope
  checks:
    runs-on: ubuntu-latest
    needs: scope
    steps:
      - name: Lint # the name keeps its comment out of the value
        run: |
          # a comment line in a block body is text, not a key
          if: not a key
          echo "Don't stop here # not a comment"
  checks-macos:
    runs-on: macos-latest
    needs: scope
    steps:
      - name: Mac's step
        if: ${{ needs.scope.outputs.checks_macos == 'true' }}
        run: echo mac
  checks-windows-guard-2:
    runs-on: windows-latest
    needs: scope
    if: ${{ github.event_name != 'pull_request' }}
    steps:
      - run: echo shard
  all-jobs-passed:
    runs-on: ubuntu-latest  # no time cap here
    if: @IF@
    needs:
      - scope
      # - retired-job
      - checks # the lint job
      - checks-macos
    steps:
      - uses: actions/checkout@@PIN@ # v5.0.0
        with:
          persist-credentials: false
      - uses: $/actions/all-jobs-passed
        with:
          needs: ${{ toJSON(needs) }} # every job above
          scope-skips: '{}'
  ci-done:
    runs-on: ubuntu-latest
    needs:
      - scope
      - checks
      - checks-macos
      - checks-windows-guard-2
      - all-jobs-passed
    steps:
      - run: echo done
""".replace("@PIN@", PIN).replace("@IF@", ROLLUP_IF)

MUTATIONS = [
    ("a needed job missing from all-jobs-passed's needs", "      - checks-macos\n    steps:\n      - uses: actions/checkout",
     "    steps:\n      - uses: actions/checkout"),
    ("a job added but not in all-jobs-passed's needs", "  ci-done:\n", "  checks-new:\n    runs-on: ubuntu-latest\n    needs: scope\n"
     "    steps:\n      - run: echo new\n  ci-done:\n"),
    ("a needed job keeps a scope job-level if", "  checks-macos:\n    runs-on: macos-latest\n    needs: scope\n",
     "  checks-macos:\n    runs-on: macos-latest\n    needs: scope\n"
     "    if: ${{ needs.scope.outputs.checks_macos == 'true' || github.event_name != 'pull_request' }}\n"),
    ("a non-shard job turned off by an event if", "  checks-macos:\n    runs-on: macos-latest\n",
     "  checks-macos:\n    runs-on: macos-latest\n    if: ${{ github.event_name != 'pull_request' }}\n"),
    ("a shard added to all-jobs-passed's needs", "      - checks-macos\n    steps:\n      - uses: actions/checkout",
     "      - checks-macos\n      - checks-windows-guard-2\n    steps:\n      - uses: actions/checkout"),
    ("all-jobs-passed's always() dropped", "if: " + ROLLUP_IF,
     "if: ${{ github.event_name == 'merge_group' || (github.event_name == 'pull_request' && !github.event.pull_request.draft) }}"),
    ("the if runs all-jobs-passed on push too", "if: " + ROLLUP_IF,
     "if: ${{ always() && (github.event_name == 'merge_group' || !github.event.pull_request.draft) }}"),
    ("the if runs all-jobs-passed on a draft pull request", "if: " + ROLLUP_IF,
     "if: ${{ always() && (github.event_name == 'merge_group' || github.event_name == 'pull_request') }}"),
    # Named failure on the old rules: the old form (no merge group) is accepted, so a merge queue run skips all-jobs-passed.
    ("the if drops the merge group", "if: " + ROLLUP_IF,
     "if: ${{ always() && github.event_name == 'pull_request' && !github.event.pull_request.draft }}"),
    ("all-jobs-passed sets a name", "  all-jobs-passed:\n    runs-on", "  all-jobs-passed:\n    name: All jobs passed\n    runs-on"),
    ("all-jobs-passed runs on macOS", "  all-jobs-passed:\n    runs-on: ubuntu-latest", "  all-jobs-passed:\n    runs-on: macos-latest"),
    ("a time cap on all-jobs-passed", "  all-jobs-passed:\n    runs-on: ubuntu-latest  # no time cap here\n", "  all-jobs-passed:\n    runs-on: ubuntu-latest\n    timeout-minutes: 5\n"),
    ("the checkout is not pinned", "actions/checkout@" + PIN + " # v5.0.0", "actions/checkout@v5"),
    ("the checkout keeps its token", "persist-credentials: false\n      - uses: $/actions", "persist-credentials: true\n      - uses: $/actions"),
    ("all-jobs-passed needs ci-done", "      - checks-macos\n    steps:\n      - uses: actions/checkout",
     "      - checks-macos\n      - ci-done\n    steps:\n      - uses: actions/checkout"),
    ("the action is commented out", "      - uses: $/actions/all-jobs-passed\n", "      # - uses: $/actions/all-jobs-passed\n"),
    ("ci-done does not need all-jobs-passed", "      - all-jobs-passed\n    steps:\n      - run: echo done", "    steps:\n      - run: echo done"),
    ("an empty needs list", "    needs:\n      - scope\n      # - retired-job\n      - checks # the lint job\n      - checks-macos\n"
     "    steps:\n      - uses: actions/checkout", "    needs: []\n    steps:\n      - uses: actions/checkout"),
    ("a needed job commented out of all-jobs-passed's needs", "      - checks-macos\n    steps:\n      - uses: actions/checkout",
     "      # - checks-macos\n    steps:\n      - uses: actions/checkout"),
    ("scope skips a draft PR", "  scope:\n    if: ${{ !cancelled() }}\n", "  scope:\n    if: ${{ github.event_name != 'pull_request' || !github.event.pull_request.draft }}\n"),
    ("no all-jobs-passed job", "  all-jobs-passed:\n", "  all-jobs-gone:\n"),
    ("the action step sets continue-on-error", "      - uses: $/actions/all-jobs-passed\n",
     "      - uses: $/actions/all-jobs-passed\n        continue-on-error: true\n"),
    ("the action step sets its own if", "      - uses: $/actions/all-jobs-passed\n",
     "      - uses: $/actions/all-jobs-passed\n        if: ${{ github.event_name == 'pull_request' }}\n"),
]


class AllJobsPassedJob(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_the_all_jobs_passed_job_has_its_shape(self):
        self.assertEqual(shape_problems(self.text), [])

    def test_all_jobs_passed_needs_exactly_the_jobs_that_run_on_a_pr(self):
        # Named failure: a job that runs on a PR but is not in all-jobs-passed's needs, so its red cannot block the merge.
        self.assertEqual(needs_problems(self.text), [])

    def test_all_jobs_passed_is_a_pinned_checkout_then_the_action(self):
        self.assertEqual(steps_problems(self.text), [])

    def test_only_shard_and_macos_jobs_stay_off_all_jobs_passed(self):
        # Named failure: a job that runs on a pull_request is off all-jobs-passed, so its red cannot block the merge.
        self.assertEqual(off_problems(self.text), [])

    def test_no_macos_job_is_needed_and_all_jobs_passed_scope_skips_names_no_macos_job(self):
        # Named failure: a macOS job is back in all-jobs-passed's needs, or the rollup's scope-skips map names one, so a macOS job runs on a pull_request.
        needed, _, _ = split_jobs(self.text)
        self.assertEqual([j for j in MAC_JOBS if j in needed], [], "a macOS job runs on a pull_request, so it is needed by all-jobs-passed")
        self.assertEqual([j for j in scope_skips_map(self.text) if j in MAC_JOBS], [],
                         "all-jobs-passed's scope-skips map names a macOS job, which runs on a pull_request")

    def test_a_rollup_with_no_scope_skips_input_is_flagged(self):
        # Named failure: without the input, check.sh reads a records-only run as red (actions/all-jobs-passed/check.sh, "Only a set SCOPE_SKIPS opts in").
        # The line is the rollup's own scope-skips input, whatever map it names: the case takes it out of the rollup block.
        lines = [ln for ln in job_block(self.text, ALL_JOBS_PASSED_JOB).splitlines(keepends=True) if ln.startswith("          scope-skips: ")]
        self.assertEqual(len(lines), 1, "the rollup's scope-skips line changed: this case must follow it")
        self.assertTrue(scope_skips_problems(self.text.replace(lines[0], "", 1)), "a rollup with no scope-skips input passes the rules")

    def test_scope_runs_on_a_draft_pr(self):
        # Named failure: scope skips a draft pull request, so the draft run runs no lint-family ready check on GitHub (owner, 21:24 CST Dec 12 2026).
        # Read the if directly as well: the rule's own verdict is the rule under test, and a red run on the old rule must still fail here.
        self.assertEqual(scope_if_problems(self.text), [])
        expr = all_jobs(self.text).get("scope", {}).get("if")
        self.assertTrue(eval_with(expr, "pull_request", {}, draft=True), f"scope does not run on a draft pull request: {expr}")

    def test_ci_done_needs_all_jobs_passed(self):
        self.assertEqual(ci_done_problems(self.text), [])

    def test_all_jobs_passed_runs_on_a_merge_group_and_on_a_draft_run_scoped_fast(self):
        # Named failure: all-jobs-passed skips a merge queue run, so the queue reads its one required check as skipped; or it skips a draft
        # run that scope scoped fast (pr_full "false"), so the draft run has no rollup to count. While the merge queue is on, that draft run
        # is the one run that counts. Scope first: the job has a job-level if to read. Each row sets scope's pr_full.
        expr = all_jobs(self.text).get(ALL_JOBS_PASSED_JOB, {}).get("if")
        self.assertIsNotNone(expr, f"{ALL_JOBS_PASSED_JOB} has no job-level if")
        matrix = (("pull_request", False, "true", True), ("pull_request", False, "false", True),
                  ("pull_request", True, "false", True), ("merge_group", False, "true", True), ("push", False, "true", False))
        for event, draft, flag, want in matrix:
            with self.subTest(event=event, draft=draft, pr_full=flag):
                got = eval_with(expr, event, {PR_FULL: flag}, default="false", draft=draft)
                self.assertEqual(got, want, f"{ALL_JOBS_PASSED_JOB} on {event} (draft {draft}, {PR_FULL} {flag}) is {got}, want {want}: {expr}")


# R61 planned shape, built from the real checks.yml: the nightly-skip job with scope waiting on it (part 3). The helper returns a
# file that already has its change as it is, so the cases hold after it lands.
MAC_JOBS = MACOS_JOBS  # the one home of the macOS job names (test_windows_split.py)
SCOPE_IF = "    if: ${{ github.event_name != 'pull_request' || !github.event.pull_request.draft }}\n"
SKIPD_SCOPE_IF = ("    if: ${{ always() && (github.event_name != 'pull_request' || !github.event.pull_request.draft) "
                  "&& needs.nightly-skip.outputs.skip != 'true' }}\n    needs: nightly-skip\n")
SKIP_JOB = """  nightly-skip:
    if: ${{ github.event_name == 'schedule' }}
    runs-on: ubuntu-latest
    permissions:
      actions: read
      contents: read
    outputs:
      skip: ${{ steps.decide.outputs.skip }}
    steps:
      - id: gate
        run: echo skip=false >> "$GITHUB_OUTPUT"
"""


class JobNames(unittest.TestCase):
    """Every job of checks.yml but six has a name: "<OS>: <what it tests>", and no two jobs share one. The run page shows that name in
    place of the id (`checks-2`). The six keep no name. all-jobs-passed is the required check, and shape_problems refuses it a name. The
    other five are read by their id: queue-deferred, ci-done, scope, push-skip and nightly-skip."""
    OS_PREFIXES = ("Linux: ", "Windows: ", "macOS: ")

    def test_every_job_but_the_six_has_a_name_in_its_os_and_no_two_share_one(self):
        with open(CHECKS, encoding="utf-8") as f:
            text = f.read()
        exempt = {ALL_JOBS_PASSED_JOB, FAN_IN, QUEUE_DEFERRED_JOB, PUSH_SKIP_JOB, NIGHTLY_SKIP_JOB, "scope"}
        names, missing = {}, []
        for key in sorted(all_jobs(text)):
            if key in exempt:
                continue
            name = job_key(job_block(text, key), "name")
            if name:
                names[key] = name
            else:
                missing.append(key)
        self.assertEqual(missing, [], "these jobs have no name: in checks.yml, so the run page shows their ids: %s" % ", ".join(missing))
        for key, name in sorted(names.items()):
            self.assertTrue(name.startswith(self.OS_PREFIXES), "job %s is named %r, which does not start with Linux:, Windows: or macOS:" % (key, name))
        shared = sorted({n for n in names.values() if list(names.values()).count(n) > 1})
        self.assertEqual(shared, [], "two jobs share a name, so a reader cannot tell them apart: %s" % ", ".join(shared))


def planned_nightly_skip(text):
    """`text` with the nightly-skip job before `checks`, and scope needing it with its if reading the job's skip output."""
    if "\n  nightly-skip:\n" in text:
        return text
    assert text.count(SCOPE_IF) == 1, "scope's if changed: this fixture must follow it"
    assert text.count("\n  checks:\n") == 1, "the checks job's key changed: this fixture must follow it"
    text = text.replace(SCOPE_IF, SKIPD_SCOPE_IF, 1)
    return text.replace("\n  checks:\n", "\n" + SKIP_JOB + "  checks:\n", 1)


# checks-hooks' header and its job-level if in checks.yml. A case swaps that if line for its own, so the subject is the job's one if.
# The if is the records-only skip, then the short-run clause (ruling MQa; only the records file's own delta skips it, ruling own-830-c),
# then the fast-PR clause (checks-hooks is a named scope skip, so its if reads pr_full: all_jobs_passed_rules.PR_FULL_CLAUSE).
HOOKS_HEAD = "  checks-hooks:\n    name: \"%s\"\n\n    runs-on: ubuntu-latest\n    needs: scope\n" % check_row_name("checks-hooks")  # the job's name line is its check row's name
HOOKS_IF = "    if: ${{ " + RECORDS_ONLY_CONDITION + SHORT_RUN_CLAUSE + PR_FULL_CLAUSE + " }}\n"


# The delta clauses a job-level if may join after the records-only skip. skip_comment_delta is read by checks (its lint steps read the
# changed text). A decision, notes or debts file is no delta clause: the record-folder skip is refused, so every lint job names no
# record clause. The clauses are the rules module's constants, the one home of the delta forms (all_jobs_passed_rules.DELTA_CLAUSES).
# RECORD_FOLDER_CLAUSE is the refused form, written here as a literal: the rules module no longer names it.
COMMENT_DELTA = COMMENT_DELTA_CLAUSE
RECORD_FOLDER_CLAUSE = "needs.scope.outputs.skip_record_delta == 'true'"
DELTA_FORMS = {name: clauses for name, clauses in DELTA_CLAUSES.items()}
WRONG_DELTA_FORMS = (("checks", " || ".join((RECORDS_ONLY_CONDITION, COMMENT_DELTA, RECORD_FOLDER_CLAUSE))),
                     ("checks-hooks", " || ".join((RECORDS_ONLY_CONDITION, RECORD_FOLDER_CLAUSE))),
                     ("checks-rest", " || ".join((RECORDS_ONLY_CONDITION, RECORD_FOLDER_CLAUSE))),
                     ("checks-hooks", " || ".join((RECORDS_ONLY_CONDITION, COMMENT_DELTA))),
                     ("checks-rest", " || ".join((RECORDS_ONLY_CONDITION, COMMENT_DELTA))))


class PushOffRollup(unittest.TestCase):
    """Owner page item 880 (11:53 CST Nov 15): a Windows or mutation job keeps the push guard, `github.event_name != 'push'`, as its
    job-level if. all-jobs-passed runs only on a pull_request, and a pull_request runs every such job, so the rollup still needs it and
    its skip is never read there. The rule (off_problems) refused every job-level if on a needed job, which the push guard is not.
    Synthetic files: one Windows job, needed by all-jobs-passed, with the if under test."""

    def rollup_text(self, job_if, name="checks-windows"):
        lines = ["jobs:", f"  {name}:", "    runs-on: windows-latest", "    needs: scope"]
        if job_if is not None:
            lines.append(f"    if: {job_if}")
        lines += ["    steps:", "      - run: echo ok", "  all-jobs-passed:", "    runs-on: ubuntu-latest",
                  f"    if: {ROLLUP_IF}",
                  "    needs:", f"      - {name}", "    steps:", "      - run: echo ok"]
        return "\n".join(lines) + "\n"

    # Named failure: a lint job's delta form (ci-scope.sh's skip_comment_delta, after the records-only skip) is refused, so
    # all-jobs-passed reads the job's skip as red. checks reads the comment lints, so it takes that clause; the other two take none.
    def test_each_named_delta_form_passes_the_rollup_rules(self):
        for name, clauses in DELTA_FORMS.items():
            with self.subTest(job=name):
                form = " || ".join((RECORDS_ONLY_CONDITION, *clauses))
                self.assertEqual(off_problems(self.rollup_text("${{ " + form + " }}", name)), [], f"{name}'s named delta form is refused")

    # A form the job does not name is refused. The record-folder forms are red on a head whose rules still name that clause; the
    # comment forms are controls, refused on every head.
    def test_each_wrong_delta_form_is_refused_by_the_rollup_rules(self):
        for name, expr in WRONG_DELTA_FORMS:
            with self.subTest(job=name, if_=expr):
                self.assertTrue(off_problems(self.rollup_text("${{ " + expr + " }}", name)),
                                f"{name} takes {expr!r}, a form it does not name, and the rollup rules pass it")

    def test_a_needed_job_whose_job_level_if_is_the_push_guard_passes_the_rollup_rules(self):
        # Named failure on the old rules: the push guard is a job-level if on a needed job, so the rule refuses it.
        self.assertEqual(off_problems(self.rollup_text("${{ github.event_name != 'push' }}")), [],
                         "a needed job whose if is the push guard is refused, though a pull_request always runs it")

    def test_a_needed_job_whose_push_guard_reads_a_flag_is_refused(self):
        # Control: a push guard with a flag skips the job on a pull_request whose flag is off, so the rollup must refuse it.
        self.assertTrue(off_problems(self.rollup_text("${{ github.event_name != 'push' && needs.scope.outputs.checks_windows == 'true' }}")),
                        "a needed job whose push guard reads a flag is accepted, so its skip on a pull_request reads as green")

    def test_a_needed_job_with_no_job_level_if_passes_the_rollup_rules(self):
        # Control, green on the old rules: a job with no job-level if is needed and passes.
        self.assertEqual(off_problems(self.rollup_text(None)), [])


def scope_outputs(paths):
    """-> the outputs ci-scope.sh writes for a pull request whose changed files are `paths`: test_ci_scope.run, the one home of the
    scratch repo and the script's env, so the script reads a real diff (a SCOPE_FILES run with no base reads as unreadable, all on)."""
    return scope.run(paths)


class DeltaClausesOnTheRealWorkflow(unittest.TestCase):
    """Each lint job's job-level if on checks.yml names its delta clauses (DELTA_CLAUSES, the one home of the forms), so a comment-only or
    record-folder delta starts that job. The rules above read synthetic files; this reads the real one."""

    def test_each_lint_job_level_if_names_its_delta_clauses(self):
        with open(CHECKS, encoding="utf-8") as f:
            jobs = all_jobs(f.read())
        for name, clauses in DELTA_CLAUSES.items():
            with self.subTest(job=name):
                self.assertIn(name, jobs, f"{name} is not a job of checks.yml")
                form = " || ".join((RECORDS_ONLY_CONDITION, *clauses))
                self.assertIn(form, unwrap(jobs[name]["if"]) or "", f"{name}'s job-level if does not name its delta clauses: {jobs[name]['if']}")

    # Named failure: a hook job or checks-rest reads a delta clause, so a decision, notes or debts file starts it on the record-folder
    # skip. Their job-level if is main's form: the records-only skip alone, then the short-run clause (ruling MQa), which comes off here.
    def test_checks_hooks_and_checks_rest_take_the_records_only_skip_alone(self):
        with open(CHECKS, encoding="utf-8") as f:
            jobs = all_jobs(f.read())
        for name in (*LINUX_HOOK_JOBS, "checks-rest"):
            with self.subTest(job=name):
                self.assertIn(name, jobs, f"{name} is not a job of checks.yml")
                self.assertEqual(unwrap(without_short_run(jobs[name]["if"])), RECORDS_ONLY_CONDITION,
                                 f"{name}'s job-level if is not the records-only skip alone: {jobs[name]['if']}")

    # Own-830-c claim: a CLAUDE.md change keeps the hook jobs and checks-rest running. The test above peels the short-run clause off, so
    # it never reads the clause's value. This reads the script's own output for a CLAUDE.md pull request. Scope first: no test flag is
    # on, the case the short run must not take. Then each job's if must run on that output.
    def test_a_claude_md_change_keeps_checks_hooks_and_checks_rest(self):
        with open(CHECKS, encoding="utf-8") as f:
            jobs = all_jobs(f.read())
        outs = scope_outputs(["CLAUDE.md"])
        self.assertEqual(scope.flags_on(outs), [], f"scope: CLAUDE.md turns a test flag on, so the case proves nothing: {outs}")
        for name in (*LINUX_HOOK_JOBS, "checks-rest"):
            with self.subTest(job=name):
                self.assertTrue(eval_with(jobs[name]["if"], "pull_request", outs),
                                f"{name} skips on a CLAUDE.md pull request: records_only_short_run is {outs.get(SHORT_RUN_OUTPUT)!r}, "
                                f"so its job-level if {jobs[name]['if']} reads false")

    # Control, green on the old code: a debts-only pull request is a short run, so the same ifs skip each of those jobs. Scope first.
    def test_a_debts_only_pr_skips_checks_hooks_and_checks_rest_on_the_short_run(self):
        with open(CHECKS, encoding="utf-8") as f:
            jobs = all_jobs(f.read())
        outs = scope_outputs(["docs/debts/x.md"])
        self.assertEqual(outs.get(SHORT_RUN_OUTPUT), "true", f"scope: a debts-only pull request reads as no short run: {outs}")
        for name in (*LINUX_HOOK_JOBS, "checks-rest"):
            with self.subTest(job=name):
                self.assertFalse(eval_with(jobs[name]["if"], "pull_request", outs),
                                 f"{name} runs on a debts-only short run: {jobs[name]['if']}")


class MacOnceByBatchRollup(unittest.TestCase):
    """R61 on the one required check, read as the macOS jobs run now (owner, 01:33 CST Nov 16): each macOS job is off the rollup, and
    the nightly-skip job is an off-rollup job that is not a shard. Each case reads the real checks.yml."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_each_macos_job_is_off_all_jobs_passed_on_a_pull_request(self):
        # Named failure: a macOS job is needed by all-jobs-passed, so a pull_request runs it and its red blocks the merge.
        needed, _, problems = split_jobs(self.text)
        self.assertEqual(problems, [])
        self.assertTrue(needed, "the reader derived no needed job: an empty match would prove nothing")
        self.assertEqual([j for j in MAC_JOBS if j in needed], [], "a macOS job is needed by all-jobs-passed")

    def test_the_rollup_does_not_need_any_macos_job(self):
        # Named failure: all-jobs-passed names a macOS job in its needs, so the rollup reads that job's skip on every pull_request.
        rollup = needs_of(job_block(self.text, "all-jobs-passed") or "") or []
        self.assertTrue(rollup, "the rollup's needs were not read: an empty match would prove nothing")
        self.assertEqual([j for j in MAC_JOBS if j in rollup], [], "all-jobs-passed needs a macOS job")

    def test_the_nightly_skip_is_no_rollup_member_and_scope_reads_its_skip(self):
        # Named failure: the nightly-skip job is an off-rollup job that is not a shard, and scope's if reads its skip output.
        planned = planned_nightly_skip(self.text)
        self.assertEqual(off_problems(planned), [])
        self.assertEqual(needs_problems(planned), [])
        self.assertEqual(scope_if_problems(planned), [])

    def test_a_macos_job_whose_if_runs_on_a_pull_request_is_flagged(self):
        # Control: an if that is true on a pull_request makes its macOS job needed, and all-jobs-passed does not name it, so the rules refuse it.
        # The line swapped is shell-macos's own if, asserted present first, so the swap cannot be a no-op.
        # shell-macos-2 carries the same if, so the swap is scoped to shell-macos's own block.
        jobs = all_jobs(self.text)
        old_if = jobs["shell-macos"]["if"]
        line = "    if: " + old_if + "\n"
        block = job_block(self.text, "shell-macos")
        self.assertEqual(block.count(line), 1, "shell-macos's if line is not in its job block: this case must follow it")
        swapped = self.text.replace(block, block.replace(line, "    if: ${{ github.event_name != 'push' }}\n", 1), 1)
        self.assertTrue(needs_problems(swapped) or off_problems(swapped), "a macOS job whose if runs on a pull_request passes the rules")

    def test_a_flag_reading_job_level_if_on_a_job_with_no_macos_role_is_flagged(self):
        # Control: a job-level if that reads a scope flag is refused on a needed job that is no macOS job.
        self.assertEqual(self.text.count(HOOKS_HEAD + HOOKS_IF), 1,
                         "checks-hooks' if is not the records-only skip alone (or its header changed): this case must follow it")
        text = self.text.replace(HOOKS_HEAD + HOOKS_IF, HOOKS_HEAD + "    if: ${{ needs.scope.outputs.checks_macos == 'true'" + SHORT_RUN_CLAUSE
                                 + PR_FULL_CLAUSE + " }}\n", 1)
        self.assertTrue(off_problems(text) or needs_problems(text), "a flag-reading job-level if on an unnamed job passes the rollup rules")


# The macOS jobs run on a schedule and a dispatch only (owner, 01:33 CST Nov 16): no job-level if lets a pull_request start one,
# and all-jobs-passed needs none of them, so it names no scope-skips map. check.sh is the action's generic check, not this rule.
CHECK_SH = os.path.join(HERE, "..", "actions", "all-jobs-passed", "check.sh")
SHELL_MACOS_IF = "    if: ${{ github.event_name != 'pull_request' && github.event_name != 'push' && github.event_name != 'merge_group' && (needs.scope.outputs.shell_macos == 'true' || github.event_name != 'pull_request') }}\n"
# Each defect is (label, the job whose block holds old or None for all of checks.yml, old, new). Each replaces one line, once, and the
# wiring rule must add a problem for each.
DAILY_DEFECTS = [
    ("a macOS job added back to all-jobs-passed's needs", "all-jobs-passed", "      - checks-waiting-page\n",
     "      - checks-waiting-page\n      - shell-macos\n"),
    ("a scope-skips input naming a macOS job", "all-jobs-passed", "          needs: ${{ toJSON(needs) }}\n",
     "          needs: ${{ toJSON(needs) }}\n          scope-skips: '{\"shell-macos\":[\"shell_macos\"]}'\n"),
    ("the old scope skip restored on shell-macos", "shell-macos", SHELL_MACOS_IF,
     "    if: ${{ github.event_name != 'push' && github.event_name != 'merge_group' && (needs.scope.outputs.shell_macos == 'true' || github.event_name != 'pull_request') }}\n"),
    ("shell-macos's if runs on a pull_request", "shell-macos", SHELL_MACOS_IF, "    if: ${{ github.event_name != 'push' }}\n"),
]


def check_sh(needs, scope_skips_value=None):
    """(exit code, output) of the action's check.sh over one toJSON(needs). SCOPE_SKIPS is set only when given, so no
    SCOPE_SKIPS of the caller's environment reaches the check."""
    env = {k: v for k, v in os.environ.items() if k != "SCOPE_SKIPS"}
    env["NEEDS"] = json.dumps(needs)
    if scope_skips_value is not None:
        env["SCOPE_SKIPS"] = scope_skips_value
    done = subprocess.run([find_git_bash() or "bash", CHECK_SH], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return done.returncode, done.stdout + done.stderr


def scope_skips_input(text):
    """The scope-skips input of all-jobs-passed's action step, unquoted, or None when that step has no such input."""
    for step in step_blocks(steps_part(job_block(text, "all-jobs-passed") or "")):
        if yaml_scalar(step_key(step, "uses") or "") == ALL_JOBS_PASSED_USES:
            return step_with(step, "scope-skips")
    return None


class MacOsNeverOnPullRequest(unittest.TestCase):
    """A macOS job never starts on a pull_request, whatever its scope flags, and all-jobs-passed needs none of them, so no
    scope-skips map is read for them. Each case reads the real checks.yml."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def job_if(self, name):
        expr = all_jobs(self.text).get(name, {}).get("if")
        self.assertIsNotNone(expr, f"{name} has no job-level if")
        return expr

    def test_a_pull_request_that_touches_no_macos_path_starts_no_macos_runner(self):
        # Named failure: a macOS job runs on a pull_request, or all-jobs-passed still needs one and reads its skip as red.
        flags = scope_run(["README.md"])
        for flag in ("shell_macos", "checks_macos", "sweep"):  # scope first: a docs-only pull request sets no macOS flag
            self.assertEqual(flags[flag], "false", f"a docs-only pull request sets {flag}: {flags}")
        for name in MACOS_JOBS:
            for value in ("true", "false"):  # every flag the same: a macOS job reads none of them on a pull_request
                vals = {flag: value for flag in ("shell_macos", "checks_macos", "sweep")}
                with self.subTest(job=name, flags=value):
                    self.assertFalse(eval_with(self.job_if(name), "pull_request", vals), f"{name} runs on a pull_request with flags {value}")
        # The same pull request as all-jobs-passed sees it: every needed job passed, and no macOS job among them.
        needs = {name: {"result": "success"} for name in needs_of(job_block(self.text, "all-jobs-passed"))}
        needs["scope"] = {"result": "success", "outputs": flags}
        self.assertEqual([j for j in scope_skips_map(self.text) if j in MAC_JOBS], [],
                         "all-jobs-passed's scope-skips map names a macOS job: a macOS job never starts on a pull_request")
        code, out = check_sh(needs)
        self.assertEqual(code, 0, f"all-jobs-passed refuses a pull request with no macOS path: exit {code}: {out}")

    def test_a_pull_request_that_changes_install_sh_does_not_start_shell_macos(self):
        # Named failure: a pull_request that changes install.sh starts shell-macos, which runs on the daily schedule and a dispatch only.
        flags = scope_run(["install.sh"])
        self.assertEqual(flags["shell_macos"], "true", f"install.sh does not set shell_macos: {flags}")  # scope first: the path is a macOS path
        expr = self.job_if("shell-macos")
        self.assertFalse(eval_with(expr, "pull_request", {"shell_macos": "true"}),
                         f"shell-macos runs on a pull_request that changes install.sh: {expr}")
        self.assertTrue(eval_with(expr, "schedule", {"shell_macos": "false"}), f"shell-macos does not run on a schedule: {expr}")
        self.assertTrue(eval_with(expr, "workflow_dispatch", {"shell_macos": "false"}), f"shell-macos does not run on a dispatch: {expr}")


class DailyOnlyWiring(unittest.TestCase):
    """The wiring rule reads the macOS jobs as daily only: each is off all-jobs-passed, and the rollup names no scope-skips map.
    Each defect below is applied to checks.yml, and the rule must add a problem for each."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_the_wiring_rule_passes_the_checks_yml_on_disk(self):
        self.assertEqual(all_problems(self.text), [])

    def test_each_defect_of_the_daily_rule_is_flagged(self):
        clean = all_problems(self.text)
        for label, job, old, new in DAILY_DEFECTS:
            with self.subTest(defect=label):
                scope = job_block(self.text, job) if job else self.text
                self.assertIsNotNone(scope, f"{label}: no {job} job, so the mutation proves nothing")
                self.assertEqual(scope.count(old), 1, f"{label}: the mutation must match exactly once, or it proves nothing")
                mutated = self.text.replace(scope, scope.replace(old, new, 1), 1) if job else self.text.replace(old, new, 1)
                extra = [p for p in all_problems(mutated) if p not in clean]
                self.assertTrue(extra, f"{label}: the wiring rule passes it")

    def test_a_job_level_if_on_a_job_that_is_no_macos_job_and_runs_on_a_pull_request_is_flagged(self):
        # Control: a needed job with a job-level if that is no macOS job is refused, since all-jobs-passed would read its skip as red.
        self.assertEqual(self.text.count(HOOKS_HEAD + HOOKS_IF), 1,
                         "checks-hooks' if is not the records-only skip alone (or its header changed): this case must follow it")
        text = self.text.replace(HOOKS_HEAD + HOOKS_IF, HOOKS_HEAD + "    if: ${{ github.event_name != 'push'" + SHORT_RUN_CLAUSE + PR_FULL_CLAUSE
                                 + " }}\n", 1)
        clean = all_problems(self.text)
        self.assertTrue([p for p in all_problems(text) if p not in clean], "a needed job with a job-level if passes the rules")


class AllJobsPassedFixtures(unittest.TestCase):
    def test_the_passing_fixture_is_green(self):
        self.assertEqual(all_problems(GOOD), [])

    def test_the_fixture_keeps_its_scanner_cases(self):
        for case in ("# not a comment", "# a comment line in a block body", "Don't stop here", "# no time cap here"):
            self.assertIn(case, GOOD, case)

    def test_each_defect_is_red(self):
        for label, old, new in MUTATIONS:
            with self.subTest(defect=label):
                self.assertIn(old, GOOD, label)  # a mutation that matches nothing proves nothing
                self.assertTrue(all_problems(GOOD.replace(old, new, 1)), label)


# A child repo's workflow: the generic rules, read through `--workflow PATH`. CHILD_GOOD passes them and each
# CHILD_MUTATIONS entry breaks one. It has no scope job, no ci-done and no checkout step. Its all-jobs-passed `if` means
# GOOD's, with the terms in another order, so the rule must read the meaning and not the text.
# The shared action is pinned to `@stable` (ruling 68b, owner, 12:27 CST Dec 3 2026: the lint accepts @stable only). The
# 40-hex demand was stale (ruling 68b, owner, 09:29 CST Dec 3 2026), and a full commit id is not approved, so CHILD_SHA
# is a refused pin. CHILD_PIN is the ref the valid child pins.
CHILD_PIN = "stable"
CHILD_SHA = "3b5d2f1a9c8e7f60b4a2d1c0e9f8a7b6c5d4e3f2"
CHILD_IF = "    if: ${{ !github.event.pull_request.draft && always() && github.event_name == 'pull_request' }}\n"
NEEDED_JOB = "      - test-mac # the mac job\n"
CHILD_GOOD = """name: checks
on:
  pull_request:
  push:
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - name: "Lint # quoted, so its hash is text"
        run: |
          # a comment line in a block body is text, not a key
          if: not a key
          echo "Don't stop here # not a comment"
  test-mac:
    runs-on: macos-latest
    if: ${{ github.event_name == 'pull_request' }}
    steps:
      - name: Mac's step
        run: echo mac
  publish:
    runs-on: ubuntu-latest
    if: ${{ github.event_name != 'pull_request' }}
    needs: lint
    steps:
      - run: echo publish
  all-jobs-passed:
    runs-on: ubuntu-latest  # no time cap here
    if: ${{ !github.event.pull_request.draft && always() && github.event_name == 'pull_request' }}
    needs:
      - lint
      # - retired-job
      - test-mac # the mac job
    steps:
      - uses: swlshiv/claude-settings/actions/all-jobs-passed@@PIN@ # v1.2.0
        with:
          needs: ${{ toJSON(needs) }} # every job above
""".replace("@PIN@", CHILD_PIN)
CHILD_CI_DONE = "  ci-done:\n    runs-on: ubuntu-latest\n    needs: all-jobs-passed\n    steps:\n      - run: echo done\n"
CHILD_MUTATIONS = [
    ("a needed job missing from needs", NEEDED_JOB, ""),
    ("a push-only job in needs", NEEDED_JOB, NEEDED_JOB + "      - publish\n"),
    ("an empty needs list", "    needs:\n      - lint\n      # - retired-job\n" + NEEDED_JOB, "    needs: []\n"),
    ("the action pinned to @main", "all-jobs-passed@" + CHILD_PIN, "all-jobs-passed@main"),
    ("the action pinned to @v1", "all-jobs-passed@" + CHILD_PIN, "all-jobs-passed@v1"),
    ("the draft guard dropped from the if", CHILD_IF, "    if: ${{ always() && github.event_name == 'pull_request' }}\n"),
    ("always() dropped from the if", "always() && ", ""),
    ("the if also runs on push", CHILD_IF, "    if: ${{ !github.event.pull_request.draft && always() }}\n"),
    ("the needs input is not toJSON(needs)", "needs: ${{ toJSON(needs) }}", "needs: ${{ toJSON(github.event) }}"),
    ("no all-jobs-passed job", "  all-jobs-passed:\n", "  all-jobs-gone:\n"),
]


def left_out(job_line="  extra:\n", condition=""):
    """A CHILD_MUTATIONS row's (old, new): one more job, which all-jobs-passed does not need. `condition`: its `if:` lines."""
    end = "  all-jobs-passed:\n"
    return end, job_line + "    runs-on: ubuntu-latest\n" + condition + "    steps:\n      - run: echo test\n" + end


# Jobs that run on a ready pull request and are left out of needs, in forms the line readers missed.
CHILD_MUTATIONS += [
    ("a left-out job with a comment on its job line", *left_out("  extra: # why\n")),
    ("a left-out job with quotes on its job line", *left_out('  "extra":\n')),
    ("a left-out job whose plain if: runs over two lines", *left_out(
        condition="    if: github.event_name == 'schedule'\n      || github.event_name == 'pull_request'\n")),
    ("a left-out job whose folded if: holds a blank line", *left_out(
        condition="    if: >-\n      github.event_name == 'schedule'\n\n      || github.event_name == 'pull_request'\n")),
]
# A scope output may hold any value, so each of these starts on some ready pull request.
CHILD_MUTATIONS += [
    ("a left-out job on a scope output: %s" % expr, *left_out(condition="    if: ${{ %s }}\n" % expr))
    for expr in ("needs.scope.outputs.docs_only != 'true'", "needs.scope.outputs.docs_only == 'false'",
                 "!needs.scope.outputs.docs_only", "needs.scope.outputs.suite == 'full'")
]
RULES_CLI = os.path.join(HERE, "all_jobs_passed_rules.py")  # the child CLI: `--workflow PATH`
CHECK_CLI = os.path.join(HERE, "check_all_jobs_passed.py")  # the repo check: `--workflow PATH`, first line and exit codes
RUN_FOLDER = None  # set by setUpModule, so a `--workflow` run makes no folder of its own


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()
    scope.setUpModule()  # the scope run's own run folder (test_ci_scope.run makes its scratch repos under it)


def tearDownModule():
    scope.tearDownModule()
    if RUN_FOLDER and os.path.isdir(RUN_FOLDER):
        tracked_tree.rm_tree(RUN_FOLDER)  # test-temp-standard: teardown removes the run folder


def full_size_child(count=40):
    """CHILD_GOOD with `count` more jobs that run on a PR, each one in all-jobs-passed's needs after the comment line."""
    jobs = "".join("  job-%02d:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo %02d\n" % (i, i) for i in range(count))
    needs = "".join("      - job-%02d\n" % i for i in range(count))
    text = CHILD_GOOD.replace("  all-jobs-passed:\n", jobs + "  all-jobs-passed:\n", 1)
    return text.replace("      # - retired-job\n", "      # - retired-job\n" + needs, 1)


def child_check(text, cli=RULES_CLI):
    """(exit code, output) of `--workflow` on one workflow, through the CLI `cli`. The file is written into this run's folder. `text` is
    str, written as UTF-8, or bytes, written as given."""
    folder = tempfile.mkdtemp(prefix="allpassed-", dir=RUN_FOLDER)
    path = os.path.join(folder, "checks.yml")
    with open(path, "wb") as handle:
        handle.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    done = subprocess.run([sys.executable, cli, "--workflow", path], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)
    return done.returncode, done.stdout + done.stderr


class ChildWorkflow(unittest.TestCase):
    """The child cases call the rules CLI and assert its exit code first, so a wrong exit fails the case before any
    in-process check runs."""

    def test_the_cs_rules_reject_a_valid_child(self):
        # The cs rules reject a child that passes the generic rules, which is why the child rules exist.
        self.assertTrue(all_problems(CHILD_GOOD), "the cs rules pass a valid child: they no longer reject a child's shape")

    def test_the_child_fixture_keeps_its_scanner_cases(self):
        for case in ('"Lint # quoted', "# a comment line in a block body", "if: not a key", "Don't stop here", "Mac's step",
                     "# no time cap here", "# v1.2.0", "# every job above"):
            self.assertIn(case, CHILD_GOOD, case)

    def test_the_harness_runs_this_script_from_its_path(self):
        # Green control: the subprocess that the child cases start reaches this script. The selector runs one case that starts nothing.
        # It names a case that holds on every all-jobs-passed if, so this control reads red only when the script does not run.
        done = subprocess.run([sys.executable, os.path.abspath(__file__), "-k", "test_the_fixture_keeps_its_scanner_cases"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(done.returncode, 0, "the script does not run from its path: " + done.stdout + done.stderr)

    def test_a_valid_child_file_exits_0(self):
        code, out = child_check(CHILD_GOOD)
        self.assertEqual(code, 0, "a valid child: exit %d, want 0: %s" % (code, out))
        self.assertEqual(child_problems(CHILD_GOOD), [], "a valid child has problems under child_problems")

    def test_a_valid_child_with_a_ci_done_job_exits_0(self):
        text = CHILD_GOOD + CHILD_CI_DONE
        code, out = child_check(text)
        self.assertEqual(code, 0, "a child with ci-done: exit %d, want 0: %s" % (code, out))
        self.assertEqual(child_problems(text), [], "ci-done counted as a needed job or a defect")

    def test_a_full_size_child_exits_0(self):
        self.assertIn("      # - retired-job\n", CHILD_GOOD)  # the anchor the full-size fixture inserts its needs after
        text = full_size_child()
        self.assertEqual(text.count("      - job-"), 40, "the full-size fixture lost needs entries")
        code, out = child_check(text)
        self.assertEqual(code, 0, "a full-size child: exit %d, want 0: %s" % (code, out))
        self.assertEqual(child_problems(text), [], "a full-size child has problems under child_problems")

    def test_an_empty_file_exits_1_and_names_the_missing_job(self):
        code, out = child_check("")
        self.assertEqual(code, 1, "an empty file: exit %d, want 1: %s" % (code, out))
        self.assertNotIn("Traceback", out, "an empty file crashes the reader")
        self.assertIn("all-jobs-passed", out, "the output does not name the missing job: " + out)
        self.assertTrue(child_problems(""), "an empty file has no problem under child_problems")

    def test_each_child_defect_exits_1(self):
        for label, old, new in CHILD_MUTATIONS:
            with self.subTest(defect=label):
                self.assertIn(old, CHILD_GOOD, label)  # a mutation that matches nothing proves nothing
                text = CHILD_GOOD.replace(old, new, 1)
                code, out = child_check(text)
                self.assertEqual(code, 1, "%s: exit %d, want 1" % (label, code))
                self.assertNotIn("Traceback", out, "%s: a crash also exits 1" % label)
                self.assertTrue(child_problems(text), "%s: no problem under child_problems" % label)

    def test_a_child_missing_a_needed_job_exits_1_and_prints_the_problem(self):
        text = CHILD_GOOD.replace(NEEDED_JOB, "", 1)
        code, out = child_check(text)
        self.assertEqual(code, 1, "a missing needed job: exit %d, want 1: %s" % (code, out))
        self.assertNotIn("Traceback", out, "a missing needed job crashes the reader")
        problems = child_problems(text)
        self.assertTrue(problems, "a missing needed job has no problem under child_problems")
        for problem in problems:
            self.assertIn(problem, out, "the problem is not printed: " + problem)
        self.assertIn("test-mac", out, "the printed problem does not name test-mac: " + out)


class ActionPinForm(unittest.TestCase):
    """Ruling 68b (owner, 12:27 CST Dec 3 2026): the lint accepts `@stable` only. A tag, `@main`, a short sha or a branch is
    refused, and a full commit id is refused too: the owner did not approve it."""

    def test_the_action_pinned_to_stable_passes(self):
        self.assertIn("all-jobs-passed@stable", CHILD_GOOD, "the valid child does not pin the action to @stable")
        code, out = child_check(CHILD_GOOD)
        self.assertEqual(code, 0, "the action pinned to @stable: exit %d, want 0: %s" % (code, out))
        self.assertEqual(child_problems(CHILD_GOOD), [], "the action pinned to @stable has problems under child_problems")

    def test_the_action_pinned_to_a_40_hex_commit_fails(self):
        text = CHILD_GOOD.replace("all-jobs-passed@" + CHILD_PIN, "all-jobs-passed@" + CHILD_SHA, 1)
        self.assertNotEqual(text, CHILD_GOOD, "the 40-hex case matches nothing in the valid child")
        code, out = child_check(text)
        self.assertEqual(code, 1, "the action pinned to a 40-hex commit: exit %d, want 1: %s" % (code, out))
        self.assertNotIn("Traceback", out, "the 40-hex pin crashes the reader")
        self.assertIn(CHILD_SHA, out, "the output does not name the 40-hex commit: " + out)

    def test_any_other_ref_fails(self):
        for label, ref in (("a tag", "v1.2.0"), ("@main", "main"), ("a short sha", CHILD_SHA[:7]), ("a branch", "feature/x")):
            with self.subTest(ref=label):
                text = CHILD_GOOD.replace("all-jobs-passed@" + CHILD_PIN, "all-jobs-passed@" + ref, 1)
                self.assertNotEqual(text, CHILD_GOOD, "%s: the case matches nothing in the valid child" % label)
                code, out = child_check(text)
                self.assertEqual(code, 1, "%s: exit %d, want 1: %s" % (label, code, out))
                self.assertNotIn("Traceback", out, "%s: a crash also exits 1" % label)
                self.assertIn(ref, out, "%s: the output does not name the ref %s: %s" % (label, ref, out))


# The action step must carry neither continue-on-error nor its own if: either lets the required check pass while the
# action is skipped or fails. Each false alarm is a valid child with one layout changed, and the rules must pass it.
# Input that is not UTF-8 must exit 2 with a message, not with a traceback.
CHILD_ACTION_DEFECTS = [
    ("the action step continues on error", "# v1.2.0\n", "# v1.2.0\n        continue-on-error: true\n"),
    ("the action step has its own if", "# v1.2.0\n", "# v1.2.0\n        if: ${{ github.event_name == 'pull_request' }}\n"),
]
NEEDS_BLOCK = "    needs:\n      - lint\n      # - retired-job\n" + NEEDED_JOB
CHILD_FALSE_ALARMS = [
    ("needs as a multi-line flow list", NEEDS_BLOCK, "    needs: [\n      lint,\n      test-mac ]\n"),
    ("block-list needs items indented 8 spaces", NEEDS_BLOCK,
     "    needs:\n        - lint\n        # - retired-job\n        - test-mac # the mac job\n"),
    ("block-list needs at the key's indent", NEEDS_BLOCK,
     "    needs:\n    - lint\n    # - retired-job\n    - test-mac # the mac job\n"),
    ("a comment after steps:", "    steps:\n      - uses: swlshiv", "    steps: # note\n      - uses: swlshiv"),
    ("CRLF line endings", "\n", "\r\n"),
    ("a needed job on an if: that the rules do not read", "    if: ${{ github.event_name == 'pull_request' }}\n",
     "    if: ${{ startsWith(github.ref, 'refs/') }}\n"),
    ("a needed job whose folded if: runs over two lines", "    if: ${{ github.event_name == 'pull_request' }}\n",
     "    if: >-\n      github.event_name\n      == 'pull_request'\n"),
    ("the with block as a flow mapping", "        with:\n          needs: ${{ toJSON(needs) }} # every job above\n",
     '        with: {needs: "${{ toJSON(needs) }}"}\n'),
    ("toJSON in other letters and spaces", "needs: ${{ toJSON(needs) }}", "needs: ${{toJson(needs)}}"),
    ("a comment line in the with block", "        with:\n", "        with:\n          # each job above\n"),
    ("a left-out job that no scope output starts on a pull request", *left_out(
        condition="    if: ${{ github.event_name == 'schedule' && needs.scope.outputs.docs_only != 'true' }}\n")),
]


class ChildActionAndLayouts(unittest.TestCase):
    def test_the_action_step_with_continue_on_error_or_its_own_if_exits_1(self):
        for label, old, new in CHILD_ACTION_DEFECTS:
            with self.subTest(defect=label):
                self.assertIn(old, CHILD_GOOD, label)  # a mutation that matches nothing proves nothing
                text = CHILD_GOOD.replace(old, new, 1)
                code, out = child_check(text)
                self.assertEqual(code, 1, "%s: exit %d, want 1" % (label, code))
                self.assertNotIn("Traceback", out, "%s: a crash also exits 1" % label)
                self.assertTrue(child_problems(text), "%s: no problem under child_problems" % label)

    def test_a_left_out_job_on_an_unread_if_is_named_once_and_not_as_missing(self):
        text = CHILD_GOOD.replace(*left_out(condition="    if: ${{ github.actor != 'x' }}\n"), 1)
        code, out = child_check(text)
        self.assertEqual(code, 1, out)
        self.assertNotIn("missing", out, "an unread if: is reported as a missing job too")
        self.assertIn("extra: job-level if is unreadable", out)
        import all_jobs_passed_rules
        self.assertEqual(sorted(all_jobs_passed_rules.child_unread(text)), out.strip().splitlines())

    def test_a_needed_job_on_a_scope_output_is_told_where_the_condition_belongs(self):
        text = CHILD_GOOD.replace(*left_out(condition="    if: ${{ needs.scope.outputs.docs_only != 'true' }}\n"), 1)
        text = text.replace(NEEDED_JOB, NEEDED_JOB + "      - extra\n", 1)
        code, out = child_check(text)
        self.assertEqual(code, 1, out)
        self.assertNotIn("extra [", out, "the advice to drop the job from needs: would hide it")
        named = [line for line in out.splitlines() if "extra" in line]
        self.assertTrue(named and all("steps" in line and "pr_full" in line for line in named), out)

    def test_the_child_false_alarms_pass(self):
        for label, old, new in CHILD_FALSE_ALARMS:
            with self.subTest(false_alarm=label):
                self.assertIn(old, CHILD_GOOD, label)
                text = CHILD_GOOD.replace(old, new)
                code, out = child_check(text)
                self.assertEqual(code, 0, "%s: exit %d, want 0: %s" % (label, code, out))
                self.assertEqual(child_problems(text), [], "%s: a valid child has problems under child_problems" % label)

    def test_a_non_utf8_file_exits_2_without_a_traceback(self):
        code, out = child_check(b"\xff\xfe" + CHILD_GOOD.encode("utf-8"))
        self.assertEqual(code, 2, "a non-UTF-8 file: exit %d, want 2: %s" % (code, out))
        self.assertNotIn("Traceback", out, "a non-UTF-8 file crashes the reader")

    def test_a_push_only_job_left_out_of_needs_passes(self):
        old = "    if: ${{ github.event_name != 'pull_request' }}\n"  # the push-only job's if
        self.assertIn(old, CHILD_GOOD, "the push-only job's if")
        text = CHILD_GOOD.replace(old, "    if: ${{ github.event_name == 'push' }}\n", 1)
        code, out = child_check(text)
        self.assertEqual(code, 0, "a push-only job left out of needs: exit %d, want 0: %s" % (code, out))
        self.assertEqual(child_problems(text), [], "a push-only job left out of needs has problems under child_problems")


# A child repo that copies this repo's draft, ready and queue split, in the job shape of a real
# child's checks.yml: a scope job, a matrix of heavy shards, a browser job under always(), a lint job, mutation-report, the rollup,
# the queue-deferred marker and ci-done. Each SplitChild case changes one thing in it.
def heavy_if(clause=PR_FULL_CLAUSE, status="!cancelled()"):
    return "${{ %s && !github.event.pull_request.draft%s }}" % (status, clause)


def split_child(rollup_if=ROLLUP_IF, ci_check_if=None, design_if=None, mutation_if=None,
                skips=("ci-check", "design-check", "mutation-report")):
    """The split child's text. `skips` is the list of jobs scope-skips names."""
    ci_check_if = ci_check_if or heavy_if()
    design_if = design_if or heavy_if(status="always()")
    mutation_if = mutation_if or heavy_if()
    scope_skips = "{%s}" % ",".join('"%s":["pr_full"]' % name for name in skips)
    return f"""name: checks
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
  push:
    branches: [main]
  merge_group:
    types: [checks_requested]
jobs:
  scope:
    runs-on: ubuntu-latest
    steps:
      - run: echo scope
  ci-check:
    name: ci-check (${{{{ matrix.target }}}})
    needs: scope
    if: {ci_check_if}
    runs-on: ubuntu-latest
    strategy:
      matrix:
        target: [unit, harness]
    steps:
      - run: make ${{{{ matrix.target }}}}
  design-check:
    needs: scope
    if: {design_if}
    runs-on: ubuntu-latest
    steps:
      - run: echo design
  records:
    needs: scope
    if: ${{{{ !cancelled(){READY_CLAUSE} }}}}
    runs-on: ubuntu-latest
    steps:
      - run: echo records
  mutation-report:
    needs: scope
    if: {mutation_if}
    runs-on: ubuntu-latest
    steps:
      - run: echo mutants
  all-jobs-passed:
    needs: [scope, ci-check, design-check, records, mutation-report]
    if: {rollup_if}
    runs-on: ubuntu-latest
    steps:
      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable # tracks claude-settings stable
        with:
          needs: ${{{{ toJSON(needs) }}}}
          scope-skips: '{scope_skips}'
  queue-deferred:
    needs: scope
    if: ${{{{ needs.scope.outputs.pr_full == 'false' }}}}
    runs-on: ubuntu-latest
    steps:
      - run: echo deferred
  ci-done:
    needs: all-jobs-passed
    if: ${{{{ !cancelled() && github.event_name == 'pull_request' }}}}
    runs-on: ubuntu-latest
    steps:
      - run: echo done
"""


# The same child before the split: no scope job, a rollup off on every draft and on a push.
UNSPLIT_CHILD = """name: checks
on:
  pull_request:
  push:
    branches: [main]
  merge_group:
    types: [checks_requested]
  schedule:
    - cron: '17 3 * * *'
  workflow_dispatch:
    inputs:
      report_failure:
        type: boolean
jobs:
  ci-check:
    if: ${{ !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - run: echo check
  records:
    runs-on: ubuntu-latest
    steps:
      - run: echo records
  design-check:
    if: ${{ always() && !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - run: echo design
  all-jobs-passed:
    needs: [ci-check, records, design-check]
    if: ${{ always() && (github.event_name == 'merge_group' || (github.event_name == 'pull_request' && !github.event.pull_request.draft)) }}
    runs-on: ubuntu-latest
    steps:
      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable
        with:
          needs: ${{ toJSON(needs) }}
"""
ALARM_IF = ("${{ always() && !github.event.pull_request.draft && (github.event_name == 'schedule' || inputs.report_failure) "
            "&& (contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled')) }}")


def alarm_job(expr):
    return "  nightly-alarm:\n    needs: [ci-check]\n    if: %s\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo alarm\n" % expr


class SplitChild(unittest.TestCase):
    """The child rules on a workflow with the draft, ready and queue split."""

    def assert_accepted(self, text, label):
        code, out = child_check(text)
        self.assertEqual(code, 0, "%s: exit %d, want 0: %s" % (label, code, out))

    def assert_refused(self, text, names, label):
        code, out = child_check(text)
        self.assertEqual(code, 1, "%s: the child rules accept it, exit %d: %s" % (label, code, out))
        self.assertNotIn("Traceback", out, "%s: a crash also exits 1" % label)
        self.assertIn(names, out, "%s: the output does not name %s: %s" % (label, names, out))

    # The green baseline of this class: the rollup runs on an unqueued draft, scope-skips names the three clause jobs, and
    # the lint job and the queue-deferred marker (`== 'false'`) carry no fast-PR clause.
    def test_the_split_child_passes(self):
        self.assert_accepted(split_child(), "the split child")
        # The line the action's description gives a child to copy is the accepted if.
        with open(os.path.join(os.path.dirname(HERE), "actions", "all-jobs-passed", "action.yml"), encoding="utf-8") as handle:
            copied = [ln.strip() for ln in handle if ln.strip().startswith("if: ")]
        self.assertEqual(copied, ["if: " + unwrap(ROLLUP_IF)], "action.yml's line to copy differs from ALL_JOBS_PASSED_IF")
        text = split_child()
        line = next(ln for ln in text.splitlines(keepends=True) if ln.startswith("          scope-skips: "))
        for style in (">-", "|"):
            with self.subTest(scope_skips_block=style):
                block = ('          scope-skips: %s\n            {"ci-check":["pr_full"],"design-check":["pr_full"],\n'
                         '            "mutation-report":["pr_full"]}\n') % style
                self.assert_accepted(text.replace(line, block), "a sound scope-skips %s block" % style)

    def test_a_rollup_on_a_draft_through_another_output_is_refused(self):
        other = ROLLUP_IF.replace("needs.scope.outputs.draft_unqueued == 'false'", "needs.scope.outputs.pr_full == 'false'")
        self.assertNotEqual(other, ROLLUP_IF, "the case changes nothing in the rollup's if")
        self.assert_refused(split_child(rollup_if=other), "all-jobs-passed if", "a rollup on a draft with pr_full false")

    def test_a_rollup_that_skips_when_a_needed_job_fails_is_refused(self):
        for result in ("failure", "cancelled"):
            with self.subTest(result=result):
                term = "always() && !contains(needs.*.result, '%s') && " % result
                text = split_child(rollup_if=ROLLUP_IF.replace("always() && ", term))
                self.assertIn(term, text, "the case changes nothing in the rollup's if")
                self.assert_refused(text, "all-jobs-passed if", "a rollup off when a needed job reads " + result)
        for status in ("success()", "!cancelled()", "!failure()"):
            with self.subTest(status=status):
                term = "always() && %s && " % status
                text = split_child(rollup_if=ROLLUP_IF.replace("always() && ", term))
                self.assertIn(term, text, "the case changes nothing in the rollup's if")
                self.assert_refused(text, "all-jobs-passed if", "a rollup that also reads " + status)
        # A second line is read by GitHub, so it is never dropped: the if stays on one line.
        plain = ROLLUP_IF[len("${{ "):-len(" }}")]
        for label, rollup_if in (("a continued line that reads a needed result", plain + "\n      && needs.lint.result == 'success'"),
                                 ("a continued line with success()", plain + "\n      && success()"),
                                 ("a folded block", ">-\n      " + plain)):
            with self.subTest(form=label):
                text = split_child(rollup_if=rollup_if)
                self.assert_refused(text, "one line", label)
                self.assert_refused(text, "all-jobs-passed if", label)

    def test_a_queued_or_ready_arm_that_also_reads_a_scope_output_is_refused(self):
        for label, arm in (("the merge_group arm", "github.event_name == 'merge_group'"),
                           ("the ready pull_request arm", "!github.event.pull_request.draft")):
            with self.subTest(arm=label):
                narrowed = ROLLUP_IF.replace(arm, "(%s && needs.scope.outputs.code == 'true')" % arm)
                self.assertNotEqual(narrowed, ROLLUP_IF, "the case changes nothing in the rollup's if")
                self.assert_refused(split_child(rollup_if=narrowed), "all-jobs-passed if", label + " narrowed by code")
        # The if holds only the four known atoms, so no term is left for the rules to misread. The refusal lists them.
        for extra in ("needs.scope.outputs.code != 'False'", "needs.scope.outputs.mode != 'docs'",
                      "!contains(needs.scope.outputs.mode, 'docs')", "needs.push-skip.outputs.skip != 'true'",
                      "needs.scope.outputs.draft_unqueued != 'true'", "github.actor != 'x'", "github.event_name == 'Pull_Request'",
                      # GitHub reads this as (!a) == 'push', the evaluator as !(a == 'push').
                      "!github.event_name == 'push'"):
            with self.subTest(term=extra):
                widened = ROLLUP_IF.replace("always() && ", "always() && %s && " % extra)
                self.assertNotEqual(widened, ROLLUP_IF, "the case changes nothing in the rollup's if")
                code, out = child_check(split_child(rollup_if=widened))
                self.assertEqual(code, 1, "%s: the child rules accept it, exit %d: %s" % (extra, code, out))
                self.assertNotIn("Traceback", out, "%s: a crash also exits 1" % extra)
                self.assertIn("all-jobs-passed if", out, "%s: the output does not name the rollup's if: %s" % (extra, out))
                self.assertNotIn("unreadable", out, "%s: refused as a crash of the evaluator: %s" % (extra, out))
                listed = out.replace(widened, "").replace(widened[len("${{ "):-len(" }}")], "")  # the echoed if holds the atoms too
                for atom in ("always()", "github.event_name", "github.event.pull_request.draft",
                             "needs.scope.outputs.draft_unqueued == 'false'"):
                    self.assertIn(atom, listed, "%s: the refusal does not say %s may stand there: %s" % (extra, atom, out))

    # The other scope outputs take mixed values here: a draft run with code false and docs true must not start the rollup.
    def test_a_draft_arm_on_two_mixed_scope_outputs_is_refused(self):
        unqueued = "needs.scope.outputs.draft_unqueued == 'false'"
        widened = ROLLUP_IF.replace(unqueued, unqueued + " || (needs.scope.outputs.code == 'false' && needs.scope.outputs.docs == 'true')")
        self.assertNotEqual(widened, ROLLUP_IF, "the case changes nothing in the rollup's if")
        self.assert_refused(split_child(rollup_if=widened), "all-jobs-passed if", "a rollup on a draft with code false and docs true")

    # A failed scope writes no output, so draft_unqueued reads empty.
    def test_a_draft_arm_that_is_true_on_an_empty_draft_unqueued_is_refused(self):
        widened = ROLLUP_IF.replace("draft_unqueued == 'false'", "draft_unqueued != 'true'")
        self.assertNotEqual(widened, ROLLUP_IF, "the case changes nothing in the rollup's if")
        self.assert_refused(split_child(rollup_if=widened), "all-jobs-passed if", "a rollup on a draft with draft_unqueued empty")

    # A child with no fast-PR job: any entry in scope-skips passes a skip that nothing decides, however the YAML spells it.
    def test_scope_skips_in_another_yaml_spelling_is_still_read(self):
        anchor = "          needs: ${{ toJSON(needs) }}\n"
        value = """'{"ci-check":["code"]}'"""
        self.assertEqual(UNSPLIT_CHILD.count(anchor), 1, "the action step's needs line changed: the input must follow it")
        for label, line in (("inline", "scope-skips: " + value), ("the value on the next line", "scope-skips:\n            " + value),
                            ("a quoted key", '"scope-skips": ' + value)):
            with self.subTest(form=label):
                text = UNSPLIT_CHILD.replace(anchor, anchor + "          %s\n" % line)
                self.assert_refused(text, "scope-skips", "scope-skips " + label)

    def test_a_rollup_true_on_push_is_judged_by_the_push_trigger(self):
        on_push = "${{ always() && (github.event_name != 'pull_request' || !github.event.pull_request.draft) }}"
        push = "  push:\n    branches: [main]\n"
        queued = ("${{ always() && (github.event_name == 'merge_group' || "
                  "(github.event_name == 'pull_request' && !github.event.pull_request.draft)) }}")
        text = UNSPLIT_CHILD.replace(queued, on_push)
        self.assertNotEqual(text, UNSPLIT_CHILD, "the case changes nothing in the rollup's if")
        self.assertIn(push, text, "the case has no push trigger to remove")
        with self.subTest(push_trigger=True):
            self.assert_refused(text, "push", "a rollup true on push in a workflow that triggers on push")
        with self.subTest(push_trigger=False):
            no_push = text.replace(push, "").replace("  schedule:\n    - cron: '17 3 * * *'\n", "")
            self.assert_accepted(no_push, "a rollup true on push in a workflow with no push trigger")

    def test_a_clause_job_missing_from_scope_skips_is_refused(self):
        self.assert_refused(split_child(skips=("ci-check", "mutation-report")), "design-check", "scope-skips lacks a clause job")

    def test_a_scope_skips_name_without_the_clause_is_refused(self):
        self.assert_refused(split_child(skips=("ci-check", "design-check", "mutation-report", "records")), "records",
                            "scope-skips names a job with no clause")

    def test_mutation_report_takes_the_pr_full_clause_like_a_heavy_job(self):
        for label, clause in (("the plain clause", PR_FULL_CLAUSE), ("the daily clause", rules_home.PR_FULL_DAILY_CLAUSE)):
            mutation_if = "${{ !cancelled()%s }}" % clause
            with self.subTest(form=label, listed=True):
                self.assert_accepted(split_child(mutation_if=mutation_if), "a listed mutation-report with " + label)
            with self.subTest(form=label, listed=False):
                self.assert_refused(split_child(mutation_if=mutation_if, skips=("ci-check", "design-check")),
                                    "mutation-report", "an unlisted mutation-report with " + label)

    # The job stays out of scope-skips, so only the clause's own form can refuse it.
    def test_a_clause_that_reads_equals_true_is_refused(self):
        text = split_child(ci_check_if=heavy_if(" && needs.scope.outputs.pr_full == 'true'"), skips=("design-check", "mutation-report"))
        self.assert_refused(text, "ci-check", "a heavy job on pr_full == 'true'")

    def test_a_pull_request_only_rollup_with_a_merge_group_trigger_is_refused(self):
        narrowed = "${{ always() && github.event_name == 'pull_request' && !github.event.pull_request.draft }}"
        self.assertIn("  merge_group:\n", UNSPLIT_CHILD)
        queued = ("${{ always() && (github.event_name == 'merge_group' || "
                  "(github.event_name == 'pull_request' && !github.event.pull_request.draft)) }}")
        text = UNSPLIT_CHILD.replace(queued, narrowed)
        self.assertNotEqual(text, UNSPLIT_CHILD, "the case changes nothing in the rollup's if")
        self.assert_refused(text, "merge_group", "a pull-request-only rollup in a queued workflow")

    def test_the_unsplit_child_passes(self):
        self.assert_accepted(UNSPLIT_CHILD, "the unsplit child")
        queued = ("${{ always() && (github.event_name == 'merge_group' || "
                  "(github.event_name == 'pull_request' && !github.event.pull_request.draft)) }}")
        push = "  push:\n    branches: [main]\n"
        merge_group = "  merge_group:\n    types: [checks_requested]\n"
        for expr, trigger in (("${{ always() && !github.event.pull_request.draft }}", push),
                              ("${{ always() && (github.event_name == 'merge_group' || !github.event.pull_request.draft) }}", push),
                              ("${{ always() && (github.event_name == 'workflow_dispatch' || "
                               "(github.event_name == 'pull_request' && !github.event.pull_request.draft)) }}", merge_group)):
            with self.subTest(rollup_if=expr):
                self.assertIn(queued, UNSPLIT_CHILD, "the case changes nothing in the rollup's if")
                self.assertIn(trigger, UNSPLIT_CHILD, "the case has no trigger to remove")
                self.assert_accepted(UNSPLIT_CHILD.replace(queued, expr).replace(trigger, ""), "a child rollup if in use")

    def test_a_schedule_only_alarm_job_stays_off_the_rollup(self):
        compared = ("${{ always() && !github.event.pull_request.draft && "
                    "(github.event_name == 'schedule' || inputs.report_failure == true) }}")
        for label, expr in (("a bare input", ALARM_IF), ("an input compared with true", compared)):
            with self.subTest(form=label):
                self.assert_accepted(UNSPLIT_CHILD + alarm_job(expr), "the unsplit child with an alarm job that reads " + label)

    # The other side of the alarm case: a job that reads inputs and does run on a green pull request still needs the rollup.
    def test_an_inputs_job_that_runs_on_a_green_pull_request_is_still_needed(self):
        on_pr = "${{ always() && !github.event.pull_request.draft && (inputs.report_failure || github.event_name == 'pull_request') }}"
        self.assert_refused(UNSPLIT_CHILD + alarm_job(on_pr), "nightly-alarm", "a job on a green pull request, not needed")


# The rollup side of the merge and rest flags: a shard whose suite steps skip by its flag still ends success, because its job runs. all-jobs-passed passes that result, fails a failed shard, and needs each shard. Controls: green on the old check.sh.
class ShardsRunWithTheirFlagFalse(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.needed = needs_of(job_block(self.text, ALL_JOBS_PASSED_JOB)) or []

    def needs_json(self, failed=None):
        needs = {name: {"result": "success"} for name in self.needed}
        if failed is not None:
            needs[failed]["result"] = "failure"
        return needs

    # Ruling (owner, 21:19 CST Nov 24 2026): a ready pull_request runs only the Windows-marked tests, so the
    # Windows shards (PUSH_OFF_SHARDS) are off on it, and all-jobs-passed needs merge shard 1 and the rest jobs, not merge shards 2 to 10.
    def test_the_rollup_needs_merge_shard_one_and_the_rest_jobs_and_no_windows_shard(self):
        # Named failure: all-jobs-passed needs a Windows shard that a ready pull_request skips, or lacks a job the ready run runs.
        missing = [name for name in SUITE_FLAG if name not in PUSH_OFF_SHARDS and name not in self.needed]
        self.assertEqual(missing, [], f"all-jobs-passed does not need these jobs, so their results are not in the verdict: {missing}")
        needed_shards = [name for name in PUSH_OFF_SHARDS if name in self.needed]
        self.assertEqual(needed_shards, [], f"all-jobs-passed needs shards a ready pull_request skips: {needed_shards}")

    def test_each_suite_job_runs_on_a_ready_pull_request_with_its_flag_false_except_a_windows_shard(self):
        # Named failure: a job-level if that skips a non-shard job with its flag false would make its result skipped, not success.
        # A Windows shard is off on a ready pull_request at job level by the ruling, so the case expects it off.
        jobs = all_jobs(self.text)
        for name, flag in SUITE_FLAG.items():
            with self.subTest(job=name):
                self.assertIn(name, jobs, f"{name} is not a job in checks.yml")
                expr = jobs[name]["if"]
                self.assertIsNotNone(expr, f"{name} has no job-level if")
                if name in PUSH_OFF_SHARDS:
                    self.assertFalse(eval_with(expr, "pull_request", {"records_only_skip": "false"}),
                                     f"{name} runs on a ready pull_request; the ruling takes a Windows shard off it: if {expr}")
                    continue
                # The short run output is read too: false here, so the case still reads the flags alone.
                self.assertTrue(eval_with(expr, "pull_request", {flag: "false", "records_only_skip": "false", SHORT_RUN_OUTPUT: "false"},
                                          default="true"),
                                f"{name} is skipped at job level on a ready pull_request with {flag} false: if {expr}")

    def test_a_ready_pull_request_run_with_the_thirteen_shards_skipped_passes_the_rollup(self):
        # Ruling (owner, 21:19 CST Nov 24 2026). The ready run skips the 13 Windows shards; a skipped job that the rollup needs fails
        # check.sh, so the rollup must not need them. Named failure: all-jobs-passed needs a shard, so every ready run goes red.
        needs = self.needs_json()
        for name in PUSH_OFF_SHARDS:
            if name in needs:
                needs[name]["result"] = "skipped"
        code, out = check_sh(needs)
        self.assertEqual(code, 0, f"the rollup refuses a ready run whose Windows shards are skipped: {out}")

    def test_a_green_rollup_passes_with_each_shard_success_whatever_its_steps_did(self):
        code, out = check_sh(self.needs_json())
        self.assertEqual(code, 0, f"the rollup fails with every job a success: {out}")

    def test_a_failed_shard_fails_the_rollup(self):
        # Ruling (owner, 21:19 CST Nov 24 2026): the Windows shards are not needed, so the cases below are the needed jobs only.
        for name in (n for n in SUITE_FLAG if n not in PUSH_OFF_SHARDS):
            with self.subTest(shard=name):
                self.assertIn(name, self.needed, f"{ALL_JOBS_PASSED_JOB} does not need {name}, so its failure is no verdict")
                code, out = check_sh(self.needs_json(failed=name))
                self.assertNotEqual(code, 0, f"a failed {name} passes the rollup: {out}")


def with_job_if(text, job, expr):
    """checks.yml with `job`'s one job-level if line replaced by `expr`, or removed when expr is None. None unless the job has
    exactly one if line."""
    body = job_block(text, job) or ""
    lines = [ln for ln in body.splitlines(keepends=True) if ln.startswith("    if:")]
    if len(lines) != 1:
        return None
    return text.replace(body, body.replace(lines[0], "" if expr is None else "    if: %s\n" % expr, 1), 1)


# checks' run condition: it runs on any guard shard's result, and skips only when scope did not succeed or the records-only skip is set.
CHECKS_IF = "${{ !cancelled() && needs.scope.result == 'success' && needs.scope.outputs.records_only_skip != 'true' }}"


class ExemptionCases(unittest.TestCase):
    """off_problems on checks.yml with checks' job-level if swapped: a control on the workflow's own if, the ifs the rules must
    refuse (always(), a run condition that drops the scope result), and an if on another needed job, which keeps the rule. Each
    refused if is a run that could go green when scope did not succeed, or a lint suite that skips when a shard failed."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_a_checks_with_its_workflow_if_is_not_flagged(self):
        # Control: the if the workflow has now passes the rules, so off_problems reads checks clean.
        self.assertIsNotNone(all_jobs(self.text).get("checks", {}).get("if"), "scope: checks has no job-level if, so the control reads nothing")
        problems = off_problems(self.text)
        self.assertEqual(problems, [], "checks with its workflow if is flagged: %s" % problems)

    def test_a2_checks_with_the_run_condition_is_not_flagged(self):
        """checks runs on any shard result and skips only when scope did not succeed or the records-only skip is set (the wider
        run condition that the shards' proof needs, test_windows_split.py checks_if_problems). The rules must accept that if."""
        text = with_job_if(self.text, "checks", CHECKS_IF)
        self.assertIsNotNone(text, "scope: checks.yml has no single job-level if line in checks to swap")
        problems = off_problems(text)
        self.assertEqual(problems, [], "checks with the run condition is flagged: %s" % problems)

    def test_b_checks_with_always_is_flagged(self):
        text = with_job_if(self.text, "checks", "${{ always() }}")
        self.assertIsNotNone(text, "scope: checks.yml has no single job-level if line in checks to swap")
        self.assertTrue(off_problems(text), "checks with always() passes the rules: its lint suite would run when scope did not succeed")

    def test_c_checks_whose_if_drops_the_scope_result_is_flagged(self):
        shard_results = " && ".join("needs.%s.result == 'success'" % job for job in LINUX_GUARD_JOBS)
        for label, expr in (
            ("!cancelled() alone", "${{ !cancelled() }}"),
            ("the shard results without the scope result", "${{ !cancelled() && %s }}" % shard_results),
        ):
            with self.subTest(if_=label):
                text = with_job_if(self.text, "checks", expr)
                self.assertIsNotNone(text, "scope: checks.yml has no single job-level if line in checks to swap")
                self.assertTrue(off_problems(text), "checks with %s passes the rules: a skipped scope would still run its lint" % label)

    def test_a3_the_debt_retire_job_with_checks_job_level_if_is_not_flagged(self):
        # The Debt retire job runs on checks' own if, so the rules exempt it as they exempt checks. The if is read from checks, not copied.
        want = job_if_of(self.text, CHECKS_JOB)
        self.assertIsNotNone(want, "scope: checks has no job-level if to copy")
        text = with_job_if(self.text, CHECKS_DEBT_JOB, want)
        self.assertIsNotNone(text, "scope: %s has no single job-level if line to swap" % CHECKS_DEBT_JOB)
        problems = off_problems(text)
        self.assertEqual(problems, [], "%s with checks' if is flagged: %s" % (CHECKS_DEBT_JOB, problems))

    def test_d_another_needed_job_with_a_different_job_level_if_is_still_flagged(self):
        text = with_job_if(self.text, "checks-hooks", "${{ needs.scope.outputs.code == 'true' }}")
        self.assertIsNotNone(text, "scope: checks-hooks has no single job-level if line to swap")
        self.assertTrue(off_problems(text), "checks-hooks with a job-level if that is not the records-only skip passes the rules")


class LintJobsNeeded(unittest.TestCase):
    """merge.lintJobs in .github/stamp.json names the lint family: the checks.yml jobs that lane lint reads. Each one is needed by
    all-jobs-passed and by ci-done, so its red blocks the merge and posts the comment. The family names checks and at least two more."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        with open(MERGE_CONFIG, encoding="utf-8") as f:
            self.merge = json.load(f).get("merge", {})

    def family(self):
        """The family's job names. Scope first: the list must name checks and at least two more before any job is probed."""
        jobs = self.merge.get("lintJobs")
        self.assertIsInstance(jobs, list, "stamp merge.lintJobs is missing or not a list, so lane lint names no job family")
        self.assertGreaterEqual(len(jobs), 3, "stamp merge.lintJobs names %d job(s), want at least 3" % len(jobs))
        self.assertIn(CHECKS_JOB, jobs, "stamp merge.lintJobs does not name %s" % CHECKS_JOB)
        return jobs

    def test_the_family_names_checks_and_at_least_two_more(self):
        self.family()

    def test_every_family_job_is_needed_by_all_jobs_passed(self):
        # Named failure: a lint job is missing from all-jobs-passed's needs, so its red cannot block the merge.
        needed = needs_of(job_block(self.text, ALL_JOBS_PASSED_JOB)) or []
        for job in self.family():
            self.assertIn(job, needed, "lint job %s is not in %s's needs: its red would not block the merge" % (job, ALL_JOBS_PASSED_JOB))

    def test_every_family_job_is_needed_by_ci_done(self):
        # Named failure: a lint job is missing from ci-done's needs, so its red posts no comment.
        needed = needs_of(job_block(self.text, FAN_IN)) or []
        for job in self.family():
            self.assertIn(job, needed, "lint job %s is not in %s's needs: its red would post no comment" % (job, FAN_IN))


# The rollup on a records-only short run (ruling MQa, owner, 19:08 CST Dec 3, 2026). The heavy jobs the rollup needs skip on the short run,
# and check.sh passes those skips. The lint family and the debt retire job still run, so a failed or skipped one reads red.
class ShortRunRollup(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.needed = needs_of(job_block(self.text, ALL_JOBS_PASSED_JOB)) or []
        self.heavy = short_run_heavy_jobs(self.text)
        self.lint = [*LINT_FAMILY, CHECKS_DEBT_JOB]
        self.skips = scope_skips_input(self.text)
        self.assertIsNotNone(self.skips, f"{ALL_JOBS_PASSED_JOB} has no scope-skips input, so a short run reads red")

    def needs_json(self, short="true", skipped=(), failed=None):
        """toJSON(needs) of one run: every needed job succeeds, scope carries the two outputs the rollup reads, and the named jobs skip or fail."""
        needs = {name: {"result": "success"} for name in self.needed}
        needs["scope"] = {"result": "success", "outputs": {"records_only_skip": "false", SHORT_RUN_OUTPUT: short}}
        for name in skipped:
            needs[name]["result"] = "skipped"
        if failed is not None:
            needs[failed]["result"] = "failure"
        return needs

    def test_a_short_run_with_the_heavy_jobs_skipped_passes_the_rollup(self):
        # Named failure: the rollup reads a heavy job's skip on a short run as red, so every short run goes red.
        self.assertTrue(self.heavy, "scope: the rollup needs no heavy job, so the case has no skip to pass")
        code, out = check_sh(self.needs_json(skipped=self.heavy), self.skips)
        self.assertEqual(code, 0, f"the rollup refuses a short run whose heavy jobs skip: {out}")

    def test_a_short_run_with_a_failed_lint_job_fails_the_rollup(self):
        for name in self.lint:
            with self.subTest(lint=name):
                self.assertIn(name, self.needed, f"{ALL_JOBS_PASSED_JOB} does not need {name}, so its failure is no verdict")
                code, out = check_sh(self.needs_json(skipped=self.heavy, failed=name), self.skips)
                self.assertNotEqual(code, 0, f"a failed {name} passes a short run: {out}")

    def test_a_short_run_with_a_skipped_lint_job_fails_the_rollup(self):
        # Named failure: check.sh passes a skipped lint job on a short run. No lint job carries the short-run clause, so its skip stays red.
        for name in self.lint:
            with self.subTest(lint=name):
                self.assertIn(name, self.needed, f"{ALL_JOBS_PASSED_JOB} does not need {name}, so its skip is no verdict")
                self.assertNotIn(name, short_run_jobs(self.text), f"scope: {name} carries the short-run clause, so its skip is a heavy skip")
                code, out = check_sh(self.needs_json(skipped=[*self.heavy, name]), self.skips)
                self.assertNotEqual(code, 0, f"a skipped {name} passes a short run: {out}")

    def test_heavy_jobs_skipped_without_a_short_run_still_fail(self):
        code, out = check_sh(self.needs_json(short="false", skipped=self.heavy), self.skips)
        self.assertNotEqual(code, 0, f"heavy jobs skip without a short run and pass the rollup: {out}")


class FastPrRollup(unittest.TestCase):
    """The fast-PR form (plan D of the queue builds), end to end on the real checks.yml. The scope job's pr_full flag (FastPrFlag in
    lint/test_ci_scope.py reads it) is the flag the rollup's named skips read: check.sh passes a heavy job skipped by its named flag only
    when that flag is exactly "false". The named jobs are the ones the workflow's scope-skips map names, so an empty map fails here."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.needed = needs_of(job_block(self.text, ALL_JOBS_PASSED_JOB)) or []
        self.skips = scope_skips_input(self.text)
        self.named = sorted(scope_skips_map(self.text))

    def needs_json(self, flags, skipped=()):
        """toJSON(needs) of one run: every needed job succeeds, scope carries the run's outputs, and the named jobs skip."""
        needs = {name: {"result": "success"} for name in self.needed}
        needs["scope"] = {"result": "success", "outputs": flags}
        for name in skipped:
            needs[name]["result"] = "skipped"
        return needs

    # Named failure: a queued pull request's named heavy jobs skip and the rollup refuses the skip, so every queued pull request goes red.
    def test_a_queued_pull_request_passes_with_its_named_heavy_jobs_skipped(self):
        flags = scope_run(["README.md"], rules=QUEUE_RULES)
        self.assertEqual(flags.get(PR_FULL), "false", f"scope: a queued pull request does not set {PR_FULL} false")
        self.assertTrue(self.named, "scope-skips names no job, so a queued pull request skips no heavy job the rollup can pass")
        code, out = check_sh(self.needs_json(flags, skipped=self.named), self.skips)
        self.assertEqual(code, 0, f"the rollup refuses a queued pull request whose named heavy jobs skip: {out}")

    # Named failure: a merge queue run passes a named skip, so the queue's own run would skip a heavy job the rollup then reads green.
    def test_a_merge_queue_run_refuses_a_named_skip(self):
        self.assert_refused(dict(event="merge_group", base="", rules=QUEUE_RULES), "a merge queue run")

    # Named failure: a pull request on a base with no queue rule passes a named skip that nothing else runs.
    def test_a_pull_request_with_the_queue_off_refuses_a_named_skip(self):
        for label, rules in (("a plain rule set", PLAIN_RULES), ("no rules", NO_RULES)):
            with self.subTest(base=label):
                self.assert_refused(dict(rules=rules), f"a pull request on {label}")

    # Named failure: a failed rules read passes a named skip, so an unread ruleset can turn the heavy jobs off.
    def test_an_unread_ruleset_refuses_a_named_skip(self):
        self.assert_refused(dict(rules=None), "a pull request whose rules read failed")

    def assert_refused(self, scope_kwargs, label):
        flags = scope_run(["README.md"], **scope_kwargs)
        self.assertEqual(flags.get(PR_FULL), "true", f"scope: {label} does not set {PR_FULL} true")
        self.assertTrue(self.named, "scope-skips names no job, so the refusal has no named skip to refuse")
        code, out = check_sh(self.needs_json(flags, skipped=self.named), self.skips)
        self.assertNotEqual(code, 0, f"{label} passes a named skip whose {PR_FULL} is true: {out}")

    # On a queued base, a ready run whose draft run is still running starts its lint jobs. The rollup must pass them as the ifs start them,
    # since a skipped lint job that the rollup needs would leave the ready run red. Each needed job starts when its own if says so and
    # reads success; every other needed job reads skipped. The scope outputs are the real ones of that run. A proven draft passes the same
    # skips, through draft_proven.
    def test_a_queued_ready_run_passes_the_rollup_with_the_jobs_its_ifs_start(self):
        ready = scope.ReadyRunOnTheQueue.run_of(9, "HEAD", None, "in_progress")
        cases = {
            "the draft run passed": ([ready, scope.ReadyRunOnTheQueue.run_of(8, "HEAD")],
                                     {"8": {"scope": "success", "all-jobs-passed": "success"}}, "true"),
            "the draft run is still running": ([ready, scope.ReadyRunOnTheQueue.run_of(8, "HEAD", None, "in_progress")], {}, "false"),
        }
        jobs = all_jobs(self.text)
        for label, (runs, run_jobs, proven) in cases.items():
            with self.subTest(draft=label):
                flags = scope_run(["README.md"], pr_action="ready_for_review", rules=QUEUE_RULES, runs=runs, jobs=run_jobs)
                self.assertEqual(flags.get("queued_ready"), "true", f"{label}: queued_ready is {flags.get('queued_ready')!r}")
                self.assertEqual(flags.get("draft_proven"), proven, f"{label}: draft_proven is {flags.get('draft_proven')!r}")
                needs = {}
                for name in self.needed:
                    if name == "scope":
                        needs[name] = {"result": "success", "outputs": flags}
                        continue
                    expr = jobs.get(name, {}).get("if")
                    starts = expr is None or bool(eval_value(expr, "pull_request", "false", draft=False, values=flags, action="ready_for_review",
                                                             results=defaultdict(lambda: "success")))
                    needs[name] = {"result": "success" if starts else "skipped"}
                unnamed = sorted(n for n, row in needs.items() if row["result"] == "skipped" and n not in self.named)
                code, out = check_sh(needs, self.skips)
                self.assertEqual(code, 0, f"{label}: the rollup refuses the ready run, whose skipped jobs the scope map does not name: {unnamed}")

    # Control, green on the old rollup: every job ran, so the rollup passes a queued pull request with no skip at all.
    def test_a_queued_pull_request_with_every_job_run_passes(self):
        code, out = check_sh(self.needs_json(scope_run(["README.md"], rules=QUEUE_RULES)), self.skips)
        self.assertEqual(code, 0, f"the rollup refuses a queued pull request with every job run: {out}")

    # Named failure: a named job runs on a queued pull request (its if ignores the flag), or skips on a plain pull request. ci-done
    # takes the same clause, so a queued pull request's fast jobs alone reach it. Every other scope output reads "false" (records-only
    # skip off, short run off), so pr_full alone decides each if.
    def test_each_named_job_and_ci_done_skip_only_when_pr_full_is_false(self):
        self.assertTrue(self.named, "scope-skips names no job, so no heavy job carries the fast-PR clause")
        jobs = all_jobs(self.text)
        for name in [*self.named, FAN_IN]:
            expr = jobs.get(name, {}).get("if")
            with self.subTest(job=name):
                self.assertIsNotNone(expr, f"{name} has no job-level if")
                self.assertFalse(eval_with(expr, "pull_request", {PR_FULL: "false"}, default="false"),
                                 f"{name} runs on a pull request with {PR_FULL} false: if {expr}")
                self.assertTrue(eval_with(expr, "pull_request", {PR_FULL: "true"}, default="false"),
                                f"{name} skips on a pull request with {PR_FULL} true: if {expr}")


def fast_pr_text(job_if):
    """A checks.yml-shaped text: one heavy job, checks-rest, with the job-level if `job_if` (no if line when None), named in the
    rollup's scope-skips map as the fast-PR form names it."""
    lines = ["jobs:", "  scope:", "    runs-on: ubuntu-latest", "    steps:", "      - run: echo scope",
             "  checks-rest:", "    runs-on: ubuntu-latest", "    needs: scope"]
    if job_if is not None:
        lines.append(f"    if: {job_if}")
    lines += ["    steps:", "      - run: echo rest",
              "  all-jobs-passed:", "    runs-on: ubuntu-latest", f"    if: {ROLLUP_IF}", "    needs:", "      - checks-rest",
              "    steps:", "      - uses: $/actions/all-jobs-passed", "        with:", "          needs: ${{ toJSON(needs) }}",
              "          scope-skips: '{\"checks-rest\":[\"pr_full\"]}'"]
    return "\n".join(lines) + "\n"


class FastPrWiring(unittest.TestCase):
    """The wiring rule (scope_skips_problems) on the fast-PR form: a named job whose job-level if reads the pr_full flag is the form
    plan D builds. A named job whose if does not read the flag would skip with nothing to decide it, so the rule refuses it."""

    # Named failure: the rule refuses the fast-PR form the workflow means, so the form cannot be wired.
    def test_a_named_job_whose_if_reads_pr_full_passes_the_wiring_rule(self):
        problems = scope_skips_problems(fast_pr_text(f"${{{{ needs.scope.outputs.{PR_FULL} != 'false' }}}}"))
        self.assertEqual(problems, [], f"a named job that reads {PR_FULL} is refused by the wiring rule: {problems}")

    # Control, green on the old rule: a named job whose if does not read the flag is refused.
    def test_a_named_job_whose_if_does_not_read_pr_full_is_refused(self):
        for job_if in (None, "${{ github.event_name != 'push' }}"):
            with self.subTest(job_if=job_if):
                self.assertTrue(scope_skips_problems(fast_pr_text(job_if)), f"a named job with if {job_if!r} passes the wiring rule")


class DailyMutationReport(unittest.TestCase):
    """mutation-report is the heavy job the daily keeps on a proven head: a queue run replays the known defects only,
    so it proves nothing for the daily's run of the job. Its job-level if keeps the fast-PR clause for every event but a
    schedule, and a schedule runs it whatever pr_full says. Each case reads the real checks.yml."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.expr = all_jobs(self.text).get("mutation-report", {}).get("if")
        self.assertIsNotNone(self.expr, "mutation-report has no job-level if, so the daily has nothing to read off it")

    # Named failure: the daily skips mutation-report on a proven head, so the mutation tests never run for the daily's head.
    def test_mutation_report_runs_on_a_schedule_whatever_pr_full_says(self):
        matrix = (("schedule", "false", True), ("schedule", "true", True), ("pull_request", "false", False),
                  ("pull_request", "true", True), ("merge_group", "false", False), ("push", "false", False))
        for event, flag, want in matrix:
            with self.subTest(event=event, pr_full=flag):
                got = eval_with(self.expr, event, {PR_FULL: flag}, default="false")
                self.assertEqual(got, want, f"mutation-report on {event} with {PR_FULL} {flag} is {got}, want {want}: if {self.expr}")

    # Named failure: the fast-PR readers do not take the daily clause, so they read mutation-report as a job with no fast-PR clause.
    def test_the_fast_pr_readers_take_the_daily_clause(self):
        daily = ("${{ (github.event_name != 'push') && needs.scope.outputs.records_only_skip != 'true' "
                 "&& needs.scope.outputs.records_only_short_run != 'true' && (needs.scope.outputs.pr_full != 'false' || github.event_name == 'schedule') }}")
        self.assertTrue(reads_pr_full(daily), f"reads_pr_full refuses the daily clause of mutation-report: {daily}")
        plain = "${{ (github.event_name != 'push') && needs.scope.outputs.records_only_skip != 'true' && needs.scope.outputs.pr_full != 'false' }}"
        self.assertTrue(reads_pr_full(plain), "control: reads_pr_full must still take the plain fast-PR clause")
        stripped = without_pr_full(daily)
        self.assertFalse(reads_pr_full(stripped), f"without_pr_full leaves the fast-PR clause on the daily form: {stripped}")
        self.assertNotIn("pr_full", stripped, f"without_pr_full leaves the flag or the daily clause on the daily form: {stripped}")
        self.assertNotIn("schedule", stripped, f"without_pr_full leaves the daily clause on the daily form: {stripped}")
        self.assertTrue(reads_pr_full(self.expr), f"the workflow's own mutation-report if does not read as a fast-PR form: {self.expr}")


class QueueProofJobs(unittest.TestCase):
    """queue_proof_jobs (all_jobs_passed_rules.py) is the one list of jobs the daily's strict queue proof judges: the needed jobs whose
    job-level if ends in the plain fast-PR clause, less the daily's form. The daily skips those jobs on a queue run's proof, so the list
    holds the heavy jobs only. Each case reads the real checks.yml."""

    def proof_jobs(self):
        self.assertTrue(hasattr(rules_home, "queue_proof_jobs"),
                        "all_jobs_passed_rules has no queue_proof_jobs, so the daily's strict queue proof has no list of the jobs it judges")
        with open(CHECKS, encoding="utf-8") as f:
            return rules_home.queue_proof_jobs(f.read())

    # Named failure: the list is not the 57 heavy jobs the daily skips on a queue proof, so the daily judges too few or too many jobs.
    def test_it_returns_the_57_heavy_jobs_the_daily_skips_on_a_queue_proof(self):
        names = self.proof_jobs()
        self.assertEqual(len(names), 57, f"queue_proof_jobs must name the 57 heavy jobs the daily skips on a queue proof, got {len(names)}: {names}")
        self.assertIn("checks-hooks", names, "checks-hooks is a heavy job the daily skips on a queue proof, but queue_proof_jobs omits it")

    # Named failure: mutation-report or a lint job is judged, so a queue run that ran only part of its steps (or only lint's) is no proof for
    # a job the daily still runs.
    def test_mutation_report_and_the_lint_jobs_are_not_judged(self):
        names = self.proof_jobs()
        for name in ("mutation-report", "checks", "checks-2", "checks-3", "checks-debt-retire"):
            with self.subTest(job=name):
                self.assertNotIn(name, names, f"{name} is judged by the queue proof, but the daily still runs it: the proof must not ask it for steps")


class QueueDeferredJob(unittest.TestCase):
    """The queue-deferred marker (checks.yml, the fast-PR form): it runs on a pull_request whose scope flag pr_full is "false", a draft
    or a ready one, and only then. Each case reads the real checks.yml."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    # Named failure: the marker skips a draft run scoped fast, so the merge tool reads that run's head as a full run (merge/merge.py
    # fast_only, FAST_ONLY_STOP), or runs on a queued run or a pull request the fast form does not defer. Inferred, not stated: the draft
    # run is the only run before the queue, so it carries the marker. Every case below is one row of the matrix, each read with its own
    # pr_full value.
    def test_queue_deferred_runs_on_a_pull_request_scoped_fast_draft_or_ready(self):
        expr = all_jobs(self.text).get(QUEUE_DEFERRED_JOB, {}).get("if")
        self.assertIsNotNone(expr, f"{QUEUE_DEFERRED_JOB} has no job-level if")
        matrix = (("pull_request", False, "false", True), ("pull_request", False, "true", False),
                  ("pull_request", True, "false", True), ("merge_group", False, "false", False), ("push", False, "false", False))
        for event, draft, flag, want in matrix:
            with self.subTest(event=event, draft=draft, pr_full=flag):
                got = eval_with(expr, event, {PR_FULL: flag}, default="false", draft=draft)
                self.assertEqual(got, want, f"{QUEUE_DEFERRED_JOB} on {event} (draft {draft}, {PR_FULL} {flag}) is {got}, want {want}: {expr}")

    # Named failure: the marker is a needed job of all-jobs-passed, so its skip on every other run reads red on the rollup; or it needs a
    # job other than scope, so the pr_full it reads is not the one scope wrote.
    def test_queue_deferred_needs_only_scope_and_is_no_rollup_need(self):
        block = job_block(self.text, QUEUE_DEFERRED_JOB)
        self.assertIsNotNone(block, f"no {QUEUE_DEFERRED_JOB} job in checks.yml")
        self.assertEqual(needs_of(block), ["scope"], f"{QUEUE_DEFERRED_JOB} needs are not [scope]")
        rollup = needs_of(job_block(self.text, ALL_JOBS_PASSED_JOB) or "") or []
        self.assertTrue(rollup, "the rollup's needs were not read: an empty match would prove nothing")
        self.assertNotIn(QUEUE_DEFERRED_JOB, rollup, f"{ALL_JOBS_PASSED_JOB} needs {QUEUE_DEFERRED_JOB}: its skip reads red on every other run")



class InstallCheckoutJobs(unittest.TestCase):
    """The four install.sh checkout-detection jobs (INSTALL_JOBS, checks-install-checkout, -2, -3 and -4) on checks.yml. Each starts on a ready
    pull_request whose scope install_pr is true (a ready run that sets the `code` flag), and on any run that pr_full leaves on. Each skips on a
    draft, and on a ready run of a queued base that sets no `code` flag, which the queue's run covers. Each job's job-level if ends in
    PR_FULL_INSTALL_CLAUSE (all_jobs_passed_rules.py). The cases read the real checks.yml and the outputs of a real run of ci-scope.sh
    (test_ci_scope.run)."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.jobs = all_jobs(self.text)
        self.assertEqual([name for name in INSTALL_JOBS if name not in self.jobs], [], "an install shard job is not a job of checks.yml")

    def starts(self, flags, draft=False):
        """{job: whether its job-level if starts on a pull_request run with these scope outputs}."""
        return {name: eval_with(self.jobs[name]["if"], "pull_request", flags, default="false", draft=draft) for name in INSTALL_JOBS}

    # Named failure: a ready run on a queued base leaves the install suite to the queue, so a ready pull request that sets the `code` flag
    # never runs it before the queue does. The first assert proves the queue rule is on for this run.
    def test_the_install_checkout_jobs_start_on_a_ready_pull_request_that_touches_the_suite(self):
        flags = scope_run(["install.sh"], rules=QUEUE_RULES)
        self.assertEqual(flags.get(PR_FULL), "false", f"scope: a queued pull request does not set {PR_FULL} false: {flags.get(PR_FULL)!r}")
        got = self.starts(flags)
        self.assertEqual(got, {name: True for name in INSTALL_JOBS},
                         f"a ready pull request that touches install.sh on a queued base: the install jobs start as {got}")

    # Control, green on the old rules: a draft that sets `code`, and a ready run that sets no `code`, both skip the four jobs on a queued
    # base. Named failure: a job starts on a draft, so an unreviewed draft runs the suite.
    def test_the_install_checkout_jobs_skip_on_a_draft_and_on_an_untouched_ready_run_of_a_queued_base(self):
        for label, paths, draft in (("a draft that touches install.sh", ["install.sh"], True),
                                    ("a ready run that touches only README.md", ["README.md"], False)):
            with self.subTest(run=label):
                flags = scope_run(paths, rules=QUEUE_RULES, draft=draft)
                self.assertEqual(flags.get(PR_FULL), "false", f"scope: {label} on a queued base does not set {PR_FULL} false: {flags.get(PR_FULL)!r}")
                got = self.starts(flags, draft=draft)
                self.assertEqual(got, {name: False for name in INSTALL_JOBS}, f"{label} on a queued base starts the install jobs: {got}")

    # Named failure: a ready run on a queued base leaves the view suite to the queue, so a page change that the view builder cannot read
    # goes red there first and the queue drops the pull request.
    def test_the_view_suite_runs_on_a_ready_pull_request_that_changes_the_page_or_its_view_builder_and_not_on_a_draft(self):
        command = "python3 skills/waiting-page/test_view.py"
        for path in ("skills/waiting-page/page.html", "skills/waiting-page/view.py"):
            for draft in (False, True):
                with self.subTest(path=path, draft=draft):
                    flags = scope_run([path], rules=QUEUE_RULES, draft=draft)
                    self.assertEqual(flags.get(PR_FULL), "false", f"scope: a queued pull request does not set {PR_FULL} false: {flags.get(PR_FULL)!r}")
                    ran = [name for name, job in self.jobs.items() for step in step_blocks(job_block(self.text, name) or "")
                           if (step_key(step, "run") or "").strip() == command
                           and eval_with(job["if"], "pull_request", flags, draft=draft)
                           and eval_with(unwrap(step_key(step, "if")), "pull_request", flags, draft=draft)]
                    self.assertEqual(len(ran), 0 if draft else 1, f"{'a draft' if draft else 'a ready run'} that changes {path} runs the view suite in: {ran}")

    # Control, green on the old rules: on a base with no queue, and on a push, the four jobs start as they always did.
    def test_the_install_checkout_jobs_start_on_a_base_with_no_queue_and_on_a_push(self):
        for label, flags in (("a ready pull request on a base with no queue", scope_run(["README.md"], rules=PLAIN_RULES)),
                             ("a push that touches install.sh", scope_run(["install.sh"], event="push", proven=True))):
            with self.subTest(run=label):
                self.assertEqual(flags.get(PR_FULL), "true", f"scope: {label} does not set {PR_FULL} true: {flags.get(PR_FULL)!r}")
                got = self.starts(flags)
                self.assertEqual(got, {name: True for name in INSTALL_JOBS}, f"{label}: the install jobs start as {got}")

    # Named failure: the rules do not read a job's install clause as the fast-PR form, or do not peel it off, so the rollup judges the job by
    # a form it does not know, and the named skip for the job is refused.
    def test_the_rules_read_each_install_checkout_job_as_the_fast_pr_form(self):
        for name in INSTALL_JOBS:
            expr = self.jobs[name]["if"]
            with self.subTest(job=name, check="ends in PR_FULL_INSTALL_CLAUSE"):
                self.assertTrue((unwrap(expr) or "").endswith(rules_home.PR_FULL_INSTALL_CLAUSE),
                                f"{name}'s if does not end in PR_FULL_INSTALL_CLAUSE: {expr}")
            with self.subTest(job=name, check="reads as the fast-PR form"):
                self.assertTrue(reads_pr_full(expr), f"{name}'s if does not read as the fast-PR form: {expr}")
            with self.subTest(job=name, check="peels to the records-only skip"):
                self.assertEqual(unwrap(without_short_run(expr)), RECORDS_ONLY_CONDITION,
                                 f"{name}'s if does not peel to the records-only skip alone: {expr}")

    # Control, green on the old rules: a wrong install clause is refused. Each wrong form makes a job run or skip on a run the flag does not
    # decide, so the rules name the job as a job with no fast-PR form.
    def test_a_wrong_install_clause_is_refused(self):
        job = INSTALL_JOBS[0]
        records = "needs.scope.outputs.records_only_skip != 'true' && needs.scope.outputs.records_only_short_run != 'true'"
        wrong = {
            "the flag inverted": "${{ " + records + " && (needs.scope.outputs.pr_full != 'false' || needs.scope.outputs.install_pr == 'false') }}",
            "the flag with no pr_full": "${{ " + records + " && needs.scope.outputs.install_pr == 'true' }}",
        }
        for label, expr in wrong.items():
            with self.subTest(clause=label):
                text = with_job_if(self.text, job, expr)
                self.assertIsNotNone(text, f"{job} does not have exactly one job-level if line to replace")
                problems = [p for p in all_problems(text) if p.startswith(job + " ")]
                self.assertTrue(problems, f"a {job} whose if has {label} passes the rules: {expr}")


class CheckCli(unittest.TestCase):
    """The repo check's first line and exit codes on the repo's own fixture GOOD (the cs rules pass it): 0 PASS, 1 FAIL, 2 UNKNOWN."""

    def assert_first_line(self, out, verdict):
        first = out.split("\n", 1)[0]
        self.assertTrue(first.startswith("check_all_jobs_passed: %s: " % verdict), "first line is %r, want %s" % (first, verdict))

    def test_a_valid_workflow_exits_0_with_a_pass_line(self):
        code, out = child_check(GOOD, cli=CHECK_CLI)
        self.assertEqual(code, 0, out)
        self.assert_first_line(out, "PASS")

    def test_a_workflow_with_a_missing_rollup_job_exits_1_with_a_fail_line(self):
        code, out = child_check(GOOD.replace("  all-jobs-passed:\n", "  all-jobs-gone:\n", 1), cli=CHECK_CLI)
        self.assertEqual(code, 1, out)
        self.assert_first_line(out, "FAIL")

    def test_an_unreadable_path_exits_2_with_an_unknown_line(self):
        done = subprocess.run([sys.executable, CHECK_CLI, "--workflow", os.path.join(RUN_FOLDER, "no-such-workflow.yml")],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assert_first_line(done.stdout, "UNKNOWN")

    def test_a_workflow_with_no_jobs_mapping_exits_2_and_the_unknown_line_names_it(self):
        """A workflow whose jobs: line the reader cannot judge is UNKNOWN, with its cause named. A renamed or bare jobs: key holds
        no jobs: mapping (the green controls). Text after jobs:, a comment or a flow mapping, is a cause of its own."""
        cases = [(GOOD.replace("jobs:\n", "job-list:\n", 1), "has no jobs: mapping", "a renamed jobs: key"),
                 ("name: checks\non: pull_request\njobs:\n", "has no jobs: mapping", "a bare jobs: line with no job"),
                 (GOOD.replace("jobs:\n", "jobs: # c\n", 1), "writes text after jobs:", "a comment after jobs:"),
                 (GOOD.replace("jobs:\n", "jobs: {}\n", 1), "writes text after jobs:", "a flow mapping after jobs:")]
        for text, phrase, cause in cases:
            with self.subTest(cause=cause):
                code, out = child_check(text, cli=CHECK_CLI)
                self.assertEqual(code, 2, out)
                self.assert_first_line(out, "UNKNOWN")
                self.assertIn(phrase, out.split("\n", 1)[0], "%s: the UNKNOWN line does not name %r" % (cause, phrase))


if __name__ == "__main__":
    unittest.main()
