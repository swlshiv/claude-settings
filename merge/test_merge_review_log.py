#!/usr/bin/env python3
"""Review log parser cases of the merge tool (decision merge-split-by-family): the form review_body prints and parse_review reads back, the
fix check line, and the owner's line that lifts nothing, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_review_log.py
One class: python3 merge/test_merge_review_log.py ReviewRecordForm

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule installs test_merge's model guard,
so a case here cannot start `claude -p`.
"""
import inspect
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    ACCEPT_AT, REVIEW_CI_LINE, REVIEW_FAILED_THREE, REVIEW_FIX_PASS, REVIEW_FOOTER, REVIEW_HEAD, REVIEW_MARKER, REVIEW_OLD_HEAD,
    REVIEW_PASS, body_of, fix_verifier_line, install_model_guard, parse_text, record_state, record_text, review_fn,
)


def setUpModule():
    install_model_guard()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


def body_with_fix(test, rounds, net, fix):
    """review_body for pull request 7 at REVIEW_HEAD, a normal change, with `fix`. A merge.py that takes no fix argument fails here by name."""
    fn = review_fn(test, "review_body")
    if "fix" not in inspect.signature(fn).parameters:
        test.fail("merge.review_body takes no fix argument")
    test.assertNotIn("guard", inspect.signature(fn).parameters, "merge.review_body still takes a guard argument, so it prints the old form")
    return fn(7, REVIEW_HEAD, rounds, net, fix=fix)


class ReviewFixForm(unittest.TestCase):
    """The fix check line (decision hold-unsafe-after-round-3): one optional line after the Round lines and before Net value. parse_review
    returns it as rec["fix"], and refuses a malformed line, a second line, a line before a round, and a reviewed head equal to the record's Head.
    Each refusal sits beside a well-formed sibling that must parse, so the case is red until the parser knows the line."""

    def test_the_fix_line_parses_to_its_four_fields(self):
        rec = parse_text(self, record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(),)))
        self.assertEqual(rec.get("fix"), REVIEW_FIX_PASS, f"the fix line did not parse to its four fields: {rec.get('fix')!r}")

    def test_a_record_with_no_fix_line_has_no_fix(self):
        # control: a record without the line parses as before, and its fix is None
        rec = parse_text(self, record_text(rounds=REVIEW_PASS))
        self.assertIsNone(rec.get("fix"), f"a record with no fix line has fix {rec.get('fix')!r}")

    def test_review_body_without_a_fix_prints_no_fix_line(self):
        # control: the existing call, with no fix, prints no fix line
        body = body_of(self, [(1, "reviewer", "sonnet", "PASS")], "not owed")
        self.assertFalse([l for l in body.splitlines() if l.startswith("Fix check")], f"a body with no fix printed a fix line:\n{body}")

    def test_review_body_prints_the_fix_line_after_the_rounds_and_before_net_value(self):
        body = body_with_fix(self, [(1, "reviewer", "sonnet", "PASS")], "not owed", REVIEW_FIX_PASS)
        self.assertEqual(body.splitlines(), [REVIEW_MARKER, "PR: #7", f"Head: {REVIEW_HEAD}",
                                             "Round 1: reviewer, sonnet, PASS", fix_verifier_line(), "Net value: not owed", REVIEW_CI_LINE])

    def test_the_full_form_with_a_fix_line_round_trips(self):
        # full size: three rounds with design-reviewer lines, then the fix line, and a positive net value
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, PASS", "Round 2: reviewer, sonnet, FAIL",
                  "Round 2: design-reviewer, opus, PASS", "Round 3: reviewer, opus, PASS", "Round 3: design-reviewer, opus, PASS")
        text = record_text(rounds=rounds, net="positive", fix=(fix_verifier_line(),))
        rec = parse_text(self, text)
        self.assertEqual(rec.get("fix"), REVIEW_FIX_PASS, f"the fix line did not parse to its four fields: {rec.get('fix')!r}")
        self.assertEqual(review_fn(self, "review_body")(**rec).splitlines(), text.splitlines())

    def test_a_malformed_fix_line_is_not_a_record(self):
        good = record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(),))
        self.assertEqual(parse_text(self, good).get("fix"), REVIEW_FIX_PASS, "the well-formed fix line did not parse")
        bad_lines = {"verdict PARTIAL": fix_verifier_line(verdict="PARTIAL"), "verdict MAYBE": fix_verifier_line(verdict="MAYBE"),
                     "role design-reviewer": fix_verifier_line(role="design-reviewer"), "a 39-character head": fix_verifier_line(head=REVIEW_OLD_HEAD[:39]),
                     "an upper-case head": fix_verifier_line(head=REVIEW_OLD_HEAD.upper()), "no model": f"Fix check: {REVIEW_OLD_HEAD}, reviewer, PASS"}
        for cause, line in bad_lines.items():
            with self.subTest(cause=cause):
                self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=REVIEW_PASS, fix=(line,))), f"parse_review accepted a fix line with {cause}")

    def test_two_fix_lines_are_not_a_record(self):
        good = record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(),))
        self.assertEqual(parse_text(self, good).get("fix"), REVIEW_FIX_PASS, "the well-formed fix line did not parse")
        self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(), fix_verifier_line(verdict="FAIL")))),
                          "parse_review accepted two fix lines")

    def test_a_fix_line_before_a_round_line_is_not_a_record(self):
        good = record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(),))
        self.assertEqual(parse_text(self, good).get("fix"), REVIEW_FIX_PASS, "the well-formed fix line did not parse")
        self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=(fix_verifier_line(), "Round 1: reviewer, sonnet, PASS"))),
                          "parse_review accepted a fix line before a round line")

    def test_a_fix_line_whose_reviewed_head_is_the_record_head_is_not_a_record(self):
        good = record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(),))
        self.assertEqual(parse_text(self, good).get("fix"), REVIEW_FIX_PASS, "the well-formed fix line did not parse")
        self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(head=REVIEW_HEAD),))),
                          "parse_review accepted a fix line whose reviewed head is the record's Head")

    def test_a_posted_fix_check_naming_haiku_still_parses(self):
        # A record posted before the model rule still parses: parse_review never checks the model. Owner item 444 a (decision pr-review-record)
        # reads a fix check on another model open on every record, and ReviewFixSonnet judges that state.
        # The case sits in the parser's class, so a builder that moves the model check into parse_review fails here.
        haiku = record_text(rounds=REVIEW_PASS, fix=(fix_verifier_line(model="haiku"),))
        self.assertEqual(parse_text(self, haiku).get("fix"), (REVIEW_OLD_HEAD, "reviewer", "haiku", "PASS"), "the posted haiku fix check did not parse")


