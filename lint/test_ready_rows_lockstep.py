#!/usr/bin/env python3
"""The ready rows and the draft run stay in lockstep (decision machine-load-brake; decision lanes-run-no-full-ci-job).

The local ready run and the draft run on GitHub must run the same rows, so either can stand in for the other. Each row of
merge.readyChecks (.github/stamp.json) is covered when one of these holds:

  - the draft run covers it: a step of its name sits in a job that runs on a draft pull request, and the row is not in
    merge.DRAFT_READY_NOT_READ (the rows the draft run never stands for);
  - an edit-triggered workflow runs it: a workflow whose pull_request types include `edited` holds a step of its name, so a
    body edit runs the row with no push;
  - it is a named exception: merge.DRAFT_READY_NOT_READ names it with a reason that cites an existing decision (the word
    decision, then the slug in backticks), so the row runs on the Mac and the reason is on a record.

A job skips on a draft when its `if:` names `pr_full` (the fast-PR form, ci-scope.sh DRAFT) or the draft or PR event.
The workflow files are read as text, as merge.ready_list_at_head reads them: the repo has no YAML parser.

    python3 lint/test_ready_rows_lockstep.py

Standard library only.
"""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "merge"))
from workflow_steps import job_block  # noqa: E402  the one home of the step parser
import merge  # noqa: E402  the one home of merge.readyChecks' split (READY_JOB_PREFIX) and of DRAFT_READY_NOT_READ

WORKFLOWS = os.path.join(ROOT, ".github", "workflows")
READY_CONFIG = os.path.join(ROOT, ".github", "stamp.json")
DECISIONS = os.path.join(ROOT, "docs", "decisions")
CHECKS_YML = "checks.yml"
JOB_LINE = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")       # a job key sits two spaces in, under `jobs:` (and the `on:` events, which hold no steps)
IF_LINE = re.compile(r"^    if:\s*(.*?)\s*$")               # a job's own `if:`, four spaces in; a step's `if:` is six
STEP_LINE = re.compile(r"^      - name:\s*(.*?)\s*$")       # a step's name, six spaces in; a commented line does not match
TYPES_LINE = re.compile(r"^    types:[^\n]*\bedited\b", re.M)
DRAFT_SKIP_TOKENS = ("pr_full", "pull_request.draft", "event_name != 'pull_request'")  # a job whose `if:` names one of these skips a draft
EDIT_SKIP_TOKENS = tuple(t for t in DRAFT_SKIP_TOKENS if t != "pr_full")  # pr_full is checks.yml's scope output: an edited run never reads it
ACTION_NOT_EDITED = re.compile(r"action\s*!=\s*'edited'")  # an `if:` that leaves the edited action out
CITE = re.compile(r"decision `([a-z0-9-]+)`")               # the decision a reasoned exception cites: its slug, backticked
REAL_RECORDS_IF = "    if: ${{ github.event.action != 'edited' || github.event.changes.body != null || github.event.changes.base != null }}"  # pr-body-records.yml's records job


def clean(name):
    """A step name as the workflow writes it: a trailing comment and surrounding quotes go."""
    name = re.sub(r"\s+#.*$", "", name).strip()
    return name[1:-1] if len(name) >= 2 and name[0] == name[-1] and name[0] in "'\"" else name


def parse_jobs(text):
    """{job: {"if": the job's `if:` text or None, "steps": the step names of the job}} read from one workflow file's text."""
    jobs, job, in_steps = {}, None, False
    for line in text.splitlines():
        m = JOB_LINE.match(line)
        if m:
            job, in_steps = jobs.setdefault(m.group(1), {"if": None, "steps": set()}), False
            continue
        if job is None:
            continue
        if line.startswith("    steps:"):
            in_steps = True
        m = IF_LINE.match(line)
        if m and not in_steps:
            job["if"] = m.group(1)
        m = STEP_LINE.match(line)
        if m:
            job["steps"].add(clean(m.group(1)))
    return jobs


def split_row(row):
    """(job, bare step name) of a readyChecks row: `<job>:<step>` names its job, any other row is a step of job `checks`."""
    m = merge.READY_JOB_PREFIX.match(row)
    return (m.group(1), m.group(2)) if m else ("checks", row)


