#!/usr/bin/env python3
"""Suite for the phase-timing lines of merge.confirm (roadmap step merge-tool-phase-timing).

Run: python3 merge/test_merge_phase_timing.py
merge.timed_phase(name) prints `merge: phase <name>: start`, then `merge: phase <name>: done in <N> s` on a normal exit. When the
block raises, it prints `merge: phase <name>: stopped after <N> s` and re-raises. confirm wraps these phases in this order: lock,
main-run, open-head, head-checks, record-claim (a run that pushes a claim), prove, merge-call. No debt-check phase: ruling R2 (owner, 14:07 CST Nov 10) moved the Retire run into CI.
The after-merge steps are phases too, in this order: after-merge-lock (the wait only, not the steps under the lock), local-base,
install (afterMerge), branch-delete, prose-judge, where-else, pace, safe-sweep. A step that does not run prints no line.
The most lines a run prints: 30 (a PUT run that claims and merges in one run, 15 phases), 18 for a queue-merged pull request (9), 12 for an enqueue (6).
Cases 1 and 2 drive the helper with a fake clock (merge.time.time), so no case sleeps. Cases 3 and 4 run merge.main through the
scripted host of merge/test_merge.py: the Env fixture and its model guard come from there, a case extends it, and nothing is copied.
Importing test_merge runs none of its cases.
Cost per case: a successful run prints two lines a phase, starts no thread, and leaves no file in its temp root or in its clone.
No case calls a model, installs or sweeps: the judges and the pace reader are stubs, afterMerge is `exit 0`, and tm.Env stubs the sweep.
Temp files: each case's folder comes from tm.Env, which takes this run's folder (lint/_test_temp.py) and removes it at exit.
"""
import ast, contextlib, io, os, re, sys, tempfile, threading, unittest, unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402
import test_merge as tm  # noqa: E402  the Env fixture, the scripted host and the fake clock (Clock); importing it runs none of its cases
import sweep  # noqa: E402  janitor/sweep.py, on the path test_merge sets
import agent_end_reap  # noqa: E402  janitor/agent_end_reap.py, on the same path: its _log_lock is the after-merge lock

PHASES = ("lock", "main-run", "open-head", "head-checks", "prove", "merge-call")  # the phases of a confirm with nothing to claim, in the order it runs them
AFTER_PHASES = ("after-merge-lock", "local-base", "install", "branch-delete", "prose-judge", "where-else", "pace", "safe-sweep")  # once the merge landed
PHASE_LINE = re.compile(r"merge: phase ([a-z-]+): (?:(start)|done in (\d+) s|stopped after (\d+) s)")


def setUpModule():
    tm.install_model_guard()  # the base of test_merge: a join here runs the prose judge, and no case starts `claude -p`


def phase(name):
    """merge.timed_phase(name), or a no-op context while merge.py has none. The red run then fails on the lines the block printed (none),
    and not on a missing name."""
    make = getattr(merge, "timed_phase", None)
    return make(name) if make is not None else contextlib.nullcontext()


def phase_forms(text):
    """-> (name, kind, seconds) for each `merge: phase` line of `text`, in order. kind is start, done or stopped; seconds is None for a start.
    A phase line in none of the three forms comes back as ("?", its text, None), so the comparison that reads it fails on that line."""
    forms = []
    for line in text.splitlines():
        if not line.startswith("merge: phase "):
            continue
        m = PHASE_LINE.fullmatch(line)
        if m is None:
            forms.append(("?", line, None))
            continue
        name, start, done, stopped = m.groups()
        if start:
            forms.append((name, "start", None))
        elif done is not None:
            forms.append((name, "done", int(done)))
        else:
            forms.append((name, "stopped", int(stopped)))
    return forms


def phase_pairs(text):
    """-> (name, kind) for each `merge: phase` line of `text`: the form without its seconds, for a run whose seconds are real."""
    return [(name, kind) for name, kind, _ in phase_forms(text)]


