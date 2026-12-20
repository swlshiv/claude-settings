#!/usr/bin/env python3
"""Stop report guard: the one-line reply on a relay turn.

A relay turn is one whose first message is a peer note (origin.kind peer) or a notice frame that the check reads from
hooks/shared_names.py: a task-notification, a wake, a webhook payload, a teammate message, an agent hand-back, a cross-session
message, a system notification, or the app's side-sessions-event frame. A ci-monitor-event frame is no relay frame.
On a relay turn the reply is one non-blank line, unless the turn (a) landed something (a commit, push, merge or PR:
such a turn still ends with the report), (b) reports something broken, or (c) carries a question for the owner. An
owner-typed turn (origin.kind human) is never judged by this check, even when its prompt opens with the desktop app's block.
A transcript with no owner message at all (a pure lane) is judged the same way: it gets no exemption.

The refusal cases fail without such a check. The controls (one line, a question, a landing turn, the owner's turns) pass
without it, and the builder must keep them passing. Two controls pin behaviour the Stop guard already has, and their red
runs are mutants of its own lines: a landing relay turn still needs the report, and an owner prompt that opens with an app
block still counts as the owner's.

The fixture, the transcript helpers and the run folder come from lint/test_report_guard.py, the one home. The task
notification comes from lint/test_report_guard_model_line.py (task_notice). The owner record and the side-sessions frame are
written here, a copy of two record shapes: the owner record is hooks/test_local_time.py app_block_record, and the frame is its
side_frame. Importing that hook suite would run its whole module for two dict literals.

    python3 lint/test_report_guard_relay.py -v
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_report_guard as trg  # noqa: E402  the fixture, helpers and run folder (one home)
import test_report_guard_model_line as mlt  # noqa: E402  task_notice: a background agent's completion notice (one home)
import report_guard as RG  # noqa: E402  the relay check itself, called beside the Stop path in test_rl_red_relay_turn_long_reply_blocks

RUN_FOLDER = trg.RUN_FOLDER  # this run's one folder (test-temp-standard); every case takes its folder from it
ONE_LINE = "Still working through the cases."
THREE_LINES = "Still working through the cases.\nThe second file is next.\nNothing needs you yet."
QUESTION_LINES = "Still working through the cases.\nShould the caps stay at 2x?\nNothing else needs you."
LANDED_REPORT = trg.GOOD_REPORT  # a report that passes on a landing turn (the landing suite's green report)
APP_BLOCK = "<system-reminder>\nThe desktop app's notes for this session.\n</system-reminder>\n\n"
LANDING_COMMANDS = ("git commit -m x", "git push origin HEAD:x", "gh pr merge 12 --squash")
ONE_LINE_RE = re.compile(r"one[ -]line", re.I)  # the refusal offers the one-line form
OTHER_LANE_QUESTION = "what is the status of the other lane?"  # the owner's words in the mid-turn rows
CALLS_AROUND_QUEUED = ("git status", "git status")  # two read-only calls; a message queued mid-turn lands after the first result
# One notice per frame kind that the one-line check reads from hooks/shared_names.py (MACHINE_TAGS and NOTICE_FRAMES), in the
# shape the app or a tool sends it. hooks/test_local_time.py writes the same shapes; that suite is not imported, since importing
# it runs its whole module for these literals.
NOTICE_SHAPES = (
    ("wake", '<wake reason="external-event">Check the queue.</wake>'),
    ("webhook payload", '<webhook-payload source="artifact">Pull request 12 changed state.</webhook-payload>'),
    ("teammate message", '<teammate-message teammate_id="lane-1">Status?</teammate-message>'),
    ("agent hand-back", "<agent-message>The search is done.</agent-message>"),
    ("agent hand-back after its frame line", "Another Claude session sent a message while you were working:\n"
     "<agent-message>The search is done.</agent-message>"),
    ("bare cross-session message", '<cross-session-message from="uds:fixture-pipe">Status?</cross-session-message>'),
    ("system notification", "[SYSTEM NOTIFICATION] Pull request 12 merged."),
)
CI_MONITOR_FRAME = "<ci-monitor-event>\nCI is green on pull request 12.\n</ci-monitor-event>"
# The probe for the derived list: one made-up tag goes on one shared list, then report_guard is imported, so a check that
# reads the list at import sees the tag. It runs in a subprocess, so this run's report_guard and shared_names stay as they are.
PROBE = """
import json, sys
sys.path[:0] = [%(hooks)r, %(lint)r]
import shared_names
setattr(shared_names, %(name)r, getattr(shared_names, %(name)r) + (%(tag)r,))
import report_guard


