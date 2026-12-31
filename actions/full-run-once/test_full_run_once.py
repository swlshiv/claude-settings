#!/usr/bin/env python3
"""Cases for actions/full-run-once, over a real git repo and a stand-in for the API reads.

    python3 actions/full-run-once/test_full_run_once.py
"""
import importlib.util
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out
import _test_temp  # noqa: E402  the test temp-file standard

SPEC = importlib.util.spec_from_file_location("full_run_once", os.path.join(HERE, "full-run-once.py"))
ONCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ONCE)

CLAUSE = "needs.scope.outputs.pr_full != 'false'"
WORKFLOW = """name: checks
on: [pull_request, workflow_dispatch]
jobs:
  scope:
    runs-on: ubuntu-latest
    steps:
      - run: echo scope
  heavy:
    needs: [scope]
    if: ${{ !cancelled() && %s }}
    runs-on: ubuntu-latest
    steps:
      - run: echo heavy
  lint:
    needs: [scope]
    runs-on: ubuntu-latest
    steps:
      - run: echo lint
  all-jobs-passed:
    needs: [scope, heavy, lint]
    if: ${{ always() }}
    runs-on: ubuntu-latest
    steps:
      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable
        with:
          needs: ${{ toJSON(needs) }}
          scope-skips: '{"heavy":["pr_full"]}'
""" % CLAUSE


def job(name, conclusion="success", step="success"):
    return {"name": name, "status": "completed", "conclusion": conclusion,
            "steps": [{"name": "Set up job", "conclusion": "success"}, {"name": "Run", "conclusion": step}]}


class FullRunOnce(unittest.TestCase):
    def setUp(self):
        self.repo = os.path.join(_test_temp.run_folder(), self.id().rsplit(".", 1)[-1])
        os.makedirs(os.path.join(self.repo, ".github", "workflows"))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")
        self.write(".github/workflows/checks.yml", WORKFLOW)
        self.base = self.commit("base.txt", "base")
        self.git("checkout", "-q", "-b", "lane")
        self.head = self.commit("lane.txt", "lane")
        self.git("checkout", "-q", "main")
        self.main = self.commit("main.txt", "main")
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.runs, self.jobs, self.broken = [], {}, False

    def git(self, *args):
        return subprocess.run(["git", "-C", self.repo, *args], check=True, capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        with open(os.path.join(self.repo, path), "w", encoding="utf-8") as handle:
            handle.write(text)

    def commit(self, path, text):
        self.write(path, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", text)
        return self.git("rev-parse", "HEAD")

    def tree(self, commit):
        return self.git("rev-parse", commit + "^{tree}")

    def throwaway(self, parent, tree):
        return self.git("commit-tree", tree, "-p", parent, "-m", "throwaway")

    def joined(self, parent, main):
        return self.throwaway(parent, self.git("merge-tree", "--write-tree", parent, main))

    def ran(self, commit, jobs=None):
        """One completed run by hand, newer than the ones before it."""
        n = len(self.runs) + 1
        self.runs.insert(0, {"id": n, "html_url": "https://example.invalid/%d" % n, "head_commit": {"tree_id": self.tree(commit)}})
        self.jobs[n] = jobs or [job("scope"), job("heavy"), job("lint"), job("all-jobs-passed")]

    def read(self, path, query, env):
        if self.broken:
            raise ONCE.PUSH_SKIP.Unknown("the read of %s failed" % path)
        if path.endswith("/jobs"):
            return {"jobs": self.jobs[int(path.split("/")[2])]}
        self.assertEqual("actions/workflows/checks.yml/runs", path)
        self.assertEqual(("workflow_dispatch", "completed"), (query["event"], query["status"]))
        return {"workflow_runs": self.runs}

    def decide(self, commit, **over):
        env = {"EVENT": "workflow_dispatch", "HEAD_SHA": commit, "REF_NAME": "lane", "DEFAULT_BRANCH": "main",
               "GITHUB_WORKSPACE": self.repo, "REPO": "o/r", "GH_TOKEN": "t", "AGAIN": "false"}
        env.update(over)
        return ONCE.decide(env, self.read)

    def test_green_run_on_the_commit_skips(self):
        self.ran(self.head)
        skip, why = self.decide(self.head)
        self.assertTrue(skip, why)
        self.assertIn("https://example.invalid/1", why)

    def test_same_files_in_another_commit_skip(self):
        self.ran(self.head)
        self.assertTrue(self.decide(self.throwaway(self.head, self.tree(self.head)))[0])

    def test_join_of_a_proven_head_with_main_skips(self):
        self.ran(self.head)
        self.assertTrue(self.decide(self.joined(self.head, self.main))[0])

    def test_join_with_a_change_of_its_own_runs(self):
        self.ran(self.head)
        self.git("checkout", "-q", "lane")
        changed = self.commit("extra.txt", "extra")
        self.assertFalse(self.decide(self.throwaway(self.head, self.tree(changed)))[0])

    def test_join_of_an_unproven_head_runs(self):
        self.assertFalse(self.decide(self.joined(self.head, self.main))[0])

    def test_a_commit_of_main_is_never_a_join_of_the_main_before_it(self):
        self.ran(self.base)
        self.assertFalse(self.decide(self.main)[0])

    def test_the_default_branch_always_runs(self):
        self.ran(self.head)
        self.assertFalse(self.decide(self.head, REF_NAME="main")[0])

    def test_unknown_default_branch_runs(self):
        self.ran(self.head)
        self.assertFalse(self.decide(self.head, DEFAULT_BRANCH="")[0])

    def test_again_runs(self):
        self.ran(self.head)
        self.assertFalse(self.decide(self.head, AGAIN="true")[0])

    def test_another_event_runs(self):
        self.ran(self.head)
        self.assertFalse(self.decide(self.head, EVENT="merge_group")[0])

    def test_a_run_that_skipped_the_heavy_job_proves_nothing(self):
        self.ran(self.head, [job("scope"), job("heavy", "skipped")])
        self.assertFalse(self.decide(self.head)[0])

    def test_a_job_with_nothing_to_do_on_a_run_by_hand_is_no_gap(self):
        self.ran(self.head, [job("scope"), job("heavy", step="skipped")])
        self.assertTrue(self.decide(self.head)[0])

    def test_every_shard_of_a_matrix_job_must_pass(self):
        self.ran(self.head, [job("heavy (1)"), job("heavy (2)")])
        self.assertTrue(self.decide(self.head)[0])
        self.jobs[1] = [job("heavy (1)"), job("heavy (2)", "failure")]
        self.assertFalse(self.decide(self.head)[0])

    def test_a_newer_red_run_on_the_same_files_runs(self):
        self.ran(self.head)
        self.ran(self.head, [job("scope"), job("heavy", "failure")])
        self.assertFalse(self.decide(self.head)[0])

    def test_a_red_run_on_the_join_runs_though_its_parent_is_green(self):
        self.ran(self.head)
        join = self.joined(self.head, self.main)
        self.ran(join, [job("scope"), job("heavy", "failure")])
        self.assertFalse(self.decide(join)[0])

    def test_a_newer_run_that_skipped_the_heavy_job_hides_no_proof(self):
        self.ran(self.head)
        self.ran(self.head, [job("scope"), job("heavy", "skipped")])
        self.assertTrue(self.decide(self.head)[0])

    def test_a_failed_read_runs(self):
        self.ran(self.head)
        self.broken = True
        skip, why = self.decide(self.head)
        self.assertFalse(skip)
        self.assertIn("not known", why)


if __name__ == "__main__":
    unittest.main()