class TimedPhaseLines(unittest.TestCase):
    """timed_phase prints one start line, then one done or stopped line, with whole seconds of the fake clock. The clock is tm.Clock: the
    block moves it on, so no case sleeps and no assert reads the real clock."""

    def printed(self, advance, fail=None):
        """-> (the text the block prints, the exception the block raised or None). The block is one phase named lock. It moves the fake clock
        by `advance` s, then raises `fail` when one is given."""
        clock = tm.Clock(1000.0)
        out, err = io.StringIO(), None
        with unittest.mock.patch.object(merge.time, "time", clock.now), contextlib.redirect_stdout(out):
            try:
                with phase("lock"):
                    clock.t += advance
                    if fail is not None:
                        raise fail
            except Exception as e:  # the block's own error: the case reads it below, it is never a crash of this helper
                err = e
        return out.getvalue(), err

    def test_one_start_line_then_one_done_line_in_whole_seconds(self):
        # The empty state (0 s), a fraction that rounds up (4.6 s, so round and not int), and a long phase (7200.4 s).
        for advance, want in ((0, 0), (4.6, 5), (7200.4, 7200)):
            with self.subTest(advance=advance):
                text, err = self.printed(advance)
                self.assertIsNone(err, f"the block raised {err!r} with no fault set")
                self.assertEqual(phase_forms(text), [("lock", "start", None), ("lock", "done", want)],
                                 f"the block advanced the clock {advance} s; the printed phase lines are wrong")

    def test_a_block_that_raises_prints_stopped_and_reraises_the_same_exception(self):
        boom = merge.Stop("the head's own checks are not green")
        text, err = self.printed(3.2, fail=boom)
        self.assertIs(err, boom, f"the block's exception was not re-raised as it was raised: {err!r}")
        self.assertEqual(phase_forms(text), [("lock", "start", None), ("lock", "stopped", 3)],
                         "a block that raised after 3.2 s did not print start, then stopped after 3 s, and no done line")


class TimedPhaseStartsNoThread(unittest.TestCase):
    """The decision's cost sentence: timed_phase starts no thread. The count is of Thread.start calls made while a phase runs, so a thread
    that starts and is joined inside the helper is seen."""

    def test_a_phase_makes_no_thread_start_call(self):
        starts = []
        real_start = threading.Thread.start

        def counting_start(thread):
            starts.append(thread.name)
            return real_start(thread)
        with unittest.mock.patch.object(threading.Thread, "start", counting_start), contextlib.redirect_stdout(io.StringIO()):
            with phase("lock"):
                pass
            try:
                with phase("prove"):
                    raise merge.Stop("a refusal")
            except merge.Stop:
                pass
        self.assertEqual(starts, [], "timed_phase started a thread")


class BrokenStdout:
    """A stdout whose pipe reader is gone (`merge N --confirm | head -1`): every write fails as the OS fails it."""
    encoding = "utf-8"

    def write(self, _text):
        raise BrokenPipeError(32, "Broken pipe")

    def flush(self):
        raise BrokenPipeError(32, "Broken pipe")


class TimingLineNeverStopsTheRun(unittest.TestCase):
    """A timing line that cannot be written must not change what the phase does: a failed print after the lock is taken would leave the
    lock held, because confirm releases it in a try that starts after the lock phase."""

    def run_block(self, fail=None):
        """-> (whether the block ran to its end, the exception that left the phase or None), with stdout broken for the whole phase."""
        ran, err = [], None
        with unittest.mock.patch.object(sys, "stdout", BrokenStdout()):
            try:
                with phase("lock"):
                    ran.append("start")
                    if fail is not None:
                        raise fail
                    ran.append("end")
            except BaseException as e:  # the case reads it below
                err = e
        return ran, err

    def test_a_block_runs_to_its_end_when_the_start_and_done_lines_cannot_be_written(self):
        ran, err = self.run_block()
        self.assertEqual(ran, ["start", "end"], "the block did not run to its end with stdout broken")
        self.assertIsNone(err, f"a broken stdout stopped the phase with {err!r}")

    def test_the_blocks_own_exception_leaves_the_phase_as_it_was_raised_when_the_stopped_line_cannot_be_written(self):
        boom = merge.Stop("the head's own checks are not green")
        ran, err = self.run_block(fail=boom)
        self.assertEqual(ran, ["start"])
        self.assertIs(err, boom, f"a broken stdout replaced the block's exception with {err!r}")


