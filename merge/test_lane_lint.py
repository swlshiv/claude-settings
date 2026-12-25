#!/usr/bin/env python3
"""Suite for `merge --lane-lint`: the lint a lane passes before it joins a batch (lanes-run-no-full-ci-job).

Run: python3 merge/test_lane_lint.py
The lint is bin/ci-job's `checks --lint`, reached through merge.CI_JOB. Each case points CI_JOB at a stub that
prints scripted step lines and exits with a scripted code, so no real lint runs. The stub logs each call, so a
case reads what the tool ran, in which tree, at which head. The repo builder, the fakes and the cloud-session
fixture come from merge/test_merge.py: a case extends that fixture, it does not copy it. The draft step's ready check
(merge/test_merge_lane_ready_checks.py) runs the same stub, through CiJobStub.
The SIGTERM case runs merge in a subprocess through RUNNER_SCRIPT, which names the same stub; it is the one case that does not patch CI_JOB.
Temp files: this run's folder (lint/_test_temp.py), removed at exit.
"""
import ast, atexit, contextlib, importlib.util, io, json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, threading, time, types, unittest, unittest.mock, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))  # append: no lint module shadows one this suite imports
sys.path.append(os.path.join(os.path.dirname(HERE), "hooks"))  # append: the pin note's names (hooks/pin_note.py)
sys.path.append(os.path.join(os.path.dirname(HERE), "testing"))  # append: no testing module shadows one this suite imports
import _test_temp  # noqa: E402  test-temp-standard: this run's folder (lint/_test_temp.py)
sys.path.append(os.path.join(HERE, "..", "testing"))  # noqa: E402  testing/batch_history.py: the batch-verdict fakes, one home
from batch_history import expected_reason, folding_history, load_at, served_history  # noqa: E402
import test_merge as tm  # noqa: E402  the git half's fixture and fakes; importing it runs none of its cases
import merge  # noqa: E402
from hook_catalog import PAGE as CATALOG_PAGE, CONCEPTS_DIR, CONCEPT_BEGIN, CONCEPT_END, is_concept_page, is_generated_page  # noqa: E402  the generated index page the wide clash read drops, the concept block's markers, and their one list (lint/hook_catalog.py)
sys.path.append(os.path.join(HERE, "..", "janitor"))  # noqa: E402  janitor/sweep.py: the sweep a lane lint runs under a full floor
import sweep  # noqa: E402
REAL_SWEEP_REPO = sweep.sweep_repo  # read before any case patches it: the real-sweep case puts it back
REAL_REFUSE_FULL_DISK = merge.refuse_full_disk  # read before setUpModule stands the floor in: the cases that test the floor put it back
import guard  # noqa: E402  the full-disk floor's constants: hooks/guard_load_brake.py LOAD_FULL_DISK_SHARE and LOAD_FULL_DISK_GB, re-exported by guard
import guard_load_brake  # noqa: E402  the load brake's memory reader: hooks/guard_load_brake.py _read_memory
import shallow_clone  # noqa: E402  the one shallow-clone fixture (testing/shallow_clone.py)
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py): the lane lint reads the drives first
from pin_note import MARKER as PIN_NOTE_MARKER  # noqa: E402  the one home of the pin note's marker (hooks/pin_note.py)
from workflow_steps import job_block, run_body, step_blocks, step_key  # noqa: E402  the one home of the step parser
import mutate_shared  # noqa: E402  the one home of a mutation test run's report (hooks/mutate_shared.py format_report)

RUN_FOLDER = _test_temp.run_folder()
atexit.register(shutil.rmtree, RUN_FOLDER, True)


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in

PASSING = [("PASS", "record slugs"), ("PASS", "ste lint")]
FAILING = [("PASS", "record slugs"), ("FAIL", "comment narration")]
DISK_TEXT = "DISK home: 3.0 GB free of 100 GB, under the stop floor: sweep with python3 ~/.claude/janitor/sweep.py --root <repo> --attended --fast"  # the line bin/verdict prints for its disk stop (exit 28): a stop, not a tool missing
UNKNOWN = [("PASS", "record slugs"), ("unknown", "shellcheck")]
HANG_TEXT = "HANG hang-probe rc=124 no output or CPU for 600s, stopped (601.2s) log=verdict.log"  # the line bin/verdict prints for its hang stop; the numbers are a stub's
# The drift line bin/ste-changed prints under the pin note's variable: PIN_NOTE_MARKER, then this text.
PIN_NOTE_DRIFT = ("CI pins ste-lint at abc1234 (2026-10-01, .github/workflows/checks.yml:5), older than this copy's lint. "
                  "A line can pass here and fail CI. Pin the action at @stable, in a lane of its own.")

STUB = '''import json, os, subprocess, sys, time
LOG, STEPS, RC, STEP_LOG, SLEEP, PARENT = __LOG__, __STEPS__, __RC__, __STEP_LOG__, __SLEEP__, os.getppid()
DETAILS = __DETAILS__  # step name -> the text after its verdict word; a step not named here reads `stub step`
WATCH = __WATCH__  # paths, relative to the cwd (the lint tree), whose text this run logs; a path the tree lacks logs null
FILE_FAILS = __FILE_FAILS__  # step name -> a path: the step FAILs when the path exists in the tree the run reads (its cwd)
CRASH = __CRASH__  # path -> exit code: a run whose tree holds the path ends with that code before any verdict line (a copy that cannot run)
SUITES = __SUITES__  # names bin/ci-job holds as suites: a run with --cheap-first --hold-suites prints a held line for each one it names
HELD_TEXT = "held until the cheaper ready checks of every job have passed"  # bin/ci-job's SUITE_HELD
NAMED = [sys.argv[i + 1] for i, arg in enumerate(sys.argv) if arg == "--step"]
HOLDING = "--cheap-first" in sys.argv and "--hold-suites" in sys.argv
def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()
def watched(path):
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()
detached = subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], capture_output=True).returncode != 0
files = {p: watched(p) for p in WATCH}
with open(LOG, "a", encoding="utf-8") as f:
    print(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(), "head": git("rev-parse", "HEAD"), "detached": detached, "files": files,
                      "status": git("status", "--porcelain"), "first_parent": git("rev-parse", "--verify", "-q", "HEAD^1"),
                      "head_sha_env": os.environ.get("CI_JOB_HEAD_SHA"), "pr_body_env": os.environ.get("PR_BODY"),
                      "script": os.path.realpath(sys.argv[0])}), file=f)
JOB = sys.argv[1] if len(sys.argv) > 1 else ""  # a run names its job first, as ci-job does
if isinstance(STEPS, dict):  # a dict names each job's steps: a run of job J prints STEPS[J], and a job the dict does not name prints none
    STEPS = STEPS.get(JOB, [])
if isinstance(RC, dict):  # and each job's exit code, 0 for a job the dict does not name
    RC = RC.get(JOB, 0)
if "--plan" in sys.argv:
    for state, name in STEPS:
        print("would run " + name)
    sys.exit(0)
FIRED = [name for name, path in FILE_FAILS.items() if os.path.exists(path)]  # a path the run's tree holds: its step FAILs
STEPS = [("FAIL" if name in FIRED else state, name) for state, name in STEPS]
RC = 1 if FIRED else RC
CRASHED = [path for path in CRASH if os.path.exists(path)]
if CRASHED:
    print("crash: a tree holds " + CRASHED[0], file=sys.stderr)
    sys.exit(CRASH[CRASHED[0]])
end = time.time() + SLEEP  # a lint that runs long: it ends after SLEEP s, or at once when the run that started it is gone
while time.time() < end and os.getppid() == PARENT:
    time.sleep(0.05)
lines = [("%-15s %s: %s" % ("held", name, HELD_TEXT)) if HOLDING and name in SUITES and name in NAMED
         else ("%-15s %s: %s" % (state, name, DETAILS.get(name, "stub step"))) for state, name in STEPS]
print("\\n".join(lines))
if RC == 1:
    with open(STEP_LOG, "w", encoding="utf-8") as f:
        f.write("\\n".join(lines) + "\\n")
    print("log=" + STEP_LOG)  # the last line: the refusal reads it as the failing run's log
sys.exit(RC)
'''

# merge.py fixes CI_JOB at import, so a subprocess run names the stub here, before main runs. Same argv and exit code as merge.py's __main__.
RUNNER_SCRIPT = '''import sys
sys.path.insert(0, __HERE__)
sys.path.insert(0, __TESTING__)
import cpu_wait
cpu_wait.start_quiet()  # the lint's CPU wait returns at once in this child too: a patch in the test process does not reach it
import disk_floor
disk_floor.start_clear()  # the child's floor reads clear too, for the same reason
import merge
merge.CI_JOB = __STUB__
sys.exit(merge.main(sys.argv[1:]))
'''

# Added to STUB before its verdict lines: one `start:` line per step on stderr, then a wait for the GO file. The wait is
# a bound only (20 s): the case creates GO once it has read the first announcement from merge's stderr, so the lint
# cannot end before the announcement is read.
PROGRESS = '''GO = __GO__
for _state, _name in STEPS:
    print("start: " + _name, file=sys.stderr, flush=True)
end = time.time() + 20
while not os.path.exists(GO) and time.time() < end:
    time.sleep(0.05)
'''

def pass_lines(text):
    return [line for line in text.splitlines() if line.startswith("PASS:")]


def merge_parents(repo, sha):
    """-> the parent shas of commit `sha`, read in `repo`. A lint tree shares its repo's object store, so `repo` is the clone the lint ran in."""
    return tm.sh(repo, "git", "rev-list", "--parents", "-n", "1", sha).split()[1:]



RUN_STATE = {"pass": ("completed", "success"), "fail": ("completed", "failure"), "pending": ("in_progress", ""), "skipping": ("completed", "skipped")}  # the run each bucket's row stands for: a copy of test_merge's RUN_OF, which sits in the fake gh shim's text and cannot be imported


class NoLock:
    """The run named by `mode` takes no merge lock: a lock call fails the case, and its message names the mode."""
    def __init__(self, mode="merge --lane-lint"):
        self.mode = mode

    def acquire(self, *args, **kwargs):
        raise AssertionError("%s took the merge lock" % self.mode)

    def release(self, *args, **kwargs):
        raise AssertionError("%s released a merge lock" % self.mode)

    def unlock(self, *args, **kwargs):
        raise AssertionError("%s unlocked a merge lock" % self.mode)




class CiJobStub:
    """The stub ci-job of this suite, for a class with self.t. Its setUp calls init_stub(). use_ci_job points merge.CI_JOB at
    a stub that prints `steps` and exits `rc`; lint_calls reads back every run the stub logged, never a plan."""

    def init_stub(self):
        self.log = os.path.join(self.t, "ci-calls.jsonl")
        self.stub = os.path.join(self.t, "ci-job-stub.py")
        self.step_log = os.path.join(self.t, "ci-job-step.log")

    def stub_text(self, steps, rc, sleep=0, details=None, file_fails=None, watch=(), crash_where=None, suites=()):
        """The stub ci-job's source, filled from STUB for the arguments write_stub takes. The one fill of STUB: write_stub and progress_run use it."""
        text = STUB.replace("__STEP_LOG__", repr(self.step_log)).replace("__LOG__", repr(self.log))
        return (text.replace("__STEPS__", repr(steps)).replace("__RC__", repr(rc)).replace("__SLEEP__", repr(sleep))
                .replace("__DETAILS__", repr(details or {})).replace("__FILE_FAILS__", repr(file_fails or {})).replace("__WATCH__", repr(list(watch)))
                .replace("__CRASH__", repr(crash_where or {})).replace("__SUITES__", repr(list(suites))))

    def write_stub(self, steps, rc, sleep=0, details=None, file_fails=None, watch=(), crash_where=None, suites=()):
        """Write the stub ci-job: it prints `steps` ((state, step name) pairs), exits with `rc`, and runs `sleep` s first when it is set.
        `details` maps a step name to the text its line prints after the verdict word (default `stub step`). `file_fails` maps a step
        name to a path: that step FAILs (and the run exits 1) when the path exists in the stub's cwd, the tree the run reads. `watch` names paths,
        relative to the lint tree the stub runs in; each call's log line carries their text under "files", null for a path the tree lacks.
        `crash_where` maps a path to an exit code: a run whose tree holds the path ends with that code and prints no verdict line.
        `suites` names the steps ci-job holds as suites: a run with --cheap-first --hold-suites prints a held line for each named one of them.
        `steps` and `rc` may each be a dict keyed by job id (the run's first argument): a run of job J prints steps[J] and exits rc[J],
        and a job the dict does not name prints no step and exits 0."""
        tm.put(self.stub, self.stub_text(steps, rc, sleep, details, file_fails, watch, crash_where, suites))
        return self.stub

    def use_ci_job(self, steps, rc, details=None, file_fails=None, watch=(), crash_where=None, suites=()):
        """merge.CI_JOB becomes a stub that prints `steps` ((state, step name) pairs) and exits with `rc`. Either may be a dict keyed by job (see write_stub). `watch`, `crash_where` and `suites`: see write_stub."""
        self.write_stub(steps, rc, details=details, file_fails=file_fails, watch=watch, crash_where=crash_where, suites=suites)
        patch = unittest.mock.patch.object(merge, "CI_JOB", self.stub)
        patch.start()
        self.addCleanup(patch.stop)

    def lint_calls(self):
        """The stub's calls that ran the lint, not the plan."""
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as f:
            calls = [json.loads(line) for line in f if line.strip()]
        return [c for c in calls if "--plan" not in c["argv"]]


WAIT_LINE ="GitHub to show the pushed head"  # the progress text of the wait for a pushed head (merge.py PUSHED_HEAD_WAIT, printed by wait_pushed_head)
SLOW_POLLS = 12  # reads that still show the stale head, one a minute: GitHub shows the pushed one after more than 10 minutes
PROMPT_POLLS = 3  # pauses a wait may take once the event that ends it has happened
RUNAWAY_PAUSES = 500  # pauses after which a wait that never ends is stopped, so a broken wait cannot hang the run
LAG_POLLS = 3  # reads that still show the stale head before GitHub shows the pushed one


class LagHost(tm.FakeHost):
    """A FakeHost whose pull request head lags a push: pr() reports `stale` for the first `lag` reads, then the head on origin.
    now() and pause() are tm.Clock's, so a wait moves a fake clock and costs no real time. lag=0 never reports the stale head."""

    def __init__(self, root, other, stale, lag, clock):
        super().__init__(root, other)
        self.stale, self.lag, self.clock, self.minute = stale, lag, clock, 60  # minute: Host's default poll interval, for a wait that reads it
        self.on_first_pause = None  # an event that happens during the wait: it runs once, inside the first pause

    def now(self):
        return self.clock.now()

    def pause(self, seconds):
        if len(self.clock.pauses) >= RUNAWAY_PAUSES:
            raise AssertionError("the wait paused %d times and never ended" % RUNAWAY_PAUSES)
        self.clock.pause(seconds)
        event, self.on_first_pause = self.on_first_pause, None
        if event:
            event()

    def pr(self, n):
        info = super().pr(n)  # appends this read to pr_calls
        if len(self.pr_calls) <= self.lag:
            info["head"] = self.stale
        return info


class IntermediateHeadHost(LagHost):
    """A LagHost whose pull request shows `middle` on the read after its stale reads, before the pushed head: a third head GitHub shows mid-wait."""

    def __init__(self, root, other, stale, lag, middle, clock):
        super().__init__(root, other, stale, lag, clock)
        self.middle = middle

    def pr(self, n):
        info = super().pr(n)  # appends this read to pr_calls, and reports the stale or the pushed head
        if len(self.pr_calls) == self.lag + 1:
            info["head"] = self.middle
        return info


MUTATE_JOB = "checks-mutate-guard"  # checks.yml's job: the lane lint reads its cap and its command from the head's checks.yml
MUTATE_STEP = "Guard mutation test"  # the step of that job whose run: line is the mutate command
MUTATE_SHARD_STEP = "Guard mutation test, shard 1/8"  # the name of that step in checks.yml: the first of eight shard jobs, which the split made of the one job
WORKFLOW_REL = ".github/workflows/checks.yml"
MUTATE_LOG = "mutate-calls.jsonl"  # one line per start of a mutate stub, in this case's folder
MUTATE_STUB ='''import json, os, subprocess, sys, time
LOG, OUT, ERR, RC, SHARDS, SLEEPS = __LOG__, __OUT__, __ERR__, __RC__, __SHARDS__, __SLEEPS__
def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()
shard = os.environ.get("MUTATE_SHARD")
with open(LOG, "a", encoding="utf-8") as f:
    print(json.dumps({"argv": sys.argv, "cwd": os.getcwd(), "head": git("rev-parse", "HEAD"), "shard": shard,
                      "detached": subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], capture_output=True).returncode != 0}), file=f)
time.sleep(SLEEPS.get(shard, 0))  # a shard that runs long: its run lasts this many seconds
OUT, ERR, RC = SHARDS.get(shard, (OUT, ERR, RC))
sys.stdout.write(OUT)
sys.stderr.write(ERR)
sys.exit(RC)
'''


def mutate_script(log, out="", err="", rc=0, shards=None, sleeps=None):
    """The file a lane commits as the mutate command's script: it logs its start to `log` with its MUTATE_SHARD, prints `out` and `err`, and exits
    `rc`. `shards` maps a MUTATE_SHARD value such as "2/3" to the (out, err, rc) of that shard's run; the other runs print `out`, `err` and `rc`.
    `sleeps` maps a MUTATE_SHARD value to the seconds that shard's run takes before it prints; the other runs take none."""
    return (MUTATE_STUB.replace("__LOG__", repr(log)).replace("__OUT__", repr(out)).replace("__ERR__", repr(err))
            .replace("__RC__", repr(rc)).replace("__SHARDS__", repr(shards or {})).replace("__SLEEPS__", repr(sleeps or {})))


def mutate_report(made, killed, crashed, survived, timeout=0):
    """The per-file table a mutation test run prints, from hooks/mutate_shared.py's format_report (the one home of that format). Its crashed
    column counts the mutants a run could not read; a timed-out mutant has its own timeout column."""
    row = {"file": "hooks/guard.py", "status": "OK", "reason": "", "made": made, "killed": killed, "crashed": crashed,
           "timeout": timeout, "survived": survived, "rate": killed / made, "silent": [], "unusable": {}, "unloaded": []}
    return mutate_shared.format_report([row]) + "\n"


def real_tally(killed, survived=0, wrong=0, unknown=0):
    """The output a mutation test run prints, from mutate_shared.run_mutants itself (the one home of the tally's format): one stub mutant per
    verdict, so the tally line and the verdict lines are the job's own. `unknown` mutants read UNKNOWN, as a mutant that could not be read does."""
    entries = (["kill-%d" % i for i in range(killed)] + ["survive-%d" % i for i in range(survived)]
               + ["wrong-%d" % i for i in range(wrong)] + ["unknown-%d" % i for i in range(unknown)])

    def run_one(entry):
        if entry.startswith("unknown-"):
            return (entry, 0, [], "", None, [], "stub: the mutant could not be read")
        if entry.startswith("survive-"):
            return (entry, 0, [], "", None)
        if entry.startswith("wrong-"):
            return (entry, 1, ["FAIL: another case"], "the named case", None)
        return (entry, 1, ["FAIL: the named case"], "the named case", None)

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mutate_shared.run_mutants(entries, run_one)
    return out.getvalue()


def tally_of(output):
    """The one line of a mutation test run's output that carries its tally, as the job prints it."""
    lines = [ln for ln in output.splitlines() if " mutations killed (" in ln]
    if len(lines) != 1:
        raise AssertionError("the mutation test output carries %d tally lines, want one: %r" % (len(lines), output[:200]))
    return lines[0]


def mutation_test_run(args):
    """True when a sh call starts a mutate script: a program run on a `mutate_*` .py or .mjs file. A git call never is."""
    names = [os.path.basename(str(a)) for a in args]
    return names[0] != "git" and any(n.startswith("mutate_") and n.endswith((".py", ".mjs")) for n in names)


def real_mutate_job():
    """-> (body, script) of checks-mutate-guard in checks.yml, read at test time: the job's text after its `  name:` line, and the script
    of its MUTATE_STEP run: line (the second word of that command). No value here is copied from checks.yml.
    Why: the cases of this group use the one-job head the lint read before the split. Its step carries the old name, so the job's
    text here is checks.yml's shard 1/8 job with that step renamed. The sharded head has its own cases (test_mutation_test_shard_*)."""
    with open(CHECKS_YML, encoding="utf-8") as f:
        body = job_block(f.read(), MUTATE_JOB)
    if body is None:
        raise AssertionError("checks.yml has no job %s" % MUTATE_JOB)
    body, renamed = re.subn(rf"^(      - name: ){re.escape(MUTATE_SHARD_STEP)}$", rf"\g<1>{MUTATE_STEP}", body, flags=re.M)
    if renamed != 1:
        raise AssertionError("job %s of checks.yml has no step %r" % (MUTATE_JOB, MUTATE_SHARD_STEP))
    step = next((st for st in step_blocks(body) if step_key(st, "name") == MUTATE_STEP), None)
    if step is None:
        raise AssertionError("job %s of checks.yml has no step %r" % (MUTATE_JOB, MUTATE_STEP))
    return body, shlex.split(run_body(step).strip())[1]


def with_cap(body, minutes):
    """The job body with its timeout-minutes set to `minutes`, written after runs-on. For a case that sets its own cap, so it reads none from checks.yml."""
    stripped = re.sub(r"^    timeout-minutes:[^\n]*\n", "", body, flags=re.M)
    return re.sub(r"^(    runs-on:[^\n]*\n)", lambda m: m.group(1) + "    timeout-minutes: %d\n" % minutes, stripped, count=1, flags=re.M)


def with_edit(body, pattern, replacement):
    """The job body with `pattern` replaced. The pattern must match exactly once, so an edit that finds nothing fails here."""
    edited, count = re.subn(pattern, replacement, body, flags=re.M)
    if count != 1:
        raise AssertionError("the job body matches %r %d times, want once" % (pattern, count))
    return edited


def workflow_of(body):
    """A checks.yml of one job, MUTATE_JOB, with `body`."""
    return "name: checks\non: pull_request\njobs:\n  %s:%s" % (MUTATE_JOB, body)


SHARD_JOBS = ("checks-mutate-guard", "checks-mutate-guard-b", "checks-mutate-guard-c", "checks-mutate-guard-d", "checks-mutate-guard-e", "checks-mutate-guard-f", "checks-mutate-guard-g", "checks-mutate-guard-h")  # copy-of: lint/test_windows_split.py MUTATE_JOBS (merge/ tests do not import lint/): the shard jobs, in shard order: shard i/8 is job i


def shard_jobs():
    """-> {job id: body} of the eight shard jobs, read at test time from checks.yml as checked out: each body is the job's text after its
    `  name:` line, with its own step and run: line and timeout-minutes. No value here is copied from checks.yml."""
    with open(CHECKS_YML, encoding="utf-8") as f:
        text = f.read()
    jobs = {job: job_block(text, job) for job in SHARD_JOBS}
    absent = [job for job, body in jobs.items() if body is None]
    if absent:
        raise AssertionError("checks.yml has no job %s" % ", ".join(absent))
    return jobs


def sharded_workflow(jobs):
    """A checks.yml of the shard jobs in `jobs` ({job id: body}), in shard order. A job the dict lacks is absent from the file."""
    return "name: checks\non: pull_request\njobs:\n" + "".join("  %s:%s" % (job, jobs[job]) for job in SHARD_JOBS if job in jobs)


def wall_time_shown(text, seconds):
    """True when `text` shows `seconds` of wall time in one of the forms a lint line may use: seconds, m:ss, `m min s s`, or minutes to one or two decimals."""
    m, s = divmod(int(seconds), 60)
    forms = (rf"\b{int(seconds)}\s*s(?:ec(?:onds?)?)?\b", rf"\b{m}:{s:02d}\b", rf"\b{m}\s*min(?:utes?)?\s*{s}\s*s\b",
             rf"\b{seconds / 60:.1f}\s*min", rf"\b{seconds / 60:.2f}\s*min")
    return any(re.search(form, text) for form in forms)


def counts_missing(text, counts):
    """None when each label of `counts` ({label: number}) sits beside its number on a line of `text`, as `killed 24`, `24 killed` or
    `killed: 24`, else the first (label, number) that does not. A number on the same line but beside another label does not count."""
    lines = text.splitlines()
    for label, number in counts.items():
        beside = (rf"\b{label}\b[^\d\n]{{0,3}}\b{number}\b", rf"\b{number}\b[^\d\n]{{0,3}}\b{label}\b")
        if not any(re.search(form, ln, re.I) for ln in lines for form in beside):
            return label, number
    return None


HEARTBEAT_THREAD = "mutate-heartbeat"  # the name merge.py gives the thread that prints a shard's heartbeat lines
HEARTBEAT_FAST = 0.2  # MUTATE_HEARTBEAT_SECONDS where a case needs heartbeats: a shard that runs for a second or more prints several
HEARTBEAT_NEVER = 3600  # MUTATE_HEARTBEAT_SECONDS where a case must print none: no shard in these cases runs for an hour
SHARD_EVENT = re.compile(r"mutation test shard (\d+)/(\d+): (start|end|running)\b")  # the progress line of one shard, as merge.py prints it
PROGRESS_START = "mutation test shard "  # the opening of every shard progress line: what a closed-stdout case makes merge.say raise on
HOLD_CEILING = 10  # seconds a held heartbeat line waits for its release: a hang guard only. A correct run releases it at the join or at the end line


def heartbeat_every(seconds):
    """A patch of merge.MUTATE_HEARTBEAT_SECONDS to `seconds`. create=True: a merge with no such constant still runs the case, and the case's
    assert names the line that is missing."""
    return unittest.mock.patch.object(merge, "MUTATE_HEARTBEAT_SECONDS", seconds, create=True)


def shard_events(text):
    """-> [(n, M, kind)] of the shard progress lines in `text`, in print order: kind is start, end or running."""
    return [(int(n), int(m), kind) for n, m, kind in SHARD_EVENT.findall(text)]


def shard_lines(text, n, m, kind):
    """-> the lines of `text` that announce `kind` for shard n of m."""
    return [ln for ln in text.splitlines() if any(g == (str(n), str(m), kind) for g in SHARD_EVENT.findall(ln))]


def elapsed_shown(line):
    """True when a progress line shows elapsed seconds: a number with a unit, read after the `shard n/M:` label, so the label's digits do not count."""
    return re.search(r"\b\d+(?:\.\d+)?\s*s(?:ec(?:onds?)?)?\b", line.split(": ", 1)[-1]) is not None


def masked_verdict(text):
    """-> the PASS lines of `text` with each wall time in seconds masked, so two runs of one verdict compare equal whatever their real clock read."""
    return [re.sub(r"\b\d+ s\b", "N s", line) for line in pass_lines(text)]


def progress_passes(text):
    """-> the progress lines of `text` that start with PASS:. Empty when no progress line reads as a pass."""
    return [ln for ln in text.splitlines() if ln.startswith("PASS:") and "mutation test shard" in ln]


def live_heartbeat_threads():
    """-> the heartbeat threads that are alive now."""
    return [t for t in threading.enumerate() if t.name == HEARTBEAT_THREAD]


def stdout_tail_shown(text, marker):
    """True when `marker` shows in a lint's output `text`. The FAIL of a failed mutation test run shows the last lines of its stdout in that
    text. A file the text names is not read: a FAIL that points at a log does not show the line."""
    return marker in text


