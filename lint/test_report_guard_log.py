#!/usr/bin/env python3
"""Stop report guard: each refusal it prints is one guard.log line per check that refused, so claimed false alarms
can be counted against refusals.

The line is the guard's own format: tool Stop, decision `block`, the check's fixed rule id, the session. `block` is
no `deny` and no `ask`, so a bare owner `override` never binds to it. The triage hold and the past-ruling check
already write their own `deny` line, so they write no `block` line. A check with no `(rule x)` in its refusal name
has an id the guard picks: the cases hold only that it is one id, the same each time. The refusal's closing tag names
the rule id of each of these lines, `block` or `deny`, so a claim typed from it lands in the refusals' own row.

The transcript helpers, the Stop runner, the run folder and the two borrowed fixtures come from
lint/test_report_guard.py and lint/test_report_guard_stalled.py.

    python3 lint/test_report_guard_log.py -v
"""
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_report_guard as trg  # noqa: E402  the Stop runner, the helpers, the run folder, the past-ruling fixture (one home)
import test_report_guard_stalled as trs  # noqa: E402  the triage hold fixture (one home)
import override  # noqa: E402  the bare override's choice of refusal (one home; trg put hooks on sys.path)
import guard_core  # noqa: E402  the guard.log line and its one writer (one home)

SID = "session_blocklog1"
DECISION = "block"
NOTIFICATION = "no-self-written-notification"
ANSWERED = "answered-needs-source"
TIME = "style-time-central-24h"
RULE_ID = re.compile(r"^[a-z][a-z0-9-]*\Z")
TAG_REPLY = "Status: <task-notification>x</task-notification>"
CLEAN_REPLY = "The state is unchanged."
PAGE_PATH_REPLY = "Open /hassio/ingress/x to see it."
TWO_CHECKS_REPLY = "The owner answered yes.\n" + TAG_REPLY
OWNER_WAIT_REPLY = "I changed no model setting, because a model switch needs your own typed word."
OWNER_WAIT = "owner-wait"


def setUpModule():
    trg.setUpModule()


def tearDownModule():
    trg.tearDownModule()


def log_rows(config):
    """The guard.log lines of `config`, each split on tabs. [] when there is no log."""
    return [line.split("\t") for line in (trg.gl_lines(config) or [])]


def assert_tag_names_logged(case, out, rows):
    """The closing tag of refusal `out` holds the rule of each refusing line in `rows`, the lines of that one Stop."""
    logged = sorted(row[3] for row in rows if row[2] in (DECISION, "deny"))
    case.assertTrue(logged, "scope: the Stop wrote no refusal line: %r" % (rows,))
    case.assertEqual(sorted(trg.closing_tag_ids(out["reason"])), logged,
                     "the closing tag does not name the logged ids: %r" % out["reason"][-300:])