class Stopped(BaseException):
    """What a case's fault raises inside an after-merge step. A BaseException, so no handler of the step swallows it."""


CONFIRM_PATH = {"merge_confirm.py": ("confirm", "confirm_merged"), "merge_after_land.py": ("after_landed", "after_lock")}  # the functions of `merge N --confirm`, before the merge and after it
# The calls of CONFIRM_PATH that need no timed_phase around them, by reason. A new call is in none of these, so it fails until it is wrapped or listed here.
NOT_PHASES = {
    "prints, words or decides on values already read; no I/O of its own": (
        "_m.say", "_m.head_not_green", "_m.head_check_failed", "_m.head_check_red", "_m.checks_read_of", "_m.proof_kw", "_m.waits_on_no_check",
        "_m.needs_head_proof", "_m.is_integration_pr", "_m.lift_message", "_m.record_lift", "_m.is_net", "_m.stamp_stop", "_m.lock_limit",
        "_m.HEAD_MOVED.format", "_m.PROOF_WAYS.format", "_m.MERGED_AS_LINE.format", "_m.MERGED_BY_QUEUE_LINE.format", "finish_after_merge", "_m.say_title_line", "_m.os.path.join", "_m.os.path.exists", "_m.os.makedirs", "_m.os.getpid", "_m.time.sleep"),
    "a stop or a failure path, run only when the merge does not go on": ("_m.Stop", "_m.Held", "_m.NetStop", "_m.Unproven", "_m.revert_claim", "_m.shutil.rmtree"),
    "scanned by this case itself, call by call": ("confirm_merged", "_m.after_landed", "_m.after_lock"),
    "times itself: its wait is the after-merge-lock phase inside it, which ConfirmPhases pins": ("after_merge_lock",),
    "the draft step, which never merges and prints the lines of its own ready checks": ("_m.draft_step", "draft_refusal"),
}
# Calls that do read or write outside the process and have no phase. Each reason says why the time cannot matter or cannot be told apart; "unmeasured" marks
# a time no run has measured. A call that is in neither table turns the case below red.
UNTIMED = {
    "one request, or one fetch of one branch, bounded by that request: a slow one has no other remedy than the network's": (
        "host.pr", "host.queue_rule", "_m.queue_merged", "_m.relayed_head_holds"),
    "the silent-undo scan prints its own lines, and the cited run is read inside it": ("_m.undo_check", "host.cited_run"),
    "local git or stamp reads and writes of the clone, no network: short beside a phase": (
        "_m.head_config_refusal", "_m.head_under_claims", "_m.refuse_dropped_lane", "_m.holds_base", "_m.section_clash",
        "_m.base_stamp_config", "_m.own_claim", "_m.head_claim", "_m.claim_under_head", "_m.refuse_bad_pr", "_m.drop_worktree",
        "_m.prose_judge_plan", "_m.where_else_plan"),
    "git by hand: local, except the two fetches of a queue-merged pull request, whose time is unmeasured": ("_m.git",),
    "the fetch of every branch head before an enqueue: one fetch, time unmeasured": ("_m.fetch_branch_heads",),
    "runs on each default-branch confirm to learn whether there is a claim, so a phase would print on a run that claims nothing; time unmeasured": ("_m.do_claim",),
    "one write of the merge lock": ("_m.extend_lock", "lock.release"),
    "a few requests after the merge landed, each failure printing its own line: time unmeasured": (
        "_m.cancel_replaced_runs", "_m.sync_type_labels", "_m.give_back_pr_lease", "save_judge_flags", "_m.close_members_landed"),
}


