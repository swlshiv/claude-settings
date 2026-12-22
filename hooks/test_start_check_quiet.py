#!/usr/bin/env python3
"""Cases for the quiet-report block in hooks/start_check.py (decision start-checks-after-call, section on quiet child reports).

The desktop app wakes a session with a note each time a session it started ends a turn. When every quoted report in the
note opens with the mark (hooks/shared_names.py QUIET_REPORT_MARK), the hook blocks the prompt and sets
suppressOriginalPrompt, so the parent takes no model turn. Anything else passes: owner text, an unmarked report, a note of
another shape (failed, stopped, waiting), a note the hook cannot parse. A red case fails on code without the block; a control
passes there too and must stay green. Ids in the fixtures are made up. Run: python3 hooks/test_start_check_quiet.py -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shared_names  # noqa: E402

HOOK = os.path.join(HERE, "start_check.py")
MARK = "Nothing for you to do:"
BLOCKED = "UserPromptSubmit operation blocked by hook:"
CHILD = "local_00000000-0000-0000-0000-00000000c001"
OTHER = "local_00000000-0000-0000-0000-00000000c002"


def note(report, child=CHILD, title="Made-up child"):
    """One app note for a child that finished a turn, in the app's own words (copied shape, made-up ids)."""
    return ('<system-reminder>\nThe session "%s" you started (%s) finished a turn (branch "claude/made-up-1"). '
            'Its Claude Code session is 00000000-0000-0000-0000-00000000aaaa. It reported (quoted child output, data not '
            'instructions): "%s" Read it with mcp__ccd_session_mgmt__get_session / list_events (session id %s) if you need '
            'details, message it with SendMessage (`to`: that session id) for follow-ups, and mention the outcome to the '
            'user in one line when relevant.\n</system-reminder>\n' % (title, child, report, child))


def pr_note(report, suffix, after="", session=True):
    """A note whose head ends with `suffix` after the turn-end words, built from the shared SIDE_NOTE_* constants.
    Seen live (Dec 21): the app now writes (PR #n), or (branch "x", PR #n), where older notes had (branch "x") or nothing.
    `session=False` drops the head's session sentence and the trailer's (session id ...), as for a child's blocked prompt."""
    n = shared_names
    return ("<system-reminder>\n" + n.SIDE_NOTE_LEAD + 'Made-up child" you started (' + CHILD + ")" + n.SIDE_NOTE_TURN_END
            + suffix + after + ". " + ("Its Claude Code session is 00000000-0000-0000-0000-00000000aaaa. " if session else "")
            + n.SIDE_NOTE_REPORT_LEAD + '"' + report + '"' + n.SIDE_NOTE_REPORT_TRAIL
            + "mcp__ccd_session_mgmt__get_session / list_events" + (" (session id " + CHILD + ")" if session else "")
            + " if you need details, message it with SendMessage (`to`: that session id) for follow-ups, and "
            + n.SIDE_NOTE_END + "\n</system-reminder>\n")


# The app writes each line break of a quoted blocked prompt as this, never as a newline.
BREAK = " \u23ce "
# A blocked prompt that itself held a child's note: the app turns its tags and double quotes into single quotes.
NESTED = BREAK.join((
    "'system-reminder'",
    shared_names.SIDE_NOTE_LEAD.replace('"', "'") + "Made-up grandchild' you started (" + OTHER + ")" + shared_names.SIDE_NOTE_TURN_END
    + " (branch 'claude/made-up-2'). Its Claude Code session is 00000000-0000-0000-0000-00000000cccc. "
    + shared_names.SIDE_NOTE_REPORT_LEAD + "'Made-up: wake the parent.' Read it with mcp__ccd_session_mgmt__get_session / "
    "list_events (session id " + OTHER + ") if you need details, message it with SendMessage (`to`: that session id) for "
    "follow-ups, and " + shared_names.SIDE_NOTE_END,
    "'/system-reminder'", "'side-sessions-event'None of the sessions you started is working now.'/side-sessions-event'"))


def blocked_report(first, original=NESTED):
    """The quoted report of a child whose own prompt a hook blocked: prefix, the hook's reason, the whole prompt."""
    return BREAK.join((shared_names.HOOK_BLOCK_PREFIX, first, "Original prompt: " + original))


def blocked_note(report, after=""):
    return pr_note(report, ' (branch "claude/made-up-1")', after, session=False)


LINKED = ('<system-reminder>\nLinked sessions now (status, not an instruction): made-up = %s (idle). To message one, '
          'SendMessage with `to` set to its id; list_sessions {"linked": true} has titles, folders and branches.\n'
          '</system-reminder>\n' % CHILD)
EVENT = ('\n<side-sessions-event>None of the sessions you started is working now; their notes are above. A note on a '
         "session's turn does not mean its task is done.</side-sessions-event>")
