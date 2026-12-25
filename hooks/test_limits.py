#!/usr/bin/env python3
"""Cases for hooks/limits.py: the one reader of hooks/limits.json, the home of the fixed numbers an outsider
imposes on our runs, or that the owner picked.

Run: python3 hooks/test_limits.py -v

Interface the reader must meet (the outsider fixed numbers decision, step one).
- rows(): the validated rows, in file order, each a dict with id, value, unit, imposer, source and date.
- limit(id): the value of one row. An id with no row raises KeyError.
- A row with no imposer, source or date, or whose imposer names the owner in any wording and has no
  owner_picked: true, makes rows() raise LimitsError. The message names the id and the missing field. A duplicate
  id makes rows() raise LimitsError that names the id.
- field_cap(field): the smallest enforced, verified row's value whose fields list names the field, or None. A row
  with no fields list caps nothing, and so does a row whose enforced or verified is false.
- A row whose source or imposer names a lane, a session or a self-pick (a number we chose ourselves) makes rows()
  raise LimitsError. The message names the id, the offending field, 'source' or 'imposer', and the words
  'self-pick'. This check is the backstop: it still runs after the kind check below passes.
- A win32 CPU row (id load-per-cpu-win32 or load-per-cpu-full-win32) must have the unit 'busy share, 0 to 1', and a value
  above 0 and at most 1. A row that breaks either makes rows() raise LimitsError, which names the id and 'busy share, 0 to 1'.
- The reader reads limits.json beside its own file. Each case copies limits.py and a fixture limits.json into
  a run folder and loads the copy, so the real file is never read. The main-file case reads hooks/limits.json as it
  stands, and copies only its rows into the fixture.
- LiveFileTest also reads hooks/limits.json as it stands: it checks the plain stdout cap on it.

Shared fixtures carry a source_kind, which every row needs (decision outsider-fixed-numbers). Each kind states its
evidence, and the reader checks that the source holds it:
- owner-ruling: owner_picked is true, and the source holds a clock time, H:MM or HH:MM.
- outside-doc: the source holds an http or https URL, and a quoted passage of at least 3 words in straight or curly
  double quotes. A field label such as "timeout", a one-letter quote, or a stray quote is not a passage.
- outside-code: the source holds a dotted version, N.N.N, of the outside app the number was read from.
- outside-measured: the source holds a sample count written as n = N, and a date written YYYY-MM-DD.
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)

LIMITS_PY = os.path.join(HERE, "limits.py")
RUN_DIR = _test_temp.run_folder()
MAIN_LIMITS_JSON = os.path.join(HERE, "limits.json")  # read by the main-file case only

# A source that holds an outside URL and a quoted passage: the outside-doc evidence. Self-pick fixtures carry it, so
# the kind check passes and only the self-pick backstop can refuse them.
DOC_SOURCE = 'https://example.invalid/fixture, "Fixture doc text."'

OUTSIDER = {"id": "read-tool-tokens", "value": 25000, "unit": "tokens", "imposer": "Claude Code Read tool",
            "source": 'https://example.invalid/read-tool, "By default one call returns at most 25,000 tokens"',
            "date": "2026-11-01", "source_kind": "outside-doc"}
OWNER = {"id": "review-rounds", "value": 3, "unit": "rounds", "imposer": "owner", "owner_picked": True,
         "source": "owner, 12:59 CST Dec 2 2026: keep", "date": "2026-12-02", "source_kind": "owner-ruling"}

# A row whose own lane picked the number, so no outsider or owner stands behind it. Its source names the owner and the
# outsider only to deny them, which a bare-word check would read as a pass.
ARCHIVE_INCIDENT = {
    "id": "archive-git-seconds", "value": 120, "unit": "s", "imposer": "janitor sweep, this lane's own pick",
    "source": DOC_SOURCE + " Own pick of the dirty-tree archive change (PR 4057), not measured. No outsider imposes it "
              "and the owner did not pick it. It is a hang guard on the archive's git add -A and git push in janitor/sweep.py.",
    "date": "2026-12-02", "note": "Unmeasured. An add of a big tree and a push outlast git_reads._git's 10 s read bound.",
    "source_kind": "outside-doc",
}


def doc(text):
    """A self-pick source that passes the outside-doc evidence, with the picker wording after the quoted passage."""
    return DOC_SOURCE + " " + text


def source_row(row_id, source, kind="outside-doc"):
    """A valid-looking row with an outsider's name as imposer, so only its source can cause a refusal."""
    return {"id": row_id, "value": 120, "unit": "s", "imposer": "Claude Code hooks", "source": source,
            "date": "2026-12-02", "source_kind": kind}


def without(row, field):
    out = dict(row)
    del out[field]
    return out


def kind_row(row_id, kind, source, **extra):
    """A row with an outsider imposer, the given source_kind and source. `extra` sets or overrides its fields."""
    row = {"id": row_id, "value": 120, "unit": "s", "imposer": "Claude Code hooks", "source": source,
           "date": "2026-12-02", "source_kind": kind}
    row.update(extra)
    return row


def hook_row(row_id, value, fields, **flags):
    """A valid row that names `fields` (None: no fields list). `flags` sets enforced and verified."""
    row = {"id": row_id, "value": value, "unit": "chars", "imposer": "Claude Code hooks",
           "source": DOC_SOURCE, "date": "2026-12-02", "source_kind": "outside-doc"}
    if fields is not None:
        row["fields"] = fields
    row.update(flags)
    return row


