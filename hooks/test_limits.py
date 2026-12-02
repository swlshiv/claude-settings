#!/usr/bin/env python3
"""Cases for hooks/limits.py: the one reader of hooks/limits.json, the home of the fixed numbers an outsider
imposes on our runs, or that the owner picked.

Run: python3 hooks/test_limits.py -v

Interface the reader must meet (the outsider fixed numbers decision, step one).
- rows(): the validated rows, in file order, each a dict with id, value, unit, imposer, source and date.
- limit(id): the value of one row. An id with no row raises KeyError.
- A row with no imposer, source or date, or whose imposer names the owner ("owner", "the owner", "Owner's ruling",
  "owner (Shivam)") and has no owner_picked: true, makes rows() raise LimitsError. The message names the id and the
  missing field. A duplicate id makes rows() raise LimitsError that names the id.
- The reader reads limits.json beside its own file. Each case copies limits.py and a fixture limits.json into
  a run folder and loads the copy, so the real file is never read.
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


if __name__ == "__main__":
    unittest.main()
