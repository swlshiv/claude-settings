#!/usr/bin/env python3
"""Suite for the phase-timing lines of merge.confirm (roadmap step merge-tool-phase-timing).

Run: python3 merge/test_merge_phase_timing.py
merge.timed_phase(name) prints `merge: phase <name>: start`, then `merge: phase <name>: done in <N> s` on a normal exit. When the
block raises, it prints `merge: phase <name>: stopped after <N> s` and re-raises. confirm wraps these phases in this order: lock,
relayed-head (a run with --head), standing-refusal (a standing or other-lane cloud run), lint-check (a run that owes a lane lint), queue-hint (a ready pull request) (these four in main() of merge.py, before confirm), then lock,
main-run, open-head, head-checks, record-claim (a run that pushes a claim), prove, merge-call. No debt-check phase: ruling R2 (owner, 14:07 CST Nov 10) moved the Retire run into CI.
The after-merge steps are phases too, in this order: after-merge-lock (the wait only, not the steps under the lock), local-base,
install (afterMerge), branch-delete, prose-judge, where-else, pace, safe-sweep. A step that does not run prints no line.
The two judges' checks (prose-judge, where-else) run at once, and pace and safe-sweep run while they wait, so the lines of those phases may
interleave: each still prints its own start then done. Every other phase keeps its place.
The most lines a run prints: 38 (a cloud PUT run that claims and merges in one run, 19 phases), 18 for a queue-merged pull request (9), 16 for an enqueue with --head (8).
Cases 1 and 2 drive the helper with a fake clock (merge.time.time), so no case sleeps. Cases 3 and 4 run merge.main through the
scripted host of merge/test_merge.py: the Env fixture and its model guard come from there, a case extends it, and nothing is copied.
Importing test_merge runs none of its cases.
Cost per case: a successful run prints two lines a phase, starts a thread only for a judge's check, leaves none alive, and leaves no file in its temp root or in its clone.
No case calls a model, installs or sweeps: the judges and the pace reader are stubs, afterMerge is `exit 0`, and tm.Env stubs the sweep.
Temp files: each case's folder comes from tm.Env, which takes this run's folder (lint/_test_temp.py) and removes it at exit.
"""
import ast, collections, contextlib, io, os, re, sys, tempfile, threading, unittest, unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402
import test_merge as tm  # noqa: E402  the Env fixture, the scripted host and the fake clock (Clock); importing it runs none of its cases
import sweep  # noqa: E402  janitor/sweep.py, on the path test_merge sets
import agent_end_reap  # noqa: E402  janitor/agent_end_reap.py, on the same path: its _log_lock is the after-merge lock

PHASES = ("queue-hint", "lock", "main-run", "open-head", "head-checks", "prove", "merge-call")  # a local confirm with no --head and nothing to claim, in order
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


CHECKS = ("prose-judge", "where-else")  # the judges' checks: they run at once, so their lines have no fixed place among the others
OVERLAPPING = CHECKS + ("pace", "safe-sweep")  # the phases that may be open at the same time as another


def split_checks(text):
    """-> (the (name, kind) pairs of every phase but CHECKS, in print order; {check: its own kinds, in print order})."""
    pairs = phase_pairs(text)
    return [p for p in pairs if p[0] not in CHECKS], {c: [k for n, k in pairs if n == c] for c in CHECKS}


def in_order(names):
    """-> what split_checks gives for a run whose phases are `names`, each run to its end."""
    return ([(p, k) for p in names if p not in CHECKS for k in ("start", "done")],
            {c: ["start", "done"] if c in names else [] for c in CHECKS})