class ReaderCase(unittest.TestCase):
    def require_reader(self):
        # hooks/limits.py is a new file: its absence is an assert that names the cause, never an import error.
        if not os.path.isfile(LIMITS_PY):
            self.fail("hooks/limits.py does not exist yet: the builder writes it")

    def reader(self, rows):
        """The reader, loaded beside a fixture limits.json that holds these rows."""
        self.require_reader()
        folder = tempfile.mkdtemp(prefix="limits_", dir=RUN_DIR)
        self.addCleanup(shutil.rmtree, folder, True)
        shutil.copy(LIMITS_PY, os.path.join(folder, "limits.py"))
        with open(os.path.join(folder, "limits.json"), "w", encoding="utf-8") as handle:
            json.dump({"rows": rows}, handle)
        spec = importlib.util.spec_from_file_location("limits_fixture", os.path.join(folder, "limits.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def refusal(self, rows):
        """The exception that rows() raises for these rows, or None when it accepts them."""
        self.require_reader()
        try:
            self.reader(rows).rows()
        except Exception as exc:  # the reader's own refusal, whichever way it is raised
            return exc
        return None

    def cap(self, rows, field):
        """field_cap(field) of the reader loaded beside these rows. A reader with no field_cap fails the case by name."""
        module = self.reader(rows)
        if not hasattr(module, "field_cap"):
            self.fail("hooks/limits.py has no field_cap(field): the builder adds it")
        return module.field_cap(field)

    def assert_refuses(self, broken, *named):
        """The valid pair is accepted first (scope), then the broken rows are refused with a LimitsError that
        names each of the given words."""
        self.assertIsNone(self.refusal([OUTSIDER, OWNER]),
                          "scope: the valid pair is refused, so the refusal below proves nothing")
        exc = self.refusal(broken)
        self.assertIsNotNone(exc, "rows() accepted %r: it must refuse it" % (broken,))
        self.assertEqual(type(exc).__name__, "LimitsError", "rows() raises %r, not LimitsError" % (exc,))
        for word in named:
            self.assertIn(word, str(exc), "the LimitsError message does not name %r: %s" % (word, exc))

    def assert_self_pick_refused(self, row, row_id, field, clean_field=None):
        """The row is refused by the self-pick backstop: the message names the row, the field that holds the pick and
        the words 'self-pick'. The valid pair is accepted first (scope). With clean_field, that other field is not named."""
        self.assertIsNone(self.refusal([OUTSIDER, OWNER]),
                          "scope: the valid pair is refused, so the refusal below proves nothing")
        exc = self.refusal([row, OWNER])
        self.assertIsNotNone(exc, "rows() accepted the self-pick in field '%s' of row '%s': it must refuse it"
                             % (field, row_id))
        self.assertEqual(type(exc).__name__, "LimitsError", "rows() raises %r, not LimitsError" % (exc,))
        for word in (row_id, field, "self-pick"):
            self.assertIn(word, str(exc), "the LimitsError message does not name %r: %s" % (word, exc))
        if clean_field is not None:
            self.assertNotIn(clean_field, str(exc), "the LimitsError names the clean field %r: %s" % (clean_field, exc))


class ValidRowsTest(ReaderCase):
    def test_rows_returns_each_valid_row_in_file_order_with_its_fields(self):
        rows = self.reader([OUTSIDER, OWNER]).rows()
        self.assertEqual([r["id"] for r in rows], ["read-tool-tokens", "review-rounds"],
                         "rows() does not return the two valid rows in file order")
        self.assertEqual(rows[0]["source"], OUTSIDER["source"], "rows() drops the source of a valid row")
        self.assertEqual(rows[0]["date"], OUTSIDER["date"], "rows() drops the date of a valid row")

    def test_limit_returns_the_value_of_one_row(self):
        module = self.reader([OUTSIDER, OWNER])
        self.assertEqual(module.limit("read-tool-tokens"), 25000, "limit() does not return the outsider row's value")
        self.assertEqual(module.limit("review-rounds"), 3, "limit() does not return the owner row's value")

    def test_limit_of_an_id_with_no_row_raises_key_error(self):
        module = self.reader([OUTSIDER])
        self.assertEqual(module.limit("read-tool-tokens"), 25000, "scope: the known id does not read, so the miss below proves nothing")
        try:
            module.limit("no-such-id")
        except KeyError:
            return
        self.fail("limit() did not raise KeyError for an id with no row")


class RefusalTest(ReaderCase):
    def test_row_with_no_imposer_is_refused_and_named(self):
        self.assert_refuses([without(OUTSIDER, "imposer"), OWNER], "read-tool-tokens", "imposer")

    def test_row_with_no_source_is_refused_and_named(self):
        self.assert_refuses([without(OUTSIDER, "source"), OWNER], "read-tool-tokens", "source")

    def test_row_with_no_date_is_refused_and_named(self):
        self.assert_refuses([without(OUTSIDER, "date"), OWNER], "read-tool-tokens", "date")

    def test_owner_row_without_owner_picked_is_refused_and_named(self):
        self.assert_refuses([OUTSIDER, without(OWNER, "owner_picked")], "review-rounds", "owner_picked")

    def test_duplicate_id_is_refused_and_names_the_id(self):
        self.assert_refuses([OUTSIDER, dict(OUTSIDER, value=9)], "read-tool-tokens")

    # An imposer that names the owner in any words is the owner's number, so it needs owner_picked: true, as the
    # plain word "owner" already does. The control rows show the refusal turns on owner_picked, not on the words.
    # Its kind is outside-doc, so only the owner-wording check can refuse it.
    def owner_naming(self, imposer):
        """The owner row with its imposer set to `imposer`, no owner_picked, and an outside-doc kind."""
        return without(dict(OWNER, imposer=imposer, source=DOC_SOURCE, source_kind="outside-doc"), "owner_picked")

    def test_owner_imposer_the_owner_without_owner_picked_is_refused_and_named(self):
        self.assert_refuses([OUTSIDER, self.owner_naming("the owner")], "review-rounds", "owner_picked")

    def test_owner_imposer_owners_ruling_without_owner_picked_is_refused_and_named(self):
        self.assert_refuses([OUTSIDER, self.owner_naming("Owner's ruling")], "review-rounds", "owner_picked")

    def test_owner_imposer_owner_with_a_name_without_owner_picked_is_refused_and_named(self):
        self.assert_refuses([OUTSIDER, self.owner_naming("owner (Shivam)")], "review-rounds", "owner_picked")

    def test_control_outsider_imposer_with_source_and_date_passes(self):
        self.assertIsNone(self.refusal([dict(OUTSIDER, imposer="Anthropic"), OWNER]),
                          "a real outsider imposer with a source and a date is refused, so the refusals above prove nothing")

    def test_control_the_owner_imposer_with_owner_picked_passes(self):
        self.assertIsNone(self.refusal([OUTSIDER, dict(OWNER, imposer="the owner")]),
                          "an owner row with owner_picked: true is refused, so the refusals above prove nothing")

    # The source must name an outsider or the owner. Each self-pick source below carries the outside-doc evidence, so
    # the kind check passes and the self-pick backstop is the check that refuses it.
    def test_archive_incident_row_whose_source_names_its_own_pick_is_refused(self):
        self.assert_self_pick_refused(ARCHIVE_INCIDENT, "archive-git-seconds", "source")

    def test_source_naming_a_lane_pick_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-lane-pick", doc("This lane's own pick. Not measured, and no outsider imposes it.")),
                                      "fixture-lane-pick", "source")

    def test_source_naming_a_session_pick_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-session-pick", doc("Picked by this session as a hang guard. Not measured.")),
                                      "fixture-session-pick", "source")

    def test_source_naming_a_self_pick_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-self-pick", doc("Self-pick: we chose this bound. Not measured.")),
                                      "fixture-self-pick", "source")

    # Picker wording the reader misses today. Each source is refused on its own, with the imposer clean.
    def test_source_i_picked_a_number_as_a_hang_guard_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-i-picked", doc("I picked 120 s as a hang guard, not measured.")),
                                      "fixture-i-picked", "source")

    def test_source_my_pick_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-my-pick", doc("Hang guard: my pick, not measured.")),
                                      "fixture-my-pick", "source")

    def test_source_picked_here_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-picked-here", doc("Value picked here, not measured.")),
                                      "fixture-picked-here", "source")

    def test_source_self_picked_hang_guard_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-self-picked", doc("Self-picked hang guard, not measured.")),
                                      "fixture-self-picked", "source")

    def test_source_lane_picked_a_number_is_refused_and_named(self):
        self.assert_self_pick_refused(source_row("fixture-lane-picked", doc("Lane picked 120 s, not measured.")),
                                      "fixture-lane-picked", "source")


class FieldAloneTest(ReaderCase):
    """Each field's self-pick check, proven alone. The other field is clean: an outsider's name as imposer, or a
    URL and quote as source. The refusal must name the one field that holds the pick, and never the other."""

    def test_imposer_alone_names_a_self_pick_and_the_clean_source_is_not_named(self):
        row = dict(source_row("fixture-alone-pick-a", DOC_SOURCE), imposer="my pick")
        self.assert_self_pick_refused(row, "fixture-alone-pick-a", "imposer", clean_field="source")

    def test_source_alone_names_a_self_pick_and_the_clean_imposer_is_not_named(self):
        row = source_row("fixture-alone-pick-b", doc("I picked 120 s as a hang guard, not measured."))
        self.assert_self_pick_refused(row, "fixture-alone-pick-b", "source", clean_field="imposer")

    # Controls: a phrase the reader already catches, alone in one field. These pass on the old code.
    def test_control_imposer_alone_with_a_caught_phrase_names_the_imposer(self):
        row = dict(source_row("fixture-alone-caught-a", DOC_SOURCE), imposer="our own pick")
        self.assert_self_pick_refused(row, "fixture-alone-caught-a", "imposer", clean_field="source")

    def test_control_source_alone_with_a_caught_phrase_names_the_source(self):
        row = source_row("fixture-alone-caught-b", doc("our own pick, not measured."))
        self.assert_self_pick_refused(row, "fixture-alone-caught-b", "source", clean_field="imposer")


