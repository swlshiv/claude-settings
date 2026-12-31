#!/usr/bin/env python3
"""Cases for hooks/session_setup.py, the shared checkout setup command (decision worktree-setup-is-per-repo).

    python3 hooks/test_session_setup.py

Each case drives the real command by subprocess in throwaway git repos under this run's folder, with no network. A step is a stub
script that logs `enter` and `exit` lines to a control folder; the files there make it fail or wait. A wait is on a file or a lock,
never a fixed sleep. A bounded "still running" wait is used only where the command gives no signal that it waits: load can make such
a case pass on bad code, never fail on good code.
"""
import datetime
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "lint"))
sys.path.insert(0, os.path.join(ROOT, "janitor"))
import _nowindow  # noqa: E402
import _test_git  # noqa: E402,F401  no commit signing in fixture repos
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run
import sweep  # noqa: E402  the reaper's own reads: a reusable tree is one it would remove

SCRIPT = os.path.join(HERE, "session_setup.py")
RUN = _test_temp.run_folder()
CAP = 120  # a hang guard, far above any run here
HANG = {"VERDICT_HANG_SECONDS": "5"}  # the hang stop, low
STILL_RUNNING = 3  # seconds a command that must wait is watched for an early exit
LOCKFILE = b"lock v1\n"

STUB = r'''
import os, sys, time
step, ctl, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
tree = os.path.realpath(os.getcwd())
name = os.path.basename(tree)


def log(word):
    with open(os.path.join(ctl, "log"), "a", encoding="utf-8") as f:
        f.write("%s|%s|%d|%d|%s\n" % (word, step, os.getpid(), os.getppid(), tree))


def flag(kind):
    return any(os.path.exists(os.path.join(ctl, p)) for p in ("%s-%s" % (kind, step), "%s-%s-%s" % (kind, step, name)))


log("enter")
opts = dict(zip(rest[0::2], rest[1::2]))
if "--touch" in opts:
    os.makedirs(os.path.dirname(opts["--touch"]) or ".", exist_ok=True)
    open(opts["--touch"], "a").close()
if "--make" in opts:
    os.makedirs(opts["--make"], exist_ok=True)
    open(os.path.join(opts["--make"], "built"), "w").close()
if flag("block"):
    end = time.monotonic() + 100
    while not os.path.exists(os.path.join(ctl, "release")) and time.monotonic() < end:
        time.sleep(0.02)
log("exit")
sys.exit(1 if flag("fail") else 0)
'''


def clean_env(extra=None):
    env = dict(os.environ)
    for key in list(env):
        if key in ("CLAUDE_CODE_REMOTE", "SESSION_SETUP_NESTED", "CLAUDE_PROJECT_DIR") or (
                key.startswith("GIT_") and not key.startswith("GIT_CONFIG_")):
            del env[key]
    home = os.path.join(RUN, "home")
    os.makedirs(home, exist_ok=True)
    env.update(HOME=home, USERPROFILE=home, CLAUDE_CONFIG_DIR=os.path.join(home, ".claude"), GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    env.update(extra or {})
    return env


def git(cwd, *args, check=True):
    done = _nowindow.run(["git", "-C", cwd, *args], capture_output=True, text=True, env=clean_env())
    if check and done.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(args), done.stderr))
    return done.stdout.strip() if check else done


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def read(path):
    with open(path, "rb") as f:
        return f.read()


def lock_file(path):
    """Take the OS file lock on `path` as the command does (hooks/ci_wake.py lock_key). The open fd, or None when another holds it."""
    fd = os.open(path, os.O_CREAT | os.O_RDWR)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def held(path):
    if not os.path.exists(path):
        return False
    fd = lock_file(path)
    if fd is None:
        return True
    os.close(fd)
    return False


def git_dir(tree):
    return os.path.realpath(os.path.join(tree, git(tree, "rev-parse", "--git-dir")))


def state(tree, name):
    return os.path.join(git_dir(tree), "session-setup", name)


def link_dir(target, link):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(target, link)
    else:
        os.symlink(target, link)


def can_clone():
    """True when this file system copies a folder copy-on-write with the command the contract names."""
    flag = {"darwin": ["-c"], "linux": ["--reflink=always"]}.get(sys.platform)
    if flag is None:
        return False
    probe = tempfile.mkdtemp(prefix="cow-", dir=RUN)
    write(os.path.join(probe, "a", "f"), b"x")
    return _nowindow.run(["cp", *flag, "-R", os.path.join(probe, "a"), os.path.join(probe, "b")], capture_output=True).returncode == 0


