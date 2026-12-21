#!/usr/bin/env python3
"""Stop report guard: the quiet-report mark (rule output-quiet-report-mark).

A started session opens its one-line report with the mark (hooks/shared_names.py QUIET_REPORT_MARK) when its parent has
nothing to do, and the parent's hook then drops the wake. The Stop guard refuses the mark on a reply that is not that:
a turn that landed something, a reply that reports something broken, a reply that asks a question or holds an Input Needed
item, and a reply of more than one line (a line after the mark would be dropped with it). A clean one-line marked reply
passes, on a relay turn and on any other. A red case fails on a guard without the check; a control passes there too.
The fixture and the Stop runner come from lint/test_report_guard.py and the turn shapes from lint/test_report_guard_relay.py.

    python3 lint/test_report_guard_quiet_mark.py -v
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_report_guard as trg  # noqa: E402
import test_report_guard_relay as rl  # noqa: E402  relay_turn, owner and the frames (one home)
import shared_names  # noqa: E402
import report_guard as RG  # noqa: E402  the check itself, called beside the Stop path in test_red_the_check_reads_landed_and_length

MARK = shared_names.QUIET_REPORT_MARK
CLEAN = MARK + " still checking the second file."
RUN_FOLDER = trg.RUN_FOLDER
NAME_RE = r"(?i)quiet[- ]report"


def setUpModule():
    trg.setUpModule()


def tearDownModule():
    trg.tearDownModule()


class QuietMarkTests(unittest.TestCase):
    def verdict(self, records):
        path = trg.write_transcript(records, tempfile.mkdtemp(dir=RUN_FOLDER))
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}
        run = trg.run_guard(trg.REPORT_GUARD, hook)
        self.assertEqual(run.returncode, 0, "the guard crashed: %s" % run.stderr[-300:])
        if not run.stdout.strip():
            return None, ""
        out = json.loads(run.stdout)
        return out.get("decision"), out.get("reason", "")

    def assert_refused(self, records, label):
        decision, reason = self.verdict(records)
        self.assertEqual(decision, "block", "%s: the marked reply passed" % label)
        self.assertRegex(reason, NAME_RE, "%s: the refusal does not name the quiet-report check: %r" % (label, reason))

    def assert_passes(self, records, label):
        decision, reason = self.verdict(records)
        self.assertNotEqual(decision, "block", "%s: the guard blocked it: %r" % (label, reason))

    def test_red_marked_reply_on_a_landing_turn_is_refused(self):
        records = rl.relay_turn(trg.peer_msg("status?"), CLEAN, calls=("git commit -m x",))
        self.assert_refused(records, "landing turn")

    def test_red_marked_reply_that_reports_trouble_is_refused(self):
        self.assert_refused(rl.relay_turn(trg.peer_msg("status?"), MARK + " the second file failed."), "broken word")

    def test_red_marked_reply_that_asks_is_refused(self):
        self.assert_refused(rl.relay_turn(trg.peer_msg("status?"), MARK + " should the cap stay at 2x?"), "question")

    def test_red_marked_reply_with_an_input_needed_item_is_refused(self):
        reply = MARK + " one thing.\n\nInput Needed\n- Pick the cap: 2x or 3x."
        self.assert_refused(rl.relay_turn(trg.peer_msg("status?"), reply), "input needed")

    def test_red_marked_reply_of_two_lines_is_refused_on_any_turn(self):
        records = [rl.owner("start"), trg.assistant_text(CLEAN + "\nThe tests are red now.")]
        self.assert_refused(records, "owner turn, two lines")

    def test_red_a_peer_fed_lane_that_landed_is_refused(self):
        records = [trg.peer_msg("status?"), trg.tool_use_msg("Bash", {"command": "git commit -m x"}),
                   trg.tool_result_msg("tu_0"), trg.assistant_text(CLEAN)]
        self.assertFalse(any(rec["type"] == "user" and "tool_result" not in json.dumps(rec)
                                 and rec.get("origin", {}).get("kind") != "peer" for rec in records),
                         "scope: the transcript holds no owner message")
        self.assert_refused(records, "peer-fed lane, landing turn")

    def test_red_a_peer_reply_after_the_commit_does_not_hide_the_landing(self):
        records = [trg.peer_msg("status?"), trg.tool_use_msg("Bash", {"command": "git commit -m x"}),
                   trg.tool_result_msg("tu_0"), trg.peer_msg("answer"), trg.assistant_text(CLEAN)]
        self.assert_refused(records, "commit, then a plain peer reply, then the mark")

    def test_green_an_earlier_turns_commit_does_not_refuse_a_later_clean_mark(self):
        records = [trg.peer_msg("go"), trg.tool_use_msg("Bash", {"command": "git commit -m x"}), trg.tool_result_msg("tu_0"),
                   trg.assistant_text("Done. Committed abc."), trg.peer_msg("status?"), trg.assistant_text(CLEAN)]
        self.assert_passes(records, "earlier turn landed, this turn clean")

    def test_red_a_rewrite_that_keeps_a_bad_mark_is_refused_again(self):
        records = rl.relay_turn(trg.peer_msg("status?"), MARK + " CI failed, need your pick.")
        path = trg.write_transcript(records, tempfile.mkdtemp(dir=RUN_FOLDER))
        run = trg.run_guard(trg.REPORT_GUARD, {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": True})
        self.assertEqual(run.returncode, 0, run.stderr[-300:])
        out = json.loads(run.stdout) if run.stdout.strip() else {}
        self.assertEqual(out.get("decision"), "block", "a rewrite with the mark and a failure passed")
        self.assertRegex(out.get("reason", ""), NAME_RE)

    def test_red_the_check_reads_landed_and_length(self):
        self.assertRegex(RG.quiet_mark_problem(CLEAN, True), NAME_RE)
        self.assertRegex(RG.quiet_mark_problem(CLEAN + "\nMore.", False), NAME_RE)
        self.assertEqual(RG.quiet_mark_problem(CLEAN, False), "")
        self.assertEqual(RG.quiet_mark_problem("Plain line.", True), "")

    def test_green_clean_one_line_marked_reply_passes(self):
        for label, first in (("peer note", trg.peer_msg("status?")), ("side-sessions-event", rl.side_frame())):
            with self.subTest(first=label):
                self.assert_passes(rl.relay_turn(first, CLEAN), label)
        self.assert_passes([rl.owner("start"), trg.assistant_text(CLEAN)], "owner turn")

    def test_green_unmarked_replies_are_not_touched(self):
        self.assert_passes(rl.relay_turn(trg.peer_msg("status?"), "The second file failed."), "unmarked broken")
        self.assert_passes(rl.relay_turn(trg.peer_msg("status?"), "Should the cap stay at 2x?"), "unmarked question")

    def test_green_the_mark_inside_a_longer_reply_is_not_a_marked_reply(self):
        reply = "Still working.\nSomething broke here, and " + MARK + " is only quoted."
        self.assert_passes(rl.relay_turn(trg.peer_msg("status?"), reply), "mark mid-reply (broken word keeps it whole)")


if __name__ == "__main__":
    unittest.main()
