#!/usr/bin/env python3
"""The review row: how many rounds a change owes, read from the model record (decision agent-model-cap, "The review rows").

merge.review_state reads the one review row through hooks/guard.py's pointer checkout, the way review_round_model reads the round rows.
A changed row changes the verdict with no code edit. Each case points the guard's pointer checkout at a temp checkout whose record it
names, and first proves that the round-row reader reads that checkout (scope before verdict). Run: python3 merge/test_review_policy.py
"""
import contextlib, os, sys, tempfile, unittest, unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the review record's one home: record_text, record_verdict, fix_state, REVIEW_FIX_PASS
import merge  # noqa: E402
sys.path.append(os.path.join(os.path.dirname(HERE), "hooks"))  # append: no hook module shadows one this suite imports
import guard as hook_guard  # noqa: E402  the pointer checkout and the round rows (hooks/guard.py)
sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))  # append: no lint module shadows one this suite imports
import layout  # noqa: E402  where each kind of record lives (lint/layout.py)

REPO = tm.REPO_ROOT
RECORD_FOLDER = layout.layout()["kinds"]["decisions"]["path"].strip("/").split("/")
RECORD_NAME = hook_guard.ROLE_TABLE_FILE
ROUND_HEADER = "| Role | Round | Model | Effort |"
MARK_ROLE, MARK_ROUND = "reviewer", "2"  # the round row a temp checkout marks; its effort is read from the shipped record
MARK_MODEL = "haiku"  # the shipped record names sonnet, so a read that gives haiku came from the temp checkout
POLICY_HEADER = "| Rounds owed after a pass | Last round | Net value owed after a failed last round |"
POLICY_SEPARATOR = "|---|---|---|"
COLUMN = {"owed": 0, "last": 1, "net": 2}  # the index of each cell of the review row
# The shipped review row: rounds owed after a pass, last round, net value owed after a failed last round. Every change reads it.
SHIPPED_ROWS = (("1", "3", "yes"),)
# (rounds as P and F letters, fix check as P, F or None, net value, the state the policy gives). A failed final round is open until its
# net value is zero or positive, for every change. A negative net value stays open, and nothing lifts it (rule roles-review-cap-three; record
# hold-unsafe-after-round-3).
MATRIX = (
    ("", None, "not owed", "open"),
    ("P", None, "not owed", "done"),
    ("F", None, "not owed", "open"),
    ("FP", None, "not owed", "done"),
    ("FF", None, "not owed", "open"),
    ("FFP", None, "not owed", "done"),
    ("FFF", None, "not owed", "open"),
    ("FFF", None, "zero", "done"),
    ("FFF", None, "positive", "done"),
    ("FFF", None, "negative", "open"),
    ("F", "P", "not owed", "done"),
    ("FF", "F", "not owed", "open"),
    ("FFF", "P", "not owed", "done"),
)


def round_lines(letters):
    """The round lines of a record for a string of P and F, one letter per round."""
    return tuple("Round %d: reviewer, %s, %s" % (i, "opus" if i == 3 else "sonnet", "PASS" if c == "P" else "FAIL")
                 for i, c in enumerate(letters, 1))


def record_path(root):
    return os.path.join(root, *RECORD_FOLDER, RECORD_NAME)


def shipped_text():
    with open(record_path(REPO), encoding="utf-8") as handle:
        return handle.read()


def table_span(lines, header):
    """-> (start, end) of the table under `header`: its header line through its last row, or None when no line is `header`."""
    if header not in lines:
        return None
    start = lines.index(header)
    end = start + 2  # the header and its separator
    while end < len(lines) and lines[end].lstrip().startswith("|"):
        end += 1
    return start, end


def policy_rows_of(text):
    """The cells of each review row in `text`, or None when the text holds no review row table."""
    lines = text.split("\n")
    span = table_span(lines, POLICY_HEADER)
    if span is None:
        return None
    return [tuple(cell.strip() for cell in line.strip().strip("|").split("|")) for line in lines[span[0] + 2:span[1]]]


def with_policy(text, rows):
    """`text` with its review row table set to `rows`: replaced in place, or added after the round table when it has none."""
    lines = text.split("\n")
    block = [POLICY_HEADER, POLICY_SEPARATOR] + ["| %s |" % " | ".join(row) for row in rows]
    span = table_span(lines, POLICY_HEADER)
    if span:
        lines[span[0]:span[1]] = block
    else:
        at = table_span(lines, ROUND_HEADER)[1]
        lines[at:at] = [""] + block
    return "\n".join(lines)


def round_row_line(text, role, rnd):
    """The line of the round row of `role` at round `rnd` in the record `text`, or None when no line of it is that row."""
    for line in text.split("\n"):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.strip().startswith("|") and cells[:2] == [role, rnd]:
            return line.strip()
    return None