class Case(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.isfile(SCRIPT), "hooks/session_setup.py is not built")
        self.base = os.path.realpath(tempfile.mkdtemp(prefix="s-", dir=RUN))
        self.ctl = os.path.join(self.base, "ctl")
        os.makedirs(self.ctl)
        self.stub = os.path.join(self.base, "stub.py")
        write(self.stub, STUB)
        self.procs = []
        self.addCleanup(self.drain)

    def drain(self):
        self.flag("release")
        for proc in self.procs:
            try:
                proc.communicate(timeout=CAP)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
        self.wait_for(lambda: all(not _test_temp.pid_alive(int(e[2])) or self.exited(e) for e in self.entries()),
                      "every stub step to end")

    # -------------------------------------------------------------- fixtures

    def step(self, name="deps", kinds=("worktree", "cloud-clone"), args=(), **fields):
        out = {"name": name, "kinds": list(kinds), "run": [sys.executable, self.stub, name, self.ctl, *args]}
        out.update(fields)
        return out

    def clone_step(self, **fields):
        return self.step("Node Deps", args=("--make", "node_modules"), input="lock", done="node_modules/.done",
                         clone="node_modules", **fields)

    def repo(self, steps, files=None):
        """An origin, and `main`: a clone of it. `steps` is the step list, or raw text for the steps file, or None for no file."""
        origin, seed, main = (os.path.join(self.base, n) for n in ("origin.git", "seed", "main"))
        git(self.base, "init", "-q", "--bare", "-b", "main", origin)
        git(self.base, "init", "-q", "-b", "main", seed)
        write(os.path.join(seed, ".gitignore"), ".claude/\nnode_modules\nout/\n*.env\n.env\nsecret/\nother.log\n")
        write(os.path.join(seed, "lock"), LOCKFILE)
        write(os.path.join(seed, "sub", "f"), "f\n")
        if steps is not None:
            write(os.path.join(seed, ".session-setup.json"),
                  steps if isinstance(steps, str) else json.dumps({"steps": steps}))
        for rel, data in (files or {}).items():
            write(os.path.join(seed, rel), data)
        git(seed, "add", "-A")
        git(seed, "commit", "-qm", "one")
        git(seed, "remote", "add", "origin", origin)
        git(seed, "push", "-q", "origin", "main")
        git(self.base, "clone", "-q", origin, main)
        self.seed, self.main = seed, main
        return main

    def advance_origin(self):
        write(os.path.join(self.seed, "more-%d" % len(os.listdir(self.seed))), "x\n")
        git(self.seed, "add", "-A")
        git(self.seed, "commit", "-qm", "more")
        git(self.seed, "push", "-q", "origin", "main")
        return git(self.seed, "rev-parse", "HEAD")

    def worktree(self, name="wt", of=None):
        path = os.path.join(self.base, name)
        git(of or self.main, "worktree", "add", "-q", "-b", "b-" + name, path)
        return path

    # -------------------------------------------------------------- driving

    def popen(self, *args, payload=None, cwd=None, env=None):
        proc = _nowindow.Popen([sys.executable, SCRIPT, *args], cwd=cwd or self.base, env=clean_env(env),
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if payload is not None:
            text = payload if isinstance(payload, str) else json.dumps(payload)
            proc.stdin.write(text.encode("utf-8"))
        proc.stdin.close()
        proc.stdin = None
        # A background runner must not hold these pipes: communicate() would then wait for it, and a blocked step shows as a timeout.
        self.procs.append(proc)
        return proc

    def finish(self, proc):
        try:
            out, err = proc.communicate(timeout=CAP)
        except subprocess.TimeoutExpired:
            self.fail("the command did not end within %d s: %s" % (CAP, proc.args[2:]))
        self.procs.remove(proc)
        err = err.decode("utf-8", "replace")
        self.assertNotIn("Traceback", err, "the command crashed")  # a crash must never read as "nothing ran"
        return proc.returncode, out.decode("utf-8", "replace"), err

    def cmd(self, *args, **kwargs):
        return self.finish(self.popen(*args, **kwargs))

    def start(self, tree, **kwargs):
        rc, out, err = self.cmd("start", payload={"cwd": tree}, **kwargs)
        self.assertEqual(rc, 0, "start exited non-zero:\n" + out + err)
        return out + err

    def run_wait(self, tree, **kwargs):
        rc, out, err = self.cmd("run", "--wait", "--tree", tree, **kwargs)
        return rc, out + err

    def assert_runs(self, proc, why):
        with self.assertRaises(subprocess.TimeoutExpired, msg=why):
            proc.wait(timeout=STILL_RUNNING)

    # -------------------------------------------------------------- observing

    def flag(self, name):
        write(os.path.join(self.ctl, name), "")

    def entries(self):
        try:
            text = read(os.path.join(self.ctl, "log")).decode("utf-8")
        except FileNotFoundError:
            return []
        return [line.split("|") for line in text.splitlines()]

    def exited(self, entry):
        return any(e[0] == "exit" and e[2] == entry[2] for e in self.entries())

    def entered(self, step=None, tree=None):
        return [e for e in self.entries() if e[0] == "enter" and (step is None or e[1] == step)
                and (tree is None or e[4] == os.path.realpath(tree))]

    def wait_for(self, condition, what):
        end = time.monotonic() + CAP
        while not condition():
            if time.monotonic() > end:
                self.fail("waited %d s for %s" % (CAP, what))
            time.sleep(0.02)


class Kinds(Case):
    def test_main_checkout_runs_nothing_from_root_or_subfolder(self):
        main = self.repo([self.clone_step()])
        sentinel = os.path.join(main, "node_modules", "sentinel")
        write(sentinel, "keep")
        for tree in (main, os.path.join(main, "sub")):
            self.start(tree)
            rc, out = self.run_wait(tree)
            self.assertEqual(rc, 0, "run --wait in the main checkout exited non-zero:\n" + out)
            self.assertTrue(out.strip(), "run --wait in the main checkout did not say that it runs nothing")
        self.assertEqual(self.entries(), [], "a step ran in the main checkout")
        self.assertEqual(os.listdir(os.path.join(main, "node_modules")), ["sentinel"], "the main checkout's folder changed")
        self.assertEqual(read(sentinel), b"keep")

    def test_payload_cwd_wins_over_process_folder_and_tree_flag(self):
        main = self.repo([self.step()])
        wt = self.worktree()
        rc, out, err = self.cmd("start", "--tree", main, payload={"cwd": os.path.join(wt, "sub")}, cwd=main)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([e[4] for e in self.entered()], [wt], "the step did not run once, at the top of the payload's worktree")

    def test_unreadable_payload_falls_back_to_tree_flag(self):
        self.repo([self.step()])
        wt = self.worktree()
        rc, out, err = self.cmd("start", "--tree", wt, payload="not json")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(self.entered(tree=wt)), 1, "--tree was not used with an unreadable payload")

    def test_no_payload_and_no_tree_runs_nothing(self):
        self.repo([self.step()])
        wt = self.worktree()
        rc, out, err = self.cmd("start", cwd=wt)
        self.assertEqual(rc, 0, out + err)
        self.cmd("run", "--wait", cwd=wt, payload={"cwd": wt})  # run never reads stdin
        self.assertEqual(self.entries(), [], "a step ran from the process folder, or run read stdin")

    def test_cloud_clone_runs_its_steps_and_keeps_its_branch(self):
        main = self.repo([self.step("cloud", ["cloud-clone"]), self.step("tree", ["worktree"])])
        self.advance_origin()
        before = (git(main, "symbolic-ref", "HEAD"), git(main, "rev-parse", "HEAD"))
        self.start(main, env={"CLAUDE_CODE_REMOTE": "true"})
        self.assertEqual([e[1] for e in self.entered()], ["cloud"], "a cloud clone did not run exactly its own steps")
        self.assertEqual((git(main, "symbolic-ref", "HEAD"), git(main, "rev-parse", "HEAD")), before, "the branch moved")
        probe = ("import json, sys\nsys.path.insert(0, %r)\nimport session_setup\n"
                 "kind = session_setup.locate(sys.argv[1]).kind\nprint(json.dumps([kind, 'guard_core' in sys.modules]))\n" % HERE)
        done = _nowindow.run([sys.executable, "-c", probe, main], capture_output=True, text=True,
                             env=clean_env({"CLAUDE_CODE_REMOTE": "true"}))
        self.assertEqual(done.returncode, 0, "the load probe failed:\n" + done.stderr)
        kind, loaded = json.loads(done.stdout)
        self.assertEqual(kind, "cloud-clone", "the probe did not reach the cloud read")
        self.assertFalse(loaded, "the cloud read of session_setup loads guard_core, a large module, to read one variable")

    def test_worktree_inside_a_cloud_clone_is_a_worktree(self):
        self.repo([self.step("cloud", ["cloud-clone"]), self.step("tree", ["worktree"])])
        wt = self.worktree()
        self.start(wt, env={"CLAUDE_CODE_REMOTE": "true"})
        self.assertEqual([e[1] for e in self.entered()], ["tree"], "a worktree in a cloud clone did not get the worktree steps only")


class StepsFile(Case):
    def test_no_steps_file_runs_nothing_and_exits_zero(self):
        self.repo(None)
        wt = self.worktree()
        self.assertEqual(self.start(wt).strip(), "", "start printed for a repo with no steps file")
        rc, out = self.run_wait(wt)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.entries(), [])

    def test_bad_steps_file_runs_no_step_and_says_so(self):
        self.repo([])
        wt = self.worktree()
        good = self.step("good")
        bad = {
            "bad JSON": '{"steps": [',
            "unknown step field": {"steps": [good, self.step("b", nope=1)]},
            "unknown top field": {"steps": [good], "nope": 1},
            "steps not a list": {"steps": "x"},
            "name not a string": {"steps": [good, dict(self.step("b"), name=3)]},
            "run not a list": {"steps": [good, dict(self.step("b"), run="echo hi")]},
            "kinds not a list": {"steps": [good, dict(self.step("b"), kinds="worktree")]},
            "background not a bool": {"steps": [good, self.step("b", background="yes")]},
            "input without done": {"steps": [good, self.step("b", input="lock")]},
            "clone without input": {"steps": [good, self.step("b", done="out/d", clone="out")]},
            "two steps with one log name": {"steps": [good, self.step("Node Deps"), self.step("node  deps")]},
        }
        for label, data in bad.items():
            with self.subTest(label):
                write(os.path.join(wt, ".session-setup.json"), data if isinstance(data, str) else json.dumps(data))
                out = self.start(wt)
                self.assertEqual(self.entries(), [], "a step ran from a bad steps file")
                self.assertIn(".session-setup.json", out, "start did not say that the steps file is refused")


    def test_two_steps_of_one_kind_with_one_clone_folder_are_invalid(self):
        self.repo([])
        wt = self.worktree()

        def pair(second_kind):
            steps = [self.step(n, [k], input="lock", done="node_modules/.done", clone="node_modules",
                               args=("--make", "node_modules")) for n, k in (("a", "worktree"), ("b", second_kind))]
            write(os.path.join(wt, ".session-setup.json"), json.dumps({"steps": steps}))
            return self.start(wt)

        out = pair("worktree")
        self.assertEqual(self.entries(), [], "a step ran from a file that names one clone folder twice")
        self.assertIn(".session-setup.json", out)
        pair("cloud-clone")
        self.assertEqual([e[1] for e in self.entered()], ["a"], "one folder in two kinds made the file invalid")