# The kind each row of hooks/limits.json carries, pinned so a row cannot pass under a weaker kind than its source earns
# (decision outsider-fixed-numbers). A row's kind changes only with its source.
MAIN_KINDS = {
    "after-merge-lock-wait": "outside-measured",
    "agent-hook-timeout": "outside-doc",
    "audit-silence-seconds": "owner-ruling",
    "bash-call-seconds": "outside-doc",
    "command-hook-timeout": "outside-doc",
    "compaction-blocking-margin": "outside-code",
    "compaction-default-window": "outside-code",
    "compaction-output-reserve": "outside-code",
    "compaction-summary-fraction": "outside-code",
    "disk-full-gb": "owner-ruling",
    "disk-full-share": "owner-ruling",
    "disk-watch-seconds": "owner-ruling",  # the 1 s disk watch tick: the owner sets it, so its kind is owner-ruling
    "enqueue-lock-poll-seconds": "outside-measured",
    "enqueue-lock-wait-seconds": "outside-measured",
    "github-job-minutes": "outside-doc",
    "github-rest-timeout": "outside-doc",
    "hook-additional-context-table-chars": "outside-code",
    "hook-permission-decision-reason-table-chars": "outside-code",
    "hook-read-silence-seconds": "owner-ruling",
    "hook-reason-table-chars": "outside-code",
    "hook-stop-reason-table-chars": "outside-code",
    "hook-system-message-table-chars": "outside-code",
    "hook-text-chars": "outside-doc",
    "judge-margin-past-ruling": "owner-ruling",
    "judge-margin-prose": "owner-ruling",
    "judge-margin-question": "owner-ruling",
    "judge-margin-repeat-check": "owner-ruling",
    "judge-margin-send-busy": "owner-ruling",
    "judge-margin-send-wording": "owner-ruling",
    "judge-margin-spawn-check": "owner-ruling",
    "load-per-cpu-cloud": "owner-ruling",
    "load-per-cpu-darwin": "owner-ruling",
    "load-per-cpu-full-darwin": "owner-ruling",
    "load-per-cpu-light-factor-darwin": "owner-ruling",
    "load-per-cpu-turbo-factor-darwin": "owner-ruling",
    "local-time-hook-timeout": "owner-ruling",
    "mail-fetch-seconds": "owner-ruling",
    "mail-grep-seconds": "owner-ruling",
    "mail-log-seconds": "owner-ruling",
    "mail-remote-seconds": "owner-ruling",
    "memory-busy": "owner-ruling",
    "memory-full": "owner-ruling",
    "page-mail-overdue-seconds": "outside-measured",
    "prompt-cache-ttl": "outside-doc",
    "prompt-hook-timeout": "outside-doc",
    "read-tool-tokens": "outside-doc",
    "ready-hook-cleanup": "outside-measured",
    "ready-mark-head-read": "outside-measured",
    "review-rounds": "owner-ruling",
    "session-end-exit-margin": "outside-measured",
    "session-end-hook-timeout-most": "outside-doc",
    "session-end-min-useful-sweep": "outside-measured",
    "session-start-body-cut-chars": "owner-ruling",
    "stale-install-run-seconds": "owner-ruling",
    "transcript-cleanup-days": "outside-doc",
    "windows-cmdline-chars": "outside-doc",
}


class SourceTest(ReaderCase):
    """Sources that pass: a decision the owner made, an outside page, a code read or measured bound of an outside
    app, and every row on main. The owner, lane and session words here sit in sources that pass, so a bare word
    cannot refuse."""

    def test_owner_ruling_source_passes(self):
        ruling = {"id": "review-rounds", "value": 3, "unit": "rounds", "imposer": "owner", "owner_picked": True,
                  "source": "owner, 12:59 CST Dec 2 2026: keep (rule roles-review-cap-three)", "date": "2026-12-02",
                  "source_kind": "owner-ruling"}
        self.assertIsNone(self.refusal([OUTSIDER, ruling]), "an owner row whose source cites an owner ruling is refused")

    def test_owner_ruling_typed_in_a_lane_passes(self):
        typed = {"id": "fixture-owner-typed", "value": 5, "unit": "rounds", "imposer": "owner", "owner_picked": True,
                 "source": "owner, 2026-11-07 13:10 CST, typed in lane relayed-yes-allow", "date": "2026-12-02",
                 "source_kind": "owner-ruling"}
        self.assertIsNone(self.refusal([OUTSIDER, typed]), "an owner row whose source cites a typed owner ruling is refused")

    def test_vendor_doc_source_passes(self):
        row = {"id": "fixture-vendor-doc", "value": 60, "unit": "s", "imposer": "Claude Code hooks",
               "source": "https://code.claude.com/docs/en/hooks.md, Common fields, row timeout: \"Defaults: 60 for agent.\"",
               "date": "2026-12-02", "source_kind": "outside-doc"}
        self.assertIsNone(self.refusal([OUTSIDER, row]), "an outside vendor doc source is refused")

    def test_code_read_source_without_a_url_passes(self):
        row = source_row("fixture-code-read", "read from code, app 2.1.334", kind="outside-code")
        self.assertIsNone(self.refusal([OUTSIDER, row]), "a code read of an outside app, with no URL, is refused")

    def test_measured_outside_bound_source_passes(self):
        row = {"id": "fixture-measured-cap", "value": 360, "unit": "min", "imposer": "GitHub Actions, GitHub-hosted runners",
               "source": "measured on a GitHub-hosted runner, n = 3 runs on 2026-12-01: a job was stopped at 360 minutes, "
                         "the documented cap",
               "date": "2026-12-02", "source_kind": "outside-measured"}
        self.assertIsNone(self.refusal([OUTSIDER, row]), "a measured outside bound is refused")

    def test_outside_source_with_the_word_session_passes(self):
        row = {"id": "fixture-transcripts", "value": 30, "unit": "days", "imposer": "Claude Code transcript cleanup",
               "source": 'https://code.claude.com/docs/en/settings-reference.md, "a background sweep deletes session '
                         'transcripts older than the retention period"',
               "date": "2026-12-02", "source_kind": "outside-doc"}
        self.assertIsNone(self.refusal([OUTSIDER, row]), "an outside source that says session transcripts is refused")

    # Controls: a session's part in a value that is not a pick. Each must pass, so the pick check cannot widen to them.
    def assert_source_passes(self, row_id, source):
        self.assertIsNone(self.refusal([OUTSIDER, OWNER]), "scope: the valid pair is refused, so the pass below proves nothing")
        exc = self.refusal([OUTSIDER, source_row(row_id, doc(source))])
        self.assertIsNone(exc, "rows() refuses the source %r, which names no self-pick: %s" % (source, exc))

    def test_control_set_by_the_session_at_launch_passes(self):
        self.assert_source_passes("fixture-session-launch", "Read from code: set by the session at launch.")

    def test_control_this_session_set_the_window_passes(self):
        self.assert_source_passes("fixture-session-window", "Read from code: this session set the window.")

    def test_control_the_sessions_choice_of_model_passes(self):
        self.assert_source_passes("fixture-session-model", "Read from code: the session's choice of model.")

    def test_every_row_of_the_main_limits_file_carries_its_kind_and_passes(self):
        with open(MAIN_LIMITS_JSON, encoding="utf-8") as handle:
            main_rows = json.load(handle)["rows"]
        self.assertGreater(len(main_rows), 0, "scope: hooks/limits.json has no rows, so this case proves nothing")
        ids = [row.get("id") for row in main_rows]
        missing, extra = sorted(set(MAIN_KINDS) - set(ids)), sorted(set(ids) - set(MAIN_KINDS))
        self.assertEqual([missing, extra], [[], []],
                         "the ids of hooks/limits.json differ from the kind map: missing %s, extra %s" % (missing, extra))
        for row in main_rows:
            self.assertIn("source_kind", row, "row '%s' of hooks/limits.json has no source_kind" % row["id"])
            self.assertEqual(row["source_kind"], MAIN_KINDS[row["id"]],
                             "row '%s' of hooks/limits.json carries kind %r, not %r"
                             % (row["id"], row["source_kind"], MAIN_KINDS[row["id"]]))
        module = self.reader(main_rows)
        try:
            kept = module.rows()
        except Exception as exc:
            self.fail("rows() refuses a row of hooks/limits.json: %s" % (exc,))
        self.assertEqual(len(kept), len(main_rows), "rows() drops a row of hooks/limits.json")