def untimed_calls(source, functions):
    """-> [(call name, line)] for each step call of `functions` in `source` that sits in no `with _m.timed_phase(...)` block. A step call is a
    call of `_m.*`, `host.*`, `lock.*`, a function of the file, a callable parameter or an imported name; a builtin and a method of a local
    value are not. A function defined inside one of `functions` is read where it is called, so its calls count as timed there."""
    tree = ast.parse(source)
    top = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    found = []

    def dotted(node):
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        return ".".join([node.id, *reversed(parts)]) if isinstance(node, ast.Name) else None

    for function in functions:
        root = top[function]
        inner = {n.name: n for n in ast.walk(root) if isinstance(n, ast.FunctionDef) and n is not root}
        args = {a.arg for a in ast.walk(root) if isinstance(a, ast.arg)}
        imported = {a.asname or a.name for n in ast.walk(root) if isinstance(n, ast.Import) for a in n.names}

        def visit(node, timed, open_inner):
            if isinstance(node, ast.FunctionDef):
                return
            if isinstance(node, ast.With):
                for item in node.items:
                    visit(item.context_expr, timed, open_inner)
                    call = item.context_expr
                    timed = timed or (isinstance(call, ast.Call) and dotted(call.func) == "_m.timed_phase")
                for child in node.body:
                    visit(child, timed, open_inner)
                return
            if isinstance(node, ast.Call):
                name, func = dotted(node.func), node.func
                if isinstance(func, ast.Call) and dotted(func.func) == "getattr":  # getattr(host, "x", ...)(): a call of host.x
                    name = f"{dotted(func.args[0])}.{func.args[1].value}"
                head = name.split(".")[0] if name else None
                if name in inner and name not in open_inner:
                    for child in inner[name].body:
                        visit(child, timed, open_inner | {name})
                elif name and name != "_m.timed_phase" and not timed and (head in ("_m", "host", "lock") or name in top or name in args or head in imported):
                    found.append((name, node.lineno))
            for child in ast.iter_child_nodes(node):
                visit(child, timed, open_inner)

        for statement in root.body:
            visit(statement, False, frozenset())
    return found


class StepsArePhases(unittest.TestCase):
    """Each step of `merge N --confirm` runs inside a timed_phase, or is listed with its reason (owner, 16:05 CST Dec 24 2026: a shared helper
    that a later step did not use is a gap). It reads the code with ast and runs none of it."""

    def test_each_confirm_step_is_in_a_timed_phase_or_listed(self):
        listed = {name for group in (NOT_PHASES, UNTIMED) for names in group.values() for name in names}
        found = []
        for file, functions in CONFIRM_PATH.items():
            with open(os.path.join(HERE, file), encoding="utf-8") as f:
                found += [(file, name, line) for name, line in untimed_calls(f.read(), functions)]
        self.assertIn("host.pr", {name for _f, name, _l in found}, "the scan did not find the confirm path's first read, so it reads nothing")
        self.assertEqual([f"{file}:{line} {name}" for file, name, line in found if name not in listed], [],
                         "these steps run outside `with _m.timed_phase(...)`: wrap each, or list it in NOT_PHASES with its reason")

    def test_the_scan_reports_a_new_unwrapped_step_and_no_wrapped_or_quoted_one(self):
        source = (
            "def after_lock(host):\n"
            "    def inner():\n"
            "        _m.read_inside()\n"
            "    with _m.timed_phase('a'):\n"
            "        _m.wrapped()\n"
            "        inner()\n"
            "    text = '''/* # //\n"
            "    _m.in_a_template()\n"
            "    ''' + \"it's // _m.in_a_string()\"  # _m.in_a_comment()\n"
            "    text.strip()\n"
            "    _m.new_step()\n"
            "    getattr(host, 'new_read', None)()\n")
        self.assertEqual(untimed_calls(source, ("after_lock",)), [("_m.new_step", 11), ("host.new_read", 12)])


