#!/usr/bin/env python3
"""Lint tree and head tool copy cases of `merge --lane-lint` (decision merge-split-by-family): classes BatchLintFlags, LintTreeFileMain,
CiJobHeadCopy and CiJobRunTree, moved out of merge/test_lane_lint.py.

Run: python3 merge/test_merge_lane_tree.py
One class: python3 merge/test_merge_lane_tree.py CiJobRunTree

The fixtures stay in merge/test_lane_lint.py, the one home, and are read here as `tl.<name>`; no TestCase there is bound by name, so this
file collects only the classes below.
BatchLintFlags runs the real bin/ci-job through merge.lane_lint on a batch's four checks.yml lint CI steps, each script logged once with its argv; cost per case: one ci-job copy and run, one worktree, four CI step runs, 0.5 s measured (3 runs of 2 cases). Its two lint-set cases (no lint step; a step that runs only off a pull request) run the same way with their own checks job.
CiJobHeadCopy (class CiJobHeadCopy) runs the head's own bin/ci-job too, when a lane changes the tool. Its base is the lane-merge repo, which holds
bin/ci-job and merge/merge.py. The cases: a lane that changes bin/ci-job runs its copy; a head copy's FAIL fails the lint; a lane that changes an imported
module runs the base's copy; a lane that changes neither runs the tool's copy alone (the control); and a second lint of a head whose tool copy passed still
runs the head copy. Cost per case: one stub start per copy, one lint tree, and two or three starts in all (unmeasured).
Cost of the process: that of test_lane_lint.py, with its import-time setup.
"""
import ast
import contextlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_lane_lint.py patches
import test_merge as tm  # noqa: E402  the git half's fixture and fakes (merge/test_merge.py): importing it runs none of its cases
import test_lane_lint as tl  # noqa: E402  the lane lint's fixtures and bases (merge/test_lane_lint.py), one home: importing it runs none of its cases; it also sets the lint, hooks and testing paths
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py)
from workflow_steps import job_block, run_body, step_blocks, step_env, step_key, step_with  # noqa: E402


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


WORKFLOW = """name: t
on: push
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - name: Lint one
        run: python3 lint/a.py
      - name: Make lint-py
        run: make lint-py
      - name: Lint two
        run: python3 lint/b.py
"""
BATCH = "batch-lint-flags"  # the batch the case lints: a pushed branch whose checks job holds the four CI steps below
BATCH_MISSING = "batch-lint-flags-no-red-run"  # the same batch with the Red-run trailer's script left out
BASE = "main"  # the base the lint runs against: lane_lint's base, and the PR base the CI steps read
BATCH_CI_STEPS = ("Silent undo check", "Comment narration check", "Red-run trailer", "STE lint")  # checks.yml's job `checks` CI steps this suite lints
STE = "STE lint"  # the one CI step whose script is bin/ste-changed, not a file of the batch
CALL_STUB = "import json, sys\nwith open(%r, 'a', encoding='utf-8') as f:\n    print(json.dumps({'argv': sys.argv}), file=f)\n"  # logs its argv, exits 0
BATCH_NO_LINT = "batch-lint-flags-no-lint"  # a batch whose checks job holds NO_LINT_STEPS: no lint step at all
NO_LINT_STEPS = (("Build", "      - name: Build\n        run: make build\n"),
                 ("Unit tests", "      - name: Unit tests\n        run: python3 -m pytest -q\n"))
BATCH_PUSH_ONLY = "batch-lint-flags-push-only"  # a batch whose checks job adds one lint step that runs only off a pull request
PUSH_ONLY = "Push-only lint"
PUSH_ONLY_STEP = (PUSH_ONLY, "      - name: Push-only lint\n        if: ${{ github.event_name != 'pull_request' }}\n"
                             "        run: python3 lint/check_push_only.py\n")
BATCH_FLOOR = "batch-lint-flags-floor"  # a batch whose checks job holds checks.yml's two Python 3.9 floor steps, read by name
FLOOR_NAMES = ("Python 3.9 floor check", "Python 3.9 floor fixture suite")
FLOOR_SUITE = "lint/test_check_python_floor.py"  # the fixture suite that failed on FileNotFoundError for that file
WORKFLOW_PATH = ".github/workflows/checks.yml"  # the file the lint reads its steps from: the other file a lint tree lacked in the incident


def real_ci_steps(names=BATCH_CI_STEPS):
    """(name, CI step text) of `names` in checks.yml's lint jobs (merge.lintJobs of .github/stamp.json), read by the shared parser.
    A step keeps its name when a split moves it to another lint job, so the read names no job."""
    with open(os.path.join(tl.REPO, ".github", "stamp.json"), encoding="utf-8") as f:
        jobs = json.load(f)["merge"]["lintJobs"]
    with open(tl.CHECKS_YML, encoding="utf-8") as f:
        text = f.read()
    return [(step_key(st, "name"), st) for job in jobs for st in step_blocks(job_block(text, job) or "") if step_key(st, "name") in names]


def workflow_text(found):
    """A workflow of one job, `checks`, holding the given CI step texts in order."""
    return "name: checks\non: pull_request\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n" + "".join(text for _, text in found)


def script_of(ci_step):
    """The script a CI step's run: line names, read as its argv reads it, before any env is expanded."""
    return shlex.split(run_body(ci_step).strip())[1]


def github_text(raw, values):
    """The value of one `${{ NAME }}` env value of checks.yml, from `values`: the PR's context as this suite sets it."""
    m = re.fullmatch(r"\$\{\{\s*([\w.]+)\s*\}\}", raw.strip())
    if not m:
        raise AssertionError("checks.yml gives an env value this suite does not read: %r" % raw)
    return values[m.group(1)]


