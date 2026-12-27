#!/usr/bin/env python3
"""Red run for actions/ci-done-comment, and for its caller in this repo's checks.yml.

A run with a red job must post one comment that names each red job. A green run, or one whose
only non-green jobs were skipped, must post nothing. The checks.yml caller must need every other
job and run when a job failed, or the comment fires before the run ends or never.

In a merge queue run, a failing job that the required check needs also posts that check red on the group's head,
so the queue drops the pull request at once (owner, 01:28 CST Dec 24, 2026: "oh wait this is perfect i didnt even
know this is possible yes do this"). The QueueRed cases run the action as action.yml wires it, with a fake gh; the
Poster cases run the poster (early_red.py) with no bash, so they run on Windows too. Stdlib only:
the CI runner has no PyYAML.
Run: python3 actions/ci-done-comment/test_comment.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "comment.sh")
POSTER = os.path.join(HERE, "early_red.py")
SHELL_ONLY = "comment.sh runs under bash with jq; the Poster cases cover the poster on Windows"
CHECKS = os.path.join(HERE, "..", "..", ".github", "workflows", "checks.yml")
ROOT = os.path.join(HERE, "..", "..")
for folder in ("lint", "hooks"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the required check's name
from all_jobs_passed_rules import ALL_JOBS_PASSED_JOB, needs_of  # noqa: E402  the one reader of a job's needs
from workflow_steps import WAKE_STEP  # noqa: E402  the one home of the wake step's form


def body(needs, job="", announced=""):
    env = dict(os.environ, NEEDS=json.dumps(needs), CI_DONE_DRY="1", PR="1", REPO="o/r",
               SHA="0123456789abcdef", RUN_URL="https://example/run", JOB=job, ANNOUNCED=announced)
    out = subprocess.run(["bash", SCRIPT], env=env, capture_output=True, text=True, check=True)
    return out.stdout


@unittest.skipIf(os.name == "nt", SHELL_ONLY)
class Body(unittest.TestCase):
    def test_failed_job_is_named(self):
        got = body({"scope": {"result": "success"}, "checks-macos": {"result": "failure"}})
        self.assertIn("<!-- ci-done -->", got)
        self.assertIn("CI finished red on 0123456: checks-macos (failure).", got)
        self.assertIn("Run: https://example/run", got)
        self.assertNotIn("scope", got)

    def test_cancelled_job_is_named(self):
        # A job that hits its timeout-minutes cap ends cancelled. It is red, not quiet.
        got = body({"checks": {"result": "cancelled"}, "checks-windows": {"result": "failure"}})
        self.assertIn("checks (cancelled), checks-windows (failure)", got)

    def test_green_run_posts_nothing(self):
        got = body({"checks": {"result": "success"}, "checks-macos": {"result": "skipped"}})
        self.assertNotIn("ci-done", got)
        self.assertEqual(got.strip(), "No red job: no comment.")


@unittest.skipIf(os.name == "nt", SHELL_ONLY)
class PerJob(unittest.TestCase):
    """A failing job wakes the runner at once; the run-end comment names only jobs not yet announced."""

    def test_job_mode_names_the_job_with_a_marker(self):
        got = body({}, job="checks")
        self.assertIn("<!-- ci-done -->", got)
        self.assertIn("<!-- ci-job:checks -->", got)
        self.assertIn("CI job checks failed on 0123456", got)
        self.assertIn("Run: https://example/run", got)

    def test_run_end_skips_announced_jobs(self):
        needs = {"checks": {"result": "failure"}, "checks-macos": {"result": "failure"}}
        got = body(needs, announced="checks")
        self.assertIn("checks-macos (failure)", got)
        self.assertNotIn("checks (failure)", got)

    def test_run_end_posts_nothing_when_all_announced(self):
        got = body({"checks": {"result": "failure"}}, announced="checks")
        self.assertEqual(got.strip(), "No red job: no comment.")

    def test_run_end_still_wakes_when_all_red_jobs_announced(self):
        # all-jobs-passed fails with any red job and has no wake step, so the run-end comment names it.
        needs = {"checks": {"result": "failure"}, "all-jobs-passed": {"result": "failure"}}
        got = body(needs, announced="checks")
        self.assertIn("all-jobs-passed (failure)", got)
        self.assertNotIn("checks (failure)", got)

    def test_run_end_still_names_unannounced_cancelled_job(self):
        # A timeout cancels a job before any step can post, so only the run-end comment can name it.
        got = body({"checks": {"result": "cancelled"}}, announced="")
        self.assertIn("checks (cancelled)", got)


GROUP_HEAD = "c0ffee" + "1" * 34   # the merge group's head commit: github.sha on a merge_group
MAIN_HEAD = "a" * 40                # the tip of main
MERGED_BASE = "b" * 40              # an older commit main holds
QUEUED_BASE = "d" * 40              # the head of an entry ahead in the queue: main does not hold it
PR_HEAD = "0123456789abcdef" + "0" * 24

# A gh that answers the reads and writes the action may make, and logs every call. A compare answers for the direction asked.
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
state = json.load(open(os.environ["FAKE_GH_STATE"]))
argv = sys.argv[1:]

def note(entry):
    with open(os.environ["FAKE_GH_LOG"], "a") as log:
        log.write(json.dumps(entry) + "\n")

if argv[:2] == ["pr", "comment"]:
    note({"kind": "comment", "argv": argv})
    sys.exit(0)
if argv[:1] != ["api"]:
    note({"kind": "unanswered", "argv": argv})
    sys.exit(1)
method, path, fields, jq, source, i = None, None, {}, None, None, 1
while i < len(argv):
    arg = argv[i]
    if arg in ("-X", "--method"):
        method, i = argv[i + 1], i + 2
    elif arg in ("-f", "-F", "--field", "--raw-field"):
        key, _, value = argv[i + 1].partition("=")
        fields[key], i = value, i + 2
    elif arg in ("-q", "--jq"):
        jq, i = argv[i + 1], i + 2
    elif arg == "--input":
        source, i = argv[i + 1], i + 2
    elif arg in ("-H", "--header"):
        i += 2
    elif arg.startswith("-"):
        i += 1
    else:
        path, i = arg, i + 1
if source:
    fields.update(json.load(sys.stdin if source == "-" else open(source)))
method = method or ("POST" if fields else "GET")
path = (path or "").lstrip("/")

def out(body):
    text = json.dumps(body)
    if jq:
        text = subprocess.run(["jq", "-r", jq], input=text, capture_output=True, text=True, check=True).stdout.rstrip("\n")
    print(text)
    sys.exit(0)

def fail(why):
    print(why, file=sys.stderr)
    sys.exit(1)

if method == "POST" and path == "repos/o/r/check-runs":
    note({"kind": "check", "fields": fields})
    if state["post_fails"]:
        fail("HTTP 403: Resource not accessible by integration")
    out({"id": 1})
note({"kind": "read", "method": method, "path": path})
if method == "GET" and path.startswith("repos/o/r/compare/"):
    if state["read_fails"]:
        fail("HTTP 502")
    left, _, right = path[len("repos/o/r/compare/"):].partition("...")
    main = {"main", "refs/heads/main", state["main_head"]}
    on_main = set(state["on_main"]) | {state["main_head"]}
    if left == right or (left in main and right == state["main_head"]) or (right in main and left == state["main_head"]):
        out({"status": "identical"})
    if left in main:
        out({"status": "behind" if right in on_main else "ahead"})
    if right in main:
        out({"status": "ahead" if left in on_main else "behind"})
if method == "GET" and path in ("repos/o/r/git/ref/heads/main", "repos/o/r/git/refs/heads/main"):
    if state["read_fails"]:
        fail("HTTP 502")
    out({"ref": "refs/heads/main", "object": {"sha": state["main_head"]}})
note({"kind": "unanswered", "argv": argv})
fail("fake gh: no case answers this call")
'''

RUN = None


def run_dir():
    global RUN
    if RUN is None:
        RUN = _test_temp.run_folder()
    return RUN


def script(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.chmod(path, 0o755)


def fake_gh(post_fails=False, read_fails=False):
    """A new case folder with the fake gh in its bin/. -> (folder, the env that reaches the fake). On Windows gh is a
    gh.cmd, which a caller finds with shutil.which and not by the bare name."""
    folder = os.path.join(run_dir(), "act-%d" % len(os.listdir(run_dir())))
    os.makedirs(os.path.join(folder, "bin"))
    gh = os.path.join(folder, "bin", "gh")
    # This interpreter by path, so a case that stubs `python3` leaves the fake alone.
    script(gh, FAKE_GH.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
    if os.name == "nt":
        script(gh + ".cmd", '@"%s" "%%~dp0gh" %%*\n' % sys.executable)
    state = os.path.join(folder, "state.json")
    with open(state, "w", encoding="utf-8") as fh:
        json.dump({"main_head": MAIN_HEAD, "on_main": [MERGED_BASE], "post_fails": post_fails, "read_fails": read_fails}, fh)
    return folder, {"PATH": os.path.join(folder, "bin") + os.pathsep + os.environ["PATH"], "FAKE_GH_STATE": state,
                    "FAKE_GH_LOG": os.path.join(folder, "gh.log")}


def gh_calls(env):
    if not os.path.exists(env["FAKE_GH_LOG"]):
        return []
    with open(env["FAKE_GH_LOG"], encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


# A `python` that writes CRLF lines, as a Windows one does.
CRLF_PYTHON = '''#!%s
import subprocess, sys
done = subprocess.run([sys.executable] + sys.argv[1:], stdout=subprocess.PIPE)
sys.stdout.buffer.write(done.stdout.replace(b"\\n", b"\\r\\n"))
sys.exit(done.returncode)
'''


def action_step_env(action_text):
    """The env maps of the action's two steps, {name: raw value}."""
    maps = []
    for block in re.findall(r"^      env:\n((?:        [^\n]*\n)+)", action_text, re.M):
        maps.append(dict(line.strip().split(": ", 1) for line in block.splitlines() if not line.strip().startswith("#")))
    return maps


