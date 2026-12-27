#!/usr/bin/env python3
"""Fixture suite for bin/merge (lookup) and merge/launch.py (fresh-code guard).

Run: python3 merge/test_launch.py
Never touches the real ~/.claude or a real checkout. Every run uses temp dirs, a temp HOME, and
a temp global gitconfig whose insteadOf rewrite points the public repo URL at a local bare
repo. "Upstream" holds the real bin/merge and merge/launch.py plus a marker merge.py, so the
suite proves the code in this repo, and a mutant of either file goes red.
"""
from pathlib import Path
import importlib.util
import os, shutil, signal, subprocess, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "testing"))
import tracked_tree  # noqa: E402  copies what git lists, so no fixture lists files (testing/tracked_tree.py)
from proc_fixture import alive, default_sigint, kill_all, stop_group, wait_for, wait_gone  # noqa: E402  the one home of the signal-test helpers (testing/proc_fixture.py)
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  the one home of the run folder and its sweep (lint/_test_temp.py)
sys.path.insert(0, os.path.join(ROOT, "hooks"))
from shared_names import SETTINGS_REPO  # noqa: E402  the settings repo's one home (hooks/shared_names.py)
import git_reads  # noqa: E402  the one home of the fetch retry on a lost ref lock (hooks/git_reads.py)
import lock_fetch  # noqa: E402  scripted answers for a fetch child (testing/lock_fetch.py)
URL = "https://github.com/" + SETTINGS_REPO

def put(path, text):
    with open(path, "w") as f:
        f.write(text)

def sh(cwd, *cmd, env=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, (cmd, r.stdout, r.stderr)
    return r.stdout.strip()

# A stub merge.py for a case that runs it to the end. The launcher calls main(argv); the script block calls it too, so the
# stub runs under either start. It prints its tag and records the argv it got in ARGS_FILE when that is set.
MAIN_STUB = ("import os, sys\n"
             "def main(argv):\n"
             "    print('RAN %s')\n"
             "    f = os.environ.get('ARGS_FILE')\n"
             "    if f: open(f, 'w').write(repr(argv))\n"
             "    return 0\n"
             "if __name__ == '__main__':\n"
             "    sys.exit(main(sys.argv[1:]))\n")
# A stub merge.py whose main writes its pid and its parent's pid (the launcher's) to READY_FILE, then blocks until the test closes its stdin.
BLOCK = ("import os, sys\n"
         "def main(argv):\n"
         "    tmp = os.environ['READY_FILE'] + '.tmp'\n"
         "    open(tmp, 'w').write('%d %d' % (os.getpid(), os.getppid()))\n"
         "    os.replace(tmp, os.environ['READY_FILE'])\n"
         "    sys.stdin.read()\n"
         "    return 0\n"
         "if __name__ == '__main__':\n"
         "    sys.exit(main(sys.argv[1:]))\n")
# A stub merge.py whose main writes its parent's pid, then `git worktree list --porcelain` of its own tree, to LOCK_FILE.
LOCK_STUB = ("import os, subprocess, sys\n"
             "def main(argv):\n"
             "    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n"
             "    listing = subprocess.run(['git', '-C', here, 'worktree', 'list', '--porcelain'], capture_output=True, text=True).stdout\n"
             "    open(os.environ['LOCK_FILE'], 'w').write('%d\\n%s' % (os.getppid(), listing))\n"
             "    return 0\n"
             "if __name__ == '__main__':\n"
             "    sys.exit(main(sys.argv[1:]))\n")

# A stub merge.py for a case that imports it or runs it as a script: main(argv) prints argv and returns 7. The script block refuses
# with exit 3, so a run that starts the file as a script fails with the named cause on stderr.
HOLD_STUB = ("import sys\n"
             "def main(argv):\n"
             "    print('MAIN %r' % (argv,))\n"
             "    return 7\n"
             "if __name__ == '__main__':\n"
             "    sys.stderr.write('merge.py started as a script\\n')\n"
             "    sys.exit(3)\n")
# A merge.py that a run must not import: it sits in the folder the run starts in, and its main returns 9.
DECOY_STUB = ("import sys\n"
              "def main(argv):\n"
              "    print('DECOY')\n"
              "    return 9\n"
              "if __name__ == '__main__':\n"
              "    sys.exit(main(sys.argv[1:]))\n")
# Runs launch.run(tree, args) in its own process, so the exit code and the output of the child it starts are visible.
RUN_DRIVER = ("import sys\n"
              "sys.path.insert(0, sys.argv[1])\n"
              "import launch\n"
              "sys.exit(launch.run(sys.argv[2], sys.argv[3:]))\n")
# Args for the pass-through cases: a space, an empty string, a long flag, and a dash-led word the interpreter must not take.
ARGS = ["a b", "", "--confirm", "-c"]
# A shlex.py in the folder a run starts in. Under -c, '' is first on sys.path, so a child that keeps '' imports this, not the stdlib.
SHLEX_DECOY = "print('SHADOW')\n"
# A merge.py that imports the stdlib shlex, as the real one does, and prints a usage line when main runs.
SHLEX_USER_STUB = ("import shlex, sys\n"
                   "def main(argv):\n"
                   "    print('usage: merge [args]')\n"
                   "    return 0\n"
                   "if __name__ == '__main__':\n"
                   "    sys.exit(main(sys.argv[1:]))\n")
# A merge.py whose main prints the first entry of sys.path: the launcher must make the tree's merge folder that entry.
PATH0_STUB = ("import sys\n"
              "def main(argv):\n"
              "    print('PATH0 %s' % sys.path[0])\n"
              "    return 0\n"
              "if __name__ == '__main__':\n"
              "    sys.exit(main(sys.argv[1:]))\n")

def scratch(prefix):
    """A new folder in this run's folder (test-temp-standard, lint/_test_temp.py)."""
    return os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=_test_temp.run_folder()))