class Done(Case):
    def test_done_with_input_holds_the_digest_and_a_moved_lockfile_owes_the_step(self):
        self.repo([self.step(args=("--make", "out"), input="lock", done="out/receipt")])
        wt = self.worktree()
        rc, out = self.run_wait(wt)
        self.assertEqual(rc, 0, out)
        receipt = os.path.join(wt, "out", "receipt")
        self.assertEqual(read(receipt), (hashlib.sha256(LOCKFILE).hexdigest() + "\n").encode())
        self.assertEqual(self.start(wt).strip(), "", "a complete step printed a line")
        self.assertEqual(len(self.entered()), 1, "a complete step ran again")
        write(os.path.join(wt, "lock"), b"lock v2\n")
        self.run_wait(wt)
        self.assertEqual(len(self.entered()), 2, "a moved lockfile did not owe the step")
        self.assertEqual(read(receipt), (hashlib.sha256(b"lock v2\n").hexdigest() + "\n").encode())

    def test_step_with_no_done_runs_at_every_start(self):
        self.repo([self.step()])
        wt = self.worktree()
        self.start(wt)
        self.start(wt)
        self.assertEqual(len(self.entered()), 2)

    def test_failed_step_that_wrote_done_is_owed_again(self):
        self.repo([self.step(args=("--touch", "out/done"), done="out/done")])
        wt = self.worktree()
        self.flag("fail-deps")
        self.start(wt)
        os.remove(os.path.join(self.ctl, "fail-deps"))
        self.start(wt)
        self.assertEqual(len(self.entered()), 2, "a failed step's marker did not make it run again")
        self.assertFalse(os.path.exists(state(wt, "deps.started")), "a good run left the started marker")


    def test_step_that_passes_and_leaves_no_done_file_has_failed(self):
        self.repo([self.step(done="out/never")])
        wt = self.worktree()
        rc, out = self.run_wait(wt)
        self.assertNotEqual(rc, 0, "a step with no done file read as complete:\n" + out)
        self.assertIn("deps", out)


class Failure(Case):
    def test_start_exits_zero_and_names_the_failed_step_and_run_wait_fails(self):
        self.repo([self.step("broken-one"), self.step("fine")])
        wt = self.worktree()
        self.flag("fail-broken-one")
        self.assertIn("broken-one", self.start(wt), "start did not name the failed step")
        rc, out = self.run_wait(wt)
        self.assertNotEqual(rc, 0, "run --wait exited 0 with a failed step:\n" + out)

    def test_launchers_pass_arguments_and_exit_code_through(self):
        self.repo([self.step()])
        wt = self.worktree()
        self.flag("fail-deps")
        if os.name == "nt":
            argv = ["cmd", "/c", os.path.join(ROOT, "bin", "session-setup.cmd")]
        else:
            argv = [os.path.join(ROOT, "bin", "session-setup")]
        self.assertTrue(os.path.isfile(argv[-1]), "bin/session-setup is not built")
        done = _nowindow.run(argv + ["run", "--wait", "--tree", wt], capture_output=True, env=clean_env(), timeout=CAP)
        self.assertEqual(len(self.entered(tree=wt)), 1, "the launcher did not pass the arguments on")
        self.assertNotEqual(done.returncode, 0, "the launcher lost the exit code")


class Clone(Case):
    """`main` holds an installed node_modules with `from-main`; the stub's own install makes `built`."""

    def prepare(self, receipt=None):
        self.repo([self.clone_step()])
        modules = os.path.join(self.main, "node_modules")
        write(os.path.join(modules, "from-main"), "m")
        write(os.path.join(modules, ".done"), receipt or hashlib.sha256(LOCKFILE).hexdigest() + "\n")
        return self.worktree()

    def assert_installed(self, wt, cloned):
        rc, out = self.run_wait(wt)
        self.assertEqual(rc, 0, out)
        modules = os.path.join(wt, "node_modules")
        lock = read(os.path.join(wt, "lock"))
        self.assertEqual(read(os.path.join(modules, ".done")), (hashlib.sha256(lock).hexdigest() + "\n").encode())
        have = (os.path.exists(os.path.join(modules, "from-main")), os.path.exists(os.path.join(modules, "built")))
        if cloned:
            self.assertEqual((have, len(self.entered())), ((True, False), 0), "main's folder was not cloned in place of the run")
        else:
            self.assertEqual((have, len(self.entered())), ((False, True), 1), "the step did not run in place of a clone")
        self.assertEqual(sorted(n for n in os.listdir(wt) if "node_modules" in n), ["node_modules"], "a temporary copy stayed")

    def test_matching_inputs_and_receipt_clone_main_where_the_file_system_can(self):
        self.assert_installed(self.prepare(), can_clone())

    def test_stale_receipt_in_main_is_not_cloned(self):
        self.assert_installed(self.prepare(receipt="0" * 64 + "\n"), False)

    def test_started_marker_in_main_is_not_cloned(self):
        wt = self.prepare()
        write(state(self.main, "node-deps.started"), "")
        self.assert_installed(wt, False)

    def test_different_inputs_are_not_cloned(self):
        wt = self.prepare()
        write(os.path.join(wt, "lock"), b"lock v2\n")
        self.assert_installed(wt, False)

    def test_linked_clone_folder_is_refused_and_its_target_untouched(self):
        wt = self.prepare()
        target = os.path.join(self.base, "elsewhere")
        write(os.path.join(target, "theirs"), "t")
        write(os.path.join(target, ".done"), "0" * 64 + "\n")  # stale, so only the link stops the run
        link = os.path.join(wt, "node_modules")
        link_dir(target, link)
        rc, out = self.run_wait(wt)
        self.assertEqual(sorted(os.listdir(target)), [".done", "theirs"], "the link's target changed")
        self.assertEqual(self.entries(), [], "the step ran on a linked folder")
        self.assertEqual(os.path.realpath(link), os.path.realpath(target), "the link was replaced")
        self.assertIn("Node Deps", out, "the refused step is not named")
        self.assertNotEqual(rc, 0, "run --wait exited 0 with a refused step")

    def test_folder_with_no_done_and_no_marker_is_left_alone(self):
        wt = self.prepare()
        write(os.path.join(wt, "node_modules", "mine"), "p")
        self.assertEqual(self.start(wt).strip(), "", "start reported a person's own install")
        rc, out = self.run_wait(wt)
        self.assertEqual((rc, out.strip()), (0, ""), "a person's own install did not count as complete")
        self.assertEqual(os.listdir(os.path.join(wt, "node_modules")), ["mine"], "a person's own install changed")
        self.assertEqual(self.entries(), [], "the step ran over a person's own install")

    def tracked_clone_folder(self):
        """A worktree whose ignored `clone` folder holds a file that git tracks, and no `done`."""
        self.repo([self.step(args=("--make", "node_modules"), input="lock", done="node_modules/.done", clone="node_modules")])
        wt = self.worktree()
        write(os.path.join(wt, "node_modules", ".gitkeep"), "")
        git(wt, "add", "-f", "node_modules/.gitkeep")
        return wt

    def assert_tracked_folder_refused(self, wt):
        rc, out = self.run_wait(wt)
        self.assertIn("deps", out, "the refused step is not named")
        self.assertNotEqual(rc, 0, "run --wait exited 0:\n" + out)
        self.assertEqual((os.listdir(os.path.join(wt, "node_modules")), self.entries()), ([".gitkeep"], []),
                         "the step ran, or the folder changed")

    def test_clone_folder_with_a_tracked_file_is_refused_with_and_without_a_marker(self):
        wt = self.tracked_clone_folder()
        for marker in (False, True):
            with self.subTest(marker=marker):
                if marker:
                    write(state(wt, "deps.started"), "")
                self.assert_tracked_folder_refused(wt)

    def test_leftover_clone_folder_in_the_state_folder_is_removed_when_main_is_not_ready(self):
        wt = self.prepare(receipt="0" * 64 + "\n")
        leftover = state(wt, "node-deps.clone")
        write(os.path.join(leftover, "half"), "h")
        self.assert_installed(wt, False)
        self.assertFalse(os.path.exists(leftover), "a killed clone's folder stayed in the state folder")

    def test_no_folder_in_the_tree_is_deleted(self):
        wt = self.prepare()
        theirs = os.path.join(wt, "node_modules.session-setup-tmp", "theirs")
        write(theirs, "t")
        rc, out = self.run_wait(wt)
        self.assertEqual(rc, 0, out)
        self.assertTrue(os.path.exists(theirs), "the command deleted a folder in the tree")


