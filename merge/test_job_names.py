"""The merge tool finds a job by its name, not its id, once checks.yml names the job.

A job's check row and job row carry the job's name: its `name:` in .github/workflows/checks.yml, else its id. The merge tool keeps job
ids (`checks`, `checks-2`) in the stamp and in the ready rows, so its readers map each id to its name from the checkout's workflow file.
Each case here is one reader over a checkout whose checks.yml names its jobs as "<OS>: <what it tests> (<i> of <n>)".
"""
import os
import sys
import types
import unittest
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))  # append: no lint module shadows one this suite imports
import merge  # noqa: E402
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

RUN_FOLDER = _test_temp.run_folder()  # one run folder per test run; the exit hook removes it
SHA = "a" * 40
RUN_ID = 77
LINK = "https://example.test/job/1"

# The shape a reader sees: a two-shard lint family. The names are quoted, since ": " is not plain YAML text.
CHECKS_YML = """name: checks
on:
  pull_request:
jobs:
  checks:
    name: "Linux: lint checks (1 of 2)"
    runs-on: ubuntu-latest
    steps:
      - name: Code check
        run: echo lint
  checks-2:
    name: "Linux: lint checks (2 of 2)"
    runs-on: ubuntu-latest
    steps:
      - name: Rule audit fixture suite
        run: echo audit
"""


def checkout(text):
    """A checkout folder whose .github/workflows/checks.yml holds `text`. Returns its path."""
    root = os.path.join(RUN_FOLDER, "checkout-%s" % uuid.uuid4().hex)
    os.makedirs(os.path.join(root, ".github", "workflows"))
    with open(os.path.join(root, ".github", "workflows", "checks.yml"), "w", encoding="utf-8") as handle:
        handle.write(text)
    return root


class Reads(merge.Host):
    """The two reads draft_ready_rows makes, answered from memory: the runs of a head, and the jobs of one run."""

    def __init__(self, runs, jobs):
        self._runs, self._jobs = runs, jobs

    def runs(self, sha):
        return self._runs

    def pages(self, rel, key=None, fields=None, bulk=False, memo=True):
        return self._jobs


class InWorkflowCheckout(unittest.TestCase):
    """Each case runs from a checkout whose checks.yml names its jobs, since the readers find that file from the working folder."""

    def setUp(self):
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(checkout(CHECKS_YML))


class LintRowByItsName(InWorkflowCheckout):
    """ran_job reads the lint job's pass row by the job's id, `checks`, whose check row carries the job's name."""

    def test_the_lint_job_is_found_by_its_name_on_the_head(self):
        host = types.SimpleNamespace(head_rows={SHA: {"Linux: lint checks (1 of 2)": [("pass", LINK)], "Linux: lint checks (2 of 2)": [("fail", LINK)]}})
        self.assertTrue(merge.ran_job(host, SHA, merge.LINT_JOB),
                        "the lint job is named 'Linux: lint checks (1 of 2)' in checks.yml, so its pass row must count for id %s" % merge.LINT_JOB)
        self.assertFalse(merge.ran_job(host, SHA, "checks-9"), "no job of checks.yml is named for id checks-9, so no row can prove it ran")


class DraftRowsByTheirNames(InWorkflowCheckout):
    """draft_ready_rows reads each ready row of the draft run by its job's id and its step's name. Two shards of one family are two jobs."""

    def test_each_ready_row_of_each_shard_is_read_from_the_job_with_its_name(self):
        groups = merge.ready_job_groups(["Code check", "checks-2:Rule audit fixture suite"])
        runs = [{"name": merge.Host.READY_FLOW, "event": "pull_request", "databaseId": RUN_ID, "status": "completed", "url": LINK}]
        jobs = [
            {"id": 1, "name": "Linux: lint checks (1 of 2)", "conclusion": "success", "html_url": LINK + "/1",
             "steps": [{"name": "Code check", "conclusion": "success"}]},
            {"id": 2, "name": "Linux: lint checks (2 of 2)", "conclusion": "success", "html_url": LINK + "/2",
             "steps": [{"name": "Rule audit fixture suite", "conclusion": "success"}]},
        ]
        got = Reads(runs, jobs).draft_ready_rows(SHA, groups)
        want = {"Code check": ("pass", LINK + "/1"), "checks-2:Rule audit fixture suite": ("pass", LINK + "/2")}
        self.assertEqual(got, want, "each ready row names a job by its id, and each job is named in checks.yml: the rows must be read from them")


class LintRowCarryingItsId(InWorkflowCheckout):
    """ran_job falls back to the job's id when the head's check row carries the id, not the name: a head pushed before checks.yml named its jobs."""

    def test_a_pass_row_named_by_the_job_id_counts_when_checks_yml_names_the_job(self):
        host = types.SimpleNamespace(head_rows={SHA: {merge.LINT_JOB: [("pass", LINK)]}})
        self.assertTrue(merge.ran_job(host, SHA, merge.LINT_JOB),
                        "the head's row is named %r, the job's id, and checks.yml names the job 'Linux: lint checks (1 of 2)': the id must be tried when the name finds no row" % merge.LINT_JOB)


class DraftRowsCarryingTheirIds(InWorkflowCheckout):
    """draft_ready_rows reads a ready row from the job row that carries the job's id, not its name, when checks.yml names the job."""

    def test_each_ready_row_is_read_from_the_job_row_named_by_its_id(self):
        groups = merge.ready_job_groups(["Code check", "checks-2:Rule audit fixture suite"])
        runs = [{"name": merge.Host.READY_FLOW, "event": "pull_request", "databaseId": RUN_ID, "status": "completed", "url": LINK}]
        jobs = [
            {"id": 1, "name": "checks", "conclusion": "success", "html_url": LINK + "/1",
             "steps": [{"name": "Code check", "conclusion": "success"}]},
            {"id": 2, "name": "checks-2", "conclusion": "success", "html_url": LINK + "/2",
             "steps": [{"name": "Rule audit fixture suite", "conclusion": "success"}]},
        ]
        got = Reads(runs, jobs).draft_ready_rows(SHA, groups)
        want = {"Code check": ("pass", LINK + "/1"), "checks-2:Rule audit fixture suite": ("pass", LINK + "/2")}
        self.assertEqual(got, want, "each job row carries its id as its name, so each ready row must be read from the row named by its id: the name finds no row")


if __name__ == "__main__":
    unittest.main()