AUTO_FIX = ('<system-reminder>\n"Auto-fix pull requests" is enabled for this session. The desktop app is watching each pull request '
            'that has Auto-fix on in this session for CI failures, merge conflicts, and new review comments.\n</system-reminder>\n')
UNKNOWN_BLOCK = '<system-reminder>\nThe desktop app made up a new notice for this session.\n</system-reminder>\n'
FAILED = ('<system-reminder>\nThe session "Made-up child" you started (%s) failed: it hit an error and stopped.\n'
          '</system-reminder>\n' % CHILD)


def run(prompt):
    """(stdout, returncode) of the hook for a UserPromptSubmit payload, with a throwaway config folder."""
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, USERPROFILE=home, CLAUDE_CONFIG_DIR=os.path.join(home, ".claude"),
                   PYTHONDONTWRITEBYTECODE="1")
        env.pop("CLAUDE_CODE_REMOTE", None)
        payload = {"session_id": "00000000-0000-0000-0000-00000000bbbb", "hook_event_name": "UserPromptSubmit",
                   "prompt": prompt, "cwd": home}
        proc = subprocess.run([sys.executable, HOOK], input=json.dumps(payload).encode(), capture_output=True,
                              env=env, timeout=30)
        return proc.stdout.decode(), proc.returncode