def input_default(action_text, name):
    """The declared default of input `name` in action.yml, "" when the input or its default is absent."""
    block = re.search(r"^  %s:\n((?:    [^\n]*\n)+)" % re.escape(name), action_text, re.M)
    default = block and re.search(r"^    default:[ \t]*([^#\n]*)", block.group(1), re.M)
    return default.group(1).strip().strip("\"'") if default else ""


def render(raw, context):
    """An env value of action.yml with each ${{ }} filled from context. It reads dotted names joined by ||."""
    def one(match):
        for name in (part.strip() for part in match.group(1).split("||")):
            if not re.fullmatch(r"[A-Za-z_][\w.-]*", name):
                raise AssertionError("the test cannot read the action.yml expression ${{ %s }}" % match.group(1).strip())
            value = context.get(name, "")
            if value:
                return value
        return ""
    return re.sub(r"\$\{\{(.*?)\}\}", one, raw)


def act(event="merge_group", job="checks-mutate-guard", base=MERGED_BASE, post_fails=False, read_fails=False,
        needs=None, extra_env=None, tree=ROOT, early="true", only_python=False):
    """Run the action's Linux step as action.yml wires it, under a fake gh. -> (returncode, output, the gh calls).
    early: what the caller passes as `early-red`; None passes nothing, so the input's declared default applies.
    only_python: `python3` fails, as the Microsoft Store alias does, and `python` writes CRLF lines."""
    folder, fake_env = fake_gh(post_fails, read_fails)
    if only_python:
        script(os.path.join(folder, "bin", "python3"), "#!/bin/sh\nexit 9\n")
        script(os.path.join(folder, "bin", "python"), CRLF_PYTHON % sys.executable)
    queued = event == "merge_group"
    action = os.path.join(tree, "actions", "ci-done-comment")
    context = {
        "inputs.needs": json.dumps(needs or {}), "inputs.job": job, "github.token": "t", "github.workspace": tree,
        "github.action_path": action, "github.repository": "o/r", "github.server_url": "https://example",
        "github.run_id": "9", "github.run_attempt": "1", "github.event_name": event,
        "github.sha": GROUP_HEAD if queued else "e" * 40,
        "github.event.pull_request.number": "" if queued else "1",
        "github.event.pull_request.head.sha": "" if queued else PR_HEAD,
        "github.event.merge_group.head_sha": GROUP_HEAD if queued else "",
        "github.event.merge_group.base_sha": base if queued else "",
        "github.event.merge_group.base_ref": "refs/heads/main" if queued else "",
        "github.event.merge_group.head_ref": "refs/heads/gh-readonly-queue/main/pr-1-" + base if queued else "",
    }
    payload = os.path.join(folder, "event.json")
    with open(payload, "w", encoding="utf-8") as fh:
        json.dump({"merge_group": {"head_sha": GROUP_HEAD, "base_sha": base, "base_ref": "refs/heads/main"}} if queued
                  else {"pull_request": {"number": 1, "head": {"sha": PR_HEAD}}}, fh)
    with open(os.path.join(action, "action.yml"), encoding="utf-8") as fh:
        action_text = fh.read()
    env_map = action_step_env(action_text)[0]
    context["inputs.early-red"] = input_default(action_text, "early-red") if early is None else early
    # No caller variable the action reads reaches a case.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "GH_", "CI_DONE_"))
           and k not in env_map and k != "ANNOUNCED"}
    env.update({name: render(raw, context) for name, raw in env_map.items()})
    env.update(fake_env)
    env.update(GITHUB_EVENT_NAME=event, GITHUB_EVENT_PATH=payload, GITHUB_SHA=context["github.sha"],
               GITHUB_REPOSITORY="o/r", GITHUB_ACTION_PATH=action, **(extra_env or {}))
    done = subprocess.run(["bash", os.path.join(action, "comment.sh")], env=env, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr, gh_calls(env)


def posts(calls):
    return [c["fields"] for c in calls if c["kind"] == "check"]


def comments(calls):
    return [c for c in calls if c["kind"] == "comment"]


@unittest.skipIf(os.name == "nt", SHELL_ONLY)
class QueueRed(unittest.TestCase):
    """A failing job of a front merge group posts the required check red at once. It can only ever post red."""

    def assert_front_posts(self, **kwargs):
        rc, out, calls = act(**kwargs)
        self.assertEqual(len(posts(calls)), 1, "a failing job of the front merge group made %d check-run posts, want 1: rc %d, %r, %r"
                         % (len(posts(calls)), rc, out, calls))
        return rc, out, calls

    def test_a_step_that_does_not_opt_in_posts_nothing_in_the_queue(self):
        # A child repo's bare `if: failure()` step, an advisory job's included, must never drop a pull request.
        self.assert_front_posts()   # control: early-red: true
        for name, value in (("no early-red input", None), ("early-red: false", "false"), ("early-red empty", "")):
            with self.subTest(name):
                rc, out, calls = act(early=value)
                self.assertEqual(posts(calls), [], "%s: a step that did not opt in posted a check run" % name)
                self.assertEqual(comments(calls), [], "%s: a merge group run posted a pull request comment" % name)
                self.assertEqual(rc, 0, "%s: the step failed: %s" % (name, out))

    def test_a_red_front_group_posts_one_failed_required_check(self):
        for where, base in (("base is an older commit of main", MERGED_BASE), ("base is the tip of main", MAIN_HEAD)):
            with self.subTest(where):
                rc, out, calls = self.assert_front_posts(base=base)
                got = posts(calls)[0]
                self.assertEqual(got.get("name"), REQUIRED_CHECK, "the posted check does not carry the required check's name")
                self.assertEqual(got.get("head_sha"), GROUP_HEAD, "the check is not posted on the group's head commit")
                self.assertEqual(got.get("conclusion"), "failure", "the posted conclusion is not failure")
                self.assertIn(got.get("status"), (None, "completed"), "the posted check is not a completed one")
                self.assertEqual(rc, 0, "the step failed after its post: " + out)
                self.assertEqual(comments(calls), [], "a merge group run posted a pull request comment")

    def test_the_posted_name_is_read_from_required_check_py(self):
        tree = os.path.join(run_dir(), "renamed")
        for part in ("actions/ci-done-comment", "hooks", "lint"):
            shutil.copytree(os.path.join(ROOT, part), os.path.join(tree, part), ignore=shutil.ignore_patterns("__pycache__", "test_*", "mutants"))
        home = os.path.join(tree, "hooks", "required_check.py")
        with open(home, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn('"%s"' % REQUIRED_CHECK, text, "the copied home does not hold the name, so this case renames nothing")
        with open(home, "w", encoding="utf-8") as fh:
            fh.write(text.replace('"%s"' % REQUIRED_CHECK, '"renamed-rollup"'))
        _, _, calls = self.assert_front_posts(tree=tree)
        self.assertEqual(posts(calls)[0].get("name"), "renamed-rollup", "the posted name is a second copy, not REQUIRED_CHECK")

    def test_no_environment_value_turns_the_post_green(self):
        hostile = {name: "success" for name in ("CONCLUSION", "INPUT_CONCLUSION", "RESULT", "JOB_STATUS", "STATUS")}
        _, _, calls = self.assert_front_posts(extra_env=hostile, needs={"checks": {"result": "success"}})
        self.assertEqual([p.get("conclusion") for p in posts(calls)], ["failure"], "an environment value changed the posted conclusion")

    def test_an_entry_behind_others_posts_nothing(self):
        self.assert_front_posts()   # control
        rc, out, calls = act(base=QUEUED_BASE)
        self.assertEqual(posts(calls), [], "an entry whose base is not on main posted a check, so it cannot be re-run to green")
        self.assertEqual(rc, 0, "the step failed on an entry behind others: " + out)

    def test_a_failed_read_of_the_base_posts_nothing(self):
        self.assert_front_posts()   # control
        rc, out, calls = act(read_fails=True)
        self.assertEqual(posts(calls), [], "a failed read of whether the base is on main still posted a check")
        self.assertEqual(rc, 0, "the step failed on a failed read: " + out)

    def test_a_failed_post_warns_and_the_step_ends_clean(self):
        rc, out, _ = self.assert_front_posts(post_fails=True)
        self.assertIn("::warning::", out, "a failed check-run post printed no warning")
        self.assertEqual(rc, 0, "a failed check-run post failed the step: " + out)

    def test_a_pull_request_run_comments_and_posts_no_check(self):
        rc, out, calls = act(event="pull_request")
        self.assertEqual(len(comments(calls)), 1, "control: a failing job on a pull request posted no comment: %r %r" % (out, calls))
        self.assertEqual(posts(calls), [], "a pull request run posted a check run")

    def test_a_runner_with_only_python_still_posts(self):
        # A Windows job with no setup-python has no working `python3`, and its `python` ends each line with CRLF.
        _, _, calls = self.assert_front_posts(only_python=True)
        got = posts(calls)[0]
        self.assertEqual(got.get("name"), REQUIRED_CHECK, "the posted name carries a CRLF or is not the required check's")
        self.assertNotIn("\r", "".join(got.values()), "a posted field carries a carriage return")

    def test_both_steps_of_the_action_pass_the_same_env(self):
        with open(os.path.join(HERE, "action.yml"), encoding="utf-8") as fh:
            maps = action_step_env(fh.read())
        self.assertEqual(len(maps), 2, "the action does not have its two steps' env blocks")
        self.assertEqual(maps[0], maps[1], "the Linux and Windows steps pass different env")


class Poster(unittest.TestCase):
    """early_red.py LABEL, with REPO, GROUP_SHA and RUN_URL set, posts the required check as failed. Python alone."""

    def post(self, **kwargs):
        folder, fake_env = fake_gh(**kwargs)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "GH_"))}
        env.update(fake_env, REPO="o/r", GROUP_SHA=GROUP_HEAD, RUN_URL="https://example/run", CONCLUSION="success",
                   INPUT_CONCLUSION="success")
        done = subprocess.run([sys.executable, POSTER, "a job name"], env=env, capture_output=True, text=True, cwd=folder)
        out, calls = done.stdout + done.stderr, gh_calls(env)
        self.assertEqual(len(posts(calls)), 1, "early_red.py made %d check-run posts, want 1: rc %d, %r, %r"
                         % (len(posts(calls)), done.returncode, out, calls))
        return done.returncode, out, posts(calls)[0]

    def test_the_poster_posts_one_failed_required_check(self):
        rc, out, got = self.post()
        # copy-of: actions/ci-done-comment/early_red.py: a pin that must not read its subject; this case fails when the two differ
        self.assertEqual(got, {"name": REQUIRED_CHECK, "head_sha": GROUP_HEAD, "status": "completed", "conclusion": "failure",
                               "details_url": "https://example/run", "output[title]": "CI job a job name failed",
                               "output[summary]": "https://example/run"}, "the posted check run differs")
        self.assertEqual(rc, 0, "the poster failed after its post: " + out)

    def test_a_failed_post_warns_and_the_poster_ends_clean(self):
        rc, out, _ = self.post(post_fails=True)
        self.assertIn("::warning::", out, "a failed check-run post printed no warning")
        self.assertEqual(rc, 0, "a failed post ended the poster red: " + out)