class WallClock:
    """The wall clock of one lint run: time.time, time.monotonic and time.perf_counter read it. It starts at the real time and moves only by advance()."""

    def __init__(self):
        self.t = time.time()  # read before timed_lint patches the clock, so the fake starts at the real time

    def now(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


class NoAnswer:
    """A stdin that records each read and gives nothing back. A sweep that asks a question reads its answer here."""
    def __init__(self, reads):
        self.reads = reads

    def read(self, *args):
        self.reads.append("read")
        return ""

    def readline(self, *args):
        self.reads.append("readline")
        return ""

    def __iter__(self):
        self.reads.append("iter")
        return iter(())


class LaneFixture(CiJobStub, tm.CloudSession):
    """The lane-lint fixture: the repo pair, the stub ci-job and the run helpers. LaneLint and CrossMeasure share it."""
    @classmethod
    def setUpClass(cls):
        unittest.TestCase.setUpClass()  # not CloudSession's: it would make a second run folder
        cls.run_dir = RUN_FOLDER

    def setUp(self):
        with unittest.mock.patch.object(tempfile, "tempdir", RUN_FOLDER):  # Env.setUp makes its repos in the temp dir: keep them in this run's folder
            super().setUp()
        self.lock = NoLock()
        self.init_stub()
        self.mutate_log = os.path.join(self.t, MUTATE_LOG)
        self.sweep_runs = []  # each sweep_repo call a lane lint makes; the stand-in reaps nothing, so no case sweeps a fixture tree
        sweep_patch = unittest.mock.patch.object(sweep, "sweep_repo", side_effect=self.record_sweep)
        self.sweep_mock = sweep_patch.start()
        self.addCleanup(sweep_patch.stop)
        # The floor reads the host's drives (merge.refuse_full_disk). A case that names a drive patches shutil.disk_usage itself, and that patch
        # wins until it ends. Every other case reads this roomy drive, so no result depends on the host's free space.
        roomy = types.SimpleNamespace(total=int(DISK_GIB * GIB), used=int((DISK_GIB - 500) * GIB), free=int(500 * GIB))
        disk_patch = unittest.mock.patch.object(shutil, "disk_usage", return_value=roomy)
        disk_patch.start()
        self.addCleanup(disk_patch.stop)
        # The host's load would stretch each shard's cap (merge.mutate_run_check), so the cap-edge cases here read a load of 0. create=True: a
        # tree without the load reader still runs these cases, which must not stop at a missing name.
        load_patch = unittest.mock.patch.object(merge, "mutate_load_per_cpu", return_value=0.0, create=True)
        load_patch.start()
        self.addCleanup(load_patch.stop)

    def record_sweep(self, root, confirm, restore_log_path, mode="full", attended=False, own_lock_rule=True):
        """The stand-in for janitor/sweep.py's sweep_repo: it records the call with where stdout stands, and reaps nothing. -> sweep_repo's result shape.
        `own_lock_rule` is sweep_repo's keyword, which run_safe_sweep passes; the stand-in takes it and reads no lock.
        The same stand-in as test_merge.py's, kept here so the lane lint cases do not depend on that module's fixture."""
        out = sys.stdout
        self.sweep_runs.append({"root": root, "confirm": confirm, "mode": mode, "attended": attended,
                                "stdout_at": len(out.getvalue()) if hasattr(out, "getvalue") else None})
        return {"root": root, "refused": None, "branches": [], "worktrees": [], "listeners": [], "pruned": None,
                "husks": [], "strays": [], "trash": []}

    def push_main(self, files, allow_empty=False):
        """One commit of `files` on main, pushed from the second clone: the base the lane is linted against. `allow_empty` makes a commit that
        changes no file, which moves main's tip and keeps its tree."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        for rel, text in files.items():
            tm.put(os.path.join(o, rel), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", *(["--allow-empty"] if allow_empty else []), "-m", "main: " + (", ".join(sorted(files)) or "no file change"))
        tm.sh(o, "git", "push", "-q", "origin", "main")

    @staticmethod
    def under(path, folder):
        """True when `path`, resolved, is `folder` or lies inside it."""
        base = os.path.realpath(folder)
        return os.path.commonpath([os.path.realpath(path), base]) == base

    def merge_tree_copy(self):
        """A copy of this repo's tree in a temp folder of this run, laid out as launch.py lays its tree (merge-fresh-*/tree). -> the tree's path.
        The copy has no .git, no .claude (other checkouts) and no bytecode. The case deletes the folder."""
        folder = tempfile.mkdtemp(prefix="merge-fresh-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        tree = os.path.join(folder, "tree")
        shutil.copytree(REPO, tree, ignore=shutil.ignore_patterns(".git", ".claude", "__pycache__"))
        self.assertTrue(os.path.isfile(os.path.join(tree, "merge", "merge.py")), "the copied tree holds no merge/merge.py: " + tree)
        return tree

    def load_merge_from(self, tree):
        """merge.py as a fresh process loads it from `tree`: its __file__ is in `tree`, and the import runs now. sys.path is put back, because
        merge.py puts its own hooks folder first on it."""
        saved = list(sys.path)
        try:
            spec = importlib.util.spec_from_file_location("merge_from_tree_" + uuid.uuid4().hex, os.path.join(tree, "merge", "merge.py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.path[:] = saved
        return module

    def check_out(self, sha):
        """Detach the lane checkout at `sha`, a commit origin holds. A lane run reads the checkout's HEAD for the caller-owns check."""
        tm.sh(self.co, "git", "fetch", "-q", "origin")
        tm.sh(self.co, "git", "checkout", "-q", "--detach", sha)

    def run_lane(self, *argv, cloud=False, at_head=True):
        """-> (rc, stdout and stderr together) of merge in the lane checkout. A refused command line fails the case with its reason.
        at_head: the checkout is first detached at the pull request head (origin's feat), the lane's own checkout; False runs from its current HEAD."""
        rc, out, err = self.lane_streams(*argv, cloud=cloud, at_head=at_head)
        return rc, out + err

    def lane_streams(self, *argv, cloud=False, at_head=True):
        """-> (rc, stdout, stderr) of merge in the lane checkout. A refused command line fails the case with its reason. at_head: as in run_lane."""
        if at_head:
            self.check_out(self.head("feat"))
        rc, out, err = self.run_main(*argv, **({} if cloud else {"CLAUDE_CODE_REMOTE": None}))
        if rc == 2 and "error:" in err:  # argparse refused the command line
            last = err.strip().splitlines()[-1]
            if "unrecognized arguments" in last and "--lane-lint" in last:
                self.fail("the mode does not exist: " + last)
            self.fail("argparse refused the command line: " + last)
        return rc, out, err

    def assert_lint_merge(self, lint_head, head, base, repo=None):
        """The lint's HEAD is the merge commit of origin/<base> (first parent) and the head (second parent): the lint reads the merged files,
        and the lane's own commits stay in its history. `repo` is the clone the lint ran in; self.co when not given."""
        self.assertEqual(merge_parents(repo or self.co, lint_head), [self.head(base), head],
                         "the lint ran on %s, not on the merge of origin/%s and the head %s" % (lint_head[:9], base, head[:9]))

    def assert_lint_tree_merges(self, lint_head, head, base, repo=None, tip=None, text=""):
        """The lint of a head that lacks origin/<base>'s tip reads a merge of the two: L's first parent is the tip the merge read, L holds the
        head, and L's tree is the merge of the head and the tip. L's other parent is not pinned: a lint that pushes nothing may read the head
        itself or an unpushed merge commit. `tip` is the base tip the merge read, origin/<base> when not given."""
        repo = repo or self.co
        tip = tip or self.head(base)
        parents = merge_parents(repo, lint_head)
        self.assertTrue(parents, "the lint commit %s has no parent: %s" % (lint_head[:9], text))
        self.assertEqual(parents[0], tip, "the lint commit's first parent is not origin/%s: %s" % (base, text))
        held = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", head, lint_head], capture_output=True).returncode == 0
        self.assertTrue(held, "the lint commit %s does not hold the head %s: %s" % (lint_head[:9], head[:9], text))
        merged = tm.sh(repo, "git", "merge-tree", "--write-tree", head, tip).split()[0]
        self.assertEqual(tm.sh(repo, "git", "rev-parse", lint_head + "^{tree}"), merged,
                         "the lint commit does not hold the merge of the head and origin/%s: %s" % (base, text))

    def forget_saved_passes(self, checkout=None):
        """Delete the saved PASS folder under the clone's git dir of `checkout` (default: the lane checkout), so the next lint runs its job. A lint
        saves its PASS there (merge.saved_pass_write), so a case that lints one head twice calls this before its second lint."""
        checkout = checkout or self.co
        git_dir = os.path.join(checkout, tm.sh(checkout, "git", "rev-parse", "--git-common-dir"))
        folder = os.path.join(git_dir, merge.SAVED_PASS_FOLDER)
        if os.path.isdir(folder):
            shutil.rmtree(folder)

    def lint_run(self, *argv, base="main", head=None, cloud=False, lacks_tip=False, runs=1):
        """Run merge in the lane checkout. -> (rc, stdout and stderr together). The lint must have run `runs` times (1 for the tool's copy of ci-job,
        2 with a head copy; None when a FAIL may stop the lint before its last copy, so the count is not read), each as `checks --lint --base origin/<base>`,
        detached, on the merge of origin/<base> and the head, and that tree must be gone afterwards.
        lacks_tip: the head lacks origin/<base>'s tip, so the lint runs on L, a merge of the tip and the head, and nothing is pushed: origin's branch stays at the head."""
        head = head or self.head("feat")
        if os.path.exists(self.log):
            os.remove(self.log)
        rc, text = self.run_lane(*argv, cloud=cloud)
        calls = self.lint_calls()
        if runs is not None:
            self.assertEqual(len(calls), runs, "the lint ran %d times, want %d: %s" % (len(calls), runs, text))
        self.assertTrue(calls, "the lint ran no ci-job copy: " + text)
        for run in calls:
            self.assertEqual(run["argv"], ["checks", "--lint", "--base", "origin/" + base])
            if lacks_tip:
                self.assertEqual(self.head("feat"), head, "origin's branch moved off the head the lint read: " + text)
                self.assert_lint_tree_merges(run["head"], head, base, text=text)
            else:
                self.assert_lint_merge(run["head"], head, base)
            self.assertTrue(run["detached"], "the lint ran on a branch, not a detached tree")
            self.assertNotEqual(run["cwd"], os.path.realpath(self.co), "the lint ran in the lane checkout")
        run = calls[0]
        self.assertFalse(os.path.exists(run["cwd"]), "the lint tree is still on disk")
        self.assertFalse(tm.tree_listed(self.co, run["cwd"]), "git still lists the lint tree")
        self.assertEqual(self.worktrees(), 1)
        return rc, text

    def push_lane(self, files, from_main=False, trailer=None):
        """The lane's push: one commit of `files` (path -> text) on feat, pushed from the second clone. The commit sits on origin/feat, or on
        origin/main when `from_main`, so the lane's diff holds only `files`. `trailer` (a Record-claim line, or None) ends the message. -> the pushed head."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/main" if from_main else "origin/feat")
        for rel, text in files.items():
            tm.put(os.path.join(o, rel), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", "lane: " + ", ".join(sorted(files)), *(["-m", trailer] if trailer else []))
        tm.sh(o, "git", "push", "-q", "-f", "origin", "feat")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def mutation_test_calls(self):
        """The mutate stubs' starts, oldest first: empty when none ran."""
        if not os.path.exists(self.mutate_log):
            return []
        with open(self.mutate_log, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def push_stable_branch(self):
        sh = tm.sh
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/release")

    def merge_into_feat(self, ref):
        """The lane's head merges `ref` (a ref the second clone sees) in with a merge commit, and is pushed. -> the new head sha."""
        o = self.other
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        tm.sh(o, "git", "merge", "-q", "--no-ff", "-m", "merge %s into feat" % ref, ref)
        tm.sh(o, "git", "push", "-q", "origin", "feat")
        return self.head("feat")

    def listed(self, ref, path):
        """-> `path` when `ref` (a rev, such as origin/main) holds it, else "". The lane checkout fetches origin first."""
        tm.sh(self.co, "git", "fetch", "-q", "origin")
        return tm.sh(self.co, "git", "ls-tree", "--name-only", ref, "--", path)

    def timed_lint(self, seconds, *argv):
        """Run merge in the lane checkout with the wall clock faked: each mutation test run returns `seconds` after it starts, and no real time passes.
        -> (rc, stdout and stderr together). timed_lint_streams is the same run with the streams apart."""
        rc, out, err = self.timed_lint_streams(seconds, *argv)
        return rc, out + err

    def timed_lint_streams(self, seconds, *argv):
        """timed_lint with the streams apart: -> (rc, stdout, stderr). The mutate log is cleared first."""
        if os.path.exists(self.mutate_log):
            os.remove(self.mutate_log)
        real_sh, clock = merge.sh, WallClock()
        self.mutation_test_kwargs = []  # the keyword arguments of each mutation test run's start, oldest first

        def sh_timed(args, *rest, **kwargs):
            result = real_sh(args, *rest, **kwargs)
            if mutation_test_run(args):
                self.mutation_test_kwargs.append(kwargs)
                clock.advance(seconds)  # the run took `seconds`: the clock reads that much later at its end
            return result

        with unittest.mock.patch.object(merge, "sh", sh_timed), unittest.mock.patch("time.time", clock.now), \
                unittest.mock.patch("time.monotonic", clock.now), unittest.mock.patch("time.perf_counter", clock.now):
            return self.lane_streams(*argv)

    def lint_with_report(self, out, rc=0):
        """Lint a lane whose mutate command prints `out` and exits `rc` (default 0). The real command exits 1 with any wrong cause
        (mutate_shared.run_mutants). A table is judged by its counts at any exit code; a tally at a nonzero exit fails. -> (rc, text, head)."""
        body, script = real_mutate_job()
        self.use_ci_job(PASSING, 0)
        head = self.push_lane({script: mutate_script(self.mutate_log, out=out, rc=rc), WORKFLOW_REL: workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        return rc, text, head


class LaneLint(LaneFixture):
    """The lane-lint cases: the lint's verdicts, the stack check, the shallow reads and the ref targets."""

    def progress_run(self, steps, rc, *argv):
        """Run merge in a subprocess through RUNNER_SCRIPT, with the stub of `steps` (see PROGRESS). -> (rc, stdout, stderr).
        stderr is read live: the case creates the GO file at the first `start:` line, so a stderr that merge captures
        instead of passing on reads to the end only after the stub's bound."""
        go = os.path.join(self.t, "go")
        text = self.stub_text(steps, rc)
        tm.put(self.stub, text.replace("lines = [", PROGRESS.replace("__GO__", repr(go)) + "lines = [", 1))
        runner = os.path.join(self.t, "lane_lint_progress.py")
        tm.put(runner, RUNNER_SCRIPT.replace("__HERE__", repr(HERE)).replace("__TESTING__", repr(os.path.join(HERE, "..", "testing"))).replace("__STUB__", repr(self.stub)))
        env = {**os.environ, "CLAUDE_CONFIG_DIR": self.cfg}
        env.pop("CLAUDE_CODE_REMOTE", None)
        proc = subprocess.Popen([sys.executable, runner, *argv], cwd=self.co, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.stop_run, proc)
        err = []
        for line in proc.stderr:
            err.append(line)
            if line.startswith("start:"):
                open(go, "w", encoding="utf-8").close()
                break
        out, rest = proc.communicate(timeout=120)
        return proc.returncode, out, "".join(err) + rest

    def test_a_progress_line_from_ci_job_reaches_the_callers_stderr_live_and_the_pass_still_reads_from_stdout(self):
        rc, out, err = self.progress_run(PASSING, 0, "--lane-lint", self.head("feat"))
        self.assertTrue(any(line.startswith("start:") for line in err.splitlines()),
                        "no ci-job start line reached merge's stderr while the lint ran: " + err)
        self.assertEqual(len(self.lint_calls()), 1, out + err)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(pass_lines(out)), 1, out)
        self.assertEqual([line for line in out.splitlines() if line.startswith("start:")], [], out)

    def test_a_failed_step_with_a_progress_line_still_refuses_and_names_the_step(self):
        rc, out, err = self.progress_run(FAILING, 1, "--lane-lint", self.head("feat"))
        self.assertTrue(any(line.startswith("start:") for line in err.splitlines()),
                        "no ci-job start line reached merge's stderr while the lint ran: " + err)
        self.assertEqual(rc, 1, out + err)
        self.assertTrue(any("comment narration" in line and "FAIL" in line for line in (out + err).splitlines()), out + err)
        self.assertEqual(pass_lines(out), [], out)

    def test_a_passing_lint_prints_one_pass_line_naming_head_and_base(self):
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        lines = pass_lines(out)
        self.assertEqual(len(lines), 1, out)
        self.assertIn(self.head("feat")[:7], lines[0])
        self.assertIn("main", lines[0])
        self.assertIn("This head may merge, or join a batch.", lines[0])

    def test_a_passing_lint_with_a_stale_pin_prints_the_whole_drift_line_on_its_pass_line(self):
        self.use_ci_job(PASSING, 0, details={"ste lint": PIN_NOTE_MARKER + PIN_NOTE_DRIFT})
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)
        self.assertIn(PIN_NOTE_MARKER + PIN_NOTE_DRIFT, out, "the PASS line lacks the whole drift line: " + out)

    def test_a_passing_lint_with_no_stale_pin_prints_no_pin_note(self):  # the control
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)
        self.assertNotIn(PIN_NOTE_MARKER, out, "a pass with no drift printed a pin note: " + out)

    def test_a_passing_lint_names_its_skipped_ci_steps_on_the_pass_line(self):
        self.use_ci_job(PASSING + [("skipped", "Push-only lint A"), ("skipped", "Push-only lint B")], 0)
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        lines = pass_lines(out)
        self.assertEqual(len(lines), 1, out)
        self.assertIn("Push-only lint A", lines[0], out)
        self.assertIn("Push-only lint B", lines[0], out)
        self.assertRegex(lines[0], r"\b2\b", out)

    def test_a_lane_lint_merges_nothing_takes_no_lock_and_waits_for_no_check(self):
        self.use_ci_job(PASSING, 0)
        before = self.refs()
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.refs(), before, "the lane run pushed a ref")
        self.assertFalse(getattr(self.host, "merged", False))
        self.assertEqual(self.host.readies, [])
        self.assertEqual(self.host.waits, [])

    def test_the_lane_lint_waits_for_the_cpu_as_lint_after_the_disk_floor_and_before_its_tree(self):
        """A lane lint waits while the CPU is over the brake's limit, as the caller `lint` (decision machine-load-brake). The wait
        comes after the full-disk floor and before the lint tree is made, and the floor is read again after the wait, since the
        wait has no time cap and a drive may fill meanwhile. So the events are the floor, the wait, the floor, then the tree."""
        events = []
        real_floor, real_tree = merge.refuse_full_disk, merge.add_lane_lint_worktree

        def floor(root):
            events.append("disk")
            return real_floor(root)

        def tree(*args, **kwargs):
            events.append("tree")
            return real_tree(*args, **kwargs)

        self.use_ci_job(PASSING, 0)
        with cpu_wait.patched(cpu_wait.Recorder(events)), \
                unittest.mock.patch.object(merge, "refuse_full_disk", floor), \
                unittest.mock.patch.object(merge, "add_lane_lint_worktree", tree):
            rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, out)
        self.assertEqual(events, ["disk", ("wait", "lint"), "disk", "tree"],
                         "the lane lint did not wait as caller lint between the disk floor and its tree: %s" % (events,))

    def test_a_failed_step_refuses_names_each_failing_step_and_gives_the_remedy(self):
        self.use_ci_job(FAILING, 1)
        before = self.refs()
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 1, out)
        self.assertTrue(any("comment narration" in line and "FAIL" in line for line in out.splitlines()), out)
        self.assertRegex(out, r"(?i)push")
        self.assertRegex(out, r"(?i)again")
        self.assertEqual(pass_lines(out), [], out)
        self.assertEqual(self.refs(), before, "a refused lane pushed a ref")

    def test_an_unknown_reason_does_not_lift_a_failed_step(self):
        self.use_ci_job(FAILING, 1)
        rc, out = self.lint_run("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, out)
        self.assertEqual(pass_lines(out), [], out)

    def test_an_unknown_step_refuses_and_never_reads_as_a_pass(self):
        self.use_ci_job(UNKNOWN, 2)
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 1, out)
        self.assertTrue(any("shellcheck" in line and "unknown" in line.lower() for line in out.splitlines()), out)
        self.assertEqual(pass_lines(out), [], out)

    def test_an_unknown_step_with_a_reason_passes_with_one_logged_line(self):
        self.use_ci_job(UNKNOWN, 2)
        reason = "shellcheck is not on this box"
        rc, out = self.lint_run("--lane-lint", "7", "--lint-unknown-ok", reason)
        self.assertEqual(rc, 0, out)
        logged = [line for line in out.splitlines() if reason in line]
        self.assertEqual(len(logged), 1, out)
        self.assertIn("unknown", logged[0].lower())
        self.assertEqual(pass_lines(out), [], "an unknown read was printed as a pass")

    def test_a_hang_in_lane_lint_is_not_lifted_by_an_unknown_reason(self):  # decision hang-stop: a hang stops the lint, and no unknown reason lifts it
        self.use_ci_job([("unknown", "hang-probe")], 2, details={"hang-probe": HANG_TEXT})
        rc, out = self.lint_run("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a hang in lane lint: " + out)
        self.assertEqual(pass_lines(out), [], "--lint-unknown-ok printed a PASS line beside a hang: " + out)
        self.assertIn("HANG hang-probe", out, "the refusal does not name the hang: " + out)

    def test_a_disk_stop_in_lane_lint_is_not_lifted_by_an_unknown_reason(self):  # a disk stop is no tool missing: no unknown reason lifts it, as for a hang
        self.use_ci_job([("unknown", "disk-probe")], 2, details={"disk-probe": DISK_TEXT})
        rc, out = self.lint_run("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a disk stop in lane lint: " + out)
        self.assertEqual(pass_lines(out), [], "--lint-unknown-ok printed a PASS line beside a disk stop: " + out)
        self.assertIn("DISK home", out, "the refusal does not name the disk stop: " + out)

    def test_a_no_verdict_line_unknown_is_no_hang_so_an_unknown_reason_still_lifts_it(self):  # ci-job reads a step that exits 1 with no verdict line as unknown, with no HANG text
        self.use_ci_job([("unknown", "hang-exit1")], 2, details={"hang-exit1": "(verdict printed no verdict line)"})
        reason = "hang-exit1 printed no verdict line on this box"
        rc, out = self.lint_run("--lane-lint", "7", "--lint-unknown-ok", reason)
        self.assertEqual(rc, 0, "--lint-unknown-ok did not lift an unknown with no verdict line, which is no hang: " + out)
        self.assertEqual(pass_lines(out), [], "--lint-unknown-ok printed a PASS line for an unknown with no verdict line: " + out)
        self.assertIn(reason, out, "--lint-unknown-ok did not log its reason for an unknown with no verdict line: " + out)

    def test_a_tool_missing_unknown_is_still_lifted_by_an_unknown_reason(self):  # the control: only a hang is refused the lift
        self.use_ci_job([("unknown", "shellcheck")], 2, details={"shellcheck": "tool missing (shellcheck); exit 127"})
        reason = "shellcheck is not on this box"
        rc, out = self.lint_run("--lane-lint", "7", "--lint-unknown-ok", reason)
        self.assertEqual(rc, 0, "--lint-unknown-ok did not lift a tool-missing unknown: " + out)
        self.assertEqual(pass_lines(out), [], "--lint-unknown-ok printed a PASS line for an unknown: " + out)
        self.assertIn(reason, out, "--lint-unknown-ok did not log its reason: " + out)

    def test_a_blank_unknown_reason_still_refuses(self):
        self.use_ci_job(UNKNOWN, 2)
        for reason in ("", "   "):
            with self.subTest(reason=reason):
                rc, out = self.lint_run("--lane-lint", "7", "--lint-unknown-ok", reason)
                self.assertEqual(rc, 1, out)
                self.assertEqual(pass_lines(out), [], out)

    def test_a_ref_target_lints_against_main_by_default(self):
        self.use_ci_job(PASSING, 0)
        sha = self.head("feat")
        rc, out = self.lint_run("--lane-lint", sha, head=sha)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_base_flag_names_the_base_the_lint_runs_against_for_a_ref_target(self):
        self.push_stable_branch()
        self.use_ci_job(PASSING, 0)
        sha = self.head("feat")
        rc, out = self.lint_run("--lane-lint", sha, "--base", "release", base="release", head=sha)
        self.assertEqual(rc, 0, out)

    def test_a_pr_target_takes_its_head_and_base_from_the_pull_request(self):
        self.push_stable_branch()
        self.host.base = "release"
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "7", base="release")
        self.assertEqual(rc, 0, out)

    def stacked_pr_on_release(self):
        """PR 7 is feat, based on release, not main. release moves one commit on after feat forked from it. -> (feat sha, release sha)."""
        self.push_stable_branch()
        self.host.base = "release"
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "release", "origin/release")
        tm.put(os.path.join(o, "release-moved.txt"), "release moved after feat forked\n")
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", "release moves on")
        tm.sh(o, "git", "push", "-q", "origin", "release")
        return self.head("feat"), tm.sh(o, "git", "rev-parse", "HEAD")

    def contains(self, head, base):
        """True when `base` is an ancestor of `head`. Read in the second clone, which made both commits, so the lane checkout
        is not fetched here: the lint must fetch its own base."""
        return subprocess.run(["git", "-C", self.other, "merge-base", "--is-ancestor", base, head], capture_output=True).returncode == 0

    def merge_release_into_feat(self):
        """The stacked head merges its base in and is pushed. -> the new head sha."""
        return self.merge_into_feat("origin/release")

    def shallow_lane_checkout(self, pin):
        """self.co becomes a shallow clone of origin with `pin` fetched at depth 1 (testing/shallow_clone.py, the one fixture).
        The host reads the same checkout, so its root moves with it."""
        self.co = os.path.join(self.t, "shallow")
        error = shallow_clone.make(self.bare, self.co, pin)
        if error:
            self.fail("the shallow clone could not be built: " + error)
        self.host.root = self.co

    def test_a_stacked_pr_whose_head_lacks_its_bases_head_fails_and_names_the_base_its_missing_sha_and_the_merge_commit_remedy(self):
        """The incident: a stacked pull request that lacked its base's head conflicted at merge. The lint passes here, so the
        refusal comes from the stack check alone."""
        feat, release = self.stacked_pr_on_release()
        self.assertFalse(self.contains(feat, release), "precondition: the head already holds the base's head, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        before = self.refs()
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "a stacked PR whose head lacks its base's head did not refuse: " + out)
        self.assertEqual(self.lint_calls(), [], "the ci-job lint ran before the stack check refused: " + out)
        self.assertEqual(pass_lines(out), [], "a stacked PR whose head lacks its base's head printed a PASS line: " + out)
        self.assertIn("release", out, "the refusal does not name the base branch: " + out)
        self.assertIn(release[:7], out, "the refusal does not name the base's missing sha: " + out)
        self.assertRegex(out, r"(?i)merge commit", "the refusal lacks the merge-commit remedy: " + out)
        self.assertEqual(self.refs(), before, "a refused lane pushed a ref")
        self.assertEqual(self.worktrees(), 1, "a refused lane left a worktree behind")

    def test_a_stacked_pr_whose_head_merged_its_base_in_passes_with_the_one_pass_line(self):
        _, release = self.stacked_pr_on_release()
        head = self.merge_release_into_feat()
        self.assertTrue(self.contains(head, release), "precondition: the merge did not bring the base's head into the head")
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "7", base="release", head=head)
        self.assertEqual(rc, 0, out)
        lines = pass_lines(out)
        self.assertEqual(len(lines), 1, out)
        self.assertIn(head[:7], lines[0], out)

    def test_a_pr_on_main_whose_head_lacks_mains_head_gets_no_stack_row_and_still_passes(self):
        """Main moving is not this check's job: a PR based on main gets no stack row."""
        self.main_moves()
        new_main = tm.sh(self.other, "git", "rev-parse", "HEAD")
        self.assertFalse(self.contains(self.head("feat"), new_main), "precondition: the head already holds main's head, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "7", lacks_tip=True)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)
        self.assertNotIn(new_main[:7], out, "a PR on main got a stack row that names main's head: " + out)

    def test_the_stack_refusal_is_a_fail_that_no_unknown_ok_reason_lifts(self):
        feat, release = self.stacked_pr_on_release()
        self.assertFalse(self.contains(feat, release), "precondition: the head already holds the base's head, so the case probes nothing")
        self.use_ci_job(UNKNOWN, 2)
        before = self.refs()
        rc, out = self.run_lane("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted the stacked PR's refusal: " + out)
        self.assertEqual(pass_lines(out), [], "the stacked PR's refusal printed a PASS line: " + out)
        self.assertRegex(out, r"FAIL", "the stacked PR's refusal does not read as a FAIL: " + out)
        self.assertIn(release[:7], out, "the stacked PR's refusal does not name the base's missing sha: " + out)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the stacked PR passed without a reason: " + out)
        self.assertRegex(out, r"FAIL", "the stacked PR's refusal without a reason does not read as a FAIL: " + out)
        self.assertIn(release[:7], out, "the stacked PR's refusal without a reason does not name the base's missing sha: " + out)
        self.assertEqual(self.refs(), before, "a refused lane pushed a ref")

    def test_an_unreadable_stack_read_stops_as_unknown_and_no_unknown_ok_reason_lifts_it(self):
        """git could not tell whether the head holds the base's head (merge.ancestor reads None). The stop is unknown: never a FAIL,
        never a PASS, and --lint-unknown-ok does not lift it. The lint does not run."""
        self.stacked_pr_on_release()
        self.use_ci_job(PASSING, 0)
        before = self.refs()
        with unittest.mock.patch.object(merge, "ancestor", return_value=None) as seam:
            rc, out = self.run_lane("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertTrue(seam.called, "the stack read did not run, so the case probes nothing")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted an unreadable stack read: " + out)
        self.assertEqual(pass_lines(out), [], "an unreadable stack read printed a PASS line: " + out)
        self.assertNotRegex(out, r"FAIL", "an unreadable stack read reads as a FAIL: " + out)
        self.assertRegex(out, r"stack check of .* is unknown", "an unreadable stack read does not stop as unknown: " + out)
        self.assertEqual(self.lint_calls(), [], "the lint ran past an unreadable stack read: " + out)
        with unittest.mock.patch.object(merge, "ancestor", return_value=None) as seam:
            rc, out = self.run_lane("--lane-lint", "7")
        self.assertTrue(seam.called, "the stack read did not run on the run without a reason")
        self.assertEqual(rc, 1, "an unreadable stack read passed without a reason: " + out)
        self.assertEqual(pass_lines(out), [], "an unreadable stack read printed a PASS line without a reason: " + out)
        self.assertNotRegex(out, r"FAIL", "an unreadable stack read reads as a FAIL without a reason: " + out)
        self.assertRegex(out, r"stack check of .* is unknown", "an unreadable stack read does not stop as unknown without a reason: " + out)
        self.assertEqual(self.lint_calls(), [], "the lint ran past an unreadable stack read without a reason: " + out)
        self.assertEqual(self.refs(), before, "a refused lane pushed a ref")

    def test_the_stack_refusal_claims_no_conflict_and_no_base_move(self):
        """The head may merge clean, and the lane may never have been based on its base, so the refusal says what is missing and no more."""
        feat, release = self.stacked_pr_on_release()
        self.assertFalse(self.contains(feat, release), "precondition: the head already holds the base's head, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "a stacked PR whose head lacks its base's head did not refuse: " + out)
        self.assertNotRegex(out, r"(?i)conflict|moved on", "the stack refusal claims a conflict or a base move the lint cannot see: " + out)

    def test_a_shallow_lane_whose_stacked_head_lacks_its_bases_head_fails_and_names_the_base_its_missing_sha_and_the_merge_commit_remedy(self):
        """A shallow clone cuts the path, so `merge-base --is-ancestor` exits 1 and branch_is_ancestor reads unknown. The head lacks the base's
        head in full history (checked on the other clone), so the refusal is a FAIL that names the base, its missing sha and the remedy."""
        feat, release = self.stacked_pr_on_release()
        self.assertFalse(self.contains(feat, release), "precondition: the head already holds the base's head, so the case probes nothing")
        self.shallow_lane_checkout(feat)
        tm.sh(self.co, "git", "fetch", "-q", "origin", "+refs/heads/release:refs/remotes/origin/release")
        facts = shallow_clone.facts(self.co, release, feat)
        self.assertTrue(facts["shallow"], "precondition: the lane checkout is not shallow: " + repr(facts))
        self.assertEqual(facts["ancestor_rc"], 1, "precondition: the cut does not make the read unknown, so the case probes nothing: " + repr(facts))
        self.use_ci_job(PASSING, 0)
        before = self.refs()
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "a shallow stacked PR whose head lacks its base's head did not refuse: " + out)
        self.assertEqual(pass_lines(out), [], "a shallow stacked PR whose head lacks its base's head printed a PASS line: " + out)
        self.assertRegex(out, r"FAIL", "a shallow stacked PR whose head lacks its base's head reads as unknown, not a FAIL: " + out)
        self.assertIn(release[:7], out, "the shallow FAIL does not name the base's missing sha: " + out)
        self.assertRegex(out, r"(?i)merge commit", "the shallow FAIL lacks the merge-commit remedy: " + out)
        self.assertEqual(self.refs(), before, "a refused lane pushed a ref")
        self.assertEqual(self.worktrees(), 1, "a refused lane left a worktree behind")

    def test_a_shallow_lane_whose_stacked_head_holds_its_bases_head_passes_at_depth_one(self):
        """The merge commit alone, in a depth-1 clone: its parents are cut, so the stack read must reach past the cut to see the base's
        head. On the current code it reads unknown here. A fix that maps every shallow unknown to a FAIL fails this case too."""
        _, release = self.stacked_pr_on_release()
        head = self.merge_release_into_feat()
        self.shallow_lane_checkout(head)
        tm.sh(self.co, "git", "fetch", "-q", "origin", "+refs/heads/release:refs/remotes/origin/release")
        facts = shallow_clone.facts(self.co, release, head)
        self.assertTrue(facts["shallow"], "precondition: the lane checkout is not shallow: " + repr(facts))
        self.assertTrue(facts["pin_present"], "precondition: the base's head is not in the clone: " + repr(facts))
        self.assertEqual(facts["ancestor_rc"], 1, "precondition: the cut does not hide the base's head, so the case probes nothing: " + repr(facts))
        self.assertTrue(self.contains(head, release), "precondition: the merge did not bring the base's head into the head")
        self.use_ci_job(PASSING, 0)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 0, "a shallow stacked head that holds its base's head reads as unknown, not a pass: " + out)
        self.assertEqual(len(pass_lines(out)), 1, "a shallow stacked head that holds its base's head printed no single PASS line: " + out)
        self.assertEqual(len(self.lint_calls()), 1, "the ci-job lint did not run once on the passing shallow head: " + out)

    def test_a_shallow_lane_whose_stacked_head_holds_its_bases_head_at_depth_two_passes(self):
        """The control beside the depth-1 case: with the merge commit's parents fetched, the path to the base's head is in the clone,
        so the read is an ancestor and the lint passes."""
        _, release = self.stacked_pr_on_release()
        head = self.merge_release_into_feat()
        self.shallow_lane_checkout(head)
        tm.sh(self.co, "git", "fetch", "-q", "--depth", "2", "origin", head)  # the merge commit's parents: the path to the base's head
        tm.sh(self.co, "git", "fetch", "-q", "origin", "+refs/heads/release:refs/remotes/origin/release")
        facts = shallow_clone.facts(self.co, release, head)
        self.assertTrue(facts["shallow"], "precondition: the lane checkout is not shallow: " + repr(facts))
        self.assertEqual(facts["ancestor_rc"], 0, "precondition: the path to the base's head is cut, so the control probes nothing: " + repr(facts))
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "7", base="release", head=head)
        self.assertEqual(rc, 0, out)
        lines = pass_lines(out)
        self.assertEqual(len(lines), 1, out)
        self.assertIn(head[:7], lines[0], out)

    def test_an_exception_in_the_lint_run_still_removes_the_worktree(self):
        self.use_ci_job(PASSING, 0)
        real_sh, seen = merge.sh, []

        def fail_to_start_the_lint(args, *rest, **kwargs):  # the ci-job's interpreter cannot be started: an OSError, the exception sh raises for it
            if any(isinstance(a, str) and os.path.basename(a) == os.path.basename(self.stub) for a in args):
                cwd = kwargs.get("cwd")
                seen.append((cwd, bool(cwd) and os.path.isdir(cwd)))
                raise OSError("the interpreter could not be started")
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", fail_to_start_the_lint):
            try:
                rc, out = self.run_lane("--lane-lint", "7")
            except OSError:
                rc, out = None, ""  # the exception may leave the tool: the worktree check below still applies
        self.assertTrue(seen, "the lint run never started, so the case proves nothing")
        cwd, existed = seen[0]
        self.assertIsNotNone(cwd, "the lint run had no directory")
        self.assertTrue(existed, "the lint tree was not on disk when the lint run failed")
        self.assertNotEqual(rc, 0, "an exception in the lint run read as a pass")
        self.assertEqual(pass_lines(out), [])
        self.assertFalse(os.path.exists(cwd), "the lint tree is still on disk after an exception")
        self.assertFalse(tm.tree_listed(self.co, cwd), "git still lists the lint tree after an exception")
        self.assertEqual(self.worktrees(), 1)

    def push_lane_commit(self):
        """The lane's push: one commit on the lane checkout's feat, pushed from there. -> (the head GitHub showed before it, the pushed head).
        The local head is that commit: the lane checkout's local feat, origin/feat and the pushed head are one sha."""
        stale = self.head("feat")
        tm.sh(self.co, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        tm.put(os.path.join(self.co, "lane-push.txt"), "a lane pushes a commit\n")
        tm.sh(self.co, "git", "add", "-A")
        tm.sh(self.co, "git", "commit", "-q", "-m", "lane push")
        tm.sh(self.co, "git", "push", "-q", "origin", "feat")
        pushed = tm.sh(self.co, "git", "rev-parse", "feat")
        self.assertNotEqual(stale, pushed, "the case pushed nothing")
        self.assertEqual(self.head("feat"), pushed, "the push did not land on origin")
        return stale, pushed

    def lagging_host(self, stale, lag):
        """self.host becomes a LagHost on the lane checkout, with a fresh tm.Clock. -> the clock."""
        clock = tm.Clock()
        self.host = LagHost(self.co, self.other, stale, lag, clock)
        return clock

    def test_lane_lint_waits_for_github_to_show_the_pushed_head_then_lints_that_head(self):
        stale, pushed = self.push_lane_commit()
        clock = self.lagging_host(stale, LAG_POLLS)
        self.use_ci_job(PASSING, 0)
        start = clock.now()
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertIn(WAIT_LINE, text, "lane_lint did not wait for GitHub to show the pushed head: " + text)
        self.assertGreater(clock.now(), start, "lane_lint printed the wait but the fake clock did not move: " + text)
        self.assertEqual(rc, 0, "lane_lint refused after GitHub showed the pushed head: " + text)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assert_lint_merge(runs[0]["head"], pushed, "main")
        self.assertEqual(len(pass_lines(text)), 1, text)

    def test_lane_lint_waits_past_ten_minutes_for_github_to_show_the_pushed_head(self):
        stale, pushed = self.push_lane_commit()
        clock = self.lagging_host(stale, SLOW_POLLS)
        self.use_ci_job(PASSING, 0)
        start = clock.now()
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 0, "the wait ended on a clock, not on an event: " + text)
        self.assertGreater(clock.now() - start, 600, "scope: GitHub showed the head within 10 minutes")
        self.assertEqual(len(self.lint_calls()), 1, text)
        waiting = "\n".join(line for line in text.splitlines() if WAIT_LINE in line)
        self.assertIn("#7", waiting, "the wait line does not name the pull request, so a person cannot tell what to stop: " + text)
        self.assertIn(pushed[:7], waiting, "the wait line does not name the head it waits for: " + text)

    def wait_that_ends_on(self, event):
        """A lane lint whose GitHub never shows the pushed head, while `event` happens during the first pause. -> (rc, the text but the wait line)."""
        stale, pushed = self.push_lane_commit()
        clock = self.lagging_host(stale, float("inf"))
        self.host.on_first_pause = event
        self.use_ci_job(PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertIn(WAIT_LINE, text, "scope: the run never waited: " + text)
        self.assertEqual(rc, 1, text)
        self.assertEqual(self.lint_calls(), [], "the lint ran on a head GitHub never showed")
        self.assertLessEqual(len(clock.pauses), PROMPT_POLLS, "the wait went on after the event that ends it: " + text)
        return rc, "\n".join(line for line in text.splitlines() if WAIT_LINE not in line)

    def test_the_head_wait_ends_when_the_branch_moves_on_origin(self):
        def move():
            tm.put(os.path.join(self.co, "lane-push-2.txt"), "a second push\n")
            tm.sh(self.co, "git", "add", "-A")
            tm.sh(self.co, "git", "commit", "-q", "-m", "second push")
            tm.sh(self.co, "git", "push", "-q", "origin", "HEAD:refs/heads/feat")
        _rc, refusal = self.wait_that_ends_on(move)
        self.assertRegex(refusal, r"(?i)\bmoved\b", "the refusal does not say origin's branch moved: " + refusal)

    def test_the_head_wait_ends_when_the_pull_request_closes(self):
        def close():
            self.host.pr_state = "CLOSED"
        _rc, refusal = self.wait_that_ends_on(close)
        self.assertRegex(refusal, r"(?i)\bclosed\b|not open", "the refusal does not say the pull request closed: " + refusal)

    def test_the_head_wait_ends_with_a_network_stop_when_the_branch_read_keeps_failing(self):
        dropped = "fatal: unable to access 'https://example.invalid/origin.git/': Failed to connect to example.invalid port 443 after 21 ms"
        real = merge.git

        def drop():
            def git(cwd, *args, input=None):
                return (128, dropped) if args[:1] == ("ls-remote",) else real(cwd, *args, input=input)
            patch = unittest.mock.patch.object(merge, "git", git)
            patch.start()
            self.addCleanup(patch.stop)
        _rc, refusal = self.wait_that_ends_on(drop)
        self.assertIn("Failed to connect to example.invalid", refusal, "the stop does not name the failed read: " + refusal)

    def test_a_head_from_another_repository_refuses_before_any_wait(self):
        stale, _pushed = self.push_lane_commit()
        clock = self.lagging_host(stale, float("inf"))
        self.host.head_repo = "someone/fork"
        self.use_ci_job(PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, text)
        self.assertEqual(clock.pauses, [], "the run waited for a head that origin's branch can never give: " + text)
        self.assertIn("someone/fork", text, "the refusal does not name the head's repository: " + text)

    def test_lane_lint_does_not_wait_when_github_already_shows_the_pushed_head(self):  # the control
        head = self.head("feat")  # nothing pushed here: origin's feat is the pushed head, and GitHub shows it
        tm.sh(self.co, "git", "checkout", "-q", "-B", "feat", "origin/feat")  # the local head is the pushed head, as in the pushed cases
        clock = self.lagging_host(head, lag=0)  # lag=0: pr() never reports a stale head
        self.use_ci_job(PASSING, 0)
        rc, text = self.lint_run("--lane-lint", "7", head=head)
        self.assertEqual(rc, 0, text)
        self.assertEqual(clock.pauses, [], "lane_lint paused although GitHub already showed the pushed head: %s" % clock.pauses)
        self.assertNotIn(WAIT_LINE, text, "lane_lint printed a wait with nothing to wait for: " + text)

    def test_lane_lint_ref_target_never_waits_for_github(self):
        sha = self.head("feat")
        clock = self.lagging_host("0" * 40, float("inf"))  # a pull request read would show a head that never matches the ref
        self.use_ci_job(PASSING, 0)
        for target in (sha, "origin/feat"):  # a commit, and a ref that names the same commit
            with self.subTest(target=target):
                self.forget_saved_passes()
                rc, text = self.lint_run("--lane-lint", target, head=sha)
                self.assertEqual(rc, 0, text)
                self.assertEqual(clock.pauses, [], "a commit or ref target paused: %s" % clock.pauses)
                self.assertNotIn(WAIT_LINE, text, "a commit or ref target printed a wait: " + text)
        self.assertEqual(self.host.pr_calls, [], "a commit or ref target read the pull request, which it never needs")

    def test_lane_lint_refuses_when_the_pull_request_base_changes_during_the_wait(self):
        stale, pushed = self.push_lane_commit()
        clock = self.lagging_host(stale, float("inf"))
        self.host.base_seq = ["main", "develop"]  # the base reads main on the first read, then develop on every later one
        self.use_ci_job(PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertIn(WAIT_LINE, text, "lane_lint did not wait for GitHub to show the pushed head, so the base never moved during a wait: " + text)
        self.assertLessEqual(len(clock.pauses), PROMPT_POLLS, "the wait went on after the pull request's base changed: " + text)
        self.assertEqual(rc, 1, "lane_lint did not refuse after the pull request's base moved from main to develop during the wait: " + text)
        refusal = "\n".join(line for line in text.splitlines() if WAIT_LINE not in line)
        self.assertIn("develop", refusal, "the refusal does not name the new base: " + text)
        self.assertIn("main", refusal, "the refusal does not name the base the lint was about to use: " + text)
        self.assertEqual(pass_lines(text), [], "lane_lint printed PASS against the base the pull request had before the wait: " + text)
        self.assertEqual(self.lint_calls(), [], "the lint ran although the pull request's base had changed: %s" % self.lint_calls())

    def test_lane_lint_keeps_waiting_through_an_intermediate_head_then_lints_the_pushed_head(self):
        stale, pushed = self.push_lane_commit()
        middle = self.head("main")  # a head GitHub shows after the stale ones and before the pushed one: a commit that is neither
        self.assertNotIn(middle, (stale, pushed), "the case needs a third head")
        self.host = IntermediateHeadHost(self.co, self.other, stale, LAG_POLLS, middle, tm.Clock())
        self.use_ci_job(PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertIn(WAIT_LINE, text, "lane_lint did not wait for GitHub to show the pushed head: " + text)
        self.assertEqual(rc, 0, "lane_lint refused the pushed head after GitHub showed an intermediate head first: " + text)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assert_lint_merge(runs[0]["head"], pushed, "main")
        self.assertEqual(len(pass_lines(text)), 1, text)

    def stop_run(self, proc):
        """Cleanup for a run this case started: it is ours, so a live one is killed. The stub ends by itself when its run is gone."""
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=30)

    @unittest.skipIf(os.name == "nt", "SIGTERM is not delivered as a signal on Windows: a send ends the process at once")
    def test_a_sigterm_during_the_lint_removes_the_lint_tree_and_its_temp_dir(self):
        self.write_stub(PASSING, 0, sleep=120)
        runner = os.path.join(self.t, "lane_lint_run.py")
        tm.put(runner, RUNNER_SCRIPT.replace("__HERE__", repr(HERE)).replace("__TESTING__", repr(os.path.join(HERE, "..", "testing"))).replace("__STUB__", repr(self.stub)))
        tmp_root = tempfile.mkdtemp(dir=self.run_dir, prefix="sigterm-")  # the lint tree's temp dir lands here, not in the system temp dir
        env = {**os.environ, "CLAUDE_CONFIG_DIR": self.cfg, "TMPDIR": tmp_root, "TMP": tmp_root, "TEMP": tmp_root}
        env.pop("CLAUDE_CODE_REMOTE", None)
        text_path = os.path.join(self.t, "lane-lint-run.txt")
        with open(text_path, "w", encoding="utf-8") as text:
            proc = subprocess.Popen([sys.executable, runner, "--lane-lint", self.head("feat")], cwd=self.co, env=env,
                                    stdout=text, stderr=subprocess.STDOUT)
        self.addCleanup(self.stop_run, proc)

        def run_text():
            with open(text_path, encoding="utf-8") as f:
                return f.read()

        for _ in range(1200):
            if self.lint_calls() or proc.poll() is not None:
                break
            time.sleep(0.05)  # poll interval of a condition wait; the try count is the deadline
        self.assertIsNone(proc.poll(), "the run ended before its lint started: " + run_text())
        self.assertTrue(self.lint_calls(), "the lint did not start after 1200 polls of 0.05 s: " + run_text())
        lint_tree = self.lint_calls()[0]["cwd"]
        temp_dir = os.path.dirname(lint_tree)
        self.assertTrue(os.path.isdir(lint_tree), "the lint tree was not on disk while the lint ran")
        self.assertEqual(self.worktrees(), 2, "git did not list the lint tree while the lint ran")

        proc.send_signal(signal.SIGTERM)
        try:
            rc = proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.fail("the run did not exit within 60 s of SIGTERM: " + run_text())
        out = run_text()
        self.assertNotEqual(rc, 0, "SIGTERM read as a clean exit: " + out)
        self.assertEqual(pass_lines(out), [], out)
        self.assertEqual(self.worktrees(), 1, "git still lists the lint tree after SIGTERM: " + out)
        self.assertFalse(tm.tree_listed(self.co, lint_tree), "git still lists the lint tree after SIGTERM")
        self.assertFalse(os.path.exists(lint_tree), "the lint tree is still on disk after SIGTERM")
        self.assertFalse(os.path.exists(temp_dir), "the lint tree's temp dir is still on disk after SIGTERM")
        self.assertEqual([n for n in os.listdir(tmp_root) if n.startswith("merge-wt-")], [], "a merge temp dir is left after SIGTERM")

    def has_local_branch(self, name):
        return subprocess.run(["git", "-C", self.co, "rev-parse", "-q", "--verify", f"refs/heads/{name}"], capture_output=True).returncode == 0

    def local_feat_one_past_origin(self):
        """Make the lane checkout's local feat one commit past origin/feat. -> (local sha, origin sha)."""
        tm.sh(self.co, "git", "checkout", "-q", "-b", "feat", "origin/feat")
        tm.put(os.path.join(self.co, "local-only.txt"), "committed here, not pushed\n")
        tm.sh(self.co, "git", "add", "-A")
        tm.sh(self.co, "git", "commit", "-q", "-m", "local only")
        return tm.sh(self.co, "git", "rev-parse", "feat"), tm.sh(self.co, "git", "rev-parse", "origin/feat")

    def test_a_bare_branch_name_with_no_local_branch_lints_origin(self):
        self.use_ci_job(PASSING, 0)
        self.assertFalse(self.has_local_branch("feat"), "the case needs no local feat")
        rc, out = self.lint_run("--lane-lint", "feat", head=self.head("feat"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_bare_branch_name_refuses_when_local_and_origin_differ_and_names_both_shas(self):
        local, origin = self.local_feat_one_past_origin()
        self.use_ci_job(PASSING, 0)
        before = self.refs()
        rc, out = self.run_lane("--lane-lint", "feat")
        self.assertEqual(self.lint_calls(), [], "a bare name linted its local branch while origin/feat differs: " + out)
        self.assertNotEqual(rc, 0, "a bare name whose local branch differs from origin/feat read as a pass: " + out)
        self.assertEqual(pass_lines(out), [], out)
        self.assertIn(local[:7], out, "the refusal does not name the local sha")
        self.assertIn(origin[:7], out, "the refusal does not name the origin sha")
        self.assertEqual(self.refs(), before, "a refused lane pushed a ref")

    def test_an_explicit_origin_ref_is_taken_as_given_while_the_local_branch_differs(self):
        _, origin = self.local_feat_one_past_origin()
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "origin/feat", head=origin)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_full_sha_is_taken_as_given_while_the_local_branch_differs(self):
        _, origin = self.local_feat_one_past_origin()
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", origin, head=origin)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_failed_lint_refusal_shows_the_ci_job_log_line(self):
        self.use_ci_job(FAILING, 1)
        rc, out = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 1, out)
        self.assertTrue(os.path.exists(self.step_log), "the stub wrote no step log")
        self.assertIn("log=" + self.step_log, out.splitlines(), out)

    def test_a_cloud_lane_session_with_no_merge_role_may_run_lane_lint(self):
        self.use_ci_job(PASSING, 0)
        rc, out = self.lint_run("--lane-lint", "7", cloud=True)
        self.assertNotIn("may not merge", out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(pass_lines(out)), 1, out)
        rc, out, err = self.run_main("7", "--confirm")  # control: the same cloud session may not merge, so the role check is live
        self.assertEqual(rc, 1, out + err)
        self.assertIn("may not merge", out + err)

    def test_the_hand_off_refusal_names_lane_lint(self):
        rc, out, err = self.run_main("7", "--confirm")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("may not merge", err)
        self.assertIn("--lane-lint", err)

    def test_the_role_refusal_names_lane_lint_and_no_valid_tier(self):
        rc, out, err = self.run_main("--role", "lane")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("--lane-lint", err)
        self.assertNotIn("coordinator", err.lower())
        self.assertNotIn("batch-runner", err.lower())
        self.assertFalse(os.path.exists(self.role_file), "a refused role wrote the role file")

    # Mutation test cases: the mutate step after the lint. A case's lane commits its own stub as the head's mutate script; timed_lint fakes the clock.


    # A run that exits non-zero with no readable report says why on stdout (hooks/mutate_guard.py prints `ERROR ...`). The lint reads that stdout
    # for counts only, so the FAIL must carry its last lines, or the cause stays hidden.

    # A table is judged by its counts at any exit code. A tally is CI's own verdict, so a nonzero exit on a tally fails.




# The stack cross-measure (roadmap step stack-cross-measure): `merge --lane-lint <pr>` checks the PR's head against each other open PR of its
# lane, and against the PRs --with names, with `git merge-tree --write-tree`. The same lane is decided by one rule, in one helper pair
# (session_of, same_lane): the session URL line of the PR body.
OWN = "session_01OwnLaneSeven"  # the session that opened the lane's PR, PR 7
OTHER = "session_01OtherLaneSeven"  # another session's PR
SESSION_URL = "https://claude.ai/code/%s"  # the line a PR body carries for its session


def lane_body(session_id, text="Lane work."):
    """A PR body with its session's URL line, as a lane's PR carries it."""
    return "%s\n\n%s\n" % (text, SESSION_URL % session_id)


def session_of(body):
    """-> the session id a PR body names by its URL line, or None. The one home of the same-lane key: a rule change moves this and same_lane."""
    found = re.search(r"claude\.ai/code/(session_[A-Za-z0-9]+)", body or "")
    return found.group(1) if found else None


def same_lane(body, other):
    """True when two PR bodies name the same session. The cases use it for their preconditions; merge.py holds the rule."""
    mine = session_of(body)
    return mine is not None and mine == session_of(other)


def branch_of(n):
    """The branch a case pushes for PR n. Letters only, so no PR number shows up in a branch name."""
    return "lane-" + str(n).translate(str.maketrans("0123456789", "abcdefghij"))


INTEGRATION_NAME = "cross-measure"  # the batch the integration cases lint; its branch is merge.integration_branch(INTEGRATION_NAME)


def names_pr(text, number):
    """True when `text` names PR `number`, as #N or as a bare N. A hex run, such as a commit's sha, never counts."""
    return re.search(r"(?<![0-9a-f])#?%d(?![0-9a-f])" % number, text) is not None


def lane_lint_usage():
    """-> the `merge --lane-lint` entry of merge.py's usage text (its module docstring), from its first line to the next entry. None when absent."""
    lines = (merge.__doc__ or "").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("  merge --lane-lint")]
    if not starts:
        return None
    end = next((i for i in range(starts[0] + 1, len(lines)) if lines[i].startswith("  merge ")), len(lines))
    return "\n".join(lines[starts[0]:end])




CONCEPT_PAGE = "%s/lane-note.md" % CONCEPTS_DIR  # the concept page the cross-measure cases clash on
HAND_ABOVE = "Hand text above the block.\n\nA second paragraph of hand text.\n\n"  # four unchanged lines lie between this and the block, so two edits stay two hunks
HAND_LANE7 = HAND_ABOVE.replace("Hand text above", "Lane seven's hand text above")  # the lane head's edit of the hand text
HAND_LANE8 = HAND_ABOVE.replace("Hand text above", "Lane eight's hand text above")  # PR 8's edit of the same line
BLOCK_MAIN = "- ruling: alpha\n- ruling: beta\n"  # the block as main holds it
BLOCK_LANE7 = "- ruling: lane seven\n- ruling: beta\n"  # the lane head's edit of alpha
BLOCK_LANE8 = "- ruling: lane eight\n- ruling: beta\n"  # PR 8's edit of alpha, the same line
LITERAL_BLOCK = "<<<<<<< lane eight\n- ruling: beta\n"  # PR 8 types a marker-like line into the block; the lane head deletes the page, so git keeps the line and writes no hunk
FENCE_ABOVE = "Hand text above the block.\n\n```\n<<<<<<< example\n```\n\n"  # the hand text quotes a marker-like line inside a fenced code block, on main and in both edits


def concept_text(block, above=HAND_ABOVE):
    """A concept page: `above` as hand text, then `block` between the page's one begin and end markers, then hand text below them."""
    return above + CONCEPT_BEGIN + "\n" + block + CONCEPT_END + "\n" + "Hand text below the block.\n"


class CrossMeasure(LaneFixture):
    """`merge --lane-lint <pr>` checks the PR's head against each other open PR of its lane and against the PRs --with names: one
    open-PR list read, then `git merge-tree --write-tree` against main for the head and for each checked PR, and one more against the
    head. A pair conflict FAILs before the ci-job run and names each conflicting PR and file; a pair that clashes only through main is
    a report line. A stack pair is skipped. The counts come from the fake host (FakeHost.pulls, pull_list_reads) and from
    the merge.sh call log (tree_calls)."""

    contains = LaneLint.contains  # the ancestor read the stack cases use: one home, LaneLint's

    def setUp(self):
        super().setUp()
        self.host.body = lane_body(OWN)
        self.host.pulls = {}
        self.tree_reply, self.tree_calls = None, []  # tree_reply: the (rc, text) every merge-tree call returns, when a case sets one
        self.tree_fault, self.tree_faulted = None, []  # tree_fault: (base ref, head sha, reply), set by fault_merge_tree; tree_faulted: the calls it answered
        real_sh = merge.sh

        def log_merge_tree(args, *rest, **kwargs):
            if "merge-tree" in args:
                self.tree_calls.append(list(args))
                if self.tree_reply is not None:
                    return self.tree_reply
                if self.tree_fault is not None and list(args[-2:]) == list(self.tree_fault[:2]):
                    self.tree_faulted.append(list(args))
                    return self.tree_fault[2]
            return real_sh(args, *rest, **kwargs)

        patch = unittest.mock.patch.object(merge, "sh", log_merge_tree)
        patch.start()
        self.addCleanup(patch.stop)

    def clash(self, a, b):
        """-> "clean" or "conflict": `git merge-tree --write-tree` of commits a and b, run in the second clone with no merge.py code, so a
        precondition does not depend on what it probes. Any other exit fails the case: the answer is unknown, not clean."""
        r = subprocess.run(["git", "-C", self.other, "merge-tree", "--write-tree", a, b], capture_output=True, text=True)
        if r.returncode == 0:
            return "clean"
        if r.returncode == 1 and "CONFLICT" in r.stdout:
            return "conflict"
        raise AssertionError("precondition: git merge-tree of %s and %s read neither clean nor conflict (exit %d): %s"
                             % (a, b, r.returncode, r.stdout + r.stderr))

    def second_parent(self, head):
        """-> the second parent of commit `head`, or None when it has fewer than two parents."""
        parts = tm.sh(self.other, "git", "rev-list", "--parents", "-n", "1", head).split()
        return parts[2] if len(parts) == 3 else None

    def fault_merge_tree(self, base_ref, head, reply):
        """The one `git merge-tree` of commit `head` against `base_ref` returns `reply` (rc, text). Every other merge-tree runs for real,
        so the case flips only the read it names. The calls it answered are in self.tree_faulted."""
        self.tree_fault = (base_ref, head, reply)

    def assert_conflict_line_names(self, text, base, what):
        """The refusal has a line that names a conflict or an unclean merge, and that line names `base`, the base the lint ran against."""
        lines = [line for line in text.splitlines() if re.search(r"(?i)conflict|not clean", line)]
        self.assertTrue(any(re.search(r"\b%s\b" % re.escape(base), line) for line in lines),
                        "%s: no conflict line names %s: %s" % (what, base, text))

    def commit_on(self, name, files, start):
        """Commit `files` ({path: text}, a None text deletes the path) on branch `name`, cut from `start` in the second clone, and push it.
        -> the commit's sha."""
        o, sh = self.other, tm.sh
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", name, start)
        for path, text in files.items():
            if text is None:
                os.remove(os.path.join(o, path))
            else:
                tm.put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-q", "-m", "%s: %s" % (name, ", ".join(sorted(files))))
        sh(o, "git", "push", "-q", "origin", name)
        return sh(o, "git", "rev-parse", "HEAD")

    def own_writes(self, files):
        """The lane's head gains a commit with `files`. -> its sha."""
        return self.commit_on("feat", files, "origin/feat")

    def listing(self, n, head, body, state="open", draft=False):
        """PR n on `head` with `body`, as the fake host's open-PR list and its PR read carry it. -> the head."""
        self.host.pulls[n] = tm.REST.list_item(n, head, branch_of(n), "main", body=body, draft=draft, state=state)
        return head

    def list_pr(self, n, head, body, state="open", draft=False):
        """PR n on the existing commit `head`: its branch is pushed, so the lane can fetch it, and then it is listed."""
        tm.sh(self.other, "git", "push", "-q", "origin", "%s:refs/heads/%s" % (head, branch_of(n)))
        return self.listing(n, head, body, state=state, draft=draft)

    def pr_writes(self, n, files, body, start="origin/main", state="open", draft=False):
        """PR n: a commit with `files`, cut from `start`, listed as PR n. -> its head sha."""
        head = self.commit_on(branch_of(n), files, start)
        return self.listing(n, head, body, state=state, draft=draft)

    def measured(self, *argv):
        """Run merge in the lane checkout, cloud off, with the counters reset. -> (rc, text, lint runs, PR-list reads, merge-tree calls).
        A refused flag reads as its rc and text (no argparse guard), so each case asserts the outcome, not the parser."""
        if os.path.exists(self.log):
            os.remove(self.log)
        self.host.pull_list_reads = 0
        self.tree_calls.clear()
        rc, out, err = self.run_main(*argv, CLAUDE_CODE_REMOTE=None)
        return rc, out + err, len(self.lint_calls()), self.host.pull_list_reads, len(self.tree_calls)

    def wide_measure(self, scope):
        """The lane head (PR 7) checked by cross_measure in a wide scope, "all" or "ready" (the pre-ready run's), against every other open PR
        on main, with stdout captured. -> (fails, reports, stop, printed): fails joined into one text, the rest as cross_measure returns them,
        and printed is what the run said."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            fails, reports, stop = merge.cross_measure(self.co, self.head("feat"), 7, lane_body(OWN), self.host, (), "main", {}, True, scope=scope)
        return "\n".join(fails), reports, stop, buf.getvalue()

    def concept_clash(self, main_text, own_text, sib_text, real=None):
        """Main holds the concept page CONCEPT_PAGE as `main_text`. The lane head edits it to `own_text` (None deletes it) and PR 8 edits it to
        `sib_text`, each cut from main, so each side merges clean with main and the two clash. `real`, when given, is (path, main, own, sib): a
        second, non-generated file that main and the two edits hold as those texts, so the clash names it too. -> (head, sib): the two heads' shas."""
        mains, owns, sibs = {CONCEPT_PAGE: main_text}, {CONCEPT_PAGE: own_text}, {CONCEPT_PAGE: sib_text}
        if real:
            path, main_real, own_real, sib_real = real
            mains[path], owns[path], sibs[path] = main_real, own_real, sib_real
        self.push_main(mains)
        self.merge_into_feat("origin/main")  # the lane head holds main's page before it edits or deletes it
        self.assertTrue(is_concept_page(CONCEPT_PAGE), "precondition: %s is not a concept page, so the case probes nothing" % CONCEPT_PAGE)
        head = self.own_writes(owns)
        sib = self.pr_writes(8, sibs, lane_body(OTHER), start="origin/main")  # another session's open PR
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        return head, sib

    def merged_concept_page(self, a, b):
        """-> the concept page's text in the tree `git merge-tree --write-tree` writes for commits a and b, conflict markers and all."""
        return self.merged_file(a, b, CONCEPT_PAGE)

    def merged_file(self, a, b, path):
        """-> the text of `path` in the tree `git merge-tree --write-tree` writes for commits a and b, conflict markers and all. Run in the
        second clone with no merge.py code, as clash() is, so a precondition does not depend on what it probes."""
        r = subprocess.run(["git", "-C", self.other, "merge-tree", "--write-tree", a, b], capture_output=True, text=True)
        if r.returncode not in (0, 1):
            raise AssertionError("precondition: git merge-tree of %s and %s exited %d: %s" % (a, b, r.returncode, r.stdout + r.stderr))
        return tm.sh(self.other, "git", "show", "%s:%s" % (r.stdout.split()[0], path))

    @staticmethod
    def conflicts_by_block(text):
        """-> (inside, outside): how many conflict-marker lines (`<<<<<<<`, `>>>>>>>`) of a merged concept page lie between its begin marker and its
        end marker, and how many lie outside them. The case's own reading of where a conflict lies, so it states its shape before it probes a skip."""
        begin, end = text.find(CONCEPT_BEGIN), text.find(CONCEPT_END)
        inside = outside = 0
        pos = 0
        for line in text.splitlines(keepends=True):
            if line.startswith(("<<<<<<<", ">>>>>>>")):
                if begin < pos < end:
                    inside += 1
                else:
                    outside += 1
            pos += len(line)
        return inside, outside

    def cost_lane(self):
        """The cost pins' lane. PR 8 is checked (same lane, disjoint). PR 9 is a stack pair, so it is skipped. PR 10 is another
        session's and conflicts, so it is read only when --with names it."""
        self.own_writes({"own-b.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, lane_body(OWN))
        stacked = self.pr_writes(9, {"stack.txt": "stacked on this head\n"}, lane_body(OWN), start="origin/feat")
        self.assertTrue(self.contains(stacked, self.head("feat")), "precondition: PR 9 does not contain this head, so it is no stack pair")
        self.pr_writes(10, {"own-b.txt": "lane 10\n"}, lane_body(OTHER))

    def test_a_same_lane_pr_whose_head_conflicts_fails_and_names_its_number_and_file(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a same-lane PR whose head conflicts with this head did not refuse: " + text)
        self.assertTrue(names_pr(text, 8), "the refusal does not name the conflicting PR #8: " + text)
        self.assertIn("shared-a.txt", text, "the refusal does not name the conflicting file: " + text)
        self.assertRegex(text, r"FAIL", "the refusal does not read as a FAIL: " + text)
        self.assertEqual(pass_lines(text), [], "a conflicting same-lane PR printed a PASS line: " + text)
        self.assertRegex(text, r"(?i)again", "the refusal lacks its remedy: " + text)

    def test_two_conflicting_same_lane_prs_are_both_named_each_with_its_files(self):
        self.own_writes({"shared-a.txt": "lane 7\n", "shared-b.txt": "lane 7\n", "shared-c.txt": "lane 7\n", "shared-d.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n", "shared-b.txt": "lane 8\n"}, lane_body(OWN))
        self.pr_writes(9, {"shared-c.txt": "lane 9\n", "shared-d.txt": "lane 9\n"}, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "two conflicting same-lane PRs did not refuse: " + text)
        for number, files in ((8, ("shared-a.txt", "shared-b.txt")), (9, ("shared-c.txt", "shared-d.txt"))):
            self.assertTrue(names_pr(text, number), "the refusal does not name conflicting PR #%d: %s" % (number, text))
            for name in files:
                self.assertIn(name, text, "the refusal does not name %s, a file of PR #%d: %s" % (name, number, text))

    def test_a_same_lane_pr_with_a_disjoint_change_passes_with_no_row(self):  # control
        self.own_writes({"own-only.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, lane_body(OWN))
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 0, "a disjoint same-lane PR refused the lane: " + text)
        self.assertEqual(len(pass_lines(text)), 1, text)
        self.assertEqual(lints, 1, "the ci-job lint did not run once on the passing lane: " + text)
        self.assertFalse(names_pr(text, 8), "a disjoint same-lane PR got a row: " + text)

    def test_a_pr_of_another_session_is_not_read_as_this_lane_and_passes(self):  # control
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OTHER))
        self.assertFalse(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is in this lane, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 0, "a conflicting PR of another session refused this lane: " + text)
        self.assertEqual(len(pass_lines(text)), 1, text)
        self.assertFalse(names_pr(text, 8), "a PR of another session is named: " + text)

    def test_a_stack_pair_is_skipped_and_a_conflicting_pr_beside_it_still_fails(self):
        """The stack pair (PR 9 contains this head) is never merge-tree'd. PR 10 conflicts, so the run FAILs naming PR 10 only."""
        self.own_writes({"shared-a.txt": "lane 7\n"})
        stacked = self.pr_writes(9, {"stack.txt": "stacked on this head\n"}, lane_body(OWN), start="origin/feat")
        self.pr_writes(10, {"shared-a.txt": "lane 10\n"}, lane_body(OWN))
        self.assertTrue(self.contains(stacked, self.head("feat")), "precondition: PR 9 does not contain this head, so it is no stack pair")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, trees = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "the conflicting PR beside a stack pair did not refuse: " + text)
        self.assertTrue(names_pr(text, 10), "the refusal does not name the conflicting PR #10: " + text)
        self.assertFalse(names_pr(text, 9), "the refusal names the stack pair PR #9, which is skipped: " + text)
        self.assertEqual(trees, 3, "git merge-tree ran %d times, want three (the head against main, then PR #10 against main and against the head): the stack pair was read" % trees)
        self.assertEqual(lints, 0, "the ci-job lint ran past the refusal: " + text)

    def test_a_stack_pair_whose_head_lies_behind_this_head_passes_and_reads_the_list_once(self):
        before = self.head("feat")
        self.own_writes({"own-b.txt": "lane 7\n"})
        behind = self.list_pr(9, before, lane_body(OWN))
        self.assertTrue(self.contains(self.head("feat"), behind), "precondition: this head does not contain PR 9's head, so it is no stack pair")
        self.use_ci_job(PASSING, 0)
        rc, text, _, reads, trees = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 0, "a stack pair whose head lies behind this one refused the lane: " + text)
        self.assertEqual(len(pass_lines(text)), 1, text)
        self.assertEqual(reads, 1, "the open PRs were read %d times, want once" % reads)
        self.assertEqual(trees, 1, "git merge-tree ran %d times for a stack pair, want one: the head against main, and none for the pair" % trees)

    def test_with_names_a_pr_of_another_session_and_its_conflict_fails(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(9, {"shared-a.txt": "lane 9\n"}, lane_body(OTHER))
        self.assertFalse(same_lane(self.host.body, self.host.pulls[9]["body"]), "precondition: PR 9 is in this lane, so --with probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")  # control: without --with, another session's PR is not read
        self.assertEqual(rc, 0, "a PR of another session, not named by --with, refused the lane: " + text)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--with", "9")
        self.assertEqual(rc, 1, "--with 9 did not refuse a conflicting PR of another session: " + text)
        self.assertTrue(names_pr(text, 9), "the refusal does not name the --with PR #9: " + text)
        self.assertIn("shared-a.txt", text, "the refusal does not name the conflicting file: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past the --with refusal: " + text)

    def test_with_names_a_pr_that_does_not_exist_and_stops_unknown(self):
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--with", "99")
        self.assertEqual(rc, 1, "--with 99, a PR that does not exist, did not stop: " + text)
        self.assertTrue(names_pr(text, 99), "the stop does not name PR #99: " + text)
        self.assertRegex(text, r"(?i)unknown|not found|does not exist|no such|404", "the stop does not say it could not read PR #99: " + text)
        self.assertEqual(pass_lines(text), [], "--with of a missing PR printed a PASS line: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past the stop: " + text)

    def test_with_names_a_closed_pr_and_stops_unknown(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(9, {"shared-a.txt": "lane 9\n"}, lane_body(OTHER), state="closed")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--with", "9")
        self.assertEqual(rc, 1, "--with 9, a closed PR, did not stop: " + text)
        self.assertTrue(names_pr(text, 9), "the stop does not name the closed PR #9: " + text)
        self.assertEqual(pass_lines(text), [], "--with of a closed PR printed a PASS line: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past the stop: " + text)

    def test_a_with_list_reads_each_named_pr(self):
        self.own_writes({"shared-a.txt": "lane 7\n", "shared-b.txt": "lane 7\n"})
        self.pr_writes(11, {"shared-a.txt": "lane 11\n"}, lane_body(OTHER))
        self.pr_writes(12, {"shared-b.txt": "lane 12\n"}, lane_body(OTHER))
        self.use_ci_job(PASSING, 0)
        rc, text, lints, reads, trees = self.measured("--lane-lint", "7", "--with", "11,12")
        self.assertEqual(rc, 1, "--with 11,12 did not refuse the conflicts of both named PRs: " + text)
        self.assertTrue(names_pr(text, 11), "the refusal does not name the --with PR #11: " + text)
        self.assertTrue(names_pr(text, 12), "the refusal does not name the --with PR #12: " + text)
        self.assertEqual(trees, 5, "git merge-tree ran %d times for --with 11,12, want five: the head against main, then PRs #11 and #12 against main and against the head" % trees)
        self.assertEqual(reads, 1, "the open PRs were read %d times, want once" % reads)
        self.assertEqual(lints, 0, "the ci-job lint ran past the --with refusal: " + text)

    def test_a_with_list_with_a_blank_or_non_digit_item_stops_at_parse_and_never_passes(self):
        """The list is parsed before any PR is read: a blank or non-digit item is a Stop, so no PR is read, no merge-tree runs and no lint runs."""
        self.pr_writes(11, {"elsewhere.txt": "lane 11\n"}, lane_body(OTHER))  # a real PR, so a lenient parse would read it and could pass
        self.use_ci_job(PASSING, 0)
        for value in ("", " ", "11,", "11,,12", "11,x"):
            with self.subTest(value=value):
                rc, text, lints, reads, trees = self.measured("--lane-lint", "7", "--with", value)
                self.assertEqual(rc, 1, "--with %r did not stop at parse: %s" % (value, text))
                self.assertEqual(pass_lines(text), [], "--with %r printed a PASS line: %s" % (value, text))
                self.assertEqual(reads, 0, "--with %r read the open PRs before the parse refused it" % value)
                self.assertEqual(trees, 0, "--with %r ran git merge-tree before the parse refused it" % value)
                self.assertEqual(lints, 0, "--with %r ran the ci-job lint: %s" % (value, text))

    def test_a_with_list_that_repeats_a_number_reads_that_pr_once(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(11, {"shared-a.txt": "lane 11\n"}, lane_body(OTHER))
        self.use_ci_job(PASSING, 0)
        rc, text, lints, reads, trees = self.measured("--lane-lint", "7", "--with", "11,11")
        self.assertEqual(rc, 1, "--with 11,11 did not refuse the conflict of PR #11: " + text)
        self.assertTrue(names_pr(text, 11), "the refusal does not name the --with PR #11: " + text)
        self.assertEqual(trees, 3, "git merge-tree ran %d times for --with 11,11, want three: the head against main, then PR #11 against main and against the head, once" % trees)
        self.assertEqual(reads, 1, "the open PRs were read %d times, want once" % reads)
        self.assertEqual(lints, 0, "the ci-job lint ran past the --with refusal: " + text)

    def test_a_closed_same_lane_pr_is_skipped_and_an_open_one_beside_it_fails(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN), state="closed")
        self.pr_writes(9, {"shared-a.txt": "lane 9\n"}, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "the open same-lane PR beside a closed one did not refuse: " + text)
        self.assertTrue(names_pr(text, 9), "the refusal does not name the open PR #9: " + text)
        self.assertFalse(names_pr(text, 8), "the refusal names the closed PR #8, which is skipped: " + text)

    def test_a_draft_same_lane_pr_is_still_open_and_its_conflict_fails(self):
        """A draft is an open PR, so the lane's list read counts it. A closed PR beside it is skipped (the case above)."""
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN), draft=True)
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a conflicting draft of this lane did not refuse: " + text)
        self.assertTrue(names_pr(text, 8), "the refusal does not name the draft PR #8: " + text)

    def test_an_unreadable_merge_tree_stops_unknown_and_no_unknown_ok_reason_lifts_it(self):
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, lane_body(OWN))
        self.tree_reply = (128, "fatal: merge-tree could not read the trees")  # exit 128: neither clean (0) nor conflict (1)
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, trees = self.measured("--lane-lint", "7")
        self.assertGreater(trees, 0, "git merge-tree was not run, so the case probes nothing")
        self.assertEqual(rc, 1, "an unreadable merge-tree passed the lane: " + text)
        self.assertEqual(pass_lines(text), [], "an unreadable merge-tree printed a PASS line: " + text)
        self.assertRegex(text, r"(?i)unknown", "an unreadable merge-tree does not stop as unknown: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past an unreadable merge-tree: " + text)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted an unreadable merge-tree: " + text)
        self.assertEqual(pass_lines(text), [], "--lint-unknown-ok printed a PASS line for an unreadable merge-tree: " + text)
        self.assertRegex(text, r"(?i)unknown", "--lint-unknown-ok does not leave the unknown stop: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past an unreadable merge-tree with a reason: " + text)

    def test_a_conflict_fail_is_never_lifted_by_an_unknown_ok_reason(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a conflict FAIL: " + text)
        self.assertTrue(names_pr(text, 8), "the refusal does not name conflicting PR #8: " + text)
        self.assertEqual(pass_lines(text), [], "a conflict FAIL printed a PASS line: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past a conflict FAIL: " + text)

    def test_with_no_other_open_pr_the_run_reads_the_list_once_and_merge_tree_only_for_the_head(self):  # the empty state
        self.use_ci_job(PASSING, 0)
        rc, text, _, reads, trees = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(pass_lines(text)), 1, text)
        self.assertEqual(reads, 1, "the open PRs were read %d times with no other PR, want once" % reads)
        self.assertEqual(trees, 1, "git merge-tree ran %d times with no other PR, want one: the head against main" % trees)

    def test_the_cost_is_one_list_read_and_two_merge_trees_for_each_checked_pr_plus_one_for_the_head(self):
        self.cost_lane()
        self.use_ci_job(PASSING, 0)
        rc, text, _, reads, trees = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 0, "the cost lane refused, so a PR that is not checked was read: " + text)
        self.assertEqual(reads, 1, "the open PRs were read %d times, want once" % reads)
        self.assertEqual(trees, 3, "git merge-tree ran %d times, want three (the head against main, then PR #8 against main and against the head): the stack pair or another session's PR was read" % trees)

    def test_with_adds_two_merge_trees_for_each_named_pr(self):
        self.cost_lane()
        self.use_ci_job(PASSING, 0)
        rc, text, lints, reads, trees = self.measured("--lane-lint", "7", "--with", "10")
        self.assertEqual(rc, 1, "--with 10 did not refuse PR #10's conflict: " + text)
        self.assertTrue(names_pr(text, 10), "the refusal does not name the --with PR #10: " + text)
        self.assertFalse(names_pr(text, 8), "the refusal names PR #8, which does not conflict: " + text)
        self.assertEqual(reads, 1, "the open PRs were read %d times, want once" % reads)
        self.assertEqual(trees, 5, "git merge-tree ran %d times with --with 10, want five (the head against main, then PR #8 and PR #10 against main and against the head)" % trees)

    def test_the_usage_text_names_the_cost_of_the_cross_measure(self):
        block = lane_lint_usage()
        self.assertIsNotNone(block, "the usage text has no merge --lane-lint entry")
        self.assertRegex(block, r"merge-tree", "the lane-lint usage does not name git merge-tree as a cost: " + block)
        self.assertRegex(block, r"(?i)(PR|pull[ -]request)[ -]list", "the lane-lint usage does not name the PR-list read as a cost: " + block)
        self.assertRegex(block, r"(?i)(two|2) [^.]*merge-trees?[^.]*per other", "the lane-lint usage does not say two merge-trees run per other PR: " + block)
        self.assertRegex(block, r"(?i)merge-tree[^.]*against main", "the lane-lint usage does not say the head's merge-tree runs against main: " + block)

    def test_a_long_open_list_costs_one_list_read_and_merge_trees_only_for_the_lane(self):  # the full-size state
        self.own_writes({"shared-a.txt": "lane 7\n"})
        head = self.head("feat")
        for n in range(100, 219):  # 119 other sessions' open PRs: none is read
            self.listing(n, head, lane_body(OTHER))
        self.pr_writes(219, {"shared-a.txt": "lane 219\n"}, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, _, reads, trees = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "the conflicting same-lane PR in a long list did not refuse: " + text)
        self.assertTrue(names_pr(text, 219), "the refusal does not name PR #219: " + text)
        self.assertFalse(names_pr(text, 150), "the refusal names another session's PR #150: " + text)
        self.assertEqual(reads, 1, "the open PRs were read %d times in a long list, want once" % reads)
        self.assertEqual(trees, 3, "git merge-tree ran %d times in a long list, want three (the head against main, then PR #219 against main and against the head)" % trees)

    def test_the_cross_measure_runs_before_the_ci_job_and_a_fail_never_runs_it(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.use_ci_job(PASSING, 0)  # the stub would pass, so only the cross-measure can stop the lint
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a conflicting same-lane PR did not refuse: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran although the cross-measure refused: " + text)

    def test_the_usage_text_says_a_pr_under_another_session_id_is_missed_unless_with_names_it(self):
        block = lane_lint_usage()
        self.assertIsNotNone(block, "the usage text has no merge --lane-lint entry")
        self.assertRegex(block, r"(?i)another session[^.]*--with|--with[^.]*another session",
                         "the lane-lint usage does not say a PR posted under another session id is not found unless --with names it: " + block)


    def unfetched_pr(self, n, body):
        """PR n whose head is a commit only the second clone holds, as a fork's head is to origin: the lane cannot fetch it. -> its sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "fork-only", "origin/main")
        tm.put(os.path.join(o, "fork-only.txt"), "not on origin\n")
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", "fork-only")
        return self.listing(n, tm.sh(o, "git", "rev-parse", "HEAD"), body)

    def assert_remedy_names_a_merge_or_a_rebase(self, text):
        """The conflict remedy holds for any base: it says to merge one head into the other, or to rebase one on the other."""
        self.assertRegex(text, r"(?i)merge[^.]*into the other", "the conflict remedy does not say to merge one head into the other: " + text)
        self.assertRegex(text, r"(?i)rebase[^.]*on the other", "the conflict remedy does not say to rebase one head on the other: " + text)

    def test_an_unreadable_head_of_a_compared_pr_stops_unknown_and_no_unknown_ok_reason_lifts_it(self):
        """A compared PR whose head cannot be read is a stop: skipping it would read as a pass."""
        self.own_writes({"own-b.txt": "lane 7\n"})
        self.unfetched_pr(8, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a compared PR whose head cannot be read passed the lane: " + text)
        self.assertEqual(pass_lines(text), [], "a compared PR whose head cannot be read printed a PASS line: " + text)
        self.assertRegex(text, r"(?i)unknown", "a compared PR whose head cannot be read does not stop as unknown: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past an unreadable compared head: " + text)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted an unreadable compared head: " + text)
        self.assertEqual(pass_lines(text), [], "--lint-unknown-ok printed a PASS line for an unreadable compared head: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past an unreadable compared head with a reason: " + text)

    def test_a_head_the_lane_cannot_fetch_stops_unknown_names_the_pr_and_never_says_run_again(self):
        self.own_writes({"own-b.txt": "lane 7\n"})
        self.unfetched_pr(8, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a head the lane cannot fetch did not stop: " + text)
        self.assertEqual(pass_lines(text), [], "a head the lane cannot fetch printed a PASS line: " + text)
        self.assertTrue(names_pr(text, 8), "the stop does not name the PR whose head could not be fetched: " + text)
        self.assertRegex(text, r"(?i)could not be fetched", "the stop does not say the head could not be fetched: " + text)
        self.assertNotRegex(text, r"(?i)run again", "the stop says to run again, which a head the lane cannot fetch does not clear: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past a head the lane cannot fetch: " + text)

    def test_with_names_the_linted_pr_itself_and_stops_before_any_read(self):
        self.use_ci_job(PASSING, 0)
        rc, text, lints, reads, trees = self.measured("--lane-lint", "7", "--with", "7")
        self.assertEqual(rc, 1, "--with 7, the linted PR itself, did not stop: " + text)
        self.assertEqual(pass_lines(text), [], "--with 7 printed a PASS line: " + text)
        self.assertEqual(self.host.pr_calls, [], "--with 7 read a PR before the parse refused it: %r" % (self.host.pr_calls,))
        self.assertEqual(reads, 0, "--with 7 read the open PRs before the parse refused it: " + text)
        self.assertEqual(trees, 0, "--with 7 ran git merge-tree before the parse refused it: " + text)
        self.assertEqual(lints, 0, "--with 7 ran the ci-job lint: " + text)

    def test_the_usage_text_says_the_pr_list_read_still_runs_with_no_other_pr(self):
        block = lane_lint_usage()
        self.assertIsNotNone(block, "the usage text has no merge --lane-lint entry")
        self.assertRegex(block, r"(?i)list read[^.]*still runs[^.]*no other PR",
                         "the lane-lint usage does not say the PR-list read still runs when there is no other PR: " + block)

    def test_the_usage_text_says_the_origin_heads_fetch_covers_every_origin_branch(self):
        block = lane_lint_usage()
        self.assertIsNotNone(block, "the usage text has no merge --lane-lint entry")
        self.assertRegex(block, r"(?i)every origin branch", "the lane-lint usage does not say the origin-heads fetch covers every origin branch: " + block)

    def test_the_usage_text_says_a_shallow_clone_runs_fetch_unshallow_once(self):
        block = lane_lint_usage()
        self.assertIsNotNone(block, "the usage text has no merge --lane-lint entry")
        self.assertRegex(block, r"(?i)shallow[^.]*fetch --unshallow[^.]*once",
                         "the lane-lint usage does not say a shallow clone runs fetch --unshallow once: " + block)

    def test_the_conflict_remedy_names_a_merge_or_a_rebase_for_a_main_base_pr(self):
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a conflicting same-lane PR did not refuse: " + text)
        self.assert_remedy_names_a_merge_or_a_rebase(text)

    def test_the_conflict_remedy_names_a_merge_or_a_rebase_for_a_release_base_pr(self):
        self.push_stable_branch()  # release is main's tip, so the lane's head holds it and the stack check passes
        self.host.base = "release"
        self.own_writes({"shared-a.txt": "lane 7\n"})
        self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a conflicting same-lane PR under a release-base PR did not refuse: " + text)
        self.assert_remedy_names_a_merge_or_a_rebase(text)

    # The main-net cases (R1-R10, step cross-measure-main-net). A pair clash counts only when both heads merge clean with main; the
    # lane head itself is checked against its base; a counted FAIL refuses before the ci-job run, so the ci-job never runs beside it.

    def test_a_stale_sibling_that_clashes_only_through_main_passes_with_a_report_line_naming_it(self):  # R1: a sibling that clashes with main but not with the lane head is stale. The lane passes, and the report names the sibling.
        sib = self.pr_writes(8, {"shared-a.txt": "sibling\n"}, lane_body(OWN))  # cut before main moves
        self.commit_on("main", {"shared-a.txt": "main\n"}, "origin/main")  # main moves on the same path after the sibling was cut
        head = self.merge_into_feat("origin/main")  # the lane head merges main, so it holds main's change
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(sib, "origin/main"), "conflict", "precondition: PR 8 does not clash with main, so it is no stale sibling")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 0, "a stale sibling that clashes only through main refused the lane: " + text)
        self.assertEqual(len(pass_lines(text)), 1, "the lane did not print one PASS line: " + text)
        report = [line for line in text.splitlines() if names_pr(line, 8)]
        self.assertTrue(report, "the PASS names no report line for the stale sibling #8: " + text)
        self.assertNotIn("FAIL", "\n".join(report), "the report line for the stale sibling #8 reads as a FAIL: " + text)

    def test_two_siblings_that_are_each_clean_with_main_and_edit_the_same_lines_fail(self):  # R2, the green control of R1
        head = self.own_writes({"shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main, so it is not the pair R2 names")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "two siblings, each clean with main, that edit the same lines did not refuse: " + text)
        self.assertTrue(names_pr(text, 8), "the refusal does not name PR #8: " + text)
        self.assertIn("shared-a.txt", text, "the refusal does not name the shared file: " + text)
        self.assertEqual(pass_lines(text), [], "the refusal printed a PASS line: " + text)

    def test_a_head_that_conflicts_with_main_with_no_sibling_fails_names_main_and_posts_nothing(self):  # R3
        self.commit_on("main", {"shared-a.txt": "main\n"}, "origin/main")
        head = self.own_writes({"shared-a.txt": "lane 7\n"})
        self.assertEqual(self.clash(head, "origin/main"), "conflict", "precondition: the head merges clean with main, so the case probes nothing")
        self.assertEqual(self.host.pulls, {}, "precondition: another PR is listed, so the case has a sibling")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a head that conflicts with main passed the lane: " + text)
        self.assert_conflict_line_names(text, "main", "the refusal")
        self.assertEqual(pass_lines(text), [], "a head that conflicts with main printed a PASS line: " + text)
        self.assertEqual(self.host.posted, [], "a head that conflicts with main posted a lane-lint comment: " + text)

    def test_a_counted_clash_exits_fail_and_the_ci_job_never_runs_beside_it(self):  # R4
        head = self.own_writes({"shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main, so the clash is not counted")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(FAILING, 1)  # the stub would FAIL, so its line shows in the refusal if it ran
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a counted clash beside a FAILING ci-job did not refuse: " + text)
        self.assertTrue(names_pr(text, 8), "the refusal does not name the clashing PR #8: " + text)
        self.assertIn("shared-a.txt", text, "the refusal does not name the clashing file: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran beside a counted clash: " + text)
        self.assertNotIn("comment narration", text, "the ci-job FAIL line is in the refusal beside a counted clash: " + text)

    def test_a_counted_clash_beside_a_passing_ci_job_still_refuses_and_no_unknown_reason_lifts_it(self):  # R5
        head = self.own_writes({"shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main, so the clash is not counted")
        self.use_ci_job(PASSING, 0)  # the stub would pass, so only the counted clash can refuse
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a counted clash beside a PASSING ci-job did not refuse: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran beside a counted clash: " + text)
        self.assertEqual(pass_lines(text), [], "a counted clash beside a PASSING ci-job printed a PASS line: " + text)
        self.assertEqual(self.host.posted, [], "a counted clash posted a lane-lint comment: " + text)
        with unittest.mock.patch.object(merge, "CI_JOB", self.write_stub(UNKNOWN, 2)):  # an unknown ci-job, which --lint-unknown-ok may lift
            rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a counted clash beside an unknown ci-job: " + text)
        self.assertEqual(lints, 0, "the unknown ci-job ran beside a counted clash: " + text)
        self.assertEqual(pass_lines(text), [], "--lint-unknown-ok printed a PASS line beside a counted clash: " + text)
        self.assertEqual(self.host.posted, [], "a counted clash beside an unknown ci-job posted a lane-lint comment: " + text)

    def test_an_integration_head_with_an_outside_pr_that_clashes_fails_names_it_and_runs_no_ci_job(self):  # R6
        self.own_writes({"shared-a.txt": "lane 7\n"})
        tip = self.pr_writes(8, {"lane-eight.txt": "lane 8\n"}, lane_body(OTHER))  # a lane tip: another session's open PR
        head = self.merge_into_feat("origin/" + branch_of(8))  # the integration head: PR 8's head is a merge's second parent
        outside = self.pr_writes(9, {"shared-a.txt": "outside\n"}, lane_body(OTHER))  # clean with main, clashes with the head
        self.assertEqual(self.second_parent(head), tip, "precondition: PR 8's head is not a parent of the head, so the head is no integration head")
        self.assertFalse(same_lane(self.host.body, self.host.pulls[9]["body"]), "precondition: PR 9 is in this lane, so it is read without --with")
        self.assertEqual(self.clash(outside, "origin/main"), "clean", "precondition: PR 9 does not merge clean with main")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the integration head does not merge clean with main")
        self.assertEqual(self.clash(head, outside), "conflict", "precondition: the integration head and PR 9 do not clash, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--with", "9")
        self.assertEqual(rc, 1, "an outside PR that clashes with an integration head passed the lane: " + text)
        self.assertTrue(names_pr(text, 9), "the refusal does not name the clashing PR #9: " + text)
        self.assertIn("shared-a.txt", text, "the refusal does not name the clashing file: " + text)
        self.assertEqual(pass_lines(text), [], "the refusal printed a PASS line: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran beside a counted clash: " + text)
        self.assertEqual(self.host.posted, [], "the refusal posted a lane-lint comment: " + text)

    def test_an_integration_head_that_conflicts_with_main_fails_and_names_main(self):  # R7, an integration head
        self.pr_writes(8, {"lane-eight.txt": "lane 8\n"}, lane_body(OTHER))  # cut before main moves, so it holds no shared-a.txt
        self.commit_on("main", {"shared-a.txt": "main\n"}, "origin/main")
        self.own_writes({"shared-a.txt": "lane 7\n"})
        head = self.merge_into_feat("origin/" + branch_of(8))
        self.assertEqual(self.second_parent(head), self.host.pulls[8]["head"]["sha"], "precondition: PR 8's head is not a parent of the head, so the head is no integration head")
        self.assertEqual(self.clash(head, "origin/main"), "conflict", "precondition: the integration head merges clean with main, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "an integration head that conflicts with main passed the lane: " + text)
        self.assert_conflict_line_names(text, "main", "the refusal")
        self.assertEqual(pass_lines(text), [], "an integration head that conflicts with main printed a PASS line: " + text)
        self.assertEqual(self.host.posted, [], "an integration head that conflicts with main posted a lane-lint comment: " + text)

    def test_a_ref_target_that_conflicts_with_main_fails_and_names_main(self):  # R7, a ref target
        self.commit_on("main", {"shared-a.txt": "main\n"}, "origin/main")
        sha = self.own_writes({"shared-a.txt": "lane 7\n"})
        self.assertEqual(self.clash(sha, "origin/main"), "conflict", "precondition: the ref target merges clean with main, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, _, _, _ = self.measured("--lane-lint", sha)
        self.assertEqual(rc, 1, "a ref target that conflicts with main passed the lane: " + text)
        self.assert_conflict_line_names(text, "main", "the refusal")
        self.assertEqual(pass_lines(text), [], "a ref target that conflicts with main printed a PASS line: " + text)

    def test_a_head_whose_base_read_is_unknown_with_no_sibling_stops_unknown_before_the_ci_job(self):  # R8, the lane head's own base read
        head = self.own_writes({"own-a.txt": "lane 7\n"})
        self.assertEqual(self.host.pulls, {}, "precondition: another PR is listed, so the case has a sibling")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the head does not merge clean with main, so its read would not come from the fault alone")
        self.fault_merge_tree("refs/remotes/origin/main", head, (128, "fatal: merge-tree could not read the trees"))  # exit 128: neither clean (0) nor conflict (1)
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertTrue(self.tree_faulted, "scope: the head's merge-tree against origin/main was not read, so the fault probes nothing")
        self.assertEqual({tuple(c[-2:]) for c in self.tree_faulted}, {("refs/remotes/origin/main", head)},
                         "scope: the fault answered a merge-tree that is not the head against origin/main")
        self.assertEqual(rc, 1, "an unreadable base read of the head passed the lane: " + text)
        self.assertEqual(pass_lines(text), [], "an unreadable base read of the head printed a PASS line: " + text)
        self.assertRegex(text, r"(?i)unknown", "an unreadable base read of the head does not stop as unknown: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past an unreadable base read of the head: " + text)

    def test_a_sibling_whose_base_read_is_unknown_beside_a_clash_stops_unknown_before_the_ci_job(self):  # R9, the other head's base read
        head = self.own_writes({"shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main, so its read would not come from the fault alone")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.fault_merge_tree("refs/remotes/origin/main", sib, (128, "fatal: merge-tree could not read the trees"))  # exit 128: neither clean (0) nor conflict (1)
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertTrue(self.tree_faulted, "scope: PR 8's merge-tree against origin/main was not read, so the fault probes nothing")
        self.assertEqual({tuple(c[-2:]) for c in self.tree_faulted}, {("refs/remotes/origin/main", sib)},
                         "scope: the fault answered a merge-tree that is not PR #8 against origin/main")
        self.assertTrue(any(c[-2:] == ["refs/remotes/origin/main", head] for c in self.tree_calls),
                        "scope: the lane head's merge-tree against origin/main did not run, so the case probes nothing")
        self.assertEqual(rc, 1, "PR #8's unreadable base read passed the lane beside a clash: " + text)
        self.assertRegex(text, r"(?i)unknown", "PR #8's unreadable base read does not stop as unknown: " + text)
        self.assertEqual(pass_lines(text), [], "PR #8's unreadable base read printed a PASS line: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past PR #8's unreadable base read: " + text)
        self.assertEqual(self.host.posted, [], "PR #8's unreadable base read posted a lane-lint comment: " + text)

    def test_a_lane_head_that_merged_a_same_lane_sibling_fails_on_a_clash_with_a_third_same_lane_pr(self):  # R10, a head that merged a same-lane sibling
        self.own_writes({"shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {"lane-eight.txt": "lane 8\n"}, lane_body(OWN))  # PR 8: a same-lane sibling, cut from main, disjoint from the head
        head = self.merge_into_feat("origin/" + branch_of(8))  # the lane head merges PR 8, so PR 8's head is its second parent
        third = self.pr_writes(9, {"shared-a.txt": "lane 9\n"}, lane_body(OWN))  # PR 9: same lane, edits the lines the head edits
        self.assertEqual(self.second_parent(head), sib, "scope: PR 8's head is not a parent of the head, so the head merged no sibling")
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertTrue(same_lane(self.host.body, self.host.pulls[9]["body"]), "precondition: PR 9 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(third, "origin/main"), "clean", "precondition: PR 9 does not merge clean with main, so the clash is not the pair the case names")
        self.assertEqual(self.clash(head, third), "conflict", "precondition: the lane head and PR 9 do not clash, so the case probes nothing")
        self.use_ci_job(PASSING, 0)  # the stub would pass, so only the counted clash can refuse
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a counted clash between the lane head and PR #9 passed the lane beside a merged sibling: " + text)
        self.assertTrue(names_pr(text, 9), "the refusal does not name the clashing PR #9: " + text)
        self.assertIn("shared-a.txt", text, "the refusal does not name the clashing file: " + text)
        self.assertEqual(pass_lines(text), [], "the refusal printed a PASS line: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran beside a counted clash: " + text)
        self.assertEqual(self.host.posted, [], "the refusal posted a lane-lint comment: " + text)

    # The wide scopes ("all" and the pre-ready "ready") drop a conflicted generated index page from a clash: CI and the merge tool rebuild it. The
    # cases call cross_measure in each wide scope, because the lane lint runs scope "lane" and never reads the drop.

    def test_a_clash_only_on_the_generated_index_passes_and_prints_the_skipped_line(self):  # the drop: a pair that conflicts only on the records page and the catalog
        pages = (merge.RECORDS_PAGE, CATALOG_PAGE)  # the two generated index pages the wide scopes skip
        head = self.own_writes({page: "lane 7\n" for page in pages})
        sib = self.pr_writes(8, {page: "lane 8\n" for page in pages}, lane_body(OTHER))  # another session's open PR: add/add on both pages
        for page in pages:
            self.assertTrue(is_generated_page(page), "precondition: %s is not a generated index page, so the case probes nothing" % page)
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertEqual(fails, "", "a clash only on the generated index %s refused in scope %s: %s" % (pages, scope, fails))
                self.assertEqual(reports, [], "a clash only on the generated index %s was reported in scope %s: %s" % (pages, scope, reports))
                self.assertEqual(stop, "", "a clash only on the generated index %s stopped in scope %s: %s" % (pages, scope, stop))
                for page in pages:
                    skipped = [line for line in printed.splitlines() if "skipped" in line and page in line]
                    self.assertTrue(skipped, "scope %s printed no skipped-pages line naming %s: %s" % (scope, page, printed))

    def test_a_mixed_clash_refuses_and_names_only_the_real_files(self):  # the keep: a real file beside a generated index page keeps the clash
        page = CATALOG_PAGE
        head = self.own_writes({page: "lane 7\n", "shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {page: "lane 8\n", "shared-a.txt": "lane 8\n"}, lane_body(OTHER))
        self.assertTrue(is_generated_page(page), "precondition: %s is not a generated index page, so the case probes nothing" % page)
        self.assertFalse(is_generated_page("shared-a.txt"), "precondition: shared-a.txt is a generated index page, so the case probes nothing")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(fails, "a clash on the real file shared-a.txt did not refuse in scope %s: %s" % (scope, printed))
                self.assertTrue(names_pr(fails, 8), "the refusal in scope %s does not name PR #8: %s" % (scope, fails))
                self.assertIn("shared-a.txt", fails, "the refusal in scope %s does not name the real file: %s" % (scope, fails))
                self.assertNotIn(page, fails, "the refusal in scope %s names the generated index page %s, which CI rebuilds: %s" % (scope, page, fails))
                self.assertEqual(stop, "", "a mixed clash stopped in scope %s: %s" % (scope, stop))

    def test_a_generated_index_page_deleted_on_one_side_and_modified_on_the_other_passes(self):  # a modify/delete conflict on a generated index page is no clash either
        page = CATALOG_PAGE
        self.push_main({page: "main\n"})  # the page is on main, so the lane head can delete it and PR 8 can change it
        self.merge_into_feat("origin/main")  # the lane head holds main's page before it deletes it
        head = self.own_writes({page: None})  # the lane head deletes the page
        sib = self.pr_writes(8, {page: "lane 8\n"}, lane_body(OTHER), start="origin/main")  # PR 8 modifies it
        self.assertTrue(is_generated_page(page), "precondition: %s is not a generated index page, so the case probes nothing" % page)
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the lane head does not merge clean with main")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertEqual(fails, "", "a generated index page deleted on one side and modified on the other refused in scope %s: %s" % (scope, fails))
                self.assertEqual(reports, [], "a generated index page deleted on one side and modified on the other was reported in scope %s: %s" % (scope, reports))
                self.assertEqual(stop, "", "a generated index page deleted on one side and modified on the other stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and page in line]
                self.assertTrue(skipped, "scope %s printed no skipped-pages line naming %s: %s" % (scope, page, printed))

    def test_a_concept_page_with_broken_markers_clashing_on_its_hand_text_still_refuses_in_the_wide_scopes(self):  # the broken-marker path: a page with no marker pair has no block to skip, so its hand text is the lane's own
        head, sib = self.concept_clash("Main's hand text.\n", "Lane 7's hand text.\n", "Lane 8's hand text.\n")  # the page has no marker pair, on main or in either edit
        self.assertNotIn(CONCEPT_BEGIN, self.merged_concept_page(head, sib), "precondition: the merged page holds a begin marker, so the case probes the block path, not the broken one")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a clash on a concept page's hand text did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a clash on a concept page's hand text stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and CONCEPT_PAGE in line]
                self.assertEqual(skipped, [], "scope %s skipped the concept page %s, whose hand text is no generated index: %s" % (scope, CONCEPT_PAGE, printed))

    def test_a_clash_only_inside_a_concept_block_still_refuses_in_the_wide_scopes(self):  # no tool rewrites a concept block, so a conflict between its markers is a clash
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN), concept_text(BLOCK_LANE7), concept_text(BLOCK_LANE8))
        inside, outside = self.conflicts_by_block(self.merged_concept_page(head, sib))
        self.assertGreater(inside, 0, "precondition: no conflict marker lies inside the block, so the case probes nothing")
        self.assertEqual(outside, 0, "precondition: %d conflict marker(s) lie outside the block, so the case probes a hand-text clash" % outside)
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a clash only inside a concept block did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a clash only inside a concept block stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and CONCEPT_PAGE in line]
                self.assertEqual(skipped, [], "scope %s skipped the concept page %s, which nothing rebuilds: %s" % (scope, CONCEPT_PAGE, printed))

    def test_a_concept_page_clash_in_its_hand_text_and_its_block_still_refuses_in_the_wide_scopes(self):  # the keep: a conflict outside the block is the lane's own hand text, so the page is no skip
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN), concept_text(BLOCK_LANE7, above=HAND_LANE7), concept_text(BLOCK_LANE8, above=HAND_LANE8))
        inside, outside = self.conflicts_by_block(self.merged_concept_page(head, sib))
        self.assertGreater(inside, 0, "precondition: no conflict marker lies inside the block, so the case probes nothing")
        self.assertGreater(outside, 0, "precondition: no conflict marker lies outside the block, so the case probes the block alone")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a clash on the concept page's hand text and block did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a clash on the concept page's hand text and block stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and CONCEPT_PAGE in line]
                self.assertEqual(skipped, [], "scope %s skipped the concept page %s, which holds a hand-text clash: %s" % (scope, CONCEPT_PAGE, printed))

    def test_a_concept_page_with_a_duplicated_begin_marker_clashing_in_its_block_still_refuses_in_the_wide_scopes(self):  # the keep: two begin markers are no one block, so the page is no skip
        def page(beta):  # a block with a second begin marker, and beta after it: the clash lies after the second marker
            return "Hand text.\n%s\n- ruling: alpha\n%s\n- ruling: %s\n%s\n" % (CONCEPT_BEGIN, CONCEPT_BEGIN, beta, CONCEPT_END)
        head, sib = self.concept_clash(page("beta"), page("lane seven"), page("lane eight"))
        merged = self.merged_concept_page(head, sib)
        self.assertEqual(merged.count(CONCEPT_BEGIN), 2, "precondition: the merged page does not hold two begin markers, so the case probes nothing")
        self.assertGreater(merged.find("<<<<<<<"), merged.rfind(CONCEPT_BEGIN), "precondition: no conflict marker lies after the second begin marker, so the case probes nothing")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a clash in a page with two begin markers did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a clash in a page with two begin markers stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and CONCEPT_PAGE in line]
                self.assertEqual(skipped, [], "scope %s skipped the concept page %s, which has two begin markers: %s" % (scope, CONCEPT_PAGE, printed))

    def test_a_concept_page_deleted_on_one_side_and_edited_on_the_other_still_refuses_in_the_wide_scopes(self):  # the keep: a delete is no conflict marker, so the page holds no block clash to skip
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN), None, concept_text(BLOCK_LANE8))  # the lane head deletes the page; PR 8 edits its block
        inside, outside = self.conflicts_by_block(self.merged_concept_page(head, sib))
        self.assertEqual(inside + outside, 0, "precondition: the merged page holds a conflict marker, so the case probes the block-only skip, not the delete")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a concept page deleted on one side and edited on the other did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a concept page deleted on one side and edited on the other stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and CONCEPT_PAGE in line]
                self.assertEqual(skipped, [], "scope %s skipped the concept page %s, which one side deletes: %s" % (scope, CONCEPT_PAGE, printed))

    def test_the_lane_lint_still_refuses_a_clash_only_inside_a_concept_block(self):  # a pin: the lane scope never skips a concept page, so its block clash is the lane's to fix
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN), concept_text(BLOCK_LANE7), concept_text(BLOCK_LANE8))
        inside, outside = self.conflicts_by_block(self.merged_concept_page(head, sib))
        self.assertGreater(inside, 0, "precondition: no conflict marker lies inside the block, so the case probes nothing")
        self.assertEqual(outside, 0, "precondition: %d conflict marker(s) lie outside the block, so the case probes a hand-text clash" % outside)
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--with", "8")
        self.assertEqual(rc, 1, "the lane lint did not refuse a clash only inside a concept block with --with 8: " + text)
        self.assertTrue(names_pr(text, 8), "the refusal does not name PR #8: " + text)
        self.assertIn(CONCEPT_PAGE, text, "the refusal does not name the concept page: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran beside the refusal: " + text)

    def test_a_concept_page_whose_merged_tree_cannot_be_read_still_refuses_in_the_wide_scopes(self):  # the keep: a page that cannot be read is a clash, never a pass
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN), concept_text(BLOCK_LANE7), concept_text(BLOCK_LANE8))
        inside, outside = self.conflicts_by_block(self.merged_concept_page(head, sib))
        self.assertGreater(inside, 0, "precondition: no conflict marker lies inside the block, so the case probes nothing")
        self.assertEqual(outside, 0, "precondition: %d conflict marker(s) lie outside the block, so the case probes a hand-text clash" % outside)
        # git names the page, but the tree it names is not in the clone, so the page cannot be read
        self.fault_merge_tree(head, sib, (1, "%s\0%s\0" % ("0" * 40, CONCEPT_PAGE)))
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a concept page whose merged tree cannot be read did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a concept page whose merged tree cannot be read stopped in scope %s: %s" % (scope, stop))

    def test_a_file_level_conflict_with_a_marker_line_in_its_block_still_refuses_in_the_wide_scopes(self):  # the keep: git keeps a file-level conflict's text with no hunk, so a marker-like line in the block is no block-only conflict
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN), None, concept_text(LITERAL_BLOCK))  # the lane head deletes the page; PR 8 types a marker-like line into its block
        merged = self.merged_concept_page(head, sib)
        self.assertIn(CONCEPT_BEGIN + "\n<<<<<<< lane eight\n", merged, "precondition: the merged page does not hold the marker-like line in its block, so the case probes nothing")
        self.assertNotIn("\n=======\n", merged, "precondition: the merged page holds a `=======` line, so it has a hunk and the case probes no file-level conflict")
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a file-level conflict with a marker-like line in its block passed in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a file-level conflict with a marker-like line in its block stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and CONCEPT_PAGE in line]
                self.assertEqual(skipped, [], "scope %s skipped the concept page %s, which holds no conflict hunk: %s" % (scope, CONCEPT_PAGE, printed))

    def test_a_mixed_clash_of_a_block_only_concept_page_and_a_real_file_names_both(self):  # nothing rebuilds the page, so it is a clash beside the real file
        real = "shared-note.txt"
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN), concept_text(BLOCK_LANE7), concept_text(BLOCK_LANE8),
                                       real=(real, "Shared note.\n", "Lane seven's note.\n", "Lane eight's note.\n"))
        inside, outside = self.conflicts_by_block(self.merged_concept_page(head, sib))
        self.assertGreater(inside, 0, "precondition: no conflict marker lies inside the block, so the page probes nothing")
        self.assertEqual(outside, 0, "precondition: %d conflict marker(s) lie outside the block, so the page probes a hand-text clash" % outside)
        self.assertIn("<<<<<<<", self.merged_file(head, sib, real), "precondition: %s does not conflict, so the case probes nothing" % real)
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a mixed clash did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(real, fails, "the refusal in scope %s does not name the real file %s: %s" % (scope, real, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s beside the real file: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a mixed clash stopped in scope %s: %s" % (scope, stop))

    def test_a_marker_like_line_in_a_fenced_block_of_hand_text_still_refuses_in_the_wide_scopes(self):  # the pin: a marker-like line in a code fence of the hand text reads as outside the block, so the page refuses today
        head, sib = self.concept_clash(concept_text(BLOCK_MAIN, above=FENCE_ABOVE), concept_text(BLOCK_LANE7, above=FENCE_ABOVE), concept_text(BLOCK_LANE8, above=FENCE_ABOVE))
        merged = self.merged_concept_page(head, sib)
        self.assertIn("```\n<<<<<<< example\n```\n", merged, "precondition: the merged page does not hold the fenced marker-like line, so the case probes nothing")
        inside, outside = self.conflicts_by_block(merged)
        self.assertGreater(inside, 0, "precondition: no conflict marker lies inside the block, so the case probes nothing")
        self.assertEqual(outside, 1, "precondition: %d conflict marker line(s) lie outside the block, not the one fenced line" % outside)
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a marker-like line in a fenced block of hand text did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn(CONCEPT_PAGE, fails, "the refusal in scope %s does not name the concept page %s: %s" % (scope, CONCEPT_PAGE, fails))
                self.assertEqual(stop, "", "a marker-like line in a fenced block of hand text stopped in scope %s: %s" % (scope, stop))
                skipped = [line for line in printed.splitlines() if "skipped" in line and CONCEPT_PAGE in line]
                self.assertEqual(skipped, [], "scope %s skipped the concept page %s, whose hand text holds a marker-like line: %s" % (scope, CONCEPT_PAGE, printed))

    def test_a_conflict_naming_no_file_still_refuses_in_the_wide_scopes(self):  # no path read is no skip: the clash stays, named "(no file name read)"
        head = self.own_writes({"shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OTHER))  # another session's open PR: the same file, edited
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main")
        self.fault_merge_tree(head, sib, (1, "%s\0" % ("0" * 40)))  # git exits 1 and its output names no conflicted path
        for scope in ("all", "ready"):
            with self.subTest(scope=scope):
                fails, reports, stop, printed = self.wide_measure(scope)
                self.assertTrue(names_pr(fails, 8), "a conflict that names no file did not refuse in scope %s: %s" % (scope, fails))
                self.assertIn("(no file name read)", fails, "the refusal in scope %s does not say that no file name was read: %s" % (scope, fails))
                self.assertEqual(stop, "", "a conflict that names no file stopped in scope %s: %s" % (scope, stop))

    def test_the_lane_lint_still_refuses_a_clash_only_on_the_records_page(self):  # a pin: the lane scope never skips a generated index page
        head = self.own_writes({merge.RECORDS_PAGE: "lane 7\n"})
        sib = self.pr_writes(8, {merge.RECORDS_PAGE: "lane 8\n"}, lane_body(OTHER))  # another session's PR, named by --with
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--with", "8")
        self.assertEqual(rc, 1, "the lane lint did not refuse a clash only on the records page with --with 8: " + text)
        self.assertTrue(names_pr(text, 8), "the refusal does not name PR #8: " + text)
        self.assertIn(merge.RECORDS_PAGE, text, "the refusal does not name the records page: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran beside the refusal: " + text)

    # The batch integration PRs (the integration rule). PR 7 is a batch integration PR when its body holds a freeze block and its branch is
    # merge.integration_branch of that block's name. A clash of its head with a same-lane PR is a report line, not a FAIL; a base conflict stays a FAIL.

    def integration_body(self):
        """The body of PR 7 on INTEGRATION_NAME: its freeze block with one frozen lane, then the session line a lane PR carries, so PR #8
        reads as a same-lane PR (same_lane)."""
        base = tm.sh(self.other, "git", "rev-parse", "origin/main")
        return lane_body(OWN, "\n".join(merge.freeze_lines(INTEGRATION_NAME, {6: base})))

    def assert_integration_scope(self):
        """Precondition: PR 7's body holds a freeze block for INTEGRATION_NAME, and PR 7 is on that batch's integration branch."""
        block = merge.parse_freeze(self.host.body)
        self.assertIsNotNone(block, "precondition: PR 7's body holds no freeze block, so the case probes a lane PR")
        self.assertEqual(block["name"], INTEGRATION_NAME, "precondition: the freeze block names another batch")
        self.assertEqual(self.host.branch, merge.integration_branch(INTEGRATION_NAME),
                         "precondition: PR 7 is not on its batch's integration branch, so it is a lane PR")

    def test_an_integration_pr_whose_head_conflicts_with_a_same_lane_pr_passes_and_reports_the_clash(self):
        """A batch integration PR does not FAIL on a clash with a same-lane PR: the lanes rebase after the merge, so the clash is one report
        line after the PASS line, naming PR #8 and its file."""
        head = self.commit_on(merge.integration_branch(INTEGRATION_NAME), {"shared-a.txt": "integration 7\n"}, "origin/main")
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.host.branch, self.host.body = merge.integration_branch(INTEGRATION_NAME), self.integration_body()
        self.assert_integration_scope()
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the integration head does not merge clean with main")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main, so the clash is not the pair the case names")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the integration head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 0, "a clash of a batch integration PR with a same-lane PR refused the lane: " + text)
        self.assertEqual(len(pass_lines(text)), 1, "the lane did not print one PASS line: " + text)
        lines = text.splitlines()
        pass_at = next(i for i, line in enumerate(lines) if line.startswith("PASS:"))
        report = [line for line in lines[pass_at + 1:] if names_pr(line, 8)]
        self.assertTrue(report, "no report line after the PASS names the clashing PR #8: " + text)
        self.assertIn("shared-a.txt", "\n".join(report), "the report line for PR #8 does not name the clashing file: " + text)
        self.assertRegex("\n".join(report), r"(?i)rebase[^\n]*after[^\n]*merge", "the report line for PR #8 does not say the lanes rebase after the merge: " + text)
        self.assertNotIn("FAIL", "\n".join(report), "the report line for PR #8 reads as a FAIL: " + text)
        self.assertEqual(lints, 1, "the ci-job lint did not run once on the passing integration PR: " + text)

    def freeze_only_body(self):
        """The body batch_build writes on an integration PR: its freeze block and nothing else, so no session line names a lane."""
        base = tm.sh(self.other, "git", "rev-parse", "origin/main")
        return "\n".join(merge.freeze_lines(INTEGRATION_NAME, {6: base})) + "\n"

    def test_a_batch_integration_pr_with_a_freeze_only_body_passes_and_reports_a_clash_with_pr_8(self):
        """Why: batch_build writes the integration PR's body as the freeze block alone. Without a session line the lane set is empty, so PR #8 is
        named by --with, and the clash is still a report line, not a FAIL, since the lanes rebase after the merge. Green on the old code."""
        head = self.commit_on(merge.integration_branch(INTEGRATION_NAME), {"shared-a.txt": "integration 7\n"}, "origin/main")
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        self.host.branch, self.host.body = merge.integration_branch(INTEGRATION_NAME), self.freeze_only_body()
        self.assert_integration_scope()
        self.assertIsNone(session_of(self.host.body), "precondition: PR 7's body names a session, so it is not the freeze-only body")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the integration head does not merge clean with main")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main, so the clash is not the pair the case names")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the integration head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7", "--with", "8")
        self.assertEqual(rc, 0, "a freeze-only batch integration PR with a clash on PR #8 refused the lane: " + text)
        self.assertEqual(len(pass_lines(text)), 1, "the lane did not print one PASS line: " + text)
        lines = text.splitlines()
        pass_at = next(i for i, line in enumerate(lines) if line.startswith("PASS:"))
        report = [line for line in lines[pass_at + 1:] if names_pr(line, 8)]
        self.assertTrue(report, "no report line after the PASS names the clashing PR #8: " + text)
        self.assertNotIn("FAIL", "\n".join(report), "the report line for PR #8 reads as a FAIL: " + text)
        self.assertRegex("\n".join(report), r"(?i)rebase[^\n]*after[^\n]*merge", "the report line for PR #8 does not say the lanes rebase after the merge: " + text)
        self.assertEqual(lints, 1, "the ci-job lint did not run once on the passing integration PR: " + text)

    def test_an_integration_pr_whose_head_conflicts_with_main_still_fails_and_names_main(self):
        """The integration rule lifts only a clash with a PR's head. A batch head that conflicts with main still FAILs, names main, and runs no ci-job."""
        head = self.commit_on(merge.integration_branch(INTEGRATION_NAME), {"shared-a.txt": "integration 7\n"}, "origin/main")
        self.commit_on("main", {"shared-a.txt": "main\n"}, "origin/main")
        self.host.branch, self.host.body = merge.integration_branch(INTEGRATION_NAME), self.integration_body()
        self.assert_integration_scope()
        self.assertEqual(self.clash(head, "origin/main"), "conflict", "precondition: the integration head merges clean with main, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertEqual(rc, 1, "a batch integration head that conflicts with main passed the lane: " + text)
        self.assert_conflict_line_names(text, "main", "the refusal")
        self.assertEqual(pass_lines(text), [], "a batch integration head that conflicts with main printed a PASS line: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past a base conflict of a batch integration head: " + text)

    def test_a_freeze_block_on_a_branch_that_is_not_its_integration_branch_is_a_lane_pr_and_fails(self):
        """A freeze block makes a PR an integration PR only on its integration branch. On any other branch it is a lane PR, so a clash
        with a same-lane PR FAILs. Each branch is a subTest; the second is another batch's branch name."""
        head = self.own_writes({"shared-a.txt": "lane 7\n"})
        sib = self.pr_writes(8, {"shared-a.txt": "lane 8\n"}, lane_body(OWN))
        tm.sh(self.other, "git", "push", "-q", "origin", "%s:refs/heads/batch-elsewhere" % head)
        self.host.body = self.integration_body()
        self.assertIsNotNone(merge.parse_freeze(self.host.body), "precondition: PR 7's body holds no freeze block, so the case probes no integration rule")
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so the case probes nothing")
        self.assertEqual(self.clash(sib, "origin/main"), "clean", "precondition: PR 8 does not merge clean with main, so the clash is not counted")
        self.assertEqual(self.clash(head, sib), "conflict", "precondition: the lane head and PR 8 do not clash, so the case probes nothing")
        self.use_ci_job(PASSING, 0)
        for branch in ("feat", "batch-elsewhere"):
            with self.subTest(branch=branch):
                self.host.branch = branch
                self.assertNotEqual(branch, merge.integration_branch(INTEGRATION_NAME), "precondition: the branch is the integration branch, so the case probes nothing")
                rc, text, lints, _, _ = self.measured("--lane-lint", "7")
                self.assertEqual(rc, 1, "a freeze block on branch %s passed as an integration PR: %s" % (branch, text))
                self.assertTrue(names_pr(text, 8), "the refusal does not name the same-lane PR #8: " + text)
                self.assertIn("shared-a.txt", text, "the refusal does not name the clashing file: " + text)
                self.assertRegex(text, r"FAIL", "the refusal does not read as a FAIL: " + text)
                self.assertEqual(pass_lines(text), [], "a lane PR on branch %s printed a PASS line: %s" % (branch, text))
                self.assertEqual(lints, 0, "the ci-job lint ran past the FAIL on branch %s: %s" % (branch, text))

    REFUSED = (1, "fatal: the remote end hung up unexpectedly")  # a failed fetch that is no lock loss

    def script_all_refs_fetch(self, replies):
        """script_git (test_merge.Env) on each fetch of every branch head, the refspec fetch_branch_heads runs."""
        return self.script_git(lambda words: words[:2] == ["fetch", "-q"] and "+refs/heads/*:refs/remotes/origin/*" in words, replies)

    def own_lane_with_one_more_pr(self):
        """The lane's head and PR 8 of the same lane: the cross-measure picks PR 8, so it fetches every branch head."""
        self.own_writes({"own-b.txt": "lane 7\n"})
        self.pr_writes(8, {"elsewhere.txt": "lane 8\n"}, lane_body(OWN))
        self.assertTrue(same_lane(self.host.body, self.host.pulls[8]["body"]), "precondition: PR 8 is not in this lane, so no fetch of every branch head runs")
        self.use_ci_job(PASSING, 0)

    def test_a_ref_lock_loss_on_the_fetch_of_every_branch_head_is_retried_once_and_the_lint_goes_on(self):
        """The cross-measure's fetch of every branch head loses the ref lock to another lint's fetch. That one error is retried once,
        and the lint goes on to its ci-job run."""
        self.own_lane_with_one_more_pr()
        fetches = self.script_all_refs_fetch([tm.LOCK_LOSS, None])
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertGreaterEqual(len(fetches), 1, "precondition: the fetch of every branch head never ran, so the lock loss was not injected: " + text)
        self.assertEqual(rc, 0, "a lock loss on the fetch of every branch head refused the lane instead of a retry: " + text)
        self.assertEqual(len(pass_lines(text)), 1, "the lane did not pass after the retry: " + text)
        self.assertEqual(lints, 1, "the ci-job lint did not run once after the retry: " + text)
        self.assertEqual(len(fetches), 2, "the fetch of every branch head ran %d time(s) after one lock loss, want 2: the loss was not retried once" % len(fetches))

    def test_a_fetch_of_every_branch_head_that_fails_for_another_reason_is_not_retried_and_the_lane_stops_unknown(self):  # the control
        self.own_lane_with_one_more_pr()
        fetches = self.script_all_refs_fetch([self.REFUSED, None])
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertGreaterEqual(len(fetches), 1, "precondition: the fetch of every branch head never ran, so the failure was not injected: " + text)
        self.assertEqual(len(fetches), 1, "a fetch of every branch head that failed for another reason was retried: %d fetches" % len(fetches))
        self.assertEqual(rc, 1, "a fetch failure that is no lock loss did not stop the lane: " + text)
        self.assertEqual(pass_lines(text), [], "a fetch failure that is no lock loss printed a PASS line: " + text)
        self.assertRegex(text, r"(?i)unknown", "a fetch failure that is no lock loss does not stop as unknown: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past a failed fetch of every branch head: " + text)

    def test_a_ref_lock_loss_on_every_try_of_the_fetch_of_every_branch_head_stops_unknown_after_one_retry(self):
        self.own_lane_with_one_more_pr()
        fetches = self.script_all_refs_fetch([tm.LOCK_LOSS, tm.LOCK_LOSS])
        rc, text, lints, _, _ = self.measured("--lane-lint", "7")
        self.assertGreaterEqual(len(fetches), 1, "precondition: the fetch of every branch head never ran, so the lock loss was not injected: " + text)
        self.assertEqual(len(fetches), 2, "the fetch of every branch head ran %d time(s) against two lock losses, want 2: one retry, then a stop" % len(fetches))
        self.assertEqual(rc, 1, "two lock losses on the fetch of every branch head did not stop the lane: " + text)
        self.assertEqual(pass_lines(text), [], "two lock losses on the fetch of every branch head printed a PASS line: " + text)
        self.assertRegex(text, r"(?i)unknown", "two lock losses on the fetch of every branch head do not stop as unknown: " + text)
        self.assertEqual(lints, 0, "the ci-job lint ran past two lock losses on the fetch of every branch head: " + text)


REPO = os.path.dirname(HERE)
CHECKS_YML = os.path.join(REPO, ".github", "workflows", "checks.yml")  # read at test time; no expectation comes from a copy of it
FLOOR_CHECK = "lint/check_python_floor.py"  # the script the floor check runs, and the file the suite reads: a lint tree lacked it in the incident
LINT_TREE_FILE_TEXT = "# a file the head's tree holds and the lint tree is made without\n"  # the body of a file the LintTreeFileMain cases push; the lint never reads it

class RunFolderSweep(unittest.TestCase):
    def test_an_old_sibling_run_folder_goes_and_a_new_one_stays(self):
        root = os.path.join(RUN_FOLDER, "sweep-root")
        os.makedirs(root)
        old = os.path.join(root, "4242-" + uuid.uuid4().hex)
        new = os.path.join(root, "4343-" + uuid.uuid4().hex)
        os.makedirs(old)
        os.makedirs(new)
        two_days_ago = time.time() - 2 * 24 * 60 * 60
        os.utime(old, (two_days_ago, two_days_ago))
        own = _test_temp.run_folder(root)
        self.assertFalse(os.path.exists(old), "the sweep kept a run folder two days old")
        self.assertTrue(os.path.isdir(new), "the sweep removed a run folder made now")
        self.assertTrue(os.path.isdir(own))


class LaneLintRepoDir(tm.RepoDirRuns, LaneFixture):
    """`merge --lane-lint` with -C PATH or --repo-dir PATH lints the named checkout's pull request. Its worktree is cut from that checkout at
    its head, and the pull request is read through a host in that checkout. The stub logs the head it linted, so a case reads which head that was."""

    def setUp(self):
        super().setUp()
        self.b_co, self.b_other = tm.second_checkout(os.path.join(self.t, "mailaudit"))
        self.assertNotEqual(self.head("feat"), self.b_feat(), "fixture: both checkouts' feat heads are the same")

    def b_feat(self):
        return tm.sh(self.b_co, "git", "ls-remote", "origin", "refs/heads/feat").split("\t")[0]

    def b_main(self):
        """The base tip on the second checkout's own origin, which is not the first checkout's."""
        return tm.sh(self.b_co, "git", "ls-remote", "origin", "refs/heads/main").split("\t")[0]

    def test_without_the_flag_the_lint_cuts_its_worktree_from_the_process_directory(self):
        """A control: with no flag, the process directory is the checkout, and its head is the one linted."""
        self.use_ci_job(PASSING, 0)
        if os.path.exists(self.log):
            os.remove(self.log)
        rc, out, seen = self.run_from(self.b_co, ["--lane-lint", "7"])
        self.assertEqual(rc, 0, out)
        self.assertEqual([merge_parents(self.b_co, c["head"]) for c in self.lint_calls()], [[self.b_main(), self.b_feat()]],
                         "the lint did not run on the merge of main and the process directory's head")

    def test_the_lint_cuts_its_worktree_from_the_named_checkout_at_its_head(self):
        self.use_ci_job(PASSING, 0)
        for argv in self.spellings("--lane-lint", "7"):
            with self.subTest(spelling=argv[0]):
                self.forget_saved_passes(self.b_co)
                if os.path.exists(self.log):
                    os.remove(self.log)
                rc, out, seen = self.run_from(self.co, argv)
                self.assertEqual(rc, 0, out)
                self.assertEqual([merge_parents(self.b_co, c["head"]) for c in self.lint_calls()], [[self.b_main(), self.b_feat()]],
                                 "the lint did not run on the merge of main and the named checkout's pull request head")

    def test_the_lint_reads_the_pull_request_through_a_host_in_the_named_checkout(self):
        self.use_ci_job(PASSING, 0)
        for argv in self.spellings("--lane-lint", "7"):
            with self.subTest(spelling=argv[0]):
                rc, out, seen = self.run_from(self.co, argv, tree=True)  # the read comes before the worktree: the stop ends the run there
                self.assertTrue(seen["hosts"], "the lane lint built no host, so it did not read the named checkout: " + out)
                cwd = seen["hosts"][0].built_with.get("cwd")
                self.assertEqual(cwd, self.b_co, "the lane lint's pull request read ran in %r, not the named checkout" % (cwd,))


class DraftRun(LaneFixture):
    """`merge --lane-lint <pr>` reads the draft's touched-tests run at the lane's live head (decision lanes-run-no-full-ci-job; workflow
    lane-touched-tests.yml). A failed `run (windows-latest)` or `run (macos-latest)` row refuses the lane and names its link. A row not yet
    finished, or no touched row on the head, is unknown: refused, and lifted only by --lint-unknown-ok. A run on an older head is never read
    for the live one. A ref or commit target reads nothing. Each case scripts the rows of each head in self.host.draft_rows (FakeHost's
    default is a pass, so the other cases keep their lane). The cases read the scripted rows through the real Host judge (tm.DraftRunReads)."""

    def run_case(self, rows, *argv):
        """Runs merge on argv in the lane checkout with `rows` as each head's draft rows (None: no rows scripted, a pass). Clears the reads and the
        lint's log first, so each run reads alone. -> (rc, stdout and stderr together)."""
        self.host.draft_rows, self.host.draft_reads = rows, []
        if os.path.exists(self.log):
            os.remove(self.log)
        return self.run_lane(*argv)

    def refused_by_failed_run(self, name):
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        rows = {head: [tm.draft_row("touched"), tm.draft_row(name, "failure", job=2)]}
        rc, out = self.run_case(rows, "--lane-lint", "7")
        self.assertEqual(tm.check_run_reads(self.host.draft_reads), [head], "the lint did not read the draft's runs of the live head for a %s failure:\n%s" % (name, out))
        self.assertEqual(rc, 1, "a failed %s run on the live head did not refuse the lane (exit %s):\n%s" % (name, rc, out))
        self.assertIn(tm.job_link(tm.DRAFT_RUN, 2), out, "the refusal of a failed %s run does not name its link:\n%s" % (name, out))
        self.assertEqual(self.lint_calls(), [], "the lint ran past a failed %s run:\n%s" % (name, out))
        self.assertEqual(pass_lines(out), [], "a lane with a failed %s run printed a PASS line:\n%s" % (name, out))

    def test_a_failed_windows_run_on_the_live_head_refuses_the_lane_and_names_its_link(self):
        self.refused_by_failed_run("run (windows-latest)")

    def test_a_failed_macos_run_on_the_live_head_refuses_the_lane_and_names_its_link(self):
        self.refused_by_failed_run("run (macos-latest)")

    def test_a_draft_whose_touched_job_passed_and_that_ran_no_test_job_passes_on_one_read_of_its_head(self):
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        rc, out = self.run_case({head: [tm.draft_row("touched")]}, "--lane-lint", "7")
        self.assertEqual(self.host.draft_reads, [f"commits/{head}/check-runs"], "the lint did not read the live head's check runs once, and no status:\n" + out)
        self.assertEqual(rc, 0, "a draft with a passed touched job and no test job was refused (exit %s):\n%s" % (rc, out))
        self.assertEqual(len(pass_lines(out)), 1, out)

    def test_test_job_rows_that_passed_or_skipped_do_not_refuse_the_lane(self):
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        for name, conclusion in (("run (windows-latest)", "success"), ("run (macos-latest)", "skipped")):
            with self.subTest(job=name, conclusion=conclusion):
                rc, out = self.run_case({head: [tm.draft_row("touched"), tm.draft_row(name, conclusion, job=2)]}, "--lane-lint", "7")
                self.assertEqual(tm.check_run_reads(self.host.draft_reads), [head], "the lint did not read the live head's draft runs:\n" + out)
                self.assertEqual(rc, 0, "a %s %s row refused the lane (exit %s):\n%s" % (name, conclusion, rc, out))
                self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_draft_run_not_yet_finished_waits_and_is_lifted_only_by_a_reason(self):
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        cases = (("touched", [tm.draft_row("touched", status="in_progress")]),
                 ("run (windows-latest)", [tm.draft_row("touched"), tm.draft_row("run (windows-latest)", status="in_progress", job=2)]))
        for name, head_rows in cases:
            with self.subTest(job=name):
                self.forget_saved_passes()
                rc, out = self.run_case({head: head_rows}, "--lane-lint", "7")
                self.assertEqual(tm.check_run_reads(self.host.draft_reads), [head], "the lint did not read the live head's draft runs for an unfinished %s:\n%s" % (name, out))
                self.assertEqual(rc, 1, "an unfinished %s did not refuse the lane (exit %s):\n%s" % (name, rc, out))
                self.assertNotIn("FAILs:", out, "an unfinished %s was read as a failed lint:\n%s" % (name, out))
                self.assertIn(name, out, "the refusal does not name the unfinished %s:\n%s" % (name, out))
                self.assertIn("--lint-unknown-ok", out, "the refusal of an unfinished %s cannot be lifted by name:\n%s" % (name, out))
                self.assertEqual(self.lint_calls(), [], "the lint ran past an unfinished %s:\n%s" % (name, out))
                rc, out = self.run_case({head: head_rows}, "--lane-lint", "7", "--lint-unknown-ok", "the windows run is still going")
                self.assertEqual(rc, 0, "a reason did not lift an unfinished %s (exit %s):\n%s" % (name, rc, out))
                self.assertIn("the windows run is still going", out, "the reason that lifted an unfinished %s is not logged:\n%s" % (name, out))
                self.assertEqual(len(self.lint_calls()), 1, "the lint did not run once after an unfinished %s was lifted:\n%s" % (name, out))

    def test_no_touched_row_on_the_live_head_is_unknown_and_is_lifted_only_by_a_reason(self):
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        cases = (("no rows on the head", {}),
                 ("a run row and no touched row", {head: [tm.draft_row("run (windows-latest)", job=2)]}))
        for label, rows in cases:
            with self.subTest(case=label):
                rc, out = self.run_case(rows, "--lane-lint", "7")
                self.assertEqual(tm.check_run_reads(self.host.draft_reads), [head], "the lint did not read the live head's draft runs (%s):\n%s" % (label, out))
                self.assertEqual(rc, 1, "%s did not refuse the lane (exit %s):\n%s" % (label, rc, out))
                self.assertNotIn("FAILs:", out, "%s was read as a failed lint:\n%s" % (label, out))
                self.assertIn("--lint-unknown-ok", out, "%s cannot be lifted by name:\n%s" % (label, out))
                self.assertEqual(self.lint_calls(), [], "the lint ran past %s:\n%s" % (label, out))
                rc, out = self.run_case(rows, "--lane-lint", "7", "--lint-unknown-ok", "no touched row yet")
                self.assertEqual(rc, 0, "a reason did not lift %s (exit %s):\n%s" % (label, rc, out))

    def stale_head_case(self, old_rows):
        """The lane's head moves after its draft run was judged: the old head has `old_rows`, the live head has none. -> (rc, output)."""
        self.use_ci_job(PASSING, 0)
        old = self.head("feat")
        self.competitor_push()
        new = self.head("feat")
        self.assertNotEqual(new, old, "setup: the push did not move the lane's head")
        rc, out = self.run_case({old: old_rows}, "--lane-lint", "7")
        self.assertEqual(tm.check_run_reads(self.host.draft_reads), [new], "the lint read the draft's runs of the old head, not the live head:\n" + out)
        self.assertNotIn(tm.job_link(tm.DRAFT_RUN, 2), out, "the lint named a run of the old head for the live head:\n" + out)
        self.assertEqual(rc, 1, "a run on an older head counted for the live head (exit %s):\n%s" % (rc, out))
        self.assertNotIn("FAILs:", out, "a run on an older head was read as a failed lint for the live head:\n" + out)
        self.assertIn("--lint-unknown-ok", out, "the live head's missing run cannot be lifted by name:\n" + out)
        self.assertEqual(self.lint_calls(), [], "the lint ran past a live head with no draft run:\n" + out)
        return rc, out

    def test_a_green_run_on_an_older_head_is_not_read_for_the_live_head(self):
        self.stale_head_case([tm.draft_row("touched"), tm.draft_row("run (windows-latest)", job=2)])

    def test_a_red_run_on_an_older_head_is_not_read_for_the_live_head(self):
        self.stale_head_case([tm.draft_row("touched"), tm.draft_row("run (windows-latest)", "failure", job=2)])

    def test_a_ref_target_reads_no_draft_run_so_a_failed_run_on_its_sha_does_not_refuse(self):  # control: green on the old code
        self.use_ci_job(PASSING, 0)
        sha = self.head("feat")
        rc, out = self.run_case({sha: [tm.draft_row("touched"), tm.draft_row("run (windows-latest)", "failure", job=2)]}, "--lane-lint", sha)
        self.assertEqual(self.host.draft_reads, [], "a ref target read the draft's runs:\n" + out)
        self.assertEqual(rc, 0, "a ref target refused on a failed draft run it does not read (exit %s):\n%s" % (rc, out))

    def real_host_run(self, rows, *argv):
        """-> (rc, output) of merge with the real Host, which reads the head's check runs through the gh shim. The shim answers `rows` for every
        read, so a head of more than one page serves the same rows on each page. Run outside the cloud, as LintPostsPassComment runs its real-host cases."""
        tm.install_gh_shim(self)
        tm.GhHalf.set(self, checks_seq=[rows])
        with self.cloud(CLAUDE_CODE_REMOTE=None):
            rc, out = self.run_merge(*argv, host=merge.Host())
        return rc, out

    def test_a_real_host_reads_a_failed_windows_run_on_page_two_of_the_head_rows(self):
        head = self.head("feat")
        link = tm.job_link(tm.DRAFT_RUN, 2)
        rows = [("touched", "pass", "")] + [("lint-%d" % k, "pass", "") for k in range(100)] + [("run (windows-latest)", "fail", link)]
        self.use_ci_job(PASSING, 0)
        rc, out = self.real_host_run(rows, "--lane-lint", "7")
        calls = tm.GhHalf.calls(self).splitlines()
        self.assertTrue(any(line.startswith(f"GET commits/{head}/check-runs") and "page=2" in line for line in calls),
                        "the lint did not read page 2 of the live head's check runs:\n" + "\n".join(calls))
        self.assertEqual(rc, 1, "a failed windows run on page 2 did not refuse the lane (exit %s):\n%s" % (rc, out))
        self.assertIn(link, out, "the refusal does not name the failed run's link:\n" + out)

    def test_a_real_host_passes_the_same_rows_when_the_windows_run_passed(self):  # control: green on the old code
        self.head("feat")
        rows = [("touched", "pass", "")] + [("lint-%d" % k, "pass", "") for k in range(100)] + [("run (windows-latest)", "pass", tm.job_link(tm.DRAFT_RUN, 2))]
        self.use_ci_job(PASSING, 0)
        rc, out = self.real_host_run(rows, "--lane-lint", "7")
        self.assertEqual(rc, 0, "a passed windows run on page 2 refused the lane (exit %s):\n%s" % (rc, out))
        self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_skipped_touched_row_with_no_test_rows_is_unknown_and_is_lifted_only_by_a_reason(self):
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        rows = {head: [tm.draft_row("touched", "skipped")]}
        rc, out = self.run_case(rows, "--lane-lint", "7")
        self.assertEqual(tm.check_run_reads(self.host.draft_reads), [head], "the lint did not read the live head's draft runs:\n" + out)
        self.assertEqual(rc, 1, "a lane whose touched job was skipped, as a ready lane's is, passed the lint with no proof a touched test ran (exit %s):\n%s" % (rc, out))
        self.assertNotIn("FAILs:", out, "a skipped touched job was read as a failed lint:\n" + out)
        self.assertIn("--lint-unknown-ok", out, "the refusal of a skipped touched job cannot be lifted by name:\n" + out)
        self.assertEqual(self.lint_calls(), [], "the lint ran past a skipped touched job:\n" + out)
        rc, out = self.run_case(rows, "--lane-lint", "7", "--lint-unknown-ok", "the skipped touched job is accepted")
        self.assertEqual(rc, 0, "a reason did not lift a skipped touched job (exit %s):\n%s" % (rc, out))
        self.assertIn("the skipped touched job is accepted", out, "the reason that lifted a skipped touched job is not logged:\n" + out)

    def test_a_batch_integration_pr_reads_no_draft_run_and_its_queued_or_missing_touched_row_does_not_refuse_it(self):
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        branch = merge.integration_branch("nightly")
        tm.sh(self.other, "git", "fetch", "-q", "origin")
        tm.sh(self.other, "git", "push", "-q", "origin", "%s:refs/heads/%s" % (head, branch))
        base = tm.sh(self.other, "git", "rev-parse", "origin/main")
        self.host.branch, self.host.body = branch, "\n".join(merge.freeze_lines("nightly", {6: base})) + "\n"
        self.assertTrue(merge.is_integration_pr({"branch": self.host.branch, "body": self.host.body}),
                        "precondition: PR 7 is not a batch integration PR, so the case probes a lane PR")
        cases = (("its touched job queued", [tm.draft_row("touched", status="queued")]), ("no rows on the head", []))
        for label, head_rows in cases:
            with self.subTest(case=label):
                rc, out = self.run_case({head: head_rows}, "--lane-lint", "7")
                self.assertEqual(self.host.draft_reads, [], "the lint read the draft runs of a batch integration PR's head (%s):\n%s" % (label, out))
                self.assertEqual(rc, 0, "a batch integration PR with %s was refused (exit %s):\n%s" % (label, rc, out))
                self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_failed_windows_or_macos_run_is_not_lifted_by_a_reason_and_is_named_as_a_failure(self):  # control: green on the old code
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        for name, job in (("run (windows-latest)", 2), ("run (macos-latest)", 3)):
            with self.subTest(job=name):
                rows = {head: [tm.draft_row("touched"), tm.draft_row(name, "failure", job=job)]}
                rc, out = self.run_case(rows, "--lane-lint", "7", "--lint-unknown-ok", "the run is still going")
                self.assertEqual(rc, 1, "a reason lifted a failed %s run (exit %s):\n%s" % (name, rc, out))
                self.assertIn("FAILs:", out, "the refusal of a failed %s run does not read as a FAIL:\n%s" % (name, out))
                self.assertIn(tm.job_link(tm.DRAFT_RUN, job), out, "the refusal of a failed %s run does not name its link:\n%s" % (name, out))
                self.assertNotIn("is unknown", out, "a failed %s run was refused as unknown:\n%s" % (name, out))
                self.assertNotIn("not finished", out, "a failed %s run was refused as unfinished:\n%s" % (name, out))
                self.assertEqual(self.lint_calls(), [], "the lint ran past a failed %s run:\n%s" % (name, out))
                self.assertEqual(pass_lines(out), [], "a lane with a failed %s run printed a PASS line:\n%s" % (name, out))

    def test_a_rerun_of_a_test_job_is_judged_by_its_newest_row_in_either_order(self):  # control: green on the old code
        self.use_ci_job(PASSING, 0)
        head = self.head("feat")
        failed_older, passed_newer = tm.draft_row("run (windows-latest)", "failure", job=2), tm.draft_row("run (windows-latest)", job=5)
        passed_older, failed_newer = tm.draft_row("run (windows-latest)", job=2), tm.draft_row("run (windows-latest)", "failure", job=5)
        cases = (("older failed, newer passed", (failed_older, passed_newer), 0),
                 ("older passed, newer failed", (passed_older, failed_newer), 1))
        for label, pair, want_rc in cases:
            for order in (pair, pair[::-1]):  # each pair in both list orders: a mutant that takes the first listed row fails one of them
                with self.subTest(case=label, listed=[r["id"] for r in order]):
                    rows = {head: [tm.draft_row("touched"), *order]}
                    rc, out = self.run_case(rows, "--lane-lint", "7")
                    self.assertEqual(rc, want_rc, "a re-run (%s) gave exit %s, want %s:\n%s" % (label, rc, want_rc, out))


class DraftRunJobNames(unittest.TestCase):
    """The job names the draft judge reads (merge.Host.DRAFT_TOUCHED, merge.Host.DRAFT_TEST_JOB) match the jobs of lane-touched-tests.yml. A renamed job
    leaves the judge no row to read, so a red run is skipped or a lane waits with no end. The workflow is read with workflow_steps, the one step parser,
    and the selector's OS names with ast. The pin passes when each test job the selector names, and the Linux leg, is one the judge reads."""

    ROOT = os.path.dirname(HERE)
    # The run job's name: the matrix entry's own name when it has one (a Linux shard's), else its os. A Linux shard's name
    # carries its shard, so the judge reads each shard's check run under its own name.
    NAME_EXPR = "${{ matrix.name || matrix.os }}"
    LINUX_SHARD_NAMES = ("ubuntu-latest, shard 1 of 2", "ubuntu-latest, shard 2 of 2")

    def read_workflow(self):
        with open(os.path.join(self.ROOT, ".github", "workflows", "lane-touched-tests.yml"), encoding="utf-8") as f:
            return f.read()

    def check_run_name(self, block, job):
        """The name GitHub gives a job's check run: its `name:` line when it has one, else the job's id."""
        m = re.search(r"^    name:[ \t]*(.*?)[ \t]*$", block, re.M)
        return m.group(1) if m else job

    def test_the_touched_job_is_the_check_run_the_judge_reads(self):
        block = job_block(self.read_workflow(), "touched")
        self.assertIsNotNone(block, "lane-touched-tests.yml has no `touched` job, so the judge reads no touched row")
        self.assertEqual(self.check_run_name(block, "touched"), merge.Host.DRAFT_TOUCHED,
                         "the touched job's check run is not named the judge's DRAFT_TOUCHED")

    def test_each_test_job_the_selector_names_and_the_linux_leg_is_one_the_judge_matches(self):
        block = job_block(self.read_workflow(), "run")
        self.assertIsNotNone(block, "lane-touched-tests.yml has no `run` job, so the judge reads no test row")
        template = self.check_run_name(block, "run")
        self.assertIn(self.NAME_EXPR, template, "the test job's name is not built from matrix.name or matrix.os: %r" % template)
        with open(os.path.join(self.ROOT, ".github", "scripts", "touched-tests.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        oses = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.endswith("-latest")}
        self.assertTrue({"windows-latest", "macos-latest"} <= oses, "the selector names no windows or macos matrix entry: %s" % sorted(oses))
        # The draft run's Linux leg is a test job the judge reads, so its ubuntu-latest row must match DRAFT_TEST_JOB too.
        for os_name in sorted(oses | {"ubuntu-latest"}):
            shown = template.replace(self.NAME_EXPR, os_name)
            with self.subTest(os=os_name):
                self.assertIsNotNone(merge.Host.DRAFT_TEST_JOB.match(shown),
                                     "the judge reads no test job named %r, so a red %s run is skipped" % (shown, os_name))

    def test_each_linux_shard_name_is_one_the_judge_matches_under_its_own_name(self):
        block = job_block(self.read_workflow(), "run")
        self.assertIsNotNone(block, "lane-touched-tests.yml has no `run` job, so the judge reads no test row")
        template = self.check_run_name(block, "run")
        for shard in self.LINUX_SHARD_NAMES:
            shown = template.replace(self.NAME_EXPR, shard)
            with self.subTest(shard=shard):
                self.assertIn(shard, shown, "the run job's name does not carry the Linux shard %r, so both shards would share one name: %r" % (shard, shown))
                self.assertIsNotNone(merge.Host.DRAFT_TEST_JOB.match(shown),
                                     "the judge reads no test job named %r, so a red %s shard is skipped" % (shown, shard))











GIB = 2 ** 30  # shutil.disk_usage counts bytes; the guard's floor counts GB of 2**30 bytes
DISK_GIB = 926  # the drive the cases read, unless a case names another size
REFUSE_GIB = 3.0  # free on DISK_GIB: under the floor of 5 GiB


def full_floor_gib(total_gib):
    """The guard's full floor on a drive of `total_gib` GiB: free space under min(LOAD_FULL_DISK_SHARE percent of the total, LOAD_FULL_DISK_GB) is full."""
    return min(total_gib * guard.LOAD_FULL_DISK_SHARE / 100.0, guard.LOAD_FULL_DISK_GB)


class LaneLintDiskFloor(LaneFixture):
    """`merge --lane-lint` on a drive under the guard's full floor. The refusal comes before any worktree is made, in a cloud session and in a
    local one, and it names the full sweep of the lane's checkout. The reading is shutil.disk_usage, the reader the guard and the janitor use."""

    def setUp(self):
        super().setUp()
        floor = unittest.mock.patch.object(merge, "refuse_full_disk", REAL_REFUSE_FULL_DISK)  # these cases test the floor: setUpModule's stand-in is put back here
        floor.start()
        self.addCleanup(floor.stop)

    @contextlib.contextmanager
    def disk_reading(self, free_gib=None, total_gib=DISK_GIB, error=None, tmp=None):
        """Patch shutil.disk_usage for every path: `free_gib` free of `total_gib` GiB, or `error` raised on each read. `tmp` = (folder, free_gib)
        gives a path under `folder` its own reading, the drive the temp folder sits on; every other path reads `free_gib`."""
        def usage(free):
            return types.SimpleNamespace(total=int(total_gib * GIB), used=int((total_gib - free) * GIB), free=int(free * GIB))
        def reading(path):
            if tmp is not None and self.under(path, tmp[0]):
                return usage(tmp[1])
            return usage(free_gib)
        if error is not None:
            patch = unittest.mock.patch.object(shutil, "disk_usage", side_effect=error)
        else:
            patch = unittest.mock.patch.object(shutil, "disk_usage", side_effect=reading)
        with patch:
            yield

    @contextlib.contextmanager
    def worktree_adds(self):
        """Record each `git worktree add` that merge runs inside the block. -> the list, filled with each call's argv after `git`."""
        adds = []
        real = merge.git  # Env.setUp's wrapper: the spy chains on it
        def git(cwd, *a, **k):
            if a[:2] == ("worktree", "add"):
                adds.append(a)
            return real(cwd, *a, **k)
        with unittest.mock.patch.object(merge, "git", git):
            yield adds

    def refusal_run(self, cloud, free_gib, total_gib=DISK_GIB, floor=None):
        """`merge 7 --lane-lint` with `free_gib` free on a `total_gib` drive, the lint stubbed to PASS. `floor` is the full floor the
        case reads against, GiB; None reads the guard's live constants. -> (rc, output, worktree adds)."""
        floor = full_floor_gib(total_gib) if floor is None else floor
        self.assertLess(free_gib, floor, "the case reads %s GiB, not under the full floor of %s GiB; it proves nothing" % (free_gib, floor))
        self.use_ci_job(PASSING, 0)
        with self.disk_reading(free_gib=free_gib, total_gib=total_gib), self.worktree_adds() as adds:
            rc, text = self.run_lane("--lane-lint", "7", cloud=cloud)
        return rc, text, adds

    def assert_refused_before_any_tree(self, rc, text, adds, free_gib, total_gib=DISK_GIB, floor=None):
        floor = full_floor_gib(total_gib) if floor is None else floor
        self.assertEqual(rc, 1, "the lane lint went ahead with %s GiB free of %d GiB, under the full floor of %s GiB: %s"
                         % (free_gib, total_gib, floor, text))
        self.assertRegex(text, r"(?i)\bdisk\b", "the disk refusal does not name the disk: " + text)
        self.assertEqual(adds, [], "the refused lane lint made a worktree before it refused: %r" % (adds,))
        self.assertEqual(self.lint_calls(), [], "the refused lane lint ran the lint anyway: " + text)

    def test_a_full_disk_refuses_a_cloud_lane_lint_before_any_worktree(self):
        rc, text, adds = self.refusal_run(cloud=True, free_gib=REFUSE_GIB)
        self.assert_refused_before_any_tree(rc, text, adds, REFUSE_GIB)

    def test_a_full_disk_refuses_a_local_lane_lint_before_any_worktree(self):
        rc, text, adds = self.refusal_run(cloud=False, free_gib=REFUSE_GIB)
        self.assert_refused_before_any_tree(rc, text, adds, REFUSE_GIB)

    def test_the_full_disk_refusal_names_the_full_sweep_of_this_checkout(self):
        _, text, _ = self.refusal_run(cloud=True, free_gib=REFUSE_GIB)
        match = re.search(r"sweep\.py --root (\S+) --confirm", text)
        self.assertIsNotNone(match, "the disk refusal names no full sweep, `sweep.py --root <repo> --confirm`: " + text)
        self.assertEqual(match.group(1), self.co, "the sweep the refusal names is for %s, not this checkout" % match.group(1))

    def test_a_small_drive_refuses_under_its_fifteen_percent_share(self):
        """On a 30 GiB drive the floor is the 15% share, 4.5 GiB, which is the smaller term (the 5 GiB cap is larger): 4.0 GiB free is full."""
        rc, text, adds = self.refusal_run(cloud=True, free_gib=4.0, total_gib=30, floor=4.5)
        self.assert_refused_before_any_tree(rc, text, adds, 4.0, total_gib=30, floor=4.5)

    def test_fifty_gib_free_goes_ahead_in_a_cloud_and_a_local_session(self):  # the control
        self.use_ci_job(PASSING, 0)
        for cloud in (True, False):
            with self.subTest(cloud=cloud), self.disk_reading(free_gib=50):
                self.forget_saved_passes()
                rc, out = self.lint_run("--lane-lint", "7", cloud=cloud)
                self.assertEqual(rc, 0, "50 GiB free on a %d GiB drive was refused: %s" % (DISK_GIB, out))
                self.assertEqual(len(pass_lines(out)), 1, out)

    def test_four_point_eight_gib_free_on_a_thirty_gib_drive_goes_ahead_because_the_share_is_the_smaller_term(self):  # the control of the share case
        self.assertGreater(4.8, 4.5, "the control reads under the 15% share of 30 GiB, 4.5 GiB; it proves nothing")
        self.use_ci_job(PASSING, 0)
        with self.disk_reading(free_gib=4.8, total_gib=30):
            rc, out = self.lint_run("--lane-lint", "7", cloud=True)
        self.assertEqual(rc, 0, "4.8 GiB free on a 30 GiB drive was refused, though its floor is 4.5 GiB: %s" % out)
        self.assertEqual(len(pass_lines(out)), 1, out)

    def unknown_disk_run(self, cloud):
        """The disk read fails. -> (rc, output) of the lane lint, which must go ahead and say so."""
        self.use_ci_job(PASSING, 0)
        with self.disk_reading(error=OSError("no disk reading")):
            rc, out = self.lint_run("--lane-lint", "7", cloud=cloud)
        self.assertEqual(rc, 0, "an unreadable disk refused the lane lint: " + out)
        self.assertEqual(len(pass_lines(out)), 1, out)
        self.assertRegex(out, r"(?i)disk[^\n]*unknown|unknown[^\n]*disk",
                         "an unreadable disk printed no line that says disk and unknown: " + out)

    def test_an_unreadable_disk_reads_unknown_in_a_cloud_session_and_goes_ahead(self):
        self.unknown_disk_run(cloud=True)

    def test_an_unreadable_disk_reads_unknown_in_a_local_session_and_goes_ahead(self):
        self.unknown_disk_run(cloud=False)

    def test_memory_at_ninety_nine_percent_with_ample_disk_goes_ahead(self):  # the control: the floor reads the disk alone
        """The lane lint refuses on the disk only. The guard's whole-load reading (read_load, which reads memory too) would refuse 99% memory,
        so this control is red on a lane lint that takes that reading."""
        self.use_ci_job(PASSING, 0)
        with self.disk_reading(free_gib=50), unittest.mock.patch.object(guard_load_brake, "_read_memory", return_value=99.0):
            reading = guard.read_load()
            self.assertEqual(reading.get("memory_pct"), 99.0, "the memory reading is not the 99%% this control sets: %r" % (reading,))
            self.assertTrue(guard.load_full(reading), "the whole-load check does not refuse 99%% memory, so this control proves nothing: %r" % (reading,))
            for cloud in (True, False):
                with self.subTest(cloud=cloud):
                    self.forget_saved_passes()
                    rc, out = self.lint_run("--lane-lint", "7", cloud=cloud)
                    self.assertEqual(rc, 0, "99% memory with 50 GiB free on the disk refused the lane lint: " + out)
                    self.assertEqual(len(pass_lines(out)), 1, out)

    def disk_paths_read_by_refusal(self, free_gib=50):
        """`refuse_full_disk` in a cloud session with `free_gib` free on every drive. -> the paths shutil.disk_usage is asked for, in order."""
        read = []
        def usage(path):
            read.append(path)
            return types.SimpleNamespace(total=int(DISK_GIB * GIB), used=int((DISK_GIB - free_gib) * GIB), free=int(free_gib * GIB))
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}), \
                unittest.mock.patch.object(shutil, "disk_usage", side_effect=usage):
            merge.refuse_full_disk(self.co)
        return read

    def test_a_full_temp_drive_alone_refuses_the_lane_lint_and_runs_one_sweep(self):  # a pin: main reads the temp drive too; its mutant is red
        """The disk floor reads the home drive and the temp drive (the lint tree and its logs land in the temp folder). A full temp drive
        with the home drive clear refuses the lane lint, and the safe sweep runs once for it. The drives are stood in through shutil."""
        temp, sweeps = tempfile.gettempdir(), []

        def usage(path):
            free = REFUSE_GIB if path == temp else 50.0
            return types.SimpleNamespace(total=int(DISK_GIB * GIB), used=int((DISK_GIB - free) * GIB), free=int(free * GIB))

        def sweep_stand_in(root):
            sweeps.append(root)
            return True
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}), \
                unittest.mock.patch.object(shutil, "disk_usage", side_effect=usage), \
                unittest.mock.patch.object(merge, "run_safe_sweep", sweep_stand_in):
            with self.assertRaises(merge.Stop, msg="refuse_full_disk let the lane lint go ahead with a full temp drive") as got:
                merge.refuse_full_disk(self.co)
        self.assertEqual(len(sweeps), 1, "the safe sweep ran %d time(s) for a full temp drive, want one" % len(sweeps))
        self.assertRegex(str(got.exception), r"(?i)\bdisk\b", "the refusal does not name the disk: %s" % got.exception)

    def test_a_cloud_lane_lint_reads_the_home_drive_first_as_main_does_and_never_the_root(self):
        """The lane lint's guard reader reads the home folder's drive in a cloud session, as on main. The root folder is the cloud read
        of a start, and the lane lint takes no part in it."""
        home = os.path.expanduser("~")
        self.assertNotEqual(os.path.realpath(home), "/", "the home folder is the root folder here, so the case proves nothing")
        paths = self.disk_paths_read_by_refusal()
        self.assertTrue(paths, "the lane lint read no drive in a cloud session")
        self.assertEqual(paths[0], home, "the lane lint's first disk read in a cloud session is %r, not the home folder %r, as on main"
                         % (paths[0], home))
        self.assertNotIn("/", paths, "the lane lint read the root folder's drive, which only a cloud start reads: %r" % (paths,))

    def test_a_full_temp_drive_refuses_a_cloud_lane_lint_while_home_has_room(self):
        """The lint tree lands under the temp folder (add_worktree's mkdtemp). That drive is full and home's drive has room, so the lane lint
        must refuse before it makes the tree. A check that reads only home's drive would pass, so the case fills the temp drive."""
        temp = tempfile.mkdtemp(prefix="full-temp-", dir=RUN_FOLDER)
        self.use_ci_job(PASSING, 0)
        with unittest.mock.patch.object(tempfile, "tempdir", temp), unittest.mock.patch.dict(os.environ, {"TMPDIR": temp}), \
                self.disk_reading(free_gib=50, tmp=(temp, REFUSE_GIB)), self.worktree_adds() as adds:
            self.assertEqual(os.path.realpath(tempfile.gettempdir()), os.path.realpath(temp),
                             "the lint tree would not land under the temp folder: %s" % tempfile.gettempdir())
            self.assertFalse(self.under(os.path.expanduser("~"), temp), "home sits under the full temp folder, so home reads full too")
            home_free, home_total = guard._read_disk()
            self.assertEqual(guard.load_full({"disk_free_gb": home_free, "disk_total_gb": home_total}), [],
                             "home's drive reads %.1f GB free, under its floor, so this case does not isolate the temp drive" % home_free)
            temp_usage = shutil.disk_usage(temp)
            self.assertNotEqual(guard.load_full({"disk_free_gb": temp_usage.free / GIB, "disk_total_gb": temp_usage.total / GIB}), [],
                                "the temp drive reads %.1f GB free, not under its floor, so this case proves nothing" % (temp_usage.free / GIB))
            rc, text = self.run_lane("--lane-lint", "7", cloud=True)
        self.assertEqual(rc, 1, "the lane lint read home's drive alone, which had 50 GiB free, and went ahead while the temp folder's drive "
                                "held %s GiB, under its floor: %s" % (REFUSE_GIB, text))
        self.assertRegex(text, r"(?i)\bdisk\b", "the refusal does not name the disk: " + text)
        self.assertEqual(adds, [], "the lane lint made a tree under the full temp folder before it refused: %r" % (adds,))
        self.assertEqual(self.lint_calls(), [], "the refused lane lint ran the lint anyway: " + text)

    @contextlib.contextmanager
    def floor_disk(self, free_gib, freed_gib=0.0, raises=None, refused=None):
        """A drive of DISK_GIB GiB with `free_gib` free, read through shutil.disk_usage. Each sweep the block runs frees `freed_gib` more, so the
        lint's re-read sees what the sweep reclaimed. `raises` is an error each sweep raises before it frees anything. `refused` is the reason each
        sweep returns as a refusal, which frees nothing. Yields the state dict, whose "free" key holds the reading now."""
        state = {"free": free_gib}

        def usage(path):
            return types.SimpleNamespace(total=int(DISK_GIB * GIB), used=int((DISK_GIB - state["free"]) * GIB), free=int(state["free"] * GIB))

        def sweep_then_record(root, confirm, restore_log_path, mode="full", attended=False, own_lock_rule=True):
            if raises is not None:
                raise raises
            result = self.record_sweep(root, confirm, restore_log_path, mode, attended, own_lock_rule=own_lock_rule)
            if refused is not None:
                result["refused"] = refused
                return result
            state["free"] += freed_gib
            return result

        previous = self.sweep_mock.side_effect
        self.sweep_mock.side_effect = sweep_then_record
        try:
            with unittest.mock.patch.object(shutil, "disk_usage", side_effect=usage):
                yield state
        finally:
            self.sweep_mock.side_effect = previous

    @contextlib.contextmanager
    def real_sweep(self, busy=None):
        """The real janitor sweep, not the stand-in, for the block. Fast mode needs origin's default base as a remote-tracking ref, so this sets
        it and checks it. Each tree reads two strict keeps idle. No tree holds a process except `busy` (a path), which holds pid 4242. A prompt or
        a stdin read gets no answer, and the sweep's config and run logs go to a folder of this case. -> (asked, reads): each prompt and each
        stdin read the sweep made."""
        tm.sh(self.co, "git", "remote", "set-head", "origin", "-a")
        self.assertEqual(tm.sh(self.co, "git", "rev-parse", "--abbrev-ref", "origin/HEAD"), "origin/main",
                         "scope first: the sweep's default base is not origin/main")
        folder = os.path.realpath(tempfile.mkdtemp(prefix="real-sweep-", dir=RUN_FOLDER))
        self.addCleanup(shutil.rmtree, folder, True)
        busy_path = os.path.realpath(busy) if busy else None

        def process_inside(path):
            return ([4242] if busy_path and os.path.realpath(path) == busy_path else []), []

        asked, reads = [], []
        with unittest.mock.patch.object(sweep, "sweep_repo", REAL_SWEEP_REPO), \
                unittest.mock.patch.object(sweep, "worktree_idle_seconds", return_value=2.0 * sweep.STRICT_IDLE_SECONDS), \
                unittest.mock.patch.object(sweep, "processes_in", side_effect=process_inside), \
                unittest.mock.patch("builtins.input", side_effect=lambda prompt="": asked.append(prompt) or ""), \
                unittest.mock.patch.object(sys, "stdin", NoAnswer(reads)), \
                unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": folder, "JANITOR_RUN_LOG": os.path.join(folder, "runs.jsonl")}):
            yield asked, reads

    def assert_one_sweep_on_the_checkout(self, text):
        """The sweep ran once, in this process, on the lane checkout, with confirm on and attended off: the same args the confirm's sweep takes
        (test_merge.py, PerLaneMerge)."""
        self.assertEqual(len(self.sweep_runs), 1, "the lane lint ran the sweep %d times, want once: %s" % (len(self.sweep_runs), text))
        run = self.sweep_runs[0]
        self.assertEqual(os.path.realpath(run["root"]), os.path.realpath(self.co), "the sweep ran on %s, not on the lane checkout" % run["root"])
        self.assertIs(run["confirm"], True, "the sweep did not reap: confirm is %r" % (run["confirm"],))
        self.assertIs(run["attended"], False, "the sweep ran attended, which skips the merged and idle keeps")

    def test_a_floor_refusal_runs_the_sweep_once_and_the_lint_goes_ahead_when_it_frees_enough(self):
        self.use_ci_job(PASSING, 0)
        with self.floor_disk(free_gib=REFUSE_GIB, freed_gib=6.0):
            rc, out = self.run_lane("--lane-lint", "7", cloud=True)
        self.assert_one_sweep_on_the_checkout(out)
        self.assertEqual(rc, 0, "the lane lint refused though the sweep left 9 GiB free, over the floor of %s GiB: %s" % (full_floor_gib(DISK_GIB), out))
        self.assertEqual(len(self.lint_calls()), 1, "the lane lint did not run the lint once after the sweep freed space: " + out)
        self.assertEqual(len(pass_lines(out)), 1, out)

    def test_a_floor_refusal_whose_sweep_frees_too_little_refuses_and_names_the_bytes_freed(self):
        self.use_ci_job(PASSING, 0)
        with self.floor_disk(free_gib=REFUSE_GIB, freed_gib=1.0), self.worktree_adds() as adds:
            rc, text = self.run_lane("--lane-lint", "7", cloud=True)
        self.assert_one_sweep_on_the_checkout(text)
        self.assertEqual(rc, 1, "the lane lint went ahead with 4 GiB free after the sweep, under the floor of %s GiB: %s" % (full_floor_gib(DISK_GIB), text))
        self.assertRegex(text, r"\b1\.0 ?(GB|GiB)\b", "the refusal does not name the 1.0 GB the sweep freed: " + text)
        self.assertRegex(text, r"sweep\.py'? --root \S+ --confirm", "the refusal does not name the sweep command: " + text)
        self.assertEqual(adds, [], "the refused lane lint made a worktree before it refused: %r" % (adds,))
        self.assertEqual(self.lint_calls(), [], "the refused lane lint ran the lint anyway: " + text)

    def test_a_floor_refusal_whose_sweep_frees_nothing_names_zero_bytes(self):  # the empty state of the case above
        self.use_ci_job(PASSING, 0)
        with self.floor_disk(free_gib=REFUSE_GIB, freed_gib=0.0), self.worktree_adds() as adds:
            rc, text = self.run_lane("--lane-lint", "7", cloud=True)
        self.assert_one_sweep_on_the_checkout(text)
        self.assertEqual(rc, 1, "the lane lint went ahead with 3 GiB free after an empty sweep, under the floor: " + text)
        self.assertRegex(text, r"\b0\.0 ?(GB|GiB)\b", "the refusal does not name the 0.0 GB an empty sweep freed: " + text)
        self.assertEqual(adds, [], "the refused lane lint made a worktree before it refused: %r" % (adds,))

    def test_a_floor_sweep_that_raises_still_refuses_with_the_remedy(self):
        self.use_ci_job(PASSING, 0)
        with self.floor_disk(free_gib=REFUSE_GIB, raises=RuntimeError("the sweep broke")), self.worktree_adds() as adds:
            try:
                rc, text = self.run_lane("--lane-lint", "7", cloud=True)
            except RuntimeError as e:  # the error left the lane lint: a named failure, not an error
                self.fail("a raising sweep escaped run_safe_sweep and the lane lint, so no refusal was printed: %s" % e)
        self.assertEqual(self.sweep_mock.call_count, 1, "scope first: the lane lint did not run the sweep once under the floor: " + text)
        lines = [line for line in text.splitlines() if line.startswith("merge: the safe sweep")]  # the refusal's own line; the remedy also says "safe sweep"
        self.assertEqual(len(lines), 1, "the sweep's failure printed %d lines, want one: %s" % (len(lines), text))
        self.assertIn("RuntimeError: the sweep broke", lines[0])
        self.assertNotIn("Traceback", text)
        self.assertEqual(rc, 1, "the lane lint went ahead with %s GiB free, under the floor, after a sweep that raised: %s" % (REFUSE_GIB, text))
        self.assertRegex(text, r"sweep\.py --root \S+ --confirm", "the refusal does not name the sweep command: " + text)
        self.assertEqual(adds, [], "the refused lane lint made a worktree before it refused: %r" % (adds,))
        self.assertEqual(self.lint_calls(), [], "the refused lane lint ran the lint anyway: " + text)

    def refusal_of_a_sweep_that_did_not_run(self, **failure):
        """The refusal of a floor hit whose safe sweep did not run. `failure` is floor_disk's `raises` or `refused`. The sweep runs once, and the
        lint runs no lint and makes no worktree. -> the refusal's text."""
        self.use_ci_job(PASSING, 0)
        with self.floor_disk(free_gib=REFUSE_GIB, **failure), self.worktree_adds() as adds:
            rc, text = self.run_lane("--lane-lint", "7", cloud=True)
        self.assertEqual(self.sweep_mock.call_count, 1, "scope first: the lane lint did not run the sweep once under the floor: " + text)
        self.assertEqual(rc, 1, "the lane lint went ahead with %s GiB free, under the floor, after a sweep that did not run: %s" % (REFUSE_GIB, text))
        self.assertEqual(adds, [], "the refused lane lint made a worktree before it refused: %r" % (adds,))
        self.assertEqual(self.lint_calls(), [], "the refused lane lint ran the lint anyway: " + text)
        return text

    def test_a_floor_refusal_after_a_sweep_that_raises_says_it_did_not_run_and_never_freed_zero(self):
        text = self.refusal_of_a_sweep_that_did_not_run(raises=RuntimeError("the sweep broke"))
        self.assertIn("did not run or refused", text, "the refusal does not say the sweep did not run or refused: " + text)
        self.assertNotIn("freed 0.0 GiB", text, "the refusal says a sweep that raised freed 0.0 GiB: " + text)

    def test_a_floor_refusal_after_a_sweep_that_refuses_says_it_did_not_run_and_never_freed_zero(self):
        text = self.refusal_of_a_sweep_that_did_not_run(refused="no-default-base")
        self.assertIn("did not run or refused", text, "the refusal does not say the sweep did not run or refused: " + text)
        self.assertNotIn("freed 0.0 GiB", text, "the refusal says a sweep that refused freed 0.0 GiB: " + text)

    def test_a_lane_lint_above_the_floor_runs_no_sweep(self):  # the control: the drive is not under its floor, so no sweep has a reason to run
        self.use_ci_job(PASSING, 0)
        with self.floor_disk(free_gib=50.0):
            rc, out = self.lint_run("--lane-lint", "7", cloud=True)
        self.assertEqual(rc, 0, "50 GiB free on a %d GiB drive was refused: %s" % (DISK_GIB, out))
        self.assertEqual(self.sweep_runs, [], "the lane lint ran the sweep %d times with 50 GiB free, over the floor: %s" % (len(self.sweep_runs), out))

    def test_a_floor_sweep_reaps_only_the_removable_tree_and_asks_no_question(self):
        """The real janitor sweep runs on the lane checkout under a full floor, not the stand-in. Of five worktrees only the one merged into main,
        clean, unlocked, idle and with no process inside goes. The dirty, locked, unmerged and process-inside trees stay. The sweep asks nothing
        and reads no answer from stdin."""
        self.assertEqual(subprocess.run(["git", "merge-base", "--is-ancestor", "origin/feat", "origin/main"], cwd=self.co,
                                        capture_output=True).returncode, 1,
                         "scope first: the lane branch lies in main, so its tree would read as merged")
        folder = os.path.realpath(tempfile.mkdtemp(prefix="floor-trees-", dir=RUN_FOLDER))
        self.addCleanup(shutil.rmtree, folder, True)
        trees = {name: os.path.join(folder, name) for name in ("merged", "dirty", "locked", "unmerged", "busy")}
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", trees["merged"], "origin/main")
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", trees["dirty"], "origin/main")
        tm.put(os.path.join(trees["dirty"], "scratch.txt"), "not committed\n")
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", "--lock", "--reason", "held by a test", trees["locked"], "origin/main")
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", trees["unmerged"], "origin/feat")
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", trees["busy"], "origin/main")
        self.use_ci_job(PASSING, 0)
        with self.floor_disk(free_gib=REFUSE_GIB), self.real_sweep(busy=trees["busy"]) as (asked, reads):
            rc, text = self.run_lane("--lane-lint", "7", cloud=True)
        self.assertFalse(os.path.exists(trees["merged"]), "the sweep kept the removable tree, merged into main and clean: " + text)
        for name in ("dirty", "locked", "unmerged", "busy"):
            self.assertTrue(os.path.isdir(trees[name]), "the sweep reaped the %s tree, which it must keep: %s" % (name, text))
        self.assertEqual(asked, [], "the sweep asked a question: %r" % (asked,))
        self.assertEqual(reads, [], "the sweep read an answer from stdin: %r" % (reads,))
        self.assertEqual(rc, 1, "the lane lint went ahead under the floor, though the disk reading is unchanged: " + text)
        self.assertEqual(self.lint_calls(), [], "the refused lane lint ran the lint anyway: " + text)

    def test_the_safe_sweep_keeps_a_merged_idle_tree_that_its_own_agent_lock_holds(self):
        """`run_safe_sweep` is the one sweep a confirm and a full floor run, in this process. A tree its caller's own agent lock holds is the
        caller's tree, so the sweep keeps it. A clean merged idle tree that no lock holds goes in the same call: the control."""
        folder = os.path.realpath(tempfile.mkdtemp(prefix="own-lock-", dir=RUN_FOLDER))
        self.addCleanup(shutil.rmtree, folder, True)
        plain, locked = os.path.join(folder, "plain"), os.path.join(folder, "own-lock")
        reason = "claude agent agent-own (pid %d)" % os.getpid()  # the no-start form: this process is the holder, so the ancestor climb reads it as own
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", plain, "origin/main")
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", "--lock", "--reason", reason, locked, "origin/main")
        self.assertTrue(self.under(plain, RUN_FOLDER) and self.under(locked, RUN_FOLDER), "scope first: the trees lie outside the run folder")
        verdict = sweep.own_agent_lock_verdict(reason)
        self.assertIs(verdict, True, "scope first: the lock reads as %r, not the caller's own, so the case proves nothing" % (verdict,))
        err = io.StringIO()
        with self.real_sweep(), contextlib.redirect_stderr(err):
            result = merge.run_safe_sweep(self.co)
        self.assertIsNotNone(result, "scope first: the safe sweep did not run: " + err.getvalue())
        self.assertIsNone(result["refused"], "scope first: the safe sweep refused: " + err.getvalue())
        self.assertFalse(os.path.exists(plain), "scope first: the sweep kept the clean merged idle tree that no lock holds: " + err.getvalue())
        self.assertTrue(os.path.isdir(locked), "the sweep reaped the tree that the caller's own agent lock holds: " + err.getvalue())

    def test_the_safe_sweep_reads_the_push_state_once_however_many_agent_trees(self):
        """This in-process sweep has no run cache, so only the sweep itself can hold its one `ls-remote` for the repository."""
        trees = [os.path.join(self.co, ".claude", "worktrees", "agent-push%d" % i) for i in range(3)]
        for tree in trees:
            tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", tree, "origin/feat")
        err = io.StringIO()
        with self.real_sweep(), contextlib.redirect_stderr(err), \
                unittest.mock.patch.object(sweep, "worktree_idle_seconds", return_value=2.0 * sweep.AGENT_IDLE_SECONDS), \
                unittest.mock.patch.object(sweep.git_reads, "ls_remote_heads", wraps=sweep.git_reads.ls_remote_heads) as listed:
            result = merge.run_safe_sweep(self.co)
        self.assertIsNotNone(result, "scope first: the safe sweep did not run: " + err.getvalue())
        self.assertEqual([t for t in trees if os.path.exists(t)], [], "the sweep kept a pushed idle agent tree: " + err.getvalue())
        self.assertEqual(listed.call_count, 1, "remote reads for 3 agent trees: %r" % (listed.call_args_list,))

    def test_the_safe_sweep_from_a_linked_worktree_frees_the_primary_checkouts_agent_tree_and_keeps_its_own(self):
        """A merge runs from a lane's linked worktree, so `root` is that tree. The agent trees lie under the primary checkout, and the caller's
        own tree stays, though it is an agent tree, pushed and idle."""
        own, other = (os.path.join(self.co, ".claude", "worktrees", name) for name in ("agent-caller", "agent-x"))
        for tree in (own, other):
            tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", tree, "origin/feat")
        err = io.StringIO()
        with self.real_sweep(), contextlib.redirect_stderr(err), \
                unittest.mock.patch.object(sweep, "worktree_idle_seconds", return_value=1.25 * sweep.AGENT_IDLE_SECONDS):
            result = merge.run_safe_sweep(own)
        self.assertIsNotNone(result, "scope first: the safe sweep did not run: " + err.getvalue())
        self.assertTrue(os.path.isdir(own), "the sweep removed the tree it was run from: " + err.getvalue())
        self.assertFalse(os.path.exists(other), "the sweep run from a linked worktree kept the primary checkout's pushed idle agent tree: "
                         + err.getvalue())

    def test_the_ready_passs_safe_sweep_keeps_the_agent_tree_it_was_called_from(self):
        """The ready pass sweeps from its scratch tree and names the lane's checkout as `caller`. No process stands in that tree here, so only
        `caller` keeps it. Another agent tree goes in the same sweep: the control."""
        own, other = (os.path.join(self.co, ".claude", "worktrees", name) for name in ("agent-caller", "agent-x"))
        for tree in (own, other):
            tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", tree, "origin/feat")
        info = {"head": tm.sh(self.co, "git", "rev-parse", "origin/feat")}
        with self.real_sweep(), self.disk_reading(free_gib=REFUSE_GIB), \
                unittest.mock.patch.object(sweep, "worktree_idle_seconds", return_value=1.25 * sweep.AGENT_IDLE_SECONDS), \
                unittest.mock.patch.object(merge, "open_worktree", lambda root, info, base: merge.add_worktree(root, info["head"])):
            lines = merge.ready_checks_while_waiting(own, ["any"], 7, info, "main", True)
        self.assertFalse(os.path.exists(other), "scope first: the ready pass's sweep freed no agent tree: %r" % (lines,))
        self.assertTrue(os.path.isdir(own), "the ready pass's sweep removed the tree it was called from: %r" % (lines,))

    # The cases below load merge.py as a fresh process does: from a copy of the repo's tree, after the case sets the config dir. A fix may
    # read CLAUDE_CONFIG_DIR at import or at the refusal, and both cases still hold. launch.py runs merge.py from a temp tree it deletes at the end.

    def refusal_from(self, module):
        """The refusal of `module`'s refuse_full_disk on a drive with REFUSE_GIB free: the call lane_lint makes first. -> the refusal's text."""
        self.assertLess(REFUSE_GIB, full_floor_gib(DISK_GIB), "the case reads %s GiB, not under the full floor; it proves nothing" % REFUSE_GIB)
        with self.disk_reading(free_gib=REFUSE_GIB), self.assertRaises(module.Stop) as caught:
            module.refuse_full_disk(self.co)
        return str(caught.exception)

    @staticmethod
    def named_sweep(text):
        """The sweep the refusal names: the path before `--root` in `python3 <sweep> --root <root> --confirm`, unquoted. None when it names none."""
        match = re.search(r"python3 ('[^']*'|\S+) --root", text)
        return shlex.split(match.group(1))[0] if match else None

    @staticmethod
    def landed_sweep_in(config):
        """Put the landed sweep in the config dir `config`, where the install lands janitor/. -> its path."""
        landed = os.path.join(config, "janitor", "sweep.py")
        tm.put(landed, "# the landed sweep, a fixture of this case\n")
        return landed

    def assert_names_landed_sweep(self, text, landed, tree):
        """The refusal names `landed`, and that file is still there once the run's tree is deleted."""
        named = self.named_sweep(text)
        self.assertIsNotNone(named, "the disk refusal names no sweep: " + text)
        self.assertEqual(os.path.realpath(named), os.path.realpath(landed),
                         "the refusal names %s, not the landed sweep %s (the path comes from merge.py's own __file__)" % (named, landed))
        shutil.rmtree(tree, True)  # launch.py's finally: the run's tree is gone when the run ends
        self.assertTrue(os.path.isfile(named), "the sweep the refusal names is gone once the run's tree is deleted: " + named)

    def test_a_refusal_from_a_temp_tree_names_the_landed_sweep_under_the_config_dir(self):
        """The refusal names the landed sweep, not a file in the temp tree that launch.py deletes when the run ends."""
        landed = self.landed_sweep_in(self.cfg)
        tree = self.merge_tree_copy()
        self.assertEqual(os.environ.get("CLAUDE_CONFIG_DIR"), self.cfg, "the case does not set the config dir it names")  # scope first
        module = self.load_merge_from(tree)
        self.assertTrue(self.under(module.__file__, tree), "merge.py did not load from the temp tree: %s" % module.__file__)
        self.assert_names_landed_sweep(self.refusal_from(module), landed, tree)

    def test_with_no_config_dir_the_refusal_from_a_temp_tree_names_the_landed_sweep_under_home_claude(self):
        """The default config dir is ~/.claude, which install.sh and janitor/GUIDE.md use. HOME and USERPROFILE point at a fixture home, so the
        case never reads the real one."""
        home = tempfile.mkdtemp(prefix="home-", dir=RUN_FOLDER)
        landed = self.landed_sweep_in(os.path.join(home, ".claude"))
        tree = self.merge_tree_copy()
        with unittest.mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
            self.assertEqual(os.path.realpath(os.path.expanduser("~")), os.path.realpath(home), "the case would read the real home")  # scope first
            module = self.load_merge_from(tree)
            self.assertTrue(self.under(module.__file__, tree), "merge.py did not load from the temp tree: %s" % module.__file__)
            text = self.refusal_from(module)
        self.assert_names_landed_sweep(text, landed, tree)