class Overlap:
    """Events the stand-ins of one run meet on, with no sleep and no clock read. The first wait that runs out is recorded, and every later
    wait returns at once, so a run whose steps do not overlap ends red after one BOUND and never hangs."""
    BOUND = 10  # seconds: a hang guard well above a run whose stand-ins do overlap, which waits for none of it

    def __init__(self):
        self.events = collections.defaultdict(threading.Event)
        self.missed = []

    def set(self, name):
        self.events[name].set()

    def wait(self, who, name):
        if not self.missed and not self.events[name].wait(self.BOUND):
            self.missed.append(f"{who} waited for {name}, which did not come while it ran")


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
        # Two phases open at once on two threads, the first one opened ending first: each has its own time and its own owner calls, and a
        # call made after both have ended is under none.
        clock, meet = tm.Clock(1000.0), Overlap()
        host = merge.Host(repo="o/r", pause=lambda s: None)
        call = lambda n: host.count_call(["api", "repos/o/r/pulls/7"], n)

        def first():
            with phase("prose-judge"):
                meet.set("first open")
                meet.wait("prose-judge", "second open")
                call(1)

        out = io.StringIO()
        with unittest.mock.patch.object(merge.time, "time", clock.now), contextlib.redirect_stdout(out):
            thread = threading.Thread(target=first)
            thread.start()
            meet.wait("the case", "first open")
            clock.t = 1002.0
            with phase("safe-sweep"):
                clock.t = 1005.0
                meet.set("second open")
                thread.join(Overlap.BOUND)
                call(2)
                clock.t = 1012.0
            call(4)
        self.assertEqual(meet.missed, [], "the two phases did not overlap, so the case proves nothing")
        self.assertEqual(sorted(f for f in phase_forms(out.getvalue()) if f[1] == "done"), [("prose-judge", "done", 5), ("safe-sweep", "done", 10)],
                         "overlapping phases did not each print their own time")
        self.assertEqual(host.phase_counts, {"prose-judge": 1, "safe-sweep": 2},
                         "with two phases open, a call was not counted under the phase of the step that made it, or a call after both "
                         "ended was counted under a phase")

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
# The calls of CONFIRM_PATH that need no timed_phase around them, by reason, each with how many unwrapped calls each function makes of it. One more
# call of a listed name, or a new name, fails until it is wrapped or counted here. The names of ANY_COUNT are the exception: they pass at any count.
def at(C=0, M=0, L=0, A=0):
    """-> {function: unwrapped calls}. C is confirm, M confirm_merged, L after_landed, A after_lock."""
    return {f: n for f, n in (("confirm", C), ("confirm_merged", M), ("after_landed", L), ("after_lock", A)) if n}