NO_STEP_JOBS = {"all-jobs-passed", "ci-done", "push-skip", "nightly-skip"}  # the two skip jobs run only on push or schedule, so a wake step on a pull_request never fires


IF_WORDS = re.compile(r"failure\(\)|cancelled\(\)|github\.event_name == '\w+'|&&|\|\||!|\(|\)")


def step_runs(cond, event, failed=False, cancelled=False):
    """True when a wake step's `if:` holds. It reads only the words of IF_WORDS; any other text is None."""
    expr = cond.strip()
    expr = expr[3:-2].strip() if expr.startswith("${{") and expr.endswith("}}") else expr
    if IF_WORDS.sub("", expr).strip():
        return None
    def word(match):
        got = match.group(0)
        if got.startswith("github."):
            return str(got.split("'")[1] == event)
        return {"failure()": str(failed), "cancelled()": str(cancelled), "&&": " and ", "||": " or ", "!": " not "}.get(got, got)
    return eval(IF_WORDS.sub(word, expr).strip(), {"__builtins__": {}})


def per_job_problems(text):
    """Each job that fails without a step that wakes the runner as it fails, each job that the required check needs and
    that has the step but cannot post the queue's red, and each other job that can."""
    out = []
    jobs = checks_jobs(text)
    needed = set(needs_of(jobs.get(ALL_JOBS_PASSED_JOB)) or [])
    if re.search(r"^permissions:\s*\n(?:  [^\n]*\n)*?  checks:\s*write", text, re.M):
        out.append("the workflow grants checks: write to every job")
    for name, job in jobs.items():
        live = re.sub(r"^\s*#.*\n", "", job, flags=re.M)
        grants = bool(re.search(r"^      checks:\s*write\b|^    permissions:\s*write-all", live, re.M))
        posts_early = name in needed and name not in NO_STEP_JOBS and bool(WAKE_STEP.search(live))
        if posts_early and not grants:
            out.append(name + " lacks checks: write")
        if grants and not posts_early:
            out.append(name + " holds checks: write, and the required check does not need it or it has no wake step")
        if name in NO_STEP_JOBS:
            continue
        job = re.sub(r"^\s*#.*\n", "", job, flags=re.M)
        if not re.search(r"^    permissions:\s*\n(?:      [\w-]+: \w+\s*\n)*      pull-requests:\s*write\s*$", job, re.M):
            out.append(name + " lacks pull-requests: write")
        opted = bool(re.search(r"^\s+early-red:\s*true\b", live, re.M))
        if posts_early and not opted:
            out.append(name + " does not pass early-red: true")
        if opted and not posts_early:
            out.append(name + " passes early-red: true, and the required check does not need it")
        step = re.search(r"- name: [^\n]*\n\s+if:\s*(.*)\n\s+uses:\s*\$/actions/ci-done-comment\s*\n\s*with:\s*\n"
                         r"(?:\s*early-red:[^\n]*\n)?\s*job:\s*(\S+)(?:[ \t]+#[^\n]*)?(?:\n\s*early-red:[^\n]*)?\s*$", job)
        if not step:
            out.append(name + " has no ci-done-comment job step")
            continue
        for part in ("failure()", "github.event_name == 'pull_request'"):
            if part not in step.group(1):
                out.append(name + " step if lacks " + part)
        # The step if has no draft term: the lane lint cannot read one (a repo changes to fit the tool).
        if "github.event.pull_request.draft" in step.group(1):
            out.append(name + " step if carries the draft term the lane lint cannot read")
        if step.group(2) != name:
            out.append(name + " step names job " + step.group(2))
        if not WAKE_STEP.search(job):  # the suite readers leave the step out only with job: first
            out.append(name + " step does not put job: first under with:")
        cond = step.group(1)
        if step_runs(cond, "merge_group", failed=True) is not posts_early:
            out.append(name + (" step does not run on a failed merge queue job" if posts_early else " step runs in the merge queue"))
        if posts_early and step_runs(cond, "merge_group", cancelled=True) is not False:
            out.append(name + " step runs for a cancelled merge queue job")
        if posts_early and step_runs(cond, "pull_request", failed=True) is not True:
            out.append(name + " step does not run on a failed pull request job")
    return out