def opens(text):
    return report_guard.one_line_turn_opened({"type": "user", "isSidechain": False,
                                              "message": {"role": "user", "content": text}})


print(json.dumps([opens(%(tag)r + "Check it."), opens("<plain-note>Check it.")]))
"""


def setUpModule():
    trg.setUpModule()


def tearDownModule():
    trg.tearDownModule()


def owner(text):
    """The owner's typed prompt as the transcript holds it: origin.kind human, promptSource sdk, turnOrigin human."""
    return {"type": "user", "isSidechain": False, "origin": {"kind": "human"}, "promptSource": "sdk",
            "turnOrigin": "human", "message": {"role": "user", "content": text}}


def owner_with_app_block(text):
    """The owner's prompt after the desktop app's block: two text blocks, the block (ending in a blank line), then the
    typed words. Still the owner's turn."""
    rec = owner(text)
    rec["message"]["content"] = [{"type": "text", "text": APP_BLOCK}, {"type": "text", "text": text}]
    return rec


def queued_owner(prompt):
    """An owner prompt typed while the session runs: a queued_command attachment whose prompt is the typed text, or a list of
    content blocks (an app block and the words, or the words and an image), with no peer origin (the shape lint/_transcript.py
    owner_text reads as the owner's)."""
    return {"type": "attachment", "isSidechain": False, "attachment": {"type": "queued_command", "prompt": prompt}}


def queued_peer(body):
    """A peer note queued between two tool calls: queued_owner's record, with the attachment's own origin, which a peer note
    carries (lint/_transcript.py peer_sender reads it). Only that origin differs from queued_owner(body)."""
    rec = queued_owner(body)
    rec["attachment"]["origin"] = trg.peer_msg(body)["origin"]
    return rec


def side_frame(body=""):
    """A side-sessions-event frame: no origin, and its text opens with an app block, then the frame element."""
    frame = "<side-sessions-event>The sessions you started have finished; their notes are above." + body + "</side-sessions-event>"
    return {"type": "user", "isSidechain": False,
            "message": {"role": "user", "content": APP_BLOCK.rstrip("\n") + "\n" + frame}}


def notice_record(text):
    """A notice as a user record of its own, with no origin: the shape a frame takes when the app or a tool sends it."""
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": text}}


def relay_turn(first, reply, calls=(), queued=None):
    """The owner's turn that started a lane, then the relay turn: `first` opens it, then each Bash command in `calls` (with
    its result), then Claude's `reply`. With `queued`, that record reaches the session right after the first call's result,
    so it sits between two tool calls."""
    records = [owner("start the lane"), trg.assistant_text("Started the lane."), first]
    for n, command in enumerate(calls):
        records += [trg.tool_use_msg("Bash", {"command": command}), trg.tool_result_msg("tu_%d" % n)]
        if queued is not None and n == 0:
            records.append(queued)
    return records + [trg.assistant_text(reply)]


