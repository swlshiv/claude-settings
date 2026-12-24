#!/usr/bin/env python3
"""Cases for the session title status codes (decision session-title-status). Standard library only.

Run it from the repository root:

    python3 hooks/test_title_status.py

Contract:
- hooks/title_status.py: CODES, SEP, code_of(title) -> (code or "", rest).
- hooks/local_time.py on UserPromptSubmit: a typed message that ends a `!!` or `??` code prints the rename line, and
  any other typed message of a titled session prints a title check. No hook sets `sessionTitle`: the desktop list does
  not show it, and the transcript would then hide the stale code.
- `title_status.py --wrap-up` (PostToolUse on mcp__ccd_turn__wrap_up) and the printed reminder lines: the title to set
  is written as `<code> - <new words>`. The old title is named only as the old one. Every code is named. A reminder
  line shows only in a desktop or cloud session. The merge tool's lines (`mq`, `fin`) have their cases in merge/test_merge.py.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "testing"))
import cost_probe  # noqa: E402  the shared cost counters and the hook run (testing/cost_probe.py)
from title_codes import CODES, set_codes  # noqa: E402  the codes the tests expect
from app_notice_fixture import app_prompt  # noqa: E402  the one app block
from shared_names import TASK_NOTIFICATION_TAG, SYSTEM_REMINDER_TAG, HAND_BACK_NAME, PEER_FRAME_NAME  # noqa: E402
sys.path.append(os.path.join(REPO, "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run

ROOT = _test_temp.run_folder()
MODULE = os.path.join(HERE, "title_status.py")
LOCAL_TIME = os.path.join(HERE, "local_time.py")
SESSION = "title-status-case"
CLEARED = {"MAILBOX_REPO": "", "MAILBOX_CACHE": "", "LOCAL_TIME_NOW": "2026-12-22T18:00:00+00:00", "GH_REPO": "",
           "CLAUDE_CODE_REMOTE": "", "CLAUDE_CODE_REMOTE_SESSION_ID": ""}


KEPT = "Keep an ending such as ` - C1`, and a standing role name such as `claude-settings Triage`."


def asked(text):
    """The titles a printed line says to set."""
    return re.findall(r"title to `([^`]*)`", text)


def new_title(code):
    return code + " - <new words>" if code else "<new words>"


def folder():
    return tempfile.mkdtemp(prefix="case_", dir=ROOT)


def custom_title(title):
    return {"type": "custom-title", "customTitle": title, "sessionId": SESSION}


def user_record(text, **extra):
    return dict({"type": "user", "message": {"role": "user", "content": text}}, **extra)


def transcript(where, records):
    path = os.path.join(where, "transcript.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in records))
    return path


def env_for(where, entrypoint="claude-desktop"):
    return dict(CLEARED, HOME=where, USERPROFILE=where, CLAUDE_CODE_ENTRYPOINT=entrypoint)


def message(prompt="carry on", title=None, earlier=(), typed=True, readable=True, record=None, entrypoint="claude-desktop", cloud=False):
    """One UserPromptSubmit run of local_time.py. `earlier`: the transcript's custom-title values, oldest first."""
    where = folder()
    records = [custom_title(t) for t in earlier]
    records.append(record if record is not None else user_record(prompt))
    path = transcript(where, records) if readable else os.path.join(where, "missing.jsonl")
    payload = {"session_id": SESSION, "prompt": prompt, "transcript_path": path, "cwd": where}
    if title is not None:
        payload["session_title"] = title
    env = cloud_env(where) if cloud else env_for(where, entrypoint)
    return cost_probe.run_hook(LOCAL_TIME, json.dumps(payload), where, env=env)


def output_of(run):
    """The hookSpecificOutput of a run, or {} when stdout is not one JSON object."""
    try:
        return json.loads(run["out"]).get("hookSpecificOutput") or {}
    except (ValueError, AttributeError):
        return {}


