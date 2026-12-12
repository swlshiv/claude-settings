#!/usr/bin/env python3
"""Cases for hooks/hook_text.py: the one helper that fits a hook message to the cap of its field.

Run: python3 hooks/test_hook_text.py -v

Interface the helper must meet:
- fit(head, items, tail, pointer, field) returns the text to show. The head comes first. Items are kept in order
  from the first. When the text would pass the field's cap, fit keeps the first items that fit, ends the cut list with
  "showing K of N" (K shown, N in all), shows the pointer, and keeps the tail whole. Under the cap the text is unchanged.
- fit(..., printed="") takes the text already printed before it. Its size in UTF-16 units comes off the budget, and a
  cannot-cut fallback counts it too. The cases for it are the PrintedTest ones.
- emit(event, text) prints the text and never cuts it.
- A field's cap comes from hooks/limits.json through hooks/limits.py, which the helper finds beside it. Each case
  copies limits.py, hook_text.py and a fixture limits.json into a run folder, so the live file is never read.
- A field whose row is not enforced is never cut. When the head and tail alone pass the cap, or the limits reader
  fails, the text prints uncut and a note goes to stderr.
"""
import contextlib
import importlib.util
import inspect
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)

HOOK_TEXT_PY = os.path.join(HERE, "hook_text.py")
LIMITS_PY = os.path.join(HERE, "limits.py")
RUN_DIR = _test_temp.run_folder()

EVENT = "SessionStart"
POINTER = "fixture/full-list.md"
HEAD = "Remedy: rerun the check. Override line: type override 15m."
TAIL = "Last words: the summary stays whole."
ITEMS = ["item %03d %s" % (n, "x" * 200) for n in range(1, 101)]  # about 21,000 characters, over the cap
CHARS_ROW = {"id": "fixture-hook-text-chars", "value": 10000, "unit": "chars", "imposer": "Claude Code hooks",
             "source": 'https://example.invalid/hook-text, "a hook\'s additionalContext is capped at 10,000 characters"',
             "date": "2026-12-02", "source_kind": "outside-doc",
             "fields": ["additionalContext"], "enforced": True, "verified": True}
STDOUT_ROW = {"id": "fixture-stdout-chars", "value": 10000, "unit": "chars", "imposer": "Claude Code hooks",
              "source": 'https://example.invalid/stdout, "a hook\'s stdout is capped at 10,000 characters"',
              "date": "2026-12-02", "source_kind": "outside-doc",
              "fields": ["stdout"], "enforced": True, "verified": True}
UNENFORCED_ROW = {"id": "fixture-system-message", "value": 4000, "unit": "chars", "imposer": "Claude Code hooks",
                  "source": 'https://example.invalid/system-message, "systemMessage is capped at 4,000 characters"',
                  "date": "2026-12-02", "source_kind": "outside-doc",
                  "fields": ["systemMessage"], "enforced": False, "verified": False}


def load(name, path):
    """The module at `path`, loaded fresh under `name`."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def units(text):
    """The text's length in UTF-16 units, the count the app uses: an emoji is two."""
    return len(text.encode("utf-16-le")) // 2


class FixtureCase(unittest.TestCase):
    def fixture(self, rows=None, raw=None):
        """A run folder with limits.py, a fixture limits.json (`raw` text, or `rows`), and hook_text.py once it exists."""
        folder = tempfile.mkdtemp(prefix="hook_text_", dir=RUN_DIR)
        self.addCleanup(shutil.rmtree, folder, True)
        shutil.copy(LIMITS_PY, os.path.join(folder, "limits.py"))
        with open(os.path.join(folder, "limits.json"), "w", encoding="utf-8") as handle:
            handle.write(raw if raw is not None else json.dumps({"rows": rows}))
        if os.path.isfile(HOOK_TEXT_PY):
            shutil.copy(HOOK_TEXT_PY, os.path.join(folder, "hook_text.py"))
        return folder

    def hook_text(self, rows=None, raw=None):
        """hook_text.py loaded beside a fixture limits.json. A missing module fails the case by name."""
        if not os.path.isfile(HOOK_TEXT_PY):
            self.fail("hooks/hook_text.py is missing (missing module): the builder writes it")
        folder = self.fixture(rows, raw)
        sys.path.insert(0, folder)
        self.addCleanup(sys.path.remove, folder)
        sys.modules.pop("limits", None)  # hook_text's own `import limits` must find this folder's copy
        self.addCleanup(sys.modules.pop, "limits", None)
        return load("hook_text_fixture", os.path.join(folder, "hook_text.py"))

    def shown(self, module, head, items, tail, field):
        """fit, then emit, with stdout and stderr captured: (the text fit returns, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            text = module.fit(head, items, tail, POINTER, field)
            module.emit(EVENT, text)
        return text, out.getvalue(), err.getvalue()

    def printed(self, module, text):
        """What emit prints for `text`, with stdout captured."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            module.emit(EVENT, text)
        return out.getvalue()