class KindEvidenceTest(ReaderCase):
    """Each source_kind states its evidence, and the reader checks that the source holds it (decision
    outsider-fixed-numbers). Each refusal case has a control twin that differs in one element and passes."""

    def test_a_row_with_no_source_kind_is_refused_and_names_the_field(self):
        row = without(kind_row("fixture-no-kind", "outside-doc", DOC_SOURCE), "source_kind")
        self.assert_refuses([row, OWNER], "fixture-no-kind", "source_kind")

    def test_an_owner_row_with_no_source_kind_is_refused_and_names_the_field(self):
        self.assert_refuses([OUTSIDER, without(OWNER, "source_kind")], "review-rounds", "source_kind")

    def test_an_unknown_kind_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-unknown-kind", "outside-blog", DOC_SOURCE)
        self.assert_refuses([row, OWNER], "fixture-unknown-kind", "outside-blog")

    def test_a_lane_word_is_not_a_kind_and_is_refused_and_named(self):
        row = kind_row("fixture-lane-kind", "lane-pick", DOC_SOURCE)
        self.assert_refuses([row, OWNER], "fixture-lane-kind", "lane-pick")

    def test_owner_ruling_without_a_time_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-owner-no-time", "owner-ruling", "owner, Dec 2 2026: keep", owner_picked=True)
        self.assert_refuses([row, OWNER], "fixture-owner-no-time", "owner-ruling")

    def test_owner_ruling_without_owner_picked_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-owner-unpicked", "owner-ruling", "owner, 12:59 CST Dec 2 2026: keep")
        self.assert_refuses([row, OWNER], "fixture-owner-unpicked", "owner-ruling")

    def test_outside_doc_without_a_url_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-doc-no-url", "outside-doc", 'Fixture doc, "Fixture doc text."')
        self.assert_refuses([row, OWNER], "fixture-doc-no-url", "outside-doc")

    def test_outside_doc_without_a_quote_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-doc-no-quote", "outside-doc", "https://example.invalid/fixture, Fixture doc text.")
        self.assert_refuses([row, OWNER], "fixture-doc-no-quote", "outside-doc")

    # A quoted passage must hold at least 3 words (F1, F3). The refusal names its cause: the quote, and the 3-word
    # floor. The message words are "quoted" and "3 words"; the builder's message must hold both.
    def test_outside_doc_whose_only_quote_is_a_one_word_label_is_refused_and_names_the_cause(self):
        row = kind_row("fixture-doc-label", "outside-doc", 'https://example.invalid/fixture, "timeout"')
        self.assert_refuses([row, OWNER], "fixture-doc-label", "source_kind", "outside-doc", "quoted", "3 words")

    def test_outside_doc_whose_only_quote_is_one_letter_is_refused_and_names_the_cause(self):
        row = kind_row("fixture-doc-letter", "outside-doc", 'https://example.invalid/fixture, "x"')
        self.assert_refuses([row, OWNER], "fixture-doc-letter", "source_kind", "outside-doc", "quoted", "3 words")

    def test_outside_doc_whose_only_quote_is_two_words_is_refused_and_names_the_cause(self):
        row = kind_row("fixture-doc-two-words", "outside-doc", 'https://example.invalid/fixture, "two words"')
        self.assert_refuses([row, OWNER], "fixture-doc-two-words", "source_kind", "outside-doc", "quoted", "3 words")

    def test_outside_doc_with_a_lone_quote_before_a_passage_is_refused_and_names_the_cause(self):
        # The 5" is an inch mark. It must not pair with a later quote to make a passage.
        row = kind_row("fixture-doc-lone-quote", "outside-doc", 'https://example.invalid/fixture, 5"x then a "passage"')
        self.assert_refuses([row, OWNER], "fixture-doc-lone-quote", "source_kind", "outside-doc", "quoted", "3 words")

    def test_outside_doc_whose_only_quote_is_a_curly_one_word_label_is_refused_and_names_the_cause(self):
        row = kind_row("fixture-doc-curly-label", "outside-doc", "https://example.invalid/fixture, “timeout”")
        self.assert_refuses([row, OWNER], "fixture-doc-curly-label", "source_kind", "outside-doc", "quoted", "3 words")

    def test_control_outside_doc_with_a_straight_three_word_quote_passes(self):
        row = kind_row("fixture-doc-three", "outside-doc", 'https://example.invalid/fixture, "three real words"')
        self.assertIsNone(self.refusal([OUTSIDER, row]),
                          "an outside-doc row with a URL and a 3-word quote is refused, so the refusals above prove nothing")

    def test_control_outside_doc_with_a_curly_three_word_quote_passes(self):
        row = kind_row("fixture-doc-curly-three", "outside-doc", "https://example.invalid/fixture, “three real words”")
        self.assertIsNone(self.refusal([OUTSIDER, row]),
                          "an outside-doc row with a URL and a curly 3-word quote is refused, so the refusals above prove nothing")

    def test_control_outside_doc_with_a_one_word_label_and_a_three_word_quote_passes(self):
        row = kind_row("fixture-doc-label-and-passage", "outside-doc",
                       'https://example.invalid/fixture, "timeout" and "three real words"')
        self.assertIsNone(self.refusal([OUTSIDER, row]),
                          "an outside-doc row with a 3-word quote beside a label is refused: the rule reads the passage, not each quote")

    def test_outside_code_without_a_version_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-code-no-version", "outside-code", "read from code, app")
        self.assert_refuses([row, OWNER], "fixture-code-no-version", "outside-code")

    def test_outside_measured_without_a_sample_count_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-measured-no-count", "outside-measured", "measured on a GitHub-hosted runner on 2026-12-01")
        self.assert_refuses([row, OWNER], "fixture-measured-no-count", "outside-measured")

    def test_outside_measured_without_a_date_is_refused_and_names_the_kind(self):
        row = kind_row("fixture-measured-no-date", "outside-measured", "measured on a GitHub-hosted runner, n = 3 runs")
        self.assert_refuses([row, OWNER], "fixture-measured-no-date", "outside-measured")

    def test_a_neutral_self_pick_with_outside_doc_and_no_url_is_refused_and_names_the_kind(self):
        # The NAMES_SELF_PICK wording check misses this text, so only the kind's URL evidence can refuse it.
        row = kind_row("fixture-neutral-pick", "outside-doc", "chosen to keep runs short")
        self.assert_refuses([row, OWNER], "fixture-neutral-pick", "outside-doc")

    def test_control_owner_ruling_with_owner_picked_and_a_time_passes(self):
        row = kind_row("fixture-owner-ok", "owner-ruling", "owner, 12:59 CST Dec 2 2026: keep", owner_picked=True)
        self.assertIsNone(self.refusal([OUTSIDER, row]),
                          "an owner-ruling row with owner_picked and a time is refused, so the refusals above prove nothing")

    def test_control_outside_doc_with_a_url_and_a_quote_passes(self):
        row = kind_row("fixture-doc-ok", "outside-doc", DOC_SOURCE)
        self.assertIsNone(self.refusal([OUTSIDER, row]),
                          "an outside-doc row with a URL and a quote is refused, so the refusals above prove nothing")

    def test_control_outside_code_with_a_version_passes(self):
        row = kind_row("fixture-code-ok", "outside-code", "read from code, app 2.1.334")
        self.assertIsNone(self.refusal([OUTSIDER, row]),
                          "an outside-code row with a version is refused, so the refusals above prove nothing")

    def test_control_outside_measured_with_a_count_and_a_date_passes(self):
        row = kind_row("fixture-measured-ok", "outside-measured",
                       "measured on a GitHub-hosted runner, n = 3 runs on 2026-12-01")
        self.assertIsNone(self.refusal([OUTSIDER, row]),
                          "an outside-measured row with a count and a date is refused, so the refusals above prove nothing")


