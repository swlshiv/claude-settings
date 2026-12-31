#!/usr/bin/env python3
"""Fixture suite for bin/cheap-lints. Run: python3 lint/test_cheap_lints.py

bin/cheap-lints runs the repo's merge.readyChecks (.github/stamp.json) through merge.pre_ready_rows and prints one
`pass|fail|unknown NAME` line per check, then one summary line. The cases pin this contract:
- No readyChecks (no key, an empty list, or no stamp.json) exits 2 and prints an `unknown` line. It never exits 0.
- A failing check exits 1 and prints `fail NAME`. Every check passing exits 0 and prints the summary line.
- No line of the run matches merge.READY_PASS_FMT. The merge guard reads that line as a ready run.
- A `<job>:<step>` entry runs under its own job. A bare entry is a step of job `checks`.
- A read that cannot run exits 2 with an `unknown cheap-lints:` line and no traceback: a bad call, a copy with no
  hooks/ beside it, and a run with no claude-settings checkout to find.
- The records step (`Rules and records move together`) gets the PR body from PR_BODY. With PR_BODY set, its verdict counts,
  plain or under --diff, and an empty body is still a body; no GitHub read is made. With PR_BODY unset, the plain run reads the body
  of the open pull request for the checkout's branch once through gh (open_pr_body), and the step runs on it. With no open pull
  request, or a read that fails, the step is reported as not run, and it does not count against the exit. `--diff` makes no GitHub
  read at all: with PR_BODY unset its step is not run. Class RecordsBodyRead holds the plain-run cases; gh is a stand-in on PATH,
  so no case reads the network. With no PR body, the `Rules checked:` lines that the changed records owe print under the not-run
  line, one per record, from local git only. They change neither the verdict nor the exit.
- A check that FAILs on the checkout names its base read in its row: `passes on <sha9>: this change broke it`,
  `also fails on <sha9>`, or `base not read: <reason>`. The row stays `fail` and the run exits 1. A passing check reads no base.
  Class BaseRun holds these cases; its base is the merge base of HEAD and origin/main in the case's own repo, the commit the change started from.
- `--diff <base>` runs the readyChecks rows that merge.readyDiffSkip does not name, through the same path as the plain form. A
  malformed skip map is refused by the shape check; with no base it is a usage error; over the CPU limit it runs no row and exits 2.
  It makes no GitHub read. Class DiffFlag holds these cases.
- A row CI's scope job skips (`skip NAME`) counts as a pass, as the ready pass counts it: a run whose rows pass or skip exits 0.
  Beside a fail it exits 1, and beside an unknown it exits 2. Class TimePinnedReady holds these cases, on a docs-only lane.

Each case builds a fixture repo in its own folder of the run folder. The repo has a two-job workflow of one-line
Python steps and a stamp.json that names the case's checks. The CheapLints cases never read the real checks.yml;
CodeCheckReady and TimePinnedReady read their steps of checks.yml and the repo's real readyChecks list, and nothing else of
checks.yml. The checks job's records step is a stub: it exits 0 only when PR_BODY is non-empty, so the cases drive the no-body and body paths
without the real action.
"""
import ast
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import workflow_steps as ws  # noqa: E402  the one home of the step parser, read for the fixture's jobs
RUN_FOLDER = _test_temp.run_folder()
ROOT = os.path.normpath(os.path.join(HERE, ".."))
CHEAP = os.path.join(ROOT, "bin", "cheap-lints")
PROBES = os.path.join(ROOT, "lint", "compliance_probes.py")  # the probe whose lines mode owes the `Rules checked:` lines
sys.path.insert(0, os.path.join(ROOT, "merge"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import merge  # noqa: E402  the one home of READY_PASS_FMT and of the pattern that reads its line
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
sys.path.insert(0, os.path.join(ROOT, "testing"))
import silent_child as hang_child  # noqa: E402  a silent, idle child that a hang stop must end (testing/silent_child.py)
from git_bash import to_python_literal_path  # noqa: E402  the one home of the python literal path (hooks/git_bash.py)
import tracked_tree  # noqa: E402  the one home of a fixture's copy of a tool and its imports (testing/tracked_tree.py)

WORKFLOW = """\
name: cheap-lints fixture
on: push
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - name: Pass one
        run: python3 -c "print('one ok')"
      - name: Pass two
        run: python3 -c "print('two ok')"
      - name: Fail one
        run: python3 -c "import sys; print('one broke'); sys.exit(1)"
      - name: Rules and records move together
        run: python3 -c "import os, sys; sys.exit(0 if os.environ.get('PR_BODY') else 1)"
  other:
    runs-on: ubuntu-latest
    steps:
      - name: Other pass
        run: python3 -c "print('other ok')"
"""
# The base cases' workflow. __PROBE__ is the case's probe.log, outside the checkout. A step that runs appends its name and the
# folder it ran in, so a case counts the runs in a copy of the base (any folder but the checkout) and the runs in the checkout.
PROBE_WORKFLOW = """\
name: cheap-lints base fixture
on: push
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - name: Pass one
        run: python3 -c "print('one ok')"
      - name: Breaks on change
        run: python3 -c "import os, sys; open('__PROBE__', 'a').write('Breaks on change' + chr(9) + os.path.realpath(os.getcwd()) + chr(10)); sys.exit(1 if os.path.exists('BROKEN') else 0)"
      - name: Breaks everywhere
        run: python3 -c "import os, sys; open('__PROBE__', 'a').write('Breaks everywhere' + chr(9) + os.path.realpath(os.getcwd()) + chr(10)); print('still broken'); sys.exit(1)"
      - name: Silent undo check
        run: python3 -c "import os, subprocess, sys; sys.exit(subprocess.call(['git', 'rev-parse', '--verify', '-q', 'HEAD'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) or (1 if os.path.exists('BROKEN') else 0))"
"""
# `pass NAME`, `fail NAME` or `unknown NAME`. The name ends at a `: `, at a base phrase (` (passes on `, ` (also fails on `,
# ` (base not read: `) or at the line's end, so `other:Other pass` reads whole and `fail NAME (passes on X: ...)` reads NAME.
VERDICT = re.compile(r"^(pass|fail|unknown) (.+?)(?= \((?:passes on |also fails on |base not read: )|: |$)")
RECORDS_STEP = "Rules and records move together"  # the records step the ready checks name; the checks job's stub takes this name
# The owed cases' records: two records, each cited by one sentence of CLAUDE.md in a code span. A change that rewrites a record
# and leaves its sentence owes that record's line. A change that rewrites both together owes nothing.
OWED_SLUGS = ("owed-round-rules", "owed-merge-rules")
OWED_RECORD = "The record as origin/main holds it.\n"
OWED_RECORD_CHANGED = "The record as the change rewrites it.\n"
OWED_CITES = ("- Review rounds: a change gets at most three review rounds. Decision `owed-round-rules` holds the round rules.",
              "- Merge rules: a PR merges alone. Decision `owed-merge-rules` holds the merge rules.")
OWED_CITES_CHANGED = ("- Review rounds: a change gets at most three review rounds. Decision `owed-round-rules` keeps the round rules.",
                      "- Merge rules: a PR merges alone. Decision `owed-merge-rules` keeps the merge rules.")
OWED_LINES = ["Rules checked: %s \u2014 no change" % slug for slug in OWED_SLUGS]  # the lines both owed records demand


def verdicts(lines):
    """-> [(verdict, name)] of the verdict lines of one run."""
    return [(m.group(1), m.group(2)) for m in (VERDICT.match(line) for line in lines) if m]


NO_KEY = object()  # config_text's default for `diff` and `skip`: the stamp has no merge.readyDiffSkip key
DIFF_SKIP_REASON = "a fixture row the --diff run leaves out"  # the reason config_text gives each row a `diff` list leaves out


def config_text(checks, diff=NO_KEY, skip=NO_KEY):
    """The text of a .github/stamp.json whose merge.readyChecks is `checks`. `diff`, when given, is the list of rows the --diff run
    runs: each other row of `checks` goes in merge.readyDiffSkip with DIFF_SKIP_REASON, and no skip map is written when none is left.
    `skip`, when given, is merge.readyDiffSkip as it is: a dict, or a raw value a case makes malformed. Left out, the key is absent,
    and --diff runs every readyChecks row."""
    merge = {"readyChecks": checks}
    if diff is not NO_KEY:
        skipped = {c: DIFF_SKIP_REASON for c in checks if c not in diff}
        if skipped:
            merge["readyDiffSkip"] = skipped
    if skip is not NO_KEY:
        merge["readyDiffSkip"] = skip
    return json.dumps({"merge": merge}) + "\n"


# The gh stand-in: a case's `gh` on PATH, so no run reads GitHub. It logs each call's argv to gh_calls.log, and answers from gh_spec.json:
# "pr" answers the open pull request with the body given, "none" finds no pull request, "fail" cannot reach GitHub.
FAKE_GH = '''\
#!/usr/bin/env python3
# The gh stand-in of lint/test_cheap_lints.py: it logs its argv beside itself and answers from gh_spec.json.
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "gh_calls.log"), "a", encoding="utf-8") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
kind, body = json.load(open(os.path.join(here, "gh_spec.json"), encoding="utf-8"))
if kind == "fail":
    sys.stderr.write("error connecting to api.github.com\\n")
    sys.exit(1)
if kind == "none":
    if "list" in sys.argv:
        print("[]")
        sys.exit(0)
    sys.stderr.write('no pull requests found for branch "feat"\\n')
    sys.exit(1)
row = {"number": 7, "headRefName": "feat", "body": body}
print(json.dumps([row] if "list" in sys.argv else row))
sys.exit(0)
'''
GH_DIR = "gh-bin"  # the folder under a case that holds the stand-in


def install_gh(case, kind, body=None):
    """Write the gh stand-in of `case` with the spec (kind, body), and clear its call log. -> the folder to put first on PATH."""
    bin_dir = os.path.join(case, GH_DIR)
    os.makedirs(bin_dir, exist_ok=True)
    script = os.path.join(bin_dir, "gh_stand_in.py")
    with open(script, "w", encoding="utf-8") as f:
        f.write(FAKE_GH)
    with open(os.path.join(bin_dir, "gh_spec.json"), "w", encoding="utf-8") as f:
        json.dump([kind, body], f)
    log = os.path.join(bin_dir, "gh_calls.log")
    if os.path.exists(log):
        os.remove(log)
    if os.name == "nt":
        launcher, text = os.path.join(bin_dir, "gh.cmd"), '@"%s" "%s" %%*\r\n' % (sys.executable, script)
    else:
        launcher, text = os.path.join(bin_dir, "gh"), "#!/bin/sh\nexec '%s' '%s' \"$@\"\n" % (sys.executable, script)
    with open(launcher, "w", encoding="utf-8") as f:
        f.write(text)
    if os.name != "nt":
        os.chmod(launcher, 0o755)
    return bin_dir


def gh_calls(case):
    """The argv of each gh call the run of `case` made, in order. [] when it made none."""
    try:
        with open(os.path.join(case, GH_DIR, "gh_calls.log"), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []


def git_env(case, gh=("none", None)):
    """The environment of a cheap-lints run. The caller's variables that the tool reads for its own run are dropped: the GitHub and gh
    ones (GH_REPO, GH_TOKEN, GH_HOST), so a case never reads this machine's gh login or repo. The gh stand-in is first on PATH, with the
    spec `gh` (default: no open pull request). The temp files, the ci-job log and the step cache stay in the case folder."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "CI_JOB_", "GH_")) and k not in ("PR_BODY", "VERDICT_LOG")}
    env.update(TMPDIR=case, XDG_CACHE_HOME=case, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
               CLAUDE_CONFIG_DIR=os.path.join(case, "config"),  # an empty config dir: no global rules file points at a checkout
               PYTHONIOENCODING="utf-8")  # run_repo reads UTF-8; a Windows pipe is cp1252, where an em dash is byte 0x97
    env["PATH"] = install_gh(case, *gh) + os.pathsep + os.environ.get("PATH", "")
    return _test_git.apply(env)


def make_fixture(case, text, workflow=WORKFLOW):
    """A git repo at <case>/repo with `workflow` as checks.yml and .github/stamp.json holding `text`. None writes no stamp.json."""
    repo = os.path.join(case, "repo")
    os.makedirs(os.path.join(repo, ".github", "workflows"))
    with open(os.path.join(repo, ".github", "workflows", "checks.yml"), "w", encoding="utf-8") as f:
        f.write(workflow)
    if text is not None:
        with open(os.path.join(repo, ".github", "stamp.json"), "w", encoding="utf-8") as f:
            f.write(text)
    subprocess.run(["git", "init", "-q", repo], check=True, env=git_env(case), capture_output=True)
    return repo


def new_case():
    """A case folder in the run folder. Every file a case writes lives under it."""
    return tempfile.mkdtemp(prefix="cheap_", dir=RUN_FOLDER)


def run_in(case, text, script, args=(), body=None, gh=("none", None)):
    """Run `script` with `args` in a fixture repo under `case` whose stamp.json is `text`. `body` is the PR_BODY the run gets;
    None leaves PR_BODY unset. `gh` is the gh stand-in's spec (install_gh). -> (exit code, output lines, stderr merged in)."""
    return run_repo(make_fixture(case, text), case, script, args, body, gh)


# THE CPU WAIT AND THE DISK FLOOR, STOOD IN FOR THE PLAIN RUN (testing/cpu_wait.py; merge.refuse_full_disk). The full cheap-lints waits
# for the CPU, and a --diff run reads the disk floor. A case here checks the rows and the verdicts, not this host's load or disks, so
# every bin/cheap-lints run of the fixture goes under this stand-in: the wait returns at once, and the floor reads clear. Only the
# CpuWaitAndDiskFloor class (below) runs the cheap-lints launcher that records the waits and the floor reads.
LOAD_STAND_IN = (
    "mock.patch.object(guard_load_brake, 'read_load_per_cpu', lambda: float(os.environ.get('CHEAP_LOAD', '0.5'))).start()\n"
    "mock.patch.object(guard_load_brake, 'cpu_limit', lambda platform=None, mode=None: 4.0).start()\n"  # the darwin Busy row, on every platform
    "mock.patch.object(guard_load_brake, '_read_memory_critical', lambda: os.environ.get('CHEAP_MEMORY_CRITICAL') == '1').start()\n"
    "mock.patch.object(guard_load_brake, '_read_compressed_share', lambda: None, create=True).start()\n"
)  # the load a --diff run reads: CHEAP_LOAD per CPU (quiet unless a case sets it), and one limit on every platform
CPU_DISK_STAND_IN = (
    "import os, runpy, sys\n"
    "from unittest import mock\n"
    "for _p in (%r, %r, %r):\n"
    "    sys.path.insert(0, _p)\n"
    "import cpu_wait, guard_load_brake, merge\n"
    "mock.patch.object(guard_load_brake, 'wait_for_cpu', cpu_wait.Recorder()).start()\n"
    + LOAD_STAND_IN +
    "mock.patch.object(merge, 'refuse_full_disk', lambda *args, **kwargs: None).start()\n"
    "sys.argv = sys.argv[1:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
) % (os.path.join(ROOT, "testing"), os.path.join(ROOT, "merge"), os.path.join(ROOT, "hooks"))


def cheap_argv(script, args=()):
    """The argv that runs `script`: bin/cheap-lints under CPU_DISK_STAND_IN, any other script as it is."""
    if script != CHEAP:
        return [sys.executable, script, *args]
    return [sys.executable, "-c", CPU_DISK_STAND_IN, CHEAP, *args]


def run_repo(repo, case, script, args=(), body=None, gh=("none", None), extra_env=None):
    """Run `script` with `args` in the existing fixture repo `repo` of `case`. `body` and `gh` as in run_in. `extra_env` is a dict of more
    variables for the run (the CPU load the --diff brake reads). -> (exit code, output lines)."""
    env = git_env(case, gh)
    if body is not None:
        env["PR_BODY"] = body
    env.update(extra_env or {})
    done = subprocess.run(cheap_argv(script, args), cwd=repo, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=120)
    return done.returncode, done.stdout.splitlines()


def cheap_functions():
    """bin/cheap-lints' own functions, run in this process: its source without the closing `sys.exit(main(...))`."""
    with open(CHEAP, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    tree.body = [n for n in tree.body if not (isinstance(n, ast.Expr) and ast.unparse(n).startswith("sys.exit("))]
    names = {"__name__": "cheap_lints", "__file__": CHEAP}
    exec(compile(tree, CHEAP, "exec"), names)
    return names


def run_cheap(text, args=()):
    """Run this checkout's bin/cheap-lints in a fresh fixture repo whose stamp.json is `text`."""
    return run_in(new_case(), text, CHEAP, args)


def copy_cheap(case, hooks):
    """Copy bin/cheap-lints to <case>/copy/bin. With `hooks`, <case>/copy/hooks links to this checkout's hooks/, the one
    folder the copy reads beside itself. Without it, the copy has no hooks/ at all. -> the copy's path."""
    bin_dir = os.path.join(case, "copy", "bin")
    os.makedirs(bin_dir)
    shutil.copy(CHEAP, os.path.join(bin_dir, "cheap-lints"))
    if hooks:
        os.symlink(os.path.join(ROOT, "hooks"), os.path.join(case, "copy", "hooks"), target_is_directory=True)
    return os.path.join(bin_dir, "cheap-lints")


class CheapLints(unittest.TestCase):

    def test_no_ready_checks_exits_two_with_an_unknown_line(self):
        cases = (("no readyChecks key", json.dumps({"merge": {"method": "merge"}}) + "\n"),
                 ("empty readyChecks", config_text([])),
                 ("no stamp.json", None))
        for label, text in cases:
            with self.subTest(case=label):
                rc, lines = run_cheap(text)
                self.assertEqual(rc, 2, "exit %d with %s, want 2: a run with no list proves nothing, so it is never 0" % (rc, label))
                self.assertTrue(any(line.startswith("unknown ") for line in lines), "no `unknown` line with %s: %r" % (label, lines))

    def test_failing_check_exits_one_and_names_it(self):
        rc, lines = run_cheap(config_text(["Pass one", "Fail one"]))
        self.assertEqual(rc, 1, "exit %d with one failing check, want 1" % rc)
        self.assertIn(("fail", "Fail one"), verdicts(lines), "no `fail Fail one` line: %r" % lines)
        self.assertIn(("pass", "Pass one"), verdicts(lines), "the passing check has no `pass Pass one` line: %r" % lines)

    def test_all_passing_exits_zero_with_the_summary_line(self):
        rc, lines = run_cheap(config_text(["Pass one", "Pass two", "other:Other pass"]))
        self.assertEqual(rc, 0, "exit %d with every check passing, want 0" % rc)
        self.assertIn("cheap-lints: 3 of 3 checks pass against origin/main", lines, "no summary line: %r" % lines)

    def test_no_line_matches_the_merge_ready_pass_format(self):
        pattern = merge.ready_line_pattern(merge.READY_PASS_FMT)
        sample = merge.READY_PASS_FMT.format(checks="Pass one, Pass two", sha="b7ef443524")
        self.assertIsNotNone(pattern.search(sample), "control: the pattern misses its own sample line, so the check below proves nothing")
        rc, lines = run_cheap(config_text(["Pass one", "Pass two", "other:Other pass"]))
        self.assertTrue(verdicts(lines), "premise: the run printed no verdict line, so the check below would pass for free: %r" % lines)
        hits = [line for line in lines if pattern.search(line)]
        self.assertEqual(hits, [], "a line matches merge.READY_PASS_FMT, which the merge guard reads as a ready run: %r" % hits)

    def test_qualified_entry_runs_under_its_own_job(self):
        def steps(job):
            return [ws.step_key(st, "name") for st in ws.step_blocks(ws.job_block(WORKFLOW, job))]
        self.assertIn("Other pass", steps("other"), "premise: job other of the fixture has no step Other pass")
        self.assertNotIn("Other pass", steps("checks"), "premise: job checks of the fixture holds the step Other pass")
        rc, lines = run_cheap(config_text(["other:Other pass"]))
        self.assertEqual(rc, 0, "exit %d for other:Other pass, want 0: the step runs under job other" % rc)
        self.assertIn(("pass", "other:Other pass"), verdicts(lines), "no `pass other:Other pass` line: %r" % lines)

    def test_bare_entry_is_a_step_of_job_checks(self):
        rc, lines = run_cheap(config_text(["Other pass"]))
        self.assertEqual(rc, 2, "exit %d for a bare entry that only job other holds, want 2: job checks has no such step" % rc)
        self.assertIn(("unknown", "Other pass"), verdicts(lines), "no `unknown Other pass` line: %r" % lines)

    def test_records_step_without_a_pr_body_is_not_run_and_does_not_fail_the_run(self):
        rc, lines = run_cheap(config_text(["Pass one", RECORDS_STEP]))
        self.assertEqual(rc, 0, "exit %d with no PR body: the records step ran with no body and counted against the run" % rc)
        self.assertFalse([v for v, name in verdicts(lines) if name == RECORDS_STEP and v in ("pass", "fail")],
                         "the records step has a pass or fail line with no PR body, so it ran: %r" % lines)
        self.assertTrue(any(RECORDS_STEP in line and "not run" in line and "PR body" in line for line in lines),
                        "no line says the records step was not run for want of a PR body: %r" % lines)

    def test_records_step_without_a_pr_body_prints_each_owed_rules_checked_line(self):
        """With no PR body, the records step is not run and the owed lines print under its not-run line. The plain run reads the open
        pull request of the branch once, through gh; --diff reads no GitHub at all, even when gh would answer a body.
        A rule file that no commit holds takes no owed line away, and the lines mode's line that names it prints too."""
        for label, args, gh, reason in (("plain, no PR open for the branch", [], ("none", None), "no open pull request for branch"),
                                        ("plain, an uncommitted rule file", [], ("none", None), "no open pull request for branch"),
                                        ("plain, the PR read fails", [], ("fail", None), "(unknown: the open pull request could not be read"),
                                        ("--diff, gh would answer a body", ["--diff", "main"], ("pr", PR_BODY_TEXT), "--diff reads no GitHub")):
            with self.subTest(run=label):
                case = new_case()
                repo = owed_repo(case, head_files=owed_files(OWED_RECORD_CHANGED, OWED_CITES),  # both records change, their sentences do not
                                 diff=["Pass one", RECORDS_STEP])
                _, premise = owed_lines_run(repo, case)
                self.assertEqual(sorted(ascii_text(premise)), sorted(ascii_text(OWED_LINES)),
                                 "premise: the lines mode does not owe both lines for this fixture: %a" % premise)
                if "uncommitted" in label:
                    write_files(repo, [("docs/rules/dirty.md", "- A rule that no commit holds.\n")])
                rc, lines = run_repo(repo, case, CHEAP, args=args, gh=gh)
                not_run = [i for i, line in enumerate(lines) if RECORDS_STEP in line and "not run" in line]
                self.assertTrue(not_run, "no not-run line for the records step with no PR body: %a" % lines)
                self.assertIn(reason, lines[not_run[0]], "the not-run line does not give its reason, %s: %r" % (label, lines[not_run[0]]))
                missing = [line for line in OWED_LINES if line not in lines]
                self.assertEqual(ascii_text(missing), [], "no owed line with no PR body: %a, in %a" % (missing, lines))
                if "uncommitted" in label:
                    self.assertTrue(any("not committed" in line and "docs/rules/dirty.md" in line for line in lines),
                                    "no line names the uncommitted rule file beside the owed lines: %a" % ascii_text(lines))
                self.assertTrue(all(i > not_run[0] for i, line in enumerate(lines) if line in OWED_LINES),
                                "an owed line is not under the not-run line: %a" % lines)
                self.assertEqual(rc, 0, "exit %d with owed lines and no PR body: an owed line must not change the exit" % rc)
                self.assertEqual([v for v in verdicts(lines) if v[0] == "fail"], [], "a fail line with owed lines and no PR body: %a" % lines)
                want = 0 if args else 1
                self.assertEqual(len(gh_calls(case)), want, "gh was read %d times, want %d: the plain run reads the open pull request once, "
                                 "--diff not at all: %r" % (len(gh_calls(case)), want, gh_calls(case)))
        said = io.StringIO()
        with hang_child.silent_child(_nowindow, lambda argv: "lines" in argv) as reached, contextlib.redirect_stdout(said):
            cheap_functions()["print_owed_lines"](_nowindow, ROOT, ROOT, "main")
        self.assertTrue(reached, "scope: the lines probe was not started")
        self.assertIn("not read owed Rules checked lines", said.getvalue(), "a silent lines probe was waited out, not stopped on a hang")

    def test_no_owed_record_prints_no_rules_checked_line(self):  # control: the same fixture with nothing owed prints no such line
        moved = owed_files(OWED_RECORD_CHANGED, OWED_CITES_CHANGED)
        for label, head_files in (("no record changed", ()), ("each record changed with its citing sentence", moved),
                                  ("an uncommitted rule file and no committed line", ())):
            with self.subTest(case=label):
                case = new_case()
                repo = owed_repo(case, head_files=head_files)
                _, premise = owed_lines_run(repo, case)
                self.assertEqual(ascii_text(premise), [], "premise: the lines mode owes lines when %s: %a" % (label, premise))
                if "uncommitted" in label:
                    write_files(repo, [("docs/rules/dirty.md", "- A rule that no commit holds.\n")])
                rc, lines = run_repo(repo, case, CHEAP)
                if "uncommitted" in label:
                    self.assertTrue(any("not committed" in line and "docs/rules/dirty.md" in line for line in lines),
                                    "no line names the uncommitted rule file when no line is owed yet: %a" % ascii_text(lines))
                self.assertEqual(rc, 0, "exit %d when %s, want 0: nothing is owed" % (rc, label))
                self.assertEqual(ascii_text([line for line in lines if line.startswith("Rules checked:")]), [],
                                 "a Rules checked line when %s: %a" % (label, lines))
                self.assertTrue(any(RECORDS_STEP in line and "not run" in line for line in lines),
                                "no not-run line when %s: %a" % (label, lines))

    def test_records_step_with_a_pr_body_runs_and_its_verdict_counts(self):
        """The body the run gets reaches the records step, plain or under --diff: a body passes and an empty body fails. With PR_BODY set,
        no GitHub read runs (gh_calls counts the stand-in's calls), though gh would answer a body that passes."""
        text = config_text([RECORDS_STEP], diff=[RECORDS_STEP])
        for label, args in (("plain", []), ("--diff", ["--diff", "main"])):
            with self.subTest(run=label, body="a non-empty body"):
                case = new_case()
                rc, lines = run_in(case, text, CHEAP, args=args, body="Rules checked: a-record - no change\n", gh=("pr", PR_BODY_TEXT))
                self.assertEqual(rc, 0, "exit %d with a PR body: the body did not reach the records step, so it failed for want of one" % rc)
                self.assertIn(("pass", RECORDS_STEP), verdicts(lines), "no `pass` line for the records step with a PR body: %r" % lines)
                self.assertEqual(gh_calls(case), [], "a GitHub read ran with PR_BODY set: %r" % gh_calls(case))
            with self.subTest(run=label, body="an empty body"):
                case = new_case()
                rc, lines = run_in(case, text, CHEAP, args=args, body="", gh=("pr", PR_BODY_TEXT))
                self.assertEqual(rc, 1, "exit %d with an empty PR body, want 1: an empty body is a body, so the step runs and its FAIL counts" % rc)
                self.assertIn(("fail", RECORDS_STEP), verdicts(lines), "no `fail` line for the records step with an empty PR body: %r" % lines)
                self.assertEqual(gh_calls(case), [], "a GitHub read ran with PR_BODY set to an empty body: %r" % gh_calls(case))

    def test_extra_argument_exits_two_with_an_unknown_line(self):
        rc, lines = run_cheap(config_text(["Pass one"]), args=["main", "extra"])
        self.assertEqual(rc, 2, "exit %d for `main extra`, want 2: a bad call is unknown, never 1" % rc)
        self.assertTrue(any(line.startswith("unknown ") for line in lines), "no `unknown` line for `main extra`: %r" % lines)

    def test_copy_without_hooks_exits_two_with_an_unknown_line_and_no_traceback(self):
        case = new_case()
        script = copy_cheap(case, hooks=False)
        self.assertFalse(os.path.isdir(os.path.join(case, "copy", "hooks")), "premise: the copy has a hooks/ beside it")
        rc, lines = run_in(case, config_text(["Pass one"]), script)
        self.assertEqual(rc, 2, "exit %d for a copy with no hooks/, want 2: the copy cannot run, which is unknown" % rc)
        self.assertTrue(any(line.startswith("unknown cheap-lints:") for line in lines), "no `unknown cheap-lints:` line: %r" % lines)
        self.assertFalse(any("Traceback" in line for line in lines), "a copy with no hooks/ prints a traceback: %r" % lines)

    def test_no_claude_settings_checkout_exits_two_with_an_unknown_line_and_no_traceback(self):
        case = new_case()
        script = copy_cheap(case, hooks=True)
        self.assertFalse(os.path.isdir(os.path.join(case, "copy", "merge")), "premise: the copy has a merge/ beside it")
        self.assertFalse(os.path.isfile(os.path.join(case, "config", "CLAUDE.md")), "premise: the config dir points at a checkout")
        rc, lines = run_in(case, config_text(["Pass one"]), script)
        self.assertEqual(rc, 2, "exit %d with no claude-settings checkout found, want 2: nothing can run, which is unknown" % rc)
        self.assertTrue(any(line.startswith("unknown cheap-lints: no claude-settings checkout found") for line in lines),
                        "no `unknown cheap-lints: no claude-settings checkout found` line: %r" % lines)
        self.assertFalse(any("Traceback" in line for line in lines), "a run with no checkout prints a traceback: %r" % lines)


PR_BODY_TEXT = "Rules checked: a-record - no change\n"  # the body of the open pull request in the RecordsBodyRead cases: a non-empty body passes the stub


class RecordsBodyRead(unittest.TestCase):
    """With PR_BODY unset, bin/cheap-lints reads the body of the open pull request for the checkout's branch, with one gh read, and runs the
    records step on it. PR_BODY, when set, wins and makes no read. With no open pull request, or a read that fails, the step is not run, with
    its reason, and the exit is what it was. Each case's gh is the stand-in of install_gh, so no case reads the network."""

    def test_unset_pr_body_reads_the_open_pull_request_once_and_runs_the_records_step(self):  # red on the old code: the step is not run
        case = new_case()
        repo = make_fixture(case, config_text(["Pass one", RECORDS_STEP]))
        rc, lines = run_repo(repo, case, CHEAP, gh=("pr", PR_BODY_TEXT))
        self.assertIn(("pass", RECORDS_STEP), verdicts(lines),
                      "the records step did not pass on the open pull request's body, so it did not run on one: %r" % lines)
        self.assertEqual(rc, 0, "exit %d with the open pull request's body, want 0: the step ran and passed" % rc)
        self.assertEqual(len(gh_calls(case)), 1, "gh was read %d times for the body, want one: %r" % (len(gh_calls(case)), gh_calls(case)))

    def test_pr_body_set_wins_and_makes_no_gh_read(self):  # control: as today. The open pull request's body is empty here, so a read would fail the step
        case = new_case()
        repo = make_fixture(case, config_text(["Pass one", RECORDS_STEP]))
        rc, lines = run_repo(repo, case, CHEAP, body=PR_BODY_TEXT, gh=("pr", ""))
        self.assertIn(("pass", RECORDS_STEP), verdicts(lines),
                      "the records step did not pass on PR_BODY: PR_BODY did not reach it, or the open pull request's empty body did: %r" % lines)
        self.assertEqual(gh_calls(case), [], "PR_BODY is set, yet gh was read for the body: %r" % gh_calls(case))

    def test_no_open_pull_request_or_a_failed_read_prints_not_run_with_its_reason_and_keeps_the_exit(self):  # control: as today
        for label, gh in (("no open pull request", ("none", None)), ("a read that fails", ("fail", None))):
            with self.subTest(case=label):
                case = new_case()
                repo = make_fixture(case, config_text(["Pass one", RECORDS_STEP]))
                rc, lines = run_repo(repo, case, CHEAP, gh=gh)
                not_run = [line for line in lines if RECORDS_STEP in line and "not run" in line]
                self.assertTrue(not_run, "no not-run line for the records step with %s: %r" % (label, lines))
                self.assertRegex(not_run[0], r"not run .*: \S", "the not-run line for %s names no reason: %r" % (label, not_run[0]))
                if gh[0] == "fail":  # a read that failed is unknown, never taken for an absent pull request
                    self.assertIn("(unknown: ", not_run[0], "the not-run line for a read that fails does not say unknown: %r" % not_run[0])
                else:
                    self.assertNotIn("unknown", not_run[0], "the not-run line for %s says unknown, though no read failed: %r" % (label, not_run[0]))
                self.assertFalse([v for v in verdicts(lines) if v[1] == RECORDS_STEP], "the records step has a verdict line with %s, so it ran: %r" % (label, lines))
                self.assertEqual(rc, 0, "exit %d with %s: the records step is not counted, so want 0" % (rc, label))
        repo = make_fixture(new_case(), config_text(["Pass one", RECORDS_STEP]))  # on a branch, so the gh read is reached
        with hang_child.silent_child(_nowindow, lambda argv: argv[1:3] == ["pr", "list"], '[{"body": "x"}]') as reached:
            body, why = cheap_functions()["open_pr_body"](_nowindow, repo)
        self.assertTrue(reached, "scope: no `gh pr list` start was picked")
        self.assertTrue(body is None, "a silent `gh pr list` was waited out, not stopped on a hang")
        self.assertIn("unknown: the open pull request could not be read", why)

    def test_a_git_that_cannot_start_for_the_branch_read_is_unknown_and_not_a_detached_head(self):  # red on the old code: the branch read takes the error for a detached HEAD
        """The branch read of open_pr_body is one git start. When git cannot start, the not-run line says unknown and never a detached HEAD, and
        gh is not read. The stand-in makes that one start raise (every other call is the tool's own), then runs bin/cheap-lints as CPU_DISK_STAND_IN does."""
        stand_in = (
            "import sys\n"
            "sys.path.insert(0, %r)\n"
            "import _nowindow\n"
            "_real_run = _nowindow.run\n"
            "def _run(argv, *a, **kw):\n"
            "    if list(argv)[:3] == ['git', 'branch', '--show-current']:\n"
            "        raise FileNotFoundError(2, 'git cannot be started')\n"
            "    return _real_run(argv, *a, **kw)\n"
            "_nowindow.run = _run\n"
            "exec(compile(%r, 'cpu_disk_stand_in', 'exec'))\n"
        ) % (os.path.join(ROOT, "hooks"), CPU_DISK_STAND_IN)
        case = new_case()
        repo = make_fixture(case, config_text(["Pass one", RECORDS_STEP]))
        done = subprocess.run([sys.executable, "-c", stand_in, CHEAP], cwd=repo, env=git_env(case, ("pr", PR_BODY_TEXT)), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=120)
        lines = done.stdout.splitlines()
        not_run = [line for line in lines if RECORDS_STEP in line and "not run" in line]
        self.assertTrue(not_run, "no not-run line for the records step when git cannot start: %r" % lines)
        self.assertNotIn("detached HEAD", not_run[0], "a git that cannot start reads as a detached HEAD: %r" % not_run[0])
        self.assertIn("(unknown: ", not_run[0], "the not-run line for a git that cannot start does not say unknown: %r" % not_run[0])
        self.assertEqual(gh_calls(case), [], "gh was read after git could not start the branch read: %r" % gh_calls(case))
        with hang_child.silent_child(_nowindow, lambda argv: "--show-current" in argv) as reached:
            body, why = cheap_functions()["open_pr_body"](_nowindow, repo)
        self.assertTrue(reached, "scope: no `git branch --show-current` start was picked")
        self.assertTrue(body is None and why.startswith("unknown: git could not be run"),
                        "a silent branch read was not stopped on a hang and read as unknown: %r" % why)


DIFF_READY = ["Pass one", "Pass two", "Fail one", "other:Other pass"]  # merge.readyChecks of the diff cases; Fail one is the row --diff must skip
DIFF_ROWS = ["Pass two", "other:Other pass"]  # the rows --diff runs in the same cases (the rest of DIFF_READY is its readyDiffSkip): passing rows


class DiffFlag(unittest.TestCase):
    """`bin/cheap-lints --diff <base>` runs the readyChecks rows that merge.readyDiffSkip does not name, through the same pre_ready_rows path as the plain form.
    The cases check which rows a diff run executes, its exit code and its unknown lines: a run of zero rows is unknown, a name
    outside readyChecks is refused, and a named row that fails exits 1. The plain-form control runs every readyChecks row. A plain
    run whose only row is scoped out is unknown too."""

    @staticmethod
    def rows_ran(lines):
        """-> the verdicts of named checks. The run's own `unknown cheap-lints` lines (`cheap-lints:`, `cheap-lints --diff:`) are no check, so they are left out."""
        return [v for v in verdicts(lines) if not v[1].startswith("cheap-lints")]

    def test_diff_runs_exactly_the_named_rows(self):
        case = new_case()
        repo = make_fixture(case, config_text(DIFF_READY, diff=DIFF_ROWS))
        _, plain_lines = run_repo(repo, case, CHEAP)
        self.assertIn(("fail", "Fail one"), verdicts(plain_lines),
                      "premise: the plain form does not run Fail one, so a pass under --diff proves nothing: %r" % plain_lines)
        rc, lines = run_repo(repo, case, CHEAP, args=["--diff", "main"])
        self.assertEqual(sorted(verdicts(lines)), sorted(("pass", name) for name in DIFF_ROWS),
                         "--diff main did not run exactly the --diff rows: %r" % lines)
        self.assertEqual(rc, 0, "exit %d for --diff main with only passing rows, want 0: a row the skip map names ran" % rc)
        self.assertIn("cheap-lints --diff: 2 of 2 checks pass against origin/main", lines, "no --diff summary line: %r" % lines)

    def test_diff_runs_every_diff_row_of_the_repo_and_holds_the_new_checks(self):
        """The rows of a --diff run are the repo's own: merge.ready_diff_rows of its stamp, read at test time. The stamp holds the new checks.
        A fixture workflow holds each row as a step in the job its prefix names (`checks-3:` is job checks-3,
        a row with no prefix is job checks), each passing (the records step needs the PR body), so the run names each row it
        reads and no other. Red on a stamp that drops one of the new rows: the premise fails, named."""
        new_rows = ("Glossary homes and avoided names", "checks-9:Cost line pins", CODE_CHECK, RECORDS_STEP, "checks-9:Decisions on a concept page", TIME_PINNED)
        rows = real_diff_rows()
        for name in new_rows:
            self.assertIn(name, rows, "the stamp's --diff rows (readyChecks less readyDiffSkip) do not hold %r: a --diff run cannot run that check" % name)
        jobs = {}
        for name in rows:
            job, sep, bare = name.partition(":")
            if not sep:
                job, bare = "checks", name
            stub = "import os, sys; sys.exit(0 if os.environ.get('PR_BODY') else 1)" if bare == RECORDS_STEP else "print('ok')"
            jobs[job] = jobs.get(job, "") + "      - name: %s\n        run: python3 -c \"%s\"\n" % (bare, stub)
        workflow = "name: diff rows fixture\non: push\njobs:\n" + "".join(
            "  %s:\n    runs-on: ubuntu-latest\n    steps:\n%s" % (job, steps) for job, steps in jobs.items())
        case = new_case()
        repo = make_fixture(case, config_text(rows), workflow=workflow)
        rc, lines = run_repo(repo, case, CHEAP, args=["--diff", "main"], body="Rules checked: a-record - no change\n")
        self.assertEqual(sorted(self.rows_ran(lines)), sorted(("pass", name) for name in rows),
                         "--diff main did not run exactly the stamp's --diff rows, each passing: %r" % lines)
        self.assertEqual(rc, 0, "exit %d for --diff main with every stamp row passing, want 0" % rc)

    def test_diff_whose_list_does_not_name_the_records_step_prints_no_not_run_line_and_reads_no_gh(self):  # red on the old code: --diff prints the not-run line for any list
        case = new_case()
        repo = make_fixture(case, config_text(["Pass one", "Pass two"], diff=["Pass two"]))
        rc, lines = run_repo(repo, case, CHEAP, args=["--diff", "main"], gh=("pr", PR_BODY_TEXT))
        self.assertIn(("pass", "Pass two"), verdicts(lines), "premise: the named row did not pass under --diff: %r" % lines)
        self.assertEqual([line for line in lines if line.startswith("not run ")], [],
                         "--diff prints a not-run line for a list that does not name the records step: %r" % lines)
        self.assertEqual(gh_calls(case), [], "--diff read gh for a list that does not name the records step: %r" % gh_calls(case))
        self.assertEqual(rc, 0, "exit %d for --diff with its one named row passing, want 0: %r" % (rc, lines))

    def test_diff_with_no_readyDiffSkip_runs_every_readyChecks_row_and_a_full_skip_map_is_unknown(self):
        """No merge.readyDiffSkip: the --diff run is every readyChecks row, Fail one included, so it exits 1. A skip map that names
        every row leaves no row to run: unknown, exit 2, never a pass."""
        with self.subTest(case="no readyDiffSkip key"):
            rc, lines = run_cheap(config_text(DIFF_READY), args=["--diff", "main"])
            self.assertEqual(sorted(self.rows_ran(lines)), sorted([("pass", "Pass one"), ("pass", "Pass two"), ("fail", "Fail one"), ("pass", "other:Other pass")]),
                             "--diff with no skip key did not run every readyChecks row: %r" % lines)
            self.assertEqual(rc, 1, "exit %d for --diff with no skip key and Fail one, want 1" % rc)
        with self.subTest(case="a skip map naming every row"):
            rc, lines = run_cheap(config_text(DIFF_READY, diff=[]), args=["--diff", "main"])
            self.assertEqual(rc, 2, "exit %d for --diff with every row skipped, want 2: a run with no row proves nothing" % rc)
            self.assertTrue(any(line.startswith("unknown cheap-lints: no row left to run") for line in lines),
                            "no `unknown cheap-lints: no row left to run` line: %r" % lines)
            self.assertEqual(self.rows_ran(lines), [], "--diff with every row skipped ran rows: %r" % lines)

    def test_diff_makes_no_github_read_whatever_gh_would_answer(self):
        """--diff makes no GitHub read: with PR_BODY set or unset, and whatever gh would answer (a body, no open pull request, a failed
        read), gh is never called. The list names the records step, the one step that could read the open pull request."""
        text = config_text(["Pass one", RECORDS_STEP])
        for body in (None, PR_BODY_TEXT):
            for gh in (("pr", PR_BODY_TEXT), ("none", None), ("fail", None)):
                with self.subTest(PR_BODY="set" if body is not None else "unset", gh=gh[0]):
                    case = new_case()
                    run_repo(make_fixture(case, text), case, CHEAP, args=["--diff", "main"], body=body, gh=gh)
                    self.assertEqual(gh_calls(case), [], "--diff read GitHub: %r" % gh_calls(case))

    def test_a_row_that_only_contains_the_records_step_name_is_not_the_records_step(self):
        """The records step is matched by its exact name. A row `RECORDS_STEP (copy)` neither reads the open pull request nor prints the
        not-run line."""
        case = new_case()
        repo = make_fixture(case, config_text(["Pass one", RECORDS_STEP + " (copy)"]))
        rc, lines = run_repo(repo, case, CHEAP, gh=("pr", PR_BODY_TEXT))
        self.assertEqual(gh_calls(case), [], "a row that only contains the records step's name read the open pull request: %r" % gh_calls(case))
        self.assertEqual([line for line in lines if line.startswith("not run ")], [],
                         "a row that only contains the records step's name printed a not-run line: %r" % lines)

    def test_diff_without_a_base_is_a_usage_error(self):
        rc, lines = run_cheap(config_text(["Pass one", "Pass two"], diff=["Pass two"]), args=["--diff"])
        self.assertEqual(rc, 2, "exit %d for --diff with no base, want 2: a bad call is unknown, never 0 or 1" % rc)
        self.assertTrue(any(line.startswith("unknown cheap-lints: usage:") and "--diff <base>" in line for line in lines),
                        "no usage line naming `--diff <base>`: %r" % lines)
        self.assertEqual(self.rows_ran(lines), [], "--diff with no base ran rows: %r" % lines)

    def test_malformed_readyDiffSkip_is_refused_by_the_shape_check(self):
        for label, skip in (("a string, not a map", "Pass two"), ("a list, not a map", ["Pass two"]), ("an empty map", {}),
                            ("a reason that is blank", {"Pass two": " "}), ("a reason that is not a string", {"Pass two": 1})):
            with self.subTest(case=label):
                rc, lines = run_cheap(config_text(DIFF_READY, skip=skip), args=["--diff", "main"])
                self.assertEqual(rc, 2, "exit %d for a readyDiffSkip that is %s, want 2: the shape check refuses it, which is unknown" % (rc, label))
                self.assertTrue(any(line.startswith("unknown cheap-lints:") and "merge.readyDiffSkip is not valid" in line for line in lines),
                                "no `unknown cheap-lints:` line with the shape check's refusal for %s: %r" % (label, lines))
                self.assertEqual(self.rows_ran(lines), [], "%s ran rows: %r" % (label, lines))
                self.assertFalse(any("Traceback" in line for line in lines), "%s prints a traceback: %r" % (label, lines))

    def test_diff_that_runs_zero_rows_is_unknown_and_never_passes(self):
        """readyChecks lists the records step alone, and readyDiffSkip names that row. With every row skipped and no PR body, no row is
        left: the run is unknown, never a pass. The shape check passes first, because the row is listed, so the empty-row refusal
        is what stops the run."""
        rc, lines = run_cheap(config_text([RECORDS_STEP], skip={RECORDS_STEP: DIFF_SKIP_REASON}), args=["--diff", "main"])
        self.assertFalse(any("merge.readyDiffSkip is not valid" in line for line in lines),
                         "the shape check refused readyDiffSkip, so the empty-row refusal never ran: %r" % lines)
        self.assertEqual(rc, 2, "exit %d for --diff with every row skipped, want 2: zero rows read as a pass" % rc)
        self.assertTrue(any(line.startswith("unknown cheap-lints: no row left to run") for line in lines),
                        "no `unknown cheap-lints: no row left to run` line: %r" % lines)
        self.assertEqual(self.rows_ran(lines), [], "--diff with every row skipped ran rows: %r" % lines)
        self.assertFalse(any(" 0 of 0 checks pass" in line for line in lines), "--diff with zero rows printed a pass summary: %r" % lines)

    def test_diff_refuses_a_readyDiffSkip_name_that_readyChecks_does_not_list(self):
        """Pass two is a step of the workflow but no readyChecks row, so --diff refuses the skip map and runs no row."""
        rc, lines = run_cheap(config_text(["Pass one", "Fail one", "other:Other pass"], skip={"Pass two": DIFF_SKIP_REASON}), args=["--diff", "main"])
        self.assertEqual(rc, 2, "exit %d for a readyDiffSkip name that readyChecks does not list, want 2: the shape check refuses it, which is unknown" % rc)
        self.assertTrue(any(line.startswith("unknown cheap-lints:") and "readyDiffSkip" in line for line in lines),
                        "no `unknown cheap-lints:` line naming readyDiffSkip: %r" % lines)
        self.assertEqual(self.rows_ran(lines), [], "--diff ran a row that readyChecks does not list: %r" % lines)

    def test_diff_exits_one_when_a_named_row_fails(self):
        rc, lines = run_cheap(config_text(DIFF_READY, diff=["Fail one"]), args=["--diff", "main"])
        self.assertIn(("fail", "Fail one"), verdicts(lines), "--diff did not run the named failing row as a fail: %r" % lines)
        self.assertEqual(rc, 1, "exit %d for --diff with a named row that fails, want 1" % rc)

    def test_diff_over_the_cpu_limit_runs_no_row_and_exits_two(self):
        """The brake's own reading: at or over the CPU limit, --diff runs no row, prints its unknown line and exits 2, since the draft
        run on GitHub runs the rows. The load stand-in reads 5.0 per CPU against a limit of 4.0. The list names the records step and gh
        would answer a body, yet the brake refuses before any read, so gh is not called. A cloud session is named as one, and its line
        says that a push alone starts no CI run; a local line says neither."""
        for remote, host, needs_pr in (("", "the Mac", False), ("true", "this cloud session", True)):
            with self.subTest(remote=remote):
                case = new_case()
                repo = make_fixture(case, config_text(DIFF_READY + [RECORDS_STEP], diff=DIFF_ROWS + [RECORDS_STEP]))
                rc, lines = run_repo(repo, case, CHEAP, args=["--diff", "main"], gh=("pr", PR_BODY_TEXT),
                                     extra_env={"CHEAP_LOAD": "5.0", "CLAUDE_CODE_REMOTE": remote})
                self.assertEqual(rc, 2, "exit %d for --diff over the CPU limit, want 2: a busy machine must not read as a pass" % rc)
                self.assertEqual(self.rows_ran(lines), [], "--diff over the CPU limit ran rows: %r" % lines)
                opening = "unknown cheap-lints --diff: %s is over the load brake's limit" % host
                busy = [line for line in lines if line.startswith(opening)]
                self.assertEqual(len(busy), 1, "not one `%s` line: %r" % (opening, lines))
                self.assertEqual("open pull request" in busy[0], needs_pr,
                                 "the open pull request words are wrong for CLAUDE_CODE_REMOTE=%r: %r" % (remote, busy[0]))
                self.assertEqual(gh_calls(case), [], "--diff over the CPU limit read GitHub: %r" % gh_calls(case))

    def test_diff_under_the_cpu_limit_runs_its_rows(self):  # the control: the same fixture at a quiet load runs its rows
        case = new_case()
        repo = make_fixture(case, config_text(DIFF_READY, diff=DIFF_ROWS))
        rc, lines = run_repo(repo, case, CHEAP, args=["--diff", "main"], extra_env={"CHEAP_LOAD": "0.5"})
        self.assertEqual(sorted(self.rows_ran(lines)), sorted(("pass", name) for name in DIFF_ROWS),
                         "--diff under the CPU limit did not run its rows: %r" % lines)
        self.assertEqual(rc, 0, "exit %d for --diff under the CPU limit with only passing rows, want 0" % rc)

    def test_plain_form_still_runs_every_readyChecks_row(self):  # control: the plain form ignores readyDiffSkip
        rc, lines = run_cheap(config_text(DIFF_READY, diff=DIFF_ROWS))
        self.assertEqual(sorted(verdicts(lines)), sorted([("pass", "Pass one"), ("pass", "Pass two"), ("fail", "Fail one"), ("pass", "other:Other pass")]),
                         "the plain form did not run every readyChecks row: %r" % lines)
        self.assertEqual(rc, 1, "exit %d for the plain form with Fail one, want 1" % rc)

    def test_plain_form_whose_only_row_is_scoped_out_is_unknown_and_never_passes(self):
        """The green control is test_records_step_with_a_pr_body_runs_and_its_verdict_counts: the same one-row list with a body passes.
        With no PR body the records step is scoped out, no row is left, and the plain form is unknown too."""
        rc, lines = run_cheap(config_text([RECORDS_STEP]))
        self.assertTrue(any(RECORDS_STEP in line and "not run" in line and "PR body" in line for line in lines),
                        "premise: no `not run` line for the records step, so the scoped-out path did not run: %r" % lines)
        self.assertEqual(rc, 2, "exit %d for the plain form whose only row is scoped out, want 2: zero rows read as a pass" % rc)
        self.assertTrue(any(line.startswith("unknown cheap-lints: no row left to run") for line in lines),
                        "no `unknown cheap-lints: no row left to run` line: %r" % lines)
        self.assertEqual(self.rows_ran(lines), [], "the plain form whose only row is scoped out ran rows: %r" % lines)
        self.assertFalse(any(" 0 of 0 checks pass" in line for line in lines), "the plain form with zero rows printed a pass summary: %r" % lines)


def fixture_git(repo, case, *args):
    """A git command in the fixture repo `repo` -> its stdout, stripped. The identity is on the command: a fixture reads no global config."""
    done = subprocess.run(["git", "-c", "user.name=cheap", "-c", "user.email=cheap@example.invalid", *args], cwd=repo, env=git_env(case),
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, (args, done.stdout, done.stderr)
    return done.stdout.strip()


def write_files(repo, names):
    """Write each of `names` in the fixture repo `repo`. An entry is a name, whose text is its own name, or a (name, text) pair.
    A name with folders in it gets them."""
    for entry in names:
        name, text = entry if isinstance(entry, tuple) else (entry, entry + "\n")
        path = os.path.join(repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def make_change(case, checks, breaking=True, origin=True, base_files=(), tip=None, head_files=(), diff=NO_KEY, workflow=PROBE_WORKFLOW):
    """A repo at <case>/repo: a base commit holding PROBE_WORKFLOW, the stamp for `checks` (and `diff`, when given, as the rows --diff runs) and `base_files`, then a head commit on it. The head
    writes `head_files` (as base_files does) and adds BROKEN when `breaking`, else note.txt, so its tree differs from the base's. With `origin`,
    origin/main names the base commit: a ref of this repo, with no remote. `tip` = (remove, add) makes origin/main name a commit T cut from the
    base instead: T removes and adds those files, so the checkout is behind the tip and the merge base of HEAD and origin/main is the base commit.
    -> (repo, the base commit's full sha, recorded as the commit is made)."""
    repo = make_fixture(case, config_text(checks, diff=diff), workflow=workflow.replace("__PROBE__", to_python_literal_path(os.path.join(case, "probe.log"))))
    write_files(repo, base_files)
    fixture_git(repo, case, "add", "-A")
    fixture_git(repo, case, "commit", "-q", "-m", "base")
    base = fixture_git(repo, case, "rev-parse", "HEAD")
    target = base
    if tip is not None:
        remove, add = tip
        fixture_git(repo, case, "switch", "-q", "-c", "tip-side")
        for name in remove:
            fixture_git(repo, case, "rm", "-q", name)
        write_files(repo, add)
        fixture_git(repo, case, "add", "-A")
        fixture_git(repo, case, "commit", "-q", "-m", "tip")
        target = fixture_git(repo, case, "rev-parse", "HEAD")
        fixture_git(repo, case, "switch", "-q", "-")
    write_files(repo, head_files)
    with open(os.path.join(repo, "BROKEN" if breaking else "note.txt"), "w", encoding="utf-8") as f:
        f.write("this change\n")
    fixture_git(repo, case, "add", "-A")
    fixture_git(repo, case, "commit", "-q", "-m", "change")
    if origin:
        fixture_git(repo, case, "update-ref", "refs/remotes/origin/main", target)
    return repo, base


def owed_files(record_text, cites):
    """The texted files of an owed fixture: each record of OWED_SLUGS holds `record_text`, and CLAUDE.md holds the `cites` lines."""
    return [("docs/decisions/%s.md" % slug, record_text) for slug in OWED_SLUGS] + [("CLAUDE.md", "\n\n".join(cites) + "\n")]


def owed_repo(case, head_files=(), diff=NO_KEY):
    """The repo at <case>/repo of an owed case: origin/main holds the base texts of owed_files, and the head commit on it writes `head_files`.
    `diff` is the list of rows a --diff run runs (config_text). -> the repo's path."""
    return make_change(case, ["Pass one", RECORDS_STEP], breaking=False, base_files=owed_files(OWED_RECORD, OWED_CITES), head_files=head_files,
                       diff=diff)[0]


def owed_lines_run(repo, case):
    """-> (exit code, output lines) of `compliance_probes.py lines <repo> --base origin/main`: the probe that owes the lines, run on the fixture."""
    done = subprocess.run([sys.executable, PROBES, "lines", repo, "--base", "origin/main"], env=git_env(case), stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=120)
    return done.returncode, done.stdout.splitlines()


def ascii_text(lines):
    """The lines with each non-ASCII character escaped. A failure message built from them is ASCII on any console, and a red run's
    output decodes whatever the console's encoding is."""
    return [line.encode("ascii", "backslashreplace").decode("ascii") for line in lines]


def cheap_in(repo, case, args=()):
    """Run this checkout's bin/cheap-lints in the fixture repo `repo` of `case`. -> (exit code, output lines)."""
    return run_repo(repo, case, CHEAP, args)


def runs_of(case, step):
    """-> the folder of each run of `step` that the probe of `case` logged, oldest first. A run that the step cache answered logs none."""
    try:
        with open(os.path.join(case, "probe.log"), encoding="utf-8") as f:
            rows = [line.rstrip("\n").split("\t", 1) for line in f if line.strip()]
    except FileNotFoundError:
        return []
    return [folder for name, folder in rows if name == step]


def base_runs(case, step, repo):
    """-> the folders outside the checkout `repo` where `step` ran: each is a copy of the base commit."""
    here = os.path.realpath(repo)
    return [folder for folder in runs_of(case, step) if os.path.realpath(folder) != here]


def phrase_after(lines, verdict, name):
    """-> the text after `<verdict> <name> (` on the line that opens so, or None when no line does."""
    opening = "%s %s (" % (verdict, name)
    return next((line[len(opening):] for line in lines if line.startswith(opening)), None)


# One step that passes only when the row compares with main, as a pull request into main does.
BASE_REF_WORKFLOW = """\
name: cheap-lints base name fixture
on: push
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - name: Reads main
        run: python3 -c "import os, sys; sys.exit(os.environ.get('GITHUB_BASE_REF') != 'main')"
"""

PASSES_ON_BASE = r"passes on ([0-9a-f]{9}): this change broke it\): .+"  # the sha form is the base commit's first nine hex digits
ALSO_FAILS_ON_BASE = r"also fails on ([0-9a-f]{9})\): .+"
BASE_NOT_READ = r"base not read: .+?\): .+"


# THE CPU WAIT AND THE DISK FLOOR, STOOD IN (owner, 22:05 CST Dec 6 2026; decision machine-load-brake). The full run waits for the CPU as
# the caller `lint`; `--diff` is the fast lane and waits for nothing, but refuses at a full disk (merge.refuse_full_disk) before any
# row runs. The launcher records each wait and each pre_ready_rows call into a file, and each floor read too, so a case reads what the
# command did without running any real check. The floor's stand-in is `clear` (it returns) or `full` (it raises a refusal).
CHEAP_LAUNCHER = (
    "import os, runpy, sys\n"
    "from unittest import mock\n"
    "for _p in (%r, %r, %r):\n"
    "    sys.path.insert(0, _p)\n"
    "import cpu_wait, guard_load_brake, merge\n"
    "def _log(path, text):\n"
    "    with open(path, 'a', encoding='utf-8') as f:\n"
    "        f.write(text + '\\n')\n"
    "class _Rec(cpu_wait.Recorder):\n"
    "    def __call__(self, caller, *args, **kwargs):\n"
    "        _log(%r, caller)\n"
    "        return super().__call__(caller, *args, **kwargs)\n"
    "def _rows(top, n, base, checks, pre, body=None):\n"
    "    _log(%r, 'pre_ready_rows')\n"
    "    return [('pass', c, '') for c in checks], ('pass', [], [])\n"
    "def _floor(*args, **kwargs):\n"
    "    _log(%r, 'refuse_full_disk')\n"
    "    %s\n"
    "_judged = guard_load_brake.judge_cpu\n"
    "def _judge(per_cpu, caller, platform=None):\n"
    "    _log(%r, caller)\n"
    "    return _judged(per_cpu, caller, platform)\n"
    "guard_load_brake.judge_cpu = _judge\n"
    "mock.patch.object(guard_load_brake, 'wait_for_cpu', _Rec()).start()\n"
    + LOAD_STAND_IN +
    "mock.patch.object(merge, 'pre_ready_rows', _rows).start()\n"
    "mock.patch.object(merge, 'refuse_full_disk', _floor).start()\n"
    "sys.argv = sys.argv[1:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)
FLOOR_CLEAR = "return None"
FLOOR_FULL = "raise merge.Stop('the disk is full: the stand-in floor')"


class CpuWaitAndDiskFloor(unittest.TestCase):
    """The full cheap-lints waits once for the CPU as `lint`. `--diff` waits for nothing (the fast lane) and refuses at a full disk
    before any row runs. Each case runs bin/cheap-lints under CHEAP_LAUNCHER: its waits, its pre_ready_rows calls and its floor
    reads are the files the launcher writes."""

    def run_launched(self, args, floor, load=None):
        """bin/cheap-lints with `args` in a fixture repo, under CHEAP_LAUNCHER with the floor `floor` (FLOOR_CLEAR or FLOOR_FULL) and the
        5-minute load per CPU `load` (LOAD_STAND_IN's CHEAP_LOAD; None keeps its quiet default). -> (exit code, output lines, the rows
        calls, the waits, the floor reads). The caller of each CPU judge the run made is left in self.judged."""
        case = new_case()
        repo = make_fixture(case, config_text(DIFF_READY, diff=DIFF_ROWS))
        waits, rows, floors, judges = (os.path.join(case, name) for name in ("waits.txt", "rows.txt", "floors.txt", "judges.txt"))
        launcher = CHEAP_LAUNCHER % (os.path.join(ROOT, "testing"), os.path.join(ROOT, "merge"), os.path.join(ROOT, "hooks"),
                                     waits, rows, floors, floor, judges)
        env = dict(git_env(case), **({} if load is None else {"CHEAP_LOAD": str(load)}))
        done = subprocess.run([sys.executable, "-c", launcher, CHEAP, *args], cwd=repo, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=120)

        def read(path):
            if not os.path.exists(path):
                return []
            with open(path, encoding="utf-8") as f:
                return [line.strip() for line in f if line.strip()]
        self.judged = read(judges)
        return done.returncode, done.stdout.splitlines(), read(rows), read(waits), read(floors)

    def test_the_full_run_waits_once_for_the_cpu_as_lint(self):  # red on the old code: the full run makes no CPU wait
        rc, lines, rows, waits, floors = self.run_launched(["main"], FLOOR_CLEAR)
        self.assertEqual(waits, ["lint"], "the full cheap-lints did not wait once for the CPU as lint: %r\n%r" % (waits, lines))

    def test_diff_waits_for_no_cpu(self):  # the control: the fast lane makes no CPU wait
        rc, lines, rows, waits, floors = self.run_launched(["--diff", "main"], FLOOR_CLEAR)
        self.assertEqual(waits, [], "cheap-lints --diff waited for the CPU: %r" % waits)

    def test_diff_at_a_clear_disk_reads_the_floor_once_and_runs_its_rows(self):  # red on the old code: no floor read; the rows run
        rc, lines, rows, waits, floors = self.run_launched(["--diff", "main"], FLOOR_CLEAR)
        self.assertEqual(floors, ["refuse_full_disk"], "cheap-lints --diff did not read the disk floor once: %r" % floors)
        self.assertEqual(rows, ["pre_ready_rows"], "cheap-lints --diff at a clear disk did not run its rows once: %r" % rows)
        self.assertEqual(rc, 0, "cheap-lints --diff at a clear disk exit %d, want 0: %r" % (rc, lines))

    def test_diff_at_a_full_disk_refuses_before_any_row(self):  # red on the old code: --diff reads no disk floor and runs its rows
        rc, lines, rows, waits, floors = self.run_launched(["--diff", "main"], FLOOR_FULL)
        self.assertEqual(rows, [], "cheap-lints --diff ran rows at a full disk: %r" % rows)
        self.assertEqual(rc, 2, "cheap-lints --diff at a full disk exit %d, want 2 (unknown, the checkout is not read): %r" % (rc, lines))
        self.assertTrue(any("disk" in line for line in lines), "the refusal does not name the disk: %r" % lines)

    def test_diff_reads_its_cpu_word_as_the_ready_rows_caller(self):  # red on the old code: --diff judges the CPU as lint
        self.run_launched(["--diff", "main"], FLOOR_CLEAR, load=0.5)
        self.assertEqual(self.judged, ["ready-rows"], "cheap-lints --diff judged the CPU as caller %r, not the ready-rows caller its word comes from: %r" % (self.judged, self.judged))

    def test_diff_at_a_busy_cpu_runs_no_row_and_waits_for_no_cpu(self):  # control: green on the old code, which refuses at a busy CPU
        rc, lines, rows, waits, floors = self.run_launched(["--diff", "main"], FLOOR_CLEAR, load=9.0)
        self.assertEqual(rows, [], "cheap-lints --diff ran rows at a busy CPU: %r" % rows)
        self.assertEqual(waits, [], "cheap-lints --diff waited for the CPU at a busy load: %r" % waits)
        self.assertEqual(rc, 2, "cheap-lints --diff at a busy CPU exit %d, want 2: %r" % (rc, lines))
        self.assertTrue(any(line.startswith("unknown cheap-lints --diff:") for line in lines), "the busy refusal does not name the --diff run: %r" % lines)


class BaseRun(unittest.TestCase):
    """The base read of a failing check (bin/cheap-lints through merge.pre_ready_rows). A check that FAILs on the checkout runs once in a copy of
    the merge base of HEAD and origin/main. Its row then says `passes on <sha9>: this change broke it`, `also fails on <sha9>`, or `base not read: <reason>`. Every
    such row stays `fail`, and the run exits 1. A check that passes on the checkout runs no copy. Each case counts the probe's runs."""

    def test_passes_on_base_names_the_base_and_says_this_change_broke_it(self):
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks on change"])
        rc, lines = cheap_in(repo, case)
        copies = base_runs(case, "Breaks on change", repo)
        self.assertEqual(len(copies), 1, "the check that fails on the checkout ran in a copy of the base %d times, want once: %r" % (len(copies), lines))
        rest = phrase_after(lines, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %r" % lines)
        match = re.match(PASSES_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `passes on <sha9>: this change broke it`: %r" % rest)
        self.assertEqual(match.group(1), base[:9], "the row names %s as the base, not the base commit %s" % (match.group(1), base[:9]))
        self.assertEqual(rc, 1, "exit %d with the check failing on the checkout, want 1: a base pass lifts nothing" % rc)

    def test_also_fails_on_base_says_so_and_still_exits_one(self):
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks everywhere"], breaking=False)
        rc, lines = cheap_in(repo, case)
        copies = base_runs(case, "Breaks everywhere", repo)
        self.assertEqual(len(copies), 1, "the check that fails on both ran in a copy of the base %d times, want once: %r" % (len(copies), lines))
        rest = phrase_after(lines, "fail", "Breaks everywhere")
        self.assertIsNotNone(rest, "no `fail Breaks everywhere (` line, so the row names no base: %r" % lines)
        match = re.match(ALSO_FAILS_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `also fails on <sha9>`: %r" % rest)
        self.assertEqual(match.group(1), base[:9], "the row names %s as the base, not the base commit %s" % (match.group(1), base[:9]))
        self.assertEqual(rc, 1, "exit %d when the base fails too, want 1: a base fail never turns the row into a pass" % rc)

    def test_a_passing_check_runs_no_copy_of_the_base(self):
        """The green control: a check that passes on the checkout is never read against the base, so no copy runs."""
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks on change"], breaking=False)
        rc, lines = cheap_in(repo, case)
        self.assertEqual(len(runs_of(case, "Breaks on change")), 1, "premise: the checkout did not run the passing check once: %r" % lines)
        self.assertTrue(any(line.startswith("pass Breaks on change") for line in lines), "premise: no `pass Breaks on change` line: %r" % lines)
        self.assertEqual(base_runs(case, "Breaks on change", repo), [], "a passing check ran in a copy of the base")
        self.assertEqual(rc, 0, "exit %d with every check passing, want 0" % rc)

    def test_base_not_read_when_origin_main_is_absent(self):
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks on change"], origin=False)
        rc, lines = cheap_in(repo, case)
        self.assertTrue(any(line.startswith("fail Breaks on change") for line in lines), "premise: the checkout's run did not FAIL the check: %r" % lines)
        rest = phrase_after(lines, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %r" % lines)
        self.assertRegex(rest, BASE_NOT_READ, "a check with no origin/main names no reason it could not read the base: %r" % rest)
        self.assertEqual(rc, 1, "exit %d with the check failing and the base unread, want 1, not 2: the failure is still a failure" % rc)

    def test_a_commit_id_on_origin_main_compares_with_main(self):
        """A base that is a commit on origin/main, not its tip, with or without `origin/`: the rows run against main, and one line
        beside the summary says so. The control: `main` in the same fixture runs the row and passes."""
        case = new_case()
        repo, base = make_change(case, ["Reads main"], breaking=False, tip=((), ("later.txt",)), workflow=BASE_REF_WORKFLOW)
        rc, lines = cheap_in(repo, case, args=["--diff", "main"])
        self.assertEqual((rc, DiffFlag.rows_ran(lines)), (0, [("pass", "Reads main")]), "premise: --diff main did not pass: %r" % lines)
        for args in (["--diff", base], [base], ["--diff", "origin/" + base], ["origin/" + base]):
            with self.subTest(args=" ".join(args).replace(base, "<commit id>")):
                rc, lines = cheap_in(repo, case, args=args)
                self.assertEqual(DiffFlag.rows_ran(lines), [("pass", "Reads main")], "the row did not compare with main: %r" % lines)
                said = [line for line in lines if "origin/main" in line and "checks pass against" not in line]
                self.assertEqual(len(said), 1, "not one line saying the run compares with origin/main: %r" % lines)
                self.assertEqual(rc, 0, "exit %d for a commit id on origin/main with a passing row, want 0" % rc)

    def test_a_base_that_is_no_origin_branch_and_not_on_main_is_unknown(self):
        """A base other than main that names no branch of origin and no commit on origin/main: one unknown line names it, no row runs,
        exit 2. The control: a branch of origin in the same fixture runs its row."""
        case = new_case()
        repo, _ = make_change(case, ["Pass one"], breaking=False)
        fixture_git(repo, case, "update-ref", "refs/remotes/origin/other", "refs/remotes/origin/main")
        rc, lines = cheap_in(repo, case, args=["--diff", "other"])
        self.assertEqual((rc, DiffFlag.rows_ran(lines)), (0, [("pass", "Pass one")]), "premise: a branch of origin did not pass: %r" % lines)
        head = fixture_git(repo, case, "rev-parse", "HEAD")
        for base in (head, "no-such-branch"):
            for flags in (["--diff"], []):
                with self.subTest(base="a commit not on origin/main" if base == head else base, flags=flags):
                    rc, lines = cheap_in(repo, case, args=flags + [base])
                    unknown = [line for line in lines if line.startswith("unknown cheap-lints:")]
                    self.assertTrue(len(unknown) == 1 and "origin/" + base in unknown[0],
                                    "no single `unknown cheap-lints:` line naming origin/%s: %r" % (base, lines))
                    self.assertEqual(DiffFlag.rows_ran(lines), [], "a base that names nothing on origin ran rows: %r" % lines)
                    self.assertEqual(rc, 2, "exit %d for a base that names nothing on origin, want 2" % rc)

    def test_two_failing_checks_each_get_one_copy_of_the_base(self):
        case = new_case()
        checks = ["Breaks on change", "Breaks everywhere"]
        repo, base = make_change(case, checks)
        rc, lines = cheap_in(repo, case)
        self.assertEqual({name: len(base_runs(case, name, repo)) for name in checks}, {name: 1 for name in checks},
                         "copies of the base per failing check, want one each: %r" % lines)
        rest_a = phrase_after(lines, "fail", "Breaks on change")
        rest_b = phrase_after(lines, "fail", "Breaks everywhere")
        self.assertIsNotNone(rest_a, "no `fail Breaks on change (` line: %r" % lines)
        self.assertIsNotNone(rest_b, "no `fail Breaks everywhere (` line: %r" % lines)
        self.assertIsNotNone(re.match(PASSES_ON_BASE, rest_a), "the first row does not say `passes on <sha9>`: %r" % rest_a)
        self.assertIsNotNone(re.match(ALSO_FAILS_ON_BASE, rest_b), "the second row does not say `also fails on <sha9>`: %r" % rest_b)
        self.assertEqual(rc, 1, "exit %d with two failing checks, want 1" % rc)

    def test_a_second_run_takes_the_passing_base_from_the_cache(self):
        case = new_case()
        repo, base = make_change(case, ["Breaks on change"])
        cheap_in(repo, case)
        self.assertEqual(len(base_runs(case, "Breaks on change", repo)), 1, "premise: the first run did not read the base once")
        rc, lines = cheap_in(repo, case)
        self.assertEqual(len(base_runs(case, "Breaks on change", repo)), 1,
                         "the second run ran the base again: its passing result was not served from the cache")
        rest = phrase_after(lines, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "the second run printed no `fail Breaks on change (` line: %r" % lines)
        self.assertIsNotNone(re.match(PASSES_ON_BASE, rest), "the second run's row does not say `passes on <sha9>`: %r" % rest)

    def test_history_check_never_claims_a_base_result_it_did_not_read(self):
        """The fixture's Silent undo check is a stand-in: it runs `git rev-parse HEAD` and reads BROKEN, so a base copy's row depends on BROKEN
        alone. The real check (CI's step, `lint/check_silent_undo.py --upstream origin/<base> --head HEAD`) reads history. A base copy is a
        linked worktree, so its .git is a file and git reads that history; the real check's range origin/<base>..HEAD is empty when the copy
        is at origin/<base>, so it passes there. This case pins the row's shape: it names the base as passing or says it was not read. It
        never names a base fail, because the stand-in fails only where BROKEN is, and the base has none."""
        case = new_case()
        repo, base = make_change(case, ["Silent undo check"])
        rc, lines = cheap_in(repo, case)
        self.assertTrue(any(line.startswith("fail Silent undo check") for line in lines), "premise: the checkout's run did not FAIL the check: %r" % lines)
        rest = phrase_after(lines, "fail", "Silent undo check")
        self.assertIsNotNone(rest, "no `fail Silent undo check (` line, so the row names no base: %r" % lines)
        self.assertNotIn("also fails on", rest, "the history check claims a fail on a base it could not read: %r" % rest)
        self.assertTrue(re.match(PASSES_ON_BASE, rest) or re.match(BASE_NOT_READ, rest),
                        "the history check's row names no base it read or could not read: %r" % rest)

    def test_base_run_leaves_the_checkout_as_it_was(self):
        case = new_case()
        repo, base = make_change(case, ["Breaks on change"])
        head = fixture_git(repo, case, "rev-parse", "HEAD")
        status = fixture_git(repo, case, "status", "--porcelain")
        index = fixture_git(repo, case, "ls-files", "--stage")
        cheap_in(repo, case)
        self.assertEqual(len(base_runs(case, "Breaks on change", repo)), 1,
                         "premise: the base was not read, so nothing shows whether the read touched the checkout")
        self.assertEqual(fixture_git(repo, case, "rev-parse", "HEAD"), head, "the base run moved the checkout's HEAD")
        self.assertEqual(fixture_git(repo, case, "status", "--porcelain"), status, "the base run changed the checkout's working tree")
        self.assertEqual(fixture_git(repo, case, "ls-files", "--stage"), index, "the base run changed the checkout's index")
        self.assertTrue(os.path.isfile(os.path.join(repo, "BROKEN")), "the base run removed the checkout's BROKEN")

    def test_level_checkout_names_the_base_commit_as_before(self):
        """The control: the merge base of HEAD and origin/main is origin/main itself, so the base read is the one it always was."""
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks on change"])
        self.assertEqual(fixture_git(repo, case, "merge-base", "HEAD", "origin/main"), base,
                         "premise: the merge base is not origin/main, so the checkout is behind and this case is no control")
        rc, lines = cheap_in(repo, case)
        rest = phrase_after(lines, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %r" % lines)
        match = re.match(PASSES_ON_BASE, rest)
        self.assertIsNotNone(match, "the level checkout's row does not say `passes on <sha9>: this change broke it`: %r" % rest)
        self.assertEqual(match.group(1), base[:9], "the row names %s as the base, not the base commit %s" % (match.group(1), base[:9]))
        self.assertEqual(rc, 1, "exit %d with the check failing on the checkout, want 1" % rc)

    def test_behind_the_base_tip_reads_the_merge_base_and_says_also_fails(self):
        """A lane cut before the base's tip removes BROKEN. The check fails at the merge base and on the checkout, and passes at the tip the checkout
        is behind. The row names the merge base as also failing, so it blames this change for nothing the base lacks."""
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks on change"], breaking=False, base_files=["BROKEN"], tip=(["BROKEN"], ["tip.txt"]))
        tip = fixture_git(repo, case, "rev-parse", "refs/remotes/origin/main")
        self.assertEqual(fixture_git(repo, case, "merge-base", "HEAD", "origin/main"), base,
                         "premise: the merge base of HEAD and origin/main is not the commit the change started from")
        self.assertNotEqual(base, tip, "premise: the merge base is the tip, so the checkout is level and this case is no behind case")
        self.assertEqual(fixture_git(repo, case, "ls-tree", "--name-only", base, "BROKEN"), "BROKEN",
                         "premise: the merge base holds BROKEN, so the check fails there")
        self.assertEqual(fixture_git(repo, case, "ls-tree", "--name-only", tip, "BROKEN"), "",
                         "premise: the tip lacks BROKEN, so the check passes there")
        rc, lines = cheap_in(repo, case)
        copies = base_runs(case, "Breaks on change", repo)
        self.assertEqual(len(copies), 1, "the failing check ran in a copy of the base %d times, want once: %r" % (len(copies), lines))
        rest = phrase_after(lines, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %r" % lines)
        match = re.match(ALSO_FAILS_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `also fails on <sha9>`: the base read did not run on the merge base: %r" % rest)
        self.assertEqual(match.group(1), base[:9], "the row names %s as the base, not the merge base %s" % (match.group(1), base[:9]))
        self.assertEqual(rc, 1, "exit %d when the merge base fails too, want 1" % rc)

    def test_behind_the_base_tip_reads_the_merge_base_and_says_this_change_broke_it(self):
        """The change adds BROKEN. The check passes at the merge base and fails on the checkout and at the tip the checkout is behind. The row names the
        merge base, where the check passed, and not the tip, where it fails."""
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks on change"], tip=([], ["BROKEN", "tip.txt"]))
        tip = fixture_git(repo, case, "rev-parse", "refs/remotes/origin/main")
        self.assertEqual(fixture_git(repo, case, "merge-base", "HEAD", "origin/main"), base,
                         "premise: the merge base of HEAD and origin/main is not the commit the change started from")
        self.assertNotEqual(base, tip, "premise: the merge base is the tip, so the checkout is level and this case is no behind case")
        self.assertEqual(fixture_git(repo, case, "ls-tree", "--name-only", base, "BROKEN"), "",
                         "premise: the merge base lacks BROKEN, so the check passes there")
        self.assertEqual(fixture_git(repo, case, "ls-tree", "--name-only", tip, "BROKEN"), "BROKEN",
                         "premise: the tip holds BROKEN, so the check fails there too")
        rc, lines = cheap_in(repo, case)
        copies = base_runs(case, "Breaks on change", repo)
        self.assertEqual(len(copies), 1, "the failing check ran in a copy of the base %d times, want once: %r" % (len(copies), lines))
        rest = phrase_after(lines, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %r" % lines)
        match = re.match(PASSES_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `passes on <sha9>: this change broke it`: the base read did not run on the merge base: %r" % rest)
        self.assertEqual(match.group(1), base[:9], "the row names %s as the base, not the merge base %s" % (match.group(1), base[:9]))
        self.assertEqual(rc, 1, "exit %d with the check failing on the checkout, want 1" % rc)

    def test_no_merge_base_reads_base_not_read(self):
        """origin/main names an unrelated root commit holding the base's tree, so HEAD and origin/main share no commit. The row says base not
        read, and no copy of that commit runs."""
        case = new_case()
        repo, base = make_change(case, ["Pass one", "Breaks on change"])
        tree = fixture_git(repo, case, "rev-parse", base + "^{tree}")
        unrelated = fixture_git(repo, case, "commit-tree", tree, "-m", "unrelated base")
        fixture_git(repo, case, "update-ref", "refs/remotes/origin/main", unrelated)
        done = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], cwd=repo, env=git_env(case), capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, "premise: git found a merge base of HEAD and origin/main, so the case has one to read: %r" % done.stdout)
        rc, lines = cheap_in(repo, case)
        self.assertTrue(any(line.startswith("fail Breaks on change") for line in lines), "premise: the checkout's run did not FAIL the check: %r" % lines)
        rest = phrase_after(lines, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %r" % lines)
        self.assertRegex(rest, BASE_NOT_READ, "a check with no merge base names no reason the base was not read: %r" % rest)
        self.assertEqual(base_runs(case, "Breaks on change", repo), [], "a check with no merge base ran in a copy of origin/main, the unrelated commit")
        self.assertEqual(rc, 1, "exit %d with the check failing and no base read, want 1" % rc)


# CodeCheckReady: the checks job's Code check step (uses: $/actions/code-check) is a ready check. Its step text is read from checks.yml
# and its list entry from the repo's stamp.json, so the case fails on a repo whose list lacks the entry.
CODE_CHECK = "Code check"
REAL_CHECKS = os.path.join(ROOT, ".github", "workflows", "checks.yml")
REAL_CONFIG = os.path.join(ROOT, ".github", "stamp.json")
# What the step reads from the tree: its action, the tool table and the ruff config (the set LintTools in lint/test_ci_job.py copies).
CODE_FILES = ("actions/code-check", "hooks/utf8_streams.py", "lint/code_check_standard.json", "ruff.toml")  # hooks/utf8_streams.py: code_check.py switches its streams through it
CODE_BASE = "def check():\n    return 1\n"  # origin/main's a.py: clean
CODE_CLEAN = "def check():\n    return 1\n\n\ndef other():\n    return 2\n"  # a lane's a.py that adds a second, differently named def
CODE_DUPLICATE = "def check():\n    return 1\n\n\ndef check():\n    return 2\n"  # ruff's F811: a function defined twice
# A stand-in for ruff 0.17.3: F811 for each top-level def a file repeats, exit 1; else exit 0. code_check.py calls `ruff check --force-exclude FILES`.
FAKE_RUFF = """#!/usr/bin/env python3
import re
import sys

found = False
for path in (a for a in sys.argv[1:] if a.endswith(".py")):
    seen = {}
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            m = re.match(r"def (\\w+)\\(", line)
            if m and m.group(1) in seen:
                print("%s:%d:1: F811 Redefinition of unused `%s` from line %d" % (path, number, m.group(1), seen[m.group(1)]))
                found = True
            elif m:
                seen[m.group(1)] = number
sys.exit(1 if found else 0)
"""


def checks_step(name, job="checks"):
    """The raw text of the one step named `name` in checks.yml's job `job`, read at test time. A missing or doubled step is a scope failure."""
    with open(REAL_CHECKS, encoding="utf-8") as f:
        steps = [st for st in ws.step_blocks(ws.job_block(f.read(), job)) if ws.step_key(st, "name") == name]
    if len(steps) != 1:
        raise AssertionError("scope: checks.yml job %s holds %d steps named %r, not one" % (job, len(steps), name))
    return steps[0]


def fixture_step(name):
    """The raw text of the step named `name` in WORKFLOW's job checks: one of the fixture's own steps, stub or fixed."""
    return next(st for st in ws.step_blocks(ws.job_block(WORKFLOW, "checks")) if ws.step_key(st, "name") == name)


def records_stub():
    """The records step's raw text, from WORKFLOW: the one fixture's stub, which passes only when PR_BODY is set."""
    return fixture_step(RECORDS_STEP)


def real_ready_checks(key="readyChecks"):
    """merge.<key> of the repo's own .github/stamp.json: readyChecks, the list the ready run reads on this checkout."""
    with open(REAL_CONFIG, encoding="utf-8") as f:
        return json.load(f).get("merge", {}).get(key) or []


def real_diff_rows():
    """The rows `--diff` runs on this checkout: merge.ready_diff_rows of the repo's own stamp merge block, never a copy of the rule."""
    with open(REAL_CONFIG, encoding="utf-8") as f:
        return merge.ready_diff_rows(json.load(f).get("merge", {})) or []


def write_file(repo, rel, text):
    with open(os.path.join(repo, rel), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def git_run(case, repo, *args):
    """One git command in the fixture repo, with a commit identity. Its output is read only on failure (check=True raises)."""
    env = dict(git_env(case), GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    subprocess.run(["git", "-C", repo, *args], check=True, env=env, capture_output=True)


def code_case(case, lane_text):
    """A fixture repo. origin/main holds the Code check step beside the records stub, the code-check action, its table and ruff
    config, and a clean a.py. The lane branch rewrites a.py to `lane_text`. The stamp lists the real readyChecks entries that
    this fixture's steps name, in the repo's own order. -> the repo path."""
    workflow = ("name: code-check fixture\non: push\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
                + records_stub() + checks_step(CODE_CHECK))
    ready_json = config_text([name for name in real_ready_checks() if name in (CODE_CHECK, RECORDS_STEP)])
    repo = make_fixture(case, ready_json, workflow=workflow)
    for rel in CODE_FILES:
        src, dst = os.path.join(ROOT, rel), os.path.join(repo, rel)
        if os.path.isdir(src):
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("tools", "__pycache__"))
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
    write_file(repo, "a.py", CODE_BASE)
    git_run(case, repo, "add", "-A")
    git_run(case, repo, "commit", "-qm", "base")
    git_run(case, repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git_run(case, repo, "checkout", "-qb", "lane")
    write_file(repo, "a.py", lane_text)
    git_run(case, repo, "add", "-A")
    git_run(case, repo, "commit", "-qm", "lane")
    return repo


def no_pipx_dir(case):
    """A PATH folder with python3 and every tool of /bin and /usr/bin except pipx. NO_PIPX (lint/test_ci_job.py) drops each folder
    that holds pipx, and here that folder holds python3 too (/opt/homebrew/bin), so it cannot serve this case."""
    shim = os.path.join(case, "no-pipx-bin")
    os.makedirs(shim)
    os.symlink(sys.executable, os.path.join(shim, "python3"))
    for folder in ("/bin", "/usr/bin"):
        for name in os.listdir(folder):
            if name not in ("pipx", "python3") and not os.path.lexists(os.path.join(shim, name)):
                os.symlink(os.path.join(folder, name), os.path.join(shim, name))
    return shim


# A pipx body (ready_run's `pipx`) that exits 1 on stderr alone, as pipx does when no route to the index lets it fetch nothing.
FETCH_FAILS = 'echo "Could not fetch index" >&2\nexit 1'
# A pipx body that runs the stand-in ruff with the call's arguments: the tool started, and its findings are its own.
RUFF_RUNS = 'exec "%(ruff)s" "$@"'


def ready_run(case, repo, tools, pipx=None, keep_path=False):
    """Runs bin/cheap-lints main in the fixture repo. With `tools`, the stand-in ruff comes first on PATH and CODE_CHECK_TOOLS=path, the
    switch code_check.py reads for tools already on PATH; without, PATH has no pipx. `pipx` (a sh body; %(ruff)s is the stand-in ruff's
    path) is a pipx stand-in on PATH instead, which logs each call to case/pipx-calls.txt. `keep_path` leaves PATH as this machine has it,
    for a case whose checks need no pipx and no stand-in tool: no_pipx_dir reads POSIX folders. -> (exit code, output lines)."""
    env = git_env(case)
    env.pop("CODE_CHECK_TOOLS", None)
    env["CI"] = ""  # the ready run is a lane's run: with CI set the Code check reds on a helper the fixture tree lacks
    env["PR_BODY"] = "a pull request body"  # the records stub runs only with a body; cheap-lints drops it without one
    if tools or pipx is not None:
        bin_dir = os.path.join(case, "ruff-bin")
        os.makedirs(bin_dir)
        write_file(bin_dir, "ruff", FAKE_RUFF)
        os.chmod(os.path.join(bin_dir, "ruff"), 0o755)
    if tools:
        env["PATH"] = os.pathsep.join([bin_dir, env.get("PATH", "")])
        env["CODE_CHECK_TOOLS"] = "path"
    elif pipx is not None:
        shim = os.path.join(case, "pipx-bin")
        os.makedirs(shim)
        calls = os.path.join(case, "pipx-calls.txt")
        write_file(shim, "pipx", '#!/bin/sh\necho "$*" >> "%s"\n%s\n' % (calls, pipx % {"ruff": os.path.join(bin_dir, "ruff")}))
        os.chmod(os.path.join(shim, "pipx"), 0o755)
        env["PATH"] = os.pathsep.join([shim, env.get("PATH", "")])
    elif not keep_path:
        env["PATH"] = no_pipx_dir(case)
    done = subprocess.run(cheap_argv(CHEAP, ["main"]), cwd=repo, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=300)
    return done.returncode, done.stdout.splitlines()


def pipx_calls(path):
    """The pipx stand-in's calls, one a line; empty when it was never called."""
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(os.name == "posix", "the stand-in ruff is a POSIX script that PATH reaches")
class CodeCheckReady(unittest.TestCase):
    """The ready run reads the Code check step and runs it on the tree. The list is the repo's real readyChecks; ruff is FAKE_RUFF, so no
    case installs a tool or uses the network, and the tool-miss case drops pipx from PATH. The fetch cases put a pipx stand-in on PATH
    instead, which either fails as pipx does with no route to the index or runs FAKE_RUFF."""

    def run_on(self, lane_text, tools=True):
        case = new_case()
        return ready_run(case, code_case(case, lane_text), tools)

    def test_a_ruff_error_fails_the_ready_run_on_a_code_check_line(self):
        rc, lines = self.run_on(CODE_DUPLICATE)
        self.assertIn(("fail", CODE_CHECK), verdicts(lines),
                      "the ready run printed no `fail Code check` line for a ruff error: Code check is not a ready check: %r" % lines)
        log = re.search(r"log=(\S+)", "\n".join(lines))  # the ready run prints the ci-job log it wrote; ruff's own line sits there, not in the rows
        text = ""
        if log:
            with open(log.group(1), encoding="utf-8") as f:
                text = f.read()
        self.assertIn("F811", text, "the ruff finding is not in the ci-job log the ready run names: %r" % lines)
        self.assertEqual(rc, 1, "a ready run with a failing check did not exit 1: %r" % lines)

    def test_a_clean_tree_passes_the_code_check_in_the_ready_run(self):
        rc, lines = self.run_on(CODE_CLEAN)
        self.assertIn(("pass", CODE_CHECK), verdicts(lines),
                      "the ready run printed no `pass Code check` line for a clean tree: %r" % lines)
        self.assertEqual(rc, 0, "a ready run whose checks all pass did not exit 0: %r" % lines)

    def test_the_records_stub_in_the_same_fixture_passes(self):  # the control: a listed step passes here, so the fixture and runner are sound
        rc, lines = self.run_on(CODE_CLEAN)
        self.assertIn(("pass", RECORDS_STEP), verdicts(lines), "the records stub did not pass in the fixture: %r" % lines)
        self.assertEqual(rc, 0, "the fixture's ready run did not exit 0: %r" % lines)

    def test_with_no_pipx_the_code_check_is_unknown_and_names_pipx(self):
        rc, lines = self.run_on(CODE_CLEAN, tools=False)
        self.assertNotIn(("pass", CODE_CHECK), verdicts(lines), "a Code check with no pipx reads pass: %r" % lines)
        row = [line for line in lines if line.startswith("unknown %s" % CODE_CHECK)]
        self.assertTrue(row, "the ready run printed no `unknown Code check` line with pipx absent: %r" % lines)
        self.assertIn("pipx", row[0], "the unknown Code check line does not name the missing tool: %r" % row[0])
        self.assertIn("install pipx: `brew install pipx`", row[0], "the unknown Code check line does not say how to install pipx: %r" % row[0])
        self.assertEqual(rc, 2, "a ready run with an unknown check did not exit 2: %r" % lines)

    def run_with_pipx(self, lane_text, body):
        """A ready run whose pipx is the stand-in `body`, which makes the stand-in ruff run. -> (exit code, lines, the calls file)."""
        case = new_case()
        rc, lines = ready_run(case, code_case(case, lane_text), False, pipx=body)
        return rc, lines, os.path.join(case, "pipx-calls.txt")

    def test_a_ruff_that_cannot_be_fetched_is_unknown_not_fail(self):
        rc, lines, calls = self.run_with_pipx(CODE_CLEAN, FETCH_FAILS)
        self.assertIn("ruff==", pipx_calls(calls), "pipx was never asked for ruff, so the unknown is not the fetch: %r" % lines)
        self.assertNotIn(("fail", CODE_CHECK), verdicts(lines),
                         "a ruff that could not be fetched reads `fail Code check`, and the ready run blames the branch: %r" % lines)
        row = [line for line in lines if line.startswith("unknown %s" % CODE_CHECK)]
        self.assertTrue(row, "the ready run printed no `unknown Code check` line for a ruff that could not be fetched: %r" % lines)
        self.assertIn("ruff", row[0], "the unknown Code check line does not name the tool that could not be fetched: %r" % row[0])
        self.assertEqual(rc, 2, "a ready run with an unknown check did not exit 2: %r" % lines)

    def test_a_ruff_finding_through_pipx_fails_the_ready_run(self):  # control: a ruff that started and found a duplicate still fails
        rc, lines, calls = self.run_with_pipx(CODE_DUPLICATE, RUFF_RUNS)
        self.assertIn("ruff==", pipx_calls(calls), "pipx was never asked for ruff, so the control proves nothing: %r" % lines)
        self.assertIn(("fail", CODE_CHECK), verdicts(lines), "a ruff finding through pipx did not fail the ready run: %r" % lines)
        self.assertEqual(rc, 1, "a ready run with a failing check did not exit 1: %r" % lines)

    def test_a_clean_ruff_through_pipx_passes_the_ready_run(self):  # control
        rc, lines, calls = self.run_with_pipx(CODE_CLEAN, RUFF_RUNS)
        self.assertIn("ruff==", pipx_calls(calls), "pipx was never asked for ruff, so the control proves nothing: %r" % lines)
        self.assertIn(("pass", CODE_CHECK), verdicts(lines), "a clean ruff through pipx did not pass the ready run: %r" % lines)
        self.assertEqual(rc, 0, "a ready run whose checks all pass did not exit 0: %r" % lines)


# The ready entry of CI's step Time-pinned new-finding check (checks.yml job checks-11). The entry names its job; the bare name is the step's.
TIME_PINNED = "checks-11:Time-pinned new-finding check"
TIME_PINNED_STEP = "Time-pinned new-finding check"
# The step runs the finder and each repo module it reaches (tracked_tree.copy_closure). No import reaches the files below: the layout data,
# and ci-scope.sh with the lists it reads. A missing list stops the script under CI's `bash -eo pipefail` with no message, so ci-job reads
# no flag and every scope-gated step runs: the docs-only case would then pass for the wrong reason.
TIME_PINNED_DATA = ("lint/layout.json", ".github/scripts/ci-scope.sh", ".github/guard-inputs.txt", "hooks/guard-set.txt", "landed-dirs.txt")
TIME_PINNED_FIXED = "hooks/compile_queue.py"  # the file that CI's run failed on for fixed numbers in the incident
TIME_PINNED_LINE = "timeout = 30\n"  # a number bound to a name with a time word: a fixed number (find_time_pinned.py, Fixed numbers)


def time_pinned_case(case, lane_files, fixture_steps=(), extra_checks=()):
    """A fixture repo for the checks-11 ready row. origin/main holds the records stub in job checks, the real Time-pinned new-finding check in
    job checks-11 (checks.yml), and what that step and its scope read. The lane adds `lane_files` (path -> text). The stamp lists the real
    readyChecks entries that this fixture's steps name, in the repo's own order, then `extra_checks`. `fixture_steps` are names of WORKFLOW's
    steps, added to job checks after the records stub. -> the repo path."""
    workflow = ("name: time-pinned fixture\non: pull_request\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
                + records_stub() + "".join(fixture_step(name) for name in fixture_steps)
                + "  checks-11:\n    runs-on: ubuntu-latest\n    steps:\n" + checks_step(TIME_PINNED_STEP, job="checks-11"))
    ready_json = config_text([name for name in real_ready_checks() if name in (RECORDS_STEP, TIME_PINNED)] + list(extra_checks))
    repo = make_fixture(case, ready_json, workflow=workflow)
    tracked_tree.copy_closure(repo, ["lint/find_time_pinned.py"], data=TIME_PINNED_DATA, root=ROOT)
    git_run(case, repo, "add", "-A")
    git_run(case, repo, "commit", "-qm", "base")
    git_run(case, repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git_run(case, repo, "checkout", "-qb", "lane")
    for rel, text in lane_files.items():
        os.makedirs(os.path.join(repo, os.path.dirname(rel)), exist_ok=True)
        write_file(repo, rel, text)
    git_run(case, repo, "add", "-A")
    git_run(case, repo, "commit", "-qm", "lane")
    return repo


class TimePinnedReady(unittest.TestCase):
    """The ready run runs CI's Time-pinned new-finding check (job checks-3) on the lane's diff, so a fixed number on a line the lane adds
    fails the ready pass before the ready mark. Incident: a lane passed its local ready pass and was marked ready; CI run 47089744295 then
    failed this step on five fixed numbers in hooks/compile_queue.py (lines 100, 101, 102, 153 and 440). This case guards that mistake.
    It is not a decision of record. Each case asserts its row by name and its verdict: a case with no row printed is no pass."""

    def run_on(self, lane_files, **options):
        case = new_case()
        return ready_run(case, time_pinned_case(case, lane_files, **options), False, keep_path=True)

    def test_a_fixed_number_on_an_added_line_fails_the_ready_run(self):  # the incident's case: the pass must fail before the ready mark
        rc, lines = self.run_on({TIME_PINNED_FIXED: TIME_PINNED_LINE})
        self.assertIn(("fail", TIME_PINNED), verdicts(lines),
                      "the ready run printed no `fail %s` row for a fixed number on an added line: %r" % (TIME_PINNED, lines))
        self.assertEqual(rc, 1, "a ready run with a failing check did not exit 1: %r" % lines)
        log = re.search(r"log=(\S+)", "\n".join(lines))  # the ready run names the ci-job log it wrote; the finder's own lines sit there
        self.assertTrue(log, "the ready run names no ci-job log, so the finding is not readable: %r" % lines)
        with open(log.group(1), encoding="utf-8") as f:
            text = f.read()
        self.assertIn(TIME_PINNED_FIXED, text, "the ci-job log does not name the file with the fixed number: %r" % lines)

    def test_a_time_pinned_ok_line_passes_the_ready_run(self):  # control: the same number with its keep marker passes the row
        rc, lines = self.run_on({TIME_PINNED_FIXED: TIME_PINNED_LINE.rstrip("\n") + "  # time-pinned-ok: only changes what a person reads\n"})
        self.assertIn(("pass", TIME_PINNED), verdicts(lines),
                      "the ready run printed no `pass %s` row for a marked fixed number: %r" % (TIME_PINNED, lines))
        self.assertEqual(rc, 0, "a ready run whose checks all pass did not exit 0: %r" % lines)

    def test_a_docs_only_lane_gets_the_scope_skip_on_the_time_pinned_row(self):  # CI's scope job skips the step for a .md-only diff
        rc, lines = self.run_on({"docs/timing.md": "a note\n"})
        skips = [line for line in lines if line.startswith("skip %s:" % TIME_PINNED)]
        self.assertTrue(skips, "the ready run printed no `skip %s` row for a docs-only lane: %r" % (TIME_PINNED, lines))
        self.assertIn("CI's scope job skips it for this diff", skips[0], "the skip row names another reason: %r" % skips[0])
        self.assertNotIn(("fail", TIME_PINNED), verdicts(lines), "the step failed on a docs-only lane: %r" % lines)
        self.assertIn(("pass", RECORDS_STEP), verdicts(lines), "premise: the records row did not pass beside the skip: %r" % lines)
        self.assertEqual(rc, 0, "exit %d for a docs-only lane whose rows pass or skip, want 0: a CI-scope skip counts as a pass, as the ready "
                                "pass counts it (decision lanes-run-no-full-ci-job)" % rc)

    def test_a_failing_check_beside_a_scope_skip_exits_one(self):  # control: a skip never hides a fail. It passes on the old code too
        rc, lines = self.run_on({"docs/timing.md": "a note\n"}, fixture_steps=("Fail one",), extra_checks=("Fail one",))
        self.assertTrue(any(line.startswith("skip %s:" % TIME_PINNED) for line in lines), "premise: no skip row for the docs-only lane: %r" % lines)
        self.assertIn(("pass", RECORDS_STEP), verdicts(lines), "premise: the records row did not pass beside the skip: %r" % lines)
        self.assertIn(("fail", "Fail one"), verdicts(lines), "no `fail Fail one` row beside the scope skip: %r" % lines)
        self.assertEqual(rc, 1, "exit %d for a failing row beside a scope skip, want 1: the skip must not hide the fail" % rc)

    def test_an_unknown_check_beside_a_scope_skip_exits_two(self):  # control: unknown stays 2 beside a skip. It passes on the old code too
        rc, lines = self.run_on({"docs/timing.md": "a note\n"}, extra_checks=("checks-4:Absent step",))
        self.assertTrue(any(line.startswith("skip %s:" % TIME_PINNED) for line in lines), "premise: no skip row for the docs-only lane: %r" % lines)
        self.assertIn(("pass", RECORDS_STEP), verdicts(lines), "premise: the records row did not pass beside the skip: %r" % lines)
        self.assertIn(("unknown", "checks-4:Absent step"), verdicts(lines), "no `unknown` row for the absent step: %r" % lines)
        self.assertEqual(rc, 2, "exit %d for an unknown row beside a scope skip, want 2: an unknown is never a pass" % rc)

    def test_the_records_row_of_the_same_fixture_passes(self):  # control: the fixture and the runner read the listed records step
        rc, lines = self.run_on({TIME_PINNED_FIXED: TIME_PINNED_LINE})
        self.assertIn(("pass", RECORDS_STEP), verdicts(lines), "the records row did not pass in the time-pinned fixture: %r" % lines)


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
