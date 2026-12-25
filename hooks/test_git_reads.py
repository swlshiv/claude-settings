#!/usr/bin/env python3
"""Cases for hooks/git_reads.py: the unattended git reads it starts switch off a credential prompt, and the shared fetch
retry clears a dead ref lock. The lock cases run real git on clones in the run folder, with no network.

    python3 hooks/test_git_reads.py

A prompt switched off by GIT_TERMINAL_PROMPT=0 alone does not stop Git Credential Manager on Windows: a probe waited to its
25 s timeout. GCM_INTERACTIVE=never stops it at once. Each case patches the child start and reads the environment that child
was given, so no git runs and no network is used. Standard library only.
"""
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
for folder in ("lint", "merge", "janitor"):
    sys.path.append(os.path.join(HERE, "..", folder))
import git_reads  # noqa: E402  the git reads under test (hooks/git_reads.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import combine_train  # noqa: E402
import launch  # noqa: E402
import merge  # noqa: E402
import ruled_store  # noqa: E402
import sweep  # noqa: E402


def finished(stdout=""):
    return subprocess.CompletedProcess(["git"], 0, stdout=stdout, stderr="")


class GitReadEnvCase(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        # A caller's value must not reach a case: the product has to set both itself.
        for key in ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE"):
            os.environ.pop(key, None)

    def child_env(self, read):
        """Runs `read` with the child start patched; -> the environment of the one git child it started."""
        with mock.patch.object(git_reads._nowindow, "run", return_value=finished("")) as run:
            read()
        self.assertTrue(run.called, "scope: the read started no git child")
        return run.call_args.kwargs.get("env") or {}

    def assert_prompt_off_and_gcm_never(self, env, what):
        self.assertEqual(env.get("GIT_TERMINAL_PROMPT"), "0", "scope: %s has no prompt switched off" % what)
        self.assertEqual(env.get("GCM_INTERACTIVE"), "never",
                         "%s can still open a Git Credential Manager window: GCM_INTERACTIVE is %r"
                         % (what, env.get("GCM_INTERACTIVE")))


class FetchRemoteEnvTest(GitReadEnvCase):
    def test_fetch_remote_child_sets_gcm_interactive_never(self):
        env = self.child_env(lambda: git_reads.fetch_remote(HERE, "origin"))
        self.assert_prompt_off_and_gcm_never(env, "the fetch's git child")


class LsRemoteHeadsEnvTest(GitReadEnvCase):
    def test_ls_remote_heads_child_sets_gcm_interactive_never(self):
        env = self.child_env(lambda: git_reads.ls_remote_heads(HERE, "origin"))
        self.assert_prompt_off_and_gcm_never(env, "the ls-remote git child")


# ---- dead ref locks a killed git left behind
# `git_reads.git_processes()` is the process read these cases stub: [(cwd or None, start in epoch seconds or None)] of each
# live git process, or None when the listing failed.

CLEARED = re.compile(r"ref-lock: cleared (.+?) \(empty, (\d+) min old\)")
DEAD_AFTER = git_reads._nowindow.HANG_SECONDS_DEFAULT  # an empty lock no older than this is never dead
DEAD_AGE = DEAD_AFTER + 30  # a lock old enough to be dead


def run_git(where, *args):
    done = subprocess.run(["git", "-C", where, "-c", "user.email=cases@example.invalid", "-c", "user.name=cases", *args],
                          capture_output=True, text=True, timeout=30)
    if done.returncode:
        raise AssertionError("fixture: git %s failed: %s" % (" ".join(args), done.stderr.strip()))
    return done.stdout.strip()


def real(path):
    return os.path.normcase(os.path.realpath(path))


class DeadRefLockTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="rl-", dir=_test_temp.run_folder())
        for patch in (mock.patch.object(git_reads, "FETCH_LOCK_PAUSE", 0),
                      mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": os.path.join(self.base, "cfg")})):
            patch.start()
            self.addCleanup(patch.stop)

    def clone(self, prefix="c"):
        """A clone whose origin's main has moved on, so the next fetch must write refs/remotes/origin/main."""
        top = tempfile.mkdtemp(prefix=prefix, dir=self.base)
        bare, work = os.path.join(top, "o.git"), os.path.join(top, "w")
        run_git(top, "init", "-q", "--bare", "-b", "main", bare)
        run_git(top, "init", "-q", "-b", "main", work)
        run_git(work, "commit", "-q", "--allow-empty", "-m", "first")
        run_git(work, "remote", "add", "origin", bare)
        run_git(work, "push", "-q", "origin", "main")
        run_git(work, "fetch", "-q", "origin")
        self.move(work, "main")
        return work

    def move(self, work, branch):
        """A new commit on BRANCH of WORK's origin."""
        bare = os.path.join(os.path.dirname(work), "o.git")
        tip = run_git(bare, "commit-tree", "main^{tree}", "-p", "main", "-m", "next " + branch)
        run_git(bare, "update-ref", "refs/heads/" + branch, tip)

    def other_layout(self, kind):
        """A clone whose git folder is not the `.git` of a listed checkout: a submodule, `--separate-git-dir`, or a bare
        `proj/.git` with a linked worktree. -> (the working folder, the git folder). Its origin's main has moved on, as in `clone`."""
        work = self.clone()
        top = os.path.dirname(work)
        if kind == "submodule":
            outer = os.path.join(top, "super")
            run_git(top, "init", "-q", "-b", "main", outer)
            run_git(outer, "-c", "protocol.file.allow=always", "submodule", "add", "-q", os.path.join(top, "o.git"), "sub")
            where, gitdir = os.path.join(outer, "sub"), os.path.join(outer, ".git", "modules", "sub")
        elif kind == "bare":
            where, gitdir = os.path.join(top, "linked"), os.path.join(top, "proj", ".git")
            run_git(top, "clone", "-q", "--bare", os.path.join(top, "o.git"), gitdir)
            run_git(gitdir, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
            run_git(gitdir, "fetch", "-q", "origin")
            run_git(gitdir, "worktree", "add", "-q", "--detach", where)
        else:
            where, gitdir = work, os.path.join(top, "gitdir")
            run_git(work, "init", "-q", "--separate-git-dir=" + gitdir)
        self.move(work, "main")
        self.assertTrue(os.path.isfile(os.path.join(where, ".git")) and os.path.isdir(os.path.join(gitdir, "refs", "remotes")),
                        "scope: the %s fixture has not the layout it names" % kind)
        return where, gitdir

    def linked(self, work):
        where = os.path.join(os.path.dirname(work), "linked")
        run_git(work, "worktree", "add", "-q", "--detach", where)
        return where

    def lock(self, work, name="refs/remotes/origin/main.lock", age=DEAD_AGE, text="", gitdir=None):
        path = os.path.join(gitdir or os.path.join(work, ".git"), *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        when = time.time() - age
        os.utime(path, (when, when))
        return path

    def processes(self, listed):
        return mock.patch.object(git_reads, "git_processes", lambda: listed, create=True)

    def fetch(self, work, caller=None):
        """-> (the caller's success, its stderr, the `git fetch` starts) of one fetch by CALLER (merge/launch.py)."""
        caller = caller or CALLERS["merge/launch.py"]
        starts, start = [], git_reads._nowindow.run

        def counted(argv, *args, **kwargs):
            if "fetch" in argv:
                starts.append(argv)
            return start(argv, *args, **kwargs)

        said = io.StringIO()
        with mock.patch.object(git_reads._nowindow, "run", counted), contextlib.redirect_stderr(said):
            fetched = caller(work)
        return fetched, said.getvalue(), len(starts)

    def assert_cleared(self, path, work, caller=None):
        fetched, said, _ = self.fetch(work, caller)
        self.assertFalse(os.path.lexists(path), "the dead ref lock was not cleared\n" + said)
        self.assertTrue(fetched, "the fetch did not run again after the clear\n" + said)
        self.assertEqual([(real(p), m) for p, m in CLEARED.findall(said)], [(real(path), "%d" % (DEAD_AGE // 60))],
                         "not one line naming the cleared lock and its age\n" + said)

    def assert_kept(self, path, work):
        fetched, said, starts = self.fetch(work)
        self.assertTrue(os.path.lexists(path), "the lock was removed\n" + said)
        self.assertFalse(fetched, "the caller does not see the failed fetch")
        self.assertEqual(starts, 2, "not the one retry of today\n" + said)
        self.assertEqual(CLEARED.findall(said), [], "a kept lock is named as cleared")

    def test_each_caller_of_the_shared_retry_clears_a_dead_ref_lock(self):
        for name, caller in CALLERS.items():
            with self.subTest(name), self.processes([]):
                work, held = self.clone(), {}
                if name == "lint/ruled_store.py":  # it fetches the store branch alone, not main
                    branch = ruled_store.store_ref(work)[0].partition("/")[2]
                    self.move(work, branch)
                    held["name"] = "refs/remotes/origin/%s.lock" % branch
                self.assert_cleared(self.lock(work, **held), work, caller)

    def test_a_process_is_read_only_after_the_second_lost_ref_lock(self):
        work = self.clone()
        held, reads = self.lock(work, age=0), []
        clock = mock.Mock(wraps=time)
        clock.sleep = lambda seconds: os.remove(held)  # the other fetch ends during the pause
        with mock.patch.object(git_reads, "git_processes", lambda: reads.append(1) or [], create=True):
            with mock.patch.object(git_reads, "time", clock):
                fetched, said, starts = self.fetch(work)
            self.assertEqual((fetched, starts, reads), (True, 2, []), "a live race reads the processes\n" + said)
            popen = mock.Mock(wraps=subprocess.Popen)
            with mock.patch.object(subprocess, "Popen", popen):
                fetched, said, starts = self.fetch(work)
            self.assertEqual((fetched, popen.call_count, reads), (True, 1, []), "a fetch that loses no lock costs more")
            self.move(work, "main")
            self.assert_cleared(self.lock(work), work)
        self.assertTrue(reads, "a lock lost twice was cleared with no process read")

    def test_a_lock_is_cleared_only_when_no_read_leaves_it_possibly_live(self):
        older, younger = time.time() - 2 * DEAD_AGE, time.time() - 60  # the lock is DEAD_AGE old
        for what, listed in (("no git process", []), ("unknown folder, younger than the lock", [(None, younger)])):
            with self.subTest("cleared: " + what), self.processes(listed):
                work = self.clone()
                self.assert_cleared(self.lock(work), work)
        for what, listed in (("the process listing failed", None), ("unknown folder, older than the lock", [(None, older)]),
                             ("a git here with an unknown start", [("HERE", None)])):
            with self.subTest("kept: " + what):
                work = self.clone()
                path = self.lock(work)
                with self.processes(listed and [(work if cwd == "HERE" else cwd, start) for cwd, start in listed]):
                    self.assert_kept(path, work)
        with self.subTest("cleared: from a linked worktree of an ordinary clone"), self.processes([]):
            work = self.clone()
            self.assert_cleared(self.lock(work), self.linked(work))
        for kind in ("submodule", "separate-git-dir"):
            with self.subTest("kept: no git process, in a " + kind), self.processes([]):
                where, gitdir = self.other_layout(kind)
                self.assert_kept(self.lock(where, gitdir=gitdir), where)
        with self.subTest("kept: another empty lock took its place while the processes were read"):
            work = self.clone()
            path = self.lock(work)

            def replaced():
                os.remove(path)
                self.lock(work, age=DEAD_AFTER + 10)  # old and empty too: only its identity and time tell it apart
                return []

            with mock.patch.object(git_reads, "git_processes", replaced):
                self.assert_kept(path, work)

    def test_only_an_old_empty_lock_under_refs_remotes_is_cleared(self):
        with self.processes([]):
            work = self.clone()
            others = [self.lock(work, name, age=10 ** 6) for name in
                      ("refs/heads/main.lock", "index.lock", "packed-refs.lock", "HEAD.lock")]
            self.assert_cleared(self.lock(work), work)  # the control of every kept case here
            self.assertEqual([p for p in others if not os.path.isfile(p)], [], "a lock outside refs/remotes was removed")
            for what, keywords in (("a minute short of dead", {"age": DEAD_AFTER - 60}), ("that holds bytes", {"age": 10 ** 6, "text": "x\n"})):
                with self.subTest("kept: a lock " + what):
                    work = self.clone()
                    self.assert_kept(self.lock(work, **keywords), work)
            with self.subTest("kept: a lock whose age and size cannot be read"):
                work = self.clone()
                path, refused = self.lock(work), []

                def failing(read):
                    def stat(target, *args, **kwargs):
                        if isinstance(target, (str, os.PathLike)) and os.path.basename(os.fspath(target)) == "main.lock":
                            refused.append(target)
                            raise PermissionError("injected: no stat")
                        return read(target, *args, **kwargs)
                    return stat

                with mock.patch.object(os, "stat", failing(os.stat)), mock.patch.object(os, "lstat", failing(os.lstat)):
                    fetched = self.fetch(work)[0]
                self.assertTrue(refused, "scope: nothing asked for the lock's age or size")
                self.assertFalse(fetched, "the caller does not see the failed fetch")
                self.assertTrue(os.path.exists(path), "a lock with a failed read was removed")
            # git names no such lock on these fetches, so its words are faked
            for what, outside in (("of another clone", False), ("outside refs/remotes that git names", True)):
                with self.subTest("kept: a lock " + what):
                    work = self.clone()
                    path = (self.lock(work, "refs/heads/main.lock") if outside else self.lock(self.clone()))
                    said = "error: cannot lock ref 'refs/remotes/origin/main': Unable to create '%s': File exists." % path

                    def answer(argv, *args, **kwargs):
                        return subprocess.CompletedProcess(argv, 128, "", said)

                    with mock.patch.object(git_reads._nowindow, "run", answer):
                        self.assertFalse(CALLERS["merge/launch.py"](work), "the caller does not see the failed fetch")
                    self.assertTrue(os.path.isfile(path), "a lock %s was removed" % what)

    def test_a_symlink_is_never_followed_to_clear_a_lock(self):
        old = time.time() - 10 ** 6
        with self.processes([]):
            work = self.clone()
            self.assert_cleared(self.lock(work), work)  # control
            for what in ("the lock is a symlink", "a folder above the lock is a symlink"):
                with self.subTest(what):
                    work = self.clone()
                    outside = tempfile.mkdtemp(prefix="out-", dir=self.base)
                    target = os.path.join(outside, "main.lock")
                    with open(target, "w", encoding="utf-8"):
                        pass
                    os.utime(target, (old, old))
                    origin = os.path.join(work, ".git", "refs", "remotes", "origin")
                    try:
                        if what == "the lock is a symlink":
                            link = os.path.join(origin, "main.lock")
                            os.symlink(target, link)
                            if os.utime in os.supports_follow_symlinks:
                                os.utime(link, (old, old), follow_symlinks=False)
                        else:
                            link = os.path.join(origin, "ext")
                            os.symlink(outside, link, target_is_directory=True)
                            self.move(work, "ext/main")
                    except OSError as err:
                        self.skipTest("no symlink on this host: %s" % err)
                    fetched, said, _ = self.fetch(work)
                    self.assertFalse(fetched, "the caller does not see the failed fetch\n" + said)
                    self.assertTrue(os.path.islink(link), "the symlink was removed or moved\n" + said)
                    self.assertTrue(os.path.isfile(target), "a file outside the git dir was removed\n" + said)

    def test_one_call_clears_every_dead_lock_and_tries_each_once(self):
        with self.processes([]):
            work = self.clone()
            names = ["b%02d" % n for n in range(10)]  # more than 8: one call has no bound of its own
            for name in names:
                self.move(work, name)
            locks = [self.lock(work, "refs/remotes/origin/%s.lock" % name) for name in names]
            fetched, said, starts = self.fetch(work)
            self.assertEqual([p for p in locks if os.path.exists(p)], [], "a dead lock is left after one call\n" + said)
            self.assertEqual(len(CLEARED.findall(said)), len(locks), "not one line for each cleared lock\n" + said)
            self.assertTrue(fetched, "the fetch did not run again after the last clear\n" + said)
            self.assertLessEqual(starts, 3 + len(locks), "a pass that cleared no lock fetched again\n" + said)
            work = self.clone()
            path = self.lock(work)
            refuse = mock.Mock(side_effect=PermissionError("injected: cannot move"))
            with mock.patch.object(os, "remove", refuse), mock.patch.object(os, "unlink", refuse), \
                    mock.patch.object(os, "rename", refuse), mock.patch.object(os, "replace", refuse):
                fetched, said, starts = self.fetch(work)
            self.assertEqual(refuse.call_count, 1, "not one try to clear the dead lock\n" + said)
            self.assertEqual((fetched, starts, os.path.exists(path)), (False, 2, True), "a failed clear is tried again\n" + said)
            work, tries, removed = self.clone(), [], os.remove
            self.move(work, "other")
            stuck, free = self.lock(work), self.lock(work, "refs/remotes/origin/other.lock")

            def remove(target, *args, **kwargs):
                if real(target) == real(stuck):
                    tries.append(target)
                    raise PermissionError("injected: cannot remove")
                removed(target, *args, **kwargs)

            with mock.patch.object(os, "remove", remove):
                said = self.fetch(work)[1]
            self.assertFalse(os.path.exists(free), "scope: no other lock was cleared, so no later pass ran\n" + said)
            self.assertEqual(len(tries), 1, "a failed clear is tried again on a later pass\n" + said)

    def test_a_live_git_process_of_this_clone_older_than_the_lock_keeps_it(self):
        """Real git processes, each waiting on its stdin, and the real folder, start and argument reads. The listing is cut to
        the processes the row started: any other git on the machine may keep the lock."""
        ours, listing = set(), git_reads._git_pids

        def waiting(*place, cwd):
            child = subprocess.Popen(["git", *place, "cat-file", "--batch-check"], cwd=cwd, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True)
            self.addCleanup(child.communicate, timeout=30)
            child.stdin.write("HEAD\n")
            child.stdin.flush()
            child.stdout.readline()  # it runs and has its folder
            self.assertIn(child.pid, listing() or [], "scope: the process listing misses the git the row started")
            ours.add(child.pid)

        rows = (("cleared: a git here younger than the lock", "here", DEAD_AGE, False),
                ("cleared: an older git in another clone", "elsewhere", -60, False),
                ("kept: an older git here", "here", -60, True),
                ("kept: an older git in a linked worktree", "linked", -60, True),
                ("kept: an older git in a submodule's working folder", "submodule", -60, True),
                ("kept: an older git in the working folder of a --separate-git-dir clone", "separate-git-dir", -60, True),
                ("kept: an older git in the folder that holds a bare .git", "bare", -60, True))
        if not sys.platform.startswith("win"):  # no cheap read of another process's arguments there
            rows += (("kept: an older git elsewhere that names this clone by --git-dir=", "--git-dir=", -60, True),
                     ("kept: an older git elsewhere that names this clone by --git-dir", "--git-dir", -60, True),
                     ("kept: the same, with a space in the clone's path", "--git-dir= space", -60, True))
        for what, folder, age, kept in rows:
            with self.subTest(what):
                ours.clear()
                gitdir = None
                if folder in ("submodule", "separate-git-dir", "bare"):
                    work, gitdir = self.other_layout(folder)
                else:
                    work = self.clone("c " if folder.endswith("space") else "c")
                where = work
                if folder == "bare":
                    where = os.path.dirname(gitdir)  # proj: it holds the bare .git and is no listed checkout
                elif folder == "elsewhere":
                    where = self.clone()
                elif folder == "linked":
                    where = self.linked(work)
                if folder.startswith("--git-dir"):
                    named = os.path.join(work, ".git")
                    words = ("--git-dir", named) if folder == "--git-dir" else ("--git-dir=" + named,)
                    waiting(*words, cwd=self.base)
                else:
                    waiting("-C", where, cwd=where)  # cwd too: on Windows the listed pid may be a launcher, which -C does not move
                # age < 0: the lock is newer than the process's start. The clock then reads an hour later, so it is old.
                path = self.lock(work, age=age, gitdir=gitdir)
                ahead, clock = (2 * DEAD_AGE if age < 0 else 0), time.time
                with mock.patch("time.time", lambda: clock() + ahead), \
                        mock.patch.object(git_reads, "_git_pids", lambda: [p for p in listing() if p in ours]):
                    if kept:
                        self.assert_kept(path, work)
                    else:
                        fetched, said, _ = self.fetch(work)
                        self.assertFalse(os.path.lexists(path), "the dead ref lock was not cleared\n" + said)
                        self.assertTrue(fetched, "the fetch did not run again after the clear\n" + said)


def _merge(function):
    return lambda work: getattr(merge, function)(work, "fetch", "origin")[0] == 0


def _ruled_store(work):
    with mock.patch.object(ruled_store, "_fetched", False):
        return ruled_store._fetch_store_ref(work)


CALLERS = {
    "merge/merge.py git": _merge("git"),
    "merge/merge_config.py stamp_git": _merge("stamp_git"),
    "merge/launch.py": lambda work: launch.git(work, "fetch", "origin")[0] == 0,
    "merge/combine_train.py": lambda work: combine_train.git(work, "fetch", "origin")[0] == 0,
    "lint/ruled_store.py": _ruled_store,
    "janitor/sweep.py _fetch_prune": lambda work: sweep._fetch_prune(work),
}


if __name__ == "__main__":
    unittest.main(verbosity=2)  # janitor/mutate_sweep.py counts its case lines
