#!/usr/bin/env python3
"""Cases for the session title status codes (decision session-title-status). Standard library only.

Run it from the repository root:

    python3 hooks/test_title_status.py

Contract:
- hooks/title_status.py: CODES, code_of(title) -> (code or "", rest), short_name(repo name) -> the short name.
- A work title is `<code> [<repo>] <Kind>: <words>`, and a role title `<code> [<repo>] <Role>`, with `[<repo>-c]` in a
  cloud session. At most 35 characters.
- The rename check refuses new words or a new kind until the owner types a message (a slash command and an answer in a
  question box count) or a pull request opens or merges. A rename to or from a role title and a rename of
  another session are always allowed. `fin` is no exception: a rename to it changes the code, not the words.
- Words change only then (owner, card 1400, 04:06 CST Dec 25, 2026): the message line and the pull-request lines ask for
  fresh words; the next-step box, Stop, merge-queue and
  after-merge lines say to keep the words and set only the code.
- A PreToolUse hook of settings.json runs title_status.py on the two rename tools and refuses a wrong title.
- hooks/local_time.py on UserPromptSubmit: a typed message that ends a `!!` or `??` code prints the rename line, and
  any other typed message of a titled session prints a title check. Each line asks for `bz` with the first tool call.
  A message no person typed gets no title line. No hook sets `sessionTitle`: the desktop list does not show it, and the
  transcript would then hide the stale code.
- A typed message's line and the next-step box's line are short when the title in hand has the `[<repo>]` form, and carry
  the full form rules when it is old-form, missing or unknown.
- `title_status.py --wrap-up` (PostToolUse on mcp__ccd_turn__wrap_up) and the printed reminder lines: the title to set
  is written as `<code> [<repo>]...: <words>`. The old title is named only as the old one. Every code is named. A reminder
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
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "testing"))
sys.path.append(HERE)
import cost_probe  # noqa: E402  the shared cost counters and the hook run (testing/cost_probe.py)
from title_codes import CODES, KINDS, ROLES, SHORT_NAMES, set_codes  # noqa: E402  the codes the tests expect
from app_notice_fixture import app_prompt  # noqa: E402  the one app block
from shared_names import MERGED_AS_LINE, MERGE_ENQUEUED_LINE, TASK_NOTIFICATION_TAG, SYSTEM_REMINDER_TAG, HAND_BACK_NAME, PEER_FRAME_NAME  # noqa: E402
sys.path.append(os.path.join(REPO, "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run
import children  # noqa: E402  the one reader of docs/children.txt

ROOT = _test_temp.run_folder()
MODULE = os.path.join(HERE, "title_status.py")
LOCAL_TIME = os.path.join(HERE, "local_time.py")
SESSION = "title-status-case"
CLEARED = {"MAILBOX_REPO": "", "MAILBOX_CACHE": "", "LOCAL_TIME_NOW": "2026-12-22T18:00:00+00:00", "GH_REPO": "",
           "CLAUDE_CODE_REMOTE": "", "CLAUDE_CODE_REMOTE_SESSION_ID": "", "CLAUDE_CODE_HOST_SESSION_ID": ""}


DESKTOP_TOOL = "mcp__ccd_session_mgmt__set_session_title"
CLOUD_TOOL = "mcp__claude-code-remote__set_session_title"


def asked(text):
    """The titles a printed line says to set."""
    return re.findall(r"title to `([^`]*)`", text)


def title_form(code, in_cloud=False):
    """A pattern for the title a line asks for: the code, the repo to fill in, maybe a role, and new words."""
    return r"^%s\[<repo>%s\][^`]*: <[^<>`]+>$" % (re.escape(code + " ") if code else "", "-c" if in_cloud else "")


def new_form(title):
    """Whether `title` is a work title or a role title in the `[<repo>]` or `[<repo>-c]` form, with a known code or none."""
    codes = "|".join(re.escape(c) for c in CODES)
    body = r"(?:(?:%s): \S.*|(?:%s)(?: - C\d+)?)" % ("|".join(KINDS), "|".join(ROLES))
    return bool(title and re.match(r"(?:(?:%s) )?\[[a-z0-9]+(?:-c)?\] %s\Z" % (codes, body), title))


class Lines(unittest.TestCase):
    """The assertions every printed line shares. It holds no case."""

    def assert_asked(self, text, code, in_cloud=False, bz_too=False):
        """The one title `text` asks for has the form of `code`. `bz_too`: the `bz` sentence may name its own title."""
        titles = [t for t in asked(text) if not (bz_too and code != "bz" and t.startswith("bz "))]
        self.assertEqual(len(titles), 1, "the line does not ask for one title: %r" % titles)
        self.assertRegex(titles[0], title_form(code, in_cloud), "the line asks for another title form")

    def assert_rules(self, text, in_cloud=False):
        self.assertIn(", ".join(CODES), text, "the codes are not listed, highest first")
        self.assertIn("-c]" if in_cloud else "<repo>]", text, "the line states no title form")
        if not in_cloud:
            self.assertNotIn("-c]", text, "a local session is shown the cloud bracket")
        for repo in ("session-mailbox", "claude-settings", "degen", "banchi", "home"):  # no naming rule gives these
            self.assertRegex(text, r"%s\W{1,5}%s\b" % (repo, SHORT_NAMES[repo]), "the short-name row of %s is missing" % repo)
        for repo in ("mailaudit", "excel-ui-kit", "tile-windows"):  # the naming rule gives these
            self.assertNotRegex(text, r"%s\W{1,5}%s\b" % (repo, SHORT_NAMES[repo]), "a row the naming rule gives: " + repo)
        self.assertIn("first letter", text, "no rule for an unlisted repo")
        self.assertRegex(text, r"(?i)<kind>:", "the line does not state the work title's form")
        self.assertRegex(text, r"\b35\b", "the cap of 35 is not stated")
        self.assertIn("Title Case", text, "the case of the words is not stated")
        for kind in KINDS:
            self.assertRegex(text, r"\b%s\b" % kind, "a kind is missing")
        for role in ROLES:
            self.assertRegex(text, r"\b%s\b" % role, "a role name is missing")
        self.assertRegex(text, r"\balone\b", "the line does not say a role title is the name alone")
        self.assertNotRegex(text, r"\bcoo\b", "the line still names the old role word")
        self.assertRegex(text, r"(?i)\bgoal\b", "the line does not say the words name the goal")
        self.assertRegex(text, r"(?is)several pull requests.{0,80}share", "no rule for several pull requests")
        self.assertRegex(text, r"(?i)\bmessage\b", "the line does not say a message lets the words change")
        self.assertRegex(text, r"(?i)\bmerge[sd]?\b", "the line does not say a merge lets the words change")
        self.assertIn(" - C1", text, "the line does not keep an ending")

    def assert_form(self, text, old, in_cloud=False):
        """The short line when `old`, the title in hand, has the new form; else the full rules."""
        if not new_form(old):
            self.assert_rules(text, in_cloud)
            return
        self.assertIn("Title ", text, "scope: no title line")
        line = text[text.index("Title "):].strip()
        self.assertLess(len(line), 700, "the line under a new-form title is long")
        self.assertIn("[<repo>-c]" if in_cloud else "[<repo>]", line, "the line names no title form")
        if not in_cloud:
            self.assertNotIn("-c]", line, "a local session is shown the cloud bracket")
        self.assertIn(", ".join(CODES), line, "the codes are not listed, highest first")
        self.assertRegex(line, r"\b35\b", "the short line states another cap")
        for repo, short in SHORT_NAMES.items():
            self.assertNotRegex(line, r"\b%s\W{1,5}%s\b" % (repo, short), "the short line holds the short-name table")
        self.assertNotIn("first letter", line, "the short line holds the unlisted-repo rule")
        self.assertNotIn("claude-settings Triage", line, "the short line holds the role conversion")

    def assert_keeps(self, text):
        """A line that fires on no message and no pull request (owner, card 1400, 04:06 CST Dec 25, 2026)."""
        self.assertNotIn("Write the words fresh", text, "the line asks for fresh words")
        self.assertNotRegex(text, r"(?i)do not copy|<new words>", "the line asks for other words")
        self.assertRegex(text, r"(?i)\bkeep\b(?: [\w`]+){0,3} words\b", "the line does not say to keep the words")

    def assert_code_only(self, text, code):
        """The one title `text` asks for starts with `code`, or with the repo when `code` is ""."""
        titles = asked(text)
        self.assertEqual(len(titles), 1, "the line does not ask for one title: %r" % titles)
        self.assertRegex(titles[0], r"^%s\[" % re.escape(code + " " if code else ""), "the line asks for another code")

    def assert_bz(self, text):
        self.assertRegex(text, r"\bbz\b[^\n]*first tool call|first tool call[^\n]*\bbz\b", "no `bz` with the first tool call")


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


def output_text(run):
    """The context a run adds to the session."""
    return output_of(run).get("additionalContext") or run["out"]


def load_module():
    spec = importlib.util.spec_from_file_location("title_status_under_test", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Code(unittest.TestCase):
    def test_only_a_known_code_before_the_separator_is_a_code(self):
        self.assertTrue(os.path.isfile(MODULE), "hooks/title_status.py does not exist")
        module = load_module()
        self.assertEqual(tuple(module.CODES), CODES)
        self.assertEqual(tuple(module.KINDS), KINDS)
        self.assertEqual(tuple(module.ROLES), ROLES)
        rows = [("%s [cs]: Wake Fixes - C3" % c, (c, "[cs]: Wake Fixes - C3")) for c in CODES]
        rows += [("mq [dg-c] triage: Wake Fixes", ("mq", "[dg-c] triage: Wake Fixes")),
                 ("held - Ship it", ("park", "Ship it")), ("wait - Ship it", ("W8", "Ship it")),
                 ("rev - Ship it - C3", ("rev", "Ship it - C3")),
                 ("mq [cs-c] Plumb: Title Shape", ("mq", "[cs-c] Plumb: Title Shape")),
                 ("!! [cs] Triage - C1", ("!!", "[cs] Triage - C1")),
                 ("[cs] Coordinator - C1", ("", "[cs] Coordinator - C1"))]
        rows += [(t, ("", t)) for t in ("[cs]: Wake Fixes", "Held back - C3", "final report", "wait for CI",
                                        "rev-2 of the page", "Ship the fin - C3", "!!urgent", "held", "bz",
                                        "Ship it - C3", "")]
        for title, want in rows:
            with self.subTest(title=title):
                self.assertEqual(tuple(module.code_of(title)), want)


class ShortNames(unittest.TestCase):
    """The short repo names (hooks/title_status.py short_name)."""

    def short_name(self):
        short = getattr(load_module(), "short_name", None)
        self.assertIsNotNone(short, "hooks/title_status.py has no short_name")
        return short

    def test_a_listed_repo_takes_its_row_and_another_its_first_letters(self):
        short = self.short_name()
        rows = list(SHORT_NAMES.items())
        rows += [("frag-head-beta", "fh"), ("ios-adblock", "ia"), ("q_max", "qm"), ("a.tool", "at"), ("joyous", "jo")]
        rows += [("maps", "ma2")]  # its two letters are mailaudit's
        for repo, want in rows:
            with self.subTest(repo=repo):
                self.assertEqual(short(repo), want)

    def test_the_table_is_the_owners_and_no_two_rows_share_a_value(self):
        table = load_module().SHORT_NAMES
        self.assertEqual(table, SHORT_NAMES, "the short-name table is not the owner's")
        self.assertEqual(len(set(table.values())), len(table), "two rows share a short name")

    def test_no_two_registered_repos_without_a_row_share_a_short_name(self):
        short = self.short_name()
        path = children.DEFAULT_FILE
        names = [n.partition("/")[2] for n, _ in children.parse(path, children.read_lines(path))]
        self.assertTrue(names, "scope: docs/children.txt lists no repo")
        seen = {}
        for name in names:
            if name not in SHORT_NAMES:
                seen.setdefault(short(name), []).append(name)
        clashes = {k: v for k, v in seen.items() if len(v) > 1}
        self.assertEqual(clashes, {}, "two registered repos share a short name: add rows such as de1 and de2")


class OwnerMessage(Lines):
    def assert_rename(self, run, code, old):
        """The rename to `code` and new words. `old` is the shown title, named only as the old one."""
        self.assertEqual(run["code"], 0, run["err"])
        self.assertIn("Title code: set this session's title to `", run["out"], "the hook printed no rename line")
        out = output_text(run)
        self.assert_asked(out, code, bz_too=True)
        self.assertIn("Write the words fresh", out, "the message line does not ask for fresh words")
        self.assertIn("(%s)" % DESKTOP_TOOL, out)
        self.assert_old_only(out, "The old title was `%s`: do not copy its words." % old, old)
        self.assert_form(out, old)
        self.assert_bz(out)
        self.assertNotIn("sessionTitle", run["out"], "the hook set the title itself")
        self.assertIn("Local time:", run["out"], "the time line left the output")

    def assert_old_only(self, out, named, old):
        self.assertIn(named, out, "the old title is not named as the old one")
        self.assertEqual(out.count("Ship It" if "Ship It" in old else old), 1, "the old words appear a second time")

    def assert_check(self, run, old):
        self.assertEqual(run["code"], 0, run["err"])
        self.assertIn("Title check: the old title reads `%s`" % old, run["out"], "the typed message printed no title check")
        out = output_text(run)
        self.assertIn("end of the turn", out)
        self.assert_form(out, old, in_cloud="-c]" in old)
        self.assert_bz(out)
        self.assertIn("Write the words fresh", out, "the check does not ask for fresh words")
        self.assertEqual([t for t in asked(out) if not t.startswith("bz ")], [], "the check hands a title to set")
        self.assertNotIn("Title code:", out, "a rename line beside the check")
        self.assertNotIn("sessionTitle", run["out"])
        self.assertIn("Local time:", run["out"], "the time line left the output")

    def assert_no_rename(self, run):
        self.assertEqual(run["code"], 0, run["err"])
        self.assertNotIn("sessionTitle", run["out"])
        self.assertNotIn("Title code:", run["out"], "a rename line")
        self.assertNotIn("Traceback", run["err"])
        self.assertIn("Local time:", run["out"], "the time line was lost")

    def assert_no_title(self, run):
        self.assert_no_rename(run)
        self.assertNotIn("Title", run["out"], "a title line")
        self.assertNotRegex(run["out"], r"\bbz\b")

    def test_a_typed_message_leaves_the_code_underneath(self):
        x = "[cs] Fix: Ship It - C3"
        rows = [("%s was under" % c, ["%s %s" % (c, x), "?? " + x, "!! " + x], c) for c in ("park", "rev", "mq", "W8")]
        rows += [("an old `held` title was under", ["held - Ship It - C3"], "park"),
                 ("an old `wait` title was under", ["wait - Ship It - C3"], "W8"),
                 ("no earlier title", [], ""),
                 ("fin was under", ["fin " + x], ""),
                 ("the bare title was under an older code", ["rev " + x, x], ""),
                 ("fin was under an older code", ["rev " + x, "fin " + x], ""),
                 ("the newest code under other words", ["mq " + x, "rev [cs] Fix: Other - C3"], "rev"),
                 ("only other words", ["rev [cs] Fix: Other - C3"], "rev")]
        for name, earlier, want in rows:
            for code in ("!!", "??"):
                with self.subTest(name, code=code):
                    now = "%s %s" % (code, x)
                    self.assert_rename(message(title=now, earlier=earlier + [now]), want, now)
        for code in ("!!", "??"):
            with self.subTest("an old-form title gets the full rules", code=code):
                now = "%s - Ship It - C3" % code
                self.assert_rename(message(title=now, earlier=[now]), "", now)

    def test_the_title_comes_from_the_input_and_else_from_the_transcript(self):
        with self.subTest("no session_title: the last custom title"):
            self.assert_rename(message(earlier=["rev [cs] Fix: X", "!! [cs] Fix: X"]), "rev", "!! [cs] Fix: X")
        with self.subTest("an app block ahead of typed words is a typed message"):
            self.assert_rename(message(app_prompt("yes do that"), title="?? [cs] Fix: X"), "", "?? [cs] Fix: X")
        with self.subTest("the input wins over the transcript"):
            self.assert_check(message(title="rev [cs] Fix: X", earlier=["!! [cs] Fix: X"]), "rev [cs] Fix: X")
        with self.subTest("unreadable transcript, no session_title"):
            self.assert_no_rename(message(readable=False))
        with self.subTest("unreadable transcript, so the code underneath is unknown"):
            self.assert_no_rename(message(title="!! [cs] Fix: X", readable=False))
        with self.subTest("no title yet: the start line"):
            out = output_text(message())
            self.assert_bz(out)
            self.assert_rules(out)

    def test_other_codes_get_a_check_and_messages_no_person_typed_keep_the_code(self):
        self.assert_rename(message(title="!! - X"), "", "!! - X")  # the typed case beside the machine ones
        for title in ["%s [cs] Fix: X" % c for c in CODES[2:]] + ["[cs] Triage - C1", "rev [cs]: X", "rev - X", "held - X", "X - C3", "Held back", "!!urgent",
                                                              "??? [cs] Fix: X", "claude-settings Triage"]:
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
            for title in ("!! [cs] Fix: X", "rev [cs] Fix: X", None):
                with self.subTest(name, title=title):
                    self.assert_no_title(message(prompt, title=title))
        with self.subTest("a timed check-in, known by its transcript record"):
            prompt = "Check the CI run now"
            record = user_record(prompt, isMeta=True, promptSource="system")
            self.assert_no_title(message(prompt, title="!! [cs] Fix: X", record=record))
        prompt = "Check the CI run on the pull request now"
        for tool in ("CronCreate", "ScheduleWakeup"):
            sent = {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "t1", "name": tool, "input": {"prompt": prompt}}]}}
            with self.subTest("a check-in whose own record is not on disk yet", tool=tool):
                self.assert_no_title(message(prompt, title="!! [cs] Fix: X", record=sent))
            with self.subTest("a typed message of other words still removes the code", tool=tool):
                self.assert_rename(message("yes, merge that pull request now", title="!! [cs] Fix: X", record=sent), "",
                                   "!! [cs] Fix: X")
        with self.subTest("a fired scheduled task"):
            fired = prompt + "\n" + SYSTEM_REMINDER_TAG + "\nThis task fired at 10:00.</system-reminder>"
            for title in ("!! [cs] Fix: X", "rev [cs] Fix: X"):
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
            for title in ("?? [cs-c] Fix: X", "rev [cs-c] Fix: X", None):
                with self.subTest("cloud: " + name, title=title):
                    self.assert_no_title(message(prompt, title=title, record=record, cloud=True))
        typed = [("plain words", "yes, merge that pull request now"),
                 ("a tag quoted mid-sentence", "why did <github-webhook-activity> and <child-session-event> rename it?"),
                 ("a pasted block", '<pasted_content>\n<event source="github">x</event>\n</pasted_content>\nfix this')]
        for name, prompt in typed:
            with self.subTest("cloud, typed: " + name):
                self.assert_check(message(prompt, title="rev [cs-c] Fix: X", record=sent, cloud=True), "rev [cs-c] Fix: X")
                run = message(prompt, title="?? [cs-c] Fix: X", record=sent, cloud=True)
                self.assertIn("Title code: set this session's title to `", run["out"],
                              "the owner's typed message kept the code: " + run["err"])
                self.assert_asked(output_text(run), "", in_cloud=True, bz_too=True)
                self.assert_form(output_text(run), "?? [cs-c] Fix: X", in_cloud=True)

    def test_a_session_outside_the_desktop_app_gets_no_line(self):
        self.assert_rename(message(title="!! - X"), "", "!! - X")  # the desktop case beside the silent ones
        for entrypoint in ("cli", "sdk-cli", ""):
            for title in ("!! [cs] Fix: X", "[cs] Fix: X", None):
                with self.subTest(entrypoint=entrypoint, title=title):
                    self.assert_no_title(message(title=title, entrypoint=entrypoint))

    def test_a_title_change_starts_no_process_and_writes_no_extra_file(self):
        coded = message(title="!! [cs] Fix: X")
        plain = message(title="[cs] Fix: X")
        self.assert_rename(coded, "", "!! [cs] Fix: X")  # scope: the coded and plain runs took the paths that this case measures
        self.assert_check(plain, "[cs] Fix: X")
        self.assertEqual(coded["children"], plain["children"])
        self.assertEqual(coded["files"], plain["files"])


def wrap_up(tool_input, title=None, readable=True, raw=None, under="rev [cs] Fix: Older Title", **extra):
    """One `title_status.py --wrap-up` run. -> (the run, its additionalContext or "", files changed in the folder)."""
    where = folder()
    records = [custom_title(under)] + ([custom_title(title)] if title else [])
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


class WrapUp(Lines):
    REST = "[cs] Fix: Ship It - C3"

    def test_it_asks_for_a_rename_only_when_the_code_must_change(self):
        x = self.REST
        ask = {"recap": "r", "ask": "Merge it?"}
        stuck = dict(ask, blocked=True)
        done = {"recap": "r"}
        rows = [("blocked ask", stuck, x, "!!"), ("open question", ask, x, "??"),
                ("blocked over a question", stuck, "?? " + x, "!!"), ("question over a block", ask, "!! " + x, "??"),
                ("question over review", ask, "rev " + x, "??"), ("question over busy", ask, "bz " + x, "??"),
                ("blocked over an old-form question", stuck, "?? - Ship It - C3", "!!")]
        for name, tool_input, title, want in rows:
            with self.subTest(name):
                run, text, changed = wrap_up(tool_input, title)
                self.assertEqual(run["code"], 0, run["err"])
                self.assertIn(DESKTOP_TOOL, text, run["out"] + run["err"])
                self.assert_code_only(text, want)
                self.assertIn("old title was `%s`" % title, text)
                self.assert_keeps(text)
                self.assert_form(text, title)
                self.assertEqual((run["children"], changed), ([], []), "a child process or a written file")
        gone = [("!!", "rev [cs] Fix: Older Title", "rev"), ("??", "rev [cs] Fix: Older Title", "rev"),
                ("??", "held - Older Title", "park"), ("!!", "wait - Older Title", "W8")]
        for code, under, want in gone:
            with self.subTest("the ask is gone", code=code, under=under):
                run, text, changed = wrap_up(done, "%s %s" % (code, x), under=under)
                self.assertIn(DESKTOP_TOOL, text, run["out"] + run["err"])
                self.assert_code_only(text, want)
                self.assertIn("old title was `%s %s`" % (code, x), text)
                self.assert_keeps(text)
                self.assert_form(text, "%s %s" % (code, x))
        with self.subTest("the ask is gone from an old-form title"):
            run, text, changed = wrap_up(done, "?? - Ship It - C3")
            self.assertIn("old title was `?? - Ship It - C3`", text, run["out"] + run["err"])
            self.assert_keeps(text)
            self.assert_form(text, "?? - Ship It - C3")
        check = [("already blocked", stuck, "!! " + x), ("already asking", ask, "?? " + x),
                 ("no code", done, x), ("review", done, "rev " + x), ("fin", done, "fin " + x),
                 ("an old title", done, "held - Ship It - C3")]
        for name, tool_input, title in check:
            with self.subTest("the code is right, so the whole title is checked", name=name):
                run, text, changed = wrap_up(tool_input, title)
                self.assertIn("Title check: the old title reads `%s`" % title, text, run["out"] + run["err"])
                self.assertEqual((asked(text), text.count("Ship It")), ([], 1), "the old words are handed as the title to set")
                self.assertIn(DESKTOP_TOOL, text)
                self.assert_keeps(text)
                self.assert_form(text, title)
                self.assertEqual((run["code"], run["children"], changed), (0, [], []), run["err"])
        with self.subTest("the Stop backstop quotes the old `bz` title"):
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "", "CLAUDE_CODE_ENTRYPOINT": "claude-desktop"}):
                text = load_module().busy_line("bz " + x)
            self.assertIn("`bz %s`" % x, text, "scope: the reason quotes the old title")
            self.assert_keeps(text)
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
        self.assertIn("title to `?? [<repo>]", run.stdout, "the wired command printed no rename line: " + run.stderr)


def renamed(title, session="session_abc", call="t"):
    """A transcript record of a cloud session's own rename call."""
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call, "name": CLOUD_TOOL, "input": {"session_id": session, "title": title}}]}}