class HookTextTest(FixtureCase):
    def test_text_9999_unchanged(self):
        module = self.hook_text(rows=[CHARS_ROW])
        text = HEAD + "z" * (9999 - len(HEAD))
        self.assertEqual(len(text), 9999, "scope: the fixture text is not 9,999 characters")
        self.assertEqual(module.fit(text, [], "", POINTER, "additionalContext"), text,
                         "fit changes a 9,999-character text, which is under the 10,000 cap")
        self.assertIn(text, self.printed(module, text), "emit does not print a 9,999-character text whole")

    def test_text_10000_unchanged(self):
        module = self.hook_text(rows=[CHARS_ROW])
        last = "z" * (10000 - len(HEAD) - len(TAIL) - 2)  # two "\n" joins make up the rest
        whole = "\n".join([HEAD, last, TAIL])
        self.assertEqual(units(whole), 10000, "scope: the fixture text is not 10,000 UTF-16 units")
        self.assertEqual(module.fit(HEAD, [last], TAIL, POINTER, "additionalContext"), whole,
                         "fit changes a 10,000-unit text, which is at the cap, not over it")

    def test_long_list_keeps_first_items_and_says_n_more(self):
        module = self.hook_text(rows=[CHARS_ROW])
        self.assertGreater(sum(len(item) for item in ITEMS), 10000,
                           "scope: the list is under the cap, so no cut is due")
        text = module.fit(HEAD, ITEMS, TAIL, POINTER, "additionalContext")
        self.assertLessEqual(len(text), 10000, "fit returns more than the 10,000 cap")
        self.assertIn(TAIL, text, "fit does not keep the tail argument whole")
        kept = [n for n, item in enumerate(ITEMS) if item in text]
        self.assertTrue(0 < len(kept) < len(ITEMS), "fit keeps no items, or keeps every item, from a list over the cap")
        self.assertEqual(kept, list(range(len(kept))), "fit does not keep the first items in order")
        # The cut list ends with its total: the line right above the tail says how many are shown, and of how many.
        self.assertNotIn("\n", TAIL, "scope: the tail is one line, so the line above it is the list's last line")
        lines = text.split("\n")
        prefix = "showing %d of %d" % (len(kept), len(ITEMS))
        self.assertIn(TAIL, lines, "fit does not keep the tail argument as a line of its own")
        self.assertTrue(lines[lines.index(TAIL) - 1].startswith(prefix),
                        "fit does not end the cut list with its total: the line above the tail is %r"
                        % lines[lines.index(TAIL) - 1])
        self.assertIn(POINTER, text, "fit does not show the pointer")

    def test_head_first(self):
        module = self.hook_text(rows=[CHARS_ROW])
        short = module.fit(HEAD, ITEMS[:3], TAIL, POINTER, "additionalContext")
        self.assertTrue(short.startswith(HEAD), "fit does not put the head first in a short list")
        cut = module.fit(HEAD, ITEMS, TAIL, POINTER, "additionalContext")
        self.assertNotIn(ITEMS[-1], cut, "scope: the list is not cut, so the head check on it proves nothing")
        self.assertTrue(cut.startswith(HEAD), "fit does not put the head first in a cut list")

    def test_head_and_tail_over_cap_print_uncut_stderr(self):
        module = self.hook_text(rows=[CHARS_ROW])
        head = "Remedy: " + "h" * 6000 + " Override line: type override 15m."
        tail = "Tail: " + "t" * 6000 + " The end."
        self.assertGreater(len(head) + len(tail), 10000,
                           "scope: head and tail fit under the cap, so no uncut print is due")
        _, out, err = self.shown(module, head, [], tail, "additionalContext")
        self.assertIn(head, out, "the head is cut when head and tail alone pass the cap")
        self.assertIn(tail, out, "the tail is cut when head and tail alone pass the cap")
        self.assertTrue(err.strip(), "no stderr note when head and tail alone pass the cap")

    def test_reader_failure_uncut_stderr(self):
        module = self.hook_text(raw="{not json")
        _, out, err = self.shown(module, HEAD, ITEMS, TAIL, "additionalContext")
        self.assertIn(ITEMS[-1], out, "the list is cut when the limits reader fails")
        self.assertIn(TAIL, out, "the tail is cut when the limits reader fails")
        self.assertTrue(err.strip(), "no stderr note when the limits reader fails")

    def test_unenforced_field_uncut(self):
        module = self.hook_text(rows=[CHARS_ROW, UNENFORCED_ROW])
        cut = module.fit(HEAD, ITEMS, TAIL, POINTER, "additionalContext")
        self.assertNotIn(ITEMS[-1], cut,
                         "scope: the enforced field is not cut, so the uncut check below proves nothing")
        uncut = module.fit(HEAD, ITEMS, TAIL, POINTER, "systemMessage")
        self.assertIn(ITEMS[-1], uncut, "fit cuts systemMessage, whose row is not enforced")
        self.assertIn(TAIL, uncut, "fit drops the tail of systemMessage, whose row is not enforced")

    def test_utf16_counts_units(self):
        module = self.hook_text(rows=[CHARS_ROW])
        items = ["\U0001F600" * 1000] * 6  # 6,000 characters, but 12,000 UTF-16 units: an emoji is two
        whole = "\n".join([HEAD] + items + [TAIL])
        self.assertLess(len(whole), 10000, "scope: the text is over the cap in characters, so a character count cuts it too")
        self.assertGreater(units(whole), 10000, "scope: the text is under the cap in UTF-16 units, so no cut is due")
        text = module.fit(HEAD, items, TAIL, POINTER, "additionalContext")
        self.assertLessEqual(units(text), 10000,
                             "fit returns more than 10,000 UTF-16 units: it counts an emoji as one unit")
        self.assertIn(TAIL, text, "fit does not keep the tail argument whole")

    def test_lone_surrogate_notes_stderr(self):
        module = self.hook_text(rows=[CHARS_ROW])
        self.assertGreater(sum(len(item) for item in ITEMS), 10000,
                           "scope: the list is under the cap, so the uncut print proves nothing")
        items = ITEMS[:-1] + [ITEMS[-1] + "\ud800"]  # a lone surrogate: UTF-8 and UTF-16 cannot encode it
        whole = "\n".join([HEAD] + items + [TAIL])
        out, err = io.StringIO(), io.StringIO()
        text, error = None, None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                text = module.fit(HEAD, items, TAIL, POINTER, "additionalContext")
            except Exception as caught:  # reported as a failed assert below, never as a crash of the case
                error = caught
        if error is not None:
            self.fail("fit raises %s on a lone surrogate: %s" % (type(error).__name__, error))
        self.assertEqual(text, whole, "fit does not print a text with a lone surrogate uncut")
        notes = [ln for ln in err.getvalue().splitlines() if ln.strip()]
        self.assertEqual(len(notes), 1, "fit writes %d stderr lines for a lone surrogate, not one note" % len(notes))