VERDICT_DIR_ENV = "MUTATE_VERDICT_DIR"  # the one name of the folder a mutate shard saves its verdicts in (hooks/test_mutate_shared.py ResumeTests names it too)






class ReviewedRead:
    """A stand-in for merge.reviewed_read. `ready` are the pull requests whose record passes with no proof yet (act `lane lint`, a member of the
    set), `others` are (number, act) pairs, and every number is an open pull request on main. `fail` makes the read raise. `calls` counts the reads,
    so a case proves whether a list was read."""

    def __init__(self, ready=(), others=(), fail=None, stacked=()):
        self.rows = sorted([(n, "lane lint") for n in ready] + list(others))
        self.fail = fail
        self.stacked = set(stacked)  # the numbers whose base is another branch, not main
        self.calls = 0

    def __call__(self, h, cfgrel=None, facts=None, ledger=None):
        self.calls += 1
        if self.fail is not None:
            raise self.fail
        ledger.extend({"number": n, "act": act, "owner": "batch runner", "ageHours": 1.0, "red": False} for n, act in self.rows)
        pulls = [{"number": n, "base": {"ref": "pr-%d" % n if n in self.stacked else "main"}, "head": {"sha": "%040d" % n}} for n, _ in self.rows]
        return [], pulls, {}