def cloud_env(where):
    return dict(env_for(where, "remote_desktop"), CLAUDE_CODE_REMOTE="true", CLAUDE_CODE_REMOTE_SESSION_ID="cse_abc")


class Cloud(Lines):
    """A cloud session writes no custom-title record. Its title is the one its own rename call gave."""

    def box(self, tool_input, records):
        where = folder()
        path = transcript(where, records)
        raw = json.dumps({"session_id": SESSION, "tool_name": "WrapUp", "tool_input": tool_input, "transcript_path": path})
        run = cost_probe.run_hook(MODULE, raw, where, env=cloud_env(where), args=("--wrap-up",))
        return output_of(run).get("additionalContext", "")

    def test_the_box_names_the_cloud_tool_and_this_session(self):
        old = "park [cs-c] Fix: X"
        older = "held - X"
        rows = [("never renamed, a question", {"ask": "q"}, [], "title to `?? [<repo>-c]"),
                ("never renamed, no question", {"recap": "r"}, [], "Title check: read this session's old title"),
                ("renamed, a question", {"ask": "q"}, [renamed(old)], "old title was `%s`" % old),
                ("renamed, no question", {"recap": "r"}, [renamed(old)], "old title reads `%s`" % old),
                ("another session's rename is not this title", {"recap": "r"},
                 [renamed("fin [cs-c] Fix: Y", "session_other")], "Title check: read this session's old title")]
        rows.append(("renamed in the old form", {"recap": "r"}, [renamed(older)], "old title reads `%s`" % older))
        for name, tool_input, records, want in rows:
            with self.subTest(name):
                text = self.box(tool_input, records)
                self.assertIn(want, text)
                self.assertIn("%s, session_id `session_abc`" % CLOUD_TOOL, text)
                held = re.search(r"old title (?:was|reads) `([^`]*)`", text)
                self.assert_form(text, held.group(1) if held else None, in_cloud=True)
                if held:
                    self.assert_keeps(text)
                if tool_input.get("ask"):
                    if held:
                        self.assert_code_only(text, "??")
                    else:
                        self.assert_asked(text, "??", in_cloud=True)
                else:
                    self.assertEqual(asked(text), [])

    def test_a_typed_message_ends_a_cloud_code(self):
        where = folder()
        path = transcript(where, [renamed("?? [cs-c] Fix: X"), user_record("yes")])
        payload = {"session_id": SESSION, "prompt": "yes", "transcript_path": path, "cwd": where}
        run = cost_probe.run_hook(LOCAL_TIME, json.dumps(payload), where, env=cloud_env(where))
        out = output_text(run)
        self.assertIn(CLOUD_TOOL, out, run["err"])
        self.assert_asked(out, "", in_cloud=True, bz_too=True)
        self.assert_form(out, "?? [cs-c] Fix: X", in_cloud=True)
        self.assert_bz(out)
        with self.subTest("never renamed: the check asks it to read its title"):
            path = transcript(where, [user_record("yes")])
            run = cost_probe.run_hook(LOCAL_TIME, json.dumps(dict(payload, transcript_path=path)), where, env=cloud_env(where))
            out = output_text(run)
            self.assertIn("Title check: read this session's old title (get_session)", out, run["err"])
            self.assertIn("%s, session_id `session_abc`" % CLOUD_TOOL, out)
            self.assertEqual([t for t in asked(out) if not t.startswith("bz ")], [])
            self.assert_rules(out, in_cloud=True)
            self.assert_bz(out)

    def test_the_stop_form_check_reads_the_last_rename_that_worked(self):
        env = {"CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_REMOTE_SESSION_ID": "cse_abc"}
        bad = "rev [cs-c]: Wake Fixes"  # no kind: out of form
        worked = [renamed(bad, call="a"), result_of("a", "Renamed.")]
        refused = [renamed("rev [cs-c] Fix: Wake Fixes", call="b"), result_of("b", "Title refused.", True)]
        for name, records in (("the last call worked", worked), ("a refused call follows", worked + refused)):
            with self.subTest(name), mock.patch.dict(os.environ, env):
                line = load_module().stop_line(transcript(folder(), records), False)
                self.assertIsNotNone(line, "no form line for the title the session still shows")
                self.assertIn("`%s` is out of form" % bad, line, "the line names another title")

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