class Code(unittest.TestCase):
    def test_only_a_known_code_before_the_separator_is_a_code(self):
        self.assertTrue(os.path.isfile(MODULE), "hooks/title_status.py does not exist")
        spec = importlib.util.spec_from_file_location("title_status_under_test", MODULE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual((tuple(module.CODES), module.SEP), (CODES, " - "))
        rows = [("%s - Ship it - C3" % c, (c, "Ship it - C3")) for c in CODES]
        rows += [(t, ("", t)) for t in ("Held back - C3", "final report", "wait for CI", "rev-2 of the page",
                                        "Ship the fin - C3", "!!urgent", "held", "Ship it - C3", "")]
        for title, want in rows:
            with self.subTest(title=title):
                self.assertEqual(tuple(module.code_of(title)), want)


class OwnerMessage(unittest.TestCase):
    def assert_rename(self, run, code, old):
        """The rename to `code` and new words. `old` is the shown title, named only as the old one."""
        self.assertEqual(run["code"], 0, run["err"])
        self.assertIn("Title code: set this session's title to `%s`%s (mcp__ccd_session_mgmt__set_session_title)"
                      % (new_title(code), "" if code else ", with no code"), run["out"],
                      "the hook printed no such rename line")
        self.assertEqual(asked(run["out"]), [new_title(code)], "the line hands another title to set")
        self.assert_old_only(run["out"], "The old title was `%s`: do not copy its words." % old, old)
        self.assertIn(KEPT, run["out"])
        self.assertNotIn("sessionTitle", run["out"], "the hook set the title itself")
        self.assertIn("Local time:", run["out"], "the time line left the output")

    def assert_old_only(self, out, named, old):
        self.assertIn(named, out, "the old title is not named as the old one")
        self.assertEqual(out.count(old.partition(" - ")[2] or old), 1, "the old words appear a second time")

    def assert_check(self, run, old):
        self.assertEqual(run["code"], 0, run["err"])
        self.assertIn("Title check: the old title reads `%s`. Write the words fresh" % old, run["out"],
                      "the typed message printed no title check")
        self.assertIn("Do this at the end of the turn. " + KEPT, run["out"])
        self.assertEqual(asked(run["out"]), [], "the check hands a title to set")
        self.assertNotIn("Title code:", run["out"], "a rename line beside the check")
        self.assertNotIn("sessionTitle", run["out"])
        self.assertIn("Local time:", run["out"], "the time line left the output")

    def assert_no_title(self, run):
        self.assertEqual(run["code"], 0, run["err"])
        self.assertNotIn("sessionTitle", run["out"])
        self.assertNotIn("Title code:", run["out"])
        self.assertNotIn("Title check:", run["out"])
        self.assertNotIn("Traceback", run["err"])
        self.assertIn("Local time:", run["out"], "the time line was lost")

    def test_a_typed_message_leaves_the_code_underneath(self):
        x = "Ship it - C3"
        rows = [("%s was under" % c, ["%s - %s" % (c, x), "?? - " + x, "!! - " + x], c)
                for c in ("held", "rev", "mq", "wait")]
        rows += [("no earlier title", [], ""),
                 ("fin was under", ["fin - " + x], ""),
                 ("the bare title was under an older code", ["rev - " + x, x], ""),
                 ("fin was under an older code", ["rev - " + x, "fin - " + x], ""),
                 ("the newest code under other words", ["mq - " + x, "rev - Other - C3"], "rev"),
                 ("only other words", ["rev - Other - C3"], "rev")]
        for name, earlier, want in rows:
            for code in ("!!", "??"):
                with self.subTest(name, code=code):
                    now = "%s - %s" % (code, x)
                    self.assert_rename(message(title=now, earlier=earlier + [now]), want, now)

    def test_the_title_comes_from_the_input_and_else_from_the_transcript(self):
        with self.subTest("no session_title: the last custom title"):
            self.assert_rename(message(earlier=["rev - X", "!! - X"]), "rev", "!! - X")
        with self.subTest("an app block ahead of typed words is a typed message"):
            self.assert_rename(message(app_prompt("yes do that"), title="?? - X"), "", "?? - X")
        with self.subTest("the input wins over the transcript"):
            self.assert_check(message(title="rev - X", earlier=["!! - X"]), "rev - X")
        with self.subTest("unreadable transcript, no session_title"):
            self.assert_no_title(message(readable=False))
        with self.subTest("unreadable transcript, so the code underneath is unknown"):
            self.assert_no_title(message(title="!! - X", readable=False))

    def test_other_codes_get_a_check_and_messages_no_person_typed_get_nothing(self):
        self.assert_rename(message(title="!! - X"), "", "!! - X")  # the allowed case beside the silent ones
        for title in ["%s - X" % c for c in CODES[2:]] + ["X - C3", "Held back", "!!urgent", "??? - X",
                                                          "claude-settings Triage"]:
            with self.subTest(title=title):
                self.assert_check(message(title=title), title)
        with self.subTest("no session_title: the check quotes the last custom title"):
            self.assert_check(message(earlier=["Older", "Newer"]), "Newer")
        frame = '<%s from="a">done</%s>'
        rows = [("task notification", TASK_NOTIFICATION_TAG + "\n<status>completed</status>\n</task-notification>"),
                ("peer message", frame % (PEER_FRAME_NAME, PEER_FRAME_NAME)),
                ("framed agent message", "Another Claude session sent a message:\n" + frame % (HAND_BACK_NAME, HAND_BACK_NAME)),
                ("system reminder", SYSTEM_REMINDER_TAG + "a timer fired</system-reminder>"),
                ("CI monitor event", "<ci-monitor-event>\nCI red on abc1234\n</ci-monitor-event>")]
        for name, prompt in rows:
            for title in ("!! - X", "rev - X"):
                with self.subTest(name, title=title):
                    self.assert_no_title(message(prompt, title=title))
        with self.subTest("a timed check-in, known by its transcript record"):
            prompt = "Check the CI run now"
            record = user_record(prompt, isMeta=True, promptSource="system")
            self.assert_no_title(message(prompt, title="!! - X", record=record))
        prompt = "Check the CI run on the pull request now"
        for tool in ("CronCreate", "ScheduleWakeup"):
            sent = {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "t1", "name": tool, "input": {"prompt": prompt}}]}}
            with self.subTest("a check-in whose own record is not on disk yet", tool=tool):
                self.assert_no_title(message(prompt, title="!! - X", record=sent))
            with self.subTest("a typed message of other words still removes the code", tool=tool):
                self.assert_rename(message("yes, merge that pull request now", title="!! - X", record=sent), "", "!! - X")
        with self.subTest("a fired scheduled task"):
            fired = prompt + "\n" + SYSTEM_REMINDER_TAG + "\nThis task fired at 10:00.</system-reminder>"
            for title in ("!! - X", "rev - X"):
                self.assert_no_title(message(fired, title=title, record=custom_title(title)))

        # A cloud session: the event frames it is sent, and its own send_later check-in, whose record is not on disk yet.
        wait = "Check the CI run on the pull request now"
        sent = {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "t2", "name": "mcp__claude-code-remote__send_later",
             "input": {"message": wait, "delay_minutes": 30}}]}}
        machine = [("child session event", "<child-session-event>done</child-session-event>", None),
                   ("GitHub event", '<event source="github">pull_request</event>', None),
                   ("GitHub webhook activity", "<github-webhook-activity>CI failed on PR 7</github-webhook-activity>",
                    None),
                   ("send_later check-in", wait, sent)]
        for name, prompt, record in machine:
            for title in ("?? - X", "rev - X", None):
                with self.subTest("cloud: " + name, title=title):
                    self.assert_no_title(message(prompt, title=title, record=record, cloud=True))
        typed = [("plain words", "yes, merge that pull request now"),
                 ("a tag quoted mid-sentence", "why did <github-webhook-activity> and <child-session-event> rename it?"),
                 ("a pasted block", '<pasted_content>\n<event source="github">x</event>\n</pasted_content>\nfix this')]
        for name, prompt in typed:
            with self.subTest("cloud, typed: " + name):
                run = message(prompt, title="rev - X", record=sent, cloud=True)
                self.assertIn("Title check: the old title reads `rev - X`", run["out"],
                              "the owner's typed message printed no title check: " + run["err"])
                run = message(prompt, title="?? - X", record=sent, cloud=True)
                self.assertIn("set this session's title to `<new words>`, with no code", run["out"],
                              "the owner's typed message kept the code: " + run["err"])

    def test_a_session_outside_the_desktop_app_gets_no_line(self):
        self.assert_rename(message(title="!! - X"), "", "!! - X")  # the desktop case beside the silent ones
        for entrypoint in ("cli", "sdk-cli", ""):
            for title in ("!! - X", "X"):
                with self.subTest(entrypoint=entrypoint, title=title):
                    self.assert_no_title(message(title=title, entrypoint=entrypoint))

    def test_a_title_change_starts_no_process_and_writes_no_extra_file(self):
        coded = message(title="!! - X")
        plain = message(title="X")
        self.assert_rename(coded, "", "!! - X")  # scope: the coded and plain runs took the paths that this case measures
        self.assert_check(plain, "X")
        self.assertEqual(coded["children"], plain["children"])
        self.assertEqual(coded["files"], plain["files"])