def checkout(rows=SHIPPED_ROWS):
    """A temp checkout whose record is the shipped record, its round-two row marked and its review row table set to `rows`.
    -> the checkout's root, in this run's folder."""
    text = shipped_text()
    row = round_row_line(text, MARK_ROLE, MARK_ROUND)
    assert row is not None, f"{RECORD_NAME} holds no {MARK_ROLE} round {MARK_ROUND} row, so the round-row marker has no row to change"
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    marked = "| %s |" % " | ".join(cells[:2] + [MARK_MODEL] + cells[3:])
    text = with_policy(text.replace(row, marked), rows)
    root = tempfile.mkdtemp(dir=tm.run_folder())
    os.makedirs(os.path.dirname(record_path(root)))
    with open(record_path(root), "w", encoding="utf-8") as handle:
        handle.write(text)
    return root


def with_cell(column, value, rows=SHIPPED_ROWS):
    """`rows` with one cell of the review row set to `value`; column is "owed", "last" or "net"."""
    def cell(row):
        cells = list(row)
        cells[COLUMN[column]] = value
        return tuple(cells)
    return tuple(cell(row) for row in rows)


@contextlib.contextmanager
def pointed_at(root):
    """The guard's pointer checkout is `root` in the block, so the round rows and the review row come from its record."""
    with unittest.mock.patch.object(hook_guard, "pointer_checkout", return_value=root):
        yield


def assert_reader_reads(test, root):
    """Scope before verdict: the round-row reader reads the record at `root`. That record's round two row is the marker."""
    with pointed_at(root):
        test.assertEqual(merge.review_round_model(2), "haiku",
                         "the round-row reader does not read the pointer checkout's record, so a verdict read here proves nothing")


def state_of(test, root, letters, fix=None, net="not owed"):
    """-> (state, why) of a change with the rounds `letters`, a fix check `fix` (P, F or None) and the net value `net`, read through the
    pointer checkout at `root`."""
    rounds = round_lines(letters)
    with pointed_at(root):
        if fix is None:
            return tm.record_verdict(test, tm.record_text(rounds=rounds, net=net))
        return tm.fix_state(test, tm.REVIEW_FIX_PASS if fix == "P" else tm.REVIEW_FIX_FAIL, rounds=rounds, net=net)


class ShippedReviewRow(unittest.TestCase):
    """Case 1: the shipped record holds the one review row the policy states, and review_state gives the policy's verdict for every round
    combination, a fix check and net value, with a failed final round owing its net value."""

    def test_the_shipped_record_holds_the_review_row_the_policy_states(self):
        rows = policy_rows_of(shipped_text())
        self.assertIsNotNone(rows, f"{RECORD_NAME} holds no review row table, so review_state has no row to read: the rows are not read")
        self.assertEqual(rows, [tuple(row) for row in SHIPPED_ROWS], "the review row of the shipped record is not the policy's row")

    def test_the_shipped_row_gives_the_policy_verdict_for_every_round_fix_and_net_value(self):
        self.assertIsNotNone(policy_rows_of(shipped_text()), f"{RECORD_NAME} holds no review row table, so review_state has no row to read: the rows are not read")
        for letters, fix, net, want in MATRIX:
            with self.subTest(rounds=letters, fix=fix, net=net):
                state, why = state_of(self, REPO, letters, fix, net)
                self.assertEqual(state, want, f"review_state gives {state} for rounds {letters or 'none'}, fix {fix}, net value {net!r}: {why!r}")


class ReviewRowRead(unittest.TestCase):
    """Case 2: a changed review row in a temp checkout's record changes review_state's verdict, with no code edit. Each case first proves
    the round-row reader reads that checkout, then reads the verdict the changed row gives."""

    def test_a_row_owing_two_rounds_after_a_pass_leaves_a_round_one_pass_open(self):
        changed = checkout(with_cell("owed", "2"))
        assert_reader_reads(self, changed)
        state, why = state_of(self, changed, "P")
        self.assertEqual(state, "open", f"a row owing 2 rounds after a pass reads a round 1 PASS as {state}, the row is not read: {why!r}")

    def test_a_row_with_last_round_two_and_no_net_value_closes_a_failed_round_two(self):
        control, changed = checkout(), checkout((("1", "2", "no"),))
        assert_reader_reads(self, control)
        assert_reader_reads(self, changed)
        self.assertEqual(state_of(self, control, "FF")[0], "open", "the shipped row does not hold a failed round 2 open")
        state, why = state_of(self, changed, "FF")
        self.assertEqual(state, "done", f"a row with last round 2 and no net value owed reads a failed round 2 as {state}, the row is not read: {why!r}")

    def test_a_row_with_last_round_one_closes_a_failed_round_one(self):
        control, changed = checkout(), checkout((("1", "1", "no"),))
        assert_reader_reads(self, control)
        assert_reader_reads(self, changed)
        self.assertEqual(state_of(self, control, "F")[0], "open", "the shipped row does not hold a failed round 1 open")
        state, why = state_of(self, changed, "F")
        self.assertEqual(state, "done", f"a row with last round 1 reads a failed round 1 as {state}, the row is not read: {why!r}")

    def test_a_net_value_cell_of_no_closes_a_failed_final_round(self):
        control, changed = checkout(), checkout(with_cell("net", "no"))
        assert_reader_reads(self, control)
        assert_reader_reads(self, changed)
        self.assertEqual(state_of(self, control, "FFF")[0], "open", "the shipped row does not hold a failed final round's unowed net value open")
        state, why = state_of(self, changed, "FFF")
        self.assertEqual(state, "done", f"a row with no net value owed reads a failed final round as {state}, the row is not read: {why!r}")