# Calls that only print, only build the words of a print or a refusal, or only build an exception. None reads a remote, waits or starts
# something a step's time would hide, so a new print line or refusal is no untimed step.
ANY_COUNT = {
    "_m.say": "prints its arguments",
    "_m.say_title_line": "prints the title reminder",
    "finish_after_merge": "builds the words of a remedy line",
    "_m.HEAD_MOVED.format": "builds the words of a refusal",
    "_m.PROOF_WAYS.format": "builds the words of a refusal",
    "_m.MERGED_AS_LINE.format": "builds the words of a print line",
    "_m.MERGE_CLAIM_PUSHED_LINE.format": "builds the words of a print line",
    "_m.MERGED_BY_QUEUE_LINE.format": "builds the words of a print line",
    "_m.Stop": "builds a refusal",
    "_m.Unproven": "builds the exception of an unknown result",
}
NOT_PHASES = {
    "words or decides on values already read; no I/O that takes time": {
        "_m.waits_on_no_check": at(C=1), "_m.needs_head_proof": at(C=1), "_m.is_integration_pr": at(A=1),
        "_m.lift_message": at(C=1), "_m.lock_limit": at(L=1),
        "_m.os.path.join": at(C=2), "_m.os.path.exists": at(C=2), "_m.os.makedirs": at(C=2), "_m.os.getpid": at(C=2),},
    "a stop or a failure path, run only when the merge does not go on": {
        "_m.revert_claim": at(C=2), "_m.shutil.rmtree": at(C=2),},
    "builds a thread object, which does no I/O and starts nothing; its target is scanned by this case itself, call by call": {
        "_m.threading.Thread": at(A=1),},
    "scanned by this case itself, call by call": {
        "confirm_merged": at(C=1), "_m.after_landed": at(C=1, M=1), "_m.after_lock": at(C=1, M=1),},
    "times itself: its wait is the after-merge-lock phase inside it, which ConfirmPhases pins": {
        "after_merge_lock": at(L=1),},
    "the draft step, which never merges and prints the lines of its own ready checks": {
        "_m.draft_step": at(C=2), "draft_refusal": at(C=1),},
}
# Calls that do read or write outside the process and have no phase. Each reason says why the time cannot matter or cannot be told apart; "unmeasured" marks
# a time no run has measured. A call that is in neither table turns the case below red.
UNTIMED = {
    "one request, or one fetch of one branch, bounded by that request: a slow one has no other remedy than the network's": {
        "host.pr": at(C=2), "host.queue_rule": at(C=1), "_m.queue_merged": at(C=1), "_m.relayed_head_holds": at(C=1),
        "_m.require_lock": at(C=1),},  # the one unwrapped held check is the one before the merge call: it is no part of GitHub's merge time
    "the silent-undo scan prints its own lines, and the cited run is read inside it": {
        "_m.undo_check": at(C=1), "host.cited_run": at(C=1),},
    "local git or stamp reads and writes of the clone, no network: short beside a phase": {
        "_m.head_config_refusal": at(C=1), "_m.head_under_claims": at(C=1), "_m.refuse_dropped_lane": at(C=1), "_m.holds_base": at(C=1),
        "_m.section_clash": at(C=1), "_m.base_stamp_config": at(C=1), "_m.own_claim": at(C=1), "_m.head_claim": at(C=1),
        "_m.claim_under_head": at(C=1), "_m.refuse_bad_pr": at(C=1), "_m.drop_worktree": at(C=1, M=1), "_m.prose_judge_plan": at(L=1),
        "_m.where_else_plan": at(L=1), "page_is_hosted": at(L=1),},
    "git by hand: local, except the two fetches of a queue-merged pull request, whose time is unmeasured": {
        "_m.git": at(C=8, M=4),},
    "the fetch of every branch head before an enqueue: one fetch, time unmeasured": {
        "_m.fetch_branch_heads": at(C=1),},
    "runs on each default-branch confirm to learn whether there is a claim, so a phase would print on a run that claims nothing; time unmeasured": {
        "_m.do_claim": at(C=1),},
    "one write of the merge lock": {
        "_m.extend_lock": at(C=1, L=1), "lock.release": at(C=2),},
    "a few requests after the merge landed, each failure printing its own line: time unmeasured": {
        "_m.cancel_replaced_runs": at(M=1), "_m.sync_type_labels": at(L=1), "_m.give_back_pr_lease": at(L=1), "save_judge_flags": at(A=1),
        "_m.close_members_landed": at(A=1),},
}


def untimed_calls(source, functions):
    """-> [(function, call name, line)] for each step call of `functions` in `source` that sits in no `with _m.timed_phase(...)` block. A step
    call is a call of `_m.*`, `host.*`, `lock.*`, a function of the file, a callable parameter, a name the file or the function imports
    (`import x`, `from x import y`), or a local alias of one of those (`read = host.new_read`, then `read()`). A function defined inside one of
    `functions` is read where it is called or passed as a value, so its calls count as timed there.
    Not covered: a builtin (`open`); a method of a local value; a call through a container, an object attribute or a tuple unpacking; a step
    passed as a value that is not such an inner function (`run(host.read)`); what a called helper does, in this file or another; and the
    functions this scan is not given, main() of merge.py among them (its steps have their own cases in ConfirmPhases)."""
    tree = ast.parse(source)
    top = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    found = []

    def imports(nodes):
        return {a.asname or a.name.split(".")[0] for n in nodes if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}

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
        imported = imports(tree.body) | imports(ast.walk(root))
        aliases = {}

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
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                value = node.value
                if isinstance(value, ast.Call) and dotted(value.func) == "getattr":
                    value = ast.Attribute(value.args[0], value.args[1].value)
                real = dotted(value) if isinstance(value, (ast.Name, ast.Attribute)) else None
                if real and (real.split(".")[0] in {"_m", "host", "lock"} | imported or real in top):
                    aliases[node.targets[0].id] = real
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in inner and node.id not in open_inner:
                for child in inner[node.id].body:  # an inner function, called or passed as a value
                    visit(child, timed, open_inner | {node.id})
            if isinstance(node, ast.Call):
                name, func = dotted(node.func), node.func
                if isinstance(func, ast.Call) and dotted(func.func) == "getattr":  # getattr(host, "x", ...)(): a call of host.x
                    name = f"{dotted(func.args[0])}.{func.args[1].value}"
                name = aliases.get(name, name)
                head = name.split(".")[0] if name else None
                if name and name not in inner and name != "_m.timed_phase" and not timed and (head in ("_m", "host", "lock") or name in top or name in args or head in imported):
                    found.append((function, name, node.lineno))
            for child in ast.iter_child_nodes(node):
                visit(child, timed, open_inner)

        for statement in root.body:
            visit(statement, False, frozenset())
    return found


