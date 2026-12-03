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
- The reader reads limits.json beside its own file. Each case copies limits.py and a fixture limits.json into
  a run folder and loads the copy, so the real file is never read. LiveFileTest is the one case that reads the
  real file: it checks the plain stdout cap on it.
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)

LIMITS_PY = os.path.join(HERE, "limits.py")
RUN_DIR = _test_temp.run_folder()

OUTSIDER = {"id": "read-tool-tokens", "value": 25000, "unit": "tokens", "imposer": "Claude Code Read tool",
            "source": "https://example.invalid/read-tool", "date": "2026-11-01"}
OWNER = {"id": "review-rounds", "value": 3, "unit": "rounds", "imposer": "owner", "owner_picked": True,
         "source": "owner, fixture", "date": "2026-12-02"}


def without(row, field):
    out = dict(row)
    del out[field]
    return out


def hook_row(row_id, value, fields, **flags):
    """A valid row that names `fields` (None: no fields list). `flags` sets enforced and verified."""
    row = {"id": row_id, "value": value, "unit": "chars", "imposer": "Claude Code hooks",
           "source": "https://example.invalid/hook-field", "date": "2026-12-02"}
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
    def owner_naming(self, imposer):
        """The owner row with its imposer set to `imposer` and no owner_picked."""
        return without(dict(OWNER, imposer=imposer), "owner_picked")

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


if __name__ == "__main__":
    unittest.main()
