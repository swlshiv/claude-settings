#!/usr/bin/env python3
"""CLI tests for the reader of a pull request's newest earlier green head (.github/scripts/green-head.sh).

The reader prints one line: the head sha of the newest earlier run of the pull request, when that run concluded success and
the jobs it must pass did too. Every other case prints one empty line and exits 0.

The reader has two configurations (CONFIGS). `checks`, the default with no env, reads the `checks` workflow and its `scope`
and `all-jobs-passed` jobs. `draft` takes the env a draft run passes (WORKFLOW=lane-touched-tests.yml, REQUIRED_JOBS=touched,
HEAD_REF=the pull request's branch): it reads the draft workflow's `touched` job, and its runs are filtered by that branch.
The negative cases run under both configurations.

Each case serves canned REST JSON through a stub `gh` on PATH, so no case reaches GitHub. Inputs (env): REPO, PR, HEAD_SHA,
GH_TOKEN. CI_GREEN_HEAD overrides the script path. The stub answers `gh api` by its arguments: a path with
`/actions/runs/<id>/jobs` gets that run's job list, and any other `gh api` call gets the run list. It honours `--jq FILTER`
through jq, so the reader may parse the JSON either way. It logs each call's arguments, so a case can check the URL the reader
asks for: read(calls=[]) fills the list with the log's lines.

Each negative case first checks that the configuration's green fixture prints its sha, so an empty line means the case's own cause.

Run with:  python3 lint/test_green_head.py -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  rm_tree removes the run folder

SCRIPT = os.environ.get("CI_GREEN_HEAD") or os.path.join(HERE, "..", ".github", "scripts", "green-head.sh")
BASH = shutil.which("bash")
REPO = "swlshiv/claude-settings"
PR = "7"
HEAD_SHA = "aa" * 20
GREEN_SHA = "bb" * 20
MIDDLE_SHA = "cc" * 20
FOREIGN_SHA = "dd" * 20
HEAD_REF = "claude/doc-only-draft-run-d7dc3f"
# The env the reader takes from its caller. read() strips each of these from the inherited env, then sets what a case passes.
ENV_KEYS = ("WORKFLOW", "REQUIRED_JOBS", "HEAD_REF", "BEFORE_RUN")
# Each configuration: the workflow file its runs read, the jobs it requires (the first is its skip case, the last its fail case),
# the env its reads take, and the branch its runs read filter by (None: no branch filter).
CONFIGS = {
    "checks": {"workflow": "checks.yml", "required": ("scope", "all-jobs-passed"), "env": {}, "branch": None},
    "draft": {"workflow": "lane-touched-tests.yml", "required": ("touched",),
              "env": {"WORKFLOW": "lane-touched-tests.yml", "REQUIRED_JOBS": "touched", "HEAD_REF": HEAD_REF},
              "branch": HEAD_REF},
}
# This module's run folder (test-temp-standard). read() makes its case folders under it; the module teardown removes it.
RUN_DIR = None

STUB = r"""#!/bin/sh
# Stub gh for lint/test_green_head.py. Answers `gh api` from the canned files in $GH_STUB_DIR. Never reaches GitHub.
d="$GH_STUB_DIR"
printf '%s\n' "$*" >> "$d/calls.log"
if [ -e "$d/fail" ]; then echo "gh: HTTP 500 (stub)" >&2; exit 1; fi
filter=""
prev=""
for a in "$@"; do
  if [ "$prev" = "--jq" ]; then filter="$a"; fi
  prev="$a"
