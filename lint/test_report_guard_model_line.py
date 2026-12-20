#!/usr/bin/env python3
"""The turn-end model line, and the one home of the model list.

While the owner's model hold is on, the session's reply must carry one line that names the model. The hold is the judged yes
for a model: the session's Opus pass file (state/override/opus/<session>.json) with its `model` field. lint/report_guard.py
reads that same file through the same reader as the guard, so the two cannot disagree. It refuses a turn end without the line.
A reply that is the report which ends the hold carries no line, and so does a turn with no hold. The line is asked only on a
turn that spawned an agent: a spawn call of the main session (the guard's spawn names, and Workflow) in the current turn. A turn
starts at the owner's typed prompt or at a machine notice (a task-notification), never at a spawn's own tool_result. A
stop_hook_active rewrite is never blocked again for the line (no loop).

The model list has one home, hooks/shared_names.py (MODEL_FAMILIES). The three other holders name that object: ROLE_MODEL_RANK
in hooks/guard.py, the alternation of ROLE_MODEL_RE in lint/report_guard.py, and MODEL_NAME in lint/check_agent_models.py.
No other file writes the list out as a literal.

The fixture, the transcript helpers and the run folder come from lint/test_report_guard.py, the one home. The pass file is
written here as the judge's yes writes it, because this suite runs in its own process and cannot import the guard's section
of the Opus pass (one object-free JSON write, named here as the reason for the copy). Run with:

    python3 lint/test_report_guard_model_line.py -v
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.join(HERE, "..", "hooks")
sys.path.insert(0, HERE)
sys.path.insert(0, HOOKS)
import test_report_guard as trg  # noqa: E402  the fixture, helpers and run folder (one home)

human = trg.human
assistant_text = trg.assistant_text
REPORT_GUARD = trg.REPORT_GUARD
GOOD_REPORT = trg.GOOD_REPORT

OWNER_HAIKU = "Run the model audit on haiku."
# The line the reply carries while the haiku hold is on: `Model <name> is on for <the owner's clause>; say "no <name>" to end it.`
LINE_OK = 'Model haiku is on for Run the model audit on haiku; say "no haiku" to end it.'
LINE_RE = re.compile(r'^Model haiku is on for .+; say "no haiku" to end it\.$', re.M)
LISTS = re.compile(r"^MODEL_FAMILIES\s*=\s*[(\[]", re.M)  # a literal copy of the model list, a second home
MODEL_LIST = ("haiku", "sonnet", "opus", "fable")
WORD = re.compile(r"haiku|sonnet|opus|fable")
OWNER_TZ = timezone(timedelta(hours=-6))  # the owner's Central clock in these fixtures, a fixed offset
HOLD_AT = datetime(2026, 11, 25, 10, 0, tzinfo=OWNER_TZ)  # the instant the owner's model ask was judged: the hold's `at`


def instant(minutes):
    """The transcript timestamp `minutes` after HOLD_AT. Arithmetic on a fixed instant: no clock is read."""
    return (HOLD_AT + timedelta(minutes=minutes)).isoformat()


def timed(record, minutes):
    """The record with its transcript timestamp, the instant the reader compares with a hold's `at`."""
    record["timestamp"] = instant(minutes)
    return record


def spawn_names():
    """The spawn call names the guard reads: SPAWN_TOOLS (hooks/blind_brief.py, which hooks/guard.py imports), and Workflow.
    guard.py spells Workflow as a literal at each of its reads and has no constant for it, so the name is taken here."""
    import guard
    return tuple(guard.SPAWN_TOOLS) + ("Workflow",)


def clock(records, start=0):
    """The records stamped one minute apart from minute `start`, so each sits before or after the hold's `at` (HOLD_AT)."""
    return [timed(rec, start + i) for i, rec in enumerate(records)]