class PrintedTest(FixtureCase):
    """fit(..., printed=): the text already printed before this one counts against the cap, in UTF-16 units."""

    def fit_printed(self, module, head, items, tail, field, printed):
        """fit with printed=. A module with no printed keyword fails the case by name, before the call, so no TypeError
        reaches the report."""
        if "printed" not in inspect.signature(module.fit).parameters:
            self.fail("fit takes no printed= keyword, so the cut ignores the text already printed")
        return module.fit(head, items, tail, POINTER, field, printed=printed)

    def test_printed_comes_off_the_budget_in_utf16_units(self):
        module = self.hook_text(rows=[STDOUT_ROW])
        printed = "\U0001F600" * 1500  # 1,500 characters, 3,000 UTF-16 units: an emoji is two
        self.assertEqual(units(printed), 3000, "scope: printed is not 3,000 UTF-16 units")
        self.assertGreater(units("\n".join([HEAD] + ITEMS + [TAIL])), 10000,
                           "scope: the list is under the cap, so no cut is due")
        alone = module.fit(HEAD, ITEMS, TAIL, POINTER, "stdout")
        self.assertLessEqual(units(alone), 10000, "scope: fit without printed is over the cap")
        self.assertFalse(all(item in alone for item in ITEMS), "scope: fit without printed does not cut the list")
        with_printed = self.fit_printed(module, HEAD, ITEMS, TAIL, "stdout", printed)
        self.assertLessEqual(units(printed) + units(with_printed), 10000,
                             "fit with printed= leaves printed plus its text over the 10,000 cap")
        self.assertIn(TAIL, with_printed, "fit with printed= drops the tail")

    def test_fallback_counts_printed(self):
        module = self.hook_text(rows=[STDOUT_ROW])
        head = "Remedy: " + "h" * 4000
        tail = "Tail: " + "t" * 4000  # head and tail: about 8,000 units, under the cap alone
        printed = "p" * 3000  # with printed, head and tail no longer fit the cap with the "more" line
        self.assertLessEqual(units(head) + units(tail) + 100, 10000,
                             "scope: head and tail do not fit the cap without printed, so the control below proves nothing")
        alone_err = io.StringIO()
        with contextlib.redirect_stderr(alone_err):
            alone = module.fit(head, ITEMS, tail, POINTER, "stdout")
        self.assertEqual(alone_err.getvalue(), "", "scope: fit without printed writes a stderr note, so the case proves nothing")
        self.assertNotIn(ITEMS[-1], alone, "scope: fit without printed does not cut the list, so the case proves nothing")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            uncut = self.fit_printed(module, head, ITEMS, tail, "stdout", printed)
        self.assertIn(ITEMS[-1], uncut, "fit with printed= cuts the list when head, tail and printed pass the cap")
        self.assertIn(tail, uncut, "fit with printed= drops the tail when head, tail and printed pass the cap")
        self.assertTrue(err.getvalue().strip(), "fit with printed= writes no stderr note when head, tail and printed pass the cap")