done
id=$(printf '%s\n' "$*" | sed -n 's#.*/actions/runs/\([0-9][0-9]*\)/jobs.*#\1#p')
if [ -n "$id" ]; then src="$d/jobs-$id.json"; else src="$d/runs.json"; fi
if [ -n "$filter" ]; then exec jq -r "$filter" < "$src"; fi
exec cat "$src"
"""


def setUpModule():
    global RUN_DIR
    RUN_DIR = _test_temp.run_folder()


def tearDownModule():
    tracked_tree.rm_tree(RUN_DIR)


def checks_run(run_id, head_sha, conclusion="success", status="completed", created="2026-11-14T15:00:00Z", prs=None):
    """One workflow run, as the runs endpoint lists it. `prs` lists its pull requests; the default is the asked PR."""
    return {"id": run_id, "name": "checks", "event": "pull_request", "head_sha": head_sha,
            "head_branch": "ci-scope-records-only-push", "pull_requests": [{"number": int(PR)}] if prs is None else prs,
            "status": status, "conclusion": conclusion, "created_at": created}


def job_list(config, job=None, conclusion="success"):
    """The job list of one run of `config`: each job it requires, concluded success, except `job`, which concluded `conclusion`."""
    return {"jobs": [{"name": name, "status": "completed", "conclusion": conclusion if name == job else "success"}
                     for name in CONFIGS[config]["required"]]}


def green_fixture(config="checks"):
    """The newest run is this head's own and still running. The run before it is green. Only the earlier green run counts."""
    return {"runs": [checks_run(3, HEAD_SHA, None, "in_progress", "2026-11-14T15:10:00Z"),
                     checks_run(2, GREEN_SHA, created="2026-11-14T15:00:00Z")],
            "job_lists": {2: job_list(config)}}