class ReviewRowFallback(unittest.TestCase):
    """Case 3: a missing or unreadable review row falls back to the built-in rule, which equals the shipped row. Each case reads the
    fallback's verdict for every round combination."""

    def test_a_missing_row_falls_back_to_the_policy_verdict(self):
        missing = checkout(())
        assert_reader_reads(self, missing)
        for letters, fix, net, want in MATRIX:
            with self.subTest(rounds=letters, fix=fix, net=net):
                state, why = state_of(self, missing, letters, fix, net)
                self.assertEqual(state, want, f"a record with no review row gives {state} for rounds {letters or 'none'}, fix {fix}, net value {net!r}, "
                                              f"not the policy's {want}: {why!r}")

    def test_an_unreadable_row_falls_back_to_the_policy_verdict(self):
        for name, unreadable in (("an owed cell that is no number", checkout(with_cell("owed", "two"))),
                                 ("a last round above the cap", checkout(with_cell("last", "4")))):
            assert_reader_reads(self, unreadable)
            for letters, fix, net, want in MATRIX:
                with self.subTest(row=name, rounds=letters, fix=fix, net=net):
                    state, why = state_of(self, unreadable, letters, fix, net)
                    self.assertEqual(state, want, f"{name} gives {state} for rounds {letters or 'none'}, fix {fix}, net value {net!r}, "
                                                  f"not the policy's {want}: {why!r}")

    def test_a_table_with_no_row_or_no_record_falls_back_and_a_one_row_table_is_still_read(self):
        empty = checkout(())
        assert_reader_reads(self, empty)
        no_record = tempfile.mkdtemp(dir=tm.run_folder())
        self.assertIsNone(hook_guard.role_round_table(no_record), "the empty folder holds a record, so the fallback is not what is read here")
        for root in (empty, no_record):
            for letters, fix, net, want in MATRIX:
                with self.subTest(root=os.path.basename(root), rounds=letters, fix=fix, net=net):
                    state, why = state_of(self, root, letters, fix, net)
                    self.assertEqual(state, want, f"with no review row, review_state gives {state} for rounds {letters or 'none'}, fix {fix}, "
                                                  f"net value {net!r}, not the policy's {want}: {why!r}")
        one_row = checkout((("2", "3", "no"),))
        assert_reader_reads(self, one_row)
        state, why = state_of(self, one_row, "P")
        self.assertEqual(state, "open", f"a one-row table owing 2 rounds reads a round 1 PASS as {state}, the row is not read: {why!r}")


class ReviewRowFallbackNoRecord(unittest.TestCase):
    """Case 4: with no readable review row, the verdict comes from the built-in rule alone. The pointer checkout is a folder with no
    record, so the fallback is the only rule read, and every round combination must give the policy's verdict."""

    def test_with_no_readable_record_the_fallback_gives_the_policy_verdict_for_every_round(self):
        no_record = tempfile.mkdtemp(dir=tm.run_folder())
        self.assertIsNone(hook_guard.review_policy_table(no_record), "the empty folder holds a readable review row table, so the fallback is not what is read here")
        for letters, fix, net, want in MATRIX:
            with self.subTest(rounds=letters, fix=fix, net=net):
                state, why = state_of(self, no_record, letters, fix, net)
                self.assertEqual(state, want, f"with no readable record, review_state gives {state} for rounds {letters or 'none'}, fix {fix}, "
                                              f"net value {net!r}, not the policy's {want}: {why!r}")


class ReviewCapTie(unittest.TestCase):
    """The review cap is one number in two files: hooks/guard_review_policy.py's REVIEW_POLICY_CAP bounds the review row, and merge/merge.py's
    REVIEW_LAST_ROUND bounds the rounds (rule roles-review-cap-three). A row may not name a last round the merge tool does not stop at."""

    def test_the_guard_row_cap_is_the_merge_tool_last_round(self):
        self.assertEqual(hook_guard.REVIEW_POLICY_CAP, merge.REVIEW_LAST_ROUND,
                         "hooks/guard_review_policy.py REVIEW_POLICY_CAP and merge/merge.py REVIEW_LAST_ROUND differ, so a row can name a round the merge tool does not stop at")


if __name__ == "__main__":
    unittest.main()