class PullRequestOpened(Lines):
    def test_a_desktop_session_is_told_to_show_rev(self):
        for command in ("gh pr create --title t --body b", "gh pr create --draft --title t --body b"):
            with self.subTest(command=command):
                run = created(command)
                text = output_of(run).get("additionalContext", "")
                self.assertEqual((run["code"], set_codes(text)), (0, ["rev"]), "no `rev [` line reached the session: " + run["out"] + run["err"])
                self.assert_asked(text, "rev")
                self.assertIn("Write the words fresh", text, "the pull-request line does not ask for fresh words")
                self.assert_rules(text)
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


def queued(prompt, **more):
    """A message that reached the session while a turn ran (lint/_transcript.py queued_prompt)."""
    return {"type": "attachment", "isSidechain": False,
            "attachment": dict({"type": "queued_command", "commandMode": "prompt", "prompt": prompt}, **more)}


def result_of(call, text, is_error=False):
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call, "content": text, "is_error": is_error}]}}


def asked_box(answer, is_error=False):
    """An AskUserQuestion call and its result."""
    question = {"question": "Which words?", "header": "Words", "options": [{"label": "Wake"}, {"label": "Keep"}]}
    return [{"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "q", "name": "AskUserQuestion", "input": {"questions": [question]}}]}},
        result_of("q", answer, is_error)]


def slash_command(*tags):
    """The record of a slash command the owner typed: its tags in the order the harness wrote them."""
    lines = {"name": "<command-name>/ship</command-name>", "message": "<command-message>ship</command-message>",
             "args": "<command-args>now</command-args>"}
    return user_record("\n".join(lines[t] for t in tags))


def shell_call(command, output, is_error=False):
    """A Bash call and its result."""
    return [{"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": command}}]}},
        result_of("b", output, is_error)]