class Paths(Case):
    """`done`, `input` and `clone` stay inside the tree, and `done` and `clone` are paths git ignores."""

    def put(self, wt, *steps):
        write(os.path.join(wt, ".session-setup.json"), json.dumps({"steps": list(steps)}))

    def assert_refused(self, wt, name="deps"):
        before = (len(self.entries()), git(wt, "status", "--porcelain", "--ignored"))
        rc, out = self.run_wait(wt)
        self.assertEqual((len(self.entries()), git(wt, "status", "--porcelain", "--ignored")), before,
                         "the step ran or the tree was written")
        self.assertNotEqual(rc, 0, "run --wait exited 0:\n" + out)
        self.assertIn(name, out, "the refused step is not named")

    def test_done_or_clone_that_git_does_not_ignore_or_tracks_refuses_the_step(self):
        self.repo([])
        wt = self.worktree()
        write(os.path.join(wt, "out", "kept"), "k")
        git(wt, "add", "-f", "out/kept")
        table = {
            "done not ignored": self.step(args=("--touch", "seen/done"), done="seen/done"),
            "done tracked": self.step(args=("--touch", "out/kept"), done="out/kept", input="lock"),
            "clone not ignored": self.step(args=("--make", "unlisted"), done="out/d", input="lock", clone="unlisted"),
        }
        for label, step in table.items():
            with self.subTest(label):
                self.put(wt, step)
                self.assert_refused(wt)

    def test_done_equal_to_input_makes_the_steps_file_invalid(self):
        self.repo([])
        wt = self.worktree()
        write(os.path.join(wt, "out", "lockx"), LOCKFILE)
        self.put(wt, self.step("good"), self.step(done="out/lockx", input="out/lockx"))
        out = self.start(wt)
        self.assertEqual((self.entries(), read(os.path.join(wt, "out", "lockx"))), ([], LOCKFILE),
                         "a step ran, or the lockfile was written over")
        self.assertIn(".session-setup.json", out)

    def test_absolute_or_dotdot_paths_make_the_steps_file_invalid(self):
        self.repo([])
        wt = self.worktree()
        outside = os.path.join(self.base, "outside")
        for field in ("done", "input", "clone"):
            for label, value in (("absolute", outside), ("dotdot", "../outside")):
                with self.subTest(field=field, value=label):
                    fields = {"done": "out/d", "input": "lock", field: value}
                    self.put(wt, self.step("good"), self.step(args=("--make", "out"), **fields))
                    out = self.start(wt)
                    self.assertEqual(self.entries(), [], "a step ran")
                    self.assertFalse(os.path.exists(outside), "something outside the tree was written")
                    self.assertIn(".session-setup.json", out)

    def linked_folder(self):
        self.repo([])
        wt = self.worktree()
        target = os.path.join(self.base, "elsewhere")
        write(os.path.join(target, "lockfile"), LOCKFILE)
        link_dir(target, os.path.join(wt, "lnk"))
        return wt, target

    def test_done_behind_a_link_is_refused_with_no_input(self):
        wt, target = self.linked_folder()
        self.put(wt, self.step(args=("--touch", "lnk/done"), done="lnk/done"))
        self.assert_refused(wt)
        self.assertEqual(os.listdir(target), ["lockfile"], "something outside the tree was written")

    def test_input_behind_a_link_is_refused(self):
        wt, target = self.linked_folder()
        self.put(wt, self.step(input="lnk/lockfile", done="out/d"))
        self.assert_refused(wt)
        self.assertEqual(os.listdir(target), ["lockfile"], "something outside the tree was written")


class Runner(Case):
    def blocked_start(self, **step):
        """A worktree whose background step is running and waits for `release`."""
        self.repo([self.step("Node Deps", background=True, **step)])
        wt = self.worktree()
        self.flag("block-Node Deps")
        out = self.start(wt)
        self.wait_for(lambda: self.entered(), "the background step to start")
        return wt, out

    def shape(self):
        return [e[0] for e in self.entries()]

    def kill(self, pid):
        os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))

    def test_background_step_returns_at_once_and_names_its_log(self):
        wt, out = self.blocked_start()
        self.assertEqual(self.shape(), ["enter"], "start waited for the background step")
        self.assertIn("node-deps.log", out, "the background step's line does not name its log")

    def test_two_starts_at_once_launch_one_install(self):
        self.repo([self.step(background=True, args=("--touch", "out/done"), done="out/done")])
        wt = self.worktree()
        self.flag("block-deps")
        both = [self.popen("start", payload={"cwd": wt}) for _ in range(2)]
        self.assertEqual([self.finish(p)[0] for p in both], [0, 0])
        self.wait_for(lambda: self.entered(), "the background step to start")
        self.assertTrue(held(state(wt, "lock")), "no runner lock is held while the step runs")
        rc, out, err = self.cmd("run", "--tree", wt)
        self.assertEqual(rc, 1, "run without --wait did not exit 1 while another run holds the tree:\n" + out + err)
        waiter = self.popen("run", "--wait", "--tree", wt)
        self.assert_runs(waiter, "run --wait did not wait for the runner that works")
        self.flag("release")
        rc, out, err = self.finish(waiter)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.shape(), ["enter", "exit"], "more than one install was launched")

    def test_killed_runner_leaves_the_marker_and_the_next_start_runs_the_step_again(self):
        wt, _ = self.blocked_start(args=("--touch", "out/done"), done="out/done")
        child, runner = int(self.entries()[0][2]), int(self.entries()[0][3])
        self.kill(runner)
        if _test_temp.pid_alive(child):
            try:
                self.kill(child)
            except OSError:
                pass  # it died with its runner
        self.wait_for(lambda: not held(state(wt, "lock")), "the lock to be free after the kill")
        self.assertTrue(os.path.exists(state(wt, "node-deps.started")), "a killed run left no started marker")
        os.remove(os.path.join(self.ctl, "block-Node Deps"))
        self.start(wt)
        self.wait_for(lambda: self.shape() == ["enter", "enter", "exit"], "the next start to run the step again")

    @unittest.skipIf(os.name == "nt", "Windows frees a killed runner's byte lock while its child may still run")
    def test_child_of_a_killed_runner_keeps_the_lock_until_it_ends(self):
        wt, _ = self.blocked_start(args=("--touch", "out/done"), done="out/done")
        child, runner = int(self.entries()[0][2]), int(self.entries()[0][3])
        self.kill(runner)
        self.wait_for(lambda: not _test_temp.pid_alive(runner), "the runner to end")
        self.assertTrue(_test_temp.pid_alive(child), "the step's child died with its runner")
        self.assertTrue(held(state(wt, "lock")), "the lock was freed while the first step's child lives")
        self.start(wt)
        waiter = self.popen("run", "--wait", "--tree", wt)
        self.assert_runs(waiter, "run --wait did not wait while the first child lives")
        self.assertEqual(self.shape(), ["enter"], "a second install started while the first child lives")
        self.flag("release")
        rc, out, err = self.finish(waiter)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.shape(), ["enter", "exit", "enter", "exit"], "the installs overlapped, or the step was not run again")