def expected_argv(ci_step, values):
    """The argv checks.yml gives a CI step's run: line, its env: expanded for `values` and split as a shell splits it."""
    env = {name: github_text(raw, values) for name, raw in step_env(ci_step).items()}
    run = run_body(ci_step).strip()
    if "${{" in run:
        raise AssertionError("a run: line of checks.yml holds an expression this suite does not read: %r" % run)
    return shlex.split(re.sub(r"\$(\w+)", lambda m: env[m.group(1)], run))


def gh_eval(expr, inputs):
    """The value of a `${{ }}` of checks.yml made of inputs.NAME, quoted strings, !, && and ||, as GitHub reads those operators."""
    m = re.fullmatch(r"\$\{\{\s*(.*?)\s*\}\}", expr.strip())
    if not m:
        raise AssertionError("checks.yml gives an expression this suite does not read: %r" % expr)
    py = re.sub(r"inputs\.([\w-]+)", lambda x: "INPUTS[%r]" % x.group(1), m.group(1))
    py = re.sub(r"!(?!=)", "not ", py.replace("&&", " and ").replace("||", " or ")).strip()
    tree = ast.parse(py, mode="eval")
    allowed = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.Constant, ast.Subscript, ast.Name, ast.Load)
    for node in ast.walk(tree):
        if not isinstance(node, allowed):
            raise AssertionError("checks.yml gives an expression with %s, which this suite does not read: %r" % (type(node).__name__, expr))
    return eval(compile(tree, "<checks.yml>", "eval"), {"__builtins__": {}}, {"INPUTS": inputs})


def gh_text(value):
    """A GitHub expression's value as the env of a CI step holds it: booleans are the words true and false."""
    return "true" if value is True else "false" if value is False else str(value)


