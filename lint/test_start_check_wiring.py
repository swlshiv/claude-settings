#!/usr/bin/env python3
"""The wiring of hooks/start_check.py in settings.json: one command runs it on SessionStart, with a matcher that fires on a
startup and on no other source; one command runs it on UserPromptSubmit, which has no matcher. Each is shaped like the
SessionStart commands beside it.
Run: python3 lint/test_start_check_wiring.py. Reads settings.json at the repository root.
"""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import limits  # noqa: E402  the one reader of the app's command-hook limit (hooks/limits.py)
SETTINGS = os.environ.get("SETTINGS_UNDER_TEST") or os.path.join(HERE, "..", "settings.json")
HOOK_NAME = "start_check.py"
SOURCES = ("startup", "resume", "compact", "clear", "fork")
EVENTS = ("SessionStart", "UserPromptSubmit")


def load_settings():
    with open(SETTINGS, encoding="utf-8") as handle:
        return json.load(handle)


def command_hooks(settings):
    """(event, matcher, hook) for every command hook in settings.json, in every event."""
    found = []
    for event, groups in settings.get("hooks", {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                found.append((event, group.get("matcher"), hook))
    return found


def start_check_hooks(settings):
    return [(event, matcher, hook) for event, matcher, hook in command_hooks(settings)
            if HOOK_NAME in hook.get("command", "")]


class StartCheckWiring(unittest.TestCase):
    def setUp(self):
        self.settings = load_settings()
        self.found = start_check_hooks(self.settings)
        self.events = [event for event, _, _ in self.found]

    def entry(self, event):
        """(matcher, hook) of the one command that runs the hook on `event`. A missing or doubled entry fails here."""
        matches = [(matcher, hook) for ev, matcher, hook in self.found if ev == event]
        self.assertEqual(len(matches), 1,
                         "want one command that runs %s on %s, found %d" % (HOOK_NAME, event, len(matches)))
        return matches[0]

    def test_one_command_runs_the_hook_on_session_start_and_one_on_user_prompt_submit(self):
        self.assertTrue(self.settings.get("hooks", {}).get("SessionStart"),
                        "scope: settings.json has no SessionStart entries")
        self.assertEqual(sorted(self.events), sorted(EVENTS),
                         "want exactly one command on each of %r that runs %s; found it on %r"
                         % (EVENTS, HOOK_NAME, self.events))

    def test_session_start_matcher_is_startup_and_fires_on_no_other_source(self):
        matcher, _ = self.entry("SessionStart")
        self.assertEqual(matcher, "startup",
                         "the SessionStart %s command's matcher is %r, want startup" % (HOOK_NAME, matcher))
        for source in SOURCES:
            with self.subTest(source=source):
                fires = re.fullmatch(matcher, source) is not None
                self.assertEqual(fires, source == "startup",
                                 "the %s matcher fires on %s: %s" % (HOOK_NAME, source, fires))

    def test_user_prompt_submit_command_has_no_matcher(self):
        matcher, _ = self.entry("UserPromptSubmit")
        self.assertIsNone(matcher, "the UserPromptSubmit %s command has matcher %r, want none: it runs on every prompt"
                          % (HOOK_NAME, matcher))

    def test_each_command_is_shaped_like_its_neighbours(self):
        for event in EVENTS:
            with self.subTest(event=event):
                _, hook = self.entry(event)
                command = hook.get("command", "")
                self.assertIn("hooks/%s" % HOOK_NAME, command,
                              "%s: the command does not run hooks/%s" % (event, HOOK_NAME))
                self.assertIn('[ -f "$g" ] || exit 0', command,
                              "%s: the command does not exit 0 when the script is missing" % event)
                self.assertIn("for p in python3 python", command,
                              "%s: the command does not look for python3, then python" % event)
                self.assertTrue(command.rstrip().endswith("exit 0"), "%s: the command does not end with exit 0" % event)
                self.assertNotIn("exit 2", command, "%s: the command can exit 2, which blocks the session" % event)

    def test_timeouts_follow_the_app_limit_ruling(self):
        """Decision hang-stop, owner ruling 10:36 CST Dec 14, 2026: an entry sets no timeout, so the app's command-hook
        limit applies. UserPromptSubmit is the one event the app cuts sooner, so its entry sets the row's value."""
        _, session_start = self.entry("SessionStart")
        self.assertNotIn("timeout", session_start,
                         "the SessionStart %s command sets timeout %r, want none: the app's command-hook limit applies"
                         % (HOOK_NAME, session_start.get("timeout")))
        _, prompt = self.entry("UserPromptSubmit")
        want = limits.limit("command-hook-timeout")
        self.assertEqual(prompt.get("timeout"), want,
                         "the UserPromptSubmit %s command's timeout is %r, want the command-hook-timeout row, %r"
                         % (HOOK_NAME, prompt.get("timeout"), want))


if __name__ == "__main__":
    unittest.main(verbosity=2)