class Create(Case):
    def create(self, name, cwd=None, args=(), **kwargs):
        return self.cmd("create", *args, payload={"cwd": cwd or self.main, "name": name}, **kwargs)

    def made(self, name, **kwargs):
        rc, out, err = self.create(name, **kwargs)
        path = os.path.join(self.main, ".claude", "worktrees", name)
        self.assertEqual(rc, 0, "create failed:\n" + out + err)
        lines = out.splitlines()
        self.assertEqual(len(lines), 1, "stdout holds more than the path: %r" % out)
        self.assertEqual(os.path.realpath(lines[0]), os.path.realpath(path))
        self.assertEqual(git(path, "symbolic-ref", "--short", "HEAD"), "worktree-" + name)
        return path, err

    def assert_no_upstream(self, name):
        found = git(self.main, "config", "--get", "branch.worktree-%s.remote" % name, check=False)
        self.assertNotEqual(found.returncode, 0, "an upstream is set: " + found.stdout)

    def registered(self):
        return [line for line in git(self.main, "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]

    def test_four_creates_at_once_all_succeed_with_no_upstream(self):
        self.repo([self.step()])
        names = ["w0", "w1", "w2", "w3"]
        procs = [self.popen("create", payload={"cwd": self.main, "name": n}) for n in names]
        for name, proc in zip(names, procs):
            rc, out, err = self.finish(proc)
            self.assertEqual(rc, 0, out + err)
            path = os.path.join(self.main, ".claude", "worktrees", name)
            self.assertEqual([os.path.realpath(x) for x in out.splitlines()], [os.path.realpath(path)])
            self.assertEqual(len(self.entered(tree=path)), 1, "the new tree did not get its step")
            self.assert_no_upstream(name)

    def test_add_runs_under_the_add_lock(self):
        self.repo([])
        lock = os.path.join(git_dir(self.main), "session-setup-add.lock")
        seen = os.path.join(self.base, "add-lock-seen")
        probe = os.path.join(self.base, "probe.py")
        write(probe, "import sys\nsys.path.insert(0, %r)\nimport test_session_setup as t\n"
                     "open(%r, 'w').write('held' if t.held(%r) else 'free')\n" % (HERE, seen, lock))
        hook = os.path.join(self.main, ".git", "hooks", "post-checkout")  # it runs inside `git worktree add`
        write(hook, "#!/bin/sh\n'%s' '%s'\n" % tuple(x.replace("\\", "/") for x in (sys.executable, probe)))
        os.chmod(hook, 0o755)
        self.made("a")
        self.assertEqual(read(seen), b"held", "`git worktree add` ran without the add lock")

    def test_a_running_step_does_not_hold_the_add_lock(self):
        self.repo([self.step()])
        self.flag("block-deps-a")
        first = self.popen("create", payload={"cwd": self.main, "name": "a"})
        self.wait_for(lambda: self.entered(), "the first create's step")
        self.made("b")
        self.assertIsNone(first.poll(), "the second create waited for the first one's step")

    def test_new_tree_starts_at_the_fetched_default_branch(self):
        self.repo([])
        tip = self.advance_origin()
        write(os.path.join(self.main, "local-only"), "l")
        git(self.main, "add", "-A")
        git(self.main, "commit", "-qm", "local")
        path, _ = self.made("a")
        self.assertEqual(git(path, "rev-parse", "HEAD"), tip, "the tree is not at origin's default branch")

    def test_failed_fetch_uses_the_last_fetched_default_branch_and_says_so(self):
        self.repo([])
        last = git(self.main, "rev-parse", "origin/main")
        write(os.path.join(self.main, "local-only"), "l")
        git(self.main, "add", "-A")
        git(self.main, "commit", "-qm", "local")
        git(self.main, "remote", "set-url", "origin", os.path.join(self.base, "gone.git"))
        path, err = self.made("a")
        self.assertEqual(git(path, "rev-parse", "HEAD"), last)
        self.assertIn("fetch", err.lower(), "the failed fetch is not reported")

    def test_no_fetched_branch_uses_head(self):
        self.repo([])
        git(self.main, "remote", "remove", "origin")
        path, _ = self.made("a")
        self.assertEqual(git(path, "rev-parse", "HEAD"), git(self.main, "rev-parse", "HEAD"))

    def test_a_tree_on_disk_is_reused_as_it_stands(self):
        self.repo([self.step()])
        path, _ = self.made("a")
        head = git(path, "rev-parse", "HEAD")
        write(os.path.join(path, "work"), "w")
        self.advance_origin()
        self.made("a")
        self.assertEqual((read(os.path.join(path, "work")), git(path, "rev-parse", "HEAD")), (b"w", head))
        self.assertEqual(len(self.entered(tree=path)), 2, "reusing the tree did not run the start steps")

    def test_a_registered_tree_whose_folder_is_gone_is_made_again(self):
        self.repo([])
        path, _ = self.made("a")
        os.rename(path, os.path.join(self.base, "moved-away"))
        self.made("a")
        self.assertTrue(os.path.isfile(os.path.join(path, "lock")), "the tree was not made again")

    def test_an_existing_branch_is_checked_out_as_it_stands_from_another_worktree(self):
        self.repo([])
        old = git(self.main, "rev-parse", "HEAD")
        git(self.main, "branch", "worktree-old", old)
        self.advance_origin()
        path, _ = self.made("old", cwd=self.worktree())  # the path is under main, not under the caller's tree
        self.assertEqual(git(path, "rev-parse", "HEAD"), old, "the branch was moved")

    def test_a_bad_name_makes_nothing_and_a_good_one_is_allowed(self):
        self.repo([])
        self.made("b")  # "a/../b" names this tree once the path is read
        before = (self.registered(), git(self.main, "branch", "--list"))
        for name in ("", "/abs", "a/../b", "..", "a b", "a;b", "caf\u00e9"):
            with self.subTest(name=name):
                rc, out, err = self.create(name)
                self.assertEqual((rc, out), (1, ""), "a bad name was not refused:\n" + err)
                self.assertEqual((self.registered(), git(self.main, "branch", "--list")), before, "a bad name made something")
        self.made("Ok-1._x/y")

    def test_a_failed_step_still_creates(self):
        self.repo([self.step("broken-one")])
        self.flag("fail-broken-one")
        _, err = self.made("a")
        self.assertIn("broken-one", err, "the failed step is not named")

    def test_start_with_the_nested_variable_does_nothing(self):
        self.repo([self.step()])
        wt = self.worktree()
        out = self.start(wt, env={"SESSION_SETUP_NESTED": "1"})
        self.assertEqual((self.entries(), out.strip()), ([], ""))

    def test_a_post_checkout_hook_that_calls_start_does_not_run_steps_twice(self):
        self.repo([self.step()])
        seen = os.path.join(self.base, "hook-ran")
        hook = os.path.join(self.main, ".git", "hooks", "post-checkout")
        write(hook, "#!/bin/sh\n: > '%s'\n'%s' '%s' start --tree \"$(pwd)\" </dev/null >&2\n"
              % tuple(p.replace("\\", "/") for p in (seen, sys.executable, SCRIPT)))
        os.chmod(hook, 0o755)
        path, _ = self.made("a")
        self.assertTrue(os.path.exists(seen), "the hook did not run, so the case proved nothing")
        self.assertEqual(len(self.entered(tree=path)), 1, "the steps ran twice")

    def hang_hook(self, name, body):
        hook = os.path.join(self.main, ".git", "hooks", name)
        write(hook, "#!/bin/sh\n" + body + "\n")
        os.chmod(hook, 0o755)

    def test_included_file_under_a_clone_folder_is_not_copied(self):
        self.repo([self.clone_step()], files={".worktreeinclude": ".env\nnode_modules/extra\n"})
        write(os.path.join(self.main, ".env"), "e")
        write(os.path.join(self.main, "node_modules", "extra"), "x")  # main has no receipt, so the step runs
        path, _ = self.made("a")
        got = {rel: os.path.exists(os.path.join(path, rel)) for rel in (".env", "node_modules/extra", "node_modules/built")}
        self.assertEqual(got, {".env": True, "node_modules/extra": False, "node_modules/built": True})

    def test_a_hung_fetch_counts_as_failed(self):
        self.repo([self.step()])
        last = git(self.main, "rev-parse", "origin/main")
        hang = os.path.join(self.base, "hang.py")
        write(hang, "import time\ntime.sleep(200)\n")  # past CAP, so only the hang stop ends it in time
        git(self.main, "config", "core.sshCommand", "'%s' '%s'" % tuple(x.replace("\\", "/") for x in (sys.executable, hang)))
        git(self.main, "config", "ssh.variant", "simple")
        git(self.main, "remote", "set-url", "origin", "ssh://example.invalid/x.git")
        path, err = self.made("a", env=HANG)
        self.assertEqual(git(path, "rev-parse", "HEAD"), last)
        self.assertIn("fetch", err.lower(), "the hung fetch is not reported")
        self.assertEqual(len(self.entered(tree=path)), 1, "the steps did not run")

    def test_an_add_that_hangs_after_the_tree_is_made_still_prints_the_path(self):
        self.repo([self.step()])
        self.hang_hook("post-checkout", "sleep 60")
        path, err = self.made("a", env=HANG)
        self.assertIn("worktree add", err, "what failed is not said")
        self.assertEqual(len(self.entered(tree=path)), 1, "the steps did not run")

    def test_an_add_that_hangs_with_no_tree_exits_one(self):
        self.repo([])
        self.hang_hook("reference-transaction",
                       'while read a b ref; do case "$ref" in refs/heads/worktree-*) sleep 60;; esac; done')
        rc, out, err = self.create("a", env=HANG)
        self.assertEqual((rc, out), (1, ""), err)

    def test_the_fetch_gives_up_on_a_stalled_transfer(self):
        self.repo([])
        self.advance_origin()  # so the fetch moves a ref and the hook runs inside it
        seen = os.path.join(self.base, "fetch-config")
        self.hang_hook("reference-transaction",
                       'while read a b ref; do case "$ref" in refs/remotes/origin/*) '
                       'echo "$(git config --get http.lowSpeedLimit)$GIT_HTTP_LOW_SPEED_LIMIT '
                       '$(git config --get http.lowSpeedTime)$GIT_HTTP_LOW_SPEED_TIME" > \'%s\';; esac; done'
                       % seen.replace("\\", "/"))
        later = os.path.join(self.base, "add-env")
        self.hang_hook("post-checkout", "echo \"$GIT_HTTP_LOW_SPEED_LIMIT$GIT_HTTP_LOW_SPEED_TIME\" > '%s'"
                       % later.replace("\\", "/"))
        self.made("a")
        self.assertEqual(read(later).decode().strip(), "", "the fetch's low-speed limit reached the `git worktree add` hook")
        self.assertEqual(read(seen).decode().strip(), "1000 20", "the fetch has no low-speed limit")

    def test_worktreeinclude_copies_only_listed_ignored_files_and_prints_no_content(self):
        self.repo([], files={".worktreeinclude": ".env\nsecret/*.key\nnotes.txt\nkeep.env\n"})
        write(os.path.join(self.main, "secret", "t.key"), "tracked-content")
        git(self.main, "add", "-f", "secret/t.key")
        git(self.main, "commit", "-qm", "local")  # tracked in main, absent from origin's default branch
        for rel in (".env", "secret/a.key", "notes.txt", "other.log", "keep.env"):
            write(os.path.join(self.main, rel), "S3CRET-" + rel)
        os.chmod(os.path.join(self.main, ".env"), 0o640)
        hook = os.path.join(self.main, ".git", "hooks", "post-checkout")
        write(hook, "#!/bin/sh\nprintf own > keep.env\n")
        os.chmod(hook, 0o755)
        rc, out, err = self.create("a")
        self.assertEqual(rc, 0, out + err)
        path = os.path.join(self.main, ".claude", "worktrees", "a")
        got = {rel: os.path.exists(os.path.join(path, rel))
               for rel in (".env", "secret/a.key", "secret/t.key", "notes.txt", "other.log")}
        self.assertEqual(got, {".env": True, "secret/a.key": True, "secret/t.key": False, "notes.txt": False, "other.log": False})
        self.assertEqual(read(os.path.join(path, ".env")), b"S3CRET-.env")
        self.assertEqual(read(os.path.join(path, "keep.env")), b"own", "an existing file was overwritten")
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(path, ".env")).st_mode), 0o640, "the file's mode was lost")
        self.assertNotIn("S3CRET", out + err, "a copied file's content was printed")


    # ---------------------------------------------------------------- reuse of a finished agent tree

    LONG_AGO = 1_000_000_000  # epoch seconds: a stamp no real write can carry
    FILES = 60

    def agent_repo(self):
        return self.repo([], files={"src/f%02d" % i: "v0 %d\n" % i for i in range(self.FILES)})

    def agent_tree(self, name, idle=True):
        """An agent tree `<main>/.claude/worktrees/<name>` at main's HEAD. `idle`: its git activity and each of its files
        carry LONG_AGO, so it is past the 30 minutes and a rewrite of a file shows."""
        path = os.path.join(self.main, ".claude", "worktrees", name)
        git(self.main, "worktree", "add", "-q", "--no-track", "-b", "b-" + name, path)
        for rel in self.tree_files(path):
            os.utime(os.path.join(path, rel), (self.LONG_AGO, self.LONG_AGO))
        if idle:
            self.make_idle(path)
        return path

    def make_idle(self, path):
        admin = git_dir(path)
        for rel in ("HEAD", "index", os.path.join("logs", "HEAD")):
            os.utime(os.path.join(admin, rel), (self.LONG_AGO, self.LONG_AGO))

    def tree_files(self, path):
        out = []
        for folder, dirs, names in os.walk(path):
            dirs[:] = [d for d in dirs if d != ".git"]
            out += [os.path.relpath(os.path.join(folder, n), path).replace(os.sep, "/") for n in names if n != ".git"]
        return sorted(out)

    def rewritten(self, path):
        """The files of the tree whose stamp is no longer LONG_AGO."""
        return [rel for rel in self.tree_files(path)
                if os.stat(os.path.join(path, rel)).st_mtime_ns != self.LONG_AGO * 10 ** 9]

    def agent_entry(self, path):
        want = os.path.normcase(os.path.realpath(path))
        for entry in sweep.parse_worktree_list(self.main):
            if os.path.normcase(os.path.realpath(entry["path"])) == want:
                return entry
        self.fail("git does not list " + path)

    def assert_reaper_would_remove(self, path):
        """The fixture's own control: the reaper's agent-end decision clears this tree, so only the claim is on trial."""
        self.assertTrue(sweep._is_agent_worktree(self.main, path))
        decision = sweep.decide_agent_end_worktree(self.main, self.agent_entry(path), sweep.AGENT_END_IDLE_SECONDS)
        self.assertEqual(decision["action"], "reap", "the fixture tree is not reapable: %s" % decision.get("reason"))

    def push_three_changes(self):
        """origin's default branch moves: three files change. The new tree's base is that tip."""
        for i in (1, 2, 3):
            write(os.path.join(self.seed, "src", "f%02d" % i), "v1 %d\n" % i)
        git(self.seed, "add", "-A")
        git(self.seed, "commit", "-qm", "three files")
        git(self.seed, "push", "-q", "origin", "main")
        return git(self.seed, "rev-parse", "HEAD")

    def lock_reason(self, path):
        """The reason git holds for the lock on the worktree at `path`; None when it is not locked."""
        want, found, reason = os.path.normcase(os.path.realpath(path)), False, None
        for line in git(self.main, "worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                found = os.path.normcase(os.path.realpath(line[len("worktree "):])) == want
            elif found and line.startswith("locked"):
                reason = line[len("locked"):].strip()
        return reason

    def assert_host_lock(self, path):
        reason = self.lock_reason(path)
        self.assertIsNotNone(reason, "the tree handed out is not locked")
        found = sweep.AGENT_LOCK_RE.match(reason)
        self.assertIsNotNone(found, "the lock is not in the form the reaper reads: %r" % reason)
        self.assertTrue(_test_temp.pid_alive(int(found.group(1))), "the lock names a pid that is not running: %r" % reason)
        self.assertIs(sweep.stale_agent_lock_verdict(reason), False, "the reaper reads the lock as stale: %r" % reason)

    def assert_claimed_instead_of(self, refused, claimed, name):
        """`create` left the `refused` tree as it was, and made `name` out of the `claimed` one."""
        self.assertTrue(os.path.isdir(refused), "the tree that must be refused was taken")
        self.assertEqual(git(refused, "symbolic-ref", "--short", "HEAD"), "b-" + os.path.basename(refused),
                         "the tree that must be refused was switched")
        self.assertFalse(os.path.exists(claimed), "the reapable tree was not claimed")
        self.assertEqual(self.lock_reason(refused) is None, self.was_unlocked, "the refused tree's lock changed")

    def test_a_reapable_agent_tree_is_claimed_and_only_the_changed_files_are_rewritten(self):
        self.agent_repo()
        old = self.agent_tree("agent-old")
        index = os.path.join(git_dir(old), "index")
        self.assert_reaper_would_remove(old)
        tip = self.push_three_changes()
        path, _ = self.made("agent-new")
        self.assertEqual(git(path, "rev-parse", "HEAD"), tip, "the tree is not at the base")
        self.assertFalse(os.path.exists(old), "the reapable tree was not claimed")
        self.assertEqual(self.rewritten(path), ["src/f01", "src/f02", "src/f03"], "files that did not differ were rewritten")
        self.assertGreater(os.stat(index).st_mtime_ns, self.LONG_AGO * 10 ** 9, "the index was not updated")
        self.assert_no_upstream("agent-new")

    def test_a_tree_made_new_is_locked_for_the_host(self):
        self.agent_repo()
        path, _ = self.made("agent-fresh")
        self.assert_host_lock(path)

    def test_a_claimed_tree_is_locked_for_the_host(self):
        self.agent_repo()
        old = self.agent_tree("agent-old")
        path, _ = self.made("agent-new")
        self.assertFalse(os.path.exists(old), "the reapable tree was not claimed")
        self.assert_host_lock(path)

    def test_a_stale_agent_lock_is_lifted_when_the_tree_is_claimed(self):
        self.agent_repo()
        old = self.agent_tree("agent-old")
        gone = subprocess.Popen([sys.executable, "-c", "pass"])
        gone.wait()
        git(self.main, "worktree", "lock", "--reason",
            "claude agent agent-old (pid %d start Mon Jan 01 00:00:00 2024)" % gone.pid, old)
        self.assert_reaper_would_remove(old)
        path, _ = self.made("agent-new")
        self.assertFalse(os.path.exists(old), "the tree with the stale agent lock was not claimed")
        self.assertNotIn("(pid %d " % gone.pid, self.lock_reason(path) or "", "the dead host's lock is still on the tree")

    def refuse(self, spoil, why):
        """One tree that `spoil` makes unclaimable, and one reapable tree beside it. `create` must take the second."""
        self.agent_repo()
        good = self.agent_tree("agent-good")
        bad = self.agent_tree("agent-bad", idle=False)
        spoil(bad)
        self.make_idle(bad) if why != "idle" else None
        self.assert_reaper_would_remove(good)
        before = (git(bad, "rev-parse", "HEAD"), self.lock_reason(bad))
        path, _ = self.made("agent-new")
        self.assertFalse(os.path.exists(good), "the reapable tree was not claimed")
        self.assertTrue(os.path.isdir(bad), "a tree that must be refused (%s) was claimed" % why)
        self.assertEqual((git(bad, "rev-parse", "HEAD"), self.lock_reason(bad)), before, "the refused tree changed")
        self.assertEqual(git(bad, "symbolic-ref", "--short", "HEAD"), "b-agent-bad", "the refused tree was switched")

    def test_a_dirty_agent_tree_is_not_claimed(self):
        self.refuse(lambda bad: write(os.path.join(bad, "src", "f00"), "changed\n"), "dirty")

    def test_an_agent_tree_with_a_live_agent_lock_is_not_claimed(self):
        start = time.strftime(sweep.LOCK_DATE_FORMAT, time.gmtime(sweep.git_reads._process_start_ms(os.getpid()) / 1000))
        self.refuse(lambda bad: git(self.main, "worktree", "lock", "--reason",
                                    "claude agent agent-bad (pid %d start %s)" % (os.getpid(), start), bad), "live lock")

    def test_an_agent_tree_with_another_lock_is_not_claimed(self):
        self.refuse(lambda bad: git(self.main, "worktree", "lock", "--reason", "held by a person", bad), "other lock")

    def test_an_agent_tree_idle_under_thirty_minutes_is_not_claimed(self):
        self.refuse(lambda bad: None, "idle")

    def test_an_agent_tree_with_a_kept_ignored_entry_is_not_claimed(self):
        def spoil(bad):
            write(os.path.join(bad, "other.log"), "x\n")
            self.assertIsNotNone(sweep._ignored_keep(self.main, bad), "the fixture entry is throwaway, so it keeps nothing")
        self.refuse(spoil, "ignored entry")

    def test_an_agent_tree_whose_status_cannot_be_read_is_not_claimed(self):
        self.refuse(lambda bad: write(os.path.join(git_dir(bad), "index"), "not an index\n"), "failed read")

    # ---- same-session reuse: a finished agent's tree whose agent lock names this session's live host

    SESSION = "session-one"

    def payload_log_path(self):
        return os.path.join(RUN, "home", ".claude", "state", "agent-end-payloads.jsonl")

    def host_lock(self, path):
        """The Agent-tool lock the host (this test process, the parent of `create`) holds on `path`."""
        start = time.strftime(sweep.LOCK_DATE_FORMAT, time.gmtime(sweep.git_reads._process_start_ms(os.getpid()) / 1000))
        git(self.main, "worktree", "lock", "--reason",
            "claude agent %s (pid %d start %s)" % (os.path.basename(path), os.getpid(), start), path)

    def finished_agent(self, name, record_at=None, stop_at=-1, stop_session=None, tasks=(), **payload):
        """An agent tree under a live host lock, with the agent's transcript and its SubagentStop row in the payload log
        the way the reaper reads them. `record_at`: mtime of the agent transcript (default LONG_AGO). `stop_at`: time of
        the stop row (default a minute after the transcript; None writes no row). `payload` overrides stop payload fields."""
        path = self.agent_tree(name)
        self.host_lock(path)
        agent = name[len("agent-"):]
        record_at = self.LONG_AGO if record_at is None else record_at
        stop_at = record_at + 60 if stop_at == -1 else stop_at
        root = os.path.join(self.base, "transcripts")
        record = os.path.join(root, "session", "subagents", "agent-%s.jsonl" % agent)
        write(record, "{}\n")
        os.utime(record, (record_at, record_at))
        body = dict(hook_event_name="SubagentStop", agent_id=agent, session_id=stop_session or self.SESSION,
                    transcript_path=os.path.join(root, "session.jsonl"), agent_transcript_path=record,
                    background_tasks=list(tasks))
        body.update(payload)
        if stop_at is not None:
            from datetime import datetime, timezone
            stamp = datetime.fromtimestamp(stop_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S%z")
            log = self.payload_log_path()
            os.makedirs(os.path.dirname(log), exist_ok=True)
            self.addCleanup(lambda: os.path.exists(log) and os.remove(log))
            with open(log, "a", encoding="utf-8") as handle:
                handle.write(json.dumps({"at": stamp, "run": "r-" + agent, "raw": json.dumps(body)}) + "\n")
        return path

    def made_in_session(self, name):
        rc, out, err = self.cmd("create", payload={"cwd": self.main, "name": name, "session_id": self.SESSION})
        self.assertEqual(rc, 0, "create failed:\n" + out + err)
        path = os.path.join(self.main, ".claude", "worktrees", name)
        self.assertEqual(os.path.realpath(out.strip()), os.path.realpath(path))
        return path

    def refuse_finished(self, why, spoil=None, **agent):
        """A finished same-session agent tree that `agent` or `spoil` makes unclaimable, listed before a plain reapable tree.
        `create` must take the plain one and leave the first as it was."""
        self.agent_repo()
        bad = self.finished_agent("agent-bad", **agent)
        good = self.agent_tree("agent-good")
        if spoil:
            spoil(bad)
        self.assert_reaper_would_remove(good)
        before = (git(bad, "rev-parse", "HEAD"), self.lock_reason(bad))
        self.made_in_session("agent-new")
        self.assertFalse(os.path.exists(good), "the plain reapable tree was not claimed")
        self.assertTrue(os.path.isdir(bad), "a finished tree that must be kept (%s) was claimed" % why)
        self.assertEqual((git(bad, "rev-parse", "HEAD"), self.lock_reason(bad)), before, "the kept tree changed")
        self.assertEqual(git(bad, "symbolic-ref", "--short", "HEAD"), "b-agent-bad", "the kept tree was switched")

    def test_a_finished_agent_tree_of_this_session_with_a_live_host_lock_is_claimed(self):
        self.agent_repo()
        old = self.finished_agent("agent-old")
        tip = self.push_three_changes()
        path = self.made_in_session("agent-new")
        self.assertFalse(os.path.exists(old), "the finished agent's tree was not claimed")
        self.assertEqual(git(path, "rev-parse", "HEAD"), tip, "the tree is not at the base")
        self.assertEqual(self.rewritten(path), ["src/f01", "src/f02", "src/f03"], "files that did not differ were rewritten")
        self.assert_host_lock(path)

    def test_a_finished_agent_tree_resumed_after_its_stop_is_not_claimed(self):
        self.refuse_finished("resumed", record_at=self.LONG_AGO, stop_at=self.LONG_AGO - 60)

    def test_a_finished_agent_tree_with_no_stop_row_is_not_claimed(self):
        self.refuse_finished("no stop row", stop_at=None)

    def test_a_finished_agent_tree_the_stop_payload_lists_running_is_not_claimed(self):
        self.refuse_finished("listed running", tasks=[{"id": "bad", "type": "agent", "status": "running"}])

    def test_a_finished_agent_tree_with_a_running_own_task_is_not_claimed(self):
        def spoil(bad):
            write(os.path.join(self.base, "transcripts", "session", "subagents", "agent-bad.jsonl"),
                  "Command running in background with ID: b1\n")
            os.utime(os.path.join(self.base, "transcripts", "session", "subagents", "agent-bad.jsonl"),
                     (self.LONG_AGO, self.LONG_AGO))
        self.refuse_finished("own task running", spoil, tasks=[{"id": "b1", "type": "shell", "status": "running"}])

    def test_a_finished_agent_tree_whose_own_task_cannot_be_read_is_not_claimed(self):
        self.refuse_finished("own task unread", tasks=[{"id": "b1", "type": "shell", "status": "running"}],
                             agent_transcript_path=os.path.join(self.base, "no-such-transcript.jsonl"))

    def test_a_finished_agent_tree_stopped_in_another_session_is_not_claimed(self):
        self.refuse_finished("another session", stop_session="session-two")

    def test_a_finished_agent_tree_with_a_process_inside_is_not_claimed(self):
        def spoil(bad):
            proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], cwd=bad,
                                    env=dict(os.environ, CLAUDE_AGENT_ID="bad"))
            self.addCleanup(lambda: (proc.kill(), proc.wait()))
        self.refuse_finished("process inside", spoil)

    def test_a_finished_agent_tree_idle_under_thirty_minutes_is_not_claimed(self):
        self.refuse_finished("transcript idle under 30 minutes", record_at=time.time() - 300, stop_at=time.time())

    def test_create_with_base_head_cuts_the_branch_from_the_callers_head(self):
        self.agent_repo()
        caller = self.worktree()
        write(os.path.join(caller, "caller-only"), "c")
        git(caller, "add", "-A")
        git(caller, "commit", "-qm", "caller")
        origin_tip = self.advance_origin()
        path, _ = self.made("agent-h", cwd=caller, args=("--base", "head"))
        self.assertNotEqual(git(caller, "rev-parse", "HEAD"), origin_tip)
        self.assertEqual(git(path, "rev-parse", "HEAD"), git(caller, "rev-parse", "HEAD"),
                         "the branch is not at the HEAD of the checkout the payload names")

    def test_the_repos_settings_call_create_with_base_head_on_worktree_create(self):
        with open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8") as f:
            entries = json.load(f).get("hooks", {}).get("WorktreeCreate", [])
        commands = [h.get("command", "") for e in entries for h in e.get("hooks", [])]
        self.assertTrue(any("session_setup" in c and " create" in c and "--base head" in c for c in commands),
                        "no WorktreeCreate command calls session-setup create --base head: %r" % commands)


    # ---------------------------------------------------- the per-call create log (decision worktree-reuse)

    def log_dir(self):
        return os.path.join(self.main, ".git", "session-setup")

    def log_lines(self):
        path = os.path.join(self.log_dir(), "create.log")
        if not os.path.isfile(path):
            return []
        return [json.loads(line) for line in read(path).decode("utf-8").splitlines() if line.strip()]

    def assert_one_line(self, name, kind, files):
        lines = self.log_lines()
        self.assertEqual(len(lines), 1, "create wrote %d log lines, not one: %r" % (len(lines), lines))
        line = lines[0]
        self.assertEqual((line.get("name"), line.get("kind"), line.get("files")), (name, kind, files), "the log line is wrong: %r" % line)
        self.assertIsInstance(line["files"], int)
        self.assertIsNotNone(datetime.datetime.fromisoformat(line["at"]).utcoffset(), "`at` has no UTC offset: %r" % line["at"])

    def test_a_fresh_create_logs_one_fresh_line_with_the_tracked_file_count(self):
        self.agent_repo()
        path, _ = self.made("agent-fresh")
        tracked = len(git(path, "ls-files").splitlines())
        self.assertGreaterEqual(tracked, self.FILES)
        self.assert_one_line("agent-fresh", "fresh", tracked)

    def test_a_claimed_tree_logs_one_reused_line_with_the_changed_path_count(self):
        self.agent_repo()
        old = self.agent_tree("agent-old")
        self.push_three_changes()
        self.made("agent-new")
        self.assertFalse(os.path.exists(old), "the reapable tree was not claimed")
        self.assert_one_line("agent-new", "reused", 3)

    def test_a_tree_already_there_logs_an_existing_line_with_zero_files(self):
        self.repo([])
        self.made("a")
        self.made("a")
        lines = self.log_lines()
        self.assertEqual([(l.get("name"), l.get("kind")) for l in lines], [("a", "fresh"), ("a", "existing")],
                         "the two calls are not logged as fresh then existing: %r" % lines)
        self.assertEqual(lines[1]["files"], 0, "an existing tree rewrote no file")

    def test_a_failed_create_adds_no_log_line(self):
        self.repo([])
        self.made("good")
        rc, out, err = self.create("a b")
        self.assertEqual((rc, out), (1, ""), "the bad name was not refused:\n" + err)
        self.assertEqual([l.get("name") for l in self.log_lines()], ["good"], "a failed create wrote a line, or the good one wrote none")

    def test_a_log_folder_that_cannot_be_written_leaves_stdout_the_path_and_create_working(self):
        self.repo([])
        write(self.log_dir(), "a file where the folder goes")
        self.made("blocked")  # rc 0 and stdout is the path alone
        os.remove(self.log_dir())
        self.made("after")
        self.assertEqual([l.get("name") for l in self.log_lines()], ["after"], "the log did not work once the folder was writable")

    def test_one_create_adds_one_line_and_no_other_file_to_the_session_setup_folder(self):
        self.repo([])
        self.made("one")

        def files():
            return sorted(os.path.relpath(os.path.join(d, n), self.log_dir()) for d, _, ns in os.walk(self.log_dir()) for n in ns)
        before, count = files(), len(self.log_lines())
        self.assertEqual(count, 1, "the first create wrote %d lines" % count)
        self.made("two")
        self.assertEqual((files(), len(self.log_lines())), (before, 2), "the second create did not add exactly one line and no file")

    def seed_log(self):
        rows = [("fresh", 120), ("fresh", 30), ("reused", 3), ("reused", 5), ("existing", 0)]
        write(os.path.join(self.log_dir(), "create.log"), "".join(
            json.dumps({"at": "2026-12-30T03:00:00-06:00", "name": "n%d" % i, "kind": k, "files": f}) + "\n"
            for i, (k, f) in enumerate(rows)))

    def num(self, line, value):
        return re.search(r"(?<![\d.])%s(\.0+)?(?![\d])" % value, line) is not None

    def test_report_sums_the_log_by_kind(self):
        self.repo([])
        self.seed_log()
        rc, out, err = self.cmd("report", "--tree", self.main)
        self.assertEqual(rc, 0, "report failed:\n" + out + err)
        by_kind = {k: [l for l in out.splitlines() if k in l.lower()] for k in ("fresh", "reused", "existing")}
        for kind, want in (("fresh", (2, 150, 75)), ("reused", (2, 8, 4)), ("existing", (1,))):
            self.assertEqual(len(by_kind[kind]), 1, "no single line for %s in:\n%s" % (kind, out))
            for value in want:
                self.assertTrue(self.num(by_kind[kind][0], value), "%s line lacks %s: %r" % (kind, value, by_kind[kind][0]))

    def test_report_with_no_log_says_so_and_exits_zero(self):
        self.repo([])
        rc, out, err = self.cmd("report", "--tree", self.main)
        self.assertEqual(rc, 0, "report failed:\n" + out + err)
        self.assertRegex(out.lower(), r"no .*log|no .*calls", "report did not say there is no log: %r" % out)


if __name__ == "__main__":
    unittest.main()