class BlockLineTests(unittest.TestCase):
    def new_config(self):
        return tempfile.mkdtemp(dir=trg.RUN_FOLDER)

    def stop(self, reply, config, landed=False, active=False, **kw):
        """One Stop of session SID whose reply is `reply`, logging under `config`. Returns the verdict, or None."""
        records = [trg.human("do the task")]
        if landed:
            records += [trg.tool_use_msg("Bash", {"command": "git commit -m x"}), trg.tool_result_msg()]
        records.append(trg.assistant_text(reply))
        path = trg.write_transcript(records, tempfile.mkdtemp(dir=trg.RUN_FOLDER))
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": active, "session_id": SID}
        return self.run_hook(hook, config, **kw)

    def run_hook(self, hook, config, **kw):
        run = trg.run_guard(trg.REPORT_GUARD, hook, env=dict(os.environ, CLAUDE_CONFIG_DIR=config), **kw)
        self.assertEqual(run.returncode, 0, run.stderr[-300:])
        return json.loads(run.stdout) if run.stdout.strip() else None

    def assert_refused(self, out, *named):
        """Scope before subject: the Stop was a block that names each check the case is about."""
        self.assertEqual((out or {}).get("decision"), "block", "scope: the Stop was not refused: %r" % (out,))
        for name in named:
            self.assertIn(name, out["reason"], "scope: the refusal does not name %r" % name)

    def block_rules(self, config):
        """The rule of each `block` line, sorted, after each line's shape is checked."""
        rows = [row for row in log_rows(config) if row[2] == DECISION]
        for row in rows:
            self.assertEqual(len(row), 6, "a block line is not the guard's six fields: %r" % row)
            self.assertEqual((row[1], row[5]), ("Stop", SID), "a block line names another tool or session: %r" % row)
            self.assertRegex(row[3], RULE_ID, "a block line has no rule id: %r" % row)
        return sorted(row[3] for row in rows)

    def test_one_refusal_appends_one_block_line_and_an_allow_appends_none(self):
        config, quiet = self.new_config(), self.new_config()
        out = self.stop(TAG_REPLY, config)
        self.assert_refused(out, "Notification-markup guard")
        assert_tag_names_logged(self, out, log_rows(config))
        self.assertEqual(self.block_rules(config), [NOTIFICATION], "one refusal did not append one block line")
        self.assertEqual([row[2] for row in log_rows(config)], [DECISION], "the refusal wrote a line of another kind")
        self.assertIsNone(self.stop(CLEAN_REPLY, quiet), "control: the clean reply was refused")
        self.assertEqual(log_rows(quiet), [], "a Stop with no refusal wrote a line")

    def test_each_check_of_one_refusal_appends_its_own_line(self):
        config = self.new_config()
        out = self.stop(TWO_CHECKS_REPLY, config)
        self.assert_refused(out, "Answered guard", "Notification-markup guard")
        assert_tag_names_logged(self, out, log_rows(config))
        self.assertEqual(self.block_rules(config), [ANSWERED, NOTIFICATION])

    def test_a_check_with_no_rule_in_its_name_logs_one_fixed_id(self):
        # The missing report of a landed turn, the page path and the unraised classifier refusal, which is the path
        # that prints a refusal and nothing else (no transcript).
        first, second = self.new_config(), self.new_config()
        out = self.stop("Done at 14:00 UTC.", first, landed=True)
        self.assert_refused(out, "Report-shape guard", "Time guard")
        assert_tag_names_logged(self, out, log_rows(first))
        landed_rules = self.block_rules(first)
        self.assertEqual(len(landed_rules), 2, "two checks refused, not two block lines: %r" % landed_rules)
        self.assertIn(TIME, landed_rules)
        self.assert_refused(self.stop("It landed.", second, landed=True), "Report-shape guard")
        self.assertEqual(self.block_rules(second), [r for r in landed_rules if r != TIME],
                         "the missing report's rule id is not the same from one refusal to the next")
        third = self.new_config()
        self.assert_refused(self.stop(PAGE_PATH_REPLY, third), "Page-path guard")
        self.assertEqual(len(self.block_rules(third)), 1)
        self.assertNotEqual(self.block_rules(third), self.block_rules(second), "two checks share one rule id")
        alone = self.new_config()
        os.makedirs(os.path.join(alone, "state", "refusals"))
        with open(os.path.join(alone, "state", "refusals", SID + ".jsonl"), "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"tool_name": "Bash", "reason": "refused"}) + "\n")
        out = self.run_hook({"hook_event_name": "Stop", "session_id": SID}, alone)
        self.assert_refused(out, "Refusal guard")
        assert_tag_names_logged(self, out, log_rows(alone))
        self.assertEqual(len(self.block_rules(alone)), 1, "the refusal-only path did not append one block line")

    def test_the_owner_wait_claim_logs_under_its_own_id(self):
        # Catches: the owner-wait claim logged under the id of the older cannot-claim checks, so its false alarms could
        # not be counted apart. Joined with a cannot claim in one refusal, each still gets its line.
        alone, joined = self.new_config(), self.new_config()
        self.assert_refused(self.stop(OWNER_WAIT_REPLY, alone), "Owner-wait guard")
        self.assertEqual(self.block_rules(alone), [OWNER_WAIT])
        self.assertIn(OWNER_WAIT_REPLY[:60], log_rows(alone)[0][4], "the line does not hold the sentence it stopped")
        self.assert_refused(self.stop(OWNER_WAIT_REPLY + "\nI cannot merge PR 12.", joined),
                            "Cannot-claim guard", "Owner-wait guard")
        self.assertEqual(self.block_rules(joined), ["output-never-hand-off-doable-step", OWNER_WAIT])

    def test_a_line_holds_a_bulleted_list_and_survives_a_broken_character(self):
        # Catches: a check that lists what it stopped as bullets with no "Lines:" mark logged only its fixed wording, and
        # a lone surrogate in the stopped text lost the whole line.
        import cut_list
        import report_guard
        config = self.new_config()
        reason = "Sheet guard (rule some-check): fixed wording of the check." + cut_list.bulleted(["listed \ud800 line"], 5)
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            report_guard.log_blocks([reason], SID)
        rows = log_rows(config)
        self.assertEqual(len(rows), 1, "no line was written")
        self.assertTrue(rows[0][4].startswith("listed "), "the line does not hold the listed text: %r" % rows[0][4])

    def test_the_rewrite_refusal_appends_its_own_line(self):
        config = self.new_config()
        self.assert_refused(self.stop(TAG_REPLY, config), "Notification-markup guard")
        first = len(log_rows(config))
        out = self.stop(TAG_REPLY, config, active=True)
        self.assert_refused(out, "Notification-markup guard")
        assert_tag_names_logged(self, out, log_rows(config)[first:])
        self.assertEqual(self.block_rules(config), [NOTIFICATION, NOTIFICATION])

    def test_the_line_costs_one_append_and_no_process_and_keeps_the_verdict(self):
        # Cost (rule outcomes-mechanize-rules): per refusing check, one guard.log append. No process, no other file.
        config, unwritable = self.new_config(), self.new_config()
        os.makedirs(os.path.join(unwritable, "guard.log"))  # a folder where the log file goes: each append fails
        out = self.stop(PAGE_PATH_REPLY, config, refuse_process=True)
        self.assert_refused(out, "Page-path guard")
        files = [os.path.relpath(os.path.join(root, name), config)
                 for root, _, names in os.walk(config) for name in names]
        self.assertEqual(files, ["guard.log"], "a refusal wrote %r, not guard.log alone" % files)
        self.assertEqual(len(self.block_rules(config)), 1, "one refusing check did not append exactly one line")
        self.assertEqual(self.stop(PAGE_PATH_REPLY, unwritable), out,
                         "a log that cannot be written changed the verdict or its text")

    def test_a_bare_override_after_a_report_refusal_still_binds_to_the_act_refusal(self):
        config = self.new_config()
        guard_core.append_log_line(os.path.join(config, "guard.log"),
                                   guard_core.log_line("Bash", "deny", "shared-tree", "git stash", SID))
        self.assert_refused(self.stop(TAG_REPLY, config), "Notification-markup guard")
        self.assertEqual(self.block_rules(config), [NOTIFICATION], "scope: the report refusal wrote no line")
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            bound = override._recent_refusal(SID, datetime.now().astimezone())
        self.assertEqual(bound, "shared-tree", "a bare override binds to the report refusal, not to the refused act")


class PastRulingNotLoggedTwice(trg.SameTurnWriter, unittest.TestCase):
    PAGE = trg.PastRulingRelay.PAGE  # borrowed name by name, so the past-ruling cases are not loaded here
    setUp = trg.PastRulingRelay.setUp
    reset_calls = trg.PastRulingRelay.reset_calls
    model_calls = trg.PastRulingRelay.model_calls
    stop = trg.PastRulingRelay.stop

    def test_past_ruling_keeps_its_one_refuse_line_beside_another_checks_block_line(self):
        config = tempfile.mkdtemp(dir=trg.RUN_FOLDER)
        out, _ = self.stop(self.decided, trg.RELAY + "\n" + TAG_REPLY, answer=trg.REFUSE_APPS, config=config,
                           session=SID)
        for name in ("Past-ruling guard", "Notification-markup guard"):
            self.assertIn(name, out.get("reason", ""), "scope: the refusal does not name %r" % name)
        rows = log_rows(config)
        self.assertEqual([row[2] for row in rows if row[3] == "past-ruling"], ["deny"],
                         "the past-ruling refusal is not its one deny line: %r" % rows)
        blocked = [row[3] for row in rows if row[2] == DECISION]
        self.assertIn(NOTIFICATION, blocked, "the other check of the same refusal wrote no block line")
        assert_tag_names_logged(self, out, rows)


    def test_an_unvetted_refusal_writes_one_block_line_and_no_refuse_line(self):
        # It shares rule past-ruling with the logged refusal, but writes no line of its own.
        config = tempfile.mkdtemp(dir=trg.RUN_FOLDER)
        out, _ = self.stop(self.decided, trg.RELAY, model_fail=True, to_writer=True, config=config, session=SID)
        self.assertIn("Unvetted guard", out.get("reason", ""), "scope: the refusal is not the Unvetted one: %r" % out)
        # The same reply trips the page-writer refusal too (check "Pick guard"), which logs its own line.
        self.assertIn("Pick guard", out["reason"], "scope: the page-writer refusal is not there: %r" % out)
        refusals = sorted(row[2:4] for row in log_rows(config) if row[2] in (DECISION, "deny"))
        self.assertEqual(refusals, [[DECISION, "past-ruling"], [DECISION, "pick"]],
                         "the two refusing checks did not write one block line each")
        assert_tag_names_logged(self, out, log_rows(config))


class TriageHoldNotLoggedTwice(trs.StalledFixture, unittest.TestCase):
    def test_triage_hold_keeps_its_one_refuse_line_beside_another_checks_block_line(self):
        out = self.run_stop([*self.stalled_wake(), trg.assistant_text(TAG_REPLY)])
        for name in ("Triage hold", "Notification-markup guard"):
            self.assertIn(name, (out or {}).get("reason", ""), "scope: the refusal does not name %r" % name)
        rows = log_rows(self.cfg)
        self.assertEqual([row[2] for row in rows if row[3] == "session-tiers"], ["deny"],  # glossary-ok: the hold's rule id
                         "the triage hold is not its one deny line: %r" % rows)
        self.assertEqual([row[3] for row in rows if row[2] == DECISION], [NOTIFICATION],
                         "the other check of the same refusal did not write its one block line")
        assert_tag_names_logged(self, out, rows)
        # The rewrite that only the hold refuses names the hold's own line too.
        out = self.run_stop([*self.stalled_wake(), trg.assistant_text(CLEAN_REPLY)], stop_active=True)
        self.assertIn("Triage hold", (out or {}).get("reason", ""), "scope: the rewrite was not held: %r" % (out,))
        assert_tag_names_logged(self, out, log_rows(self.cfg)[len(rows):])


if __name__ == "__main__":
    unittest.main()