class FieldCapTest(ReaderCase):
    """field_cap(field) over fixture rows only: the enforced, verified row that names the field caps it."""

    def test_field_cap_reads_row(self):
        rows = [hook_row("fixture-cap-50", 50, ["additionalContext"], enforced=True, verified=True)]
        self.assertIsNone(self.cap(rows, "systemMessage"),
                          "field_cap caps a field that no row names, so the value below proves nothing")
        self.assertEqual(self.cap(rows, "additionalContext"), 50,
                         "field_cap does not return the value of the enforced row that names the field")

    def test_unverified_row_not_enforced(self):
        control = [hook_row("fixture-cap-50", 50, ["additionalContext"], enforced=True, verified=True)]
        self.assertEqual(self.cap(control, "additionalContext"), 50,
                         "scope: an enforced, verified row does not cap its field, so the cases below prove nothing")
        unverified = [hook_row("fixture-cap-50", 50, ["additionalContext"], enforced=True, verified=False)]
        self.assertIsNone(self.cap(unverified, "additionalContext"),
                          "field_cap caps a field from a row whose verified is false")
        unenforced = [hook_row("fixture-cap-50", 50, ["additionalContext"], enforced=False, verified=True)]
        self.assertIsNone(self.cap(unenforced, "additionalContext"),
                          "field_cap caps a field from a row whose enforced is false")

    def test_smallest_enforced_wins(self):
        big = hook_row("fixture-cap-10000", 10000, ["additionalContext"], enforced=True, verified=True)
        small = hook_row("fixture-cap-8000", 8000, ["additionalContext"], enforced=True, verified=True)
        self.assertEqual(self.cap([big], "additionalContext"), 10000,
                         "scope: one enforced row does not cap its field, so the pair below proves nothing")
        self.assertEqual(self.cap([big, small], "additionalContext"), 8000,
                         "field_cap does not return the smallest enforced row that names the field")

    def test_row_without_fields_caps_nothing(self):
        with_fields = [hook_row("fixture-cap-50", 50, ["additionalContext"], enforced=True, verified=True)]
        self.assertEqual(self.cap(with_fields, "additionalContext"), 50,
                         "scope: a row that names its field does not cap it, so the case below proves nothing")
        without_fields = [hook_row("fixture-no-fields", 50, None, enforced=True, verified=True)]
        self.assertIsNone(self.cap(without_fields, "additionalContext"),
                          "field_cap caps a field from a row with no fields list")

    def test_control_fixture_row_reads_through_limit(self):
        module = self.reader([hook_row("fixture-cap-50", 50, ["additionalContext"], enforced=True, verified=True)])
        self.assertEqual(module.limit("fixture-cap-50"), 50,
                         "limit() does not read the fixture row, so the field_cap cases above prove nothing")


# The owner's darwin CPU row (B1 a, 18:02 CST Dec 3 2026): the load per CPU for this Mac, read through platform_limit.
CPU_ROW = {"id": "load-per-cpu-darwin", "value": 4.0, "unit": "load per CPU", "imposer": "owner", "owner_picked": True,
           "source": "owner, B1 a, 18:02 CST Dec 3 2026: the 5-minute load per CPU", "date": "2026-12-03",
           "source_kind": "owner-ruling", "platform": "darwin"}
# The darwin Full row beside CPU_ROW: the owner's 8.0, also a load per CPU.
CPU_FULL_ROW = dict(CPU_ROW, id="load-per-cpu-full-darwin", value=8.0,
                    source="owner, 23:48 CST Dec 9 2026: the full load per CPU")
# The win32 Busy row: a busy share, 0 to 1, read on win32 (guard_load_brake._cpu_row). hooks/limits.json has no win32 row,
# so this fixture's source is an outside doc, not a ruling.
WIN_CPU_ROW = kind_row("load-per-cpu-win32", "outside-doc", DOC_SOURCE, value=0.8, unit="busy share, 0 to 1", platform="win32")


class PlatformRowTest(ReaderCase):
    """The row's platform field: when a row has one, it is a non-empty text naming a platform. A win32 CPU row whose value
    is above 1, or whose unit is not 'busy share, 0 to 1', is refused. The valid pair is accepted first (scope), then each
    broken row is refused with a LimitsError that names the field or the row."""

    def test_row_with_an_empty_platform_is_refused_and_named(self):
        self.assert_refuses([dict(CPU_ROW, platform="")], "load-per-cpu-darwin", "platform")

    def test_row_with_a_platform_that_is_not_text_is_refused_and_named(self):
        self.assert_refuses([dict(CPU_ROW, platform=5)], "load-per-cpu-darwin", "platform")

    def test_control_darwin_platform_row_is_accepted(self):
        self.assertIsNone(self.refusal([OUTSIDER, OWNER, CPU_ROW, CPU_FULL_ROW]),
                          "rows() refuses the darwin CPU rows 4.0 and 8.0, so the refusals above prove nothing")

    def test_win32_busy_row_above_one_is_refused_and_named(self):
        self.assert_refuses([dict(WIN_CPU_ROW, value=4.0)], "load-per-cpu-win32", "busy share, 0 to 1")

    def test_win32_full_row_above_one_is_refused_and_named(self):
        self.assert_refuses([dict(WIN_CPU_ROW, id="load-per-cpu-full-win32", value=80)], "load-per-cpu-full-win32",
                            "busy share, 0 to 1")

    def test_win32_row_with_a_load_per_cpu_unit_is_refused_and_named(self):
        self.assert_refuses([dict(WIN_CPU_ROW, unit="load per CPU")], "load-per-cpu-win32", "busy share, 0 to 1")

    def test_control_win32_busy_share_row_is_accepted(self):
        self.assertIsNone(self.refusal([OUTSIDER, OWNER, WIN_CPU_ROW]),
                          "rows() refuses the win32 busy share row 0.8, so the refusals above prove nothing")