def child_env():
    """The caller's environment without the two switches that change what a child imports (sys.path and its '' entry)."""
    return {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSAFEPATH")}

def stub_tree(stub):
    """A new tree in this run's folder whose merge/merge.py is the stub text."""
    tree = scratch("run-tree-")
    os.makedirs(os.path.join(tree, "merge"))
    put(os.path.join(tree, "merge", "merge.py"), stub)
    return tree

def drive(cwd, tree, args):
    """Runs launch.run(tree, args) from a driver started in cwd, so the child it starts runs with cwd as its folder.
    The driver is started with -I, so only the child's own sys.path decides what the child imports."""
    return subprocess.run([sys.executable, "-I", "-c", RUN_DRIVER, os.path.join(ROOT, "merge"), tree, *args],
                          cwd=cwd, env=child_env(), capture_output=True, text=True, timeout=60)

def load_launch():
    """merge/launch.py loaded by path. The merge folder stays off sys.path, where its merge.py would shadow the tool."""
    spec = importlib.util.spec_from_file_location("launch_under_test", os.path.join(ROOT, "merge", "launch.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class FakeChild:
    """What subprocess.Popen returns for a child that has already exited with 0."""
    pid = 0
    returncode = None

    def wait(self):
        self.returncode = 0
        return 0

def worktrees(listing):
    """{real path: lock reason, or None when the tree is not locked} from `git worktree list --porcelain`."""
    trees, path = {}, None
    for line in listing.splitlines():
        if line.startswith("worktree "):
            path = os.path.realpath(line[len("worktree "):])
            trees[path] = None
        elif line == "locked" or line.startswith("locked "):
            trees[path] = line[len("locked"):].strip()
    return trees

class Launch(unittest.TestCase):
    def setUp(self):
        self.t = os.path.realpath(tempfile.mkdtemp(prefix="test-launch-", dir=_test_temp.run_folder()))
        self.addCleanup(shutil.rmtree, self.t, True)
        self.bare = os.path.join(self.t, "up.git")
        self.cfg = os.path.join(self.t, "gitconfig")
        self.home = os.path.join(self.t, "home")
        os.makedirs(self.home)
        self.tmp = os.path.join(self.t, "tmp")  # TMPDIR for the code under test: must be empty after a run
        os.makedirs(self.tmp)
        self.rewrite(self.bare)
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": self.cfg, "GIT_CONFIG_SYSTEM": os.devnull,
                    "HOME": self.home, "TMPDIR": self.tmp, "TMP": self.tmp, "TEMP": self.tmp, "USERPROFILE": self.home, "CLAUDE_CONFIG_DIR": os.path.join(self.t, "cfg")}
        for k in ("CLAUDE_SETTINGS_DIR", "CLAUDE_SETTINGS_REF"):  # both are read by the code under test
            self.env.pop(k, None)
        sh(self.t, "git", "init", "-q", "--bare", "-b", "main", self.bare, env=self.env)
        self.work = os.path.join(self.t, "work")
        sh(self.t, "git", "init", "-q", "-b", "main", self.work, env=self.env)
        os.makedirs(os.path.join(self.work, "bin"))
        shutil.copy(os.path.join(ROOT, "bin", "merge"), os.path.join(self.work, "bin", "merge"))
        tracked_tree.copy_tracked(self.work, "merge", "hooks")  # launch.py and its imports from hooks/
        # Same ignore rules as the real repo. launch.py imports the helper from the clone's hooks/, and
        # that import writes hooks/__pycache__ when bytecode is on (CI), which would read as a dirty tree.
        put(os.path.join(self.work, ".gitignore"), "__pycache__/\n*.pyc\n")
        put(os.path.join(self.work, "notes.txt"), "clean\n")
        self.release("v1")
        sh(self.work, "git", "remote", "add", "origin", self.bare, env=self.env)
        sh(self.work, "git", "push", "-q", "origin", "main", env=self.env)
        sh(self.work, "git", "push", "-q", "origin", "main:refs/heads/stable", env=self.env)
        self.co = self.clone("co")

    def rewrite(self, target):
        # Git's config parser treats `\` as an escape inside a quoted section name, so a raw
        # Windows path here drops every backslash (`C:\Users\x` -> `C:Usersx`) and every clone
        # in the suite fails to resolve. Forward slashes parse the same on both OSes and need no
        # escaping.
        # Signing is on, as in a real checkout, so the import above is what keeps these commits off the signer.
        put(self.cfg, f'[user]\n\tname = t\n\temail = t@t\n[commit]\n\tgpgsign = true\n[tag]\n\tgpgsign = true\n[url "{target.replace(os.sep, "/")}"]\n\tinsteadOf = {URL}\n')

    def release(self, tag, stable=True, body=None):
        # The stub prints its tag and, when ARGS_FILE is set, records the arguments it received.
        # stable=True moves origin's stable with main, so a case that expects the released tag still
        # checks the head the launcher fetches; stable=False leaves stable where it was.
        text = MAIN_STUB % tag
        put(os.path.join(self.work, "merge", "merge.py"), text if body is None else body)  # body: a stub a case needs instead
        sh(self.work, "git", "add", "-A", env=self.env)
        sh(self.work, "git", "commit", "-q", "-m", tag, env=self.env)
        if tag != "v1":
            sh(self.work, "git", "push", "-q", "origin", "main", env=self.env)
            if stable:
                sh(self.work, "git", "push", "-q", "origin", "main:refs/heads/stable", env=self.env)

    def clone(self, name):
        d = os.path.join(self.t, name)
        sh(self.t, "git", "clone", "-q", URL, d, env=self.env)
        return d

    def merge(self, *args, **env):
        e = {**self.env, **env}
        e.setdefault("CLAUDE_SETTINGS_DIR", self.co)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "bin", "merge"), *args], env=e,
                           capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def head(self, d):
        return sh(d, "git", "rev-parse", "HEAD", env=self.env)

    # ---- lookup sources ------------------------------------------------------------------
    def test_env_var_wins_over_include(self):
        self.release("v2")
        os.makedirs(self.env["CLAUDE_CONFIG_DIR"])
        put(os.path.join(self.env["CLAUDE_CONFIG_DIR"], "CLAUDE.md"), "@/nowhere/CLAUDE.md\n")
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)

    def test_include_line_with_tilde(self):
        os.makedirs(self.env["CLAUDE_CONFIG_DIR"])
        # tilde form, as install.sh writes it for a clone under HOME
        under_home = os.path.join(self.home, "co")
        shutil.move(self.co, under_home)
        self.co = under_home
        put(os.path.join(self.env["CLAUDE_CONFIG_DIR"], "CLAUDE.md"), "@~/co/CLAUDE.md\n")
        put(os.path.join(self.co, "merge", "merge.py"), MAIN_STUB % "local")  # a fresh clone could not print this
        e = {k: v for k, v in self.env.items() if k != "CLAUDE_SETTINGS_DIR"}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "bin", "merge"), "--dev"], env=e, capture_output=True, text=True, timeout=120)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "RAN local"), r.stderr)

    def test_no_checkout_clones_public_repo(self):
        e = {k: v for k, v in self.env.items() if k != "CLAUDE_SETTINGS_DIR"}  # no include file either
        r = subprocess.run([sys.executable, os.path.join(ROOT, "bin", "merge")], env=e, capture_output=True, text=True, timeout=120)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "RAN v1"), r.stderr)

    def test_wrong_origin_stops_before_any_run(self):
        sh(self.co, "git", "remote", "set-url", "origin", "https://github.com/someone/else", env=self.env)
        rc, out, err = self.merge()
        self.assertNotEqual(rc, 0)
        self.assertNotIn("RAN", out)
        self.assertIn("stopped before any PR read", err)

    # ---- fresh-code guard ----------------------------------------------------------------
    def test_runs_origin_main_not_the_checkout(self):
        self.release("v2")
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)
        self.assertIn(self.head(self.work)[:12], err)  # prints the SHA it ran
        self.assertNotIn("WARNING", err)

    def test_runs_origin_stable_not_main(self):
        # The launcher runs the stable branch, the commit sessions install from (restart-plan R42 part 2).
        v1 = self.head(self.work)  # setUp pushed stable at v1
        self.release("v2", stable=False)  # main moves on; stable stays at v1
        self.assertEqual(sh(self.bare, "git", "rev-parse", "refs/heads/stable"), v1, "FIXTURE stable is not v1")
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v1"), err)
        self.assertIn(v1[:12], err)  # prints the SHA of stable it ran

    def drop_stable(self):
        """Origin holds no stable branch. Returns after proving it: the launcher's fetch of stable finds no ref."""
        sh(self.bare, "git", "update-ref", "-d", "refs/heads/stable", env=self.env)
        probe = subprocess.run(["git", "rev-parse", "-q", "--verify", "refs/heads/stable"], cwd=self.bare,
                               env=self.env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(probe.returncode, 0, "FIXTURE origin still has a stable branch")

    def test_no_stable_runs_origin_main_not_the_checkout(self):
        # With no stable branch on origin, the launcher runs origin's main, not the checkout's own tree.
        # The checkout is still at v1 here, so the run must print RAN v2.
        self.drop_stable()
        self.release("v2", stable=False)
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)

    def test_no_stable_warns_and_names_stable(self):
        # The fallback is never silent: one warning names stable.
        self.drop_stable()
        self.release("v2", stable=False)
        rc, out, err = self.merge()
        named = [line for line in err.splitlines() if "stable" in line]
        self.assertEqual(len(named), 1, "want one warning line naming stable, got %r" % err)

    def test_ref_main_runs_origin_main_not_stable_and_warns_nothing(self):
        # CLAUDE_SETTINGS_REF=main, the recovery, runs origin's main with no WARN, even while origin's stable sits behind it.
        v1 = self.head(self.work)  # setUp pushed stable at v1
        self.release("v2", stable=False)  # main moves on to v2; stable stays at v1
        self.assertEqual(sh(self.bare, "git", "rev-parse", "refs/heads/stable"), v1, "FIXTURE stable is not v1")
        self.assertNotEqual(self.head(self.work), v1, "FIXTURE main is not past stable")
        rc, out, err = self.merge(CLAUDE_SETTINGS_REF="main")
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)
        self.assertNotIn("WARN", err)

    def test_dirty_checkout_untouched(self):
        self.release("v2")
        before = self.head(self.co)
        put(os.path.join(self.co, "notes.txt"), "my edit\n")
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)
        self.assertEqual(self.head(self.co), before)
        self.assertEqual(Path(os.path.join(self.co, "notes.txt")).read_text(), "my edit\n")
        self.assertIn("dirty tree", err)

    def test_clean_main_behind_fast_forwards(self):
        self.release("v2")
        self.merge()
        self.assertEqual(self.head(self.co), self.head(self.work))

    def test_cloud_mirror_on_main_behind_is_not_fast_forwarded(self):
        self.release("v2")
        sh(self.co, "git", "config", "claude-settings.cloudMirror", "true", env=self.env)
        # Scope first: the marker reads back and the checkout is on main, clean and behind.
        self.assertEqual(sh(self.co, "git", "config", "--get", "claude-settings.cloudMirror", env=self.env), "true")
        self.assertEqual(sh(self.co, "git", "rev-parse", "--abbrev-ref", "HEAD", env=self.env), "main")
        self.assertEqual(sh(self.co, "git", "status", "--porcelain", env=self.env), "", "fixture: checkout tree is dirty")
        self.assertNotEqual(self.head(self.co), self.head(self.work), "fixture: checkout is not behind origin/main")
        before = self.head(self.co)
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)
        self.assertEqual(self.head(self.co), before, "cloud mirror was fast-forwarded")
        lines = [ln for ln in err.splitlines() if "left as is" in ln]
        self.assertEqual(len(lines), 1, "expected one 'left as is' stderr line:\n" + err)
        self.assertIn("cloud mirror", lines[0])

    def test_cloud_mirror_false_still_fast_forwards(self):
        self.release("v2")
        sh(self.co, "git", "config", "claude-settings.cloudMirror", "false", env=self.env)
        self.assertEqual(sh(self.co, "git", "config", "--get", "claude-settings.cloudMirror", env=self.env), "false")
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)
        self.assertEqual(self.head(self.co), self.head(self.work), "checkout marked false was not fast-forwarded")
        self.assertNotIn("left as is", err, "checkout marked false was left as is")

    def test_clean_other_branch_left_alone(self):
        self.release("v2")
        sh(self.co, "git", "checkout", "-q", "-b", "topic", env=self.env)
        before = self.head(self.co)
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)
        self.assertEqual(self.head(self.co), before)
        self.assertIn("not on main", err)

    def test_temp_worktree_removed(self):
        self.release("v2")
        self.merge()
        self.assertEqual(len(sh(self.co, "git", "worktree", "list", env=self.env).splitlines()), 1)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_temp_clone_removed_after_run_and_after_failed_clone(self):
        e = {k: v for k, v in self.env.items() if k != "CLAUDE_SETTINGS_DIR"}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "bin", "merge")], env=e, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.stdout.strip(), "RAN v1", r.stderr)
        self.assertEqual(os.listdir(self.tmp), [])
        self.rewrite(os.path.join(self.t, "gone.git"))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "bin", "merge")], env=e, capture_output=True, text=True, timeout=120)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_offline_warns_and_runs_the_code_it_has(self):
        self.rewrite(os.path.join(self.t, "gone.git"))
        before = self.head(self.co)
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v1"), err)
        self.assertIn("WARNING", err)
        self.assertIn(before[:12], err)
        self.assertIn("fetch of origin main failed", err)

    def test_offline_after_earlier_fetch_names_distance(self):
        self.release("v2")
        sh(self.co, "git", "fetch", "-q", "origin", env=self.env)
        self.rewrite(os.path.join(self.t, "gone.git"))
        rc, out, err = self.merge()
        self.assertEqual(out.strip(), "RAN v1")
        self.assertIn("1 commit(s) behind origin/main as of the last fetch", err)

    def test_dev_runs_own_tree_and_does_not_fetch(self):
        self.release("v2")
        before = self.head(self.co)
        rc, out, err = self.merge("--dev")
        self.assertEqual((rc, out.strip()), (0, "RAN v1"), err)
        self.assertEqual(self.head(self.co), before)
        self.assertIn("--dev", err)

    def test_dev_is_not_forwarded_and_other_args_are(self):
        rec = os.path.join(self.t, "args.txt")
        rc, out, err = self.merge("--dev", "7", "--confirm", ARGS_FILE=rec)
        self.assertEqual(rc, 0, err)
        self.assertEqual(open(rec).read(), repr(["7", "--confirm"]))

    def test_checkout_that_cannot_fast_forward_is_left_as_is_and_still_runs_fresh(self):
        self.release("v2")
        put(os.path.join(self.co, "local.txt"), "local only\n")
        sh(self.co, "git", "add", "-A", env=self.env)
        sh(self.co, "git", "commit", "-q", "-m", "local", env=self.env)
        before = self.head(self.co)  # diverged from origin/main: only a merge commit could join them
        rc, out, err = self.merge()
        self.assertEqual((rc, out.strip()), (0, "RAN v2"), err)
        self.assertEqual(self.head(self.co), before)
        self.assertIn("ff-only merge refused", err)

    # ---- a run that a signal ends --------------------------------------------------------
    def fresh_trees(self):
        """The merge-fresh folders in this test's temp folder."""
        return sorted(n for n in os.listdir(self.tmp) if n.startswith("merge-fresh-"))

    def start_blocked_run(self, name, preexec=None):
        """bin/merge started on the BLOCK stub. -> (the Popen, the ready file). The run gets its own process group, so a
        cleanup reaches every process it started, and its stub reads to EOF, so closing stdin ends it.
        preexec: a child start hook, such as default_sigint() for a case that sends INT."""
        ready = os.path.join(self.t, name + ".ready")
        err = open(os.path.join(self.t, name + ".err"), "w", encoding="utf-8")
        self.addCleanup(err.close)
        e = {**self.env, "CLAUDE_SETTINGS_DIR": self.co, "READY_FILE": ready}
        proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "bin", "merge")], env=e, stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL, stderr=err, start_new_session=True, preexec_fn=preexec)
        self.addCleanup(self.stop_run, proc)
        return proc, ready

    @staticmethod
    def stop_run(proc):
        try:
            proc.stdin.close()
        except OSError:
            pass
        stop_group(proc)

    def await_exit(self, proc, what):
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.fail("%s did not exit within 60 s" % what)

    @unittest.skipIf(os.name == "nt", "Windows has no SIGHUP, and TERM ends a process with no handler to clean up")
    def test_sigterm_removes_fresh_tree(self):
        """A TERM or HUP sent to bin/merge alone ends the run, and the run takes its fresh tree and its registration with it."""
        self.release("v2", body=BLOCK)
        for sig in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=sig.name):
                before = self.fresh_trees()
                proc, ready = self.start_blocked_run(sig.name)
                self.assertTrue(wait_for(ready, 60, proc), "the stub never started")
                fresh = [n for n in self.fresh_trees() if n not in before]
                self.assertEqual(len(fresh), 1, "scope: one merge-fresh folder must exist while the run is up, got %r" % fresh)
                proc.send_signal(sig)
                self.await_exit(proc, "bin/merge after %s" % sig.name)
                left = [n for n in self.fresh_trees() if n not in before]
                self.assertEqual(left, [], "%s to bin/merge left its fresh tree behind" % sig.name)
                registered = sh(self.co, "git", "worktree", "list", "--porcelain", env=self.env).count("worktree ")
                self.assertEqual(registered, 1, "%s to bin/merge left a worktree registered in the checkout" % sig.name)

    @unittest.skipIf(os.name == "nt", "Windows has no SIGHUP, and TERM ends bin/merge with no handler to forward it")
    def test_sigterm_forwards_to_child(self):
        """A TERM or HUP sent to bin/merge alone reaches the stub that the launcher runs, which is gone when bin/merge returns."""
        self.release("v2", body=BLOCK)
        for sig in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=sig.name):
                proc, ready = self.start_blocked_run(sig.name)
                self.assertTrue(wait_for(ready, 60, proc), "the stub never started")
                with open(ready, encoding="utf-8") as f:
                    child = int(f.read().split()[0])
                self.assertTrue(alive(child), "scope: the stub must run before %s" % sig.name)
                proc.send_signal(sig)
                self.await_exit(proc, "bin/merge after %s" % sig.name)
                self.assertFalse(alive(child), "%s to bin/merge did not reach the stub %d, which runs after bin/merge returned"
                                 % (sig.name, child))

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_int_to_bin_merge_removes_fresh_tree(self):
        """An INT sent to bin/merge alone ends the run, and the run takes its fresh tree with it, as a TERM does."""
        self.release("v2", body=BLOCK)
        before = self.fresh_trees()
        proc, ready = self.start_blocked_run("int-bin", preexec=default_sigint())
        self.assertTrue(wait_for(ready, 60, proc), "the stub never started")
        fresh = [n for n in self.fresh_trees() if n not in before]
        self.assertEqual(len(fresh), 1, "scope: one merge-fresh folder must exist while the run is up, got %r" % fresh)
        proc.send_signal(signal.SIGINT)
        self.await_exit(proc, "bin/merge after INT")
        left = [n for n in self.fresh_trees() if n not in before]
        self.assertEqual(left, [], "INT to bin/merge left its fresh tree behind")

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_int_to_bin_merge_reaches_the_stub(self):
        """An INT sent to bin/merge alone reaches the stub that the launcher runs, which is gone when bin/merge returns."""
        self.release("v2", body=BLOCK)
        proc, ready = self.start_blocked_run("int-bin-stub", preexec=default_sigint())
        self.assertTrue(wait_for(ready, 60, proc), "the stub never started")
        with open(ready, encoding="utf-8") as f:
            child = int(f.read().split()[0])
        self.assertTrue(alive(child), "scope: the stub must run before INT")
        proc.send_signal(signal.SIGINT)
        self.await_exit(proc, "bin/merge after INT")
        self.assertFalse(alive(child), "INT to bin/merge did not reach the stub %d, which runs after bin/merge returned" % child)

    def start_killed_run(self, name):
        """bin/merge started on the BLOCK stub, with a KILL sent to its group. -> (launcher pid, stub pid). Both are killed at cleanup,
        so a red run leaves no process behind. The KILL is the one signal no handler sees: only the group reaches a child."""
        self.release("v2", body=BLOCK)
        proc, ready = self.start_blocked_run(name)
        self.assertTrue(wait_for(ready, 60, proc), "the stub never started")
        with open(ready, encoding="utf-8") as f:
            stub, launcher = (int(x) for x in f.read().split())
        self.addCleanup(kill_all, [stub, launcher])
        self.assertTrue(alive(launcher) and alive(stub), "scope: the launcher and the stub must run before the KILL")
        os.killpg(proc.pid, signal.SIGKILL)
        self.await_exit(proc, "bin/merge after a KILL to its group")
        return launcher, stub

    @unittest.skipIf(os.name == "nt", "a KILL to a process group is POSIX only (os.killpg)")
    def test_sigkill_to_bin_merge_group_ends_the_launcher(self):
        launcher, _ = self.start_killed_run("kill-launcher")
        self.assertTrue(wait_gone(launcher, 30), "a KILL to the group of bin/merge did not end the launcher %d, which runs beside it" % launcher)

    @unittest.skipIf(os.name == "nt", "a KILL to a process group is POSIX only (os.killpg)")
    def test_sigkill_to_bin_merge_group_ends_the_stub(self):
        _, stub = self.start_killed_run("kill-stub")
        self.assertTrue(wait_gone(stub, 30), "a KILL to the group of bin/merge did not end the stub %d, which runs after bin/merge is gone" % stub)

    def test_fresh_tree_is_locked_with_the_launcher_pid(self):
        """The fresh tree is locked while the run uses it, with the reason `merge tool, pid N`, where N is the launcher's pid,
        so a sweep that finds the tree after a dead run can tell whose it is."""
        lock_file = os.path.join(self.t, "lock.txt")
        self.release("v2", body=LOCK_STUB)
        rc, out, err = self.merge(LOCK_FILE=lock_file)
        self.assertEqual(rc, 0, err)
        with open(lock_file, encoding="utf-8") as f:
            launcher, listing = f.read().split("\n", 1)
        fresh = [p for p in worktrees(listing) if p.startswith(os.path.realpath(self.tmp) + os.sep)]
        self.assertEqual(len(fresh), 1, "scope: one fresh tree must be registered while the run is up:\n" + listing)
        reason = worktrees(listing)[fresh[0]]
        self.assertEqual(reason, "merge tool, pid %s" % launcher, "the fresh tree must be locked with the launcher's pid, got %r" % reason)

    # ---- the child a run starts is imported, not run as a script ----------------------------
    def test_dev_child_is_imported_not_run_as_a_script(self):
        # --dev runs the checkout's own merge.py through run. The script block refuses, so only an import reaches main.
        put(os.path.join(self.co, "merge", "merge.py"), HOLD_STUB)
        rc, out, err = self.merge("--dev", "x")
        self.assertEqual((rc, out.strip()), (7, "MAIN ['x']"), err)

    def test_stable_child_is_imported_not_run_as_a_script(self):
        # The fresh tree at origin's stable runs through the same run, as an import: the script block refuses.
        self.release("v2", body=HOLD_STUB)
        self.assertEqual(sh(self.bare, "git", "rev-parse", "refs/heads/stable", env=self.env), self.head(self.work), "FIXTURE stable is not at the GATE commit")
        rc, out, err = self.merge("x")
        self.assertEqual((rc, out.strip()), (7, "MAIN ['x']"), err)