def ste_changed_env(path):
    """{name: constant} of the env dict bin/ste-changed builds for its run, read from its source: the file is parsed, never run. None if absent."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict" and any(k.arg == "SCOPE" for k in node.keywords):
            return {k.arg: k.value.value for k in node.keywords if isinstance(k.value, ast.Constant)}
    return None


def link_or_copy(src, dst):
    """A link at `dst` to `src`, or a copy where the system refuses links (Windows without the symlink right)."""
    try:
        os.symlink(src, dst, target_is_directory=os.path.isdir(src))
    except OSError:
        (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)


def missing_from_lint_tree(rels):
    """A patch: the lint tree merge.add_worktree makes lacks each of `rels`, as the incident's tree did. The head's branch holds them; the tree
    on disk does not. The one home of that tree shape: BatchLintFlags and LintTreeFileMain both patch through it."""
    made = merge.add_worktree

    def add_worktree_without(root, head):
        tmp, wt = made(root, head)
        for rel in rels:
            os.remove(os.path.join(wt, *rel.split("/")))
        return tmp, wt

    return unittest.mock.patch.object(merge, "add_worktree", add_worktree_without)


# The file merge starts for a real ci-job copy: the copy runs under the CPU wait's stand-in (testing/cpu_wait.py start_quiet), which
# a child process needs for itself, since a patch in the test process does not reach it. %s: testing/, the copy, the copy again.
CI_JOB_STAND_IN = (
    "import runpy, sys\n"
    "sys.path.insert(0, %r)\n"
    "import cpu_wait\n"
    "cpu_wait.start_quiet()\n"
    "sys.argv = [%r, *sys.argv[1:]]\n"
    "runpy.run_path(%r, run_name='__main__')\n"
)


class BatchLintFlags(tm.Env):
    """`merge --lane-lint <batch>` runs the real bin/ci-job on the batch's checks job: each of its four lint CI steps runs once, with the argv checks.yml gives it."""

    def setUp(self):
        with unittest.mock.patch.object(tempfile, "tempdir", tl.RUN_FOLDER):  # Env.setUp makes its repos in the temp dir: keep them in this run's folder
            super().setUp()
        self.found = real_ci_steps()
        self.calls = os.path.join(self.t, "calls")
        os.makedirs(self.calls)
        self.ci_job = self.copy_ci_job()

    def call_log(self, script):
        return os.path.join(self.calls, os.path.basename(script) + ".jsonl")

    def stub_calls(self, script):
        """The logged calls of the stub of `script`, oldest first: empty when it never ran."""
        if not os.path.exists(self.call_log(script)):
            return []
        with open(self.call_log(script), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def copy_ci_job(self):
        """A copy of bin/ci-job in <t>/ci/bin, with a logging ste-changed beside it: ci-job runs its STE CI step as the file beside its
        own BIN, never the one in the fixture. ci-job imports hooks and lint from the folder above BIN, and runs verdict beside itself.
        -> a file that runs the copy under the CPU wait's stand-in (CI_JOB_STAND_IN): merge starts it as a child, where a patch here does not reach."""
        bin_dir = os.path.join(self.t, "ci", "bin")
        os.makedirs(bin_dir)
        shutil.copy2(os.path.join(tl.REPO, "bin", "ci-job"), bin_dir)
        link_or_copy(os.path.join(tl.REPO, "bin", "verdict"), os.path.join(bin_dir, "verdict"))
        for name in ("hooks", "lint"):
            link_or_copy(os.path.join(tl.REPO, name), os.path.join(self.t, "ci", name))
        self.ste_path = os.path.join(bin_dir, "ste-changed")
        tm.put(self.ste_path, "#!/usr/bin/env python3\n" + CALL_STUB % self.call_log("ste-changed"))
        os.chmod(self.ste_path, 0o755)
        copy = os.path.join(bin_dir, "ci-job")
        standin = os.path.join(self.t, "stand-in", "ci-job")
        os.makedirs(os.path.dirname(standin))
        tm.put(standin, CI_JOB_STAND_IN % (os.path.join(tl.REPO, "testing"), copy, copy))
        return standin

    def push_batch(self, branch, skip=(), found=None):
        """Push `branch` to origin: one commit on main holding checks.yml's checks job (`found`, else the four lint CI steps) and a
        logging stub for each lint script of that job (a step that runs `lint/...`), except the scripts in `skip`. -> the branch's head sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", branch, "origin/" + BASE)
        job = self.found if found is None else found
        tm.put(os.path.join(o, ".github", "workflows", "checks.yml"), workflow_text(job))
        for name, ci_step in job:
            if name != STE and script_of(ci_step).startswith("lint/") and script_of(ci_step) not in skip:
                tm.put(os.path.join(o, script_of(ci_step)), CALL_STUB % self.call_log(script_of(ci_step)))
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", branch + ": the checks job's lint CI steps and their stubs")
        tm.sh(o, "git", "push", "-q", "origin", branch)
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def lane_lint(self, target, out, missing=(), unknown_ok="", knob=True):
        """merge.lane_lint of `target` against BASE, in the lane checkout, through the copy of ci-job. Its output goes to `out`. A refusal raises.
        `missing` names paths the lint tree lacks once it is made, as the incident's tree did: the branch holds them, the tree on disk does not.
        `unknown_ok` is the --lint-unknown-ok reason, passed as the command line passes it. `knob` False leaves CI_JOB_NO_CACHE unset: the control."""
        env = {"VERDICT_LOG": os.path.join(self.t, "verdict.log")}  # one log for the run: no ci-job log lands in the system temp dir
        if knob:  # the suite's env: the rerun cache stays out of the real pass folder
            env["CI_JOB_NO_CACHE"] = "1"
        with unittest.mock.patch.object(tempfile, "tempdir", tl.RUN_FOLDER), unittest.mock.patch.object(merge, "CI_JOB", self.ci_job), \
                missing_from_lint_tree(missing), \
                unittest.mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            return merge.lane_lint(self.co, target, self.host, base=BASE, unknown_ok=unknown_ok)

    def test_lane_lint_runs_each_batch_check_once_with_the_argv_checks_yml_gives(self):
        head = self.push_batch(BATCH)
        self.assertEqual(sorted(name for name, _ in self.found), sorted(BATCH_CI_STEPS),
                         "checks.yml's checks job does not hold exactly the four CI steps this suite lints")
        out = io.StringIO()
        rc = self.lane_lint(BATCH, out)
        text = out.getvalue()
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        # The lint's HEAD is the merge commit, but head.sha must be the pushed head: silent undo checks the lane's own commits against upstream.
        silent = self.stub_calls(script_of(dict(self.found)["Silent undo check"]))
        self.assertEqual(len(silent), 1, "the silent undo check ran %d times, want once: %s" % (len(silent), text))
        self.assertIn("--head", silent[0]["argv"], "the silent undo check was given no --head: " + text)
        given = silent[0]["argv"][silent[0]["argv"].index("--head") + 1]
        self.assertEqual(given, head, "the silent undo check was given %s, not the pushed head %s: %s" % (given[:9], head[:9], text))
        values = {"github.base_ref": BASE, "github.event.pull_request.head.sha": head}
        for name, ci_step in self.found:
            if name == STE:
                continue
            with self.subTest(check=name):
                want = expected_argv(ci_step, values)
                self.assertEqual(want[0], "python3", "checks.yml's run: of %s is not a python3 line" % name)
                calls = self.stub_calls(want[1])
                self.assertEqual(len(calls), 1, "%s: its script ran %d times, want once: %s" % (name, len(calls), text))
                self.assertEqual(calls[0]["argv"], want[1:], "%s: ran with %s, checks.yml gives %s" % (name, calls[0]["argv"], want[1:]))
        with self.subTest(check=STE):
            calls = self.stub_calls("ste-changed")
            self.assertEqual(len(calls), 1, "STE lint: ste-changed ran %d times, want once: %s" % (len(calls), text))
            argv = calls[0]["argv"]
            self.assertEqual(os.path.realpath(argv[0]), os.path.realpath(self.ste_path),
                             "STE lint ran a ste-changed other than the one beside ci-job")
            self.assertEqual(argv[1:], ["origin/" + BASE], "STE lint: ste-changed got %s, want origin/%s" % (argv[1:], BASE))
            with_ = step_with(dict(self.found)[STE])
            self.assertEqual(sorted(with_), ["fail", "scope"], "checks.yml's STE lint CI step has other with: keys than scope and fail")
            source = ste_changed_env(os.path.join(tl.REPO, "bin", "ste-changed"))
            self.assertIsNotNone(source, "bin/ste-changed builds no env dict with SCOPE")
            inputs = {"full_ste_audit": ""}  # the PR run: the input is empty
            self.assertEqual(source.get("SCOPE"), gh_eval(with_["scope"], inputs),
                             "bin/ste-changed sets SCOPE to other than the PR-path scope of checks.yml")
            self.assertEqual(source.get("FAIL"), gh_text(gh_eval(with_["fail"], inputs)),
                             "bin/ste-changed sets FAIL to other than the PR-path fail of checks.yml")

    def test_a_missing_check_script_refuses_and_never_passes(self):
        red_run = dict(self.found)["Red-run trailer"]
        self.push_batch(BATCH_MISSING, skip={script_of(red_run)})
        out = io.StringIO()
        with self.assertRaises(merge.Stop) as raised:
            self.lane_lint(BATCH_MISSING, out)
        self.assertNotIsInstance(raised.exception, merge.Liftable, "a missing check script reads as unknown, not as a failed check: " + out.getvalue())
        self.assertIn("FAILs:", str(raised.exception), "the refusal does not say the lint FAILs: " + out.getvalue())
        self.assertIn("Red-run trailer", str(raised.exception), "the refusal does not name the CI step whose script is missing: " + out.getvalue())
        self.assertEqual(tl.pass_lines(out.getvalue()), [], "a lint with a check script missing read as a pass: " + out.getvalue())

    def floor_steps(self):
        """checks.yml's two Python 3.9 floor CI steps, read from the real file by name: each runs the script the batch stubs."""
        found = real_ci_steps(FLOOR_NAMES)
        self.assertEqual([name for name, _ in found], list(FLOOR_NAMES), "checks.yml does not hold the two floor steps in this order")
        self.assertEqual([script_of(st) for _, st in found], [tl.FLOOR_CHECK, FLOOR_SUITE], "checks.yml's floor steps run other scripts than this suite reads")
        return found

    def test_a_present_floor_pair_passes_and_each_step_runs_once(self):
        self.push_batch(BATCH_FLOOR, found=self.floor_steps())
        out = io.StringIO()
        rc = self.lane_lint(BATCH_FLOOR, out)
        text = out.getvalue()
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        for script in (tl.FLOOR_CHECK, FLOOR_SUITE):
            calls = self.stub_calls(script)
            self.assertEqual(len(calls), 1, "%s ran %d times, want once: %s" % (script, len(calls), text))

    def test_a_missing_check_file_in_the_lint_tree_refuses_as_unknown_that_names_the_file(self):
        head = self.push_batch(BATCH_FLOOR, found=self.floor_steps())
        self.assertEqual(tm.sh(self.other, "git", "ls-tree", "--name-only", head, "--", tl.FLOOR_CHECK), tl.FLOOR_CHECK,
                         "the branch does not hold the check file the lint tree is made without")
        out = io.StringIO()
        with self.assertRaises(merge.Stop) as raised:
            self.lane_lint(BATCH_FLOOR, out, missing=(tl.FLOOR_CHECK,))
        self.assertIn("is unknown", str(raised.exception), "a missing check file did not read as unknown: " + out.getvalue())
        self.assertNotIsInstance(raised.exception, merge.Liftable, "a missing check file is liftable by --lint-unknown-ok: " + out.getvalue())
        self.assertIn(tl.FLOOR_CHECK, str(raised.exception), "the refusal does not name the missing check file: " + out.getvalue())
        self.assertEqual(tl.pass_lines(out.getvalue()), [], "a lint of a tree missing its check file read as a pass: " + out.getvalue())

    def test_a_missing_check_file_in_the_lint_tree_prints_no_floor_step_verdict(self):
        self.push_batch(BATCH_FLOOR, found=self.floor_steps())
        out = io.StringIO()
        with self.assertRaises(merge.Stop) as raised:
            self.lane_lint(BATCH_FLOOR, out, missing=(tl.FLOOR_CHECK,))
        text = str(raised.exception) + out.getvalue()  # the refusal carries the ci-job lines it read
        verdicts = [line for line in text.splitlines() if FLOOR_NAMES[0] in line and line.lstrip().startswith(("FAIL", "PASS", "unknown"))]
        self.assertEqual(verdicts, [], "the floor check printed a verdict, so a step ran before the lint refused the missing file: " + text)

    def test_a_reason_does_not_lift_a_missing_check_file_in_the_lint_tree(self):
        self.push_batch(BATCH_FLOOR, found=self.floor_steps())
        out = io.StringIO()
        with self.assertRaises(merge.Stop) as raised:
            self.lane_lint(BATCH_FLOOR, out, missing=(tl.FLOOR_CHECK,), unknown_ok="a reason the lint must not take")
        self.assertIn("is unknown", str(raised.exception), "a missing check file did not read as unknown with a reason given: " + out.getvalue())
        self.assertNotIsInstance(raised.exception, merge.Liftable, "a --lint-unknown-ok reason lifted a missing check file: " + out.getvalue())

    def test_a_missing_check_file_in_the_lint_tree_runs_no_later_floor_suite(self):
        self.push_batch(BATCH_FLOOR, found=self.floor_steps())
        out = io.StringIO()
        with self.assertRaises(merge.Stop):
            self.lane_lint(BATCH_FLOOR, out, missing=(tl.FLOOR_CHECK,))
        self.assertEqual(self.stub_calls(FLOOR_SUITE), [], "the floor suite ran after its check file was found missing: " + out.getvalue())

    def test_a_missing_workflow_file_in_the_lint_tree_refuses_as_unknown_that_names_the_file(self):
        head = self.push_batch(BATCH_FLOOR, found=self.floor_steps())
        self.assertEqual(tm.sh(self.other, "git", "ls-tree", "--name-only", head, "--", WORKFLOW_PATH), WORKFLOW_PATH,
                         "the branch does not hold the workflow file the lint tree is made without")
        out = io.StringIO()
        with self.assertRaises(merge.Stop) as raised:
            self.lane_lint(BATCH_FLOOR, out, missing=(WORKFLOW_PATH,))
        self.assertIn("is unknown", str(raised.exception), "a missing workflow file did not read as unknown: " + out.getvalue())
        self.assertNotIsInstance(raised.exception, merge.Liftable, "a missing workflow file is liftable by --lint-unknown-ok: " + out.getvalue())
        self.assertIn(WORKFLOW_PATH, str(raised.exception), "the refusal does not name the missing workflow file: " + out.getvalue())
        self.assertEqual(tl.pass_lines(out.getvalue()), [], "a lint of a tree missing its workflow file read as a pass: " + out.getvalue())

    def test_a_batch_whose_checks_job_runs_no_lint_step_refuses_as_unknown_and_never_passes(self):
        self.push_batch(BATCH_NO_LINT, found=NO_LINT_STEPS)
        root = tempfile.mkdtemp(prefix="lint-steps-", dir=tl.RUN_FOLDER)
        self.addCleanup(shutil.rmtree, root, True)
        tm.put(os.path.join(root, ".github", "workflows", "checks.yml"), workflow_text(NO_LINT_STEPS))
        plan = subprocess.run([sys.executable, merge.CI_JOB, "checks", "--lint", "--plan", "--base", "origin/" + BASE],
                              cwd=root, capture_output=True, text=True)  # the exit code is not read: a zero-step plan may exit 2
        self.assertEqual([ln for ln in plan.stdout.splitlines() if ln.startswith("would run ")], [],
                         "the checks job of the batch holds a lint step: " + plan.stdout)  # the scope
        out = io.StringIO()
        with self.assertRaises(merge.Liftable) as raised:
            self.lane_lint(BATCH_NO_LINT, out)
        self.assertIn("no lint CI step ran", str(raised.exception), out.getvalue())
        self.assertEqual(tl.pass_lines(out.getvalue()), [], "a lint run that picked no lint step read as a pass: " + out.getvalue())

    def test_a_lint_step_that_runs_only_off_a_pull_request_is_named_on_the_pass_line(self):
        self.push_batch(BATCH_PUSH_ONLY, found=self.found + [PUSH_ONLY_STEP])
        out = io.StringIO()
        rc = self.lane_lint(BATCH_PUSH_ONLY, out)
        text = out.getvalue()
        self.assertEqual(rc, 0, text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertIn(PUSH_ONLY, lines[0], text)

    def lint_under_home(self, name, knob=True):
        """A lane lint of BATCH with HOME at a fresh folder `name`, and XDG_CACHE_HOME and CI_JOB_NO_CACHE unset in the caller's env.
        -> (rc, output, the passes saved in the default pass folder under that HOME)."""
        home = os.path.join(self.t, name)
        os.makedirs(home)
        out = io.StringIO()
        with unittest.mock.patch.dict(os.environ, {"HOME": home}):
            os.environ.pop("XDG_CACHE_HOME", None)
            os.environ.pop("CI_JOB_NO_CACHE", None)
            rc = self.lane_lint(BATCH, out, knob=knob)
        folder = os.path.join(home, ".cache", "claude-settings", "ci-job-pass")
        saved = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        return rc, out.getvalue(), saved

    def test_a_lint_run_saves_no_pass_under_the_home_folder(self):
        """ci-job's rerun cache saves each passing step under XDG_CACHE_HOME or, with it unset, ~/.cache/claude-settings/ci-job-pass.
        A suite run must not write there: lane_lint sets CI_JOB_NO_CACHE. The control case below runs the same lint with that knob unset
        and must save its pass under HOME, so an empty folder here means the cache was off, not that no pass was there."""
        self.push_batch(BATCH)
        rc, text, saved = self.lint_under_home("home")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, "scope: the lint did not pass, so no pass was there to save: " + text)
        self.assertEqual(saved, [], "the rerun cache saved %d passes under the suite's HOME though lane_lint sets CI_JOB_NO_CACHE, so "
                         "the suite run writes the real pass folder\n%s" % (len(saved), text))

    def test_a_lint_run_without_the_knob_saves_its_pass_under_the_home_folder(self):
        """The control of the case above: the same lint with CI_JOB_NO_CACHE unset saves its pass under HOME. Each case has its own
        fixture, so the lane runs ci-job here and does not resume a pass saved by an earlier lint."""
        self.push_batch(BATCH)
        rc, text, saved = self.lint_under_home("home", knob=False)
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, "control, scope: the lint did not pass, so no pass was there to save: " + text)
        self.assertTrue(saved, "control: with CI_JOB_NO_CACHE unset the lint saved no pass under HOME, so the case before it could not see "
                        "a save: " + text)