def mail_send_records(peer, result, id_):
    """A Bash `mail send --to cloud/<peer>` and its tool_result: the send counts only when `result` holds bin/mail's success
    line. Built with trg's message builders; test_report_guard.py's mail_send is a method of QuestionReachesPageTests and
    needs that class's own call()."""
    command = "mail send --to cloud/%s --kind inform --body-file - <<'EOF'\nStart the audit.\nEOF" % peer
    return [trg.tool_use_msg("Bash", {"command": command}, id_=id_), trg.tool_result_msg(id_, result)]


def spawned(text, n=0, name="Agent", sidechain=False):
    """One spawn and its reply: the spawn call, its tool_result (a user record, which starts no turn), then Claude's reply
    `text`. `sidechain` marks a call an agent made, which is no spawn of the main session."""
    use = trg.tool_use_msg(name, {"prompt": "Run the audit.", "model": "haiku"}, id_="toolu_spawn%d" % n)
    result = trg.tool_result_msg("toolu_spawn%d" % n)
    use["isSidechain"] = result["isSidechain"] = sidechain
    return [use, result, trg.assistant_text(text)]


def task_notice(n=0):
    """A background agent's completion notice as the transcript holds it: a user record whose text is a task-notification.
    It is a machine notice, never the owner's words, and it starts a turn (the spawn check reads it as incoming)."""
    body = ("<task-notification>\n<task-id>a%016x</task-id>\n<tool-use-id>toolu_spawn%d</tool-use-id>\n"
            "<status>completed</status>\n</task-notification>" % (0x51a7e0000 + n, n))
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": [{"type": "text", "text": body}]}}


def line_refused(out):
    """True when the refusal names the model line, the one cause these cases judge."""
    return "model hold is on" in out.get("reason", "")


def setUpModule():
    trg.setUpModule()  # the run folder, CLAUDE_CONFIG_DIR and the model stub, set as test_report_guard sets them


def tearDownModule():
    trg.tearDownModule()


