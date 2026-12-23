#!/usr/bin/env python3
"""Suite for the old form of a review log: a Grant line and a fourth round (merge/merge_review_log.py).

Run: python3 merge/test_merge_grant.py

No round 4 exists (decision hold-unsafe-after-round-3). Old logs that hold one still parse, so a reader of history reads them, and
review_state never reads one done. The cases here cover that parser form and that reading.
The review-record fixtures (record_text, parse_text, review_fn and the REVIEW_* constants) come from merge/test_merge.py: a case
extends that fixture, it does not copy it. Importing it runs none of its cases.
"""
import os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the review-record fixtures and the flag base (ReviewEnv); importing it runs none of its cases

# A Grant text as an old record carries it after "Grant: ": `#<pr>, <cite>`. The PR is the record's own PR (7 in these cases).
# GRANT_CITE is the cite part alone.
GRANT_CITE = "item 396 a, owner, 2026-11-08 06:08 CST"

def grant_text(pr=7, cite=GRANT_CITE):
    """The Grant text for pull request `pr`: `#<pr>, <cite>`. Every grant literal in these cases is built here."""
    return f"#{pr}, {cite}"

REVIEW_GRANT = grant_text()

def round_four_text(verdict="PASS"):
    """The Round lines of a record with a fourth round: the three rounds before it fail, then the fourth is `verdict`."""
    return tm.REVIEW_FAILED_THREE + (f"Round 4: reviewer, opus, {verdict}",)