class ReviewRecordForm(unittest.TestCase):
    """The form: review_body prints a record and parse_review reads it back. The parser accepts the form and refuses what it does not allow."""

    def test_the_form_round_trips_through_the_parser(self):
        text = record_text(rounds=("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, PASS", "Round 2: reviewer, sonnet, PASS"),
                           net="zero")
        rec = parse_text(self, text)
        self.assertEqual((rec["n"], rec["head"], rec["kind"], rec["net"]), (7, REVIEW_HEAD, "normal", "zero"))
        self.assertNotIn("guard", rec, f"the parsed record still holds a guard field: {rec.get('guard')!r}")
        self.assertEqual(review_fn(self, "review_body")(**rec).splitlines(), text.splitlines())

    def test_the_lines_follow_the_contract_order(self):
        body = review_fn(self, "review_body")(**parse_text(self, record_text()))
        self.assertEqual(body.splitlines(), [REVIEW_MARKER, "PR: #7", f"Head: {REVIEW_HEAD}",
                                             "Round 1: reviewer, sonnet, PASS", "Net value: not owed", REVIEW_CI_LINE])

    def test_the_ci_line_holds_no_ci_value(self):
        body = review_fn(self, "review_body")(**parse_text(self, record_text()))
        self.assertEqual([l for l in body.splitlines() if l.startswith("CI")], [REVIEW_CI_LINE])

    def test_the_parser_accepts_the_form(self):
        cases = ((REVIEW_PASS, None),
                 (("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, PASS", "Round 2: reviewer, sonnet, PASS"), None),
                 ((), "docs-only"))
        for rounds, kind in cases:
            with self.subTest(rounds=rounds, kind=kind):
                parse_text(self, record_text(rounds=rounds, kind=kind))

    def test_a_stale_kind_or_guard_line_reads_as_normal(self):
        # An old record with `Kind: delete-only` or `Kind: normal`, and a `Guard or check:` line, is read tolerantly as a normal change: the
        # parser keeps the record and reads its kind as normal, and the guard line is no field. The positive sibling is the form with no stale line.
        parse_text(self, record_text(rounds=REVIEW_PASS))
        for kind in ("delete-only", "normal"):
            with self.subTest(kind=kind):
                rec = parse_text(self, record_text(rounds=REVIEW_PASS, kind=kind, stale=("Guard or check: no",)))
                self.assertEqual(rec["kind"], "normal", f"a stale Kind: {kind} record reads as {rec['kind']!r}, not as normal")
                self.assertNotIn("guard", rec, "a stale Guard or check line became a field of the record")

    def test_the_parser_refuses_a_round_gap(self):
        text = record_text(rounds=("Round 1: reviewer, sonnet, PASS", "Round 3: reviewer, opus, PASS"))
        self.assertIsNone(review_fn(self, "parse_review")(text))

    def test_the_parser_refuses_a_round_above_three(self):
        self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=REVIEW_FAILED_THREE + ("Round 4: reviewer, opus, PASS",))))

    def test_the_parser_refuses_an_unknown_verdict(self):
        self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=("Round 1: reviewer, sonnet, MAYBE",))))

    def test_the_parser_refuses_an_unknown_role(self):
        self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=("Round 1: qa-reviewer, sonnet, PASS",))))

    def test_the_parser_refuses_an_unknown_kind(self):
        # Kind is normal (no line), docs-only, or a stale value an old record carries. Any other word is no record. The positive sibling is the
        # docs-only record with no round, which parses, so the case is red on the old form, which needs its Guard line.
        parse_text(self, record_text(rounds=(), kind="docs-only"))
        self.assertIsNone(review_fn(self, "parse_review")(record_text(rounds=(), kind="bogus")), "parse_review accepted a Kind that is not a kind")

    def test_the_parser_refuses_a_short_head(self):
        for head in (REVIEW_HEAD[:39], REVIEW_HEAD[:7]):
            with self.subTest(head=head):
                self.assertIsNone(review_fn(self, "parse_review")(record_text(head=head)))

    def test_the_parser_refuses_a_marker_that_is_not_the_exact_first_line(self):
        for text in (record_text(marker="<!-- ci-done -->"), record_text(marker=REVIEW_MARKER + " extra"),
                     record_text(marker="  " + REVIEW_MARKER), record_text(marker=""), "some words\n" + record_text()):
            with self.subTest(first=text.splitlines()[0]):
                self.assertIsNone(review_fn(self, "parse_review")(text))

    def test_a_body_with_the_attribution_footer_parses_to_the_same_fields(self):
        # A lane posts the record with the footer every GitHub post carries. The footer comes after the CI line, so the fields do not change.
        cases = ((REVIEW_PASS, None, "not owed"), (REVIEW_FAILED_THREE, None, "zero"), ((), "docs-only", "not owed"))
        for rounds, kind, net in cases:
            with self.subTest(rounds=rounds, kind=kind, net=net):
                body = record_text(rounds=rounds, kind=kind, net=net)
                self.assertEqual(parse_text(self, body.rstrip("\n") + REVIEW_FOOTER), parse_text(self, body))

    def test_any_trailing_text_after_a_line_that_is_exactly_a_rule_parses(self):
        # The record ends at the line that is exactly `---`. Whatever follows that line is trailing text, a footer or a server's own.
        body = record_text(rounds=REVIEW_PASS).rstrip("\n")
        plain = parse_text(self, record_text(rounds=REVIEW_PASS))
        for trailer in ("_Generated by [Claude Code](https://claude.ai/code)_", "Posted by a bot.\nSee the run log.",
                        "Posted by a bot.\n---\nSee the run log."):
            with self.subTest(trailer=trailer):
                self.assertEqual(parse_text(self, body + "\n\n---\n" + trailer), plain)

    def test_a_field_after_the_ci_line_and_before_the_rule_is_still_refused(self):
        # The record ends at its CI line. A field written below that line is not part of the record, and the footer does not make it one.
        body = record_text(rounds=REVIEW_PASS).rstrip("\n")
        for field in ("Net value: positive", "Round 2: reviewer, sonnet, PASS"):
            with self.subTest(field=field):
                self.assertIsNone(review_fn(self, "parse_review")(body + "\n" + field + REVIEW_FOOTER))
        with self.subTest(field="a malformed field above the CI line"):  # the footer does not rescue a malformed record part
            self.assertIsNone(review_fn(self, "parse_review")(record_text(kind="bogus").rstrip("\n") + REVIEW_FOOTER))

    def test_a_note_line_after_a_blank_line_below_the_ci_line_is_not_a_record(self):
        # Pins the incident's own text: a note line after the CI line, with a blank line before it. The field case above has no blank
        # line, so this one is not redundant. The same record with no note parses, keeps its fix check, and is done at its head.
        head, fix_head = "d35865d42dae16eef06d9cc516c56f904c287fe1", "5acce9e26c7520dc8808304f87dfeb6805192300"
        body = record_text(n=2189, head=head, net="positive", fix=(fix_verifier_line(head=fix_head, model="sonnet"),),
                           rounds=("Round 1: reviewer, haiku, FAIL", "Round 2: reviewer, sonnet, PASS", "Round 3: reviewer, sonnet, PASS"))
        note = 'Note, Fix: none, Until: 2026-11-21: the remedy says "copy your edited files aside"; on real git a copy leaves the file in place.'
        with_note = body.rstrip("\n") + "\n\n" + note + REVIEW_FOOTER
        no_note = body.rstrip("\n") + REVIEW_FOOTER
        self.assertIsNone(review_fn(self, "parse_review")(with_note), "parse_review read a note line below the CI line as part of the record")
        self.assertEqual(record_state(self, no_note, head=head), "done", "the record without the note is not done at its head")
        self.assertEqual(parse_text(self, no_note).get("fix"), (fix_head, "reviewer", "sonnet", "PASS"), "the fix check did not parse")