class LintTreeFileMain(tl.LaneFixture):
    """`merge --lane-lint <ref>` through main(): a lint tree that lacks a file its head's git tree holds is UNKNOWN. The refusal exits 1
    (every lane-lint refusal does; exit 2 is argparse's usage code), names the file, runs no step, and --lint-unknown-ok never lifts it.
    The control is a head whose tree never held those files: this check does not stop it."""

    def setUp(self):
        super().setUp()
        self.use_ci_job(tl.PASSING, 0)  # a step that ran would pass: a refusal that ran one reads as a pass here

    def push_feat_files(self, files):
        """One commit on origin's feat, made from origin/feat with `files` ({path: text}) written: the head's git tree holds them.
        The lane checkout fetches it. -> the pushed sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        for path, text in files.items():
            tm.put(os.path.join(o, *path.split("/")), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", "feat: files the lint tree is made without")
        tm.sh(o, "git", "push", "-q", "origin", "feat")
        tm.sh(self.co, "git", "fetch", "-q", "origin")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def lint(self, head, *extra, missing=()):
        """merge --lane-lint <head> through main(), the lint tree made without `missing`. -> (rc, stdout and stderr together)."""
        with missing_from_lint_tree(missing):
            return self.run_lane("--lane-lint", head, *extra)

    def test_a_head_holding_the_floor_check_whose_lint_tree_lacks_it_exits_1_names_the_file_as_unknown_and_runs_no_step(self):
        head = self.push_feat_files({tl.FLOOR_CHECK: tl.LINT_TREE_FILE_TEXT})
        self.assertEqual(tm.sh(self.co, "git", "ls-tree", "--name-only", head, "--", tl.FLOOR_CHECK), tl.FLOOR_CHECK,
                         "the head's tree does not hold the file the lint tree is made without")
        rc, text = self.lint(head, missing=(tl.FLOOR_CHECK,))
        self.assertEqual(rc, 1, "a lint tree that lacks a file its head holds exits %r, want 1: %s" % (rc, text))
        self.assertIn("unknown", text, "the refusal does not say unknown: " + text)
        self.assertIn(tl.FLOOR_CHECK, text, "the refusal does not name the missing file: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a lint of a tree missing its file read as a pass: " + text)
        self.assertEqual(self.lint_calls(), [], "a lint step ran after its tree was found missing a file: " + text)

    def test_a_reason_does_not_lift_the_missing_floor_check_file(self):
        head = self.push_feat_files({tl.FLOOR_CHECK: tl.LINT_TREE_FILE_TEXT})
        self.assertEqual(tm.sh(self.co, "git", "ls-tree", "--name-only", head, "--", tl.FLOOR_CHECK), tl.FLOOR_CHECK,
                         "the head's tree does not hold the file the lint tree is made without")
        rc, text = self.lint(head, "--lint-unknown-ok", "a reason the lint must not take", missing=(tl.FLOOR_CHECK,))
        self.assertNotEqual(rc, 0, "--lint-unknown-ok lifted a lint tree that lacks a file its head holds: " + text)
        self.assertEqual(rc, 1, "a refusal that the reason does not lift exits %r, want 1: %s" % (rc, text))
        self.assertIn("unknown", text, "the refusal does not say unknown: " + text)
        self.assertIn(tl.FLOOR_CHECK, text, "the refusal does not name the missing file: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a lint of a tree missing its file read as a pass: " + text)
        self.assertEqual(self.lint_calls(), [], "a lint step ran after its tree was found missing a file: " + text)

    def test_a_head_holding_the_workflow_whose_lint_tree_lacks_it_exits_1_names_the_file_as_unknown_and_runs_no_step(self):
        head = self.push_feat_files({WORKFLOW_PATH: WORKFLOW})
        self.assertEqual(tm.sh(self.co, "git", "ls-tree", "--name-only", head, "--", WORKFLOW_PATH), WORKFLOW_PATH,
                         "the head's tree does not hold the workflow the lint tree is made without")
        rc, text = self.lint(head, missing=(WORKFLOW_PATH,))
        self.assertEqual(rc, 1, "a lint tree that lacks the workflow its head holds exits %r, want 1: %s" % (rc, text))
        self.assertIn("unknown", text, "the refusal does not say unknown: " + text)
        self.assertIn(WORKFLOW_PATH, text, "the refusal does not name the missing workflow: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a lint of a tree missing its workflow read as a pass: " + text)
        self.assertEqual(self.lint_calls(), [], "a lint step ran after its tree was found missing the workflow: " + text)

    def test_a_head_whose_tree_never_held_those_files_is_not_stopped_by_this_check(self):  # the control: green on the old code
        head = self.head("feat")
        self.assertEqual(tm.sh(self.co, "git", "ls-tree", "--name-only", head, "--", tl.FLOOR_CHECK, WORKFLOW_PATH), "",
                         "the head's tree holds a lint-tree file, so this is not the control")
        rc, text = self.lint(head)
        self.assertEqual(rc, 0, "a head that never held the lint-tree files was refused: " + text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        self.assertEqual(len(self.lint_calls()), 1, "the lint did not run once on the control head: " + text)


class CiJobHeadCopy(tl.LaneFixture):
    """The lane lint runs the head's own bin/ci-job as well, when the lane changes the tool. The base is the lane-merge repo: origin/main holds bin/ci-job
    and merge/merge.py (make_main_the_lane_merge_repo). The tool copy is the stub of CiJobStub, at self.stub. A head copy is the bin/ci-job of the lint
    tree: the lane's own, or the base's when the lane leaves bin/ci-job alone. Each stub logs its script path, so a case tells the copies apart."""

    def setUp(self):
        super().setUp()
        self.use_ci_job(tl.PASSING, 0)
        self.make_main_the_lane_merge_repo()

    def make_main_the_lane_merge_repo(self):
        """origin/main gets bin/ci-job, a logging stub that passes, and merge/merge.py: the two files of the repo that carries the tool."""
        self.push_main({"bin/ci-job": self.stub_text(tl.PASSING, 0),
                        "merge/merge.py": "# the lane-merge tool's file, held by the fixture\n"})
        self.main_sha = tm.sh(self.other, "git", "rev-parse", "HEAD")

    def scope(self, head):
        """The files the head changes against main, by sha, read in the second clone. Each case reads it before its runs: a run means something only
        when the lane touches what the case says."""
        return tm.sh(self.other, "git", "diff", "--name-only", f"{self.main_sha}...{head}").split()

    def copies(self):
        """-> (the tool copy's runs, the head copy's runs), from the stub's log. The tool copy runs self.stub; a head copy runs any other script."""
        calls = self.lint_calls()
        tool = [c for c in calls if c["script"] == os.path.realpath(self.stub)]
        return tool, [c for c in calls if c["script"] != os.path.realpath(self.stub)]

    def test_pr_touching_ci_job_runs_head_copy(self):
        head = self.push_lane({"bin/ci-job": self.stub_text(tl.PASSING, 0) + "# the lane's edit of the tool\n"}, from_main=True)
        self.assertIn("bin/ci-job", self.scope(head), "the lane does not change bin/ci-job, so the case probes no head copy")
        rc, text = self.lint_run("--lane-lint", head, head=head, runs=2)
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        tool, copy = self.copies()
        self.assertEqual(len(copy), 1, "the head copy of bin/ci-job did not run: " + text)
        self.assertEqual(copy[0]["script"], os.path.join(copy[0]["cwd"], "bin", "ci-job"), "the head copy is not the bin/ci-job of the lint tree")
        self.assertEqual(copy[0]["head_sha_env"], head, "the head copy did not get the pushed head as CI_JOB_HEAD_SHA")

    def test_head_copy_fail_fails_lint(self):
        head = self.push_lane({"bin/ci-job": self.stub_text([("FAIL", "head-only step")], 1)}, from_main=True)
        self.assertIn("bin/ci-job", self.scope(head), "the lane does not change bin/ci-job, so the case probes no head copy")
        rc, text = self.lint_run("--lane-lint", head, head=head, runs=None)
        self.assertNotEqual(rc, 0, "the lint passed though the head copy's own step FAILed: " + text)
        self.assertIn("head-only step", text, "the refusal does not name the head copy's FAIL: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line beside the head copy's FAIL: " + text)

    def test_pr_touching_ci_job_import_runs_head_copy(self):
        head = self.push_lane({"hooks/pin_note.py": "# the lane's edit to a module that ci-job imports\n"}, from_main=True)
        scope = self.scope(head)
        self.assertIn("hooks/pin_note.py", scope, "the lane does not change the imported module, so the case probes no import")
        self.assertNotIn("bin/ci-job", scope, "the lane changes bin/ci-job, so the run shows a touch, not an import")
        rc, text = self.lint_run("--lane-lint", head, head=head, runs=2)
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        tool, copy = self.copies()
        self.assertEqual(len(copy), 1, "the head copy of bin/ci-job did not run for an imported module: " + text)
        self.assertEqual(copy[0]["script"], os.path.join(copy[0]["cwd"], "bin", "ci-job"), "the head copy is not the bin/ci-job of the lint tree")
        self.assertEqual(copy[0]["head_sha_env"], head, "the head copy did not get the pushed head as CI_JOB_HEAD_SHA")

    def test_untouched_ci_job_runs_tool_copy(self):
        head = self.push_lane({"docs/lane-note.md": "# A lane note\n"}, from_main=True)
        touched = [p for p in self.scope(head) if p == "bin/ci-job" or p == "bin/verdict" or p.startswith(("hooks/", "lint/"))]
        self.assertEqual(touched, [], "the lane touches a file the head copy's trigger names, so the case is no control")
        rc, text = self.lint_run("--lane-lint", head, head=head)
        self.assertEqual(rc, 0, text)
        tool, copy = self.copies()
        self.assertEqual(copy, [], "a lane that changes nothing the tool reads ran a head copy: " + text)

    def test_a_head_copy_fail_is_not_hidden_by_a_saved_tool_pass(self):
        head = self.push_lane({"bin/ci-job": self.stub_text([("FAIL", "head-only step")], 1)}, from_main=True)
        self.assertIn("bin/ci-job", self.scope(head), "the lane does not change bin/ci-job, so the case probes no head copy")
        rc, text = self.lint_run("--lane-lint", head, head=head, runs=None)
        self.assertNotEqual(rc, 0, "the first lint passed though the head copy's own step FAILed: " + text)
        # A saved PASS of the tool copy may let the second lint skip that copy. The head copy has no saved PASS, so it must run and fail again.
        rc, text = self.run_lane("--lane-lint", head)
        self.assertNotEqual(rc, 0, "the second lint of the same head passed, so a saved PASS stood for the head copy: " + text)
        self.assertIn("head-only step", text, "the second lint does not name the head copy's FAIL: " + text)
        tool, copy = self.copies()
        self.assertEqual(len(copy), 2, "the second lint did not run the head copy: " + text)

    def test_a_hang_in_the_head_copy_is_not_lifted_by_an_unknown_reason(self):  # the head's own bin/ci-job reads a hang: refused as the tool's copy is
        head = self.push_lane({"bin/ci-job": self.stub_text([("unknown", "hang-probe")], 2, details={"hang-probe": tl.HANG_TEXT})}, from_main=True)
        self.assertIn("bin/ci-job", self.scope(head), "the lane does not change bin/ci-job, so the case probes no head copy")
        rc, text = self.lint_run("--lane-lint", head, "--lint-unknown-ok", "shellcheck is not on this box", head=head, runs=2)  # the tool's copy, then the head's
        self.assertNotEqual(rc, 0, "--lint-unknown-ok lifted a hang in the head's own bin/ci-job: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line beside the head copy's hang: " + text)
        self.assertIn("HANG hang-probe", text, "the refusal does not name the head copy's hang: " + text)

    BASE_IMPORT = "base_only_module"  # a made-up hooks module, so the tool's bin/ci-job does not import it; only the fixture's origin/main holds and imports it

    def make_base_import(self, module):
        """origin/main's bin/ci-job imports hooks/<module>.py, as bin/ci-job reaches its own hooks/ modules: a sys.path line first. main holds that
        module too, so the lint tree can run the import. The import list is read from this base copy, not from the tool checkout's."""
        script = ("import os, sys\n"
                  "sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), os.pardir, 'hooks'))\n"
                  f"import {module}  # the base's own import, which the tool's copy does not make\n") + self.stub_text(tl.PASSING, 0)
        self.push_main({"bin/ci-job": script, f"hooks/{module}.py": "# a module the base's bin/ci-job imports\n"})
        self.main_sha = tm.sh(self.other, "git", "rev-parse", "HEAD")

    def tool_ci_job_imports(self):
        """The module names this repo's bin/ci-job imports, read with ast: the case's precondition that the tool's copy makes no such import."""
        with open(os.path.join(tl.REPO, "bin", "ci-job"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
        return names

    def test_import_list_reads_the_base_copy(self):
        """The base's bin/ci-job imports a module the tool's copy does not. A lane that changes that module runs the head copy, so the import list
        is read from the base's bin/ci-job, not from the tool checkout's."""
        self.make_base_import(self.BASE_IMPORT)
        self.assertNotIn(self.BASE_IMPORT, self.tool_ci_job_imports(), "the tool's bin/ci-job imports the module, so the case probes no base import")
        head = self.push_lane({f"hooks/{self.BASE_IMPORT}.py": "# the lane's edit to a module the base's bin/ci-job imports\n"}, from_main=True)
        scope = self.scope(head)
        self.assertIn(f"hooks/{self.BASE_IMPORT}.py", scope, "the lane does not change the imported module, so the case probes no import")
        self.assertNotIn("bin/ci-job", scope, "the lane changes bin/ci-job, so the run shows a touch, not an import")
        rc, text = self.lint_run("--lane-lint", head, head=head, runs=None)
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        tool, copy = self.copies()
        self.assertEqual(len(copy), 1, "the head copy of bin/ci-job did not run for a module only the base's bin/ci-job imports: " + text)
        self.assertEqual(copy[0]["script"], os.path.join(copy[0]["cwd"], "bin", "ci-job"), "the head copy is not the bin/ci-job of the lint tree")
        self.assertEqual(copy[0]["head_sha_env"], head, "the head copy did not get the pushed head as CI_JOB_HEAD_SHA")

    def test_unreadable_base_ci_job_is_unknown_not_a_pass(self):
        """The base's bin/ci-job cannot be parsed, so its import list cannot be read. The lint stops as unknown: it does not pass by skipping the
        head-copy check that the list decides."""
        self.push_main({"bin/ci-job": "def broken(:\n"})
        self.main_sha = tm.sh(self.other, "git", "rev-parse", "HEAD")
        head = self.push_lane({"docs/lane-note.md": "# A lane note\n"}, from_main=True)
        self.assertNotIn("bin/ci-job", self.scope(head), "the lane changes bin/ci-job, so the case reads the lane's own copy, not the base's")
        rc, text = self.lint_run("--lane-lint", head, head=head, runs=None)
        self.assertNotEqual(rc, 0, "the lint passed though the base's bin/ci-job cannot be read, so its import list was skipped: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line beside an unreadable import list: " + text)
        self.assertIn("unknown", text, "the refusal does not say unknown: " + text)

    def push_lane_rename(self, src, dst):
        """The lane's push: one commit on feat, from origin/main, that moves src to dst with git mv. -> the pushed head."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/main")
        tm.sh(o, "git", "mv", src, dst)
        tm.sh(o, "git", "commit", "-q", "-m", f"lane: move {src} to {dst}")
        tm.sh(o, "git", "push", "-q", "-f", "origin", "feat")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def test_a_renamed_ci_job_is_said_to_be_renamed(self):
        """A lane that moves bin/ci-job to another name has no head copy, so the tool's copy runs alone. The lint says the file was renamed,
        never that the lane deleted it."""
        head = self.push_lane_rename("bin/ci-job", "bin/ci-job-moved")
        renames = tm.sh(self.other, "git", "diff", "-M", "--name-status", f"{self.main_sha}...{head}").splitlines()
        self.assertIn("R100\tbin/ci-job\tbin/ci-job-moved", renames, "the lane does not rename bin/ci-job, so the case probes no rename: " + str(renames))
        rc, text = self.lint_run("--lane-lint", head, head=head, runs=1)
        self.assertEqual(rc, 0, text)
        self.assertRegex(text, "renam", "the lint does not say the lane renamed bin/ci-job: " + text)
        self.assertNotRegex(text, "deletes bin/ci-job", "the lint says the lane deletes bin/ci-job, though the lane renamed it: " + text)


class CiJobRunTree(unittest.TestCase):
    """merge.ci_job_run runs bin/ci-job with tree=True: on Windows a timeout of the lint's run ends the whole process tree, not its leader alone.
    Why: lane lint and the draft step's ready checks both reach bin/ci-job through this one call. merge.sh is stubbed, so no ci-job starts."""

    def test_ci_job_run_asks_for_a_tree_run(self):
        calls = []

        def sh_stub(args, *rest, **kwargs):
            calls.append(kwargs)
            return 0, ""
        with unittest.mock.patch.object(merge, "sh", sh_stub):
            merge.ci_job_run(tl.RUN_FOLDER, "--help")
        self.assertEqual(len(calls), 1, "merge.ci_job_run made %d merge.sh calls, want one" % len(calls))
        self.assertIs(calls[0].get("tree"), True, "merge.ci_job_run runs bin/ci-job with no tree=True, so a timeout leaves its children running on Windows")


if __name__ == "__main__":
    unittest.main()