def wrap_up(tool_input, title=None, readable=True, raw=None, **extra):
    """One `title_status.py --wrap-up` run. -> (the run, its additionalContext or "", files changed in the folder)."""
    where = folder()
    records = [custom_title("rev - Older title")] + ([custom_title(title)] if title else [])
    path = transcript(where, records) if readable else os.path.join(where, "missing.jsonl")
    if raw is None:
        raw = json.dumps(dict({"session_id": SESSION, "tool_name": "mcp__ccd_turn__wrap_up", "tool_input": tool_input,
                               "transcript_path": path, "cwd": where}, **extra))
    before = cost_probe.snapshot(where)
    run = cost_probe.run_hook(MODULE, raw, where, env=env_for(where), args=("--wrap-up",))
    changed = [f for f in cost_probe.written(before, cost_probe.snapshot(where)) if f != "events.log"]
    out = output_of(run)
    if out:
        assert out.get("hookEventName") == "PostToolUse", run["out"]
    return run, out.get("additionalContext", ""), changed


class WrapUp(unittest.TestCase):
    REST = "Ship it - C3"

    def test_it_asks_for_a_rename_only_when_the_code_must_change(self):
        x = self.REST
        ask = {"recap": "r", "ask": "Merge it?"}
        stuck = dict(ask, blocked=True)
        done = {"recap": "r"}
        rows = [("blocked ask", stuck, x, "!!"), ("open question", ask, x, "??"),
                ("blocked over a question", stuck, "?? - " + x, "!!"), ("question over a block", ask, "!! - " + x, "??"),
                ("question over review", ask, "rev - " + x, "??")]
        for name, tool_input, title, want in rows:
            with self.subTest(name):
                run, text, changed = wrap_up(tool_input, title)
                self.assertEqual(run["code"], 0, run["err"])
                self.assertIn("mcp__ccd_session_mgmt__set_session_title", text, run["out"] + run["err"])
                self.assertEqual(asked(text), [new_title(want)], "the line hands another title to set")
                old = title
                self.assertIn("The old title was `%s`: do not copy its words." % old, text)
                self.assertEqual(text.count(x), 1, "the old words appear a second time")
                self.assertEqual([c for c in CODES if c not in text], [], "a code is not named")
                self.assertIn("Write the words fresh from what this session is doing now", text)
                self.assertIn(KEPT, text)
                self.assertEqual((run["children"], changed), ([], []), "a child process or a written file")
        for code in ("!!", "??"):
            with self.subTest("the ask is gone", code=code):
                run, text, changed = wrap_up(done, "%s - %s" % (code, x))
                self.assertIn("mcp__ccd_session_mgmt__set_session_title", text, run["out"] + run["err"])
                self.assertEqual(asked(text), [new_title("rev")], "the code underneath, under other words, did not come back")
                self.assertIn("The old title was `%s - %s`" % (code, x), text)
                self.assertEqual(text.count(x), 1, "the old words appear a second time")
        check =[("already blocked", stuck, "!! - " + x), ("already asking", ask, "?? - " + x),
                 ("no code", done, x), ("review", done, "rev - " + x), ("fin", done, "fin - " + x)]
        for name, tool_input, title in check:
            with self.subTest("the code is right, so the whole title is checked", name=name):
                run, text, changed = wrap_up(tool_input, title)
                self.assertIn("Title check: the old title reads `%s`" % title, text, run["out"] + run["err"])
                self.assertEqual((asked(text), text.count(x)), ([], 1), "the old words are handed as the title to set")
                self.assertIn("Write the words fresh from what this session is doing now", text)
                self.assertIn(KEPT, text)
                self.assertIn("mcp__ccd_session_mgmt__set_session_title", text)
                self.assertEqual([c for c in CODES if c not in text], [], "a code is not named")
                self.assertEqual((run["code"], run["children"], changed), (0, [], []), run["err"])
        with self.subTest("an agent cannot rename the session it runs in"):
            run, _text, changed = wrap_up(ask, x, agent_id="a1b2c3")
            self.assertEqual((run["code"], run["out"], changed), (0, "", []), run["err"])

    def test_bad_or_empty_input_is_silent_and_an_unread_transcript_never_crashes(self):
        for raw in ("", "not json", "[]", "{}", json.dumps({"tool_name": "mcp__ccd_turn__wrap_up", "tool_input": 7})):
            with self.subTest(raw=raw):
                run, _text, changed = wrap_up(None, raw=raw)
                self.assertEqual((run["code"], run["out"], changed), (0, "", []), run["err"])
        for tool_input in ({"recap": "r"}, {"recap": "r", "ask": "q", "blocked": True}):
            with self.subTest("unreadable transcript", tool_input=tool_input):
                run, _text, changed = wrap_up(tool_input, readable=False)
                self.assertEqual((run["code"], run["out"], changed), (0, "", []), run["err"])
                self.assertNotIn("Traceback", run["err"])

    def test_settings_runs_it_after_the_next_step_box(self):
        with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as f:
            groups = json.load(f)["hooks"]["PostToolUse"]
        commands = [h["command"] for g in groups if g.get("matcher") == "mcp__ccd_turn__wrap_up|WrapUp" for h in g["hooks"]]
        self.assertEqual(len(commands), 1, "settings.json has no single PostToolUse hook for the next-step box")
        if os.name == "nt":
            return  # the row's shell form runs under Git Bash in the app; a Windows child cannot name that bash safely
        where = folder()
        payload = json.dumps({"tool_name": "mcp__ccd_turn__wrap_up", "tool_input": {"recap": "r", "ask": "q"},
                              "transcript_path": transcript(where, [custom_title("X")])})
        env = dict(os.environ, **env_for(where), CLAUDE_CONFIG_DIR=REPO, PYTHONDONTWRITEBYTECODE="1")
        run = subprocess.run([shutil.which("bash"), "-c", commands[0]], input=payload, env=env, cwd=where,
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("title to `?? - <new words>`", run.stdout, "the wired command printed no rename line: " + run.stderr)


CLOUD_TOOL = "mcp__claude-code-remote__set_session_title"


def renamed(title, session="session_abc"):
    """A transcript record of a cloud session's own rename call."""
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t", "name": CLOUD_TOOL, "input": {"session_id": session, "title": title}}]}}


def cloud_env(where):
    return dict(env_for(where, "remote_desktop"), CLAUDE_CODE_REMOTE="true", CLAUDE_CODE_REMOTE_SESSION_ID="cse_abc")


class Cloud(unittest.TestCase):
    """A cloud session writes no custom-title record. Its title is the one its own rename call gave."""

    def box(self, tool_input, records):
        where = folder()
        path = transcript(where, records)
        raw = json.dumps({"session_id": SESSION, "tool_name": "WrapUp", "tool_input": tool_input, "transcript_path": path})
        run = cost_probe.run_hook(MODULE, raw, where, env=cloud_env(where), args=("--wrap-up",))
        return output_of(run).get("additionalContext", "")

    def test_the_box_names_the_cloud_tool_and_this_session(self):
        rows = [("never renamed, a question", {"ask": "q"}, [], "title to `?? - <new words>`"),
                ("never renamed, no question", {"recap": "r"}, [], "Title check: read this session's old title"),
                ("renamed, a question", {"ask": "q"}, [renamed("held - X")], "old title was `held - X`"),
                ("renamed, no question", {"recap": "r"}, [renamed("held - X")], "old title reads `held - X`"),
                ("another session's rename is not this title", {"recap": "r"},
                 [renamed("fin - Y", "session_other")], "Title check: read this session's old title")]
        for name, tool_input, records, want in rows:
            with self.subTest(name):
                text = self.box(tool_input, records)
                self.assertIn(want, text)
                self.assertIn("%s, session_id `session_abc`" % CLOUD_TOOL, text)
                self.assertEqual(asked(text), [new_title("??")] if tool_input.get("ask") else [])

    def test_a_typed_message_ends_a_cloud_code(self):
        where = folder()
        path = transcript(where, [renamed("?? - X"), user_record("yes")])
        payload = {"session_id": SESSION, "prompt": "yes", "transcript_path": path, "cwd": where}
        run = cost_probe.run_hook(LOCAL_TIME, json.dumps(payload), where, env=cloud_env(where))
        self.assertIn("set this session's title to `<new words>`, with no code (%s" % CLOUD_TOOL, run["out"], run["err"])
        self.assertEqual(asked(run["out"]), ["<new words>"])
        with self.subTest("never renamed: the check asks it to read its title"):
            path = transcript(where, [user_record("yes")])
            run = cost_probe.run_hook(LOCAL_TIME, json.dumps(dict(payload, transcript_path=path)), where, env=cloud_env(where))
            self.assertIn("Title check: read this session's old title (get_session)", run["out"], run["err"])
            self.assertIn("%s, session_id `session_abc`" % CLOUD_TOOL, run["out"])
            self.assertEqual(asked(run["out"]), [])

    def test_settings_runs_it_after_the_cloud_box(self):
        with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as f:
            groups = json.load(f)["hooks"]["PostToolUse"]
        matched = [g for g in groups if "WrapUp" in g.get("matcher", "").split("|")
                   and any("--wrap-up" in h.get("command", "") for h in g["hooks"])]
        self.assertEqual(len(matched), 1)


URL = "https://github.com/o/r/pull/7"


def created(command="gh pr create --title t --body b", stdout=URL + "\n", entrypoint="claude-desktop", **extra):
    """One PostToolUse run of title_status.py --pr-opened on a Bash call. No gh is on PATH."""
    where = folder()
    empty = os.path.join(where, "bin")
    os.makedirs(empty)
    payload = json.dumps(dict({"tool_name": "Bash", "tool_input": {"command": command},
                               "tool_response": {"stdout": stdout, "stderr": ""}, "cwd": where}, **extra))
    env = dict(env_for(where, entrypoint), PATH=empty)
    return cost_probe.run_hook(MODULE, payload, where, env=env, args=["--pr-opened"])


class PullRequestOpened(unittest.TestCase):
    def test_a_desktop_session_is_told_to_show_rev(self):
        for command in ("gh pr create --title t --body b", "gh pr create --draft --title t --body b"):
            with self.subTest(command=command):
                run = created(command)
                text = output_of(run).get("additionalContext", "")
                self.assertEqual((run["code"], set_codes(text)), (0, ["rev"]), "no `rev - ` line reached the session: " + run["out"] + run["err"])
                self.assertEqual([c for c in CODES if c not in text], [], "a code is not named")
                self.assertEqual(run["children"], [], "the line cost a process")
                self.assertIn("at the end of this turn", text)
        self.assertEqual(set_codes(output_of(created(entrypoint="claude-desktop-3p")).get("additionalContext", "")), ["rev"])
        silent = [("command line", {"entrypoint": "cli"}), ("cloud", {"entrypoint": "remote"}), ("unset", {"entrypoint": ""}),
                  ("no PR URL: the create failed", {"stdout": ""}),
                  ("the words are only quoted", {"command": 'echo "gh pr create"'}),
                  ("another gh call", {"command": "gh pr view 7"}),
                  ("an agent cannot rename the session it runs in", {"agent_id": "a1b2c3"})]
        for name, change in silent:
            with self.subTest(name):
                run = created(**change)
                self.assertEqual((run["code"], run["out"]), (0, ""), run["err"])

    def test_settings_runs_it_only_on_a_create_call(self):
        with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as f:
            groups = json.load(f)["hooks"]["PostToolUse"]
        rows = [(g.get("matcher"), h.get("if")) for g in groups for h in g["hooks"] if "--pr-opened" in h.get("command", "")]
        self.assertEqual(sorted(rows), [("Bash", "Bash(*create*)"), ("PowerShell", "PowerShell(*create*)")])


if __name__ == "__main__":
    unittest.main()