class RelayTurnTests(unittest.TestCase):
    def verdict(self, records):
        """(decision, reason) the Stop guard gives this transcript. A crash fails the case, not the verdict."""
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
        self.assertEqual(decision, "block", "%s: a three-line reply on a relay turn passed the Stop guard" % label)
        self.assertRegex(reason, ONE_LINE_RE, "%s: the refusal does not offer the one-line form: %r" % (label, reason))

    def assert_passes(self, records, label):
        decision, reason = self.verdict(records)
        self.assertNotEqual(decision, "block", "%s: the Stop guard blocked it: %r" % (label, reason))

    def assert_between_calls(self, records, record):
        """Scope (P7): `record` sits after a tool result and before the next tool call, where a message queued mid-turn lands."""
        i = next(n for n, rec in enumerate(records) if rec is record)
        self.assertIn("tool_result", json.dumps(records[i - 1]), "scope: the record before the queued one is a tool result")
        self.assertIn("tool_use", json.dumps(records[i + 1]), "scope: the record after the queued one is a tool call")

    def test_rl_red_relay_turn_long_reply_blocks(self):
        # Catches: a reply of three lines passes when the turn began with a notice frame that the one-line check reads from the
        # shared lists (a lane's peer note, a task-notification, a wake, a webhook payload, a teammate message, an agent
        # hand-back, a bare cross-session message, a system notification), as a user record or as a queued_command attachment
        # (the form the app queues while a session runs).
        # Scope first: the peer note and the notice are the turn's first message, the shape the check reads.
        self.assertEqual(relay_turn(trg.peer_msg("status?"), THREE_LINES)[2]["origin"]["kind"], "peer")
        queued = trg.background_agent_done(0)
        self.assertEqual(queued["attachment"]["type"], "queued_command", "scope: the notice is queued, as the app queues it")
        # The check itself, beside the Stop path: the peer note (index 2, scoped above) gets its refusal from relay_reply_problem.
        turn = relay_turn(trg.peer_msg("status?"), THREE_LINES)
        self.assertRegex(RG.relay_reply_problem(turn, 2, THREE_LINES), ONE_LINE_RE,
                         "relay_reply_problem gives no refusal for a three-line reply on a peer-note turn")
        shapes = (("peer note", trg.peer_msg("status?")), ("task-notification", mlt.task_notice()),
                  ("task-notification queued as an attachment", queued),
                  ("wake queued as an attachment", queued_owner(NOTICE_SHAPES[0][1])))
        shapes += tuple((label, notice_record(text)) for label, text in NOTICE_SHAPES)
        for label, first in shapes:
            with self.subTest(first=label):
                self.assert_refused(relay_turn(first, THREE_LINES), label)
        # Control for the owner's queued prompt in test_rl_green_owner_turn_long_reply_passes: the same turn with a peer note
        # queued between the two calls stays a relay turn, so its three-line reply is refused and one line passes.
        peer_note = queued_peer(OTHER_LANE_QUESTION)
        peer = relay_turn(side_frame(), THREE_LINES, calls=CALLS_AROUND_QUEUED, queued=peer_note)
        self.assert_between_calls(peer, peer_note)
        self.assert_refused(peer, "side-sessions-event, peer note queued between calls")
        self.assert_passes(relay_turn(side_frame(), ONE_LINE, calls=CALLS_AROUND_QUEUED, queued=queued_peer(OTHER_LANE_QUESTION)),
                           "side-sessions-event, peer note queued between calls, one line")

    def test_rl_green_ci_monitor_event_turn_long_reply_passes(self):
        # Catches: a ci-monitor-event frame counted as a relay frame, so a three-line reply on the turn it opens is refused. The
        # owner's pick of Dec 17 2026, 13:43 CST keeps such a turn free of the check: a ci-monitor-event is no relay frame.
        behind_block = APP_BLOCK.rstrip("\n") + "\n" + CI_MONITOR_FRAME
        for label, text in (("bare", CI_MONITOR_FRAME), ("behind an app block", behind_block)):
            with self.subTest(first=label):
                first = notice_record(text)
                self.assertNotIn("origin", first, "scope: the frame carries no origin, as the app sends it")
                self.assertIn("<ci-monitor-event>", first["message"]["content"],
                              "scope: the turn opens with the ci-monitor-event frame")
                self.assert_passes(relay_turn(first, THREE_LINES), "ci-monitor-event, %s, three lines" % label)

    def test_rl_red_a_frame_added_to_the_shared_lists_opens_a_relay_turn(self):
        # Catches: the one-line check reads a fixed list of frames, so a tag added to hooks/shared_names.py NOTICE_FRAMES or
        # MACHINE_TAGS opens no relay turn until report_guard.py is edited too. Each list gets one made-up tag in turn; the
        # control is a record that opens with no frame at all.
        hooks = os.path.join(os.path.dirname(HERE), "hooks")
        for name, tag in (("NOTICE_FRAMES", "<new-event>"), ("MACHINE_TAGS", "<new-hand-back>")):
            with self.subTest(list=name):
                code = PROBE % {"hooks": hooks, "lint": HERE, "name": name, "tag": tag}
                run = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=120)
                self.assertEqual(run.returncode, 0, "the probe crashed: %s" % run.stderr[-300:])
                opened, plain = json.loads(run.stdout)
                self.assertFalse(plain, "control: a record that opens with no frame opened a relay turn")
                self.assertTrue(opened,
                                "a tag added to shared_names.%s opens no relay turn: report_guard reads a fixed list" % name)

    def test_rl_red_pure_lane_relay_turn_long_reply_blocks(self):
        # Catches: a lane's relay turn passes a three-line reply when the transcript holds no owner message at all. A lane's
        # input is peer messages alone, so the check judges it: a pure lane gets no exemption.
        records = [trg.peer_msg("status?"), trg.assistant_text(THREE_LINES)]
        self.assertFalse(any(rec["type"] == "user" and rec.get("origin", {}).get("kind") != "peer" for rec in records),
                         "scope: the transcript holds no owner message")
        self.assert_refused(records, "pure lane, peer note")

    def test_rl_red_side_sessions_event_long_reply_blocks(self):
        # Catches: the app's side-sessions-event frame, which has no origin, opens a turn whose three-line reply passes.
        first = side_frame()
        self.assertNotIn("origin", first, "scope: the frame carries no origin, as the app sends it")
        self.assertTrue(first["message"]["content"].startswith("<system-reminder>"), "scope: the frame opens with an app block")
        self.assert_refused(relay_turn(first, THREE_LINES), "side-sessions-event")

    def test_rl_green_relay_turn_one_line_passes(self):
        # Control for the refusals above: the same turns with a one-line reply pass.
        for label, first in (("peer note", trg.peer_msg("status?")), ("side-sessions-event", side_frame())):
            with self.subTest(first=label):
                self.assert_passes(relay_turn(first, ONE_LINE), label + ", one line")

    def test_rl_green_relay_turn_with_a_question_passes(self):
        # Catches: a relay turn that asks the owner a question is refused for its length, when the question is the reason to speak.
        self.assert_passes(relay_turn(trg.peer_msg("status?"), QUESTION_LINES), "peer note, question")

    def test_rl_green_relay_turn_with_a_broken_word_passes(self):
        # Catches: the broken-word exemption is dropped, so a three-line reply that reports a failure is refused for its length.
        # The reply names the trouble in its second line and asks nothing, so only that word can save it.
        reply = "Still working through the cases.\nThe second file failed.\nNothing needs you yet."
        self.assert_passes(relay_turn(trg.peer_msg("status?"), reply), "peer note, reply holds a broken word")

    def test_rl_green_relay_turn_with_an_input_needed_item_passes(self):
        # Catches: the Input Needed exemption is dropped, so a three-line reply that gives the owner an Input Needed item is refused
        # for its length. The item has no question mark, so the prose-question exemption cannot save it.
        reply = "Still working through the cases.\n\nInput Needed\n- Pick the cap: 2x or 3x.\n\nNothing else needs you."
        self.assertNotIn("?", reply, "scope: the item asks with no question mark")
        self.assert_passes(relay_turn(trg.peer_msg("status?"), reply), "peer note, reply with an Input Needed item")

    def test_rl_green_relay_turn_that_lands_passes_with_its_report(self):
        # Catches: a relay turn that commits, pushes or merges is judged by its report, not by its length.
        for command in LANDING_COMMANDS:
            with self.subTest(command=command):
                records = relay_turn(trg.peer_msg("status?"), LANDED_REPORT, calls=(command,))
                self.assert_passes(records, command)

    def test_rl_green_relay_turn_that_lands_still_needs_the_report(self):
        # Catches: the exemption for a landing relay turn drops the report too, so a landed turn with a long prose reply passes.
        records = relay_turn(trg.peer_msg("status?"), THREE_LINES, calls=("git commit -m x",))
        decision, reason = self.verdict(records)
        self.assertEqual(decision, "block", "a landed relay turn with no report passed the Stop guard")
        self.assertIn("Report-shape guard", reason)

    def test_rl_green_owner_turn_long_reply_passes(self):
        # Catches: the one-line rule reads the owner's own turn as a relay turn and refuses a long reply to the owner. The owner's
        # prompt typed while a peer note's turn runs is a queued_command attachment: the turn is the owner's from that prompt on,
        # whether its prompt is a string or a list of blocks.
        plain =[owner("start the lane"), trg.assistant_text("Started."), owner("status?"), trg.assistant_text(THREE_LINES)]
        self.assert_passes(plain, "owner, plain prompt")
        boxed = [owner("start the lane"), trg.assistant_text("Started."), owner_with_app_block("status?"),
                 trg.assistant_text(THREE_LINES)]
        self.assert_passes(boxed, "owner, prompt after an app block")
        queued = [owner("start the lane"), trg.assistant_text("Started."), trg.peer_msg("status?"),
                  trg.assistant_text(ONE_LINE), queued_owner("status, please?"), trg.assistant_text(THREE_LINES)]
        self.assert_passes(queued, "owner's queued prompt after a peer note")
        # A queued prompt that holds blocks, as the app sends it: the app block and the words, or the words and an image.
        # Both are the owner's turn too, so the three-line reply passes.
        image = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "iVBORw0KGgo="}}
        shapes = (("app block and words", [{"type": "text", "text": APP_BLOCK}, {"type": "text", "text": "Sorry, that was too terse."}]),
                  ("words and an image", [{"type": "text", "text": "Sorry, that was too terse."}, image]))
        for label, prompt in shapes:
            with self.subTest(prompt=label):
                self.assertIsInstance(queued_owner(prompt)["attachment"]["prompt"], list, "scope: the prompt is a list of blocks")
                records = [owner("start the lane"), trg.assistant_text("Started."), trg.peer_msg("status?"),
                           trg.assistant_text(ONE_LINE), queued_owner(prompt), trg.assistant_text(THREE_LINES)]
                self.assert_passes(records, "owner's queued prompt as blocks (%s) after a peer note" % label)
        # Words the owner types that open like a notice are still the owner's: origin.kind human returns first, so the check never
        # reads them as a frame, whichever list holds that frame.
        for label, typed in (("side-sessions-event", "<side-sessions-event>status?</side-sessions-event>"),
                             ("task-notification", "<task-notification>status?</task-notification>"),
                             ("wake", NOTICE_SHAPES[0][1])):
            with self.subTest(typed=label):
                records = [owner("start the lane"), trg.assistant_text("Started."), owner(typed), trg.assistant_text(THREE_LINES)]
                self.assert_passes(records, "owner's typed words open like a %s frame" % label)
        # A side-sessions frame opens the turn, and the owner's prompt is queued between two tool calls. The owner's prompt began
        # a turn of its own, so the three-line reply passes. The peer-note twin of this turn is refused (test_rl_red_relay_turn_long_reply_blocks).
        owner_note = queued_owner(OTHER_LANE_QUESTION)
        mid = relay_turn(side_frame(), THREE_LINES, calls=CALLS_AROUND_QUEUED, queued=owner_note)
        self.assert_between_calls(mid, owner_note)
        self.assertTrue(RG.one_line_turn_opened(mid[2]), "scope: the side-sessions frame opens a relay turn by itself")
        self.assert_passes(mid, "side-sessions-event, owner's prompt queued between calls, three lines")

    def test_rl_green_app_block_owner_turn_still_counts_as_the_owner(self):
        # Catches: a prompt that opens with an app block is read as no owner message, so its landed turn skips the report check.
        records = [owner_with_app_block("land it"), trg.tool_use_msg("Bash", {"command": "git commit -m x"}),
                   trg.tool_result_msg(), trg.assistant_text(THREE_LINES)]
        decision, reason = self.verdict(records)
        self.assertEqual(decision, "block", "the owner's landed turn, behind an app block, passed with no report")
        self.assertIn("Report-shape guard", reason)


if __name__ == "__main__":
    unittest.main()