class RunCommand(unittest.TestCase):
    """What launch.run starts for a tree: read from the command it builds, or from a driver process that shows the exit code."""

    def test_child_is_python_c_with_the_args_after_it(self):
        launch = load_launch()
        tree = os.path.join(scratch("run-command-"), "tree")
        started = []

        def fake_popen(argv, *a, **kw):
            started.append(list(argv))
            return FakeChild()

        with mock.patch.object(subprocess, "Popen", fake_popen):
            launch.run(tree, ARGS)
        self.assertEqual(len(started), 1, "run must start one child, got %r" % started)
        argv = started[0]
        self.assertNotIn(os.path.join(tree, "merge", "merge.py"), argv, "run starts merge.py as a script: %r" % argv)
        self.assertEqual(argv[:2], [sys.executable, "-c"], "run must start the child with python -c: %r" % argv)
        self.assertEqual(argv[3:], ARGS, "run must pass the args after the -c code unchanged: %r" % argv)

    def test_args_and_exit_code_come_back_from_main(self):
        # The child must import merge.py from the tree. The folder it starts in holds a decoy with its own main, which must not run.
        tree = stub_tree(HOLD_STUB)
        decoy = scratch("run-decoy-")
        put(os.path.join(decoy, "merge.py"), DECOY_STUB)
        r = drive(decoy, tree, ARGS)
        self.assertEqual(r.returncode, 7, "run must return main's exit code, got %d:\n%s" % (r.returncode, r.stderr))
        self.assertEqual(r.stdout, "MAIN %r\n" % (ARGS,), "run must pass the args to main unchanged:\n" + r.stderr)

    def test_stdlib_name_in_run_folder_does_not_shadow_the_stdlib(self):
        # merge.py imports the stdlib shlex. The folder the run starts in holds a shlex.py, which the child must not load in its place.
        cwd = scratch("run-shlex-")
        put(os.path.join(cwd, "shlex.py"), SHLEX_DECOY)
        plain = subprocess.run([sys.executable, "-c", "import shlex"], cwd=cwd, env=child_env(), capture_output=True, text=True, timeout=60)
        self.assertIn("SHADOW", plain.stdout, "FIXTURE: a plain python -c run in this folder does not load its shlex.py, so the case proves nothing:\n" + plain.stderr)
        r = drive(cwd, stub_tree(SHLEX_USER_STUB), ARGS)
        self.assertEqual(r.returncode, 0, "the tree's merge.py must run to the end:\n" + r.stderr)
        self.assertIn("usage: merge", r.stdout, "scope: the tree's merge.py did not reach its main:\n" + r.stderr)
        self.assertNotIn("SHADOW", r.stdout, "the child loaded shlex.py from the run folder, not the stdlib:\n" + r.stdout)

    def test_tree_folder_is_first_on_sys_path(self):
        # The child's sys.path[0] is the tree's merge folder, so the tree's own imports resolve there before any other folder.
        tree = stub_tree(PATH0_STUB)
        r = drive(scratch("run-cwd-"), tree, ARGS)
        self.assertEqual(r.returncode, 0, "the tree's merge.py must run to the end:\n" + r.stderr)
        self.assertIn("PATH0 ", r.stdout, "scope: the tree's merge.py did not reach its main:\n" + r.stderr)
        self.assertEqual(r.stdout, "PATH0 %s\n" % os.path.join(tree, "merge"), "the tree's merge folder must be sys.path[0] in the child:\n" + r.stderr)


class FetchLockLoss(unittest.TestCase):
    """launch.git's fetch loses a ref lock to another session's fetch: one retry, and no other."""

    def test_a_fetch_retries_one_lost_ref_lock_and_no_other_failure(self):
        launch = load_launch()
        for name, replies, code, tries in (("lock then pass", ("lock", "ok"), 0, 2), ("two lost locks", ("lock", "lock"), 1, 2),
                                           ("another failure", ("other",), 128, 1)):
            with self.subTest(name):
                fetches, stub = lock_fetch.scripted(replies, launch._nowindow.run)
                with mock.patch.object(launch._nowindow, "run", stub), mock.patch.object(git_reads, "FETCH_LOCK_PAUSE", 0):
                    answer = launch.git(ROOT, "fetch", "-q", "origin")
                self.assertEqual((answer[0], len(fetches)), (code, tries), "%s: (exit code, fetches)" % name)
                self.assertEqual(answer[1], lock_fetch.ANSWERS[replies[-1]][1].strip(), "%s: not git's last answer" % name)


if __name__ == "__main__":
    unittest.main()