def count_differences(found):
    """-> one line per (function, call name) whose unwrapped calls in `found`, rows of (file, function, name, line), differ from the listed count.
    A name of ANY_COUNT gives no line."""
    listed = collections.Counter()
    for group in (NOT_PHASES, UNTIMED):
        for calls in group.values():
            for name, per_function in calls.items():
                listed.update({(function, name): count for function, count in per_function.items()})
    counted = collections.Counter((function, name) for _f, function, name, _l in found if name not in ANY_COUNT)
    where = lambda key: [f"{file}:{line}" for file, function, name, line in found if (function, name) == key]
    return [f"{f} {n}: {counted[f, n]} unwrapped, {listed[f, n]} listed, at {where((f, n))}"
            for f, n in sorted(set(counted) | set(listed)) if counted[f, n] != listed[f, n]]


class StepsArePhases(unittest.TestCase):
    """Each step of `merge N --confirm` runs inside a timed_phase, or is listed with its reason (owner, 16:05 CST Dec 24 2026: a shared helper
    that a later step did not use is a gap). It reads the code with ast and runs none of it."""

    def test_each_confirm_step_is_in_a_timed_phase_or_listed(self):
        found = []
        for file, functions in CONFIRM_PATH.items():
            with open(os.path.join(HERE, file), encoding="utf-8") as f:
                found += [(file, function, name, line) for function, name, line in untimed_calls(f.read(), functions)]
        self.assertIn("host.pr", {name for _f, _fn, name, _l in found}, "the scan did not find the confirm path's first read, so it reads nothing")
        self.assertEqual(count_differences(found), [],
                         "the unwrapped steps differ from the listed counts: wrap the new one, or change its count in NOT_PHASES or UNTIMED with its reason")
        added = lambda name: count_differences(found + [("merge_after_land.py", "after_lock", name, 0)])
        self.assertEqual(added("_m.say"), [], "one more print line in after_lock turns the scan red")
        self.assertEqual(len(added("_m.git")), 1, "one more unwrapped git call in after_lock does not turn the scan red")

    def test_the_scan_reports_a_new_unwrapped_step_and_no_wrapped_or_quoted_one(self):
        source = (
            "import sweep\n"
            "from x import y\n"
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
            "    getattr(host, 'new_read', None)()\n"
            "    sweep.slow()\n"
            "    y()\n"
            "    read = host.aliased\n"
            "    read()\n"
            "    def callback():\n"
            "        _m.in_a_callback()\n"
            "    sorted([], key=callback)\n")
        self.assertEqual([(name, line) for _f, name, line in untimed_calls(source, ("after_lock",))],
                         [("_m.new_step", 13), ("host.new_read", 14), ("sweep.slow", 15), ("y", 16), ("host.aliased", 18), ("_m.in_a_callback", 20)])