def own_rename(title, ok=True):
    """A desktop session's own rename call, its result, and the title record a call that worked leaves."""
    records = [{"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "r", "name": DESKTOP_TOOL, "input": {"session_id": "self", "title": title}}]}},
        result_of("r", "Renamed." if ok else "Title refused.", not ok)]
    return records + ([custom_title(title)] if ok else [])


def rename_check_commands():
    """The settings.json PreToolUse commands of title_status.py that both rename tools run."""
    with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as f:
        groups = json.load(f)["hooks"]["PreToolUse"]
    return [h["command"] for g in groups
            if all(re.fullmatch(g.get("matcher") or "(?!)", t) for t in (DESKTOP_TOOL, CLOUD_TOOL))
            for h in g["hooks"] if "title_status.py" in h.get("command", "")]


class RenameCheck(unittest.TestCase):
    """The refusal of a wrong title, on the two rename tools."""

    def flag(self):
        commands = rename_check_commands()
        self.assertEqual(len(commands), 1, "settings.json has no single PreToolUse hook of title_status.py on both rename tools")
        found = re.search(r'exec "\$c" "\$g" (--[\w-]+)', commands[0])
        self.assertIsNotNone(found, "the hook command names no mode")
        return found.group(1)

    def rename(self, title, in_cloud=False, raw=None, records=None, target=None, tool=None):
        """-> (the refusal reason or None, the run, the files changed). `target` and `tool`: the session the call names
        and the rename tool, by default this session's own. This desktop session's own id is `local_me`."""
        flag = self.flag()
        where = folder()
        own_tool, session = (CLOUD_TOOL, "session_abc") if in_cloud else (DESKTOP_TOOL, "self")
        tool, session = tool or own_tool, target or session
        if raw is None:
            body = {"session_id": SESSION, "hook_event_name": "PreToolUse", "tool_name": tool,
                    "tool_input": {"session_id": session, "title": title}, "cwd": where}
            body["transcript_path"] = transcript(where, records or [user_record("go")])
            raw = json.dumps(body)
        before = cost_probe.snapshot(where)
        env = cloud_env(where) if in_cloud else dict(env_for(where), CLAUDE_CODE_HOST_SESSION_ID="local_me")
        run = cost_probe.run_hook(MODULE, raw, where, env=env, args=(flag,))
        changed = [f for f in cost_probe.written(before, cost_probe.snapshot(where)) if f != "events.log"]
        out = output_of(run)
        if out.get("permissionDecision") == "deny":
            return out.get("permissionDecisionReason", ""), run, changed
        if run["code"] == 2:
            return run["err"], run, changed
        self.assertEqual((run["code"], run["out"]), (0, ""), "an allowed rename is not silent: " + run["err"])
        return None, run, changed

    def test_a_right_title_passes_in_silence(self):
        full = "bz [cs] Plumb: Wake Fixes And Grant"
        self.assertEqual(len(full), 35, "scope: the full-size title")
        ended = "bz [cs] Plumb: Wake Grants Now - C1"
        self.assertEqual(len(ended), 35, "scope: the full-size title with its ending")
        local = [full, ended, "mq [dg] Feat: Grants And Fences", "[cs] Fix: Card Layout 2", "[cs] Fix: Lanes Wake",
                 "[cs] Fix: PR Review Wake", "[cs] Fix: C# 8 Build", "[cs] UX: Gift Card 3D View", "[cs] UX: PR2 Layout"]
        local += ["[cs] %s: Wake Fixes" % k for k in KINDS]
        local += ["%s [cs] Fix: Wake" % c for c in CODES]
        local += ["bz [cs] Coordinator", "[cs] Triage - C1", "!! [ma2] Consultant"]
        rows = [(t, False) for t in local] + [("mq [cs-c] Plumb: Title Shape", True), ("[cs-c] Triage - C1", True)]
        for title, in_cloud in rows:
            with self.subTest(title=title, cloud=in_cloud):
                reason, run, changed = self.rename(title, in_cloud)
                self.assertIsNone(reason, "a right title was refused")
                self.assertEqual((run["children"], changed), ([], []), "a child process or a written file")

    def test_a_wrong_title_is_refused_and_the_rule_stated(self):
        over = "bz [cs] Plumb: Wake Fixes And Grants"
        self.assertEqual(len(over), 36, "scope: one over the cap")
        ended = "bz [cs] Plumb: Wake Grants Ones - C1"
        self.assertEqual(len(ended), 36, "scope: one over the cap with its ending")
        rows = [("over the cap", over, False, "35"),
                ("over the cap with its ending", ended, False, "35"),
                ("an old code", "held [cs] Fix: Wake", False, "park"),
                ("an old wait code", "wait [cs] Fix: Wake", False, "W8"),
                ("an unknown code", "xx [cs] Fix: Wake", False, "bz"),
                ("the old form", "rev - Wake Fixes", False, "["),
                ("no repo", "Fix: Wake Fixes", False, "["),
                ("no brackets", "rev cs Fix: Wake", False, "["),
                ("the cloud bracket on a computer", "rev [cs-c] Fix: Wake", False, "["),
                ("no cloud bracket in the cloud", "rev [cs] Fix: Wake", True, "-c"),
                ("no kind", "bz [cs]: Wake Fixes", False, "Plumb"),
                ("no kind and no words", "bz [cs]", False, "Plumb"),
                ("a kind outside the six", "[cs] Chore: Wake", False, "Plumb"),
                ("a role title with words", "[cs] Triage: Wake Fixes", False, "Coordinator"),
                ("a role title with words and no colon", "[cs] Consultant Wake", False, "Coordinator"),
                ("the old coordinator word with words", "[cs] coo: Wake Fixes", False, "Coordinator"),
                ("the old coordinator word alone", "[cs] coo", False, "Coordinator"),
                ("a hash number", "[cs] Fix: Fix #12 Wake", False, "number"),
                ("a PR number", "[cs] Fix: Fix PR 12", False, "number"),
                ("a card number", "[cs] Fix: Fix card 12", False, "number"),
                ("a Lane lead", "[cs] Fix: Lane title-format", False, "Lane")]
        for name, title, in_cloud, says in rows:
            with self.subTest(name):
                reason, run, changed = self.rename(title, in_cloud)
                self.assertIsNotNone(reason, "the title passed: %r" % title)
                self.assertIn(says, reason, "the refusal does not state the rule")
                self.assertEqual((run["children"], changed), ([], []), "a child process or a written file")

    LAST = "mq [cs] Plumb: Title Shape"

    def assert_locked(self, name, records, title="mq [cs] Plumb: Wake Fixes", in_cloud=False, **call):
        with self.subTest(name):
            reason = self.rename(title, in_cloud, records=records, **call)[0]
            self.assertIsNotNone(reason, "new words or a new kind passed with nothing to allow them")
            self.assertRegex(reason, r"(?i)\bmessage\b", "the refusal does not say when the words may change")

    def assert_free(self, name, records, title="mq [cs] Plumb: Wake Fixes", in_cloud=False, **call):
        with self.subTest(name):
            self.assertIsNone(self.rename(title, in_cloud, records=records, **call)[0], "an allowed rename was refused")

    def test_new_words_wait_for_the_owners_message_or_a_pull_request(self):
        last = own_rename(self.LAST)
        self.assert_locked("new words", last)
        self.assert_locked("fin is no exception", last, "fin [cs] Plumb: Wake Fixes")
        self.assert_locked("a new kind", last, "mq [cs] Fix: Title Shape")
        self.assert_locked("a message typed before the last rename", [user_record("go")] + last)
        self.assert_locked("a task notification", last + [user_record(
            TASK_NOTIFICATION_TAG + "\n<status>completed</status>\n</task-notification>",
            origin={"kind": "task-notification"})])
        self.assert_locked("a peer message", last + [user_record(
            '<%s from="a">done</%s>' % (PEER_FRAME_NAME, PEER_FRAME_NAME), origin={"kind": "peer"})])
        self.assert_locked("a check-in", last + [user_record("Check the CI run now", isMeta=True, promptSource="system")])
        self.assert_locked("a failed create", last + shell_call("gh pr create --title t --body b",
                                                                "Exit code 1\nalready exists:\n" + URL, is_error=True))
        self.assert_locked("a read of a pull request", last + shell_call("gh pr view 7", URL + "\n"))
        self.assert_locked("an enqueue merges nothing", last + shell_call("~/.claude/bin/merge 7 --confirm",
                                                                          MERGE_ENQUEUED_LINE + "\n"))
        self.assert_locked("a queued task notification", last + [queued(
            TASK_NOTIFICATION_TAG + "\n<status>completed</status>\n</task-notification>")])
        self.assert_locked("a queued peer message", last + [queued("go on", origin={"kind": "peer"})])
        self.assert_locked("a refused rename set no title",
                           last + own_rename("mq [cs] Plumb: Wake Fixes", ok=False))
        cloud = [renamed("mq [cs-c] Plumb: Title Shape")]
        self.assert_locked("cloud: new words", cloud, "mq [cs-c] Plumb: Wake Fixes", True)
        self.assert_locked("cloud: a GitHub event is not the owner",
                           cloud + [user_record("<github-webhook-activity>CI failed</github-webhook-activity>")],
                           "mq [cs-c] Plumb: Wake Fixes", True)
        self.assert_locked("cloud: fin is no exception", cloud, "fin [cs-c] Plumb: Wake Fixes", True)
        self.assert_locked("this session by its own id", last, target="local_me")
        self.assert_locked("cloud: this session by its own id", cloud, "mq [cs-c] Plumb: Wake Fixes", True,
                           target="session_abc")
        self.assert_locked("auto-merge switched off merges nothing",
                           last + shell_call("gh pr merge 7 --disable-auto", ""))
        post = "gh api repos/o/r/pulls -f title=t -f head=h -f base=main --jq .number"
        self.assert_locked("a failed create by gh api", last + shell_call(post, "Exit code 1\n422", is_error=True))
        self.assert_locked("a list of pull request numbers", last + shell_call(
            "gh api repos/o/r/pulls --jq '.[0].number'", "7\n"))
        stopped = user_record([{"type": "text", "text": "[Request interrupted by user for tool use]"}])
        self.assert_locked("an interrupt note is no message", last + [stopped])
        self.assert_locked("a refused question box", last + asked_box("The user doesn't want to proceed.", True))
        self.assert_locked("a local command's output alone", last + [user_record(
            "<local-command-stdout>done</local-command-stdout>")])

    def test_a_code_or_ending_change_and_each_allowing_event_pass(self):
        last = own_rename(self.LAST)
        self.assert_free("a new code", last, "fin [cs] Plumb: Title Shape")
        self.assert_free("no code", last, "[cs] Plumb: Title Shape")
        self.assert_free("a new ending", last, "mq [cs] Plumb: Title Shape - C1")
        self.assert_free("a typed message", last + [user_record("now fix the wake", origin={"kind": "human"},
                                                                promptSource="typed")])
        self.assert_free("a role taken", last, "mq [cs] Triage")
        self.assert_free("a role left", own_rename("mq [cs] Triage - C1"), "mq [cs] Fix: Wake Fixes")
        self.assert_free("a message typed while a turn ran", last + [queued("now fix the wake", origin={"kind": "human"})])
        self.assert_free("a queued message with no origin", last + [queued("now fix the wake")])
        self.assert_free("a pull request opened", last + shell_call("gh pr create --draft --title t --body b", URL + "\n"))
        create = {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "m", "name": "mcp__github__create_pull_request",
             "input": {"owner": "o", "repo": "r", "title": "t", "head": "h", "base": "main"}}]}}
        self.assert_free("a pull request opened by the GitHub tool",
                         last + [create, result_of("m", json.dumps({"number": 7, "html_url": URL}))])
        self.assert_free("a pull request merged", last + shell_call(
            "~/.claude/bin/merge 7 --confirm", MERGED_AS_LINE.format(n=7, commit="abc1234def") + "\n"))
        self.assert_free("a slash command, message tag first", last + [slash_command("message", "name")])
        self.assert_free("a slash command, name tag first", last + [slash_command("name", "message", "args")])
        self.assert_free("an answer in a question box", last + asked_box(
            'Your questions have been answered: "Which words?"="Wake".'))
        self.assert_free("a pull request opened by gh api that prints its number", last + shell_call(
            "gh api repos/o/r/pulls -f title=t -f head=h -f base=main --jq .number", "7\n"))
        self.assert_free("cloud: fin sets only the code", [renamed("mq [cs-c] Plumb: Title Shape")],
                         "fin [cs-c] Plumb: Title Shape", True)
        self.assert_free("fin with new words after a merge", last + shell_call(
            "~/.claude/bin/merge 7 --confirm", MERGED_AS_LINE.format(n=7, commit="abc1234def") + "\n"),
            "fin [cs] Plumb: Wake Fixes")
        self.assert_free("another session is renamed", last, target="local_other")
        self.assert_free("a cloud session renamed from a computer", last, "mq [cs-c] Plumb: Wake Fixes",
                         target="session_other", tool=CLOUD_TOOL)
        self.assert_free("cloud: another session is renamed", [renamed("mq [cs-c] Plumb: Title Shape")],
                         "mq [cs-c] Plumb: Wake Fixes", True, target="session_other")
        self.assert_free("a first title", [user_record("go")])
        self.assert_free("another session's rename", [renamed("mq [cs-c] Plumb: Title Shape", "session_other")],
                         "mq [cs-c] Plumb: Wake Fixes", True)
        for old in ("mq [cs]: Title Shape", "mq [cs] coo: Title Shape", "rev - Title Shape"):
            self.assert_free("the previous title has an older form: " + old, own_rename(old))
        filler = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "x" * 65536}]}}
        import override  # SEED_READ_MAX: the size of the transcript tail the hooks read
        self.assert_free("the tail no longer shows the last rename",
                         last + [filler] * (override.SEED_READ_MAX // 65536 + 2))

    def test_bad_input_is_silent(self):
        self.assertIsNotNone(self.rename("rev - X")[0], "scope: the check refuses a wrong title")
        rows = ["", "not json", "[]", "{}", json.dumps({"tool_input": 7}), json.dumps({"tool_input": {}}),
                json.dumps({"tool_input": {"title": 7}})]
        for raw in rows:
            with self.subTest(raw=raw):
                reason, run, changed = self.rename("", raw=raw)
                self.assertEqual((reason, run["code"], run["out"], changed), (None, 0, "", []), run["err"])


if __name__ == "__main__":
    unittest.main()
