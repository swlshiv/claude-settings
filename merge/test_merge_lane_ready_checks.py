#!/usr/bin/env python3
"""Ready check cases of `merge --ready` (decision merge-split-by-family): classes StepVerdictRows, ReadyChecks, PreReadyDeclared and
PreReadyBaseRun, moved out of merge/test_lane_lint.py.

Run: python3 merge/test_merge_lane_ready_checks.py
One class: python3 merge/test_merge_lane_ready_checks.py PreReadyDeclared

The fixtures stay in merge/test_lane_lint.py, the one home, and are read here as `tl.<name>`; no TestCase there is bound by name, so this
file collects only the classes below. The draft step's ready check runs the same bin/ci-job stub as the lane lint, through tl.CiJobStub.
Cost: the same process as test_lane_lint.py, with its import-time setup.
"""
import contextlib
import io
import json
import os
import re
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
from _test_standin import write_standin  # noqa: E402  the one home of a stand-in (lint/_test_standin.py)
from test_cheap_lints import ALSO_FAILS_ON_BASE, BASE_NOT_READ, PASSES_ON_BASE  # noqa: E402  the three base phrases, one home: lint/test_cheap_lints.py BaseRun
from workflow_steps import CHECKS_SUITE_JOBS, job_block, job_re, run_body, step_blocks, step_key  # noqa: E402  the one home of the step parser
import test_idle_prs as idle  # noqa: E402  the idle-red fake host (IdleHost) and its runs (one home: test_idle_prs.py); importing it runs none of its cases


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


DECLARED_READY = ["STE lint", "Windows split suite", "Cost line pins"]  # the checks-job steps the pre-ready run runs by name
SCAFFOLD_READY = "checks-rest:project-ops skill scaffold suite"  # the scaffold suite as a qualified ready check: its job checks-rest, its step below
SCAFFOLD_STEP = "project-ops skill scaffold suite"  # the same step's bare name, as checks.yml names it
ACTION_READY = "Rules and records move together"  # a listed action step of job checks (uses: $/actions/claude-md-cites): a tool that cannot run an action prints it as not run
ACTION_NOT_RUN = "--step named it, but it did not run (not run locally): an action (uses: $/actions/claude-md-cites); CI runs it"  # bin/ci-job's detail for that step on a tool that cannot run it
CODE_CHECK_READY = "Code check"  # the checks-job step that runs code_check.py (uses: $/actions/code-check): ruff, mypy, ShellCheck, tsc and the comment check
READY_WITH_ACTION = DECLARED_READY + [ACTION_READY]
SCOPE_READY = "Comment narration check"  # a listed run step gated on lint_comment_narration: a docs-only diff turns its flag off, so ci-job's scope skip wraps it
SCOPE_SKIP_TEXT = "CI's scope job skips it for this diff (.github/scripts/ci-scope.sh)"  # the scope skip's words, as bin/ci-job's if_held prints them
SCOPE_NOT_RUN = "--step named it, but it did not run (skipped): " + SCOPE_SKIP_TEXT  # bin/ci-job's detail for a listed step the scope script skips, wrapped by its --step line
REAL_MERGE_CONFIG = os.path.join(os.path.dirname(tl.HERE), ".github", "stamp.json")  # merge.readyChecks lives here
# The six CI-only checks a draft's ready run must read, so no CI rerun is paid to a cheap check. Each is one step of checks.yml, in any job, found by the script its run: line calls.
CHEAP_CHECK_SCRIPTS = ("lint/hook_catalog.py", "lint/check_retired_names.py", "lint/check_silent_undo.py",
                       "lint/check_ruling_kind.py", "lint/test_check_skill_model_rows.py", "lint/test_check_project_ops_roles.py")


def checks_text():
    with open(tl.CHECKS_YML, encoding="utf-8") as f:
        return f.read()


def checks_jobs(text):
    """Each job's name under `jobs:` in checks.yml, in file order. The job pattern is workflow_steps.job_re."""
    top = re.search(r"^jobs:", text, re.M)
    return [re.match(r"  ([\w-]+):", m.group(0)).group(1) for m in job_re(r"[\w-]+").finditer(text, top.end() if top else 0)]


def steps_named(name):
    """(job, step block) of each step named `name` in any job of checks.yml. step_blocks and step_key read them, so a commented-out line is no step."""
    text = checks_text()
    return [(job, st) for job in checks_jobs(text) for st in step_blocks(job_block(text, job) or "") if step_key(st, "name") == name]


def steps_running(script):
    """(job, step name) of each step in any job of checks.yml whose run: calls `script`, in file order."""
    text = checks_text()
    return [(job, step_key(st, "name")) for job in checks_jobs(text) for st in step_blocks(job_block(text, job) or "")
            if re.search(r"(?m)^\s*python3 %s(\s|$)" % re.escape(script), run_body(st) or "")]


def ready_row(job, name):
    """The merge.readyChecks entry of step `name` in `job`: the bare name in job checks, else `<job>:<name>`."""
    return name if job == "checks" else "%s:%s" % (job, name)


def cheap_check_steps(script):
    """The merge.readyChecks entries (ready_row) of the steps whose run: calls `script`, read from every job of checks.yml, so a step moved to another job is still found."""
    return [ready_row(job, name) for job, name in steps_running(script)]


# A script that runs in more than one step: its cheap check is the step named here, by its declared name. The other step runs
# the script in another mode (hook_catalog.py --decisions-listed, a lane's own row, decision lanes-run-no-full-ci-job).
CHEAP_CHECK_STEP = {"lint/hook_catalog.py": "Hook catalog check"}


def cheap_check_step(script):
    """The cheap check's entry (ready_row) for `script`: that of the step CHEAP_CHECK_STEP names when it runs `script`, else of the script's only step.
    None when no one step is it, so the caller's assert names the steps it read."""
    want = CHEAP_CHECK_STEP.get(script)
    found = [row for row in cheap_check_steps(script) if want is None or job_and_step(row)[1] == want]
    return found[0] if len(found) == 1 else None


def suite_step_names():
    """The names of the steps of checks.yml's suite jobs (workflow_steps.CHECKS_SUITE_JOBS) whose run: names a python test file: the steps
    bin/ci-job holds with the suites under --cheap-first --hold-suites. The stub is told these names, so it holds the steps ci-job would."""
    with open(tl.CHECKS_YML, encoding="utf-8") as f:
        text = f.read()
    names = []
    for job in CHECKS_SUITE_JOBS:
        names += [step_key(st, "name") for st in step_blocks(job_block(text, job) or "") if re.search(r"(?m)^\s*python3 \S*test_\S*\.py(\s|$)", run_body(st) or "")]
    return names


def real_ready_checks():
    """merge.readyChecks in the repo's own .github/stamp.json: the list the pre-ready run reads on this checkout."""
    with open(REAL_MERGE_CONFIG, encoding="utf-8") as f:
        return json.load(f).get("merge", {}).get("readyChecks") or []


def steps_for(failing=()):
    """The stub's steps for DECLARED_READY: each PASS, or FAIL when its name is in `failing`."""
    return [("FAIL" if name in failing else "PASS", name) for name in DECLARED_READY]


def verdict_line(out, verdict, name):
    """True when a line of `out` opens with the lowercase `verdict` word, then `name`: `fail open-PR clash ...` for the pre-ready run's
    verdict line. Case-sensitive, so ci-job's own `FAIL` line never reads as the pre-ready verdict."""
    return re.search(r"^%s %s\b" % (re.escape(verdict), re.escape(name)), out, re.M) is not None


SCAFFOLD_NOTE_START = "unknown scaffold"  # the words of the line that would say the scaffold suite was not run: no run prints one, since the suite is a ready check


def verdict_lines(out):
    """Every verdict line of a pre-ready run: a line that opens with `pass`, `fail` or `unknown`. The one-line-per-check count reads these."""
    return [line for line in out.splitlines() if re.match(r"(?:pass|fail|unknown) ", line)]


def scaffold_lines(out):
    """The lines of a run's output that say the scaffold suite was not run. A run that reads the suite prints none."""
    return [line for line in out.splitlines() if line.startswith(SCAFFOLD_NOTE_START)]


def step_names(argv):
    """The name after each --step of one ci-job argv, in order."""
    return [argv[i + 1] for i, arg in enumerate(argv) if arg == "--step"]


QUALIFIED_READY = re.compile(r"([a-z][a-z0-9_-]*):(.+)")  # the test's own split of a `<job>:<step>` entry; merge.py's parse is the product's


def job_and_step(entry):
    """-> (job, bare step) of one merge.readyChecks entry: a qualified entry names its job, a bare one is a step of job checks."""
    m = QUALIFIED_READY.fullmatch(entry)
    return (m.group(1), m.group(2)) if m else ("checks", entry)


class StepVerdictRows(unittest.TestCase):
    """merge.step_verdicts: one verdict per declared ready check, read from the ci-job stdout lines of the pre-ready run. Pure: no repo, no stub."""

    def test_a_pass_line_beside_a_fail_line_in_a_failing_run_reads_pass(self):  # F3
        rows = merge.step_verdicts(["FAIL STE lint: x", "PASS Cost line pins: ok"], ["STE lint", "Cost line pins"], "fail")
        self.assertEqual([(v, n) for v, n, _ in rows], [("fail", "STE lint"), ("pass", "Cost line pins")],
                         "a PASS line in a failing run did not read pass for its own check: %s" % rows)

    def test_a_declared_step_with_no_ci_job_line_reads_unknown_when_ci_job_exits_zero(self):  # F4
        rows = merge.step_verdicts(["PASS STE lint: ok"], ["STE lint", "Windows split suite"], "pass")
        self.assertEqual([(v, n) for v, n, _ in rows], [("pass", "STE lint"), ("unknown", "Windows split suite")],
                         "a declared step that ci-job never printed read as a pass on exit 0: %s" % rows)

    def test_a_cached_pass_line_reads_pass(self):
        line = "%-15s %s: %s" % ("PASS (cached)", "STE lint", "ok")  # ci-job's own line for a step its rerun cache answered
        rows = merge.step_verdicts([line], ["STE lint"], "pass")
        self.assertEqual([(v, n) for v, n, _ in rows], [("pass", "STE lint")],
                         "a PASS (cached) line read as %s, not as pass: %s" % (rows[0][0], rows))

    def test_control_every_declared_step_with_a_pass_line_in_a_passing_run_reads_pass(self):  # the green control of F3 and F4
        rows = merge.step_verdicts(["PASS STE lint: ok", "PASS Cost line pins: ok"], ["STE lint", "Cost line pins"], "pass")
        self.assertEqual([(v, n) for v, n, _ in rows], [("pass", "STE lint"), ("pass", "Cost line pins")], "a passing run with a PASS line per step did not read pass: %s" % rows)