class ConfirmPhases(tm.Env):
    """A scripted confirm run through merge.main, on the fixture's FakeHost. leave_no_pending_record leaves the lane nothing to claim, so the
    one run reaches merge-call. A run with a claim to push stops after prove and merges on a second run: that run is not a one-run case."""

    def set_steps(self, install=True, delete=True, judges=True, claim=False, queued=False):
        """Choose which after-merge steps run: the base's afterMerge and deleteBranch, and whether the two judges have a plan. The judges'
        runs and the pace reader are stubs. `queued`: the case calls land_queue_merge next, which removes the pending record itself."""
        cfg = dict(tm.CONFIG, merge=dict(tm.CONFIG["merge"], afterMerge=["exit 0"] if install else [], deleteBranch=delete))
        if claim:  # feat keeps its pending record, and with no required check the run claims, pushes and merges in one go
            cfg["merge"]["requiredChecks"] = "none"
        tm.put_base_config(self, tm.json.dumps(cfg))
        plan = "plan" if judges else None
        for name, value in (("prose_judge_plan", plan), ("where_else_plan", plan), ("prose_judge_run", []), ("where_else_run", []),
                            ("pace_lines", ["pace: stub"])):
            patch = unittest.mock.patch.object(merge, name, return_value=value)
            patch.start()
            self.addCleanup(patch.stop)
        if not claim and not queued:
            self.leave_no_pending_record()

    def test_a_successful_run_prints_each_phase_start_then_done_in_order(self):
        self.set_steps()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the run merged, so every phase ran
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(len(self.sweep_runs), 1, out)
        self.assertEqual(phase_pairs(out), [(p, k) for p in PHASES + AFTER_PHASES for k in ("start", "done")],
                         "the phase lines of a successful run are not each phase's start then done, in confirm's order, and no others")

    def stopped_in(self, name, target, attribute, fault, merged=True, **steps):
        """Run a confirm in which `target.attribute` is `fault`, which raises Stopped inside the step `name`. `merged`: the step comes after the merge."""
        self.set_steps(**steps)
        out = io.StringIO()
        with unittest.mock.patch.object(target, attribute, fault), self.assertRaises(Stopped):
            self.run_merge_once("7", "--confirm", stdout=out)
        self.assertEqual(bool(getattr(self.host, "merged", False)), merged, out.getvalue())  # scope first: the fault came on the expected side of the merge
        self.assertEqual(phase_pairs(out.getvalue())[-2:], [(name, "start"), (name, "stopped")],
                         f"a fault inside the {name} step did not leave that phase's start and stopped lines as the last two")

    def test_a_run_that_claims_and_merges_prints_the_most_lines_a_run_can_print(self):
        self.set_steps(claim=True)
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: one run claimed and merged
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertRegex(out, r"merge: Record-claim: .* pushed to feat")
        ran = ("lock", "main-run", "open-head", "head-checks", "record-claim", "prove", "merge-call") + AFTER_PHASES
        self.assertEqual(phase_pairs(out), [(p, k) for p in ran for k in ("start", "done")],
                         "a one-run claim and merge does not print each step's start then done, record-claim between head-checks and prove")
        self.assertEqual(len(phase_pairs(out)), 30, out)

    def test_a_fault_in_the_head_worktree_prints_its_stopped_line(self):
        self.stopped_in("open-head", merge, "add_worktree", unittest.mock.Mock(side_effect=Stopped()), merged=False)

    def test_a_fault_in_the_claim_push_prints_its_stopped_line(self):
        self.stopped_in("record-claim", merge, "push_branch", unittest.mock.Mock(side_effect=Stopped()), merged=False, claim=True)

    def test_a_fault_in_the_local_base_move_prints_its_stopped_line(self):
        self.stopped_in("local-base", merge._al, "ff_main", unittest.mock.Mock(side_effect=Stopped()))

    def test_a_pull_request_the_queue_merged_prints_open_head_then_each_after_merge_step(self):
        self.set_steps(queued=True)
        self.land_queue_merge(after="exit 0")  # its own base config: afterMerge is `exit 0`, and the branch is deleted
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the after-merge steps ran and passed
        self.assertIn("#7 was merged by the queue", out)
        ran = ("open-head",) + AFTER_PHASES
        self.assertEqual(phase_pairs(out), [(p, k) for p in ran for k in ("start", "done")],
                         "a queue-merged pull request's phase lines are not open-head and then the after-merge steps")

    def test_a_fault_in_the_after_merge_lock_wait_prints_its_stopped_line(self):
        real = agent_end_reap._log_lock

        def lock(path, deadline):
            if path.endswith("merge-after-merge"):
                raise Stopped()
            return real(path, deadline)
        self.stopped_in("after-merge-lock", agent_end_reap, "_log_lock", lock)

    def test_a_fault_in_the_install_prints_its_stopped_line(self):
        real = merge.resolve_program

        def resolve(program, *env):
            if program == "bash" and not env:  # after_merge's own read of bash; merge.sh passes its env too
                raise Stopped()
            return real(program, *env)
        self.stopped_in("install", merge, "resolve_program", resolve)

    def test_a_fault_in_the_branch_delete_prints_its_stopped_line(self):
        self.stopped_in("branch-delete", merge._al, "cut_local", unittest.mock.Mock(side_effect=Stopped()))

    def test_a_fault_in_the_prose_judge_prints_its_stopped_line(self):
        self.stopped_in("prose-judge", merge, "prose_judge_run", unittest.mock.Mock(side_effect=Stopped()))

    def test_a_fault_in_the_where_else_call_prints_its_stopped_line(self):
        self.stopped_in("where-else", merge, "where_else_run", unittest.mock.Mock(side_effect=Stopped()))

    def test_a_fault_in_the_pace_reader_prints_its_stopped_line(self):
        self.stopped_in("pace", merge, "pace_lines", unittest.mock.Mock(side_effect=Stopped()))

    def test_a_fault_in_the_safe_sweep_prints_its_stopped_line(self):
        self.stopped_in("safe-sweep", sweep, "sweep_repo", unittest.mock.Mock(side_effect=Stopped()))

    def test_a_head_that_is_not_green_stops_inside_head_checks_and_goes_no_further(self):
        self.host.state = "red: checks: fail"  # refused before the claim: the lane's pending record is still there, and nothing is pushed
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertNotEqual(rc, 0, out)  # scope first: the head was refused
        self.assertIn("a check is red: checks: fail", out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(phase_pairs(out), [("lock", "start"), ("lock", "done"), ("main-run", "start"), ("main-run", "done"),
                                            ("open-head", "start"), ("open-head", "done"), ("head-checks", "start"), ("head-checks", "stopped")],
                         "a refused head's phase lines do not end at head-checks stopped, with no prove or merge-call line")

    def test_a_step_that_does_not_run_prints_no_line_and_the_run_costs_no_thread_or_file(self):
        self.set_steps(install=False, delete=False, judges=False)
        tmp_root = os.path.join(self.t, "run-tmp")  # the run's own temp root: the worktree tree is made under it, and removed by the run
        os.makedirs(tmp_root)
        threads_before = set(threading.enumerate())  # a set, not a count: a daemon thread of an earlier case may end during the run
        with unittest.mock.patch.object(tempfile, "tempdir", tmp_root):
            rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the run merged
        new_threads = [t.name for t in threading.enumerate() if t not in threads_before]
        self.assertEqual(new_threads, [], "the run left a thread alive that was not alive before it")
        self.assertEqual(os.listdir(tmp_root), [], "the run left a file in its temp root")
        self.assertEqual(tm.sh(self.co, "git", "status", "--porcelain", "--untracked-files=all"), "", "the run left a file in its clone")
        ran = PHASES + ("after-merge-lock", "local-base", "pace", "safe-sweep")
        self.assertEqual(phase_pairs(out), [(p, k) for p in ran for k in ("start", "done")],
                         "with no afterMerge, no branch delete and no judge plan, the phase lines are not those of the steps that ran")


class QueueConfirmPhases(tm.Env):
    """A queue `merge N --confirm` (the base has a merge_queue rule), run through merge.main on the fixture's FakeHost. The FakeHost makes no gh call, so
    each fake the run reaches files the calls the real Host makes for it (the route and how many) through a real Host's count_call: the line route_cost_line
    prints then shows the phase each call ran in. A call counted under none ran outside every timed_phase."""
    LINE = re.compile(r"merge: gh calls \d+ \(owner \d+, App \d+; owner by phase: ([^()]*)\)")

    def run_queue_confirm(self):
        """-> (rc, the run's output, {phase: owner calls}, the cost line's none count)."""
        put = tm.put_base_config
        put(self, tm.json.dumps(dict(tm.CONFIG, kinds=[], merge=dict(tm.CONFIG["merge"], requiredChecks=["checks"]))))
        self.host.queue = tm.QUEUE_RULE
        self.leave_no_pending_record()
        head = self.head()
        counter = merge.Host(repo="o/r", pause=lambda s: None)
        # the real Host's calls of each method: required_names reads the base's rules fresh and keeps the list, queue_rule reads it only when none is
        # kept (Host.rules_read), queue_entries is one GraphQL read, enqueue reads
        # pulls/{n} for the node id and then sends one GraphQL mutation (Host.queue_write)
        routes = {"required_names": [["repos/o/r/rules/branches/main"]], "queue_rule": [["repos/o/r/rules/branches/main"]],
                  "queue_entries": [["graphql"]], "enqueue": [["repos/o/r/pulls/7"], ["graphql"]]}
        rules_kept = []
        for name, calls in routes.items():
            real = getattr(self.host, name)

            def counted(*a, _name=name, _real=real, _calls=calls, **k):
                for route in [] if _name == "queue_rule" and rules_kept else _calls:
                    counter.count_call(["api", *route], 1)
                if _name in ("required_names", "queue_rule"):
                    rules_kept.append(True)
                return _real(*a, **k)
            setattr(self.host, name, counted)
        rc, out = self.run_merge_once("7", "--confirm", "--head", head)
        line = merge.route_cost_line([counter])
        m = self.LINE.match(line) if line else None
        self.assertIsNotNone(m, "the run's cost line is not the owner-by-phase form: %r" % line)
        by = {n: int(k) for n, k in (p.rsplit(" ", 1) for p in m.group(1).split(", "))}
        none = by.pop("none")
        return rc, out, by, none

    def test_the_queue_read_and_the_enqueue_calls_are_filed_under_enqueue_lock(self):
        rc, out, by, none = self.run_queue_confirm()
        self.assertEqual(rc, 0, out)  # scope first: the run enqueued, so every queue step ran
        self.assertEqual(self.host.enqueued and len(self.host.enqueued), 1, out)
        self.assertEqual(by.get("enqueue-lock"), 3,
                         "the queue read (1 GraphQL) and the enqueue (the node id read and 1 GraphQL) are not all counted under enqueue-lock: %r, none %d" % (by, none))

    def test_the_rules_reads_before_the_main_run_check_are_filed_under_main_run(self):
        rc, out, by, none = self.run_queue_confirm()
        self.assertEqual(rc, 0, out)  # scope first: the run reached the enqueue
        self.assertEqual(by.get("main-run"), 1,
                         "the required-names read is not the one rules read counted under main-run: %r, none %d" % (by, none))
        self.assertEqual(none, 1, "the first queue_rule read, before any phase, is the one owner call outside a phase (later calls use the kept list); the count is not 1: %r, none %d" % (by, none))

    def test_a_queue_run_prints_the_same_phase_lines_in_the_same_order(self):
        rc, out, _by, _none = self.run_queue_confirm()
        self.assertEqual(rc, 0, out)  # scope first: the run enqueued
        self.assertEqual(phase_pairs(out), [(p, k) for p in ("main-run", "open-head", "head-checks", "prove", "enqueue-lock") for k in ("start", "done")],
                         "a queue run's phase lines are not main-run, open-head, head-checks, prove, enqueue-lock, each a start then a done, and no others")


if __name__ == "__main__":
    unittest.main()