class PlatformLimitTest(ReaderCase):
    """platform_limit(base, platform): the limit of the row whose id is base-platform and whose platform field names
    that platform, or None. The darwin CPU row gives no limit on linux or win32, so no CPU there is judged."""

    def test_control_darwin_row_gives_its_limit_on_darwin(self):
        module = self.reader([OUTSIDER, OWNER, CPU_ROW])
        self.assertEqual(module.platform_limit("load-per-cpu", "darwin"), 4.0,
                         "platform_limit does not give the darwin row's limit on darwin, so the cases below prove nothing")

    def test_darwin_row_gives_no_limit_on_linux(self):
        module = self.reader([OUTSIDER, OWNER, CPU_ROW])
        self.assertEqual(module.platform_limit("load-per-cpu", "darwin"), 4.0,
                         "scope: the darwin row gives no limit on darwin, so the linux case below proves nothing")
        self.assertIsNone(module.platform_limit("load-per-cpu", "linux"),
                          "platform_limit gives the darwin row's limit on linux: a linux machine would judge its CPU")

    def test_darwin_row_gives_no_limit_on_win32(self):
        module = self.reader([OUTSIDER, OWNER, CPU_ROW])
        self.assertEqual(module.platform_limit("load-per-cpu", "darwin"), 4.0,
                         "scope: the darwin row gives no limit on darwin, so the win32 case below proves nothing")
        self.assertIsNone(module.platform_limit("load-per-cpu", "win32"),
                          "platform_limit gives the darwin row's limit on win32: a Windows machine would judge its CPU")

    def test_shipped_mode_factors_read_on_darwin_and_give_no_limit_on_linux(self):
        """The two mode factors of hooks/limits.json (MODE_FACTORS) are darwin rows: platform_limit gives each factor on darwin,
        and none on linux, so a machine with no CPU row has no mode limit."""
        with open(MAIN_LIMITS_JSON, encoding="utf-8") as handle:
            module = self.reader(json.load(handle)["rows"])
        for row_id, factor in sorted(MODE_FACTORS.items()):
            base = row_id[:-len("-darwin")]
            with self.subTest(row=row_id):
                self.assertEqual(module.platform_limit(base, "darwin"), factor,
                                 "platform_limit(%r, 'darwin') is not the row's factor %r" % (base, factor))
                self.assertIsNone(module.platform_limit(base, "linux"),
                                  "platform_limit(%r, 'linux') gives a mode factor: a linux machine would judge by a mode" % base)


# The brake modes' factors (owner, 16:08 CST Dec 10 2026, own-1089-modes-third-less-quarter-more): light allows a third less load
# than normal and turbo a quarter more. Each is a factor of the darwin Busy and Full limits (hooks/guard_load_brake.py).
MODE_FACTORS = {"load-per-cpu-light-factor-darwin": 2 / 3, "load-per-cpu-turbo-factor-darwin": 1.25}
MODE_FACTOR_CITES = {
    "load-per-cpu-light-factor-darwin": ("16:08 CST Dec 10", "a third less"),
    "load-per-cpu-turbo-factor-darwin": ("16:08 CST Dec 10", "a quarter more"),
}


# The owner rows below, with their expected values. The mail bounds (hooks/mail.py) and the local_time hook timeout
# (settings.json) are read from their rows; the session-start cut is a shell literal pinned to its row (SessionStartCutTest).
OWNER_ROWS = {"local-time-hook-timeout": 600, "mail-fetch-seconds": 10, "mail-grep-seconds": 5, "mail-log-seconds": 5,
              "mail-remote-seconds": 10, "session-start-body-cut-chars": 400, "memory-busy": 80.0, "memory-full": 90.0,
              **MODE_FACTORS}
# The owner's words each row's source must cite. local_time: the page save that settled Q122 (20:12 CST Dec 7, 2026) and the
# earlier typed approval (13:56 CST Dec 7). Session-start cut: "add it" (15:22 CST Dec 8) and "approved" (Dec 9). Each quote is kept whole, typos included.
OWNER_SOURCE_CITES = {
    "local-time-hook-timeout": ("20:12 CST Dec 7", "i think i told windows alrdy to raise it to 600s for now",
                                "13:56 CST Dec 7", "approved raise it to 60"),
    "session-start-body-cut-chars": ("15:22 CST Dec 8", "add it", "Dec 9 2026", "approved"),
    "memory-busy": ("16:41 CST Dec 10", "80%"),
    "memory-full": ("16:41 CST Dec 10", "90%"),
    **MODE_FACTOR_CITES,
}


class OwnerRowsTest(ReaderCase):
    def test_mail_and_local_time_rows_are_owner_rulings_with_their_values(self):
        with open(MAIN_LIMITS_JSON, encoding="utf-8") as handle:
            main_rows = json.load(handle)["rows"]
        by_id = {row.get("id"): row for row in main_rows}
        for row_id, value in sorted(OWNER_ROWS.items()):
            with self.subTest(row=row_id):
                if row_id not in by_id:
                    self.fail("scope: hooks/limits.json has no %s row, so its number is not read from a row" % row_id)
                row = by_id[row_id]
                self.assertEqual(row.get("source_kind"), "owner-ruling",
                                 "row '%s' carries kind %r, not owner-ruling" % (row_id, row.get("source_kind")))
                self.assertIs(row.get("owner_picked"), True, "row '%s' is not owner_picked: true" % row_id)
                self.assertEqual(row.get("value"), value, "row '%s' holds %r, not %r" % (row_id, row.get("value"), value))
        for row_id, cites in sorted(OWNER_SOURCE_CITES.items()):
            if row_id not in by_id:
                continue  # the loop above names the missing row
            source = by_id[row_id].get("source") or ""
            for cite in cites:
                with self.subTest(row=row_id, cite=cite):
                    self.assertIn(cite, source, "row '%s' source does not cite %r" % (row_id, cite))


class SessionStartCutTest(unittest.TestCase):
    """hooks/session_start.sh does not read hooks/limits.json, so the literal of its one live `cut -c1-N` on mr_body and the row are
    pinned to each other. A later line that shortens mr_body another way (a substring, say) is outside this pin."""

    def test_the_shell_cut_literal_equals_its_row(self):
        with open(MAIN_LIMITS_JSON, encoding="utf-8") as handle:
            by_id = {row.get("id"): row for row in json.load(handle)["rows"]}
        self.assertIn("session-start-body-cut-chars", by_id,
                      "scope: hooks/limits.json has no session-start-body-cut-chars row, so the shell cut is not pinned to one")
        with open(os.path.join(HERE, "session_start.sh"), encoding="utf-8") as handle:
            live = [line for line in handle.read().splitlines() if "cut -c1-" in line and not line.lstrip().startswith("#")]
        lines = [line for line in live if 'mr_body=$(printf' in line]
        self.assertEqual(len(live), 1, "scope: expected one live (not commented) `cut -c1-N` in hooks/session_start.sh, found %d" % len(live))
        self.assertEqual(len(lines), 1, "scope: expected the one live cut to be the `mr_body=$(printf ... cut -c1-N)` line, found %d" % len(lines))
        literal = lines[0].split("cut -c1-")[1].split(")")[0]
        self.assertTrue(lines[0].count("cut -c1-") == 1 and lines[0].rstrip().endswith("cut -c1-%s)" % literal),
                        "the mr_body line holds a second cut or a statement after the cut, so its literal is not the effective one: %s"
                        % lines[0].strip())
        self.assertEqual(literal, str(by_id["session-start-body-cut-chars"]["value"]),
                         "hooks/session_start.sh cuts at %s, the row session-start-body-cut-chars holds %r"
                         % (literal, by_id["session-start-body-cut-chars"]["value"]))