class JobSteps(unittest.TestCase):
    def test_every_job_has_the_step(self):
        with open(CHECKS, encoding="utf-8") as fh:
            text = fh.read()
        self.assertTrue(needs_of(checks_jobs(text).get(ALL_JOBS_PASSED_JOB)), "scope: all-jobs-passed needs no job")
        self.assertEqual(per_job_problems(text), [])

    def test_each_not_cancelled_guard_stays(self):
        with open(CHECKS, encoding="utf-8") as fh:
            jobs = checks_jobs(fh.read())
        got = sorted(n for n, job in jobs.items() if re.search(r"if:[^\n]*!cancelled\(\)[^\n]*\n\s+uses:\s*\$/actions/ci-done-comment", job))
        # Seven wake steps also guard on a cancelled run. The early red adds an event to some steps and drops no guard.
        self.assertEqual(len(got), 7, "the number of wake steps that guard on !cancelled() changed: %r" % got)

    def test_all_jobs_passed_has_no_wake_step(self):
        # all-jobs-passed fails with any red job, so the run-end comment is its wake; a step of its own would double it.
        with open(CHECKS, encoding="utf-8") as fh:
            job = checks_jobs(fh.read())["all-jobs-passed"]
        self.assertNotRegex(job, r"uses:\s*\$/actions/ci-done-comment")

    def test_detector_goes_red(self):
        good = ("jobs:\n  a:\n    permissions:\n      contents: read\n      pull-requests: write\n    steps:\n"
                "      - run: x\n      - name: Wake\n        if: ${{ failure() && github.event_name == 'pull_request' }}\n"
                "        uses: $/actions/ci-done-comment\n        with:\n          job: a\n")
        self.assertEqual(per_job_problems(good), [])
        for name, bad in {"no step": good.split("      - name: Wake")[0],
                          "wrong name": good.replace("job: a", "job: b"),
                          "no failure": good.replace("failure() && ", ""),
                          "draft term": good.replace("'pull_request' }}", "'pull_request' && !github.event.pull_request.draft }}"),
                          "no write": good.replace("pull-requests: write", "pull-requests: read"),
                          "second job with checks: write": good.replace("      contents: read\n", "      contents: read\n      checks: write\n"),
                          "step of a job no rollup needs runs in the queue": good.replace(
                              "github.event_name == 'pull_request' }}",
                              "(github.event_name == 'pull_request' || github.event_name == 'merge_group') }}"),
                          "workflow-wide checks: write": "permissions:\n  checks: write\n" + good}.items():
            with self.subTest(name):
                self.assertNotEqual(per_job_problems(bad), [], name)
        rollup = "  all-jobs-passed:\n    needs:\n      - a  # the one job\n    runs-on: x\n"
        opted = (good.replace("      contents: read\n", "      contents: read\n      checks: write\n")
                 .replace("github.event_name == 'pull_request' }}",
                          "(github.event_name == 'pull_request' || github.event_name == 'merge_group') }}")
                 .replace("          job: a\n", "          job: a\n          early-red: true\n")) + rollup
        self.assertEqual(per_job_problems(opted), [], "control: a well-formed needed job is flagged")
        self.assertEqual(per_job_problems(opted.replace("    needs:\n      - a  # the one job\n", "    needs: [a]\n")), [],
                         "control: a flow list of needs is not read")
        for name, bad in {"needed job without opt-in": good + rollup,
                          "job no rollup needs opts in": opted.replace("      - a  # the one job", "      - b"),
                          "needed job named only in a comment": opted.replace("      - a  # the one job", "      # - a\n      - b"),
                          "needed job without checks: write": opted.replace("      checks: write\n", ""),
                          "needed step not in the queue": opted.replace(" || github.event_name == 'merge_group'", ""),
                          "needed step runs on cancel": opted.replace("failure() && ", "(failure() || cancelled()) && "),
                          "needed step does not pass early-red": opted.replace("          early-red: true\n", ""),
                          "needed step opts out": opted.replace("early-red: true", "early-red: false"),
                          "early-red before job": opted.replace("          job: a\n          early-red: true\n",
                                                                "          early-red: true\n          job: a\n")}.items():
            with self.subTest(name):
                self.assertNotEqual(per_job_problems(bad), [], name)