def hint_lines(text):
    """The hint's lines: each starts `merge: another lane lint`, the one line a lint prints when another lint of its clone holds a tree."""
    return [line for line in text.splitlines() if line.startswith("merge: another lane lint")]


class CombineHint(LaneFixture):
    """The hint `merge --lane-lint` prints when another lane lint of its clone is running or queued (merge.combine_hint). It is one line, printed before
    the lint, that names the ready PRs and the command that builds a train from them, or says to merge alone under the backlog. The lock is real git:
    a lane lint's tree is locked `merge tool, pid N, lane lint`, and the pid is a live child or a reaped one. merge.reviewed_read is a stand-in,
    so each case sets the rows and counts the reads."""

    def setUp(self):
        super().setUp()
        self.use_ci_job(PASSING, 0)
        temp = unittest.mock.patch.object(tempfile, "tempdir", RUN_FOLDER)  # other_lane_lint_pids reads only the trees in the temp folder
        temp.start()
        self.addCleanup(temp.stop)

    def live_pid(self):
        """The pid of a child process that is still running: another lane lint's pid. The child is killed at the end of the case."""
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        return child.pid

    def lock_lint_tree(self, pid):
        """A lane lint's tree as add_lane_lint_worktree leaves it: a merge-wt- folder in the temp folder, with a worktree of the lane checkout
        locked `merge tool, pid N, lane lint`. -> (folder, worktree)."""
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="merge-wt-"))
        wt = os.path.join(tmp, "tree")
        tm.sh(self.co, "git", "worktree", "add", "-q", "--detach", "--lock", "--reason", "merge tool, pid %d, lane lint" % pid, wt, self.head("feat"))
        self.addCleanup(merge.drop_worktree, self.co, tmp, wt)
        self.assertIn("merge tool, pid %d, lane lint" % pid, tm.sh(self.co, "git", "worktree", "list", "--porcelain"),
                      "scope: the lane lint's lock reason is not on the tree before the case runs")
        return tmp, wt

    def hint_run(self, reads, *argv, cloud=False):
        """-> (rc, stdout and stderr) of merge in the lane checkout, with merge.reviewed_read standing as `reads`."""
        with unittest.mock.patch.object(merge, "reviewed_read", reads):
            rc, out, err = self.lane_streams(*argv, cloud=cloud)
        return rc, out + err

    def test_a_live_lane_lint_lock_prints_the_combine_line_before_the_lint(self):
        self.lock_lint_tree(self.live_pid())
        reads = ReviewedRead(ready=range(101, 112))
        rc, text = self.hint_run(reads, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertTrue(pass_lines(text), "the lint printed no PASS line: " + text)
        hint = hint_lines(text)
        self.assertEqual(len(hint), 1, "another lane lint holds a tree, and no one line says so: " + text)
        self.assertLess(text.index(hint[0]), text.index(pass_lines(text)[0]), "the hint comes after the lint's verdict, not before it: " + text)
        self.assertEqual(reads.calls, 1, "the ready PRs were read %d times, want once" % reads.calls)

    def test_no_lane_lint_lock_prints_no_combine_line_and_reads_no_list(self):  # the control of the live case: the same rows, no other lint
        reads = ReviewedRead(ready=range(101, 112))
        rc, text = self.hint_run(reads, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(hint_lines(text), [], "no other lint holds a tree, and a hint was printed: " + text)
        self.assertEqual(reads.calls, 0, "no other lint holds a tree, and the ready PRs were read %d times" % reads.calls)

    def test_a_lane_lint_lock_whose_pid_is_dead_prints_no_combine_line(self):
        self.lock_lint_tree(tm.reaped_child_pid())
        reads = ReviewedRead(ready=range(101, 112))
        rc, text = self.hint_run(reads, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(hint_lines(text), [], "a lock whose pid is dead was taken for a live lint: " + text)
        self.assertEqual(reads.calls, 0, "a lock whose pid is dead led to a read of the ready PRs")

    def test_a_measured_backlog_of_four_names_the_command_the_ready_prs_and_the_verdict_reason(self):
        """No count of ten: a backlog of four ready lane lint rows folds on the measures of an integration PR history, so the hint names the build
        command, the ready PRs but not the front one, and the verdict's reason (decision session-tiers, item 2)."""
        self.lock_lint_tree(self.live_pid())
        served_history(self.host, *folding_history())  # the lane's own fake host serves the history: the lint's run holds it, not merge.Host
        with load_at(1.0):
            rc, text = self.hint_run(ReviewedRead(ready=range(101, 106)), "--lane-lint", "7")
        hint = hint_lines(text)
        self.assertEqual(len(hint), 1, "no one hint line: " + text)
        line = hint[0]
        self.assertRegex(line, r"combine_train\.py --root \S+ --build --name <name>", "the measured backlog folds, so the line gives no build command: " + line)
        self.assertNotIn("#101", line, "the front PR, which merges alone, is named as ready: " + line)
        for n in range(102, 106):
            self.assertIn("#%d" % n, line, "ready PR #%d is not named: %s" % (n, line))
        reason = expected_reason(self, self.host, range(102, 106))
        self.assertIn(reason, line, "the line does not carry the verdict's reason %r: %s" % (reason, line))

    def test_a_lane_lint_row_on_a_stacked_base_is_not_listed_as_ready(self):
        """The ready set is what main holds behind the front: 101 is the front, 105 sits on a stacked base. The measured history folds that set, so the
        line names the build and the verdict's reason, and the size of the set is the set's own (no fixed count)."""
        self.lock_lint_tree(self.live_pid())
        ready = (102, 103, 104, 106, 107, 108, 109, 110, 111, 112)
        served_history(self.host, *folding_history())
        with load_at(1.0):
            rc, text = self.hint_run(ReviewedRead(ready=range(101, 113), stacked=(105,)), "--lane-lint", "7")
        hint = hint_lines(text)
        self.assertEqual(len(hint), 1, "no one hint line: " + text)
        line = hint[0]
        self.assertNotIn("#105", line, "a lane lint row on a stacked base is listed as ready: " + line)
        self.assertNotIn("#101", line, "the front PR is listed as ready: " + line)
        self.assertRegex(line, r"--build\b", "the measured set folds, so the line gives no build command: " + line)
        self.assertIn("%d ready PRs" % len(ready), line, "the line does not count the ready PRs on main behind the front, %d: %s" % (len(ready), line))
        for n in ready:
            self.assertIn("#%d" % n, line, "ready PR #%d on main is not named: %s" % (n, line))
        reason = expected_reason(self, self.host, ready)
        self.assertIn(reason, line, "the line does not carry the verdict's reason %r: %s" % (reason, line))

    def test_a_live_lock_with_no_ready_pr_says_none_and_merge_alone(self):  # the empty state: no `lane lint` row at all
        self.lock_lint_tree(self.live_pid())
        rc, text = self.hint_run(ReviewedRead(), "--lane-lint", "7")
        hint = hint_lines(text)
        self.assertEqual(len(hint), 1, "no one hint line: " + text)
        self.assertIn("none", hint[0], "the empty list is not named as none: " + hint[0])
        self.assertIn("merge alone", hint[0], "an empty backlog is not said to merge alone: " + hint[0])
        self.assertNotIn("--build", hint[0], "a command that builds a train is printed for an empty backlog: " + hint[0])

    def test_nine_ready_prs_on_a_measured_backlog_fold_with_the_verdict_reason(self):
        """No count decides: nine ready PRs fold on the measures, where a count below ten would merge them alone. The line names the build
        and the verdict's reason, and not the front PR."""
        self.lock_lint_tree(self.live_pid())
        served_history(self.host, *folding_history())
        with load_at(1.0):
            rc, text = self.hint_run(ReviewedRead(ready=range(101, 111)), "--lane-lint", "7")
        hint = hint_lines(text)
        self.assertEqual(len(hint), 1, "no one hint line: " + text)
        line = hint[0]
        self.assertRegex(line, r"--build\b", "nine measured ready PRs fold, so the line gives no build command: " + line)
        self.assertNotIn("#101", line, "the front PR, which merges alone, is named as ready: " + line)
        for n in range(102, 111):
            self.assertIn("#%d" % n, line, "ready PR #%d is not named: %s" % (n, line))
        reason = expected_reason(self, self.host, range(102, 111))
        self.assertIn(reason, line, "the line does not carry the verdict's reason %r: %s" % (reason, line))

    def test_a_failed_read_says_unknown_and_the_lint_goes_on(self):
        self.lock_lint_tree(self.live_pid())
        rc, text = self.hint_run(ReviewedRead(fail=RuntimeError("the pull request list could not be read")), "--lane-lint", "7")
        hint = hint_lines(text)
        self.assertEqual(len(hint), 1, "no one hint line: " + text)
        self.assertIn("unknown", hint[0], "a read that failed is not reported as unknown: " + hint[0])
        self.assertEqual(rc, 0, "the lint did not exit as it does with no other lint: " + text)
        self.assertTrue(pass_lines(text), "the lint printed no PASS line: " + text)
        self.assertEqual(len(self.lint_calls()), 1, "the lint ran %d times, want once" % len(self.lint_calls()))

    def test_a_lint_under_the_old_batch_lease_prints_the_combine_line(self):
        self.lock_lint_tree(self.live_pid())
        self.take_lease("batch-runner")  # ruling own-eliminate-batch-runner: the lease gives no pre-join mode
        reads = ReviewedRead(ready=range(101, 112))
        rc, text = self.hint_run(reads, "--lane-lint", "7", cloud=True)
        self.assertEqual(rc, 0, text)
        self.assertTrue(pass_lines(text), "the call printed no PASS line, so it did not reach the lint: " + text)
        self.assertEqual(len(hint_lines(text)), 1, "a lint under the old batch lease printed no one combine hint: " + text)
        self.assertEqual(reads.calls, 1, "the call read the ready PRs %d times, want once" % reads.calls)

    def test_the_sweep_removes_a_dead_lane_lint_tree_and_keeps_a_live_one(self):
        dead_tmp, dead_wt = self.lock_lint_tree(tm.reaped_child_pid())
        live_tmp, live_wt = self.lock_lint_tree(self.live_pid())
        self.assertTrue(tm.tree_listed(self.co, dead_wt), "scope: the dead lane lint tree is not registered before the sweep")
        merge.sweep_dead_trees(self.co)
        self.assertFalse(os.path.exists(dead_tmp), "a lane lint tree whose pid is dead stays after the sweep")
        self.assertFalse(tm.tree_listed(self.co, dead_wt), "the dead lane lint tree stays registered after the sweep")
        self.assertTrue(os.path.isdir(live_tmp), "a lane lint tree whose pid is alive was removed")
        self.assertTrue(tm.tree_listed(self.co, live_wt), "the live lane lint tree lost its registration")


# The running tool judges a PR head's .github/stamp.json with its own parser (merge.py parse_config) when the PR's diff against its base touches
# the file. The values below are ones the running tool refuses; each case asserts that premise before it runs.
CONFIG_PATH = ".github/stamp.json"
UNKNOWN_REQUIRED = "second-proof"  # a requiredChecks value: not in merge.PINNED_STRINGS
UNKNOWN_KEY = "mergeQueue"  # a merge-block key: not in merge.MERGE_FIELDS
REFUSED_REQUIRED = "merge.requiredChecks is not valid: 'second-proof'"  # the parser's reason for UNKNOWN_REQUIRED
REFUSED_KEY = "unknown field in the merge block: mergeQueue"  # the parser's reason for UNKNOWN_KEY
NO_SUCH_BASE = "no-such-base"  # a base branch origin does not hold: the PR's base read names it, and no fetch of it can succeed


def main_config_text(env):
    """origin/main's stamp, read from env.other, the second clone that pushes main in these cases."""
    tm.sh(env.other, "git", "fetch", "-q", "origin")
    return tm.sh(env.other, "git", "show", "origin/main:" + CONFIG_PATH)


def config_on_main(env, **merge_fields):
    """origin/main's stamp with `merge_fields` set or added in its merge block: the shape of each head stamp here, so a case changes one field."""
    cfg = json.loads(main_config_text(env))
    cfg["merge"].update(merge_fields)
    return json.dumps(cfg, indent=2) + "\n"


def assert_refused_head_config(test, out, reason):
    """The refusal is the one line that quotes the parser's `reason`, and that line has three parts: (a) the reason itself, (b) the tool at stable
    does not know this value or key yet, (c) the remedy: land the tool change first, wait until stable holds it, then change the stamp in a second PR.
    One assert per part, so a failure names the part it lacks."""
    lines = [line for line in out.splitlines() if reason in line]
    test.assertTrue(lines, "(a) no line quotes the parser's reason %r: %s" % (reason, out))
    line = lines[0]
    test.assertIn("stable", line, "(b) the refusal does not name stable: " + out)
    test.assertRegex(line, r"(?i)not know", "(b) the refusal does not say stable does not know this value or key yet: " + out)
    test.assertRegex(line, r"(?i)\bfirst\b", "(c) the remedy does not say to land the tool change first: " + out)
    test.assertRegex(line, r"(?i)\buntil\b.*\bstable\b", "(c) the remedy does not wait until stable holds the tool change: " + out)
    test.assertRegex(line, r"(?i)\bsecond (PR|pull request)\b", "(c) the remedy does not put the stamp change in a second PR: " + out)


@contextlib.contextmanager
def head_config_read_fails(which, hits):
    """Make the head stamp read of merge.head_config_refusal fail. While the real refusal runs, its git call whose first argument is `which`
    ("diff" or "show") exits 128, and each such call is appended to `hits`. Nothing outside that refusal is faulted: the base fetch and the
    cross measure make the same git calls before it, so a wider fault would stop the run for another reason."""
    real_refusal, real_git = merge.head_config_refusal, merge.git

    def faulted_git(cwd, *a, **kw):
        if a[:1] == (which,):
            hits.append(a)
            return 128, "fatal: injected read failure"
        return real_git(cwd, *a, **kw)

    def refusal(*a, **kw):
        with unittest.mock.patch.object(merge, "git", faulted_git):
            return real_refusal(*a, **kw)

    with unittest.mock.patch.object(merge, "head_config_refusal", refusal):
        yield


def use_missing_base(test):
    """The PR's base is NO_SUCH_BASE, and origin holds no branch of that name, so the base cannot be fetched."""
    listed = tm.sh(test.other, "git", "ls-remote", "origin", "refs/heads/" + NO_SUCH_BASE)
    test.assertEqual(listed, "", "premise: origin holds %s, so the base can be fetched and the case probes nothing" % NO_SUCH_BASE)
    test.host.base = NO_SUCH_BASE


def assert_unknown_config_line(test, out, head):
    """One line names the stamp at the PR head as unknown: the file, the head's short sha, that the config could not be read, that this makes
    it unknown, and the fix (fetch the base). The line is picked by the file and the sha, so a line that names neither fails here by name."""
    lines = [line for line in out.splitlines() if CONFIG_PATH in line and head[:9] in line]
    test.assertTrue(lines, "no line names %s on the head %s, so the config at the PR head is not reported as unknown: %s" % (CONFIG_PATH, head[:9], out))
    line = lines[0]
    test.assertRegex(line, r"(?i)\bcould not be read\b|\bcannot be read\b", "the line does not say the config at the PR head could not be read: " + line)
    test.assertRegex(line, r"(?i)\bunknown\b", "the line does not say the config at the PR head is unknown: " + line)
    test.assertRegex(line, r"(?i)\bfetch\b", "the line does not say how to fix it (fetch the base): " + line)


class ConfigAtPrHead(LaneFixture):
    """`merge --lane-lint 7` judges the PR head's stamp with the running tool's parser when the PR's diff against origin/main touches the file.
    A stamp the tool refuses stops the lint before any PASS line, with the refusal's three parts. A stamp it takes passes. A PR that leaves the
    file alone is not judged, even when its head holds a stamp the tool refuses, inherited from a main that was fixed after the lane was cut."""

    def setUp(self):
        super().setUp()
        self.use_ci_job(PASSING, 0)  # a lint that ran passes, so a refusal that ran one would read as a pass

    def head_with_config(self, text):
        """The lane's head gains one commit that sets the stamp to `text`, cut from origin/main, so the diff against main is that file alone. -> the head."""
        return self.push_lane({CONFIG_PATH: text}, from_main=True)

    def assert_diff_touches_config(self, head):
        """Scope before subject: the PR's diff against origin/main names the stamp, so the judgement applies to this head."""
        tm.sh(self.other, "git", "fetch", "-q", "origin")
        names = tm.sh(self.other, "git", "diff", "--name-only", "origin/main...%s" % head).split()
        self.assertIn(CONFIG_PATH, names, "precondition: the PR's diff against origin/main does not touch %s, so the case probes nothing" % CONFIG_PATH)

    def test_lane_lint_refuses_a_head_config_whose_requiredChecks_the_running_tool_does_not_know(self):
        self.assertNotIn(UNKNOWN_REQUIRED, merge.PINNED_STRINGS, "premise: the running tool takes %r, so the head stamp is one it does not refuse" % UNKNOWN_REQUIRED)
        head = self.head_with_config(config_on_main(self, requiredChecks=UNKNOWN_REQUIRED))
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not refuse a head stamp the running tool does not know: " + out)
        self.assertEqual(pass_lines(out), [], "a refused head stamp still printed a PASS line: " + out)
        assert_refused_head_config(self, out, REFUSED_REQUIRED)

    def test_lane_lint_refuses_a_head_config_with_a_merge_key_the_running_tool_does_not_know(self):
        self.assertNotIn(UNKNOWN_KEY, merge.MERGE_FIELDS, "premise: the running tool takes the key %r, so the head stamp is one it does not refuse" % UNKNOWN_KEY)
        head = self.head_with_config(config_on_main(self, **{UNKNOWN_KEY: True}))
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not refuse a head stamp with a merge key the running tool does not know: " + out)
        self.assertEqual(pass_lines(out), [], "a refused head stamp still printed a PASS line: " + out)
        assert_refused_head_config(self, out, REFUSED_KEY)

    def test_lane_lint_refuses_a_head_config_that_is_not_json_with_its_own_line_naming_the_file(self):
        head = self.head_with_config("")  # an empty file: the empty state, and not valid JSON
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not refuse a head stamp that is not JSON: " + out)
        self.assertEqual(pass_lines(out), [], "a head stamp that is not JSON still printed a PASS line: " + out)
        lines = [line for line in out.splitlines() if CONFIG_PATH in line and re.search(r"(?i)json", line)]
        self.assertTrue(lines, "no line names %s and says it is not JSON: %s" % (CONFIG_PATH, out))

    def test_lane_lint_passes_a_head_config_that_adds_a_ready_check_the_running_tool_takes(self):  # the control: passes on the old code too
        head = self.head_with_config(config_on_main(self, readyChecks=["STE lint", "A new ready check"]))
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 0, "a head stamp the running tool takes was refused: " + out)
        self.assertEqual(len(pass_lines(out)), 1, "the lint of a head stamp the running tool takes printed no single PASS line: " + out)

    def test_lane_lint_does_not_judge_a_pr_that_leaves_the_config_alone(self):  # the stamp the head inherits is not judged
        self.assertNotIn(UNKNOWN_REQUIRED, merge.PINNED_STRINGS, "premise: the running tool takes %r, so the inherited stamp is one it does not refuse" % UNKNOWN_REQUIRED)
        good = main_config_text(self)
        tm.put_base_config(self, config_on_main(self, requiredChecks=UNKNOWN_REQUIRED), takes_head=False)  # main holds the refused stamp when the lane is cut
        head = self.push_lane({"own.txt": "lane 7\n"}, from_main=True)  # the head inherits that stamp and changes no other file
        tm.put_base_config(self, good, takes_head=False)  # main is fixed after the cut
        inherited = tm.sh(self.other, "git", "show", "%s:%s" % (head, CONFIG_PATH))
        self.assertIn(UNKNOWN_REQUIRED, inherited, "precondition: the head does not hold the stamp the running tool refuses, so the case probes nothing")
        names = tm.sh(self.other, "git", "diff", "--name-only", "origin/main...%s" % head).split()
        self.assertNotIn(CONFIG_PATH, names, "precondition: the PR's diff against origin/main touches %s, so the case does not leave the stamp alone" % CONFIG_PATH)
        rc, text = self.lint_run("--lane-lint", "7", head=head, lacks_tip=True)
        self.assertEqual(rc, 0, "a PR that leaves the stamp alone was refused for the stamp its base held when it was cut: " + text)
        self.assertEqual(len(pass_lines(text)), 1, "the lint of a PR that leaves the stamp alone printed no single PASS line: " + text)
        self.assertNotIn(UNKNOWN_REQUIRED, text, "the lint named the inherited stamp's value, so the stamp was judged: " + text)

    def delete_config_on_lane(self):
        """The lane's head removes the stamp: one commit on origin/main that deletes it, so the diff against main names the file as deleted. -> the head."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/main")
        tm.sh(o, "git", "rm", "-q", CONFIG_PATH)
        tm.sh(o, "git", "commit", "-q", "-m", "lane: drop " + CONFIG_PATH)
        tm.sh(o, "git", "push", "-q", "-f", "origin", "feat")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def test_lane_lint_stops_with_the_config_line_when_the_base_cannot_be_fetched(self):
        head = self.push_lane({"own.txt": "lane 7\n"}, from_main=True)
        use_missing_base(self)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertNotEqual(rc, 0, "the lint passed on a PR whose base origin does not hold: " + out)
        self.assertEqual(pass_lines(out), [], "the lint printed a PASS line on a base it could not fetch: " + out)
        assert_unknown_config_line(self, out, head)

    def test_lane_lint_stops_with_the_config_line_when_the_diff_against_the_base_cannot_be_read(self):
        head = self.push_lane({"own.txt": "lane 7\n"}, from_main=True)  # the head touches no stamp: the diff is still needed to say so
        hits = []
        with head_config_read_fails("diff", hits):
            rc, out = self.run_lane("--lane-lint", "7")
        self.assertTrue(hits, "precondition: the refusal's diff read never ran, so the case probes nothing: " + out)
        self.assertNotEqual(rc, 0, "the lint passed although the diff that judges the config could not be read: " + out)
        self.assertEqual(pass_lines(out), [], "the lint printed a PASS line although the diff that judges the config could not be read: " + out)
        assert_unknown_config_line(self, out, head)

    def test_lane_lint_stops_with_the_config_line_when_the_head_config_cannot_be_shown(self):
        head = self.head_with_config(config_on_main(self, readyChecks=["STE lint", "A new ready check"]))  # a stamp the tool takes, so only the read fails
        self.assert_diff_touches_config(head)
        hits = []
        with head_config_read_fails("show", hits):
            rc, out = self.run_lane("--lane-lint", "7")
        self.assertTrue(hits, "precondition: the head stamp was never read, so the case probes nothing: " + out)
        self.assertNotEqual(rc, 0, "the lint passed although the head stamp could not be read: " + out)
        self.assertEqual(pass_lines(out), [], "the lint printed a PASS line although the head stamp could not be read: " + out)
        assert_unknown_config_line(self, out, head)

    def test_lane_lint_does_not_call_a_deleted_config_unknown(self):  # the control: passes on the old code too
        head = self.delete_config_on_lane()
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 0, "a PR that deletes the stamp was refused: " + out)
        self.assertEqual(len(pass_lines(out)), 1, "the lint of a PR that deletes the stamp printed no single PASS line: " + out)
        self.assertNotRegex(out, r"(?i)\bcould not be read\b|\bcannot be read\b", "a deleted stamp was read as unknown, but the base decides once the file is gone: " + out)

    def refusal_line(self, out, reason):
        """The one line of the run's output that quotes the parser's `reason` for the head stamp. Fails by name when none does."""
        lines = [line for line in out.splitlines() if reason in line]
        self.assertTrue(lines, "no line quotes the parser's reason %r: %s" % (reason, out))
        return lines[0]

    def test_lane_lint_refuses_a_deadlineMinutes_of_the_wrong_type_without_the_stable_clause(self):
        head = self.head_with_config(config_on_main(self, deadlineMinutes="45"))  # a string where a whole number is due: no tool version takes it
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not refuse a deadlineMinutes of the wrong type: " + out)
        line = self.refusal_line(out, "merge.deadlineMinutes must be a whole number")
        self.assertNotRegex(line, r"(?i)\bstable\b|not know|\bland\b|\bfirst\b|second (PR|pull request)",
                            "the refusal of a value of the wrong type says the tool at stable may not know it, a cause that does not hold here: " + line)
        self.assertRegex(line, r"(?i)\b(fix|correct)\b", "the refusal of a value of the wrong type gives no remedy to fix the value: " + line)

    def test_lane_lint_refuses_an_ignoreChecks_that_is_not_a_list_without_the_stable_clause(self):
        head = self.head_with_config(config_on_main(self, ignoreChecks="x"))  # a string where a list is due: no tool version takes it
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not refuse an ignoreChecks that is not a list: " + out)
        line = self.refusal_line(out, "merge.ignoreChecks must be a list")
        self.assertNotRegex(line, r"(?i)\bstable\b|not know|\bland\b|\bfirst\b|second (PR|pull request)",
                            "the refusal of a value of the wrong type says the tool at stable may not know it, a cause that does not hold here: " + line)
        self.assertRegex(line, r"(?i)\b(fix|correct)\b", "the refusal of a value of the wrong type gives no remedy to fix the value: " + line)

    def test_lane_lint_refuses_a_method_outside_the_known_set_with_both_causes_named(self):
        # method is a known key with a value the running tool does not take. The parser's result cannot tell a value a newer tool takes
        # from a typo, so the line names both: the stable clause, and the fix.
        head = self.head_with_config(config_on_main(self, method="fast"))
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not refuse a method outside the known set: " + out)
        line = self.refusal_line(out, "merge.method is not valid")
        self.assertRegex(line, r"(?i)\bstable\b", "the refusal does not name the tool at stable, the cause when a newer tool takes the value: " + line)
        self.assertRegex(line, r"(?i)not know", "the refusal does not say stable does not know the value, the cause when a newer tool takes it: " + line)
        self.assertRegex(line, r"(?i)\b(fix|correct)\b", "the refusal names only the stable cause: a value that is a typo has no remedy to fix it: " + line)

    def test_lane_lint_refuses_a_head_config_that_parses_as_json_but_is_not_an_object_as_not_an_object(self):
        for text in ("[]", "null", '{"merge": []}'):  # JSON that is not an object: a list, null, and a merge block that is a list
            with self.subTest(text=text):
                head = self.head_with_config(text)
                self.assert_diff_touches_config(head)
                rc, out = self.run_lane("--lane-lint", "7")
                self.assertEqual(rc, 1, "the lint did not refuse a head stamp of %s: %s" % (text, out))
                self.assertEqual(pass_lines(out), [], "a head stamp of %s still printed a PASS line: %s" % (text, out))
                lines = [l for l in out.splitlines() if CONFIG_PATH in l and head[:9] in l]  # the refusal names the file and the head it judged
                self.assertTrue(lines, "no line names %s on the head %s for a stamp of %s: %s" % (CONFIG_PATH, head[:9], text, out))
                line = lines[0]
                self.assertNotIn("not valid JSON", line, "the refusal says a stamp of %s, which parses as JSON, is not valid JSON: %s" % (text, line))
                self.assertIn("is not an object", line, "the refusal does not say the stamp of %s is not an object: %s" % (text, line))
                self.assertNotRegex(line, r"(?i)\bstable\b|not know|\bland\b|\bfirst\b|second (PR|pull request)",
                                    "the refusal of a stamp of %s, which is not an object, gives the stable clause, a cause that does not hold here: %s" % (text, line))

    def test_lane_lint_refusal_remedy_never_names_the_claude_settings_ref_variable(self):
        head = self.head_with_config(config_on_main(self, requiredChecks=UNKNOWN_REQUIRED))
        self.assert_diff_touches_config(head)
        rc, out = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not refuse a head stamp the running tool does not know, so there is no remedy to read: " + out)
        self.assertIn(REFUSED_REQUIRED, out, "the refusal does not quote the parser's reason, so there is no remedy to read: " + out)
        self.assertNotIn("CLAUDE_SETTINGS_REF", out, "the refusal's remedy names CLAUDE_SETTINGS_REF, the target a session must not set: " + out)


class MergeLockReasons(unittest.TestCase):
    """merge.MERGE_LOCK reads the lock reason of a merge tree: `merge tool, pid N`, and `merge tool, pid N, lane lint` for a lane lint's tree."""

    def test_the_lock_reads_the_plain_reason_and_the_lane_lint_reason(self):
        plain = merge.MERGE_LOCK.fullmatch("merge tool, pid 4242")
        self.assertIsNotNone(plain, "the plain merge lock reason no longer reads as a merge lock")
        self.assertEqual(plain.group(1), "4242")
        lane = merge.MERGE_LOCK.fullmatch("merge tool, pid 4242, lane lint")
        self.assertIsNotNone(lane, "the lane lint lock reason does not read as a merge lock, so its pid is never checked")
        self.assertEqual(lane.group(1), "4242")


if __name__ == "__main__":
    unittest.main()