class LiveFileTest(unittest.TestCase):
    """field_cap on the real hooks/limits.json: the plain stdout of a hook has a verified cap of 10,000 characters."""

    def test_plain_stdout_is_capped_at_10000(self):
        spec = importlib.util.spec_from_file_location("limits_live", LIMITS_PY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.field_cap("additionalContext"), 10000,
                         "scope: the live limits.json does not cap additionalContext at 10,000, so the stdout check below proves nothing")
        stdout_cap = module.field_cap("stdout")
        self.assertEqual(stdout_cap, 10000,
                         "field_cap('stdout') on the live limits.json is %r, not 10000: no enforced, verified row names stdout" % (stdout_cap,))


class MemoryFallbackPointsTest(unittest.TestCase):
    """The shipped memory points the brake judges by when hooks/limits.json cannot be read (guard_load_brake.MEMORY_FALLBACK_POINTS)
    equal the two limits rows, so an edit of one without the other fails here."""

    def test_fallback_points_equal_the_memory_limits_rows(self):
        import guard_load_brake  # beside this file: the hooks folder is on sys.path when the file runs
        with open(MAIN_LIMITS_JSON, encoding="utf-8") as handle:
            by_id = {row.get("id"): row for row in json.load(handle)["rows"]}
        fallback = guard_load_brake.MEMORY_FALLBACK_POINTS
        self.assertEqual(set(fallback), {guard_load_brake.MEMORY_BUSY_ROW, guard_load_brake.MEMORY_FULL_ROW},
                         "MEMORY_FALLBACK_POINTS names rows %s, not the busy and full memory rows" % sorted(fallback))
        for row_id, point in sorted(fallback.items()):
            with self.subTest(row=row_id):
                if row_id not in by_id:
                    self.fail("scope: hooks/limits.json has no %s row, so the fallback point is not pinned to one" % row_id)
                self.assertEqual(float(by_id[row_id].get("value")), point,
                                 "fallback point %r for %s differs from the row's value %r in hooks/limits.json"
                                 % (point, row_id, by_id[row_id].get("value")))


class BrakeModeCloudTest(unittest.TestCase):
    """guard_load_brake.brake_mode in a cloud session (CLAUDE_CODE_REMOTE "true"): a light or turbo file reads normal and the file is
    never opened. Each case has a control: the same file outside a cloud session reads its mode and is opened."""

    def check_mode(self, mode):
        import guard_load_brake  # beside this file: the hooks folder is on sys.path when the file runs
        config = tempfile.mkdtemp(prefix="brake_mode_", dir=RUN_DIR)
        os.makedirs(os.path.join(config, "state"))
        path = os.path.abspath(os.path.join(config, "state", "brake-mode.json"))
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"mode": mode, "until": None}, handle)
        real_open = open
        opened = []

        def counting_open(file, *args, **kwargs):
            opened.append(os.path.abspath(str(file)))
            return real_open(file, *args, **kwargs)

        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}), \
                unittest.mock.patch.object(guard_load_brake, "open", counting_open, create=True):
            os.environ.pop("CLAUDE_CODE_REMOTE", None)
            local = guard_load_brake.brake_mode()
            local_opened = list(opened)
            del opened[:]
            os.environ["CLAUDE_CODE_REMOTE"] = "true"
            cloud = guard_load_brake.brake_mode()
            cloud_opened = list(opened)
        self.assertEqual(local, mode, "control: outside a cloud session the %s file reads %r, so the case reads the file" % (mode, local))
        self.assertIn(path, local_opened, "control: outside a cloud session the brake did not open the mode file, so the open count proves nothing")
        self.assertEqual(cloud, guard_load_brake.MODE_NORMAL, "a cloud session read a %s file as %r, not normal" % (mode, cloud))
        self.assertNotIn(path, cloud_opened, "a cloud session opened the %s mode file" % mode)

    def test_a_cloud_session_reads_a_light_file_as_normal_and_never_opens_it(self):
        self.check_mode("light")

    def test_a_cloud_session_reads_a_turbo_file_as_normal_and_never_opens_it(self):
        self.check_mode("turbo")


# The mode file: {"mode", "until", "id", "at"}. The session board's mod writes it itself (mods/session-board/hooks/register.mjs,
# writeMode), with toISOString, so its times end in Z. The owner's typed `brake <mode>` line writes it through override.grant_mode, with
# +00:00. until is that isoformat, or null. The reader and the session board's copy both read it at READ_AT, a fixed instant, so no case reads the clock.
MOD_ID = "aaaaaaaa-1111-2222-3333-444444444444"
READ_AT = datetime(2027, 1, 15, 8, 0, tzinfo=timezone.utc)
UNTIL_LATER = (READ_AT + timedelta(hours=1)).isoformat()
UNTIL_SAME = READ_AT.isoformat()  # the read instant itself: the mode has ended
UNTIL_1MS_AFTER = (READ_AT + timedelta(milliseconds=1)).isoformat()
UNTIL_1S_BEFORE = (READ_AT - timedelta(seconds=1)).isoformat()
NOW_MS = int(READ_AT.timestamp() * 1000)  # READ_AT in the copy's clock, epoch milliseconds
# The session board's copy of the reader, the typed line and the CPU lines (mods/session-board/hooks/lib.mjs).
MJS_LIB = os.path.join(HERE, "..", "mods", "session-board", "hooks", "lib.mjs")
NODE = shutil.which("node") or "node"


def mode_file_text(payload):
    """The mode file's text: a dict as /brake load writes it (JSON), or a str as given (a file that is not JSON)."""
    return payload if isinstance(payload, str) else json.dumps(payload)


def mode_file_then(payload, read):
    """Run read() with a config folder whose mode file holds `payload` (see mode_file_text)."""
    config = tempfile.mkdtemp(prefix="brake_mode_", dir=RUN_DIR)
    os.makedirs(os.path.join(config, "state"))
    with open(os.path.join(config, "state", "brake-mode.json"), "w", encoding="utf-8") as handle:
        handle.write(mode_file_text(payload))
    with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
        os.environ.pop("CLAUDE_CODE_REMOTE", None)
        return read()