def checks_jobs(text):
    """{job name: its block text} for each job under `jobs:` in checks.yml. Stdlib only: CI has no PyYAML."""
    body = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    marks = list(re.finditer(r"^  ([\w-]+):\s*$", body, re.M))
    return {m.group(1): body[m.end():(marks[i + 1].start() if i + 1 < len(marks) else len(body))]
            for i, m in enumerate(marks)}


SCHEDULE_ONLY_IF = re.compile(r"^    if:\s*\$\{\{\s*github\.event_name == 'schedule'\s*\}\}[ \t]*(?:#[^\n]*)?$", re.M)


def ci_done_problems(text):
    """Each way the ci-done job in checks.yml fails to comment once, after every job, on a red run."""
    jobs = checks_jobs(text)
    job = jobs.get("ci-done")
    if job is None:
        return ["checks.yml has no ci-done job"]
    job = re.sub(r"^\s*#.*\n", "", job, flags=re.M)  # a commented-out line does nothing
    out = []
    needs = re.search(r"^    needs:\s*\n((?:      - [\w-]+\s*\n)+)", job, re.M)
    got = sorted(re.findall(r"- ([\w-]+)", needs.group(1))) if needs else []
    # R61 part 3: a job whose if is only the schedule is not needed here. ci-done runs on a pull_request alone, so it never
    # reads a scheduled job, and it may name one with no harm.
    scheduled = {k for k, body in jobs.items() if k != "ci-done" and SCHEDULE_ONLY_IF.search(body)}
    if sorted(set(got) - scheduled) != sorted(k for k in jobs if k != "ci-done" and k not in scheduled):
        out.append("ci-done must need every other job, as a block list")
    cond = (re.search(r"^    if:\s*(.*)$", job, re.M) or [None, ""])[1]
    # A draft run runs ci-done only while the base has a merge queue, since that draft run is the one run before the queue (owner,
    # 18:49 CST Dec 13 2026). The if must read draft_unqueued for that draft; a bare draft exclusion skips the queued draft run.
    for part in ("!cancelled()", "github.event_name == 'pull_request'", "draft_unqueued == 'false'"):
        if part not in cond:
            out.append("ci-done if lacks " + part)
    if not re.search(r"^      pull-requests:\s*write\s*$", job, re.M):
        out.append("ci-done lacks pull-requests: write")
    if not re.search(r"uses:\s*\$/actions/ci-done-comment\s*\n\s*with:\s*\n\s*needs:\s*\$\{\{ toJSON\(needs\) \}\}", job):
        out.append("ci-done does not pass toJSON(needs) to actions/ci-done-comment")
    return out