def runs_on_draft(job):
    return job is not None and not any(token in (job["if"] or "") for token in DRAFT_SKIP_TOKENS)


def draft_covers(workflows, job_name, bare, not_read):
    """True when a job named `job_name` that runs on a draft holds a step `bare`, and the row is not one the draft run never stands for."""
    if bare in not_read:
        return False
    for text in workflows.values():
        job = parse_jobs(text).get(job_name)
        if runs_on_draft(job) and bare in job["steps"]:
            return True
    return False


def skips_edit(job):
    """True when the job's own `if:` keeps an `edited` run from running the job. An edit run is no draft run, so what counts is whether
    the `if:` lets the edited action through: a draft or event skip keeps it out, and so does an action test with no alternative."""
    text = job["if"] or ""
    return any(token in text for token in EDIT_SKIP_TOKENS) or (bool(ACTION_NOT_EDITED.search(text)) and "||" not in text)


def edit_covers(workflows, bare):
    """True when a workflow whose pull_request types include `edited` holds a step `bare` in a job whose own `if:` lets the edit through (a body edit runs it)."""
    return any(TYPES_LINE.search(text) and any(bare in job["steps"] and not skips_edit(job) for job in parse_jobs(text).values())
               for text in workflows.values())


def reasoned(not_read, bare):
    """True when the exception list names `bare` with a reason and a cite of a decision that exists. A list of bare names carries no reason."""
    value = not_read.get(bare) if isinstance(not_read, dict) else None
    if not isinstance(value, str):
        return False
    cite = CITE.search(value)
    reason = CITE.sub("", value).strip(" .;,:")
    return bool(cite and reason and os.path.exists(os.path.join(DECISIONS, cite.group(1) + ".md")))


def uncovered(rows, workflows, not_read):
    """-> [(row, why)] of the readyChecks rows that neither the draft run, nor an edit-triggered run, nor a reasoned exception covers."""
    out = []
    for row in rows:
        job_name, bare = split_row(row)
        if draft_covers(workflows, job_name, bare, not_read) or edit_covers(workflows, bare) or reasoned(not_read, bare):
            continue
        if bare in not_read:
            why = "the draft run never stands for it, and it has no reasoned exception and no edit-triggered run"
        else:
            why = "no job named %r runs on a draft and holds it, and it has no reasoned exception" % job_name
        out.append((row, why))
    return out


def real_inputs():
    """The repo's readyChecks rows, its workflow files as text, and merge.DRAFT_READY_NOT_READ."""
    with open(READY_CONFIG, encoding="utf-8") as f:
        rows = json.load(f)["merge"]["readyChecks"]
    workflows = {}
    for name in sorted(os.listdir(WORKFLOWS)):
        if name.endswith((".yml", ".yaml")):
            with open(os.path.join(WORKFLOWS, name), encoding="utf-8") as f:
                workflows[name] = f.read()
    return rows, workflows, merge.DRAFT_READY_NOT_READ


def describe(found):
    return "; ".join("%r (%s)" % (row, why) for row, why in found)


STE_ROW = "checks-9:STE lint"