class ModelLineFixture(unittest.TestCase):
    """One Stop run of report_guard.py on a transcript this test writes into the run folder, with its own config folder
    so the hold files of one case never reach another."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(dir=trg.RUN_FOLDER)  # the run folder's child, never the system temp dir
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.cfg = os.path.join(self.tmp, "config")
        os.makedirs(self.cfg)

    def hold(self, session, model, end="report"):
        """The judged yes for `model`, written to the session's Opus pass file as the judge's yes writes it: `model`, `at`,
        and `end` "report" for a plain ask. `until` is far ahead, so only the report can end the hold in these cases."""
        body = {"kind": "opus", "until": "2099-01-01T00:00:00+00:00", "role": None, "model": model, "at": instant(0)}
        if end:
            body["end"] = end
        path = os.path.join(self.cfg, "state", "override", "opus", session + ".json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(body, handle)

    def stop(self, records, active=False, session="s-model-line"):
        path = trg.write_transcript(records, self.tmp)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": active, "session_id": session}
        run = trg.run_guard(REPORT_GUARD, hook, env=dict(os.environ, CLAUDE_CONFIG_DIR=self.cfg))
        self.assertEqual(run.returncode, 0, "report_guard.py exits %d: %s" % (run.returncode, run.stderr))
        return json.loads(run.stdout) if run.stdout.strip() else {}


class TurnEndLineTests(ModelLineFixture):

    def test_a_haiku_hold_and_no_line_refuses_the_turn_end(self):
        self.hold("s-model-line", "haiku")
        out = self.stop(clock([human(OWNER_HAIKU), *spawned("Running it.")]))
        self.assertEqual(out.get("decision"), "block",
                         "the haiku hold is on, the turn spawned an agent, and the reply carries no model line, so the turn end "
                         "is refused: %r" % out)
        self.assertIn("Model haiku is on for", out.get("reason", ""),
                      "the refusal names the line the reply must carry: %r" % out)

    def test_a_sonnet_hold_names_sonnet_in_the_refused_line(self):
        self.hold("s-model-line", "sonnet")
        out = self.stop(clock([human("Use sonnet for the audit."), *spawned("Running it.")]))
        self.assertEqual(out.get("decision"), "block",
                         "the sonnet hold is on and the reply carries no model line, so the turn end is refused: %r" % out)
        self.assertIn("Model sonnet is on for", out.get("reason", ""),
                      "the refusal names the sonnet line the reply must carry: %r" % out)

    def test_a_hold_and_the_line_in_the_reply_passes(self):
        self.hold("s-model-line", "haiku")
        out = self.stop([timed(human(OWNER_HAIKU), 0), timed(assistant_text(LINE_OK + "\nRunning it."), 1)])
        self.assertNotEqual(out.get("decision"), "block",
                            "the reply carries the model line, so the turn end passes: %r" % out)
        self.assertRegex(LINE_OK, LINE_RE, "the control's own line matches the form the reader names")

    def test_no_hold_asks_for_no_line(self):
        out = self.stop([timed(human("Run the model audit."), 0), timed(assistant_text("Running it."), 1)])
        self.assertNotEqual(out.get("decision"), "block",
                            "no model hold is on, so no line is asked and the turn end passes: %r" % out)

    def test_the_report_that_ends_the_hold_asks_for_no_line(self):
        self.hold("s-model-line", "haiku")
        out = self.stop([timed(human(OWNER_HAIKU), 0), timed(assistant_text(GOOD_REPORT), 5)])
        self.assertNotEqual(out.get("decision"), "block",
                            "the reply is the report that ends the hold, so no line is asked: %r" % out)

    def test_after_no_opus_asks_for_no_line(self):
        out = self.stop([human("Use opus for it."), assistant_text("Ok."), human("no opus"), assistant_text("Stopped.")])
        self.assertNotEqual(out.get("decision"), "block",
                            "the owner said no opus, so no hold is on and no line is asked: %r" % out)

    def test_a_stop_hook_rewrite_is_not_blocked_again_for_the_line(self):
        self.hold("s-model-line", "haiku")
        out = self.stop(clock([human(OWNER_HAIKU), *spawned("Running it.")]), active=True)
        self.assertNotEqual(out.get("decision"), "block",
                            "a stop_hook_active rewrite never blocks for the line again, so it cannot loop: %r" % out)


class SpawnTurnTests(ModelLineFixture):
    """The line is asked only on a turn that spawned an agent. A spawn's tool_result starts no turn, a task-notification
    does, and a spawn by an agent (a sidechain) is no spawn of the session. The refusals here are controls for the line's
    gate: a mutant of the gate turns them red (test-practices P3). The passes say that no line is asked where no spawn ran
    in the turn."""

    def test_a_haiku_hold_with_no_spawn_in_the_turn_asks_for_no_line(self):
        self.hold("s-model-line", "haiku")
        out = self.stop(clock([human(OWNER_HAIKU), assistant_text("Running it.")]))
        self.assertFalse(line_refused(out),
                         "the haiku hold is on but this turn spawned no agent, so the model line is not asked: %r" % out)

    def test_a_sonnet_hold_with_no_spawn_in_the_turn_asks_for_no_line(self):
        self.hold("s-model-line", "sonnet")
        out = self.stop(clock([human("Use sonnet for the audit."), assistant_text("Running it.")]))
        self.assertFalse(line_refused(out),
                         "the sonnet hold is on but this turn spawned no agent, so the model line is not asked: %r" % out)

    def test_a_spawn_in_an_earlier_turn_asks_for_no_line(self):
        # The hold is named by the last typed prompt, so the spawn sits in a turn before it: that turn is no turn of this hold.
        self.hold("s-model-line", "haiku")
        records = clock([human("Run the audit."), *spawned("Spawned.")], start=-5)
        records += clock([human(OWNER_HAIKU), assistant_text("Running it.")], start=0)
        out = self.stop(records)
        self.assertFalse(line_refused(out),
                         "the agent was spawned in an earlier turn, so the current turn asks no model line: %r" % out)

    def test_a_spawn_in_the_last_turn_asks_for_the_line(self):
        # Control for the case above: the same hold, with the spawn moved into the turn the reply ends.
        self.hold("s-model-line", "haiku")
        records = clock([human("Run the audit."), assistant_text("Ok.")], start=-5)
        records += clock([human(OWNER_HAIKU), *spawned("Running it.")], start=0)
        out = self.stop(records)
        self.assertEqual(out.get("decision"), "block",
                         "the spawn is in the turn the reply ends, so the line is asked and its absence refuses: %r" % out)
        self.assertIn("Model haiku is on for", out.get("reason", ""), "the refusal names the line: %r" % out)

    def test_a_task_notice_starts_a_turn_with_no_spawn_and_asks_for_no_line(self):
        # The spawn sits in the turn before the notice. The notice starts a new turn, and that turn has no spawn.
        self.hold("s-model-line", "haiku")
        records = clock([human(OWNER_HAIKU), *spawned("Spawned, waiting.")], start=0)
        records += clock([task_notice(), assistant_text("The agent is done.")], start=4)
        out = self.stop(records)
        self.assertFalse(line_refused(out),
                         "the turn began with a task-notification and spawned no agent, so the model line is not asked: %r" % out)

    def test_a_spawn_by_an_agent_in_the_turn_does_not_count(self):
        self.hold("s-model-line", "haiku")
        out = self.stop(clock([human(OWNER_HAIKU), *spawned("Running it.", sidechain=True)]))
        self.assertFalse(line_refused(out),
                         "the spawn is a sidechain call, an agent's own, so the session's turn spawned no agent: %r" % out)

    def test_a_peer_ack_of_this_turns_send_keeps_the_spawn_in_the_turn(self):
        # Catches: _turn_spawned reading the turn start with no ack map, or with no send map for a Bash `mail send`. The
        # peer's ack of this turn's send to it starts no turn, so the spawn before the ack stays in the turn and the line is
        # asked. With no map the ack starts a turn that holds no spawn, and the turn end passes. A Bash `mail send` counts as
        # a send only with bin/mail's success line in its result: with none, the peer's message is no ack, and no line is asked.
        self.hold("s-model-line", "haiku")
        peer = "s-model-line-peer"
        sends = (
            ("a SendMessage to the peer", True,
             [trg.tool_use_msg("SendMessage", {"to": peer, "message": "Start the audit."}, id_="toolu_send0"),
              trg.tool_result_msg("toolu_send0")]),
            ("a mail send whose result holds bin/mail's success line", True,
             mail_send_records(peer, "sent 0123456789ab to cloud/%s" % peer, "toolu_mail0")),
            ("a mail send whose result holds no success line", False,
             mail_send_records(peer, "not sent: the mail ref kept moving, 5 tries", "toolu_mail1")),
        )
        for label, counts, send in sends:
            with self.subTest(send=label):
                records = clock([
                    human(OWNER_HAIKU),
                    *send,
                    trg.tool_use_msg("Agent", {"prompt": "Run the audit.", "model": "haiku"}, id_="toolu_spawn0"),
                    trg.tool_result_msg("toolu_spawn0"),
                    trg.peer_msg("Got it, running the audit.", from_session=peer),
                    assistant_text("Running it."),
                ])
                out = self.stop(records)
                if counts:
                    self.assertTrue(line_refused(out),
                                    "%s, then the spawn, then the peer's ack: the ack starts no turn, so the model line is "
                                    "asked: %r" % (label, out))
                    self.assertEqual(out.get("decision"), "block",
                                     "%s: the reply carries no model line, so the turn end is refused: %r" % (label, out))
                    self.assertIn("Model haiku is on for", out.get("reason", ""),
                                  "%s: the refusal names the line: %r" % (label, out))
                else:
                    self.assertFalse(line_refused(out),
                                     "%s: the send is no send, so the peer's message starts a turn that holds no spawn, "
                                     "and no model line is asked: %r" % (label, out))

    def test_every_spawn_name_the_guard_reads_asks_for_the_line_in_its_turn(self):
        for name in spawn_names():
            with self.subTest(spawn=name):
                self.hold("s-model-line", "haiku")
                out = self.stop(clock([human(OWNER_HAIKU), *spawned("Running it.", name=name)]))
                self.assertEqual(out.get("decision"), "block",
                                 "a %s call in the turn spawned an agent, so the model line is asked and its absence refuses: %r"
                                 % (name, out))


class ModelListHomeTests(unittest.TestCase):
    """The model list is written once, in hooks/shared_names.py. The other holders name that same object, or hold the
    same words where a regex needs a literal."""

    def home(self):
        import shared_names
        home = getattr(shared_names, "MODEL_FAMILIES", None)
        self.assertIsNotNone(home, "hooks/shared_names.py holds no MODEL_FAMILIES, the one home of the model list")
        return shared_names, home

    def test_the_model_list_is_held_in_shared_names(self):
        _, home = self.home()
        self.assertEqual(tuple(home), MODEL_LIST, "the one home of the model list holds the four model words, in order")

    def test_report_guard_reads_the_same_object(self):
        _, home = self.home()
        self.assertIs(trg.RG.MODEL_FAMILIES, home,
                      "lint/report_guard.py holds its own copy of the model list, not the one in hooks/shared_names.py")

    def test_the_role_model_regex_holds_the_same_words(self):
        _, home = self.home()
        self.assertEqual(set(WORD.findall(trg.RG.ROLE_MODEL_RE.pattern)), set(home),
                         "lint/report_guard.py ROLE_MODEL_RE names other model words than hooks/shared_names.py holds")

    def test_the_guard_role_rank_names_come_from_the_list(self):
        _, home = self.home()
        import guard
        self.assertTrue(set(guard.ROLE_MODEL_RANK) <= set(home),
                        "hooks/guard.py ROLE_MODEL_RANK names a word that hooks/shared_names.py does not hold: %r"
                        % (guard.ROLE_MODEL_RANK,))

    def test_the_agent_model_check_holds_the_same_words(self):
        _, home = self.home()
        import check_agent_models
        self.assertEqual(set(WORD.findall(check_agent_models.MODEL_NAME.pattern)), set(home),
                         "lint/check_agent_models.py MODEL_NAME names other model words than hooks/shared_names.py holds")

    def test_fable_is_in_the_one_model_list(self):
        # Read without self.home(), so a home that does not exist yet fails on fable's absence, not on the missing name.
        import shared_names
        home = tuple(getattr(shared_names, "MODEL_FAMILIES", ()))
        self.assertIn("fable", home, "fable is not in the one model list, hooks/shared_names.py MODEL_FAMILIES")

    def test_fable_is_matched_by_the_agent_self_model_scan(self):
        import check_agent_models
        self.assertIsNotNone(check_agent_models.MODEL_NAME.search("fable"),
                             "lint/check_agent_models.py MODEL_NAME does not match fable")

    def test_fable_ranks_above_sonnet_beside_opus(self):
        # Sonnet is the ceiling for an agent's own role, so a model above it ranks above it. Fable is the rank directly
        # above opus: ROLE_MODEL_RANK is MODEL_FAMILIES, haiku, sonnet, opus, fable.
        import guard
        rank = tuple(guard.ROLE_MODEL_RANK)
        self.assertIn("fable", rank, "hooks/guard.py ROLE_MODEL_RANK does not hold fable: %r" % (rank,))
        self.assertGreater(rank.index("fable"), rank.index("sonnet"),
                           "fable does not rank above sonnet in ROLE_MODEL_RANK: %r" % (rank,))
        self.assertEqual(abs(rank.index("fable") - rank.index("opus")), 1,
                         "fable does not sit beside opus in ROLE_MODEL_RANK: %r" % (rank,))

    def test_no_file_writes_the_model_list_out_again(self):
        # A literal list in any other reader is a second home. The one assignment to read is in shared_names.py.
        copies = []
        for folder in (HOOKS, HERE):
            for name in sorted(os.listdir(folder)):
                if not name.endswith(".py") or name == "shared_names.py" or name == os.path.basename(__file__):
                    continue
                with open(os.path.join(folder, name), encoding="utf-8") as handle:
                    if LISTS.search(handle.read()):
                        copies.append(name)
        self.assertEqual(copies, [], "these files write the model list out as a literal, not from hooks/shared_names.py")


if __name__ == "__main__":
    unittest.main()