GOOD = """jobs:
  a:
    runs-on: x
  ci-done:
    needs:
      - a
    if: ${{ !cancelled() && github.event_name == 'pull_request' && ((!github.event.pull_request.draft && needs.scope.outputs.pr_full != 'false') || (github.event.pull_request.draft && needs.scope.outputs.draft_unqueued == 'false')) }}
    permissions:
      pull-requests: write
    steps:
      - uses: $/actions/ci-done-comment
        with:
          needs: ${{ toJSON(needs) }}
"""


class ChecksCaller(unittest.TestCase):
    def test_checks_yml_ci_done_job(self):
        with open(CHECKS, encoding="utf-8") as fh:
            self.assertEqual(ci_done_problems(fh.read()), [])

    def test_detector_goes_red_on_each_defect(self):
        self.assertEqual(ci_done_problems(GOOD), [])
        broken = {
            "missing job": GOOD.replace("  ci-done:", "  other:"),
            "missed need": GOOD.replace("  a:\n", "  a:\n    runs-on: x\n  b:\n"),
            "no !cancelled": GOOD.replace("!cancelled() && ", ""),
            "runs on an unqueued draft": GOOD.replace("needs.scope.outputs.draft_unqueued == 'false'", "true"),
            "skips a queued draft": GOOD.replace(" || (github.event.pull_request.draft && needs.scope.outputs.draft_unqueued == 'false')", ""),
            "read-only token": GOOD.replace("pull-requests: write", "pull-requests: read"),
            "no needs passed": GOOD.replace("needs: ${{ toJSON(needs) }}", "needs: '{}'"),
            "step commented out": GOOD.replace("      - uses:", "      # - uses:"),
        }
        for name, text in broken.items():
            with self.subTest(name):
                self.assertNotEqual(ci_done_problems(text), [], name)