def read(config="checks", runs=None, job_lists=None, fail=False, raw=None, calls=None, before=None):
    """Run the reader under `config` with the stub gh first on PATH. `calls`, a list, is filled with the stub's call log.
    `before`, when given, is BEFORE_RUN (a run id). -> the CompletedProcess."""
    case = tempfile.mkdtemp(dir=RUN_DIR)
    bin_dir = os.path.join(case, "bin")
    os.makedirs(bin_dir)
    stub = os.path.join(bin_dir, "gh")
    with open(stub, "w", encoding="utf-8", newline="\n") as f:
        f.write(STUB)
    os.chmod(stub, 0o755)
    with open(os.path.join(case, "runs.json"), "w", encoding="utf-8") as f:
        f.write(raw if raw is not None else json.dumps({"workflow_runs": runs or []}))
    for run_id, body in (job_lists or {}).items():
        with open(os.path.join(case, f"jobs-{run_id}.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(body))
    if fail:
        open(os.path.join(case, "fail"), "w").close()
    env = {k: v for k, v in os.environ.items() if k not in ENV_KEYS}
    env.update(PATH=os.pathsep.join([bin_dir, os.environ.get("PATH", "")]), GH_STUB_DIR=case,
               REPO=REPO, PR=PR, HEAD_SHA=HEAD_SHA, GH_TOKEN="stub-token")
    env.update(CONFIGS[config]["env"])
    if before is not None:
        env["BEFORE_RUN"] = before
    proc = subprocess.run([BASH, os.path.abspath(SCRIPT)], cwd=case, env=env, capture_output=True, text=True,
                          timeout=120)
    if calls is not None and os.path.exists(os.path.join(case, "calls.log")):
        with open(os.path.join(case, "calls.log"), encoding="utf-8") as f:
            calls.extend(f.read().splitlines())
    return proc


def api_paths(calls):
    """-> the path of each `gh api` call in a call log, in order. The path is the argument that starts with `repos/`."""
    return [t for c in calls for t in c.split() if t.startswith("repos/")]


@unittest.skipUnless(BASH, "bash not on PATH")
class GreenHead(unittest.TestCase):
    def assert_prints(self, r, want, why):
        self.assertEqual(r.stdout.splitlines(), want, f"{why}: stdout {r.stdout!r}, exit {r.returncode}")
        self.assertEqual(r.returncode, 0, f"{why}: exit {r.returncode}, stderr {r.stderr!r}")

    def assert_green_control(self, config):
        """The same green fixture, unchanged, must print its sha. Otherwise an empty line in a negative case means nothing."""
        self.assert_prints(read(config=config, **green_fixture(config)), [GREEN_SHA],
                           f"control ({config}): the green fixture does not print its sha")

    def test_green_run_prints_its_sha(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_prints(read(config=config, **green_fixture(config)), [GREEN_SHA],
                                   f"{config}: the newest earlier run is green, and the jobs it must pass passed")

    def test_red_run_prints_empty_line(self):
        for config in CONFIGS:
            for conclusion in ("failure", "cancelled"):
                with self.subTest(config=config, conclusion=conclusion):
                    self.assert_green_control(config)
                    fx = green_fixture(config)
                    fx["runs"][1]["conclusion"] = conclusion
                    self.assert_prints(read(config=config, **fx), [""],
                                       f"{config}: the newest earlier run concluded {conclusion}")

    def test_draft_run_with_scope_skipped_prints_empty_line(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                skipped = CONFIGS[config]["required"][0]
                fx = green_fixture(config)
                fx["job_lists"] = {2: job_list(config, job=skipped, conclusion="skipped")}
                self.assert_prints(read(config=config, **fx), [""],
                                   f"{config}: the earlier run's {skipped} job was skipped, so it ran nothing")

    def test_newest_run_in_progress_decides_over_an_older_green_run(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                fx = green_fixture(config)
                fx["runs"].insert(1, checks_run(4, MIDDLE_SHA, None, "in_progress", "2026-11-14T15:05:00Z"))
                fx["job_lists"][4] = job_list(config)
                self.assert_prints(read(config=config, **fx), [""],
                                   f"{config}: the newest earlier run is still in progress, so the older green run is not it")

    def test_gh_failure_prints_empty_line(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                self.assert_prints(read(config=config, **green_fixture(config), fail=True), [""], f"{config}: gh exits nonzero")

    def test_malformed_json_prints_empty_line(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                self.assert_prints(read(config=config, raw="{not json"), [""], f"{config}: the runs list is not JSON")

    def test_no_earlier_run_prints_empty_line(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                fx = green_fixture(config)
                fx["runs"] = fx["runs"][:1]
                fx["job_lists"] = {}
                self.assert_prints(read(config=config, **fx), [""], f"{config}: the only run is this head's own")

    def test_all_jobs_passed_not_success_prints_empty_line(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                failed = CONFIGS[config]["required"][-1]
                fx = green_fixture(config)
                fx["job_lists"] = {2: job_list(config, job=failed, conclusion="failure")}
                self.assert_prints(read(config=config, **fx), [""], f"{config}: the earlier run's {failed} job failed")

    def test_other_prs_run_is_not_read(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                # A newer green run of pull request 8 would print FOREIGN_SHA if the reader did not filter by pull request.
                fx = {"runs": [checks_run(3, HEAD_SHA, None, "in_progress", "2026-11-14T15:10:00Z"),
                               checks_run(4, FOREIGN_SHA, prs=[{"number": int(PR) + 1}], created="2026-11-14T15:05:00Z"),
                               checks_run(2, GREEN_SHA, "failure", created="2026-11-14T15:00:00Z")],
                      "job_lists": {4: job_list(config)}}
                self.assert_prints(read(config=config, **fx), [""],
                                   f"{config}: the newest earlier run of this pull request concluded failure; a newer green run "
                                   "of another pull request is not read")

    def test_run_with_no_pull_requests_is_not_read(self):
        for config in CONFIGS:
            with self.subTest(config=config):
                self.assert_green_control(config)
                # A fork pull request's run lists no pull requests, so it belongs to no pull request the reader can ask for.
                fx = {"runs": [checks_run(3, HEAD_SHA, None, "in_progress", "2026-11-14T15:10:00Z"),
                               checks_run(2, GREEN_SHA, prs=[], created="2026-11-14T15:00:00Z")],
                      "job_lists": {2: job_list(config)}}
                self.assert_prints(read(config=config, **fx), [""],
                                   f"{config}: the only earlier green run lists no pull requests, so it is not this pull "
                                   "request's run")

    # BEFORE_RUN mode (ci-scope.sh's draft_proven, checks.yml only): the run read is the newest earlier run of HEAD_SHA itself, one with
    # a smaller id than BEFORE_RUN. A green run of another head and a later run of this head never count.
    def test_before_run_prints_the_earlier_green_run_of_this_head(self):
        fx = {"runs": [checks_run(3, HEAD_SHA, None, "in_progress", "2026-11-14T15:10:00Z"),
                       checks_run(2, HEAD_SHA, created="2026-11-14T15:00:00Z")],
              "job_lists": {2: job_list("checks")}}
        self.assert_prints(read(config="checks", before="3", **fx), [HEAD_SHA],
                           "BEFORE_RUN 3: the earlier run of this head is green, and the run that asks is still in progress")

    def test_before_run_counts_no_run_of_another_head_and_no_later_run(self):
        fx = {"runs": [checks_run(3, HEAD_SHA, None, "in_progress", "2026-11-14T15:10:00Z"),
                       checks_run(2, GREEN_SHA, created="2026-11-14T15:00:00Z"),
                       checks_run(4, HEAD_SHA, created="2026-11-14T15:20:00Z")],
              "job_lists": {2: job_list("checks"), 4: job_list("checks")}}
        self.assert_prints(read(config="checks", **fx), [GREEN_SHA],
                           "control: with no BEFORE_RUN, the green run of the other head is the one read")
        self.assert_prints(read(config="checks", before="3", **fx), [""],
                           "BEFORE_RUN 3: this head has no earlier run, so the other head's green run and the later run do not count")

    def test_before_run_newest_earlier_run_of_this_head_decides_over_an_older_green_run(self):
        # Run 4's required jobs all read success, so only its conclusion keeps it from being read as green.
        fx = {"runs": [checks_run(4, HEAD_SHA, "failure", created="2026-11-14T15:05:00Z"),
                       checks_run(2, GREEN_SHA, created="2026-11-14T15:00:00Z")],
              "job_lists": {2: job_list("checks"), 4: job_list("checks")}}
        self.assert_prints(read(config="checks", before="5", **fx), [""],
                           "BEFORE_RUN 5: the newest earlier run of this head concluded failure, so the older green run of another head is not read")

    # The reader reads the jobs its configuration requires, which exist only in that configuration's workflow. So the runs
    # read must name that workflow, ask for pull request runs, and filter by the branch a draft run names (none for checks).
    def test_the_runs_read_names_the_workflow_the_pull_request_event_and_the_branch(self):
        for config, spec in CONFIGS.items():
            with self.subTest(config=config):
                calls = []
                self.assert_prints(read(config=config, calls=calls, **green_fixture(config)), [GREEN_SHA],
                                   f"control ({config}): the green fixture does not print its sha")
                runs = [p for p in api_paths(calls) if "/jobs" not in p]
                self.assertTrue(runs, f"{config}: the reader makes no runs read: {calls}")
                for path in runs:
                    url = urllib.parse.urlsplit(path)
                    self.assertTrue(url.path.endswith(f"/actions/workflows/{spec['workflow']}/runs"),
                                    f"{config}: the runs read does not name {spec['workflow']}: {path}")
                    query = urllib.parse.parse_qs(url.query)
                    self.assertEqual(query.get("event"), ["pull_request"],
                                     f"{config}: the runs read does not ask for event=pull_request: {path}")
                    self.assertEqual(query.get("branch"), None if spec["branch"] is None else [spec["branch"]],
                                     f"{config}: the runs read does not filter by the branch: {path}")


if __name__ == "__main__":
    unittest.main()
