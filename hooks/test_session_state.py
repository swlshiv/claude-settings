#!/usr/bin/env python3
"""Cases for the session-state writer (decision session-state-ref; plan status-tab-live, part 3).

Run it from the repository root:

    python3 hooks/test_session_state.py

Every case drives a real hook entry against a bare mailbox on a file:// URL: hooks/local_time.py (turn start),
`hooks/stall_watch.py --stop` (each Stop), and hooks/session_state.py itself for StopFailure and Interrupt, with the
hook's JSON on stdin and `hook_event_name` set. The runner replaces `_nowindow.spawn_detached`: it logs the argv, and
runs a session_state child to its end, so no case waits or reads a clock. Pinned here, since the record names no format:
`since` and `at` are ISO 8601 with an offset. A case that expects no write also runs a control that must write.
One case runs a hook with no runner (`real=True`), so the hook starts its writer itself.
"""
import json
import os
import re
import subprocess
import sys
import unittest
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import test_mail as tm  # noqa: E402  the mailbox fixtures: Store, Machine and its stand-in git
import test_stall_watch_stop as ws  # noqa: E402  the transcript fixtures

WRITER = os.path.join(HERE, "session_state.py")
SID = "11111111-2222-4333-8444-555555555555"
OWN = "local_aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
CLOUD = "session_01Own"
OLD = "2000-01-01T00:00:00Z"
FUTURE = "2099-01-01T00:00:00Z"
ORIGIN = "https://github.com/acme/widgets.git"
RUNNER = """import json, os, runpy, subprocess, sys
sys.path.insert(0, sys.argv[1])
import _nowindow
def spawn(argv, cwd=None, pass_fds=()):
    with open(os.environ["SPAWN_LOG"], "a") as log:
        log.write(json.dumps(argv) + chr(10))
    if os.environ.get("SPAWN_FAIL") and any("session_state" in str(a) for a in argv):
        raise OSError("spawn refused by the test")
    if os.environ.get("SPAWN_RUN") != "0" and any("session_state" in str(a) for a in argv):
        subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
_nowindow.spawn_detached = spawn
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
_COUNT = [0]


def state_message(sid, state, at, since=None, why="old why"):
    """The message of one state commit, for this file's and the sweep cases' fixtures."""
    body = {"id": sid, "host": "h", "repo": "repo/acme-widgets", "title": "t", "code": "", "state": state,
            "why": why, "since": since or at, "at": at}
    return "state %s\n%s" % (sid, json.dumps(body))


def title(text):
    return {"type": "custom-title", "customTitle": text, "sessionId": SID}


def rename(call_id, text, failed=False):
    """A cloud session's own rename call and its result."""
    use = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": "mcp__claude-code-remote__set_session_title",
         "input": {"session_id": CLOUD, "title": text}}]}}
    result = {"type": "tool_result", "tool_use_id": call_id, "content": "refused" if failed else "ok"}
    if failed:
        result["is_error"] = True
    return [use, {"type": "user", "message": {"role": "user", "content": [result]}}]