class ConfirmPhases(tm.CloudSession):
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
        # The stand-ins prove the overlap: each check returns only after the other has started and the sweep has run, and where-else ends
        # first, so the report's order is not the order the checks ended in. Each step counts its owner calls as the real Host would.
        self.set_steps()
        meet, posted = Overlap(), []
        counter = merge.Host(repo="o/r", pause=lambda s: None)
        call = lambda n: counter.count_call(["api", "repos/o/r/pulls/7"], n)
        real_sweep = merge.run_safe_sweep

        def prose(plan, n):
            meet.set("prose start")
            meet.wait("the prose judge", "where start")
            meet.wait("the prose judge", "sweep")
            meet.wait("the prose judge", "where end")
            call(1)
            return ["stub prose 1", "stub prose 2"]

        def where(plan, n):
            meet.set("where start")
            meet.wait("the where-else check", "prose start")
            meet.wait("the where-else check", "sweep")
            call(2)
            meet.set("where end")
            return ["stub where 1"]

        def swept(root):
            meet.wait("the safe sweep", "prose start")
            meet.wait("the safe sweep", "where start")
            call(3)
            real_sweep(root)
            merge.say("stub sweep line")
            meet.set("sweep")

        def post(n, body):
            call(4)
            posted.append(body)

        with unittest.mock.patch.object(merge, "prose_judge_run", prose), unittest.mock.patch.object(merge, "where_else_run", where), \
                unittest.mock.patch.object(merge, "run_safe_sweep", swept), unittest.mock.patch.object(self.host, "post_comment", post):
            rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(meet.missed, [], "the two checks did not run at once with the pace lines and the safe sweep: " + out)
        self.assertEqual(rc, 0, out)  # scope first: the run merged, so every phase ran
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(len(self.sweep_runs), 1, out)
        self.assertEqual(split_checks(out), in_order(PHASES + AFTER_PHASES),
                         "the phase lines of a successful run are not each phase's start then done, in confirm's order, and no others")
        report = ["stub prose 1", "stub prose 2", "stub where 1"]
        self.assertEqual(out.count("\n".join(report) + "\n"), 1, "the report is not printed once, whole, prose judge then where-else: " + out)
        self.assertEqual(posted, ["\n".join([merge.JUDGE_FLAGS_MARKER, *report])], "the saved judge flags are not the printed report")
        self.assertEqual(counter.phase_counts, {"prose-judge": 1, "where-else": 2, "safe-sweep": 3},
                         "a step's owner calls are not counted under its own phase, or the report's post is counted under one")

    def stopped_in(self, name, target, attribute, fault, merged=True, argv=(), **steps):
        """Run a confirm in which `target.attribute` is `fault`, which raises Stopped inside the step `name`. `merged`: the step comes after the merge."""
        self.set_steps(**steps)
        out = io.StringIO()
        threads_before = set(threading.enumerate())
        with unittest.mock.patch.object(target, attribute, fault), self.assertRaises(Stopped):
            self.run_merge_once("7", "--confirm", *argv, stdout=out)
        self.assertEqual([t.name for t in threading.enumerate() if t not in threads_before], [], "the stopped run left a thread alive")
        self.assertEqual(bool(getattr(self.host, "merged", False)), merged, out.getvalue())  # scope first: the fault came on the expected side of the merge
        pairs = phase_pairs(out.getvalue())
        if name not in OVERLAPPING:
            self.assertEqual(pairs[-2:], [(name, "start"), (name, "stopped")],
                             f"a fault inside the {name} step did not leave that phase's start and stopped lines as the last two")
        self.assertEqual([k for n, k in pairs if n == name], ["start", "stopped"],
                         f"a fault inside the {name} step did not leave that phase with one start line and one stopped line")
        if name in CHECKS:
            self.assertEqual([body for _n, body in self.host.posted if merge.JUDGE_FLAGS_MARKER in body], [],
                             "an interrupted check still saved a judge report")

    def test_a_run_that_claims_and_merges_prints_the_most_lines_a_run_can_print(self):
        self.set_steps(claim=True)
        with self.standing_cloud(), unittest.mock.patch.object(merge, "standing_refusal", return_value=""), \
                unittest.mock.patch.object(merge, "Host", type(self.host)), unittest.mock.patch.object(merge, "lint_check", return_value=None):
            rc, out = self.run_merge_once("7", "--confirm", "--head", self.head())
        self.assertEqual(rc, 0, out)  # scope first: one run claimed and merged
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertRegex(out, r"merge: Record-claim: .* pushed to feat")
        ran = ("relayed-head", "standing-refusal", "lint-check", "queue-hint", "lock", "main-run", "open-head", "head-checks", "record-claim",
               "prove", "merge-call") + AFTER_PHASES
        self.assertEqual(split_checks(out), in_order(ran),
                         "a one-run claim and merge does not print each step's start then done, record-claim between head-checks and prove")
        self.assertEqual(len(phase_pairs(out)), 38, out)

    @contextlib.contextmanager
    def standing_cloud(self):
        """A cloud session that holds the coordinator's hat lease on the fixture's origin, so it reads the standing role and main() runs
        standing_refusal."""
        self.take_lease("coordinator")
        with self.cloud():
            self.assertEqual(merge.read_merge_role(self.co), merge.STANDING_ROLE, "the fixture's session does not read the standing role")
            yield

    def test_a_fault_in_the_relayed_head_read_prints_its_stopped_line(self):
        self.stopped_in("relayed-head", merge, "relayed_head_holds", unittest.mock.Mock(side_effect=Stopped()), merged=False,
                        argv=("--head", "0" * 40))

    def test_a_fault_in_the_standing_refusal_prints_its_stopped_line(self):
        with self.standing_cloud(), unittest.mock.patch.object(merge, "relayed_head_holds", return_value=True):  # a cloud confirm names a head
            self.stopped_in("standing-refusal", merge, "standing_refusal", unittest.mock.Mock(side_effect=Stopped()), merged=False,
                            argv=("--head", "0" * 40))

    def test_a_fault_in_the_lint_check_prints_its_stopped_line(self):
        with unittest.mock.patch.object(merge, "Host", type(self.host)):  # main() owes the lint to a Host alone
            self.stopped_in("lint-check", merge, "lint_check", unittest.mock.Mock(side_effect=Stopped()), merged=False, claim=True)

    def test_a_fault_in_the_queue_hint_prints_its_stopped_line(self):
        self.stopped_in("queue-hint", merge, "queue_hint", unittest.mock.Mock(side_effect=Stopped()), merged=False)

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
        self.assertEqual(split_checks(out), in_order(ran),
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
        self.assertEqual(phase_pairs(out), [("queue-hint", "start"), ("queue-hint", "done"), ("lock", "start"), ("lock", "done"), ("main-run", "start"), ("main-run", "done"),
                                            ("open-head", "start"), ("open-head", "done"), ("head-checks", "start"), ("head-checks", "stopped")],
                         "a refused head's phase lines do not end at head-checks stopped, with no prove or merge-call line")

    def test_a_step_that_does_not_run_prints_no_line_and_the_run_costs_no_thread_or_file(self):
        self.set_steps(install=False, delete=False, judges=False)
        tmp_root = os.path.join(self.t, "run-tmp")  # the run's own temp root: the worktree tree is made under it, and removed by the run
        os.makedirs(tmp_root)
        threads_before = set(threading.enumerate())  # a set, not a count: a daemon thread of an earlier case may end during the run
        starts, ran_after_lock = [], []
        real_start, real_after_lock = threading.Thread.start, merge.after_lock

        def after_lock(*args, **kwargs):
            def counting_start(thread):
                starts.append(thread.name)
                return real_start(thread)
            ran_after_lock.append(True)
            with unittest.mock.patch.object(threading.Thread, "start", counting_start):
                return real_after_lock(*args, **kwargs)
        with unittest.mock.patch.object(tempfile, "tempdir", tmp_root), unittest.mock.patch.object(merge, "after_lock", after_lock):
            rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the run merged
        self.assertEqual(ran_after_lock, [True], "scope first: after_lock did not run through merge.after_lock, so no thread start was counted")
        self.assertEqual(starts, [], "with no judge plan and no where-else plan, after_lock started a thread")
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
        self.assertEqual((by.get("queue-hint"), none), (1, 0),
                         "the first queue_rule read, in the queue hint, is not the one call counted under queue-hint, with none outside a phase: %r, none %d" % (by, none))

    def test_a_queue_run_prints_the_same_phase_lines_in_the_same_order(self):
        rc, out, _by, _none = self.run_queue_confirm()
        self.assertEqual(rc, 0, out)  # scope first: the run enqueued
        self.assertEqual(phase_pairs(out), [(p, k) for p in ("relayed-head", "queue-hint", "main-run", "open-head", "head-checks", "prove", "enqueue-lock") for k in ("start", "done")],
                         "a queue run's phase lines are not relayed-head, queue-hint, main-run, open-head, head-checks, prove, enqueue-lock, each a start then a done, and no others")


if __name__ == "__main__":
    unittest.main()