class ScheduledSkip(unittest.TestCase):
    """R61 part 3: the nightly gate is a schedule-only job, which ci-done need not name. Controls: the rule holds with the gate
    beside ci-done, with or without its name in ci-done's needs, and a job that a pull_request run needs is still required."""
    SKIP = "  nightly-skip:\n    if: ${{ github.event_name == 'schedule' }}\n    runs-on: x\n"

    def test_a_schedule_only_skip_beside_ci_done_needs_no_entry_there(self):
        self.assertEqual(ci_done_problems(GOOD.replace("  ci-done:", self.SKIP + "  ci-done:", 1)), [])

    def test_a_schedule_only_skip_named_in_ci_done_is_accepted(self):
        text = GOOD.replace("  ci-done:", self.SKIP + "  ci-done:", 1).replace("    needs:\n      - a\n", "    needs:\n      - a\n      - nightly-skip\n")
        self.assertEqual(ci_done_problems(text), [])

    def test_a_trailing_comment_on_the_skips_if_keeps_the_exemption(self):
        # A trailing comment on the if: line is text to YAML, so the gate is still a schedule-only job that ci-done need not name.
        nightly_skip = self.SKIP.replace("'schedule' }}\n", "'schedule' }}  # nightly only\n")
        self.assertEqual(ci_done_problems(GOOD.replace("  ci-done:", nightly_skip + "  ci-done:", 1)), [])

    def test_a_hash_inside_a_quoted_step_of_the_skip_keeps_the_exemption(self):
        # A `#` inside quotes is text, not a comment: the gate's step still reads, and the gate stays exempt.
        nightly_skip = self.SKIP + "    steps:\n      - run: echo \"skip=false # not a comment\" >> \"$GITHUB_OUTPUT\"\n"
        self.assertEqual(ci_done_problems(GOOD.replace("  ci-done:", nightly_skip + "  ci-done:", 1)), [])

    def test_a_pull_request_job_left_out_beside_the_skip_is_still_flagged(self):
        text = GOOD.replace("  ci-done:", "  b:\n    runs-on: x\n" + self.SKIP + "  ci-done:", 1)
        self.assertTrue(ci_done_problems(text), "a job a pull_request run needs is left out of ci-done's needs and is not flagged")


if __name__ == "__main__":
    unittest.main()