class ReadyChecks(tl.CiJobStub, tm.RecordsEnv):
    """The ready check of the draft step (merge.draft_step): before a draft goes ready, the repo's declared merge.readyChecks
    run through ci-job as `checks --step NAME ... --base origin/<base>`, on the tree that would be pushed. A FAIL or an
    unknown stops the draft: nothing pushed, no ready mark, and no unknown-ok flag. The stub logs each run. Each red case
    asserts that run first, so a missing check fails there by name. On main a declared key is refused as an unknown field
    before the draft step runs, so the red cases never reach the draft step on main.

    The pre-ready run (`merge <pr> --ready` on a draft) also runs the open-PR clash check (CrossMeasure's pair read, against every
    open PR) and the debt retire check (DebtRetire's closed debt), both on the merge of the head with its base. The cases of that run
    use the names below. Each red case asserts `--ready` through its refusal (no ready mark, no push, a named verdict line) and
    the controls assert the same run on a clean draft, which the old code also passes.

    A ready check may name its job, `<job>:<step>`. A bare name is a step of job checks. The run makes one ci-job run per job, in the
    order the jobs first appear in the list, and each job's steps are read only from that run's own lines."""

    clash = tl.CrossMeasure.clash  # the pair read, run in the second clone: one home, CrossMeasure's
    commit_on = tl.CrossMeasure.commit_on
    own_writes = tl.CrossMeasure.own_writes
    pr_writes = tl.CrossMeasure.pr_writes
    listing = tl.CrossMeasure.listing
    contains = tl.LaneLint.contains
    pr_on_debt = tm.DebtRetire.pr_on_debt  # the closed debt and its failing Retire test: one home, test_merge.py's DebtRetire

    def pre_ready_lane(self, declared=DECLARED_READY):
        """The base declares the pre-ready steps, and PR 7 (feat, this session's own) is a draft. Open PRs of other sessions come from each case."""
        self.declare(list(declared))
        self.host.body = tl.lane_body(tl.OWN)
        self.host.pulls = {}
        self.host.draft = True

    def clashing_pair(self, n=8, draft=False):
        """feat (PR 7) and open PR n of another session both change shared.txt. Each merges clean with main, and the two conflict. draft: PR n is a
        draft. -> (head, PR n's head)."""
        self.own_writes({"shared.txt": "lane 7\n"})
        other = self.pr_writes(n, {"shared.txt": "lane %d\n" % n}, tl.lane_body(tl.OTHER), draft=draft)
        head = self.head("feat")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(other, "origin/main"), "clean", "precondition: PR %d does not merge clean with main, so the clash is not the pair the case names" % n)
        self.assertEqual(self.clash(head, other), "conflict", "precondition: the lane head and PR %d do not clash, so the case probes nothing" % n)
        return head, other

    def pre_ready(self):
        """`merge 7 --ready` on the draft. -> (rc, stdout and stderr together). Nothing else is run."""
        rc, out, err = self.run_args("7", "--ready")
        return rc, out + err

    def refs_but(self, text, ref):
        """The ls-remote lines of `text` (a self.refs() read) without the line for refs/heads/`ref`."""
        return [line for line in text.splitlines() if not line.endswith("\trefs/heads/" + ref)]

    def runs_split(self, base):
        """-> (head runs, base reads) of the stub's calls. A failing check is read once more in a copy checked out at origin/`base`, so the stub
        logs that commit as the run's head; a head run logs the tree the ready check would push, and the lane head is never that commit here."""
        base_sha = self.head(base)
        self.assertNotEqual(self.head("feat"), base_sha, "premise: the lane head is the base commit, so the head and base runs cannot be told apart")
        calls = self.lint_calls()
        return [c for c in calls if c["head"] != base_sha], [c for c in calls if c["head"] == base_sha]

    def fault_merge_read(self, sha):
        """Every git merge-tree that names commit `sha` exits 128, a read git cannot answer (merge_tree reads that as unknown). Every other git call runs for real."""
        real_sh = merge.sh

        def faulted(args, *rest, **kwargs):
            if "merge-tree" in args and sha in args:
                return 128, "fatal: injected read failure"
            return real_sh(args, *rest, **kwargs)
        patch = unittest.mock.patch.object(merge, "sh", faulted)
        patch.start()
        self.addCleanup(patch.stop)

    def assert_step_refused_by_name(self, name):
        """A stub step `name` FAILs. The pre-ready run prints its `fail <name>` verdict line, refuses the ready mark and pushes nothing."""
        self.pre_ready_lane()
        self.use_ci_job(steps_for([name]), 1)
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "fail", name), "the pre-ready run printed no `fail %s` line for a failing %s step: %s" % (name, name, out))
        self.assertEqual(rc, 1, "a failing %s step did not refuse the pre-ready run: %s" % (name, out))
        self.assertEqual(self.host.readies, [], "a failing %s step marked the draft ready: %s" % (name, out))
        self.assertEqual(self.refs(), refs_before, "the pre-ready run pushed beside a failing %s step: %s" % (name, out))

    def setUp(self):
        with unittest.mock.patch.object(tempfile, "tempdir", tl.RUN_FOLDER):  # Env.setUp makes its repos in the temp dir: keep them in this run's folder
            super().setUp()
        self.use_fake_records()
        self.init_stub()
        self.on("feat", {merge.RECORDS_PAGE: tm.page()})  # a current page: a draft with no debt rebuilds nothing, pushes nothing, and marks ready; a case that stales the page pushes on purpose

    def declare(self, names, stamp_kinds=False, **fields):  # glossary-ok: the repo's stamp.json config, a name kept unchanged, not a Verified line
        """Put the base's stamp on main with merge.readyChecks `names` (None: no key), and `fields` set in the merge block. Stamp kinds stay off, so no claim,
        unless stamp_kinds gives the repo's own kinds: a claim head needs its pending record."""
        block = dict(tm.CONFIG["merge"], **fields)
        if names is not None:
            block["readyChecks"] = names
        kinds = tm.CONFIG["kinds"] if stamp_kinds else []
        tm.put_base_config(self, json.dumps(dict(tm.CONFIG, kinds=kinds, merge=block)))

    def stale_feat(self):
        """feat carries a debt its page does not list, so a draft run rebuilds the page and would push it."""
        self.on("feat", {"debts/gap-one.md": tm.DEBT_TEXT})

    def base_stamp(self, base, names, **fields):  # glossary-ok: the repo's stamp.json config, a name kept unchanged, not a Verified line
        """A branch `base` on origin, made from main, whose stamp declares `names`. The pull request's base becomes it:
        a pull request's config is read from its own base, so the declaration lives there."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", base, "origin/main")
        tm.put(os.path.join(o, ".github", "stamp.json"), json.dumps(dict(tm.CONFIG, merge=dict(tm.CONFIG["merge"], readyChecks=names, **fields))))
        tm.sh(o, "git", "commit", "-qam", f"{base}: declare the ready checks")
        tm.sh(o, "git", "push", "-q", "origin", base)
        self.host.base = base

    def none_draft(self, stamp_kinds=False):  # glossary-ok: the repo's stamp.json config, a name kept unchanged, not a Verified line
        """PR 7 is a draft under requiredChecks "none" whose base declares READY_WITH_ACTION, and every step of the stub passes."""
        self.declare(list(READY_WITH_ACTION), stamp_kinds=stamp_kinds, requiredChecks="none")  # glossary-ok: the repo's stamp.json config, a name kept unchanged, not a Verified line
        self.as_draft()

    def as_draft(self):
        """The host's PR 7 is this lane's draft, and every step of READY_WITH_ACTION passes."""
        self.host.body, self.host.pulls, self.host.draft = tl.lane_body(tl.OWN), {}, True
        self.use_ci_job([("PASS", name) for name in READY_WITH_ACTION], 0)

    def asked_steps(self, base="main"):
        """The steps the ci-job runs of the head have been asked for so far."""
        return [n for call in self.runs_split(base)[0] for n in step_names(call["argv"])]

    def join_refusal(self):
        """The join's lane-lint read, the one `merge 7 --confirm` asks under "none". -> "" when a PASS counts, else the refusal.
        The rollup reads not green, as with no CI: FakeHost.checks is the merge queue's scripted answer, not the check rows rollup_green reads."""
        try:
            with unittest.mock.patch.object(merge, "rollup_green", lambda h, n, head: False):
                merge.lint_check(self.host, 7, dict(self.host.pr(7), branch="feat"), self.co, merge.DEFAULT_CONFIG)
        except merge.Stop as e:
            return str(e)
        return ""

    def take_posted(self):
        """The newest comment the run posted goes into the repo's comment list, as GitHub would list it. -> its lines."""
        body = self.host.posted[-1][1]
        self.host.comments = [*self.host.comments, dict(tm.lint_comment(100 + len(self.host.comments), self.head("feat")), body=body)]
        return body.splitlines()

    def assert_posted_the_line(self, head, out):
        self.assertEqual([n for n, _ in self.host.posted], [7], "want one lane-lint comment on #7 that says the ready checks ran: " + out)
        lines = self.host.posted[0][1].splitlines()
        for want in ("Head: " + head, "Result: PASS", tm.READY_RAN_LINE):
            self.assertIn(want, lines, "the posted comment lacks the line %r: %s" % (want, lines))

    def none_draft_with_pass(self, base, ran):
        """A draft under requiredChecks "none" on base `base`, whose head holds a lane-lint PASS; `ran`: the PASS says the ready checks ran.
        -> (rc, output, head, the steps the ci-job runs of the head were asked for)."""
        self.declare(list(READY_WITH_ACTION), requiredChecks="none")
        self.host.body, self.host.pulls, self.host.draft = tl.lane_body(tl.OWN), {}, True
        if base != "main":
            self.base_stamp(base, list(READY_WITH_ACTION), requiredChecks="none")  # glossary-ok: the repo's stamp.json config, a name kept unchanged, not a Verified line
        head = self.head("feat")
        self.host.comments = [tm.lint_comment(2, head, ready=ran)]
        self.use_ci_job([("PASS", name) for name in READY_WITH_ACTION], 0)
        rc, out = self.pre_ready()
        return rc, out, head, [n for call in self.runs_split(base)[0] for n in step_names(call["argv"])]

    def assert_runs_only_the_body_rows(self, base):
        rc, out, head, asked = self.none_draft_with_pass(base, True)
        self.assertEqual(rc, 0, out)
        self.assertEqual(asked, [ACTION_READY], "want only the row that reads the PR body run again; the PASS says the others ran: " + out)
        self.assertEqual(self.host.readies, [7], out)
        self.assertNotIn("draft run on GitHub", out, "a repo with no CI names a run on GitHub as the source: " + out)
        self.assertRegex(out, r"(?i)lane-lint PASS.*%s|%s.*lane-lint PASS" % (head[:9], head[:9]), "no line names the lane-lint PASS on the head as the source: " + out)

    def test_a_draft_under_none_with_a_pass_that_ran_the_ready_checks_runs_only_the_body_rows(self):
        self.assert_runs_only_the_body_rows("main")

    def test_the_same_holds_on_a_base_that_is_not_the_default(self):
        self.assert_runs_only_the_body_rows("side")

    def test_a_draft_under_none_with_a_pass_that_does_not_say_they_ran_runs_every_row(self):
        rc, out, head, asked = self.none_draft_with_pass("main", False)
        self.assertEqual(rc, 0, out)
        every = sorted(bare for _job, bare in map(job_and_step, READY_WITH_ACTION))
        self.assertEqual(sorted(asked), every, "a PASS that names no ready checks covered a row: " + out)
        self.assert_posted_the_line(head, out)
        self.take_posted()
        self.assertEqual(self.join_refusal(), "", "the join does not count the PASS that --ready posted")
        self.host.draft = True  # returned to draft and marked ready again, at the same head
        rc, out = self.pre_ready()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.asked_steps()[len(asked):], [ACTION_READY], "a second ready mark of the same head ran the rows again: " + out)

    def test_a_draft_under_none_posts_no_ready_line_without_a_pass_of_this_head_or_a_passing_row(self):
        cases = (("no lane-lint PASS", None, False, False), ("the newest lint of the head is a FAIL", "FAIL", False, False),
                 ("a PASS of an older head, then a commit", "PASS", True, False), ("a PASS with the line of an older head, then a commit", "ran", True, False),
                 ("a ready row fails", "PASS", False, True))
        self.none_draft()
        for i, (label, lint, moves, fails) in enumerate(cases):
            with self.subTest(label):
                self.host.posted, self.host.draft = [], True
                head = self.head("feat")
                self.host.comments = [] if lint is None else [tm.lint_comment(2, head, "PASS" if lint == "ran" else lint, ready=lint == "ran")]
                if moves:
                    self.on("feat", {"more-%d.txt" % i: "a commit the lint never read\n"})
                if fails:
                    self.use_ci_job([("FAIL", READY_WITH_ACTION[0]), *(("PASS", name) for name in READY_WITH_ACTION[1:])], 1)
                ran = len(self.lint_calls())
                rc, out = self.pre_ready()
                self.assertEqual(self.host.posted, [], "--ready posted a comment for a head with no PASS to add the line to: " + out)
                if not fails:
                    self.assertNotEqual(rc, 0, "with no lane-lint PASS and no CI, --ready went on: " + out)
                    self.assertEqual(len(self.lint_calls()), ran, "with no lane-lint PASS and no CI, a ready row still ran: " + out)
                    self.assertEqual(verdict_lines(out), [], "with no lane-lint PASS and no CI, a row verdict was printed: " + out)
                    self.assertEqual(self.host.readies, [], "a head with no lane-lint PASS was marked ready: " + out)
                    self.assertEqual(len([line for line in out.splitlines() if "--lane-lint 7" in line]), 1,
                                     "want the one remedy, the lane lint: " + out)
                    self.assertNotEqual(self.join_refusal(), "", "the join counts a head with no lane-lint PASS of its own: " + out)
        with self.subTest("control: the PASS could not be read, so today's path runs and says unknown"):
            self.host.posted, self.host.readies[:], self.host.draft, self.host.comments = [], [], True, []
            self.use_ci_job([("PASS", name) for name in READY_WITH_ACTION], 0)
            ran = len(self.lint_calls())
            with unittest.mock.patch.object(self.host, "issue_comments", side_effect=merge.Stop("HTTP 502: the comments read failed")):
                rc, out = self.pre_ready()
            self.assertGreater(len(self.lint_calls()), ran, "a PASS read that failed was taken as no PASS, so no row ran: " + out)
            self.assertIn("could not be read", out, "a PASS read that failed is not named as unknown: " + out)
        def fetch_fails(cwd, *a, **k):
            if not failed and a[0] == "fetch" and "+refs/heads/feat:refs/remotes/origin/feat" in a:
                failed.append(a)
                return 128, "fatal: the branch fetch failed"
            return real_git(cwd, *a, **k)

        def source_unread(number):
            failed.append(number)
            raise merge.Stop("HTTP 502: the source comments read failed")

        real_git, body = merge.git, self.host.body
        for carry in ("the branch fetch for an older head's PASS", "the comments of the source the body replaces"):
            with self.subTest("a carried PASS whose read fails is unknown, not missing", read=carry):
                self.host.posted, self.host.readies[:], self.host.draft, self.host.comments, failed = [], [], True, [], []
                patches = []
                if carry.startswith("the branch"):
                    self.host.comments = [tm.lint_comment(2, self.head("feat"))]
                    self.on("feat", {"carry-unread.txt": "a commit the lint never read\n"})
                    patches.append(unittest.mock.patch.object(merge, "git", side_effect=fetch_fails))
                else:
                    self.host.body = body + "\nReplaces #5\n"
                    patches.append(unittest.mock.patch.object(self.host, "source_comments", source_unread, create=True))
                self.use_ci_job([("PASS", name) for name in READY_WITH_ACTION], 0)
                ran = len(self.lint_calls())
                try:
                    with patches[0]:
                        rc, out = self.pre_ready()
                finally:
                    self.host.body = body
                self.assertTrue(failed, "premise: the run never made the read that fails: " + out)
                self.assertGreater(len(self.lint_calls()), ran, "a failed read of a carried PASS was taken as no PASS, so no row ran: " + out)
                self.assertIn("could not be read", out, "a failed read of a carried PASS is not named as unknown: " + out)
        with self.subTest("control: a repo whose CI is on runs its rows with no lane-lint PASS"):
            self.host.posted, self.host.readies[:], self.host.draft, self.host.comments = [], [], True, []
            self.declare(list(READY_WITH_ACTION))
            self.use_ci_job([("PASS", name) for name in READY_WITH_ACTION], 0)
            ran = len(self.lint_calls())
            rc, out = self.pre_ready()
            self.assertEqual(rc, 0, "a repo with CI stopped at a missing lane-lint PASS: " + out)
            self.assertGreater(len(self.lint_calls()), ran, "a repo with CI ran no ready row: " + out)

    def test_a_draft_under_none_posts_the_ready_line_on_a_head_a_pass_carries_to(self):
        self.none_draft()
        for label in ("a clean merge of main on top of the linted head", "a replaced source with the same tree"):
            with self.subTest(label):
                self.host = tm.GitCommitsHost(self.co, self.other)  # the carry walks real parents and asks whether main holds the second one
                self.as_draft()
                o = self.other
                tm.sh(o, "git", "fetch", "-q", "origin")
                if label.startswith("a clean"):
                    linted = self.head("feat")
                    self.host.comments = [tm.lint_comment(2, linted)]
                    self.on("main", {"main-moved.txt": "main\n"})
                    tm.sh(o, "git", "fetch", "-q", "origin")
                    tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
                    tm.sh(o, "git", "merge", "-q", "--no-ff", "-m", "merge main", "origin/main")
                    tm.sh(o, "git", "push", "-q", "origin", "feat")
                else:
                    head = self.head("feat")
                    linted = tm.sh(o, "git", "commit-tree", head + "^{tree}", "-p", "origin/main", "-m", "the source")
                    tm.sh(o, "git", "push", "-q", "origin", linted + ":refs/heads/source5")
                    tm.sh(self.co, "git", "fetch", "-q", "origin")
                    self.host.body += "\nReplaces #5\n"
                    self.host.comments = []
                    source = tm.lint_comment(3, linted, n=5)["body"]
                    self.host.source_comments = lambda m: ({}, {5: [source]} if m == 5 else {})
                head = self.head("feat")
                self.assertNotEqual(head, linted, "premise: the live head is the linted head")
                self.host.posted = []
                rc, out = self.pre_ready()
                self.assertEqual(rc, 0, out)
                self.assert_posted_the_line(head, out)
                others = [l for l in self.host.posted[0][1].splitlines() if not l.startswith("Head: ")]
                self.assertTrue(any(linted[:9] in l for l in others), "the comment does not name the linted head %s: %s" % (linted[:9], others))
                self.take_posted()
                self.assertEqual(self.join_refusal(), "", "the join does not count the PASS that --ready posted")

    def test_a_draft_under_none_posts_the_ready_line_before_a_ready_mark_left_to_a_person(self):
        for label in ("the host refuses the ready mark", "a Record-claim head"):
            with self.subTest(label):
                claim = label.startswith("a Record")
                self.none_draft(stamp_kinds=claim)  # glossary-ok: the repo's stamp.json config, a name kept unchanged, not a Verified line
                if claim:
                    self.claim_head()
                self.host.ready_refuse = None if claim else "the mark was refused"
                head = self.head("feat")
                self.host.posted, self.host.comments = [], [tm.lint_comment(2, head)]
                rc, out = self.pre_ready()
                self.assertIn("ready by hand" if claim else "the mark was refused", out, "premise: the run did not leave the ready mark to a person: " + out)
                self.assert_posted_the_line(head, out)
                self.take_posted()
                self.assertEqual(self.join_refusal(), "", "a ready mark set by hand is not counted: " + out)

    def test_a_draft_under_none_whose_ready_line_cannot_be_posted_says_so_and_gives_the_remedy(self):
        self.none_draft()
        self.host.comments = [tm.lint_comment(2, self.head("feat"))]
        logins = []

        def refused(n, body):
            logins.append(getattr(self.host, "post_as", None))
            raise merge.Stop("HTTP 500: the comment was refused")
        self.host.post_comment = refused
        rc, out = self.pre_ready()
        self.assertEqual(logins, [merge.GH_DEFAULT_LOGIN], "want one post, as the login whose PASS counts: " + out)
        self.assertIn("the lane-lint comment was not posted on #7", out, "a failed post is not said: " + out)
        self.assertTrue(self.host.readies == [] or "--lane-lint 7" in out, "a silent ready mark that the join refuses: " + out)
        self.assertIn(tm.READY_RAN_LINE, out, "the text does not give the comment to post: " + out)

    def test_a_declared_step_that_fails_stops_the_draft_before_any_push_or_ready(self):
        self.declare(["check invariants"])
        self.stale_feat()
        self.use_ci_job([("FAIL", "check invariants")], 1)
        refs_before = self.refs()
        rc, out = self.draft_confirm()
        runs, base_reads = self.runs_split("main")
        self.assertEqual(len(runs), 1, "the ready check did not run the declared step once on the head: " + out)
        self.assertEqual(len(base_reads), 1, "the failing step was not read once on the base: " + out)
        self.assertEqual(step_names(base_reads[0]["argv"]), ["check invariants"], "the base read did not run the failing step alone: " + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "a page was pushed on a red ready check")
        self.assertEqual(self.host.readies, [], "the pull request went ready on a red ready check")
        self.assertNotIn("ready after its draft run shows", out)

    def test_pre_ready_refuses_a_head_config_whose_requiredChecks_the_running_tool_does_not_know(self):
        self.assertNotIn(tl.UNKNOWN_REQUIRED, merge.PINNED_STRINGS, "premise: the running tool takes %r, so the head stamp is one it does not refuse" % tl.UNKNOWN_REQUIRED)
        self.pre_ready_lane()
        head = self.own_writes({tl.CONFIG_PATH: tl.config_on_main(self, requiredChecks=tl.UNKNOWN_REQUIRED)})
        names = tm.sh(self.other, "git", "diff", "--name-only", "origin/main...%s" % head).split()
        self.assertIn(tl.CONFIG_PATH, names, "precondition: the draft's diff against origin/main does not touch %s, so the case probes nothing" % tl.CONFIG_PATH)
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertEqual(rc, 1, "the ready run did not refuse a head stamp the running tool does not know: " + out)
        tl.assert_refused_head_config(self, out, tl.REFUSED_REQUIRED)
        self.assertEqual(self.host.readies, [], "the draft went ready on a head stamp the running tool does not know: " + out)
        self.assertEqual(self.refs(), refs_before, "the ready run pushed a ref beside a head stamp the running tool does not know: " + out)

    def test_pre_ready_stops_with_the_config_line_when_the_base_cannot_be_fetched(self):
        self.pre_ready_lane()
        head = self.own_writes({"own.txt": "lane 7\n"})
        tl.use_missing_base(self)
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertNotEqual(rc, 0, "the ready run passed on a PR whose base origin does not hold: " + out)
        self.assertEqual(self.host.readies, [], "the draft went ready on a base it could not fetch: " + out)
        self.assertEqual(self.refs(), refs_before, "the ready run pushed a ref on a base it could not fetch: " + out)
        tl.assert_unknown_config_line(self, out, head)

    def test_pre_ready_stops_with_the_config_line_when_the_diff_against_the_base_cannot_be_read(self):
        self.pre_ready_lane()
        head = self.own_writes({"own.txt": "lane 7\n"})  # the head touches no stamp: the diff is still needed to say so
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        hits = []
        with tl.head_config_read_fails("diff", hits):
            rc, out = self.pre_ready()
        self.assertTrue(hits, "precondition: the refusal's diff read never ran, so the case probes nothing: " + out)
        self.assertNotEqual(rc, 0, "the ready run passed although the diff that judges the config could not be read: " + out)
        self.assertEqual(self.host.readies, [], "the draft went ready although the diff that judges the config could not be read: " + out)
        self.assertEqual(self.refs(), refs_before, "the ready run pushed a ref although the diff that judges the config could not be read: " + out)
        tl.assert_unknown_config_line(self, out, head)

    def test_declared_steps_that_pass_run_ci_job_once_on_the_pr_head_and_mark_ready(self):  # red on the old code: the step pushed a page
        names = ["check invariants", "records page"]  # two steps, one run
        self.declare(names)
        self.stale_feat()
        self.use_ci_job([("PASS", name) for name in names], 0)
        before = self.head()
        rc, out = self.draft_confirm()
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the ready check ran ci-job %d times, want once: %s" % (len(runs), out))
        self.assertEqual(runs[0]["head"], before, "the check ran on a tree other than the pull request's head")
        argv = runs[0]["argv"]
        self.assertEqual(argv[:1], ["checks"], out)
        self.assertNotIn("--lint", argv, out)
        self.assertEqual([argv[i + 1] for i, arg in enumerate(argv) if arg == "--step"], names, out)
        self.assertIn("--base", argv, out)
        self.assertEqual(argv[argv.index("--base") + 1], "origin/main", out)
        self.assertEqual(self.head(), before, "the draft step pushed a commit: " + out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], "the draft step did not mark the draft ready: " + out)

    def test_a_declared_step_that_passes_on_a_current_page_runs_ci_job_on_the_pr_head(self):
        self.declare(["check invariants"])  # the setUp page is current: nothing to rebuild or push
        self.use_ci_job([("PASS", "check invariants")], 0)
        before = self.head()
        rc, out = self.draft_confirm()
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the ready check ran ci-job %d times, want once: %s" % (len(runs), out))
        self.assertEqual(runs[0]["head"], before, "the ready check ran on a tree other than the PR head")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], out)

    def test_a_declared_name_with_no_step_refuses_as_unknown_with_no_unknown_ok_escape(self):
        self.declare(["no such step"])
        self.stale_feat()
        self.use_ci_job([("unknown", "no such step")], 2)
        refs_before = self.refs()
        rc, out = self.draft_confirm()
        self.assertEqual(len(self.lint_calls()), 1, "the declared name did not reach ci-job: " + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "a page was pushed on an unknown ready check")
        self.assertEqual(self.host.readies, [], "the pull request went ready on an unknown ready check")
        self.assertNotIn("--lint-unknown-ok", out, "the ready check offers the lint's unknown-ok flag")
        self.assertNotIn("ready after its draft run shows", out)

    def test_a_declared_step_that_fails_on_a_non_default_base_still_stops_the_draft(self):
        self.base_stamp("integ", ["check invariants"])
        self.assertFalse(self.contains(self.head("feat"), self.head("integ")), "precondition: the head holds the base's tip, so the merge is the head and the case probes nothing")
        self.use_ci_job([("FAIL", "check invariants")], 1)
        rc, out = self.draft_confirm()
        runs, base_reads = self.runs_split("integ")
        self.assertEqual(len(runs), 1, "the ready check did not run on a non-default base: " + out)
        self.assertEqual(len(base_reads), 1, "the failing step was not read once on the non-default base: " + out)
        self.assertIn("--base", base_reads[0]["argv"], out)
        self.assertEqual(base_reads[0]["argv"][base_reads[0]["argv"].index("--base") + 1], "origin/integ", "the base read did not name origin/integ: " + out)
        self.assertIn("--base", runs[0]["argv"], out)
        self.assertEqual(runs[0]["argv"][runs[0]["argv"].index("--base") + 1], "origin/integ", out)
        parents = tm.sh(self.co, "git", "rev-list", "--parents", "-n", "1", runs[0]["head"]).split()[1:]
        self.assertEqual(parents, [self.head("feat"), self.head("integ")],
                         "the ready check ran on %s, not on the dry merge of the PR head with integ: %s" % (runs[0]["head"][:9], out))
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.host.readies, [], out)

    def test_a_record_claim_head_that_fails_its_declared_step_gets_no_ready_by_hand_remedy(self):
        self.declare(["check invariants"], stamp_kinds=True)  # the config first: a merge after the claim would hide its trailer
        self.claim_head()
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", "origin/feat").strip(), "D-002")  # precondition: a claim head
        self.use_ci_job([("FAIL", "check invariants")], 1)
        refs_before = self.refs()
        rc, out = self.draft_confirm()
        runs, base_reads = self.runs_split("main")
        self.assertEqual(len(runs), 1, "the Record-claim head's ready check did not run: " + out)
        self.assertEqual(len(base_reads), 1, "the failing step was not read once on the base: " + out)
        self.assertNotIn("ready by hand", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "a push on a red ready check")
        self.assertEqual(self.host.readies, [], out)

    def test_a_record_claim_head_with_no_declared_ready_check_keeps_the_manual_ready_remedy(self):  # the control
        self.claim_head()  # the seed's own stamp: stamp kinds on, no ready checks declared
        self.use_ci_job([("PASS", "check invariants")], 0)
        refs_before = self.refs()
        rc, out = self.draft_confirm()
        self.assertEqual(self.lint_calls(), [], "ci-job ran with no ready checks declared")
        self.assertIn("ready by hand", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, out)
        self.assertEqual(self.host.readies, [], out)

    def test_a_repo_that_declares_no_ready_checks_marks_ready_and_runs_no_ci_job(self):  # the control: the setUp page is current, so the draft is marked ready with no push
        self.declare(None)
        self.use_ci_job([("PASS", "check invariants")], 0)
        rc, out = self.draft_confirm()
        self.assertEqual(self.lint_calls(), [], "ci-job ran with no ready checks declared")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], out)

    def test_a_repo_that_declares_no_ready_checks_says_so_in_one_line(self):
        self.declare(None)
        self.stale_feat()
        self.use_ci_job([("PASS", "check invariants")], 0)
        rc, out = self.draft_confirm()
        notes = [line for line in out.splitlines() if "declares no ready checks" in line.lower()]
        self.assertEqual(len(notes), 1, out)
        self.assertEqual(rc, 0, out)


    def test_pre_ready_refuses_a_draft_that_clashes_with_an_open_pr_of_another_session(self):  # the open-PR clash scope is every open PR, not the lane
        self.pre_ready_lane()
        head, other = self.clashing_pair()
        self.assertFalse(tl.same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is in this lane, so the case probes no all-PR scope")
        self.assertFalse(self.host.pulls[8]["draft"], "precondition: PR 8 is a draft, so the case probes no clash with a ready PR")
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "fail", "open-PR clash"), "the pre-ready run printed no `fail open-PR clash` line for open PR #8: " + out)
        self.assertEqual(rc, 1, "a clash with open PR #8 did not refuse the pre-ready run: " + out)
        self.assertTrue(tl.names_pr(out, 8), "the clash line does not name PR #8: " + out)
        self.assertIn("shared.txt", out, "the clash line does not name the clashing file: " + out)
        self.assertEqual(self.host.readies, [], "a draft that clashes with PR #8 was marked ready: " + out)
        self.assertEqual(self.refs(), refs_before, "the pre-ready run pushed beside a clash: " + out)

    def test_pre_ready_runs_the_clash_check_before_the_records_push_on_a_stale_page(self):  # the wiring: the clash refuses before any push
        self.pre_ready_lane()
        self.stale_feat()  # feat's records page is stale, so a run that does not refuse first pushes it
        self.clashing_pair()
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "fail", "open-PR clash"), "the pre-ready run printed no `fail open-PR clash` line before its records push: " + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "the pre-ready run pushed the records page before the clash check refused: " + out)
        self.assertEqual(self.host.readies, [], out)

    def test_pre_ready_names_a_windows_split_guard_break_as_fail(self):
        self.assert_step_refused_by_name("Windows split suite")

    def test_pre_ready_names_an_ste_lint_break_as_fail(self):
        self.assert_step_refused_by_name("STE lint")

    def test_pre_ready_names_a_cost_line_pin_break_as_fail(self):
        self.assert_step_refused_by_name("Cost line pins")

    def test_pre_ready_refuses_a_draft_that_closes_a_debt_whose_retire_check_is_red(self):
        self.pre_ready_lane()
        self.pr_on_debt(1)  # feat deletes docs/debts/retire-target.md, and its Retire test exits 1
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        feat_before = self.head("feat")
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "fail", "debt retire"), "the pre-ready run printed no `fail debt retire` line for a closed debt with a red Retire check: " + out)
        self.assertEqual(rc, 1, "a closed debt with a red Retire check did not refuse the pre-ready run: " + out)
        self.assertEqual(self.host.readies, [], "a draft that closes a red-retire debt was marked ready: " + out)
        self.assertEqual(self.head("feat"), feat_before, "the pre-ready run pushed to feat beside a red Retire check: " + out)
        self.assertEqual(self.refs(), refs_before, "the pre-ready run moved a ref beside a red Retire check: " + out)

    def test_pre_ready_runs_the_checks_on_the_merge_of_a_behind_head(self):  # on a non-default base: the default base refuses a behind head before any check
        self.base_stamp("integ", DECLARED_READY)  # the PR's base declares the steps; host.base is integ
        self.commit_on("integ", {"break-by-base.txt": "a line the base added\n"}, "origin/integ")
        self.host.draft = True
        self.assertFalse(self.contains(self.head("feat"), self.head("integ")), "precondition: the head holds the base's tip, so it is not behind and the case probes nothing")
        self.assertNotIn("break-by-base.txt", self.tree_names("origin/feat"), "precondition: the head already holds the base's break, so the case probes nothing")
        self.use_ci_job(steps_for(), 0, file_fails={"STE lint": "break-by-base.txt"})  # the step FAILs only on a tree that holds the base's file
        refs_before = self.refs()
        rc, out = self.pre_ready()
        runs, base_reads = self.runs_split("integ")
        self.assertEqual(len(runs), 1, "the pre-ready run ran ci-job %d times on the merge, want once: %s" % (len(runs), out))
        self.assertEqual(len(base_reads), 1, "the failing STE lint was not read once on integ: %s" % out)
        self.assertTrue(verdict_line(out, "fail", "STE lint"), "the pre-ready run checked the head, not its merge with integ: no `fail STE lint` line: " + out)
        self.assertEqual(rc, 1, "a break that only the merge with integ shows did not refuse the pre-ready run: " + out)
        self.assertEqual(self.host.readies, [], out)
        self.assertEqual(self.refs(), refs_before, out)

    def test_pre_ready_control_a_clean_draft_is_marked_ready_once_with_no_failure_line(self):  # the control: an open PR that clashes with nothing
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        self.use_ci_job(steps_for(), 0)
        rc, out = self.pre_ready()
        self.assertEqual(rc, 0, "a clean draft with a disjoint open PR was refused: " + out)
        self.assertEqual(self.host.readies, [7], "a clean draft was not marked ready once: " + out)
        self.assertFalse(self.host.draft, "a clean draft is still a draft: " + out)
        self.assertEqual([line for line in verdict_lines(out) if not line.startswith("pass ")], [], "a clean draft printed a fail or unknown line: " + out)

    def test_pre_ready_control_with_no_other_open_pr_marks_a_clean_draft_ready(self):  # the control: the empty state, no open PR but the lane's own
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job(steps_for(), 0)
        rc, out = self.pre_ready()
        self.assertEqual(rc, 0, "a clean draft with no other open PR was refused: " + out)
        self.assertEqual(self.host.readies, [7], "a clean draft with no other open PR was not marked ready once: " + out)

    def test_a_ref_lock_loss_on_the_clash_read_s_fetch_of_main_is_retried_and_the_read_passes(self):
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        tm.sh(self.co, "git", "fetch", "-q", "origin")  # the head is in the clone, so the read's one fetch is the base's
        info = {"head": self.head("feat"), "body": self.host.body}
        fetches = self.script_git(lambda words: words[0] == "fetch" and tm.BASE_REFSPEC in words, [tm.LOCK_LOSS])
        verdict, _, detail = merge._rp.clash_verdict(self.co, 7, "main", self.host, info)
        self.assertGreaterEqual(len(fetches), 1, "precondition: the clash read's fetch of main never ran, so the lock loss was not injected")
        self.assertEqual(verdict, "pass", "one ref lock loss on the clash read's fetch of main was not retried: " + detail)
        self.assertEqual(len(fetches), 2, "the clash read's fetch of main did not run exactly twice after one lock loss")

    def test_pre_ready_names_an_unreadable_clash_read_as_unknown_and_never_passes_it(self):
        self.pre_ready_lane()
        head, other = self.clashing_pair()
        self.fault_merge_read(other)  # the pair read of PR 8 cannot run: a read git cannot answer
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "unknown", "open-PR clash"), "the pre-ready run printed no `unknown open-PR clash` line for an unreadable pair read: " + out)
        self.assertFalse(verdict_line(out, "pass", "open-PR clash"), "an unreadable pair read printed a pass line: " + out)
        self.assertNotEqual(rc, 0, "an unreadable pair read passed the pre-ready run: " + out)
        tm.assert_shared_proof_wording(self, out)
        self.assertEqual(self.host.readies, [], "an unreadable pair read marked the draft ready: " + out)
        self.assertEqual(self.refs(), refs_before, "the pre-ready run pushed beside an unreadable pair read: " + out)

    def test_a_qualified_ready_check_runs_ci_job_on_its_job_and_its_pass_line_reads_pass(self):
        self.pre_ready_lane([SCAFFOLD_READY])
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job({"checks-rest": [("PASS", SCAFFOLD_STEP)]}, 0)
        rc, out = self.pre_ready()
        runs = self.lint_calls()
        self.assertEqual([run["argv"][0] for run in runs], ["checks-rest"], "the qualified ready check did not run ci-job on job checks-rest: " + out)
        self.assertEqual(step_names(runs[0]["argv"]), [SCAFFOLD_STEP], "ci-job did not get the bare step name of the qualified ready check: " + out)
        self.assertTrue(verdict_line(out, "pass", SCAFFOLD_READY), "the qualified ready check printed no `pass checks-rest:...` line for its PASS step: " + out)
        self.assertTrue(any(line.startswith("merge: the ready checks (") and SCAFFOLD_READY in line for line in out.splitlines()),
                        "the final line does not list the declared qualified name: " + out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], out)

    def test_two_jobs_run_ci_job_once_each_in_first_appearance_order_with_only_their_own_steps(self):
        self.pre_ready_lane([SCAFFOLD_READY, "STE lint"])  # the qualified job is listed first: the order is the list's, not a fixed one
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job({"checks": [("PASS", "STE lint")], "checks-rest": [("PASS", SCAFFOLD_STEP)]}, 0)
        rc, out = self.pre_ready()
        runs = self.lint_calls()
        self.assertEqual([run["argv"][0] for run in runs], ["checks-rest", "checks"], "the ready checks did not run ci-job once per job in first-appearance order: " + out)
        self.assertEqual([step_names(run["argv"]) for run in runs], [[SCAFFOLD_STEP], ["STE lint"]], "a job's run did not get only its own --step names: " + out)
        for run in runs:
            self.assertIn("--pinned", run["argv"], "a job's run did not pass --pinned: " + out)
            self.assertEqual(run["argv"][run["argv"].index("--base") + 1], "origin/main", "a job's run did not read the base: " + out)
        self.assertTrue(verdict_line(out, "pass", "STE lint"), "the checks job's PASS line did not read pass: " + out)
        self.assertTrue(verdict_line(out, "pass", SCAFFOLD_READY), "the checks-rest job's PASS line did not read pass: " + out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], out)

    def test_a_fail_in_the_second_job_refuses_and_a_pass_in_the_first_job_stays_pass(self):
        self.pre_ready_lane(["check invariants", SCAFFOLD_READY])
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job({"checks": [("PASS", "check invariants")], "checks-rest": [("FAIL", SCAFFOLD_STEP)]}, {"checks": 0, "checks-rest": 1})
        refs_before = self.refs()
        rc, out = self.pre_ready()
        runs, base_reads = self.runs_split("main")
        self.assertEqual(len(runs), 2, "the pre-ready run did not run ci-job once per job on the head: " + out)
        self.assertEqual(len(base_reads), 1, "the failing second job's step was not read once on the base: " + out)
        self.assertEqual([run["argv"][0] for run in base_reads], ["checks-rest"], "the base read did not run the failing step's own job: " + out)
        self.assertEqual(step_names(base_reads[0]["argv"]), [SCAFFOLD_STEP], "the base read did not run the failing step alone: " + out)
        self.assertTrue(verdict_line(out, "pass", "check invariants"), "the first job's PASS line did not read pass beside the second job's FAIL: " + out)
        self.assertTrue(verdict_line(out, "fail", SCAFFOLD_READY), "the second job's FAIL line did not read fail: " + out)
        self.assertEqual(rc, 1, "a FAIL in the second job did not refuse the pre-ready run: " + out)
        self.assertEqual(self.host.readies, [], "a FAIL in the second job marked the draft ready: " + out)
        self.assertEqual(self.refs(), refs_before, "the pre-ready run pushed beside a FAIL in the second job: " + out)

    def test_a_step_name_held_by_two_jobs_reads_each_job_only_from_its_own_lines(self):
        self.pre_ready_lane(["STE lint", "checks-rest:STE lint"])  # the same bare step in two jobs, with opposite verdicts
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job({"checks": [("PASS", "STE lint")], "checks-rest": [("FAIL", "STE lint")]}, {"checks": 0, "checks-rest": 1})
        refs_before = self.refs()
        rc, out = self.pre_ready()
        runs, base_reads = self.runs_split("main")
        self.assertEqual(len(runs), 2, "the pre-ready run did not run ci-job once per job on the head: " + out)
        self.assertEqual(len(base_reads), 1, "the failing checks-rest STE lint was not read once on the base: " + out)
        self.assertEqual([run["argv"][0] for run in base_reads], ["checks-rest"], "the base read ran the checks job's STE lint, not the failing one: " + out)
        self.assertTrue(verdict_line(out, "pass", "STE lint"), "the checks job's own PASS line for STE lint did not read pass: " + out)
        self.assertTrue(verdict_line(out, "fail", "checks-rest:STE lint"),
                        "the checks-rest group did not read its own FAIL line, or read the checks job's PASS line for the same step name: " + out)
        self.assertEqual(rc, 1, "a FAIL in checks-rest did not refuse the pre-ready run: " + out)
        self.assertEqual(self.host.readies, [], out)
        self.assertEqual(self.refs(), refs_before, out)

    def test_pre_ready_an_unqualified_list_runs_one_ci_job_run_on_checks(self):  # the control: today's list, one run on checks
        self.pre_ready_lane(DECLARED_READY)
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job(steps_for(), 0)
        rc, out = self.pre_ready()
        runs = self.lint_calls()
        self.assertEqual([run["argv"][0] for run in runs], ["checks"], "an unqualified list did not run ci-job once on checks: " + out)
        self.assertEqual(step_names(runs[0]["argv"]), DECLARED_READY, "the checks run did not get the declared step names: " + out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], out)

    def assert_two_jobs_unknown_and_fail_read_fail(self, names):
        """The list `names` runs two jobs: checks is unknown (exit 2, an unknown line) and checks-rest FAILs (exit 1). The combined state is fail, whichever
        job the list names first: the refusal says FAIL, never `are unknown, not a pass`."""
        self.pre_ready_lane(names)
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job({"checks": [("unknown", "check invariants")], "checks-rest": [("FAIL", SCAFFOLD_STEP)]}, {"checks": 2, "checks-rest": 1})
        refs_before = self.refs()
        rc, out = self.pre_ready()
        runs, base_reads = self.runs_split("main")
        self.assertEqual(len(runs), 2, "the pre-ready run did not run ci-job once per job on the head: " + out)
        self.assertEqual(len(base_reads), 1, "the failing checks-rest step was not read once on the base: " + out)
        self.assertEqual([run["argv"][0] for run in base_reads], ["checks-rest"], "the base read ran the unknown job, not the failing one: " + out)
        self.assertTrue(verdict_line(out, "unknown", "check invariants"), "the checks job's unknown line did not read unknown: " + out)
        self.assertTrue(verdict_line(out, "fail", SCAFFOLD_READY), "the checks-rest job's FAIL line did not read fail: " + out)
        self.assertIn("against main FAIL", out, "an unknown job beside a FAIL job did not combine to FAIL: " + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.host.readies, [], out)
        self.assertEqual(self.refs(), refs_before, out)

    def test_a_fail_job_beats_an_unknown_job_listed_before_it_in_the_combined_state(self):
        self.assert_two_jobs_unknown_and_fail_read_fail(["check invariants", SCAFFOLD_READY])  # checks (unknown) first

    def test_a_fail_job_beats_an_unknown_job_listed_after_it_in_the_combined_state(self):
        self.assert_two_jobs_unknown_and_fail_read_fail([SCAFFOLD_READY, "check invariants"])  # checks-rest (FAIL) first

    def action_run(self, declared, steps, rc, details=None):
        """The pre-ready run of a draft that lists `declared`, with ci-job's stub printing `steps`, exiting `rc`, and the lane's own commit the only change. -> (rc, stdout and stderr)."""
        self.pre_ready_lane(declared)
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job(steps, rc, details=details)
        return self.pre_ready()

    def skip_lines(self, out, name):
        """The lines of `out` that name step `name` and say CI runs it, and that no unknown or fail verdict opens: the skip line of a step the tool cannot run."""
        return [line for line in out.splitlines() if name in line and "CI runs it" in line and not re.match(r"(unknown|fail) ", line)]

    def test_a_listed_action_step_the_tool_cannot_run_is_skipped_and_the_ready_run_passes(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for() + [("unknown", ACTION_READY)], 2, details={ACTION_READY: ACTION_NOT_RUN})
        self.assertEqual(len(self.lint_calls()), 1, "the ready run did not run ci-job once: " + out)
        self.assertEqual(rc, 0, "the ready run refused a listed action step this tool cannot run, where every other step passes: " + out)
        self.assertEqual(self.host.readies, [7], "the draft was not marked ready with its action step skipped: " + out)

    def test_the_skipped_action_step_prints_one_line_that_names_it_and_says_ci_runs_it(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for() + [("unknown", ACTION_READY)], 2, details={ACTION_READY: ACTION_NOT_RUN})
        self.assertEqual(len(self.skip_lines(out, ACTION_READY)), 1,
                         "no one line names the skipped action step and says CI runs it, read as a skip (not unknown, not fail): " + out)

    def test_the_pass_line_names_the_count_of_skipped_steps(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for() + [("unknown", ACTION_READY)], 2, details={ACTION_READY: ACTION_NOT_RUN})
        short = self.head()[:9]
        passes = [line for line in out.splitlines() if "pass on %s" % short in line]
        self.assertEqual(len(passes), 1, "no `pass on %s` line for a ready run beside one skipped action step: %s" % (short, out))
        self.assertIn("skipped", passes[0], "the pass line does not name the skipped steps: " + passes[0])
        self.assertRegex(passes[0], r"(?<!\w)1(?!\w)", "the pass line does not name the count of skipped steps, 1: " + passes[0])

    def test_control_a_listed_action_step_the_tool_can_run_still_refuses_when_it_fails(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for() + [("FAIL", ACTION_READY)], 1)
        self.assertTrue(verdict_line(out, "fail", ACTION_READY), "the ready run printed no `fail` line for a runnable action step that FAILed: " + out)
        self.assertEqual(rc, 1, "a runnable action step that FAILed did not refuse the ready run: " + out)
        self.assertEqual(self.host.readies, [], "a runnable action step that FAILed marked the draft ready: " + out)
        self.assertEqual(self.skip_lines(out, ACTION_READY), [], "a runnable action step that FAILed was skipped: " + out)

    def test_control_a_run_step_that_failed_beside_a_skipped_action_step_refuses_as_fail(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for(failing=["STE lint"]) + [("unknown", ACTION_READY)], 1, details={ACTION_READY: ACTION_NOT_RUN})
        self.assertTrue(verdict_line(out, "fail", "STE lint"), "the FAIL of STE lint did not print a `fail` line beside the skipped step: " + out)
        self.assertEqual(rc, 1, "a FAIL beside a skipped action step did not refuse the ready run: " + out)
        self.assertEqual(self.host.readies, [], "a FAIL beside a skipped action step marked the draft ready: " + out)

    def test_control_a_listed_name_no_step_has_still_refuses_and_is_not_skipped(self):
        rc, out = self.action_run(DECLARED_READY + ["no such step"], steps_for() + [("unknown", "no such step")], 2,
                                  details={"no such step": "no step of job 'checks' has this name"})
        self.assertEqual(rc, 1, "a listed name no step has did not refuse the ready run: " + out)
        self.assertEqual(self.host.readies, [], "a listed name no step has marked the draft ready: " + out)
        self.assertEqual(self.skip_lines(out, "no such step"), [], "a listed name no step has was skipped: " + out)

    def test_control_a_listed_action_step_that_timed_out_still_refuses(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for() + [("unknown", ACTION_READY)], 2, details={ACTION_READY: "timed out after 600 s"})
        self.assertEqual(rc, 1, "an action step that timed out did not refuse the ready run: " + out)
        self.assertEqual(self.host.readies, [], "an action step that timed out marked the draft ready: " + out)
        self.assertEqual(self.skip_lines(out, ACTION_READY), [], "an action step that timed out was skipped: " + out)

    def test_control_a_listed_action_step_that_crashed_still_refuses(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for() + [("unknown", ACTION_READY)], 2, details={ACTION_READY: "crashed: exit 139, no verdict"})
        self.assertEqual(rc, 1, "an action step that crashed did not refuse the ready run: " + out)
        self.assertEqual(self.host.readies, [], "an action step that crashed marked the draft ready: " + out)
        self.assertEqual(self.skip_lines(out, ACTION_READY), [], "an action step that crashed was skipped: " + out)

    def scope_skip_lines(self, out, name):
        """The lines of `out` that read `skip <name>:` with the scope skip's words: the ready pass's one line for a row the scope script skips."""
        return [line for line in out.splitlines() if line == "skip %s: %s" % (name, SCOPE_SKIP_TEXT)]

    def test_a_ready_row_ci_scope_skips_reads_skip_and_the_run_passes(self):
        rc, out = self.action_run(DECLARED_READY + [SCOPE_READY], steps_for() + [("unknown", SCOPE_READY)], 2, details={SCOPE_READY: SCOPE_NOT_RUN})
        self.assertEqual(rc, 0, "the ready run refused a row CI's scope job skips for this diff: " + out)
        self.assertEqual(self.host.readies, [7], "the draft was not marked ready with its scope-skipped row skipped: " + out)
        self.assertEqual(len(self.scope_skip_lines(out, SCOPE_READY)), 1, "no one line reads the scope skip for the row: " + out)

    def test_control_a_listed_action_step_skipped_by_scope_reads_skip_with_its_reason(self):
        rc, out = self.action_run(READY_WITH_ACTION, steps_for() + [("unknown", ACTION_READY)], 2, details={ACTION_READY: SCOPE_NOT_RUN})
        self.assertEqual(rc, 0, "an action step skipped by scope refused the ready run: " + out)
        self.assertEqual(self.host.readies, [7], "an action step skipped by scope kept the draft from ready: " + out)
        self.assertEqual(len(self.scope_skip_lines(out, ACTION_READY)), 1, "no one line reads the scope skip for the action step: " + out)

    def test_control_a_skipped_line_whose_detail_is_not_the_exact_scope_text_refuses(self):
        rc, out = self.action_run(DECLARED_READY + [SCOPE_READY], steps_for() + [("unknown", SCOPE_READY)], 2,
                                  details={SCOPE_READY: SCOPE_NOT_RUN + "; a tool is missing"})
        self.assertEqual(rc, 1, "a skip line with words past the exact scope text did not refuse the ready run: " + out)
        self.assertEqual(self.host.readies, [], "a skip line with words past the exact scope text marked the draft ready: " + out)
        self.assertEqual(self.scope_skip_lines(out, SCOPE_READY), [], "a skip line with words past the exact scope text read as the scope skip: " + out)

    def test_a_job_whose_only_row_is_scope_skipped_passes_only_beside_a_passing_row(self):
        rc, out = self.action_run(DECLARED_READY + [SCAFFOLD_READY], {"checks": steps_for(), "checks-rest": [("unknown", SCAFFOLD_STEP)]},
                                  {"checks": 0, "checks-rest": 2}, details={SCAFFOLD_STEP: SCOPE_NOT_RUN})
        self.assertEqual(rc, 0, "a job whose only row the scope script skips refused the ready run beside a passing row: " + out)
        self.assertEqual(self.host.readies, [7], "a job whose only row the scope script skips kept the draft from ready beside a passing row: " + out)
        self.assertEqual(len(self.scope_skip_lines(out, SCAFFOLD_READY)), 1, "no one line reads the scope skip for the checks-rest row: " + out)

    def test_control_every_row_scope_skipped_refuses_and_no_pass_line_prints(self):  # nothing ran: not a pass
        rc, out = self.action_run(DECLARED_READY, [("unknown", name) for name in DECLARED_READY], 2,
                                  details={name: SCOPE_NOT_RUN for name in DECLARED_READY})
        self.assertEqual(rc, 1, "every listed row scope-skipped, so nothing ran, but the ready run did not refuse: " + out)
        self.assertEqual(self.host.readies, [], "every listed row scope-skipped marked the draft ready: " + out)
        self.assertNotIn("pass on ", out, "every listed row scope-skipped printed a pass line: " + out)

    def test_the_ready_run_passes_scoped_and_the_base_read_does_not(self):
        rc, out = self.action_run(DECLARED_READY, steps_for(failing=["STE lint"]), 1)
        runs, base_reads = self.runs_split("main")
        self.assertTrue(runs, "the ready run made no head run of ci-job: " + out)
        self.assertTrue(base_reads, "precondition: the failing check was not read on the base, so the base read is not probed: " + out)
        self.assertEqual([c["argv"] for c in runs if "--scoped" not in c["argv"]], [], "a head run of the ready pass is not scoped: " + out)
        self.assertEqual([c["argv"] for c in base_reads if "--scoped" in c["argv"]], [], "the base read of a failing check is scoped: " + out)

    def test_the_fast_checks_run_is_scoped_too(self):
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        self.use_ci_job(steps_for(), 0)
        self.lock = tl.NoLock("merge --fast-checks")
        rc, out = self.fast_checks_run()
        calls = self.lint_calls()
        self.assertTrue(calls, "the fast-checks run made no ci-job run: " + out)
        self.assertEqual([c["argv"] for c in calls if "--scoped" not in c["argv"]], [], "a fast-checks ci-job run is not scoped: " + out)

    def test_control_a_run_step_that_did_not_run_for_want_of_a_tool_still_refuses(self):  # the seam is the kind, not every not-run line
        rc, out = self.action_run(DECLARED_READY + ["Tool step"], steps_for() + [("unknown", "Tool step")], 2,
                                  details={"Tool step": "tool missing: pipx"})  # bin/ci-job prints this unwrapped: a tool-missing step is unknown already
        self.assertEqual(rc, 1, "a run step that did not run for want of a tool was skipped: " + out)
        self.assertEqual(self.host.readies, [], "a run step that did not run for want of a tool marked the draft ready: " + out)

    def test_control_a_listed_run_step_skipped_by_its_if_still_refuses(self):  # bin/ci-job wraps a skipped listed step's detail in the --step line
        rc, out = self.action_run(DECLARED_READY + ["Base step"], steps_for() + [("unknown", "Base step")], 2,
                                  details={"Base step": "--step named it, but it did not run (skipped): a step that runs only off a pull request"})
        self.assertEqual(rc, 1, "a listed run step skipped by its if: did not refuse the ready run: " + out)
        self.assertEqual(self.host.readies, [], "a listed run step skipped by its if marked the draft ready: " + out)
        self.assertFalse(verdict_line(out, "skip", "Base step"), "a listed run step skipped by its if read as the CI-runs skip: " + out)

    def test_control_every_listed_step_unrunnable_refuses_and_no_pass_line_prints(self):  # nothing ran: not a pass
        rc, out = self.action_run([ACTION_READY], [("unknown", ACTION_READY)], 2, details={ACTION_READY: ACTION_NOT_RUN})
        self.assertEqual(rc, 1, "every listed step unrunnable, so nothing ran, but the ready run did not refuse: " + out)
        self.assertEqual(self.host.readies, [], "every listed step unrunnable marked the draft ready: " + out)
        self.assertNotIn("pass on ", out, "every listed step unrunnable printed a pass line: " + out)

    def test_the_line_bin_ci_job_prints_for_a_listed_action_step_is_the_one_merge_reads(self):
        """The real bin/ci-job, run on a one-step fixture workflow, prints for the listed action step the detail that merge.py reads (ACTION_NOT_RUN_DETAIL),
        and that detail is the text the stub's ACTION_NOT_RUN carries for its own action."""
        step, uses = "Upload the report", "actions/upload-artifact@v4"
        fixture = os.path.join(self.t, "action-tie")
        os.makedirs(os.path.join(fixture, ".github", "workflows"))
        with open(os.path.join(fixture, ".github", "workflows", "checks.yml"), "w", encoding="utf-8") as f:
            f.write("name: checks\non: pull_request\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
                    "      - name: %s\n        uses: %s\n" % (step, uses))
        tm.sh(fixture, "git", "init", "-q")
        tm.sh(fixture, "git", "add", "-A")
        tm.sh(fixture, "git", "-c", "user.name=tie", "-c", "user.email=tie@example.com", "commit", "-qm", "fixture")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CI_JOB_")) and k not in ("VERDICT_LOG", "PR_BODY", "GITHUB_BASE_REF")}
        run = subprocess.run([sys.executable, os.path.join(tl.REPO, "bin", "ci-job"), "checks", "--plan", "--step", step, "--base", "HEAD"],
                             cwd=fixture, capture_output=True, text=True, env=env, timeout=120)
        line = re.search(r"^unknown\s+%s: (.*)$" % re.escape(step), run.stdout, re.M)
        self.assertIsNotNone(line, "bin/ci-job printed no unknown line for the listed action step: " + run.stdout + run.stderr)
        detail = line.group(1)
        self.assertIsNotNone(merge.ACTION_NOT_RUN_DETAIL.fullmatch(detail),
                             "the line bin/ci-job prints for a listed action step does not match merge.ACTION_NOT_RUN_DETAIL, so the ready run would refuse it: " + detail)
        self.assertEqual(detail.replace(uses, "$/actions/claude-md-cites"), ACTION_NOT_RUN,
                         "the stub's ACTION_NOT_RUN is not the text bin/ci-job prints for an action step: " + detail)

    def test_the_scope_skip_line_real_bin_ci_job_prints_is_the_one_merge_reads(self):
        """The real bin/ci-job, run with --scoped on a one-step fixture whose scope script writes code=false, prints for the listed run
        step the detail SCOPE_NOT_RUN, and merge.step_skip reads that detail as the scope skip's text. The fixture's script is a stub
        that writes one flag; the flags' own values are pinned by the ScopeLint cases in lint/test_ci_job.py."""
        step = SCOPE_READY
        fixture = os.path.join(self.t, "scope-tie")
        os.makedirs(os.path.join(fixture, ".github", "workflows"))
        os.makedirs(os.path.join(fixture, ".github", "scripts"))
        with open(os.path.join(fixture, ".github", "scripts", "ci-scope.sh"), "w", encoding="utf-8", newline="\n") as f:
            f.write('echo "code=false" >> "$GITHUB_OUTPUT"\n')
        with open(os.path.join(fixture, ".github", "workflows", "checks.yml"), "w", encoding="utf-8") as f:
            f.write("name: checks\non: pull_request\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
                    "      - name: %s\n        if: ${{ needs.scope.outputs.code == 'true' }}\n        run: echo ran\n" % step)
        tm.sh(fixture, "git", "init", "-q")
        tm.sh(fixture, "git", "add", "-A")
        tm.sh(fixture, "git", "-c", "user.name=tie", "-c", "user.email=tie@example.com", "commit", "-qm", "fixture")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CI_JOB_")) and k not in ("VERDICT_LOG", "PR_BODY", "GITHUB_BASE_REF")}
        run = subprocess.run([sys.executable, os.path.join(tl.REPO, "bin", "ci-job"), "checks", "--plan", "--scoped", "--step", step, "--base", "HEAD"],
                             cwd=fixture, capture_output=True, text=True, env=env, timeout=120)
        line = re.search(r"^unknown\s+%s: (.*)$" % re.escape(step), run.stdout, re.M)
        self.assertIsNotNone(line, "bin/ci-job printed no unknown line for the scope-skipped step: " + run.stdout + run.stderr)
        detail = line.group(1)
        self.assertEqual(detail, SCOPE_NOT_RUN, "the line bin/ci-job prints for a scope-skipped step is not the text the ready pass reads: " + detail)
        self.assertEqual(merge.step_skip(detail), SCOPE_SKIP_TEXT, "merge.step_skip does not read the scope skip bin/ci-job prints: " + detail)

    def unpushed_pr(self, n, files, body):
        """PR n as a draft whose head commit is never pushed: the second clone holds it, origin does not, so the lane's clone cannot read
        its changed files. -> its head sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", tl.branch_of(n), "origin/main")  # a local branch only: nothing is pushed
        for path, text in files.items():
            tm.put(os.path.join(o, path), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", "unpushed %d" % n)
        head = tm.sh(o, "git", "rev-parse", "HEAD")
        self.listing(n, head, body, draft=True)
        return head

    def lane_holds(self, sha):
        """True when the lane's own clone holds commit `sha`."""
        return subprocess.run(["git", "-C", self.co, "cat-file", "-e", sha + "^{commit}"], capture_output=True).returncode == 0

    def test_fast_checks_a_draft_whose_changed_files_cannot_be_read_is_unknown_for_the_clash_and_never_a_pass(self):  # F5
        self.pre_ready_lane()
        lane = self.own_writes({"shared.txt": "lane 7\n"})
        other = self.unpushed_pr(8, {"shared.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        self.assertTrue(self.host.pulls[8]["draft"], "precondition: PR 8 is not a draft, so the case probes no draft scope")
        self.assertFalse(self.lane_holds(other), "precondition: the lane's clone holds PR 8's head, so its files can be read and the case probes nothing")
        self.assertEqual(self.clash(lane, other), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(steps_for(), 0)
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        self.assertFalse(verdict_line(out, "pass", "open-PR clash"), "a draft whose changed files cannot be read printed `pass open-PR clash`: " + out)
        self.assertTrue(verdict_line(out, "unknown", "open-PR clash"), "a draft whose changed files cannot be read printed no `unknown open-PR clash` line: " + out)
        self.assertNotEqual(rc, 0, "a draft whose changed files cannot be read passed --fast-checks: " + out)
        self.assert_fast_checks_changed_nothing(out, refs_before)

    def test_pre_ready_a_head_that_conflicts_with_main_never_passes_the_open_pr_clash_on_the_claim_path(self):  # F6, the claim head's pre-ready run
        self.pre_ready_lane()
        self.declare(list(DECLARED_READY), stamp_kinds=True)  # the config first: a merge after the claim would hide its trailer
        self.own_writes({"shared.txt": "lane 7\n"})
        self.claim_head()  # the claim commit goes on top of the lane's edit: the head holds Record-claim D-002
        self.commit_on("main", {"shared.txt": "main\n"}, "origin/main")  # main moves the file the head also changed
        other = self.pr_writes(8, {"shared.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        head = self.head("feat")
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", "origin/feat").strip(), "D-002", "precondition: the head holds no Record-claim, so the claim path is not probed")
        self.assertEqual(self.clash(head, "origin/main"), "conflict", "precondition: the head merges clean with main, so the case probes nothing")
        self.assertEqual(self.clash(head, other), "conflict", "precondition: the head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(steps_for(), 0)
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertFalse(verdict_line(out, "pass", "open-PR clash"), "a head that conflicts with main printed `pass open-PR clash` on the claim path: " + out)
        self.assertTrue(verdict_line(out, "unknown", "open-PR clash") or "fail merge with main" in out,
                        "a head that conflicts with main neither read the clash unknown nor stopped at `fail merge with main`: " + out)
        self.assertNotEqual(rc, 0, "a head that conflicts with main passed the pre-ready run: " + out)
        self.assertEqual(self.host.readies, [], "a head that conflicts with main was marked ready: " + out)
        self.assertEqual(self.refs(), refs_before, "the pre-ready run pushed beside a head that conflicts with main: " + out)

    def test_fast_checks_on_a_head_that_conflicts_with_main_stops_at_the_merge_and_never_passes_the_clash(self):  # F6, the read-only run: the green control
        self.pre_ready_lane()
        self.commit_on("main", {"shared.txt": "main\n"}, "origin/main")
        lane = self.own_writes({"shared.txt": "lane 7\n"})
        other = self.pr_writes(8, {"shared.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        self.assertEqual(self.clash(lane, "origin/main"), "conflict", "precondition: the head merges clean with main, so the case probes nothing")
        self.assertEqual(self.clash(lane, other), "conflict", "precondition: the head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(steps_for(), 0)
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        self.assertFalse(verdict_line(out, "pass", "open-PR clash"), "--fast-checks printed `pass open-PR clash` for a head that conflicts with main: " + out)
        self.assertTrue("fail merge with main" in out or verdict_line(out, "unknown", "open-PR clash"),
                        "--fast-checks neither stopped at `fail merge with main` nor read the clash unknown: " + out)
        self.assertNotEqual(rc, 0, "--fast-checks passed a head that conflicts with main: " + out)
        self.assert_fast_checks_changed_nothing(out, refs_before)

    def test_fast_checks_with_no_declared_ready_checks_exits_nonzero_with_one_unknown_pre_ready_line(self):  # F7
        self.pre_ready_lane()
        self.declare(None)  # the base's config declares no merge.readyChecks
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        self.assertEqual(verdict_lines(out), ["unknown pre-ready: no merge.readyChecks declared"],
                         "--fast-checks with no merge.readyChecks did not print exactly one `unknown pre-ready` line: " + out)
        self.assertNotEqual(rc, 0, "--fast-checks with no merge.readyChecks exited 0, so it passed nothing it ran: " + out)
        self.assert_fast_checks_changed_nothing(out, refs_before)

    def test_fast_checks_a_declared_step_that_ci_job_never_printed_is_unknown_and_never_a_pass(self):  # F4, the wiring
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job([("PASS", "STE lint")], 0)  # Windows split suite and Cost line pins are declared, and ci-job prints no line for them
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        self.assertFalse(verdict_line(out, "pass", "Windows split suite"), "a declared step with no ci-job line printed `pass Windows split suite`: " + out)
        self.assertTrue(verdict_line(out, "unknown", "Windows split suite"), "a declared step with no ci-job line printed no `unknown Windows split suite` line: " + out)
        self.assertNotEqual(rc, 0, "a declared step with no ci-job line passed --fast-checks: " + out)
        self.assert_fast_checks_changed_nothing(out, refs_before)

    def test_fast_checks_on_a_clean_pr_prints_no_scaffold_line_and_still_exits_zero(self):  # F9, with the green control: the exit stays 0
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        self.use_ci_job(steps_for(), 0)
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        self.assertEqual(scaffold_lines(out), [], "--fast-checks on a clean PR printed a scaffold line: " + out)
        self.assertEqual(rc, 0, "a clean PR refused --fast-checks: " + out)
        self.assert_fast_checks_changed_nothing(out, refs_before)

    def test_fast_checks_on_a_failing_check_prints_no_scaffold_line(self):  # F9, the failing run: no scaffold line in either outcome
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job(steps_for(["STE lint"]), 1)
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        self.assertEqual(scaffold_lines(out), [], "--fast-checks on a failing check printed a scaffold line: " + out)
        self.assertNotEqual(rc, 0, "a failing STE lint step exited 0 under --fast-checks: " + out)
        self.assert_fast_checks_changed_nothing(out, refs_before)

    def test_pre_ready_on_a_clean_draft_prints_no_scaffold_line_and_still_marks_it_ready(self):  # F9, the ready step
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        self.use_ci_job(steps_for(), 0)
        rc, out = self.pre_ready()
        self.assertEqual(scaffold_lines(out), [], "the ready step on a clean draft printed a scaffold line: " + out)
        self.assertEqual(rc, 0, "a clean draft's ready step refused: " + out)
        self.assertEqual(self.host.readies, [7], "a clean draft's ready step did not mark it ready once: " + out)

    def test_pre_ready_with_the_scaffold_suite_declared_prints_no_scaffold_line_and_marks_ready(self):  # the scaffold suite is read as a ready check
        self.pre_ready_lane(DECLARED_READY + [SCAFFOLD_READY])
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job({"checks": steps_for(), "checks-rest": [("PASS", SCAFFOLD_STEP)]}, 0)
        rc, out = self.pre_ready()
        self.assertEqual(scaffold_lines(out), [], "the pre-ready run printed a scaffold line with the scaffold suite declared: " + out)
        self.assertEqual(rc, 0, "the pre-ready run with the scaffold suite declared refused: " + out)
        self.assertEqual(self.host.readies, [7], "the pre-ready run with the scaffold suite declared did not mark it ready once: " + out)

    def fast_checks_run(self):
        """`merge 7 --fast-checks` on the draft. -> (rc, stdout and stderr together). Nothing else is run."""
        rc, out, err = self.run_args("7", "--fast-checks")
        return rc, out + err

    def assert_fast_checks_changed_nothing(self, out, refs_before):
        """The read-only run pushed nothing, marked nothing ready, kept the draft and posted no comment. Its lock is the case's NoLock."""
        self.assertEqual(self.refs(), refs_before, "--fast-checks pushed a ref: " + out)
        self.assertEqual(self.host.readies, [], "--fast-checks marked the draft ready: " + out)
        self.assertTrue(self.host.draft, "--fast-checks cleared the draft flag: " + out)
        self.assertEqual(self.host.posted, [], "--fast-checks posted a comment: " + out)

    def test_fast_checks_on_a_clean_pr_prints_one_pass_line_per_check_and_changes_nothing(self):
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        self.use_ci_job(steps_for(), 0)
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        checks = DECLARED_READY + ["debt retire", "open-PR clash"]
        self.assertEqual(rc, 0, "a clean PR refused --fast-checks: " + out)
        self.assertEqual(len(verdict_lines(out)), len(checks), "--fast-checks did not print one verdict line per check: " + out)
        for name in checks:
            self.assertTrue(verdict_line(out, "pass", name), "--fast-checks printed no `pass %s` line: %s" % (name, out))
        self.assertEqual(len(self.lint_calls()), 1, "--fast-checks ran the declared steps %d times, want once: %s" % (len(self.lint_calls()), out))
        self.assert_fast_checks_changed_nothing(out, refs_before)

    def test_fast_checks_on_a_failing_check_prints_its_fail_line_exits_nonzero_and_changes_nothing(self):
        self.pre_ready_lane()
        self.own_writes({"own.txt": "lane 7\n"})
        self.use_ci_job(steps_for(["STE lint"]), 1)
        self.lock = tl.NoLock("merge --fast-checks")
        refs_before = self.refs()
        rc, out = self.fast_checks_run()
        self.assertTrue(verdict_line(out, "fail", "STE lint"), "--fast-checks printed no `fail STE lint` line for a failing STE lint step: " + out)
        self.assertNotEqual(rc, 0, "a failing STE lint step exited 0 under --fast-checks: " + out)
        self.assertEqual(len(verdict_lines(out)), len(DECLARED_READY) + 2, "--fast-checks did not print one verdict line per check: " + out)
        self.assert_fast_checks_changed_nothing(out, refs_before)


    def log_merge_trees_naming(self, sha):
        """Log each git merge-tree call that names commit `sha`; every call still runs for real. -> the list the logged calls are appended to."""
        real_sh = merge.sh
        calls = []

        def logged(args, *rest, **kwargs):
            if "merge-tree" in args and sha in args:
                calls.append(list(args))
            return real_sh(args, *rest, **kwargs)
        patch = unittest.mock.patch.object(merge, "sh", logged)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def test_pre_ready_reports_a_clash_with_a_draft_pr_and_does_not_fail_on_it(self):  # a ready PR counts; a draft PR is a report line
        self.pre_ready_lane()
        _head, other = self.clashing_pair(n=9, draft=True)
        self.assertTrue(self.host.pulls[9]["draft"], "precondition: PR 9 is not a draft, so the case probes no draft scope")
        self.use_ci_job(steps_for(), 0)
        merge_trees = self.log_merge_trees_naming(other)
        rc, out = self.pre_ready()
        self.assertFalse(verdict_line(out, "fail", "open-PR clash"), "a clash with draft PR #9 printed a `fail open-PR clash` line: " + out)
        self.assertEqual(rc, 0, "a clash with draft PR #9 refused the pre-ready run: " + out)
        report = [line for line in out.splitlines() if "shared.txt" in line and tl.names_pr(line, 9)]
        self.assertTrue(report, "no report line names draft PR #9 and its shared file shared.txt: " + out)
        self.assertIn("shares files", report[0], "the draft's report line does not say `shares files`: " + out)
        self.assertNotIn("conflict", report[0], "the draft's report line says conflict, where it reports shared files: " + out)
        self.assertEqual(merge_trees, [], "git merge-tree ran on draft PR #9's head, so the draft was not read from shared paths alone: %s" % merge_trees)
        self.assertEqual(self.host.readies, [7], "a clash with draft PR #9 kept the draft from going ready: " + out)

    def assert_cheap_check_refuses_the_draft(self, script, fault):
        """The pre-ready run of the repo's real stamp list refuses a draft when the step that runs `script` FAILs. `fault` is a path the PR's
        head holds: the stub run of that step FAILs on it, standing for the check's own fault (each case names the case in its suite).
        Scope first: the real list must name the step, or the ready run never runs it."""
        name, declared = cheap_check_step(script), real_ready_checks()
        self.assertIsNotNone(name, "no one cheap-check step runs %s: CHEAP_CHECK_STEP names %r, and its steps are %r" % (script, CHEAP_CHECK_STEP.get(script), cheap_check_steps(script)))
        self.assertIn(name, declared, "merge.readyChecks does not name %r, the step that runs %s, so the ready run never runs that check" % (name, script))
        self.on("feat", {fault: "the fault this check reports\n"})
        self.pre_ready_lane(declared=declared)
        self.use_ci_job([("PASS", job_and_step(entry)[1]) for entry in declared], 0, file_fails={job_and_step(name)[1]: fault})
        refs_before = self.refs()
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "fail", name), "the pre-ready run printed no `fail %s` line for the fault at %s: %s" % (name, fault, out))
        self.assertEqual(rc, 1, "a failing %s step did not refuse the pre-ready run: %s" % (name, out))
        self.assertEqual(self.host.readies, [], "a failing %s step marked the draft ready: %s" % (name, out))
        self.assertEqual(self.refs(), refs_before, "the pre-ready run pushed beside a failing %s step: %s" % (name, out))

    def idle_red_clash(self, age):
        """The lane (PR 7, this session's draft) and PR 9 share shared.txt. PR 9 is a non-draft whose head is red, its newest run `age` seconds
        old, on a host that reads each head's runs (test_idle_prs.IdleHost). -> PR 9's head."""
        self.host = idle.IdleHost.adopt(self.host)
        self.host.include_own = True
        self.pre_ready_lane()
        _head, other = self.clashing_pair(n=9, draft=False)
        self.host.runs_by_sha[other] = [idle.red(age=age)]
        self.use_ci_job(steps_for(), 0)
        return other

    def test_idle_red_clashing_pr_does_not_block_the_ready_check_and_is_drafted(self):
        self.idle_red_clash(3 * idle.HOUR)
        rc, out = self.pre_ready()
        self.assertFalse(verdict_line(out, "fail", "open-PR clash"),
                         "the idle red non-draft PR #9 still fails the ready check's open-PR clash: " + out)
        self.assertEqual(rc, 0, "the ready check refused with an idle red clash in the way: " + out)
        self.assertEqual(self.host.drafts, [9], "the idle red clashing PR #9 was not drafted locally: " + out)
        self.assertEqual(self.host.readies, [7], "the lane PR #7 did not go ready: " + out)
        self.assertEqual([n for n, _ in self.host.posted], [9], "PR #9 did not get one comment: " + out)
        self.assertIn("merge 9 --ready", self.host.posted[0][1], "the comment on PR #9 does not say how to return: " + out)
        self.assertEqual(self.host.push_reads, 0, "the pre-ready clash draft read the push permission, a read only the sweep makes: " + out)

    def test_red_clash_one_second_short_of_idle_still_fails_the_ready_check(self):  # a green control: the old code fails it too
        self.idle_red_clash(idle.IDLE_SECONDS - 1)
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "fail", "open-PR clash"),
                        "a red clash 1 h 59 min 59 s old no longer fails the open-PR clash: " + out)
        self.assertNotEqual(rc, 0, "a red clash 1 h 59 min 59 s old did not refuse the ready check: " + out)
        self.assertEqual(self.host.drafts, [], "a red clash not yet idle was drafted: " + out)
        self.assertEqual(self.host.posted, [], "a red clash not yet idle was commented on: " + out)
        self.assertEqual(self.host.readies, [], "the lane went ready past a clash that still counts: " + out)

    def test_cloud_host_prints_the_return_route_for_an_idle_red_clash_and_still_counts_it(self):  # a cloud host cannot draft, so the clash counts PR #9 (owner's R6 ruling, 10:54 CST Nov 23; review ruling, 15:06 CST Nov 23)
        self.idle_red_clash(3 * idle.HOUR)
        self.host.draft_refuse = True
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "fail", "open-PR clash"),
                        "the idle red clashing PR #9 does not fail the ready check on a cloud host that cannot draft it: " + out)
        self.assertNotEqual(rc, 0, "the cloud host let the ready check pass with PR #9 still counted as ready: " + out)
        self.assertIn("update_pull_request draft=true", out, "the cloud host did not print the MCP route to draft PR #9: " + out)
        self.assertEqual(self.host.drafts, [], "the cloud host drafted PR #9: " + out)
        self.assertEqual(self.host.posted, [], "the cloud host commented on PR #9, though it did not draft it, so the comment would say it returned to draft: " + out)
        self.assertEqual(self.host.readies, [], "the lane PR #7 went ready past a clash that still counts PR #9: " + out)

    def test_cheap_check_control_six_names_declared_by_the_fixture_pass_and_go_ready(self):
        """Green control, on head: the fixture declares the six step names itself, each passes, and the draft goes ready. The red cases differ
        only in whether the real stamp list names the steps, so a red here would mean the harness, not the list, is wrong."""
        names = [name for script in CHEAP_CHECK_SCRIPTS for name in cheap_check_steps(script)]
        self.pre_ready_lane(declared=names)
        self.use_ci_job([("PASS", job_and_step(name)[1]) for name in names], 0)
        rc, out = self.pre_ready()
        for name in names:
            self.assertTrue(verdict_line(out, "pass", name), "no `pass %s` line for a fixture-declared passing step: %s" % (name, out))
        self.assertEqual((rc, self.host.readies), (0, [7]), "the fixture's six passing steps did not mark the draft ready: " + out)

    def test_cheap_check_hook_catalog_failing_refuses_the_draft(self):
        """Hook catalog check, a stale docs/catalog.md. Its suite: lint/test_hook_catalog.py test_f18_stale_page_fails."""
        self.assert_cheap_check_refuses_the_draft("lint/hook_catalog.py", "faults/stale-catalog-page")

    def test_cheap_check_retired_names_failing_refuses_the_draft(self):
        """Retired names, one word per meaning: a retired word in a tracked file. Its check is lint/check_retired_names.py, which its own step runs; the fixture suite, lint/test_retired_names.py, is a separate step."""
        self.assert_cheap_check_refuses_the_draft("lint/check_retired_names.py", "faults/retired-word-in-tracked-file")

    def test_cheap_check_silent_undo_failing_refuses_the_draft(self):
        """Silent undo check, a reversed hunk. Its suite: lint/test_check_silent_undo.py test_reversal_widened_by_an_adjacent_edit."""
        self.assert_cheap_check_refuses_the_draft("lint/check_silent_undo.py", "faults/reversed-hunk")

    def test_cheap_check_ruling_kind_failing_refuses_the_draft(self):
        """Ruling kind check, a record with two Kind lines. Its suite: lint/test_check_ruling_kind.py test_pr_record_with_two_kind_lines_fails."""
        self.assert_cheap_check_refuses_the_draft("lint/check_ruling_kind.py", "faults/record-with-two-kind-lines")

    def test_cheap_check_skill_model_rows_failing_refuses_the_draft(self):
        """Skill model rows fixture suite, a broken skill model row. Its suite: lint/test_check_skill_model_rows.py test_stale_row_fails_and_is_named."""
        self.assert_cheap_check_refuses_the_draft("lint/test_check_skill_model_rows.py", "faults/broken-skill-model-row")

    def test_cheap_check_project_ops_roles_failing_refuses_the_draft(self):
        """Project-ops roles fixture suite, a broken project-ops role. Its suite: lint/test_check_project_ops_roles.py test_a_role_without_text_fails_alone."""
        self.assert_cheap_check_refuses_the_draft("lint/test_check_project_ops_roles.py", "faults/broken-project-ops-role")

    def test_cheap_check_hook_catalog_on_a_record_only_branch_is_not_refused(self):
        """A branch that only adds a record leaves docs/records.md stale. The merge tool rebuilds that page, and the catalog check waives a stale
        records page on a pull-request run (lint/hook_catalog.py pull_request_run, which reads GITHUB_BASE_REF: ci-job sets it from --base). A
        stale docs/catalog.md still fails (lint/test_hook_catalog.py
        test_b10_the_catalog_page_is_red_when_stale_on_a_pull_request_or_missing_unless_listed). Wanted: the step passes here and the draft goes ready."""
        name, declared = cheap_check_step("lint/hook_catalog.py"), real_ready_checks()
        self.assertIsNotNone(name, "no one cheap-check step runs the catalog check: CHEAP_CHECK_STEP names %r, and its steps are %r" % (CHEAP_CHECK_STEP["lint/hook_catalog.py"], cheap_check_steps("lint/hook_catalog.py")))
        self.assertIn(name, declared, "merge.readyChecks does not name %r, so the ready run never runs the catalog check on this branch" % name)
        self.on("feat", {"docs/decisions/cheap-check-note.md": "Owner ruling, 2026-11-23. Process only.\n\nKind: process\n"})
        self.pre_ready_lane(declared=declared)
        self.use_ci_job([("PASS", job_and_step(entry)[1]) for entry in declared], 0)
        rc, out = self.pre_ready()
        self.assertTrue(verdict_line(out, "pass", name), "the catalog check did not pass on a branch that only adds a record: " + out)
        self.assertEqual(rc, 0, "a branch that only adds a record was refused by the ready run: " + out)
        self.assertEqual(self.host.readies, [7], "a branch that only adds a record did not go ready: " + out)

    def test_six_cheap_checks_start_each_job_at_most_twice_and_read_no_github(self):
        """Cost: each job that holds one of the six starts once in the ready run, and once more only when it lists a suite. The first start runs the
        no-suite checks and holds the suites (bin/ci-job --cheap-first --hold-suites); the second runs the held suites, once every no-suite check of
        every job passed. The stub holds the
        test-file steps as bin/ci-job does. Each step's own shell and python start sit inside a start (bin/ci-job). No check reads GitHub:
        the ready run starts no `gh` call."""
        declared = real_ready_checks()
        names = [name for script in CHEAP_CHECK_SCRIPTS for name in cheap_check_steps(script)]
        held = [name for script in CHEAP_CHECK_SCRIPTS if os.path.basename(script).startswith("test_") for name in cheap_check_steps(script)]
        for name in names:
            self.assertIn(name, declared, "merge.readyChecks does not name %r, so no ready start carries it" % name)
        self.assertTrue(held, "scope: none of the six names a test file, so the ready run holds no suite: %r" % names)
        suites = suite_step_names()
        self.assertEqual([name for name in held if job_and_step(name)[1] not in suites], [],
                         "scope: a test file of the six is not a test-file step of checks.yml, so the stub would not hold it")
        self.pre_ready_lane(declared=declared)
        self.use_ci_job([("PASS", job_and_step(entry)[1]) for entry in declared], 0, suites=suites)
        real_sh, gh_calls = merge.sh, []

        def counting(args, *rest, **kwargs):
            if args[:1] == ["gh"]:
                gh_calls.append(list(args))
            return real_sh(args, *rest, **kwargs)
        with unittest.mock.patch.object(merge, "sh", counting):
            rc, out = self.pre_ready()
        for job in sorted({job_and_step(name)[0] for name in names}):
            with self.subTest(job=job):
                starts = [c["argv"] for c in self.lint_calls() if c["argv"][:1] == [job]]
                listed = [step for owner, step in map(job_and_step, declared) if owner == job]
                want = 2 if any(step in suites for step in listed) else 1
                self.assertEqual(len(starts), want, "the ready run started job %s %d times, want %d: %s" % (job, len(starts), want, out))
                self.assertIn("--hold-suites", starts[0], "the first start of job %s holds no suite: %s" % (job, starts[0]))
                run = [step for argv in starts for step in step_names(argv)]
                for step in [step for owner, step in map(job_and_step, names) if owner == job]:
                    self.assertIn(step, run, "the starts of job %s do not run %r: %s" % (job, step, starts))
                if want == 2:
                    self.assertNotIn("--cheap-first", starts[1], "the held suites' start of job %s runs the cheap phase again: %s" % (job, starts[1]))
                for step in [step for owner, step in map(job_and_step, held) if owner == job]:
                    self.assertIn(step, step_names(starts[1]), "the held suite %r did not start in the second run: %s" % (step, starts[1]))
        self.assertEqual(gh_calls, [], "the ready run called gh for the cheap checks: %s" % gh_calls)


class PreReadyDeclared(unittest.TestCase):
    """The repo's own pre-ready list: merge.readyChecks in .github/stamp.json names the steps the pre-ready run runs, each bare (a step of
    job checks) or qualified `<job>:<step>`, and bin/ci-job reads each one as a step of its job (`<job> --plan --step NAME`). Reads the repo's files; runs no lint.
    The cases name a step by its checks.yml name and take the job from checks.yml (row_for), so a step moved to another job moves its row with it."""

    root = os.path.dirname(tl.HERE)

    def declared(self):
        return real_ready_checks()

    def row_for(self, name):
        """The merge.readyChecks row of the checks.yml step `name`: the bare name in job checks, else `<job>:<name>`. Two scope asserts, one cause each:
        no job holds the step, or more than one does, so no one row is the step's."""
        found = steps_named(name)
        self.assertTrue(found, "scope: no job of checks.yml holds a step named %r" % name)
        self.assertEqual(len(found), 1, "scope: %d steps named %r sit in jobs %s, not one" % (len(found), name, ", ".join(job for job, _ in found)))
        return ready_row(found[0][0], name)

    def cheap_row(self, script):
        """The row of the cheap check that runs `script`: the step CHEAP_CHECK_STEP names when a script has two, else its only step, in any job."""
        names = [name for _job, name in steps_running(script)]
        want = CHEAP_CHECK_STEP.get(script)
        if want is None:
            self.assertEqual(len(names), 1, "scope: %d steps of checks.yml run %s (%s), and CHEAP_CHECK_STEP names none of them" % (len(names), script, ", ".join(names)))
            want = names[0]
        self.assertIn(want, names, "scope: CHEAP_CHECK_STEP names %r, which does not run %s (the steps that do: %s)" % (want, script, ", ".join(names)))
        return self.row_for(want)

    def assert_ci_job_reads(self, entry):
        job, step = job_and_step(entry)
        plan = subprocess.run([sys.executable, os.path.join(self.root, "bin", "ci-job"), job, "--plan", "--base", "origin/main", "--step", step],
                              cwd=self.root, capture_output=True, text=True)
        self.assertRegex(plan.stdout, r"(?m)^would run\s+%s$" % re.escape(step),
                         "ci-job does not read %r as a step of its job %r: %s" % (step, job, plan.stdout + plan.stderr))

    def test_pre_ready_the_declared_list_names_the_checks_steps_ci_job_reads(self):
        declared = self.declared()
        self.assertTrue(declared, "the repo's .github/stamp.json declares no merge.readyChecks, so the pre-ready run has no declared steps")
        for name in DECLARED_READY:
            row = self.row_for(name)
            self.assertIn(row, declared, "merge.readyChecks does not name %r, the row of the checks step %r" % (row, name))
        for entry in declared:
            self.assert_ci_job_reads(entry)

    def test_pre_ready_the_declared_list_names_the_scaffold_suite_under_the_job_that_holds_it(self):
        live = self.row_for(SCAFFOLD_STEP)  # the row checks.yml gives the suite, whichever job holds it
        self.assertIn(live, self.declared(), "merge.readyChecks does not name the scaffold suite as %r, so the pre-ready run does not read it" % live)
        self.assert_ci_job_reads(live)

    def test_pre_ready_the_declared_list_names_the_code_check_step_ci_job_reads(self):
        """The code-check step is a ready check, so a ruff error or a pinned tool's bug fails the draft's ready run, not CI after the draft goes ready."""
        row = self.row_for(CODE_CHECK_READY)
        [(_job, block)] = steps_named(CODE_CHECK_READY)  # row_for asserted one step
        self.assertEqual(step_key(block, "uses"), "$/actions/code-check", "scope: the %r step is not the local code-check action" % CODE_CHECK_READY)
        self.assertIn(row, self.declared(), "merge.readyChecks does not name %r, so the ready run never runs the code check" % row)
        self.assert_ci_job_reads(row)

    def test_pre_ready_the_declared_list_names_the_six_cheap_checks_by_their_workflow_step(self):
        """Each of the six CI-only checks is named in merge.readyChecks by the row that checks.yml gives the step running its script, and bin/ci-job reads that row's step in its job."""
        declared = self.declared()
        for script in CHEAP_CHECK_SCRIPTS:
            with self.subTest(script=script):
                row = self.cheap_row(script)
                self.assertIn(row, declared, "merge.readyChecks does not name %r, the row of the step that runs %s, so the draft's ready run never reads it" % (row, script))
                self.assert_ci_job_reads(row)


class PreReadyBaseRun(tl.CiJobStub, unittest.TestCase):
    """The base read of a failing ready check (merge.pre_ready_rows, the pre-ready run's verdict lines). A check that FAILs on the checkout runs
    once in a copy of the merge base of HEAD and origin/main, and its row says `passes on <sha9>: this change broke it`, `also fails on <sha9>` or `base not read: <reason>`.
    Every such row stays fail, and run_ready_checks still refuses. A check that passes on the checkout runs no copy. The stub logs each call's
    folder, so a call from any folder but the checkout is a base read. Repos are plain git in this run's folder; no remote is made."""

    def setUp(self):
        self.t = tempfile.mkdtemp(dir=tl.RUN_FOLDER)
        self.init_stub()

    def git(self, *args):
        return tm.sh(self.wt, "git", *args)

    def commit(self, message):
        self.git("add", "-A")
        self.git("-c", "user.name=lane", "-c", "user.email=lane@example.invalid", "-c", "commit.gpgsign=false", "commit", "-q", "-m", message)

    def make_repo(self, base_files, head_files, origin=True, remove=(), tip=None, texts=None, folder="repo"):
        """The checkout at <case>/repo: a base commit holding `base_files`, then a head commit that removes `remove` and adds `head_files`. origin/main
        names the base commit when `origin`. `tip` = (remove, add) makes origin/main name a commit T cut from the base commit instead: T removes the
        first list and adds the second, so the checkout is behind the tip and the merge base is the base commit (self.tip_sha is T). The base sha is
        read as its commit is made. Each file's text is its own path, but `texts` (path -> text) adds base files with the text given. `folder`
        names the checkout's folder."""
        self.wt = os.path.join(self.t, folder)
        os.makedirs(self.wt)
        self.git("init", "-q")
        for path in base_files:
            tm.put(os.path.join(self.wt, path), path + "\n")
        for path, text in (texts or {}).items():
            tm.put(os.path.join(self.wt, path), text)
        self.commit("base")
        self.base_sha = self.git("rev-parse", "HEAD")
        target = self.base_sha
        if tip is not None:
            self.git("switch", "-q", "-c", "tip-side")
            for path in tip[0]:
                self.git("rm", "-q", path)
            for path in tip[1]:
                tm.put(os.path.join(self.wt, path), path + " on the tip\n")
            self.commit("tip")
            self.tip_sha = target = self.git("rev-parse", "HEAD")
            self.git("switch", "-q", "-")
        for path in remove:
            self.git("rm", "-q", path)
        for path in head_files:
            tm.put(os.path.join(self.wt, path), path + " on the change\n")
        self.commit("change")
        if origin:
            self.git("update-ref", "refs/remotes/origin/main", target)

    def pre_ready(self, checks):
        """merge.pre_ready_rows on the checkout, with the stub as bin/ci-job. -> (rows, state, the printed text)."""
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            rows, (state, _lines, _log) = merge.pre_ready_rows(self.wt, 0, "main", checks, None)
        return rows, state, printed.getvalue()

    def assert_still_refuses(self, checks):
        """run_ready_checks on the same tree raises LintFail: a base row, pass or fail, lifts nothing."""
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(merge.LintFail, msg="run_ready_checks did not refuse a failing check with a base row"):
            merge.run_ready_checks(self.wt, 0, "main", checks)

    def calls_from(self, same_folder):
        """The stub's calls whose folder is (same_folder) or is not the checkout."""
        here = os.path.realpath(self.wt)
        return [c for c in self.lint_calls() if (os.path.realpath(c["cwd"]) == here) == same_folder]

    @staticmethod
    def steps_of(call):
        """The step names one ci-job call names with --step, in argv order."""
        argv = call["argv"]
        return [argv[i + 1] for i, arg in enumerate(argv[:-1]) if arg == "--step"]

    @staticmethod
    def phrase(out, verdict, name):
        """The text after `<verdict> <name> (` on the printed line that opens so, or None."""
        opening = "%s %s (" % (verdict, name)
        return next((line[len(opening):] for line in out.splitlines() if line.startswith(opening)), None)

    def test_fails_here_and_passes_on_base_names_the_base_and_still_refuses(self):
        self.make_repo(["base.txt"], ["BROKEN"])
        checks = ["Pass one", "Breaks on change"]
        self.use_ci_job([("PASS", name) for name in checks], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(checks)
        self.assertEqual(sorted(self.steps_of(c) for c in self.calls_from(False)), [["Breaks on change"]],
                         "the base read did not run the failing check alone, once, in a copy of the base: %s" % out)
        rest = self.phrase(out, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %s" % out)
        match = re.match(PASSES_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `passes on <sha9>: this change broke it`: %r" % rest)
        self.assertEqual(match.group(1), self.base_sha[:9], "the row names %s as the base, not the base commit" % match.group(1))
        self.assertEqual(state, "fail", "a base pass turned the check's fail into %s: %s" % (state, out))
        self.assert_still_refuses(checks)

    def test_fails_here_and_on_base_says_also_fails_and_still_refuses(self):
        self.make_repo(["base.txt", "SHARED"], ["note.txt"])
        checks = ["Pass one", "Breaks everywhere"]
        self.use_ci_job([("PASS", name) for name in checks], 0, file_fails={"Breaks everywhere": "SHARED"})
        rows, state, out = self.pre_ready(checks)
        self.assertEqual(sorted(self.steps_of(c) for c in self.calls_from(False)), [["Breaks everywhere"]],
                         "the base read did not run the failing check alone, once, in a copy of the base: %s" % out)
        rest = self.phrase(out, "fail", "Breaks everywhere")
        self.assertIsNotNone(rest, "no `fail Breaks everywhere (` line, so the row names no base: %s" % out)
        match = re.match(ALSO_FAILS_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `also fails on <sha9>`: %r" % rest)
        self.assertEqual(match.group(1), self.base_sha[:9], "the row names %s as the base, not the base commit" % match.group(1))
        self.assertEqual(state, "fail", "a base fail turned the check's fail into %s: %s" % (state, out))
        self.assert_still_refuses(checks)

    def test_passes_here_runs_no_copy_of_the_base(self):
        """The green control: a check that passes on the checkout is never read against the base."""
        self.make_repo(["base.txt"], ["note.txt"])
        checks = ["Pass one", "Breaks on change"]
        self.use_ci_job([("PASS", name) for name in checks], 0)
        rows, state, out = self.pre_ready(checks)
        self.assertEqual(len(self.calls_from(True)), 1, "premise: the checkout did not run ci-job once: %s" % out)
        self.assertTrue(any(line.startswith("pass Breaks on change") for line in out.splitlines()), "premise: no `pass Breaks on change` line: %s" % out)
        self.assertEqual([c["argv"] for c in self.calls_from(False)], [], "a passing check ran in a copy of the base")
        self.assertEqual(state, "pass", "every check passes, but the run reads %s: %s" % (state, out))

    def test_base_not_read_when_origin_main_is_absent(self):
        self.make_repo(["base.txt"], ["BROKEN"], origin=False)
        checks = ["Breaks on change"]
        self.use_ci_job([("PASS", "Breaks on change")], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(checks)
        self.assertTrue(any(line.startswith("fail Breaks on change") for line in out.splitlines()), "premise: the checkout's run did not FAIL the check: %s" % out)
        rest = self.phrase(out, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %s" % out)
        self.assertRegex(rest, BASE_NOT_READ, "a check with no origin/main names no reason the base was not read: %r" % rest)
        self.assertEqual(state, "fail", "an unread base turned the check's fail into %s: %s" % (state, out))

    def test_a_base_copy_that_crashes_reads_base_not_read(self):
        self.make_repo(["base.txt", "CRASH"], ["BROKEN"], remove=["CRASH"])
        checks = ["Breaks on change"]
        self.use_ci_job([("PASS", "Breaks on change")], 0, file_fails={"Breaks on change": "BROKEN"}, crash_where={"CRASH": 2})
        rows, state, out = self.pre_ready(checks)
        self.assertEqual(len(self.calls_from(False)), 1, "premise: the base copy was not run once: %s" % out)
        rest = self.phrase(out, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %s" % out)
        self.assertRegex(rest, BASE_NOT_READ, "a base copy that crashed names no reason it was not read: %r" % rest)
        self.assertEqual(state, "fail", "a crashed base copy turned the check's fail into %s: %s" % (state, out))

    def test_two_failing_checks_get_one_base_read_each(self):
        self.make_repo(["base.txt", "SHARED"], ["BROKEN"])
        checks = ["Breaks on change", "Breaks everywhere"]
        self.use_ci_job([("PASS", name) for name in checks], 0,
                        file_fails={"Breaks on change": "BROKEN", "Breaks everywhere": "SHARED"})
        rows, state, out = self.pre_ready(checks)
        self.assertEqual(sorted(self.steps_of(c) for c in self.calls_from(False)), [["Breaks everywhere"], ["Breaks on change"]],
                         "the two failing checks did not get one base read each, each naming its own check: %s" % out)
        rest_a = self.phrase(out, "fail", "Breaks on change")
        rest_b = self.phrase(out, "fail", "Breaks everywhere")
        self.assertIsNotNone(rest_a, "no `fail Breaks on change (` line: %s" % out)
        self.assertIsNotNone(rest_b, "no `fail Breaks everywhere (` line: %s" % out)
        self.assertIsNotNone(re.match(PASSES_ON_BASE, rest_a), "the first row does not say `passes on <sha9>`: %r" % rest_a)
        self.assertIsNotNone(re.match(ALSO_FAILS_ON_BASE, rest_b), "the second row does not say `also fails on <sha9>`: %r" % rest_b)
        self.assertEqual(state, "fail", "two failing checks read %s: %s" % (state, out))

    def test_a_base_read_leaves_the_checkout_as_it_was(self):
        self.make_repo(["base.txt"], ["BROKEN"])
        head, status, index = self.git("rev-parse", "HEAD"), self.git("status", "--porcelain"), self.git("ls-files", "--stage")
        self.use_ci_job([("PASS", "Breaks on change")], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(["Breaks on change"])
        self.assertEqual(len(self.calls_from(False)), 1, "premise: the base was not read, so nothing shows whether the read touched the checkout: %s" % out)
        self.assertEqual(self.git("rev-parse", "HEAD"), head, "the base read moved the checkout's HEAD")
        self.assertEqual(self.git("status", "--porcelain"), status, "the base read changed the checkout's working tree")
        self.assertEqual(self.git("ls-files", "--stage"), index, "the base read changed the checkout's index")
        self.assertTrue(os.path.isfile(os.path.join(self.wt, "BROKEN")), "the base read removed the checkout's BROKEN")

    def assert_base_copy_dropped(self, branches_before, out):
        """After the read: the copy is gone from the disk and from the checkout's `git worktree list`, and no branch was added to the checkout's repo."""
        copies = [c["cwd"] for c in self.calls_from(False)]
        self.assertEqual(len(copies), 1, "premise: the base copy was not read once, so nothing shows the copy was removed: %s" % out)
        self.assertFalse(os.path.exists(copies[0]), "the base copy is still on disk after the read: %s" % copies[0])
        listed = [os.path.realpath(line[len("worktree "):]) for line in self.git("worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]
        self.assertEqual(listed, [os.path.realpath(self.wt)], "the base read left a worktree in the checkout's repo: %s" % listed)
        self.assertEqual(self.git("branch", "--format=%(refname)"), branches_before, "the base read left a branch in the checkout's repo")

    def test_a_base_read_removes_its_copy_and_leaves_no_worktree_or_branch(self):
        self.make_repo(["base.txt"], ["BROKEN"])
        branches = self.git("branch", "--format=%(refname)")
        self.use_ci_job([("PASS", "Breaks on change")], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(["Breaks on change"])
        self.assert_base_copy_dropped(branches, out)

    def test_a_base_copy_that_crashes_is_removed_too(self):
        self.make_repo(["base.txt", "CRASH"], ["BROKEN"], remove=["CRASH"])
        branches = self.git("branch", "--format=%(refname)")
        self.use_ci_job([("PASS", "Breaks on change")], 0, file_fails={"Breaks on change": "BROKEN"}, crash_where={"CRASH": 2})
        rows, state, out = self.pre_ready(["Breaks on change"])
        self.assert_base_copy_dropped(branches, out)

    def test_level_checkout_names_the_base_commit_as_before(self):
        """The control: the merge base of HEAD and origin/main is origin/main itself, so the base read is the one it always was."""
        self.make_repo(["base.txt"], ["BROKEN"])
        checks = ["Pass one", "Breaks on change"]
        self.assertEqual(self.git("merge-base", "HEAD", "origin/main"), self.base_sha,
                         "premise: the merge base is not origin/main, so the checkout is behind and this case is no control")
        self.use_ci_job([("PASS", name) for name in checks], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(checks)
        self.assertEqual(sorted(self.steps_of(c) for c in self.calls_from(False)), [["Breaks on change"]],
                         "the base read did not run the failing check alone, once, in a copy of the base: %s" % out)
        rest = self.phrase(out, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %s" % out)
        match = re.match(PASSES_ON_BASE, rest)
        self.assertIsNotNone(match, "the level checkout's row does not say `passes on <sha9>: this change broke it`: %r" % rest)
        self.assertEqual(match.group(1), self.base_sha[:9], "the row names %s as the base, not the base commit" % match.group(1))
        self.assertEqual(state, "fail", "a base pass turned the check's fail into %s: %s" % (state, out))

    def test_behind_the_base_tip_reads_the_merge_base_and_says_also_fails(self):
        """A lane cut before the base's tip removes BROKEN. The check fails at the merge base and on the checkout, and passes at the tip the checkout is
        behind. The base copy is the merge base, and the row names it as also failing, so it blames this change for nothing the base lacks."""
        self.make_repo(["base.txt", "BROKEN"], ["note.txt"], tip=(["BROKEN"], ["tip.txt"]))
        checks = ["Pass one", "Breaks on change"]
        self.assertEqual(self.git("merge-base", "HEAD", "origin/main"), self.base_sha,
                         "premise: the merge base of HEAD and origin/main is not the commit the change started from")
        self.assertNotEqual(self.base_sha, self.tip_sha, "premise: the merge base is the tip, so the checkout is level and this case is no behind case")
        self.assertEqual(self.git("ls-tree", "--name-only", self.base_sha, "BROKEN"), "BROKEN", "premise: the merge base holds BROKEN, so the check fails there")
        self.assertEqual(self.git("ls-tree", "--name-only", self.tip_sha, "BROKEN"), "", "premise: the tip lacks BROKEN, so the check passes there")
        self.use_ci_job([("PASS", name) for name in checks], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(checks)
        copies = self.calls_from(False)
        self.assertEqual(sorted(self.steps_of(c) for c in copies), [["Breaks on change"]],
                         "the base read did not run the failing check alone, once, in a copy of the base: %s" % out)
        self.assertEqual(copies[0]["head"], self.base_sha, "the base read ran in a copy at %s, not the merge base %s: %s"
                         % (copies[0]["head"][:9], self.base_sha[:9], out))
        rest = self.phrase(out, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %s" % out)
        match = re.match(ALSO_FAILS_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `also fails on <sha9>`: the base read did not run on the merge base: %r" % rest)
        self.assertEqual(match.group(1), self.base_sha[:9], "the row names %s as the base, not the merge base %s" % (match.group(1), self.base_sha[:9]))
        self.assertEqual(state, "fail", "a base fail turned the check's fail into %s: %s" % (state, out))
        self.assert_still_refuses(checks)

    def test_behind_the_base_tip_reads_the_merge_base_and_says_this_change_broke_it(self):
        """The change adds BROKEN. The check passes at the merge base and fails on the checkout and at the tip the checkout is behind. The row names the
        merge base, where the check passed, and not the tip, where it fails too."""
        self.make_repo(["base.txt"], ["BROKEN"], tip=([], ["BROKEN", "tip.txt"]))
        checks = ["Pass one", "Breaks on change"]
        self.assertEqual(self.git("merge-base", "HEAD", "origin/main"), self.base_sha,
                         "premise: the merge base of HEAD and origin/main is not the commit the change started from")
        self.assertNotEqual(self.base_sha, self.tip_sha, "premise: the merge base is the tip, so the checkout is level and this case is no behind case")
        self.assertEqual(self.git("ls-tree", "--name-only", self.base_sha, "BROKEN"), "", "premise: the merge base lacks BROKEN, so the check passes there")
        self.assertEqual(self.git("ls-tree", "--name-only", self.tip_sha, "BROKEN"), "BROKEN", "premise: the tip holds BROKEN, so the check fails there too")
        self.use_ci_job([("PASS", name) for name in checks], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(checks)
        copies = self.calls_from(False)
        self.assertEqual(sorted(self.steps_of(c) for c in copies), [["Breaks on change"]],
                         "the base read did not run the failing check alone, once, in a copy of the base: %s" % out)
        self.assertEqual(copies[0]["head"], self.base_sha, "the base read ran in a copy at %s, not the merge base %s: %s"
                         % (copies[0]["head"][:9], self.base_sha[:9], out))
        rest = self.phrase(out, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %s" % out)
        match = re.match(PASSES_ON_BASE, rest)
        self.assertIsNotNone(match, "the row does not say `passes on <sha9>: this change broke it`: the base read did not run on the merge base: %r" % rest)
        self.assertEqual(match.group(1), self.base_sha[:9], "the row names %s as the base, not the merge base %s" % (match.group(1), self.base_sha[:9]))
        self.assertEqual(state, "fail", "a base pass turned the check's fail into %s: %s" % (state, out))
        self.assert_still_refuses(checks)

    # A check that needs installed packages. The real bin/ci-job runs the workflow; npm, npx, pip and yarn are stand-ins that record their folder and arguments.
    CHECK_DEPS = ("import os, sys\n"
                  "wanted = sys.argv[1:] or ['installed']\n"
                  "sys.exit(0 if all(os.path.exists(w) for w in wanted) and not os.path.exists('BROKEN') else 1)\n")
    INSTALL_STEP = "      - name: Install deps\n        run: npm ci\n"
    CHECK_STEP = "      - name: Check deps\n        run: python3 lint/check_deps.py\n"

    def install_repo(self, steps, head_files=("BROKEN",), base_files=("base.txt",), remove=()):
        """A checkout, in a folder with a space, whose job `checks` holds `steps`, with the stand-ins on PATH and a rerun cache of its own.
        npm writes `installed`, and fails in a tree that holds NO_INSTALL."""
        workflow = "name: t\non: push\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n" + "".join(steps)
        self.make_repo(list(base_files), list(head_files), remove=remove, folder="a repo",
                       texts={".github/workflows/checks.yml": workflow, "lint/check_deps.py": self.CHECK_DEPS,
                              ".gitignore": "installed\ntyped\n"})
        self.installs = os.path.join(self.t, "install-calls.txt")
        stubs = os.path.join(self.t, "stubs")
        os.makedirs(stubs)
        record = "#!/bin/sh\necho \"$(pwd -P)|%s $*\" >> '" + self.installs.replace("\\", "/") + "'\n"
        write_standin(stubs, "npm", record % "npm" + "if [ -e NO_INSTALL ]; then exit 1; fi\ntouch installed\n")
        write_standin(stubs, "npx", record % "npx" + "touch typed\n")
        write_standin(stubs, "pip", record % "pip")
        write_standin(stubs, "yarn", record % "yarn")
        env = unittest.mock.patch.dict(os.environ, {"PATH": os.pathsep.join([stubs, os.environ.get("PATH", "")]),
                                                    "XDG_CACHE_HOME": os.path.join(self.t, "cache")})
        env.start()
        self.addCleanup(env.stop)
        for name in ("CI_JOB_NO_CACHE", "VERDICT_LOG"):
            os.environ.pop(name, None)  # patch.dict puts both back

    def base_installs(self):
        """The stand-ins' calls made outside the checkout, each `<command> <args>`."""
        if not os.path.exists(self.installs):
            return []
        with open(self.installs, encoding="utf-8") as f:
            rows = [line.rstrip("\n").partition("|") for line in f]
        return [call for where, _, call in rows if os.path.basename(where) != os.path.basename(self.wt)]

    def assert_passes_on_base(self, out, name):
        rest = self.phrase(out, "fail", name)
        self.assertIsNotNone(rest, "no `fail %s (` line: %s" % (name, out))
        self.assertRegex(rest, "^" + PASSES_ON_BASE, "the base read did not say the check passes on the base: %s" % out)

    def test_a_check_that_needs_an_install_is_not_said_to_fail_on_the_base(self):
        for listed in (True, False):
            with self.subTest(listed_in_ready_checks=listed):
                self.t = tempfile.mkdtemp(dir=tl.RUN_FOLDER)
                self.init_stub()
                self.install_repo([self.INSTALL_STEP, self.CHECK_STEP])
                rows, state, out = self.pre_ready(["Install deps", "Check deps"] if listed else ["Check deps"])
                self.assert_passes_on_base(out, "Check deps")
                self.assertEqual(self.base_installs(), ["npm ci"], "the base copy did not install once: %s" % out)
                self.assertEqual(state, "fail", out)

    def test_a_check_that_needs_an_install_and_fails_on_the_base_says_also_fails(self):  # the control: green on the old code
        """An install that CI skips, by an if: that reads false on a pull request, blocks nothing: the row still says the check also fails there.
        The real bin/ci-job prints the skipped step's line, so this holds merge's copy of its wording equal to it."""
        skipped = self.INSTALL_STEP + "        if: github.event_name == 'merge_group'\n"
        for install, ran in ((self.INSTALL_STEP, ["npm ci"]), (skipped, [])):
            with self.subTest(install_skipped=not ran):
                self.t = tempfile.mkdtemp(dir=tl.RUN_FOLDER)
                self.init_stub()
                self.install_repo([install, self.CHECK_STEP], head_files=("note.txt",), base_files=("base.txt", "BROKEN"))
                rows, state, out = self.pre_ready(["Check deps"])
                rest = self.phrase(out, "fail", "Check deps")
                self.assertIsNotNone(rest, "no `fail Check deps (` line: %s" % out)
                self.assertRegex(rest, "^" + ALSO_FAILS_ON_BASE, "a check that truly fails on the base does not say so: %s" % out)
                self.assertEqual(self.base_installs(), ran, "the base copy did not run exactly the installs CI would run: %s" % out)

    def test_the_failing_checks_of_one_job_install_once_on_the_base(self):
        second = "      - name: Check deps again\n        run: python3 lint/check_deps.py installed\n"
        for install_fails in (False, True):
            with self.subTest(install_fails_on_base=install_fails):
                self.t = tempfile.mkdtemp(dir=tl.RUN_FOLDER)
                self.init_stub()
                self.install_repo([self.INSTALL_STEP, self.CHECK_STEP, second],
                                  base_files=("base.txt", "NO_INSTALL") if install_fails else ("base.txt",),
                                  remove=("NO_INSTALL",) if install_fails else ())
                rows, state, out = self.pre_ready(["Check deps", "Check deps again"])
                for name in ("Check deps", "Check deps again"):
                    if install_fails:
                        self.assertEqual((self.phrase(out, "fail", name) or "").split("):")[0],
                                         "base not read: install step Install deps did not pass on %s" % self.base_sha[:9],
                                         "a base whose install failed does not read as not read: %s" % out)
                    else:
                        self.assert_passes_on_base(out, name)
                self.assertEqual(self.base_installs(), ["npm ci"], "npm did not run exactly once on the base: %s" % out)

    def test_the_base_copy_runs_the_install_steps_above_the_check_by_ci_job_s_names(self):
        """An unnamed install (ci-job names it `step N`, wait steps not counted) and a quoted name with a comment line are run. A commented
        install line, a pip install and an install below the failing check are not."""
        steps = ["      - uses: actions/checkout@v4\n",
                 "      - name: Setup\n        background: true\n        run: echo setup\n",
                 "      - wait-all: true\n",
                 "      - run: npm ci\n",
                 "      - name: \"Astro types\"\n        run: |\n          # types first\n          npx astro sync\n",
                 "      - name: Decoy\n        run: |\n          # npm ci --decoy\n          echo decoy\n",
                 "      - name: Python packages\n        run: pip install -r requirements.txt\n",
                 "      - name: Check deps\n        run: python3 lint/check_deps.py installed typed\n",
                 "      - name: Later install\n        run: yarn install --immutable\n"]
        self.install_repo(steps)
        rows, state, out = self.pre_ready(["Check deps"])
        self.assert_passes_on_base(out, "Check deps")
        self.assertEqual(self.base_installs(), ["npm ci", "npx astro sync"], "the base copy did not run exactly the installs above the check: %s" % out)

    def test_no_merge_base_reads_base_not_read(self):
        """origin/main names an unrelated root commit holding the base's tree, so HEAD and origin/main share no commit. The row says base not read,
        and no copy of that commit runs."""
        self.make_repo(["base.txt"], ["BROKEN"])
        tree = self.git("rev-parse", self.base_sha + "^{tree}")
        unrelated = self.git("-c", "user.name=lane", "-c", "user.email=lane@example.invalid", "-c", "commit.gpgsign=false",
                             "commit-tree", tree, "-m", "unrelated base")
        self.git("update-ref", "refs/remotes/origin/main", unrelated)
        done = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], cwd=self.wt, capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, "premise: git found a merge base of HEAD and origin/main, so the case has one to read: %r" % done.stdout)
        self.use_ci_job([("PASS", "Breaks on change")], 0, file_fails={"Breaks on change": "BROKEN"})
        rows, state, out = self.pre_ready(["Breaks on change"])
        self.assertTrue(any(line.startswith("fail Breaks on change") for line in out.splitlines()), "premise: the checkout's run did not FAIL the check: %s" % out)
        rest = self.phrase(out, "fail", "Breaks on change")
        self.assertIsNotNone(rest, "no `fail Breaks on change (` line, so the row names no base: %s" % out)
        self.assertRegex(rest, BASE_NOT_READ, "a check with no merge base names no reason the base was not read: %r" % rest)
        self.assertEqual(self.calls_from(False), [], "a check with no merge base ran in a copy of origin/main, the unrelated commit")
        self.assertEqual(state, "fail", "a check with no merge base turned its fail into %s: %s" % (state, out))


if __name__ == "__main__":
    unittest.main()