class ShareTest(FixtureCase):
    """fit(..., share=N): this part keeps one share of the room that printed leaves. The room is the cap less printed, in
    UTF-16 units, and a part with share N gets that room divided by N. The head and tail stay whole."""

    def fit_share(self, module, head, items, tail, field, printed, share):
        """fit with share=. A module with no share keyword fails the case by name, before the call."""
        if "share" not in inspect.signature(module.fit).parameters:
            self.fail("fit takes no share= keyword, so the part keeps the whole room, not its share")
        return module.fit(head, items, tail, POINTER, field, printed=printed, share=share)

    def test_share_is_never_over_its_room(self):
        module = self.hook_text(rows=[STDOUT_ROW])
        printed = "p" * 2000  # the room left is 8,000 units
        for share in (2, 3):
            with self.subTest(share=share):
                room = (10000 - units(printed)) // share
                self.assertGreater(units("\n".join([HEAD] + ITEMS + [TAIL])), room,
                                   "scope: the whole text is under the room, so no cut is due")
                text = self.fit_share(module, HEAD, ITEMS, TAIL, "stdout", printed, share)
                self.assertLessEqual(units(text), room,
                                     "fit(share=%d) returns %d units, over its room of %d" % (share, units(text), room))
                self.assertIn(HEAD, text, "fit(share=%d) cuts the head" % share)
                self.assertIn(TAIL, text, "fit(share=%d) drops the tail" % share)
                kept = [n for n, item in enumerate(ITEMS) if item in text]
                self.assertTrue(0 < len(kept) < len(ITEMS), "fit(share=%d) keeps no items, or every item" % share)
                self.assertEqual(kept, list(range(len(kept))), "fit(share=%d) does not keep the first items in order" % share)

    def test_share_uses_its_whole_room(self):
        module = self.hook_text(rows=[STDOUT_ROW])
        printed = "p" * 2000
        for share in (2, 3):
            with self.subTest(share=share):
                room = (10000 - units(printed)) // share
                text = self.fit_share(module, HEAD, ITEMS, TAIL, "stdout", printed, share)
                self.assertFalse(all(item in text for item in ITEMS),
                                 "scope: fit(share=%d) keeps every item, so the room proves nothing" % share)
                # A part given the whole room alone is the same cut: printed = cap - room makes its room exactly `room`.
                whole_room = module.fit(HEAD, ITEMS, TAIL, POINTER, "stdout", printed="p" * (10000 - room))
                self.assertEqual(text, whole_room,
                                 "fit(share=%d) keeps less than its room of %d units: a part given that room alone cuts "
                                 "to another text" % (share, room))


class FixtureControlTest(FixtureCase):
    def test_control_fixture_limits_reads_its_row(self):
        folder = self.fixture(rows=[CHARS_ROW])
        limits = load("limits_fixture", os.path.join(folder, "limits.py"))
        self.assertEqual(limits.limit("fixture-hook-text-chars"), 10000,
                         "limit() does not read the fixture row, so the cases above prove nothing")


if __name__ == "__main__":
    unittest.main()
