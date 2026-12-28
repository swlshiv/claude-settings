#!/usr/bin/env python3
"""Cases for hooks/follow_main.py, the main follower: it builds from each listed checkout's origin/main and moves the
checkout forward when it may. Standard library only.

Run it from the repository root:

    python3 hooks/test_follow_main.py

THE INTERFACE. `<config dir>/follow-main.txt` lists one checkout path per line. `follow_main.py start` (SessionStart
payload on stdin) starts one detached `follow_main.py run`. hooks/stale_install.py, the prompt hook, calls the
follower on a prompt. `run` takes the lock `<config dir>/follow-main.lock`, fetches, and runs the build worktree's
`tools/after-main <sha> --into <checkout>`. It writes `<config dir>/follow-main-state.json`: an object keyed by the
listed path, each entry with "commit", "result" (done, held or failed), "cause" and "log" when failed, and "time".
An after-main stdout line that starts "after-main: held " names a source folder it held.

THE SEAM. The fixture is the prompt hook's own (hooks/test_reinstall_stale.py): a bare origin, a seed, a checkout, a
HOME and a config folder under the run folder, and a git shim that logs each call. The origin holds a stub
tools/after-main that writes down its arguments, its tree and that tree's commit. A trigger case logs each process
start, and the runner it starts does nothing; a runner case calls `run` in the foreground. No case waits on time.
The quiet prompt that starts one runner for a moved ref is in the prompt hook's suite.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_reinstall_stale as prompt  # noqa: E402  the prompt hook's fixture: origin, seed, checkout, git shim
import file_lock  # noqa: E402  the lock the runner takes (hooks/file_lock.py)
import git_reads  # noqa: E402  the process start time a live session record holds (hooks/git_reads.py)

FOLLOW = os.path.join(HERE, "follow_main.py")
# Stands in for tools/after-main. It writes down its arguments, the tree it runs from and that tree's commit.
AFTER_MAIN = r'''#!/bin/sh
top=$(cd "$(dirname "$0")/.." && pwd -P)
printf '%s|%s|%s\n' "$*" "$top" "$(git -C "$top" rev-parse HEAD)" >> "$AFTER_LOG"
[ -n "$AFTER_OUT" ] && printf '%s\n' "$AFTER_OUT"
exit "${AFTER_EXIT:-0}"
'''
# Put on PYTHONPATH as sitecustomize.py: every replace of the state file fails, as on a full disk.
NO_STATE_WRITE = r'''import errno, os
_replace = os.replace
def replace(source, target, *args, **options):
    if os.path.basename(os.fspath(target)) == "follow-main-state.json":
        raise OSError(errno.ENOSPC, "No space left on device", os.fspath(target))
    return _replace(source, target, *args, **options)
os.replace = replace
'''
BROKEN_BUILD = "error: the chrome build broke at slice 3"
HELD_FOLDER = "after-main: held open-inline: local changes (open-inline/background.js)"


class Follow(prompt.Fixture):
    """The prompt fixture, with tools/after-main on origin, one clean checkout on main, and its list file."""

    def __init__(self, name):
        super().__init__(name)
        prompt.write_file(os.path.join(self.seed, "tools", "after-main"), AFTER_MAIN, mode=0o755)
        self.advance({})
        self.checkout = os.path.realpath(self.clone())
        self.after_log = os.path.join(self.root, "after-main.txt")
        self.state_path = os.path.join(self.config, "follow-main-state.json")
        self.write_list(self.checkout)

    def write_list(self, *paths):
        prompt.write_file(os.path.join(self.config, prompt.FOLLOW_LIST), "".join(path + "\n" for path in paths))

    def call(self, event, session="s1", cloud=False, env=None, **options):
        payload = {"hook_event_name": event, "session_id": session, "cwd": self.home}
        if event == "SessionStart":
            payload["source"] = "startup"
        extra = {"AFTER_LOG": self.after_log, "XDG_CACHE_HOME": os.path.join(self.home, ".cache")}
        extra.update(env or {})
        return self.run_hook(cloud=cloud, payload=json.dumps(payload), extra_env=extra, **options)

    def start(self, **options):
        return self.call("SessionStart", hook=FOLLOW, args=("start",), record_starts=True, **options)

    def prompt(self, **options):
        return self.call("UserPromptSubmit", record_starts=True, **options)

    def follow(self, cwd=None, **env):
        """One runner in the foreground. -> the run."""
        return self.call("SessionStart", hook=FOLLOW, args=("run",), env=env, cwd=cwd)

    def runners(self):
        return [start for start in self.starts() if start["runner"]]

    def builds(self):
        """Each after-main run so far: (arguments, its tree, that tree's commit)."""
        return [tuple(line.split("|")) for line in prompt.read_text(self.after_log).splitlines()]

    def entry(self):
        """The state file's entry for the checkout, or {}."""
        try:
            return json.loads(prompt.read_text(self.state_path))[self.checkout]
        except (ValueError, KeyError, TypeError):
            return {}


class Triggers(unittest.TestCase):
    def assertSilent(self, fx, run, what):
        self.assertEqual((run.rc, run.lines), (0, []), "%s printed or failed; stderr: %s" % (what, run.tail()))
        self.assertEqual(fx.starts(), [], "%s started a process" % what)
        self.assertEqual(fx.git_calls(), [], "%s called git" % what)

    def test_start_starts_one_detached_runner_for_a_listed_checkout_and_none_without_one(self):
        fx = Follow(self._testMethodName)
        run = fx.start()
        runners = fx.runners()
        self.assertEqual(len(runners), 1, "a session start with a listed checkout did not start one runner; "
                         "stderr: %s" % run.tail())
        self.assertEqual((runners[0]["new_session"], runners[0]["quiet"]), (True, True),
                         "the runner is not detached from the session: %r" % runners[0])
        path = os.path.join(fx.config, prompt.FOLLOW_LIST)
        for text in ("\n", "", None):
            with self.subTest(list=text):
                if text is None:
                    os.remove(path)
                else:
                    prompt.write_file(path, text)
                self.assertSilent(fx, fx.start(), "a start with no listed checkout")
                self.assertSilent(fx, fx.prompt(), "a prompt with no listed checkout")

    def test_cloud_session_does_nothing_where_a_local_one_starts_a_runner(self):
        fx = Follow(self._testMethodName)
        fx.start()
        self.assertEqual(len(fx.runners()), 1, "control: a local start did not start one runner")
        self.assertSilent(fx, fx.start(cloud=True), "a cloud start")
        fx.prompt(cloud=True)
        self.assertEqual(fx.runners(), [], "a cloud prompt started the follower")
        fx.call("SessionStart", cloud=True, hook=FOLLOW, args=("run",))
        self.assertEqual(fx.builds(), [], "a cloud run built")
        self.assertFalse(os.path.exists(fx.state_path), "a cloud session wrote the follower's state")

    def test_after_a_run_a_prompt_is_quiet_and_a_start_still_starts_one_runner(self):
        fx = Follow(self._testMethodName)
        run = fx.follow()
        self.assertEqual(fx.entry().get("result"), "done", "the run recorded no done result; stderr: %s" % run.tail())
        self.assertSilent(fx, fx.prompt(), "a prompt with nothing new")
        fx.start()
        self.assertEqual(len(fx.runners()), 1, "a session start did not start one runner, so a cloud merge never lands")

    def test_start_entry_of_settings_names_the_follower(self):
        with open(prompt.SETTINGS, encoding="utf-8") as handle:
            entries = json.load(handle)["hooks"]["SessionStart"]
        commands = [hook["command"] for entry in entries if "resume" in entry.get("matcher", "").split("|")
                    for hook in entry["hooks"]]
        self.assertTrue(commands, "scope: settings.json has no resume SessionStart command")
        self.assertTrue(any("follow_main.py" in command for command in commands),
                        "no startup and resume SessionStart command starts the follower")


class Runner(unittest.TestCase):
    def test_run_while_another_holds_the_lock_ends_at_once(self):
        fx = Follow(self._testMethodName)
        held = file_lock.try_lock(os.path.join(fx.config, "follow-main.lock"))
        self.assertIsNotNone(held, "scope: the test did not take the lock")
        try:
            blocked = fx.follow()
            during = fx.builds()
        finally:
            os.close(held)
        after = fx.follow()
        self.assertEqual(len(fx.builds()), 1, "control: a run with the lock free did not build; stderr: %s"
                         % after.tail())
        self.assertEqual(during, [], "a second runner built while another held the lock")
        self.assertEqual(blocked.rc, 0, "a second runner failed; stderr: %s" % blocked.tail())

    def test_clean_checkout_moves_and_the_build_runs_from_one_reused_build_worktree(self):
        fx = Follow(self._testMethodName)
        trees = []
        for round_ in (1, 2):
            new = fx.advance({"round.txt": "%d\n" % round_})
            run = fx.follow()
            builds = fx.builds()
            self.assertEqual(len(builds), round_, "run %d did not run after-main once; stderr: %s"
                             % (round_, run.tail()))
            args, tree, head = builds[-1]
            self.assertEqual(args, "%s --into %s" % (new, fx.checkout), "after-main got other arguments")
            self.assertEqual(head, new, "the build tree is not at the fetched commit")
            self.assertNotEqual(tree, fx.checkout, "after-main ran from the checkout, not a build worktree")
            self.assertTrue(tree.startswith(os.path.realpath(fx.home) + os.sep),
                            "the build worktree is not under the user's cache folder: %s" % tree)
            self.assertEqual(fx.sha(fx.checkout, "HEAD"), new, "a clean checkout on main was not moved forward")
            self.assertEqual((fx.entry().get("commit"), fx.entry().get("result")), (new, "done"),
                             "the state does not record the commit as done: %r" % fx.entry())
            self.assertTrue(fx.entry().get("time"), "the state holds no time")
            trees.append(tree)
        self.assertEqual(trees[0], trees[1], "the second run made a second build worktree")
        # Clean, behind main and with no commit of its own, but not on main.
        fx.git("-C", fx.checkout, "checkout", "-q", "-b", "release")
        before = fx.sha(fx.checkout, "HEAD")
        new = fx.advance({})
        run = fx.follow()
        self.assertEqual((len(fx.builds()), fx.builds()[-1][2]), (3, new),
                         "a checkout on another branch stopped the build; stderr: %s" % run.tail())
        self.assertEqual(fx.sha(fx.checkout, "HEAD"), before, "a checkout on a branch other than main was moved")
        self.assertEqual(fx.entry().get("result"), "held", "a checkout on another branch is not recorded as held")
        self.assertIn("release", fx.entry().get("cause", ""), "the cause does not name the branch")

    def test_relative_and_home_list_lines_are_read_against_home_from_any_folder(self):
        for form, line in (("tilde", "~/claude-settings"), ("relative", "claude-settings")):
            with self.subTest(line=form):
                fx = Follow("line-" + form)
                fx.write_list(line)
                elsewhere = os.path.join(fx.root, "session")
                os.makedirs(elsewhere)
                run = fx.prompt(cwd=elsewhere)
                self.assertEqual((run.rc, run.lines), (0, []), "a prompt did not read the line against home; "
                                 "stderr: %s" % run.tail())
                self.assertEqual(len(fx.runners()), 1, "a prompt started no runner for the line")
                new = fx.advance({})
                run = fx.follow(cwd=elsewhere)
                self.assertTrue(os.path.exists(fx.after_log), "a runner did not read the line against home; "
                                "stderr: %s" % run.tail())
                self.assertEqual(fx.sha(fx.checkout, "HEAD"), new, "the runner did not move the listed checkout")

    def test_held_checkout_still_builds_at_the_fetched_commit_and_the_state_names_why(self):
        def dirty(fx):
            prompt.write_file(os.path.join(fx.checkout, "tools", "after-main"), "#!/bin/sh\nexit 9\n")

        def own_branch(fx):
            fx.lane_commit("lane/mine")

        def detached(fx):
            fx.git("-C", fx.checkout, "checkout", "-q", "--detach")

        def live_session(fx):
            record = {"sessionId": "other", "cwd": fx.checkout, "pid": os.getpid(),
                      "startedAt": git_reads._process_start_ms(os.getpid())}
            prompt.write_file(os.path.join(fx.config, "sessions", "other.json"), json.dumps(record))

        for hold, word in ((dirty, "uncommitted"), (own_branch, "branch"), (detached, "detached"),
                           (live_session, "live session")):
            with self.subTest(hold=hold.__name__):
                fx = Follow("held-" + hold.__name__)
                hold(fx)
                before = fx.sha(fx.checkout, "HEAD")
                new = fx.advance({})
                run = fx.follow()
                self.assertEqual([(b[0], b[2]) for b in fx.builds()], [("%s --into %s" % (new, fx.checkout), new)],
                                 "a held checkout stopped the build; stderr: %s" % run.tail())
                self.assertNotEqual(fx.builds()[0][1], fx.checkout, "after-main ran from the held checkout")
                self.assertEqual(fx.sha(fx.checkout, "HEAD"), before, "a held checkout was moved")
                self.assertIn(word, json.dumps(fx.entry()), "the state does not say why the checkout was held")


class Results(unittest.TestCase):
    def shown(self, fx, session):
        """The lines one prompt of `session` prints. It starts no runner: the state has acted on the commit."""
        run = fx.prompt(session=session)
        self.assertEqual(run.rc, 0, "the prompt failed; stderr: %s" % run.tail())
        self.assertEqual(fx.runners(), [], "a prompt ran the follower again for a commit already acted on")
        return run.lines

    def test_failed_build_is_printed_once_per_session_until_a_run_succeeds(self):
        fx = Follow(self._testMethodName)
        run = fx.follow(AFTER_EXIT="1", AFTER_OUT=BROKEN_BUILD)
        entry = fx.entry()
        self.assertEqual(entry.get("result"), "failed", "a failed after-main is not recorded; stderr: %s" % run.tail())
        self.assertIn(BROKEN_BUILD, entry.get("cause", ""), "the state does not hold the cause")
        log = entry.get("log", "")
        self.assertIn(BROKEN_BUILD, prompt.read_text(log), "the log the state names does not hold the build's output")
        for session in ("a", "b"):
            first = self.shown(fx, session)
            self.assertEqual(len(first), 1, "session %s did not get the failure as one line: %r" % (session, first))
            self.assertIn(BROKEN_BUILD, first[0], "the line does not name the cause")
            self.assertIn(log, first[0], "the line does not name the log")
            self.assertEqual(self.shown(fx, session), [], "session %s got the same failure twice" % session)
        fx.advance({})
        fx.follow()
        self.assertEqual(fx.entry().get("result"), "done", "control: the next run did not succeed")
        self.assertEqual(self.shown(fx, "c"), [], "a failure is still printed after a run succeeded")
        fx.advance({})
        fx.follow(AFTER_EXIT="1", AFTER_OUT=BROKEN_BUILD)
        self.assertEqual(len(self.shown(fx, "a")), 1, "a new failure is not printed to a session that saw an old one")

    def test_folder_after_main_held_is_recorded_and_printed_once(self):
        fx = Follow(self._testMethodName)
        run = fx.follow(AFTER_OUT=HELD_FOLDER)
        self.assertEqual(fx.entry().get("result"), "held", "a held folder is not recorded; stderr: %s" % run.tail())
        self.assertIn("open-inline", json.dumps(fx.entry()), "the state does not name the held folder")
        first = self.shown(fx, "a")
        self.assertEqual(len(first), 1, "the held folder did not print as one line: %r" % first)
        self.assertIn("open-inline", first[0], "the line does not name the held folder")
        self.assertIn("local changes", first[0], "the line does not say why")
        self.assertEqual(self.shown(fx, "a"), [], "the held line printed twice in one session")
        # A failed build beside a held folder and a held checkout.
        fx.git("-C", fx.checkout, "checkout", "-q", "--detach")
        fx.advance({})
        run = fx.follow(AFTER_EXIT="1", AFTER_OUT=HELD_FOLDER + "\n" + BROKEN_BUILD)
        entry = fx.entry()
        self.assertEqual(entry.get("result"), "failed", "a failed build beside holds is not failed; stderr: %s"
                         % run.tail())
        self.assertIn(BROKEN_BUILD, entry.get("cause", ""), "the holds replaced the failure")
        self.assertIn("open-inline", entry.get("cause", ""), "the failure dropped the held folder")
        self.assertIn("detached", entry.get("cause", ""), "the failure dropped the held checkout")

    def test_broken_state_file_is_one_line_and_the_next_run_rewrites_it(self):
        fx = Follow(self._testMethodName)
        prompt.write_file(fx.state_path, "{not json\n")
        run = fx.prompt()
        self.assertEqual((run.rc, len(run.lines)), (0, 1), "a broken state file did not give one line: %r; stderr: %s"
                         % (run.lines, run.tail()))
        self.assertIn("follow-main-state", run.lines[0], "the line does not name the state file")
        run = fx.follow()
        self.assertEqual(fx.entry().get("result"), "done", "a broken state file stopped the run; stderr: %s"
                         % run.tail())

    def test_state_file_that_cannot_be_written_is_one_line_and_starts_no_runner_at_every_prompt(self):
        fx = Follow(self._testMethodName)
        fault = os.path.join(fx.root, "fault")
        prompt.write_file(os.path.join(fault, "sitecustomize.py"), NO_STATE_WRITE)
        env = {"PYTHONPATH": fault}
        run = fx.follow(**env)
        self.assertEqual((len(fx.builds()), os.path.exists(fx.state_path)), (1, False),
                         "scope: the run did not build with its state unwritten; stderr: %s" % run.tail())
        lines, started = [], []
        for _ in range(3):
            run = fx.prompt(env=env)
            self.assertEqual(run.rc, 0, "the prompt failed; stderr: %s" % run.tail())
            lines += run.lines
            started.append(len(fx.runners()))
        with self.subTest("told"):
            self.assertEqual(len(lines), 1, "the unwritten state did not print as one line: %r" % lines)
            self.assertIn("follow-main-state", lines[0], "the line does not name the state file")
        with self.subTest("runners"):
            self.assertEqual(started[1:], [0, 0], "later prompts of one session started the runner again")

    def test_listed_path_that_is_missing_or_no_repo_is_one_line_and_the_others_still_run(self):
        for name in ("missing", "plain"):
            with self.subTest(path=name):
                fx = Follow("bad-" + name)
                bad = os.path.join(fx.home, name)
                if name == "plain":
                    os.makedirs(bad)
                fx.write_list(bad, fx.checkout)
                run = fx.prompt()
                self.assertEqual((run.rc, len(run.lines)), (0, 1), "a bad list line did not give one line: %r; "
                                 "stderr: %s" % (run.lines, run.tail()))
                self.assertIn(bad, run.lines[0], "the line does not name the bad path")
                self.assertEqual(len(fx.runners()), 1, "a bad list line stopped the good checkout's runner")
                run = fx.follow()
                self.assertEqual(len(fx.builds()), 1, "a bad list line stopped the good checkout's build; stderr: %s"
                                 % run.tail())


if __name__ == "__main__":
    unittest.main()