def copy_reads(expr, data):
    """The JSON value of the JS expression `expr`, run in one node start with `lib` (the exports of lib.mjs) and `data` (the JSON here)."""
    script = "const lib = await import(%s);\nconst data = %s;\nprocess.stdout.write(JSON.stringify(%s));" % (
        json.dumps(pathlib.Path(MJS_LIB).resolve().as_uri()), json.dumps(data), expr)
    # The script goes in a file, not an argument: `data` can hold all of hooks/limits.json, over the 32,767-character
    # command-line limit on Windows.
    folder = tempfile.mkdtemp(prefix="copy_reads_", dir=RUN_DIR)
    path = os.path.join(folder, "read.mjs")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(script)
    done = subprocess.run([NODE, path], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        raise AssertionError("the session board's copy did not run: %s" % done.stderr.strip()[:300])
    return json.loads(done.stdout)


class BrakeModeFileTest(unittest.TestCase):
    """guard_load_brake.brake_mode reads the file /brake load writes. Each case has a control: the same reader on a file whose
    mode it must read as live turbo, so a normal result is the reader's reading of the file and not a file it never opened."""

    def test_a_mode_file_reads_the_same_in_the_reader_and_in_the_session_board_copy(self):
        import guard_load_brake  # beside this file: the hooks folder is on sys.path when the file runs
        import override
        # Each probe names the reading it must give, and both sides are checked against it, so a drift on either side fails its probe.
        probes = [  # (label, mode file, the reading it must give)
            ("control: live turbo, until a later instant", {"mode": "turbo", "until": UNTIL_LATER}, "turbo"),
            ("live turbo, until with a Z", {"mode": "turbo", "until": "2027-01-15T09:00:00.000Z"}, "turbo"),
            ("turbo, until absent", {"mode": "turbo"}, "turbo"),
            ("turbo, until null", {"mode": "turbo", "until": None}, "turbo"),
            ("turbo, until 1 ms after the read instant", {"mode": "turbo", "until": UNTIL_1MS_AFTER}, "turbo"),
            ("turbo, until the read instant", {"mode": "turbo", "until": UNTIL_SAME}, "normal"),
            ("turbo, until 1 s before the read instant", {"mode": "turbo", "until": UNTIL_1S_BEFORE}, "normal"),
            ("turbo, until a number", {"mode": "turbo", "until": 5}, "normal"),
            ("turbo, until text that is no time", {"mode": "turbo", "until": "not a time"}, "normal"),
            ("light, until null", {"mode": "light", "until": None}, "light"),
            ("normal", {"mode": "normal", "until": None}, "normal"),
            ("mode Turbo", {"mode": "Turbo", "until": None}, "normal"),
            ("mode fast", {"mode": "fast", "until": None}, "normal"),
            ("mode empty", {"mode": "", "until": None}, "normal"),
            ("a file that is not JSON", "{not json", "normal"),
            ("a file that is a list", "[]", "normal"),
        ]
        mine = [mode_file_then(payload, lambda: guard_load_brake.brake_mode(READ_AT)) for _, payload, _ in probes]
        theirs = copy_reads("data.files.map(f => lib.modeInForce(f.text, f.now).mode)",
                            {"files": [{"text": mode_file_text(payload), "now": NOW_MS} for _, payload, _ in probes]})
        for (label, _, want), got_mine, got_theirs in zip(probes, mine, theirs):
            with self.subTest(probe=label):
                self.assertEqual(got_mine, want, "the reader reads %r, not %r" % (got_mine, want))
                self.assertEqual(got_theirs, want, "the session board's copy reads %r, not %r" % (got_theirs, want))
        # The typed line (BRAKE_LOAD in the copy, BRAKE_LINE in override.py): the mode each word gives, or none.
        words = [("light", "light"), ("normal", "normal"), ("turbo", "turbo"), ("Turbo", "turbo"), ("fast", None),
                 ("turbo 8h", "turbo"), ("light 30m", "light"), ("normal 2h", "normal"), ("turbo 0h", None)]
        typed_mine = []
        for word, _ in words:
            found = override.BRAKE_LINE.fullmatch("brake " + word)
            typed_mine.append(found.group(1).lower() if found else None)
        typed_theirs = copy_reads("data.words.map(w => { const p = lib.parseLoad(w); return p ? p.mode : null })",
                                  {"words": [word for word, _ in words]})
        for (word, want), got_mine, got_theirs in zip(words, typed_mine, typed_theirs):
            with self.subTest(typed_line=word):
                self.assertEqual(got_mine, want, "the typed line gives %r for %r, not %r" % (got_mine, word, want))
                self.assertEqual(got_theirs, want, "the session board's typed line gives %r for %r, not %r" % (got_theirs, word, want))
        # The modes each side lists: override.BRAKE_MODES, the list the reader takes, and the session board's copy (lib.mjs). A mode in one
        # list only fails here, since no probe above names it. `?? null` makes a missing export a value, not a crash.
        modes_theirs = copy_reads("lib.BRAKE_MODES ?? null", {})
        self.assertEqual(modes_theirs, list(override.BRAKE_MODES),
                         "the session board lists the modes %r, override.py lists %r" % (modes_theirs, list(override.BRAKE_MODES)))

    def test_the_cpu_limit_of_each_mode_is_the_same_in_the_reader_and_in_the_session_board_copy(self):
        import guard_load_brake  # beside this file: the hooks folder is on sys.path when the file runs
        normal = {"mode": "normal", "until": None, "id": MOD_ID, "at": "2027-01-15T08:00:00.000Z"}
        turbo = dict(normal, mode="turbo")
        normal_limit = guard_load_brake.limits.platform_limit(guard_load_brake.CPU_LIMIT_BASE, "darwin")
        self.assertEqual(mode_file_then(turbo, lambda: guard_load_brake.brake_mode(READ_AT)), "turbo",
                         "control: a turbo file with no until reads turbo")
        self.assertEqual(mode_file_then(normal, lambda: guard_load_brake.brake_mode(READ_AT)), guard_load_brake.MODE_NORMAL,
                         "a normal file does not read normal")
        self.assertEqual(mode_file_then(normal, lambda: guard_load_brake.cpu_limit("darwin")), normal_limit,
                         "a normal file judges the CPU at a limit other than the normal one (%r)" % normal_limit)
        # The CPU lines of each mode: the reader's limits, from a file in that mode, against the copy's lines for that mode.
        modes = ["normal", "light", "turbo", "Turbo", "fast"]
        with open(MAIN_LIMITS_JSON, encoding="utf-8") as handle:
            limits_text = handle.read()
        lines = copy_reads("data.modes.map(m => lib.cpuLines(data.limits, m))", {"limits": limits_text, "modes": modes})
        for mode, line in zip(modes, lines):
            with self.subTest(mode=mode):
                found = re.search(r"busy at ([0-9.]+), full at ([0-9.]+) load per CPU", line)
                self.assertIsNotNone(found, "the copy gave no Mac CPU lines in mode %r: %r" % (mode, line))
                payload = {"mode": mode, "until": None, "id": MOD_ID, "at": "2027-01-15T08:00:00.000Z"}
                busy = mode_file_then(payload, lambda: guard_load_brake.cpu_limit("darwin"))
                full = mode_file_then(payload, lambda: guard_load_brake.cpu_full_limit("darwin"))
                self.assertAlmostEqual(float(found.group(1)), busy, delta=0.005,
                                       msg="the copy's busy line in mode %r is not the reader's busy limit" % mode)
                self.assertAlmostEqual(float(found.group(2)), full, delta=0.005,
                                       msg="the copy's full line in mode %r is not the reader's full limit" % mode)


class SessionEndBudgetRowsTest(ReaderCase):
    """The SessionEnd sweep's exit margin and least useful sweep are rows in the real limits.json, and a hook budget
    is a base row less a reserve row, with the base named by the caller. The real module is loaded from its file."""

    NEW_ROWS = ("session-end-exit-margin", "session-end-min-useful-sweep")

    def real_module(self):
        self.require_reader()
        spec = importlib.util.spec_from_file_location("limits_real", LIMITS_PY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_the_real_file_holds_the_two_session_end_rows(self):
        ids = {row["id"] for row in self.real_module().rows()}
        missing = [row_id for row_id in self.NEW_ROWS if row_id not in ids]
        self.assertEqual(missing, [], "limits.json has no row for %s" % ", ".join(missing))

    def test_hook_budget_takes_its_base_row_as_an_argument(self):
        import inspect
        module = self.real_module()
        params = inspect.signature(module.hook_budget).parameters
        self.assertGreaterEqual(len(params), 2,
                                "hook_budget takes %d argument(s), so its base row cannot be named: the SessionEnd "
                                "budget would read command-hook-timeout" % len(params))
        base, reserve = "session-end-hook-timeout-most", "session-end-exit-margin"
        want = float(module.limit(base)) - float(module.limit(reserve))
        self.assertAlmostEqual(module.hook_budget(reserve, base), want,
                               msg="hook_budget(reserve, base) is not the base row less the reserve row")


if __name__ == "__main__":
    unittest.main()