class ReviewGrantForm(unittest.TestCase):
    """The old form with a Grant line holds a fourth round, and no more. The Grant
    line comes directly after Head and before the rounds, and its text is `#<pr>, <cite>`: the PR must be the record's own PR. parse_review
    returns its text as rec["grant"], and None without the line. Each refusal sits beside a well-formed sibling that must parse, so the case
    is red until the parser knows the line."""

    def test_a_grant_line_parses_to_its_text_and_round_four_parses(self):
        for zone in ("CST", "CDT"):
            with self.subTest(zone=zone):
                grant = grant_text(cite=f"item 396 a, owner, 2026-11-08 06:08 {zone}")
                rec = tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {grant}",)))
                self.assertEqual(rec.get("grant"), grant, f"the Grant line did not parse to its text: {rec.get('grant')!r}")
                self.assertEqual(rec["rounds"][-1], (4, "reviewer", "opus", "PASS"), "round 4 did not parse")

    def test_round_four_without_a_grant_is_not_a_record(self):
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))  # the sibling with the Grant line must parse
        self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=round_four_text())), "parse_review accepted round 4 with no Grant line")

    def test_round_five_is_not_a_record_even_with_a_grant(self):
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))
        five = round_four_text() + ("Round 5: reviewer, opus, PASS",)
        for grant in ((), (f"Grant: {REVIEW_GRANT}",)):
            with self.subTest(with_grant=bool(grant)):
                self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=five, grant=grant)), "parse_review accepted round 5")

    def test_a_grant_line_with_no_round_four_is_not_a_record(self):
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))
        for cause, rounds in (("rounds 1 to 3", tm.REVIEW_FAILED_THREE), ("round 1 only", tm.REVIEW_PASS), ("no round", ())):
            with self.subTest(cause=cause):
                self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=rounds, grant=(f"Grant: {REVIEW_GRANT}",))),
                                  f"parse_review accepted a Grant line with {cause}")

    def test_a_malformed_grant_line_is_not_a_record(self):
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))
        bad = {"an upper-case letter": grant_text(cite="item 396 A, owner, 2026-11-08 06:08 CST"),
               "no letter": grant_text(cite="item 396, owner, 2026-11-08 06:08 CST"),
               "two letters": grant_text(cite="item 396 ab, owner, 2026-11-08 06:08 CST"),
               "a zone other than CST or CDT": grant_text(cite="item 396 a, owner, 2026-11-08 06:08 PST"),
               "an unpadded day": grant_text(cite="item 396 a, owner, 2026-11-8 06:08 CST"),
               "no zone": grant_text(cite="item 396 a, owner, 2026-11-08 06:08"),
               "an owner that is not owner": grant_text(cite="item 396 a, lead, 2026-11-08 06:08 CST"),
               "a trailing space": f"{REVIEW_GRANT} ", "no cite": grant_text(cite=""),
               "a PR that is not digits": f"#7a, {GRANT_CITE}"}
        for cause, text in bad.items():
            with self.subTest(cause=cause):
                self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=round_four_text(), grant=(f"Grant: {text}",))),
                                  f"parse_review accepted a Grant line with {cause}")

    def test_a_grant_line_naming_another_pr_is_not_a_record(self):
        # A grant cite copied from another pull request does not grant this one, so the record is refused. The cite's number
        # must equal the record's own as a whole number: a longer number that only starts with or contains it is refused too.
        tm.parse_text(self, tm.record_text(n=9999, rounds=round_four_text(), grant=(f"Grant: {grant_text(9999)}",)))  # the sibling: its own PR parses
        tm.parse_text(self, tm.record_text(n=1979, rounds=round_four_text(), grant=(f"Grant: {grant_text(1979)}",)))
        for n, pr in ((9999, 1979), (1979, 19790), (1979, 197)):
            with self.subTest(record=n, grant=pr):
                self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(n=n, rounds=round_four_text(), grant=(f"Grant: {grant_text(pr)}",))),
                                  f"parse_review accepted a Grant line for PR {pr} on PR {n}")

    def test_a_grant_in_todays_form_with_no_pr_part_is_not_a_record(self):
        # The form before the PR part: `item N x, owner, ...` with no `#<pr>, `. That cite names no pull request, so a record that carries it
        # is not a record. The refusal comes first, so a parser that still takes the old form fails here by name.
        self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=round_four_text(), grant=(f"Grant: {GRANT_CITE}",))),
                          "parse_review accepted a Grant line with no #pr part")
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))  # the sibling: the same cite with its PR part parses

    def test_a_grant_line_after_the_round_lines_is_not_a_record(self):
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))  # the sibling: the Grant line before the rounds
        # the same line where the fix check goes, after the rounds: the form puts the Grant line before them, and the parser refuses a field out of order
        self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=round_four_text(), fix=(f"Grant: {REVIEW_GRANT}",))),
                          "parse_review accepted a Grant line after the round lines")

    def test_a_record_with_no_grant_line_has_a_none_grant_and_round_trips_unchanged(self):
        # the form on main: no Grant line gives grant None, and the body is byte-identical to the record
        cases = (tm.record_text(rounds=tm.REVIEW_PASS), tm.record_text(rounds=tm.REVIEW_FAILED_THREE, net="zero"),
                 tm.record_text(rounds=(), kind="docs-only"), tm.record_text(rounds=tm.REVIEW_PASS, fix=(tm.fix_verifier_line(),)))
        for i, text in enumerate(cases):
            with self.subTest(case=i):
                rec = tm.parse_text(self, text)
                self.assertIn("grant", rec, "parse_review returned no grant key for a record with no Grant line")
                self.assertIsNone(rec["grant"], f"a record with no Grant line has grant {rec['grant']!r}")
                del rec["grant"]  # review_body prints no Grant line, so it takes no grant
                self.assertEqual(tm.review_fn(self, "review_body")(**rec), text, "the body of a record with no Grant line is not byte-identical")

    def test_a_grant_on_an_impossible_date_is_not_a_record(self):
        # the sibling dates are real, a leap day among them, so each refusal below is for the date alone
        for date in ("2026-11-08 06:08 CST", "2028-02-29 06:08 CDT"):
            with self.subTest(sibling=date):
                tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {grant_text(cite=f'item 396 a, owner, {date}')}",)))
        for date in ("2026-99-99 25:99 CST", "2026-02-30 06:08 CST"):
            with self.subTest(date=date):
                text = grant_text(cite=f"item 396 a, owner, {date}")
                self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=round_four_text(), grant=(f"Grant: {text}",))),
                                  f"parse_review accepted a Grant line with the impossible date {date!r}")

    def test_two_grant_lines_are_not_a_record(self):
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))  # the sibling: one Grant line parses
        two = (f"Grant: {REVIEW_GRANT}", f"Grant: {grant_text(cite='item 397 b, owner, 2026-11-08 06:08 CST')}")
        self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=round_four_text(), grant=two)), "parse_review accepted two Grant lines")

    def test_a_grant_line_with_unicode_digits_is_not_a_record(self):
        tm.parse_text(self, tm.record_text(rounds=round_four_text(), grant=(f"Grant: {REVIEW_GRANT}",)))  # the sibling: ASCII digits parse
        # fullwidth digits in the PR number, in the item number, and Arabic-Indic digits in the year
        for cause, text in (("fullwidth digits in the PR", f"#７, {GRANT_CITE}"),
                            ("fullwidth digits", grant_text(cite="item ３９６ a, owner, 2026-11-08 06:08 CST")),
                            ("Arabic-Indic digits", grant_text(cite="item 396 a, owner, ٢٠٢٦-11-08 06:08 CST"))):
            with self.subTest(cause=cause):
                self.assertIsNone(tm.review_fn(self, "parse_review")(tm.record_text(rounds=round_four_text(), grant=(f"Grant: {text}",))),
                                  f"parse_review accepted a Grant line with {cause}")

class ReviewGrantRules(unittest.TestCase):
    """review_state over an old log with a fourth round. It reads open whatever its verdict, net value or fix check say."""

    def test_an_old_log_with_a_round_four_reads_open_whatever_it_says(self):
        # control: rounds 1-3 with a passing round 3 read done, so "open" below is for the fourth round alone
        three = tm.REVIEW_FAILED_THREE[:2] + ("Round 3: reviewer, opus, PASS",)
        self.assertEqual(tm.record_state(self, tm.record_text(rounds=three)), "done", "the three-round control does not read done")
        for verdict in ("PASS", "FAIL"):
            for net in ("not owed", "zero", "positive"):
                for fix in ((), (tm.fix_verifier_line(),)):
                    with self.subTest(verdict=verdict, net=net, fix=bool(fix)):
                        text = tm.record_text(rounds=round_four_text(verdict), grant=(f"Grant: {REVIEW_GRANT}",), net=net, fix=fix)
                        state, why = tm.record_verdict(self, text)
                        self.assertEqual(state, "open", f"an old log with a round 4 reads {state!r}: {why!r}")
                        self.assertIn("there is no round 4", why, f"the why does not say there is no round 4: {why!r}")


if __name__ == "__main__":
    unittest.main()