# The owner's line lifts nothing: a negative net value is open and never done (decision hold-unsafe-after-round-3). An `Owner accepted:` line is
# no line of the form: a record that holds one parses to None and reads bad, wherever the line sits.

ACCEPT_LINE = f"Owner accepted: own-3381-a, {ACCEPT_AT}"


class OwnerAcceptedForm(unittest.TestCase):
    """The owner's line lifts nothing. A negative net value with no such line reads open. The same record with the line parses to None and reads bad,
    wherever the line sits. One table case, so a parser or state rule that reads the line as a lift fails it."""

    def test_a_record_without_the_line_reads_no_acceptance(self):
        # control first: the record with no line parses and reads open, so the refusals below cannot pass on a parser that refuses every record
        base = record_text(rounds=REVIEW_FAILED_THREE, net="negative")
        rec = review_fn(self, "parse_review")(base)
        self.assertIsNotNone(rec, "fixture: the form with no owner line does not parse")
        state, why = review_fn(self, "review_state")(rec, REVIEW_HEAD)
        self.assertEqual(state, "open", f"a negative net value with no owner line must read open: {why!r}")
        after_net = base.replace("Net value: negative\n", "Net value: negative\n" + ACCEPT_LINE + "\n")
        before_rounds = base.replace(f"Head: {REVIEW_HEAD}\n", f"Head: {REVIEW_HEAD}\n" + ACCEPT_LINE + "\n")
        for where, text in (("directly before Net value", record_text(rounds=REVIEW_FAILED_THREE, net="negative", fix=(ACCEPT_LINE,))),
                            ("after Net value", after_net), ("before the rounds", before_rounds)):
            with self.subTest(place=where):
                rec = review_fn(self, "parse_review")(text)
                self.assertIsNone(rec, f"the owner line {where} is read as a lift: parse_review reads the record")
                self.assertEqual(review_fn(self, "review_state")(rec, REVIEW_HEAD)[0], "bad", f"the record with the owner line {where} must read bad")


if __name__ == "__main__":
    unittest.main()