class ReadyRowsLockstep(unittest.TestCase):
    def test_every_ready_row_is_run_by_the_draft_run_or_is_a_named_exception(self):
        rows, workflows, not_read = real_inputs()
        found = uncovered(rows, workflows, not_read)
        self.assertEqual(found, [], "%d ready row(s) run on the Mac only, so the draft run on GitHub cannot stand in for them: %s" % (len(found), describe(found)))

    def test_each_named_exception_carries_a_reason_and_a_cite_of_an_existing_decision(self):
        _, _, not_read = real_inputs()
        bad = [bare for bare in not_read if not reasoned(not_read, bare)]
        self.assertEqual(bad, [], "merge.DRAFT_READY_NOT_READ names rows with no reason and a cite (`decision <slug>` of an existing record): %r" % (bad,))

    # The mutation cases: the coverage rule goes red on a step removed from its lint job, or moved to a heavy job.
    def checks_fixture(self, mutate=None):
        with open(os.path.join(WORKFLOWS, CHECKS_YML), encoding="utf-8") as f:
            text = f.read()
        return {CHECKS_YML: mutate(text) if mutate else text}

    def hold_ste(self, text):
        self.assertIn("      - name: STE lint\n", job_block(text, "checks-9") or "", "scope: checks-9 does not hold the step of the row")

    def test_a_row_whose_step_is_removed_from_its_lint_job_is_uncovered(self):
        def drop_ste(text):
            self.hold_ste(text)
            step = "      - name: STE lint\n"
            return text.replace(step, "      - name: STE lint moved away\n", 1)
        found = uncovered([STE_ROW], self.checks_fixture(drop_ste), ())
        self.assertEqual([row for row, _ in found], [STE_ROW], "a removed step still covered its row: %s" % describe(found))

    def test_a_row_whose_step_moves_to_a_heavy_job_is_uncovered(self):
        def heavy(text):  # the step leaves job checks-9 and joins checks-rest, which skips a draft
            self.hold_ste(text)
            text = text.replace("      - name: STE lint\n", "      - name: STE lint moved away\n", 1)
            anchor = text.index("\n  checks-rest:\n")
            at = text.index("    steps:\n", anchor) + len("    steps:\n")
            return text[:at] + "      - name: STE lint\n        run: \"true\"\n" + text[at:]
        found = uncovered([STE_ROW], self.checks_fixture(heavy), ())
        self.assertEqual([row for row, _ in found], [STE_ROW], "a step moved to a job that skips a draft still covered its row: %s" % describe(found))

    def test_a_step_in_a_job_that_skips_a_draft_covers_nothing(self):  # control: a row whose step sits in checks-rest, which skips a draft
        row = "checks-rest:Record stamp engine fixture suite"
        jobs = parse_jobs(self.checks_fixture()[CHECKS_YML])
        self.assertIn("Record stamp engine fixture suite", jobs["checks-rest"]["steps"], "scope: checks-rest does not hold the step of the row")
        self.assertIn("pr_full", jobs["checks-rest"]["if"] or "", "scope: checks-rest does not skip a draft, so the control proves nothing")
        found = uncovered([row], self.checks_fixture(), ())
        self.assertEqual([r for r, _ in found], [row], "a step in a job that skips a draft covered its row: %s" % describe(found))

    def test_a_step_in_a_comment_covers_nothing(self):  # the scanner control: a commented-out step is no step
        def comment(text):
            self.hold_ste(text)
            return text.replace("      - name: STE lint\n", "      # - name: STE lint\n", 1)
        found = uncovered([STE_ROW], self.checks_fixture(comment), ())
        self.assertEqual([row for row, _ in found], [STE_ROW], "a commented-out step covered its row: %s" % describe(found))

    def records_workflows(self, if_line=None):
        """pr-body-records.yml as text, with its records job's `if:` replaced by `if_line` when given. The real line must be there (scope)."""
        with open(os.path.join(WORKFLOWS, "pr-body-records.yml"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn(REAL_RECORDS_IF, text, "scope: pr-body-records.yml no longer holds the `if:` line these cases read")
        return {"pr-body-records.yml": text.replace(REAL_RECORDS_IF, if_line, 1) if if_line else text}

    def test_an_edit_triggered_workflow_step_covers_its_row(self):  # control: the real records job's own `if:` lets a body edit through, so the body-edit route covers its row
        found = uncovered(["Rules and records move together"], self.records_workflows(), ())
        self.assertEqual(found, [], "a body-edit workflow step did not cover its row: %s" % describe(found))

    def test_an_edit_triggered_step_in_a_job_that_skips_a_draft_covers_nothing(self):  # red on the old rule: edit_covers ignored the job's `if:`
        found = uncovered(["Rules and records move together"], self.records_workflows("    if: ${{ github.event.pull_request.draft == false }}"), ())
        self.assertEqual([row for row, _ in found], ["Rules and records move together"], "an edit-triggered job that skips a draft still covered its row: %s" % describe(found))

    def test_an_edit_triggered_step_whose_if_leaves_the_edited_action_out_covers_nothing(self):  # red on the old rule: the `if:` excludes the edited action with no alternative
        found = uncovered(["Rules and records move together"], self.records_workflows("    if: ${{ github.event.action != 'edited' }}"), ())
        self.assertEqual([row for row, _ in found], ["Rules and records move together"], "an edit-triggered job whose `if:` leaves the edited action out still covered its row: %s" % describe(found))


if __name__ == "__main__":
    unittest.main()