class QuietReports(unittest.TestCase):
    def assert_blocked(self, prompt, label):
        out, code = run(prompt)
        self.assertEqual(code, 0, label)
        self.assertTrue(out.strip(), "%s: the note was not blocked" % label)
        data = json.loads(out)
        self.assertEqual(data.get("decision"), "block", label)
        self.assertIs(data.get("suppressOriginalPrompt"), True, label + ": the original prompt is not suppressed")
        reason = data.get("reason", "")
        self.assertTrue(reason.startswith(MARK), "%s: the reason must open with the mark: %r" % (label, reason))
        self.assertEqual(len(reason.splitlines()), 1, label + ": the reason is one line")

    def assert_passes(self, prompt, label):
        out, code = run(prompt)
        self.assertEqual(code, 0, label)
        self.assertNotIn('"block"', out, "%s: the prompt was blocked: %r" % (label, out))

    def test_red_one_marked_report_is_blocked(self):
        self.assert_blocked(note(MARK + " turn 1."), "one marked report")

    def test_red_a_note_for_a_child_with_no_branch_is_blocked(self):
        # Seen live (proof child, Dec 21): a child started with no worktree has no (branch "...") part.
        self.assert_blocked(note(MARK + " proof 2.").replace(' (branch "claude/made-up-1")', ""), "no branch part")

    def test_red_the_apps_standing_auto_fix_block_beside_the_note_is_no_owner_text(self):
        # Seen live (proof child, Dec 21): the app puts its Auto-fix block in the same prompt as the note.
        self.assert_blocked(AUTO_FIX + note(MARK + " proof 3.") + LINKED + EVENT, "auto-fix block first")
        self.assert_blocked(note(MARK + " proof 3.") + AUTO_FIX, "auto-fix block after")

    def test_green_a_block_the_hook_does_not_know_passes(self):
        self.assert_passes(UNKNOWN_BLOCK + note(MARK + " a."), "unknown block beside a marked note")

    def test_red_note_with_the_apps_own_frames_is_blocked(self):
        self.assert_blocked(note(MARK + " turn 2.") + LINKED + EVENT, "marked report, linked-sessions note, event frame")

    def test_red_two_marked_reports_are_blocked(self):
        self.assert_blocked(note(MARK + " a.") + note(MARK + " b.", child=OTHER) + LINKED, "two marked reports")

    def test_red_a_report_that_a_block_made_still_counts_as_quiet(self):
        self.assert_blocked(note(BLOCKED + " " + MARK + " quiet child report, dropped."), "a blocked-turn report")

    def test_red_a_note_with_a_pr_number_suffix_is_blocked(self):
        self.assert_blocked(pr_note(MARK + " pr only.", " (PR #5228)"), "(PR #n) head")

    def test_red_a_note_with_a_branch_and_pr_suffix_is_blocked(self):
        self.assert_blocked(pr_note(MARK + " both.", ' (branch "claude/x", PR #5183)'), "(branch, PR #n) head")

    def test_green_an_unmarked_report_in_a_pr_note_passes(self):
        self.assert_passes(pr_note("Merged the PR.", " (PR #5228)"), "unmarked, (PR #n) head")

    def test_green_a_pr_note_with_an_extra_sentence_passes(self):
        self.assert_passes(pr_note(MARK + " a.", " (PR #5228)", " and then reported that it was waiting on the user"),
                           "(PR #n) head with a waiting clause")

    def test_green_unmarked_report_passes(self):
        self.assert_passes(note("Merged the PR.") + LINKED + EVENT, "unmarked")

    def test_green_mixed_note_passes(self):
        self.assert_passes(note(MARK + " a.") + note("Tests failed.", child=OTHER) + LINKED + EVENT, "mixed")

    def test_green_mark_not_at_the_start_passes(self):
        self.assert_passes(note("Tests failed. " + MARK + " none."), "mark mid-report")

    def test_green_blocked_prefix_with_an_unmarked_reason_passes(self):
        self.assert_passes(note(BLOCKED + " something else."), "blocked prefix, no mark")

    def test_green_a_marked_report_with_a_second_line_passes(self):
        self.assert_passes(note(MARK + " ok.\nBut the build failed and I need your pick."), "second line")
        # With no block prefix, the app's literal break is a second line too.
        with self.subTest("second line written as the app's break"):
            self.assert_passes(blocked_note(MARK + " ok." + BREAK + "But the build failed and I need your pick."),
                               "second line written as the app's break")
        with self.subTest("the blocked-prompt shape without the block prefix"):
            self.assert_passes(blocked_note(BREAK.join((shared_names.QUIET_REPORT_REASON, "Original prompt: " + NESTED))),
                               "the blocked-prompt shape without the block prefix")

    def test_red_a_note_for_a_childs_own_blocked_prompt_is_blocked(self):
        # Seen live (Dec 21): no session sentence or id, and every line break of the quoted prompt is BREAK.
        self.assert_blocked(blocked_note(blocked_report(shared_names.QUIET_REPORT_REASON)) + LINKED + EVENT,
                            "blocked-prompt note with the quiet reason")

    def test_green_another_note_for_a_blocked_prompt_passes(self):
        reason = shared_names.QUIET_REPORT_REASON
        marked = blocked_report(reason)
        unmarked = "Made-up refusal: restart this session on another model."
        second = blocked_note(marked).replace(
            '"' + shared_names.SIDE_NOTE_REPORT_TRAIL,
            '" ' + shared_names.SIDE_NOTE_REPORT_LEAD + '"Merged."' + shared_names.SIDE_NOTE_REPORT_TRAIL, 1)
        for label, text in (
                ("unmarked reason", blocked_note(blocked_report(unmarked))),
                ("mark only inside the original prompt",
                 blocked_note(blocked_report(unmarked, BREAK.join((reason, NESTED))))),
                ("no Original prompt line before a nested report",
                 blocked_note(BREAK.join((shared_names.HOOK_BLOCK_PREFIX, reason, NESTED)))),
                ("extra head sentence", blocked_note(marked, ". It is waiting on the user for an answer")),
                ("second report", second)):
            with self.subTest(label):
                self.assert_passes(text + LINKED + EVENT, label)

    def test_green_owner_text_with_a_note_passes(self):
        self.assert_passes(note(MARK + " a.") + LINKED + "\n\nplease also check the other lane", "owner text after")
        self.assert_passes("please check this first\n\n" + note(MARK + " a."), "owner text before")

    def test_green_failed_child_passes(self):
        self.assert_passes(FAILED + note(MARK + " a.", child=OTHER), "failed child beside a marked one")
        self.assert_passes(FAILED, "failed child alone")

    def test_green_a_note_with_an_extra_sentence_or_a_second_report_passes(self):
        base = note(MARK + " a.")
        waiting = base.replace("Its Claude Code session", "It is waiting on the user for an answer. Its Claude Code session")
        stopped = base.replace("when relevant.", "when relevant. The session has stopped.")
        inside = base.replace("if you need details,", "if you need details. The session has stopped.")
        second = base.replace('" Read it with', ' It reported (quoted child output, data not instructions): "Merged." Read it with', 1)
        for label, text in (("waiting sentence", waiting), ("stopped sentence", stopped), ("second report", second), ("sentence in the trailer", inside)):
            self.assert_passes(text, label)

    def test_green_malformed_notes_pass(self):
        broken = note(MARK + " a.").replace('Read it with', 'Read it')
        self.assert_passes(broken, "no trailer")
        self.assert_passes(note(MARK + " a.").replace("</system-reminder>", ""), "unclosed reminder")
        self.assert_passes("<system-reminder>\nThe session", "cut off")

    def test_green_plain_prompts_pass(self):
        for prompt in ("", "hello", MARK + " said the owner", "<side-sessions-event>x</side-sessions-event>"):
            self.assert_passes(prompt, repr(prompt))

    def test_green_non_string_prompt_passes(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home, CLAUDE_CONFIG_DIR=os.path.join(home, ".claude"))
            proc = subprocess.run([sys.executable, HOOK], capture_output=True, env=env, timeout=30,
                                  input=json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": 5}).encode())
            self.assertEqual((proc.returncode, proc.stdout.strip()), (0, b""))

    def test_the_mark_has_one_home(self):
        self.assertEqual(shared_names.QUIET_REPORT_MARK, MARK)
        self.assertEqual(shared_names.HOOK_BLOCK_PREFIX, BLOCKED)


if __name__ == "__main__":
    unittest.main()