class Case(unittest.TestCase):
    def setUp(self):
        _COUNT[0] += 1
        self.dir = os.path.join(tm.ROOT, "state-%d" % _COUNT[0])
        os.makedirs(self.dir)
        self.store = tm.Store(self.dir)
        self.cloud = False
        self.machine = tm.Machine(self.dir, "pc", self.store.url, origin=ORIGIN, stub=os.name != "nt")
        self.env = self.machine.env
        for name in ("CLAUDE_CODE_REMOTE", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CONFIG_DIR", "GH_REPO"):
            self.env.pop(name, None)
        self.spawns = os.path.join(self.dir, "spawns.log")
        self.env.update({"CLAUDE_CONFIG_DIR": os.path.join(self.machine.home, ".claude"), "SPAWN_LOG": self.spawns,
                         "CLAUDE_CODE_SESSION_ID": SID, "CLAUDE_CODE_HOST_SESSION_ID": OWN,
                         "CLAUDE_CODE_ENTRYPOINT": "claude-desktop", "CLAUDE_CODE_SESSION_ATTENDED": "1",
                         "PATH": os.pathsep.join([ws.no_gh_folder(), self.env["PATH"]])})
        if self.machine.stub_conf:  # the stand-in git stays ahead of every other folder
            self.env["PATH"] = os.path.dirname(self.machine.stub_conf) + os.pathsep + self.env["PATH"]

    def use_cloud_id(self):
        self.cloud = True
        self.env.pop("CLAUDE_CODE_HOST_SESSION_ID")
        self.env.update({"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_01Own", "CLAUDE_CODE_ENTRYPOINT": "remote_desktop"})

    # --- the hooks

    def run_hook(self, script, payload, *args, real=False, **env):
        start = [sys.executable] if real else [sys.executable, "-c", RUNNER, HERE]
        full = {"session_id": SID, "cwd": self.machine.checkout, **payload}
        done = subprocess.run(start + [os.path.join(HERE, script), *args],
                              input=json.dumps(full), env=dict(self.env, **env), cwd=full["cwd"],
                              capture_output=True, text=True, timeout=90)
        self.assertEqual(done.returncode, 0, "%s failed the turn: %s" % (script, done.stderr[-600:]))
        self.stderr = done.stderr
        return done.stdout

    def stop(self, records, agents=(), active=False, real=False, **payload):
        env = payload.pop("env", {})
        path = ws.transcript(records, agents, folder=tm.tempfile.mkdtemp(dir=self.dir))
        return self.run_hook("stall_watch.py", dict({"hook_event_name": "Stop", "transcript_path": path,
                                                     "stop_hook_active": active}, **payload), "--stop",
                             real=real, **env)

    def turn_start(self, prompt="go on", **payload):
        env = payload.pop("env", {})
        path = ws.transcript([], folder=tm.tempfile.mkdtemp(dir=self.dir))
        return self.run_hook("local_time.py", dict({"hook_event_name": "UserPromptSubmit", "prompt": prompt,
                                                    "transcript_path": path}, **payload), **env)

    def event(self, name, **payload):
        env = payload.pop("env", {})
        self.assertTrue(os.path.isfile(WRITER), "hooks/session_state.py is missing")
        path = ws.transcript([title("[cs] Fix: Thing")], folder=tm.tempfile.mkdtemp(dir=self.dir))
        return self.run_hook("session_state.py", dict({"hook_event_name": name, "transcript_path": path},
                                                      **payload), **env)

    # --- the mailbox

    def bare(self, *args, **kw):
        return tm.git(self.store.path, list(args), self.store.env, **kw).strip()

    def ref(self, sid=OWN):
        return "refs/heads/state/%s" % sid

    def refs(self):
        rows = self.bare("for-each-ref", "--format=%(refname) %(objectname)")
        return dict(row.split() for row in rows.splitlines())

    def tip(self, sid=OWN):
        return self.refs().get(self.ref(sid))

    def record(self, sid=OWN):
        tip = self.tip(sid)
        if tip is None:
            return None
        lines = self.bare("log", "-1", "--format=%B", tip).splitlines()
        self.assertEqual(lines[0], "state %s" % sid, "line 1 of a state commit")
        return json.loads(lines[1])

    def make_commit(self, state, at, since=None, sid=OWN):
        """A state commit on the ref's tip, with no ref moved."""
        parent = self.tip(sid)
        tree = self.bare("mktree", input_text="")
        return self.bare("commit-tree", tree, "-m", state_message(sid, state, at, since),
                         *(["-p", parent] if parent else []))

    def seed(self, state, at=OLD, since=None, sid=OWN):
        commit = self.make_commit(state, at, since, sid)
        self.bare("update-ref", self.ref(sid), commit)
        return commit

    def state(self, sid=OWN):
        return (self.record(sid) or {}).get("state")

    def reset(self):
        if self.tip():
            self.bare("update-ref", "-d", self.ref())

    def instant(self, text):
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        self.assertIsNotNone(moment.tzinfo, "a stamp needs an offset: %r" % text)
        return moment


class StopStates(Case):
    def test_each_code_at_a_stop(self):
        rows = [("!! [cs] Fix: Thing", "waiting", "!!"), ("?? [cs] Fix: Thing", "waiting", "??"),
                ("rev [cs] Fix: Thing", "review", "rev"), ("fin [cs] Fix: Thing", "done", "fin"),
                ("mq [cs] Fix: Thing", "stopped", "mq"), ("park [cs] Fix: Thing", "stopped", "park"),
                ("W8 [cs] Fix: Thing", "stopped", "W8"), ("[cs] Fix: Thing", "stopped", "")]
        whys = {}
        for text, state, code in rows:
            with self.subTest(code=code or "none"):
                self.reset()
                self.stop([title(text)])
                got = self.record()
                self.assertIsNotNone(got, "a Stop saved no state ref")
                self.assertEqual((got["state"], got["code"], got["title"]), (state, code, text))
                self.assertEqual((got["id"], got["repo"]), (OWN, "repo/acme-widgets"))
                self.assertTrue(got["host"], "no host")
                self.assertEqual(self.instant(got["since"]), self.instant(got["at"]), "a new state begins now")
                if code:
                    self.assertTrue(got["why"], "the code in words is missing from why")
                    whys[code] = got["why"]
        self.assertEqual(len(set(whys.values())), len(whys), "two codes read the same in why: %r" % whys)

    def test_an_open_agent_keeps_waiting_and_otherwise_reads_working(self):
        aid = ws.agent_id(1)
        for text, state in (("rev [cs] Fix: Thing", "working"), ("!! [cs] Fix: Thing", "waiting"),
                            ("?? [cs] Fix: Thing", "waiting")):
            with self.subTest(title=text):
                self.reset()
                launch = ws.agent_launch(aid, os.path.join(self.dir, aid + ".output"))
                self.stop([title(text)] + launch, agents=[(aid, ws.agent_step("a"), 0)])
                self.assertEqual(self.state(), state)

    def test_a_second_waiting_stop_keeps_since_and_refreshes_at_and_why(self):
        self.seed("waiting")
        first = self.tip()
        self.stop([title("?? [cs] Fix: Thing")])
        got = self.record()
        self.assertNotEqual(self.tip(), first, "a Stop with ?? on a waiting session wrote nothing")
        self.assertEqual(self.instant(got["since"]), self.instant(OLD), "since moved: the wait lost its age")
        self.assertGreater(self.instant(got["at"]), self.instant(OLD), "at was not refreshed")
        self.assertNotEqual(got["why"], "old why", "why was not refreshed")
        self.assertEqual(self.bare("rev-parse", self.tip() + "^"), first, "the save is not on the previous one")

    def test_a_stop_with_no_owner_code_clears_waiting(self):
        self.seed("waiting")
        self.stop([title("fin [cs] Fix: Thing")])
        self.assertEqual(self.state(), "done")

    def test_a_blocked_stop_writes_nothing_and_the_next_writes_the_final_state(self):
        records = [title("bz [cs] Fix: Thing")]  # stall_watch blocks a Stop that still reads bz
        self.seed("working")
        before = self.tip()
        out = self.stop(records)
        self.assertEqual(json.loads(out or "{}").get("decision"), "block", "the fixture Stop is not blocked")
        self.assertEqual(self.tip(), before, "a blocked Stop saved a state")
        self.stop(records, active=True)
        self.assertEqual(self.state(), "stopped", "the Stop after the block saved no final state")

    def test_a_working_directory_in_no_checkout(self):
        plain = os.path.join(self.dir, "plain")
        os.makedirs(plain)
        self.stop([title("fin [cs] Fix: Thing")], cwd=plain)
        self.assertEqual((self.record() or {}).get("repo"), "no-checkout")

    def test_a_session_with_no_body_id_is_named_by_its_cli_uuid(self):
        self.env.pop("CLAUDE_CODE_HOST_SESSION_ID")
        self.stop([title("fin [cs] Fix: Thing")])
        self.assertEqual(self.state("local_" + SID), "done")

    def test_a_failed_rename_neither_sets_nor_clears_waiting(self):
        self.use_cloud_id()
        asks, review, done = "!! [cs-c] Fix: Thing", "rev [cs-c] Fix: Thing", "fin [cs-c] Fix: Thing"
        with self.subTest("a failed !! sets nothing"):
            self.stop(rename("a", review) + rename("b", asks, failed=True))
            self.assertEqual(self.state(CLOUD), "review", "a refused rename set the state")
        with self.subTest("a failed fin clears nothing"):
            self.stop(rename("c", asks) + rename("d", done, failed=True))
            self.assertEqual(self.state(CLOUD), "waiting", "a refused rename cleared waiting")


class TurnStart(Case):
    def test_a_turn_start_reads_working(self):
        self.turn_start()
        self.assertEqual(self.state(), "working")

    def test_only_a_typed_prompt_clears_waiting(self):
        notice = "<task-notification>\n<task-id>x</task-id>\n<status>completed</status>\n</task-notification>"
        with self.subTest("an untyped prompt on a working session still writes"):
            self.seed("working")
            before = self.tip()
            self.turn_start(notice)
            self.assertNotEqual(self.tip(), before, "a turn start on a working session wrote nothing")
        with self.subTest("an untyped prompt, waiting only on the remote"):
            seeded = self.seed("waiting")
            tm.shutil.rmtree(self.machine.cache, ignore_errors=True)  # no local ref
            self.turn_start(notice)
            self.assertEqual(self.tip(), seeded, "a notice (capture() None) cleared waiting")
        with self.subTest("a typed prompt"):
            self.turn_start("yes, go ahead")
            self.assertEqual(self.state(), "working")


class Events(Case):
    def test_stop_failure_and_interrupt(self):
        for name, payload, state in (("StopFailure", {"error": "rate_limit"}, "failed"), ("Interrupt", {}, "stopped")):
            with self.subTest(name):
                self.reset()
                self.seed("working")
                self.event(name, **payload)
                self.assertEqual(self.state(), state)
                if payload:
                    self.assertIn("rate_limit", self.record()["why"], "the failure's reason is lost")
                waiting = self.seed("waiting")
                self.event(name, **payload)
                self.assertEqual(self.tip(), waiting, "%s overwrote waiting" % name)

    def test_settings_runs_the_writer_at_both_events(self):
        with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
            hooks = json.load(handle)["hooks"]
        for name in ("StopFailure", "Interrupt"):
            with self.subTest(name):
                commands = [h.get("command", "") for entry in hooks.get(name, []) for h in entry["hooks"]]
                self.assertTrue(any("session_state.py" in c for c in commands), "no %s entry" % name)


class WhoWrites(Case):
    def silent(self, label, **how):
        """`how` changes the hooks' env or payload; a turn start, a Stop and a StopFailure then write nothing."""
        with self.subTest(label):
            before = self.seed("working")
            env, payload = how.get("env", {}), how.get("payload", {})
            self.turn_start(env=env, **payload)
            self.stop([title("fin [cs] Fix: Thing")], env=env, **payload)
            self.event("StopFailure", env=env, error="rate_limit", **payload)
            self.assertEqual(self.tip(), before, "%s wrote a state" % label)
            self.stop([title("fin [cs] Fix: Thing")])
            self.assertEqual(self.state(), "done", "control: the session itself wrote nothing")

    def test_an_agent_writes_nothing(self):
        self.silent("an agent", payload={"agent_id": "0123456789abcdef0"})

    def test_a_child_run_writes_nothing(self):
        # Probe 4: a `claude -p` child inherits the parent's remote id and entrypoint, and reads ATTENDED 0.
        self.use_cloud_id()
        parent = self.seed("working", sid=CLOUD)
        child = {"CLAUDE_CODE_SESSION_ATTENDED": "0", "CLAUDE_CODE_CHILD_SESSION": "1",
                 "CLAUDE_CODE_SESSION_ID": "99999999-2222-4333-8444-555555555555"}
        self.turn_start(env=child)
        self.stop(rename("a", "fin [cs-c] Fix: Thing"), env=child)
        self.event("StopFailure", env=child, error="rate_limit")
        self.assertEqual(self.tip(CLOUD), parent, "a child wrote to its parent's state ref")
        self.stop(rename("a", "fin [cs-c] Fix: Thing"), env={"CLAUDE_CODE_CHILD_SESSION": "1"})
        self.assertEqual(self.state(CLOUD), "done", "control: the attended parent wrote nothing")

    def test_an_unset_mailbox_writes_nothing(self):
        self.silent("an unset MAILBOX_REPO", env={"MAILBOX_REPO": ""})

    def test_only_the_own_ref_moves(self):
        self.store.seed("cloud/x", "m1", "inform", "cloud/y", "body")
        self.seed("waiting", sid="local_other")
        before = self.refs()
        self.turn_start()
        self.stop([title("fin [cs] Fix: Thing")])
        after = self.refs()
        self.assertEqual(self.state(), "done")
        self.assertEqual({k: v for k, v in after.items() if k != self.ref()}, before,
                         "a save moved a ref that is not this session's")

    def test_the_hook_leaves_the_remote_to_the_detached_child(self):
        if os.name == "nt":
            self.skipTest(tm.NT_NO_STUB)
        log = os.path.join(self.dir, "git.log")
        self.machine.stub_actions({}, log=log)
        for label, run in (("Stop", lambda: self.stop([title("fin [cs] Fix: Thing")], env={"SPAWN_RUN": "0"})),
                           ("StopFailure", lambda: self.event("StopFailure", env={"SPAWN_RUN": "0"},
                                                              error="rate_limit"))):
            with self.subTest(label):
                for path in (log, self.spawns):
                    if os.path.exists(path):
                        os.remove(path)
                run()
                spawned = tm.read_lines(self.spawns)
                self.assertTrue(any("session_state" in line for line in spawned), "no detached writer: %r" % spawned)
                subs = [json.loads(line)["sub"] for line in tm.read_lines(log)]
                self.assertFalse({"ls-remote", "fetch", "push"} & set(subs),
                                 "the hook itself waited on the remote: %r" % subs)

    def test_a_test_run_stop_returns_after_its_writer(self):
        # No runner: the hook starts its writer itself, under the env lint/_test_temp.py gives a test run. A writer
        # that outlives the hook holds the case's temp HOME while teardown removes it.
        if os.name == "nt":
            self.skipTest(tm.NT_NO_STUB)
        once = os.path.join(self.dir, "slow-push")
        self.machine.stub_actions({"push": {  # the push takes far longer than the hook needs to return
            "kind": "before", "once": once, "record": once + ".json", "env": self.env,
            "argv": [sys.executable, "-c", "import time; time.sleep(5)"]}})
        self.stop([title("fin [cs] Fix: Thing")], real=True)
        self.assertEqual(self.state(), "done", "the Stop returned before its state writer saved the ref")
        self.assertTrue(os.path.exists(once), "control: the writer's push was not slowed")

    def test_a_dead_remote_fails_no_hook(self):
        self.stop([title("fin [cs] Fix: Thing")])
        self.assertEqual(self.state(), "done", "control: a live remote saved nothing")
        dead = {"MAILBOX_REPO": self.store.url + "-gone"}
        self.stop([title("fin [cs] Fix: Thing")], env=dead)
        self.event("StopFailure", env=dead, error="rate_limit")  # run_hook asserts exit 0
        for name, run in (("turn start", self.turn_start),  # a save that raises says why, and fails no hook
                          ("Stop", lambda env: self.stop([title("fin [cs] Fix: Thing")], env=env))):
            with self.subTest(name):
                run(env={"SPAWN_FAIL": "1"})
                self.assertIn("spawn refused by the test", self.stderr, "the %s hid its save error" % name)


class Races(Case):
    def setUp(self):
        super().setUp()
        if os.name == "nt":
            self.skipTest(tm.NT_NO_STUB)

    def lands_first(self, state, at, log=None):
        """Another push of `state` lands just before the writer's first push."""
        other = self.make_commit(state, at)
        self.bare("update-ref", "refs/heads/held", other)  # the object stays reachable
        once = os.path.join(self.dir, "once-%s" % other)
        self.machine.stub_actions({"push": {
            "kind": "before", "once": once, "record": once + ".json", "env": self.store.env,
            "argv": [tm.REAL_GIT, "--git-dir", self.store.path, "update-ref", self.ref(), other]}}, log=log)
        return other, once

    def test_a_newer_remote_record_drops_the_save(self):
        for state, run in (("waiting", lambda: self.turn_start()),
                           ("working", lambda: self.stop([title("fin [cs] Fix: Thing")]))):
            with self.subTest(state):
                self.reset()
                self.seed("working")
                other, once = self.lands_first(state, FUTURE)
                run()
                self.assertTrue(os.path.exists(once), "the writer never pushed")
                self.assertEqual(self.tip(), other, "a late save replaced a newer record")
        # Another writer of this machine already put the newer record in the cache, so no push is rejected.
        for state, run in (("waiting", lambda: self.turn_start()),
                           ("working", lambda: self.stop([title("fin [cs] Fix: Thing")]))):
            with self.subTest("in the cache: %s" % state):
                self.reset()
                self.turn_start()  # builds the cache
                newer = self.seed(state, at=FUTURE)
                tm.git(self.machine.cache, ["fetch", "--quiet", self.store.url,
                                            "+%s:%s" % (self.ref(), self.ref())], self.store.env)
                run()
                self.assertEqual(self.tip(), newer, "a late save went on top of a newer cached record")

    def test_an_older_remote_record_gets_the_rules_again(self):
        with self.subTest("the rules still write: one more push on that tip"):
            self.seed("working")
            other, once = self.lands_first("working", "2001-01-01T00:00:00Z")
            self.stop([title("fin [cs] Fix: Thing")])
            self.assertTrue(os.path.exists(once), "the writer never pushed")
            self.assertEqual(self.state(), "done", "the rejected save was lost")
            self.assertEqual(self.bare("rev-parse", self.tip() + "^"), other, "not rebuilt on the remote tip")
        with self.subTest("the rules write nothing: a late working push leaves waiting"):
            self.reset()
            self.seed("working")
            other, once = self.lands_first("waiting", "2001-01-01T00:00:00Z")
            self.turn_start("<task-notification>\n<status>completed</status>\n</task-notification>")
            self.assertTrue(os.path.exists(once), "the writer never pushed")
            self.assertEqual(self.tip(), other, "the retry overwrote waiting")

    def test_a_lost_local_ref_rebuilds_on_the_remote_tip(self):
        self.stop([title("rev [cs] Fix: Thing")])
        first = self.tip()
        self.assertIsNotNone(first, "a Stop saved no state ref")
        tm.shutil.rmtree(self.machine.cache, ignore_errors=True)
        self.stop([title("fin [cs] Fix: Thing")])
        self.assertEqual(self.state(), "done")
        self.assertEqual(self.bare("rev-parse", self.tip() + "^"), first)

    def test_process_starts_and_commits_per_save_match_the_record(self):
        record = os.path.join(REPO, "docs", "decisions", "session-state-ref.md")
        log = os.path.join(self.dir, "git.log")

        def measured():
            for path in (log, self.spawns):
                if os.path.exists(path):
                    os.remove(path)
            self.event("StopFailure", error="rate_limit")
            return len(tm.read_lines(log)) + len(tm.read_lines(self.spawns))

        def stated(label):
            text = tm.Path(record).read_text(encoding="utf-8") if os.path.exists(record) else ""
            found = re.search(r"Process starts per %s: (\d+)\b" % label, text)
            self.assertIsNotNone(found, "the record states no `Process starts per %s: N`" % label)
            return int(found.group(1))

        self.event("StopFailure", error="rate_limit")  # a first save builds the cache
        self.machine.stub_actions({}, log=log)
        before = self.tip()
        normal = measured()
        self.assertEqual(self.bare("rev-list", "--count", "%s..%s" % (before, self.tip())), "1", "commits per save")
        self.seed("working")
        self.lands_first("working", "2001-01-01T00:00:00Z", log=log)
        rejected = measured()
        self.assertEqual((normal, rejected), (stated("save"), stated("rejected push")))
        os.remove(self.spawns)
        self.run_hook("stall_watch.py", {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                         "tool_input": {"command": "true"}}, "--hook")
        self.assertEqual(tm.read_lines(self.spawns), [], "a tool call started a save")


if __name__ == "__main__":
    unittest.main()
