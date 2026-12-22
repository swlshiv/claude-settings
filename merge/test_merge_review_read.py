#!/usr/bin/env python3
"""Review state cases of the merge tool (decision merge-split-by-family): review_state over records the form gives, with and without a fix
verifier, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_review_read.py
One class: python3 merge/test_merge_review_read.py ReviewFixRules

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule installs test_merge's model guard,
so a case here cannot start `claude -p`.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    REVIEW_FAILED_THREE, REVIEW_FIX_FAIL, REVIEW_FIX_PASS, REVIEW_GRANT_TEXT, REVIEW_HEAD, REVIEW_OLD_HEAD, REVIEW_PASS, fix_state,
    fix_verifier_line, install_model_guard, merge, parse_text, record_state, record_text, record_verdict, review_fn,
)


def setUpModule():
    install_model_guard()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class ReviewRecordRules(unittest.TestCase):
    """review_state over records the form gives, on the one review path (decision hold-unsafe-after-round-3). A round that passes ends the review.
    A failed final round owes its net value: not owed is open, zero or positive is done, negative is open, and nothing lifts it. A final-round PASS is done
    whatever its net value but negative. A last design-reviewer line of FAIL or PARTIAL keeps a record open on the PASS rule. The verdicts are PASS, FAIL and PARTIAL."""

    def test_a_pass_in_the_last_round_is_done(self):
        self.assertEqual(record_state(self, record_text(rounds=REVIEW_PASS)), "done")

    def test_a_failed_round_three_is_open_while_its_net_value_is_not_owed(self):
        # "not owed" does not close the net-value test that every failed final round owes. A FAIL or PARTIAL final round has no done rule without it.
        for verdict in ("FAIL", "PARTIAL"):
            with self.subTest(verdict=verdict):
                rounds = REVIEW_FAILED_THREE[:2] + (f"Round 3: reviewer, opus, {verdict}",)
                state, why = record_verdict(self, record_text(rounds=rounds, net="not owed"))
                self.assertEqual(state, "open", f"a failed round 3 with net value not owed must stay open: {why!r}")

    def test_a_failed_round_three_is_done_when_net_value_is_zero_or_positive(self):
        # The final round is FAIL here, so the net value alone decides. Every change owes its net value after a failed final round.
        for net in ("zero", "positive"):
            with self.subTest(net=net):
                self.assertEqual(record_state(self, record_text(rounds=REVIEW_FAILED_THREE, net=net)), "done")

    def test_a_failed_round_three_is_open_when_net_value_is_negative(self):
        self.assertEqual(record_state(self, record_text(rounds=REVIEW_FAILED_THREE, net="negative")), "open")

    def test_round_one_fail_on_a_normal_change_is_open(self):
        self.assertEqual(record_state(self, record_text(rounds=("Round 1: reviewer, sonnet, FAIL",))), "open")

    def test_a_design_reviewer_fail_in_round_one_is_open(self):
        self.assertEqual(record_state(self, record_text(rounds=("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, FAIL"))), "open")

    def test_a_design_reviewer_fail_in_round_three_is_done_at_zero_net_value_and_names_it(self):
        # A design FAIL in the final round holds the PASS rule open, so the failed final round owes its net value. Zero closes it, and the why names the FAIL.
        rounds = REVIEW_FAILED_THREE[:2] + ("Round 3: reviewer, opus, PASS", "Round 3: design-reviewer, opus, FAIL")
        state, why = record_verdict(self, record_text(rounds=rounds, net="zero"))
        self.assertEqual(state, "done", f"a round 3 design FAIL with net value zero must read done: {why!r}")
        self.assertIn("in round 3 is FAIL", why, f"why does not name the design reviewer's round 3 FAIL: {why!r}")

    def test_a_reviewer_pass_in_the_last_round_does_not_clear_a_design_fail_in_round_one(self):
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, FAIL", "Round 2: reviewer, sonnet, PASS")
        state, why = record_verdict(self, record_text(rounds=rounds))
        self.assertEqual(state, "open", "the last design-reviewer line is FAIL, but the record reads done")
        self.assertIn("in round 1 is FAIL", why, f"why does not name the design reviewer's round 1 FAIL: {why!r}")

    def test_a_design_fail_in_round_one_is_not_cleared_by_a_later_reviewer_pass(self):
        rounds = ("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, FAIL", "Round 2: reviewer, sonnet, PASS")
        state, why = record_verdict(self, record_text(rounds=rounds))
        self.assertEqual(state, "open", "the last design-reviewer line is FAIL, but the record reads done")
        self.assertIn("in round 1 is FAIL", why, f"why does not name the design reviewer's round 1 FAIL: {why!r}")

    def test_a_design_partial_in_round_one_is_not_cleared_by_a_later_reviewer_pass(self):
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, PARTIAL", "Round 2: reviewer, sonnet, PASS")
        state, why = record_verdict(self, record_text(rounds=rounds))
        self.assertEqual(state, "open", "the last design-reviewer line is PARTIAL, so the record must not read done")
        self.assertIn("in round 1 is PARTIAL", why, f"why does not name the design reviewer's round 1 PARTIAL: {why!r}")

    def test_a_design_pass_in_a_later_round_after_a_design_fail_is_done(self):
        # Pinning: the last design-reviewer line is PASS, so the design rule holds and the record reads done.
        rounds = ("Round 1: design-reviewer, opus, FAIL", "Round 2: reviewer, sonnet, PASS", "Round 2: design-reviewer, opus, PASS")
        self.assertEqual(record_state(self, record_text(rounds=rounds)), "done")

    def test_a_reviewer_fail_then_a_reviewer_pass_with_no_design_line_is_done(self):
        # Pinning: no design-reviewer line at all, so the design rule does not apply to the record.
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS")
        state, why = record_verdict(self, record_text(rounds=rounds))
        self.assertEqual(state, "done", "a record with no design line must read done")
        self.assertEqual(why, "round 2 passed", f"the no-design record must say exactly 'round 2 passed': {why!r}")

    def test_a_design_reviewer_role_with_a_space_or_capitals_does_not_parse(self):
        # Pinning: the role is exactly "design-reviewer". A misspelled role makes the record bad, so it can never read as done.
        for role in ("design reviewer", "Design-Reviewer"):
            with self.subTest(role=role):
                text = record_text(rounds=("Round 1: reviewer, sonnet, PASS", f"Round 1: {role}, opus, FAIL"))
                rec = review_fn(self, "parse_review")(text)
                self.assertIsNone(rec, f"parse_review accepted the role {role!r}")
                self.assertEqual(review_fn(self, "review_state")(rec, REVIEW_HEAD)[0], "bad", f"a record with the role {role!r} did not read bad")

    def test_a_round_three_with_a_design_fail_in_round_one_is_done_and_names_round_one(self):
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, FAIL", "Round 2: reviewer, sonnet, FAIL", "Round 3: reviewer, opus, PASS")
        state, why = record_verdict(self, record_text(rounds=rounds, net="positive"))
        self.assertEqual(state, "done", "round 3 with a net value of positive is done, so the state must stay done")
        self.assertIn("in round 1 is FAIL", why, f"why does not name the design reviewer's round 1 FAIL: {why!r}")

    def test_a_round_three_net_positive_with_a_design_partial_in_round_one_is_done_and_names_round_one(self):
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, PARTIAL", "Round 2: reviewer, sonnet, FAIL", "Round 3: reviewer, opus, FAIL")
        state, why = record_verdict(self, record_text(rounds=rounds, net="positive"))
        self.assertEqual(state, "done", "round 3 with a net value of positive is done, so the state must stay done")
        self.assertIn("in round 1 is PARTIAL", why, f"why does not name the design reviewer's round 1 PARTIAL: {why!r}")

    def test_a_pass_in_round_three_is_done_whatever_the_net_value_but_negative(self):
        # owner, page item 741: a passing final round reads done with net "not owed", and a negative net value keeps it open
        rounds = REVIEW_FAILED_THREE[:2] + ("Round 3: reviewer, opus, PASS",)
        for net, want in (("not owed", "done"), ("zero", "done"), ("positive", "done"), ("negative", "open")):
            with self.subTest(net=net):
                self.assertEqual(record_state(self, record_text(rounds=rounds, net=net)), want)

    def test_a_pass_in_the_second_round_is_done_with_no_fix_verifier(self):
        # owner, page item 471 a: a change whose second round passes, with no fix check, reads done before the final round
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS")
        state, why = record_verdict(self, record_text(rounds=rounds, net="not owed"))
        self.assertEqual(state, "done", f"a change whose second round passes, with no fix check, must read done: {why!r}")

    def test_a_change_that_passes_before_the_final_round_is_done_whatever_the_net_value(self):
        # owner, page item 471 a: a passing first or second round with no fix check reads done before the final round, whatever the net value
        cases = (REVIEW_PASS, ("Round 1: reviewer, sonnet, PASS", "Round 2: reviewer, sonnet, PASS"))
        for rounds in cases:
            for net in ("not owed", "zero", "positive"):
                with self.subTest(rounds=rounds, net=net):
                    state, why = record_verdict(self, record_text(rounds=rounds, net=net))
                    self.assertEqual(state, "done", f"a change whose rounds pass, with no fix check, must read done: {why!r}")

    def test_a_full_size_record_with_passing_rounds_one_and_two_is_done(self):
        # Full size: both earlier rounds have a reviewer and a design reviewer, all PASS, and a positive net value. No fix check is recorded.
        rounds = ("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, PASS",
                  "Round 2: reviewer, sonnet, PASS", "Round 2: design-reviewer, opus, PASS")
        state, why = record_verdict(self, record_text(rounds=rounds, net="positive"))
        self.assertEqual(state, "done", f"a passing second round with no fix check must read done, design reviewer included: {why!r}")

    def test_a_record_with_no_round_is_open(self):
        # control: the empty state. No round is recorded, so the net value settles nothing.
        self.assertEqual(record_state(self, record_text(rounds=(), net="positive")), "open")

    def test_a_docs_only_change_with_no_round_is_done(self):
        self.assertEqual(record_state(self, record_text(rounds=(), kind="docs-only")), "done")

    def test_a_docs_only_change_whose_rounds_one_to_three_fail_with_no_net_value_is_open(self):
        # A docs-only change owes no round, but a failed last round owes its net value as for every change. Scope first: the row owes a net value, so
        # the case tests the last round and not the docs-only exemption. The zero net value is the control: it ends the failed last round.
        self.assertTrue(review_fn(self, "review_policy")()[2], "the review row owes no net value, so the case proves nothing about a failed last round")
        state, why = record_verdict(self, record_text(rounds=REVIEW_FAILED_THREE, kind="docs-only"))
        self.assertEqual(state, "open", f"a docs-only change whose rounds 1 to 3 fail, with no net value, must read open: {why!r}")
        self.assertIn("net value", why, f"the why does not name the net value that the failed last round owes: {why!r}")
        with self.subTest("control: a zero net value ends the failed last round"):
            self.assertEqual(record_state(self, record_text(rounds=REVIEW_FAILED_THREE, kind="docs-only", net="zero")), "done")

    def test_a_record_for_an_older_head_is_stale(self):
        self.assertEqual(record_state(self, record_text(rounds=REVIEW_PASS, head=REVIEW_OLD_HEAD), head=REVIEW_HEAD), "stale")

class ReviewFixRules(unittest.TestCase):
    """review_state with a fix verifier (decision hold-unsafe-after-round-3). A fix verifier is not a review of its own. A FAIL is
    open, whatever the rounds say. A PASS counts as the round it follows passing. When that round is the first or the second
    allowed one, the record is done whatever that round's verdict, and owes no net value yet. A fix verifier PASS after a
    passed or failed first or second round reads done whatever the net value, since one fix verifier ends the review. After a failed final round it
    reads done unless the net value is negative. A last design-reviewer line of FAIL or PARTIAL keeps the record open, and the why names the design
    reviewer. With no round recorded the record is open. The rule cases build their record with fix_state(); the last case reads the fix line from the text."""

    def test_a_fix_fail_after_round_three_is_open_and_says_new_lane(self):
        state, why = fix_state(self, REVIEW_FIX_FAIL, rounds=REVIEW_FAILED_THREE)
        self.assertEqual(state, "open", "a failed fix check must not read done")
        self.assertIn("fix verifier failed", why)
        self.assertIn("new lane", why)

    def test_a_fix_fail_after_round_one_is_open_and_names_round_two_not_a_new_lane(self):
        # A failed fix check after a failed first round leaves the second round as the next step, so the why names that round and never a new
        # lane. The first round's record is passed as the earlier record, as live_review_state passes it.
        round_one = parse_text(self, record_text(head=REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",)))
        failed_fix = parse_text(self, record_text(head=REVIEW_HEAD, rounds=(), fix=(fix_verifier_line(verdict="FAIL"),)))
        state, why = review_fn(self, "review_state")(failed_fix, REVIEW_HEAD, (round_one,))
        self.assertEqual(state, "open", f"a failed fix check must not read done: {why!r}")
        self.assertIn("fix verifier failed", why, f"the why does not name the failed fix check: {why!r}")
        self.assertIn("round 2", why, f"the why does not name round 2, the next step after a failed round 1 and a failed fix check: {why!r}")
        self.assertNotIn("new lane", why, f"the why sends the session to a new lane, though round 2 follows a failed round 1: {why!r}")

    def test_a_fix_fail_after_round_three_with_a_positive_net_value_is_open(self):
        state, why = fix_state(self, REVIEW_FIX_FAIL, rounds=REVIEW_FAILED_THREE, net="positive")
        self.assertEqual(state, "open", "a failed fix check must not read done, even when round 3's net value is positive")
        self.assertIn("fix verifier failed", why)

    def test_a_fix_pass_after_round_one_is_done_whatever_round_one_said(self):
        # A fix PASS after the first round counts as that round passing, and owes no net value
        for verdict in ("PASS", "FAIL"):
            with self.subTest(verdict=verdict):
                rounds = (f"Round 1: reviewer, sonnet, {verdict}",)
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net="not owed")
                self.assertEqual(state, "done", f"a fix check PASS after round 1 {verdict}, must read done: {why!r}")

    def test_a_fix_pass_after_a_passed_round_one_is_done(self):
        # A passing first round, and a fix check PASS after it, end a change whatever its net value
        for net in ("not owed", "positive"):
            with self.subTest(net=net):
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=REVIEW_PASS, net=net)
                self.assertEqual(state, "done", f"a fix check PASS after a passed round 1, net {net}, must read done: {why!r}")

    def test_a_fix_verifier_pass_after_a_failed_first_round_is_done(self):
        # One fix verifier PASS ends a change after a failed first round, whatever its net value
        for net in ("not owed", "positive"):
            with self.subTest(net=net):
                rounds = ("Round 1: reviewer, sonnet, FAIL",)
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net=net)
                self.assertEqual(state, "done", f"a fix verifier PASS after a failed first round, net {net}, must read done: {why!r}")

    def test_a_fix_verifier_pass_after_a_failed_first_round_and_a_negative_net_value_is_open(self):
        # control: the negative net value is read first, so a failed first round with a fix verifier PASS still reads open
        rounds = ("Round 1: reviewer, sonnet, FAIL",)
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net="negative")
        self.assertEqual(state, "open", f"a negative net value must keep a change open after a failed first round and a fix verifier PASS: {why!r}")

    def test_a_full_size_fix_verifier_pass_after_failed_rounds_is_done(self):
        # Full size: both earlier rounds have a reviewer and a design reviewer. The reviewers FAIL and the design reviewers PASS, so no design hold applies.
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, PASS",
                  "Round 2: reviewer, sonnet, FAIL", "Round 2: design-reviewer, opus, PASS")
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net="not owed")
        self.assertEqual(state, "done", f"a fix verifier PASS after failed rounds with a passing design reviewer, must read done: {why!r}")

    def test_a_fix_pass_after_round_two_is_done_whatever_round_two_said(self):
        # A fix PASS after the second round counts as that round passing, and owes no net value
        for verdict in ("PASS", "FAIL"):
            with self.subTest(verdict=verdict):
                rounds = ("Round 1: reviewer, sonnet, FAIL", f"Round 2: reviewer, sonnet, {verdict}")
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net="not owed")
                self.assertEqual(state, "done", f"a fix check PASS after round 2 {verdict}, must read done: {why!r}")

    def test_a_fix_pass_after_a_passed_round_two_is_done(self):
        # A passing second round, and a fix check PASS after it, end a change whatever its net value
        for net in ("not owed", "positive"):
            with self.subTest(net=net):
                rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS")
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net=net)
                self.assertEqual(state, "done", f"a fix check PASS after round 2 PASS, net {net}, must read done: {why!r}")

    def test_a_fix_verifier_pass_after_a_failed_second_round_is_done(self):
        # One fix verifier PASS ends a change after a failed second round, whatever its net value
        for net in ("not owed", "positive"):
            with self.subTest(net=net):
                rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL")
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net=net)
                self.assertEqual(state, "done", f"a fix verifier PASS after a failed second round, net {net}, must read done: {why!r}")

    def test_a_round_two_fail_with_a_fix_verifier_pass_on_a_change_is_done_and_names_the_failed_round(self):
        # The fix verifier ends the review, so the why keeps the failed second round in view and does not call it passed
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL")
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net="not owed")
        self.assertEqual(state, "done", f"a fix verifier PASS after a failed second round must end a change: {why!r}")
        self.assertIn("FAIL", why, f"the why does not name the failed second round: {why!r}")
        self.assertNotIn("round 2 passed", why, f"the why reads the failed second round as passed: {why!r}")
        self.assertNotIn("final round", why, f"the why still says a final round is owed: {why!r}")

    def test_a_fix_pass_before_round_three_with_a_design_hold_is_open_and_names_the_design_reviewer(self):
        # owner item 271 b: the design-reviewer hold stays. The last design-reviewer line is FAIL or PARTIAL, so the fix PASS leaves the state open
        cases = (
            (("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, FAIL"), "in round 1 is FAIL"),
            (("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, PARTIAL",
              "Round 2: reviewer, sonnet, PASS"), "in round 1 is PARTIAL"),
        )
        for rounds, note in cases:
            with self.subTest(rounds=rounds):
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds)
                self.assertEqual(state, "open", f"a fix check PASS must not clear the design reviewer's hold: {why!r}")
                self.assertIn("design reviewer", why, f"why does not name the design reviewer: {why!r}")
                self.assertIn(note, why, f"why does not name the design reviewer's round line: {why!r}")

    def test_a_fix_pass_after_round_three_is_done_for_a_zero_or_positive_net_value(self):
        for net in ("zero", "positive"):
            with self.subTest(net=net):
                state, why = fix_state(self, REVIEW_FIX_PASS, rounds=REVIEW_FAILED_THREE, net=net)
                self.assertEqual(state, "done", f"round 3's net value {net} must carry through the fix check: {why!r}")

    def test_a_fix_pass_after_round_three_is_done_whatever_the_net_value(self):
        # A passing fix check after a failed final round reads done whatever its net value, since no round is owed after it. Only a negative
        # net value holds it (the case below)
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=REVIEW_FAILED_THREE, net="not owed")
        self.assertEqual(state, "done", f"a passing fix check after round 3 must read done whatever the net value: {why!r}")

    def test_a_fix_pass_after_round_three_is_open_for_a_negative_net_value(self):
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=REVIEW_FAILED_THREE, net="negative")
        self.assertEqual(state, "open", f"a negative net value must keep a change open through the fix check: {why!r}")

    def test_the_fix_line_in_the_text_reaches_the_state_rules(self):
        # end to end: the line is read from the record text, then the same rules apply
        cases = ((REVIEW_FAILED_THREE, "not owed", "FAIL", "open"),
                 (REVIEW_FAILED_THREE, "not owed", "PASS", "done"),
                 (REVIEW_FAILED_THREE, "zero", "PASS", "done"),
                 (REVIEW_FAILED_THREE, "negative", "PASS", "open"),
                 (REVIEW_PASS, "not owed", "PASS", "done"),  # a fix PASS after a passing first round is done
                 (("Round 1: reviewer, sonnet, FAIL",), "not owed", "PASS", "done"),
                 (REVIEW_PASS, "positive", "PASS", "done"),  # owner, page item 741: a passing round with a fix check reads done
                 (("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"), "positive", "PASS", "done"))
        for rounds, net, verdict, want in cases:
            with self.subTest(rounds=rounds, net=net, verdict=verdict):
                model = merge.REVIEW_FIX_GUARD_MODEL
                text = record_text(rounds=rounds, net=net, fix=(fix_verifier_line(verdict=verdict, model=model),))
                self.assertEqual(record_state(self, text), want)

    def test_a_fix_pass_after_a_failed_first_round_names_the_fail_and_the_fix_check(self):
        # the why keeps the failed round in view and names the fix verifier, so it does not read as a passed round
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=("Round 1: reviewer, sonnet, FAIL",))
        self.assertEqual(state, "done", f"a fix verifier PASS after a failed first round must read done: {why!r}")
        self.assertIn("FAIL", why, f"the why does not name the failed round: {why!r}")
        self.assertIn("fix verifier", why, f"the why does not name the fix verifier: {why!r}")
        self.assertNotIn("round 1 passed", why, f"the why reads as a passed round: {why!r}")

    def test_a_fix_pass_after_a_failed_first_round_with_a_design_fail_names_both_and_stays_open(self):
        # the design reviewer also failed the first round, so the fix verifier does not clear it, and the why keeps that FAIL in view and names the fix verifier
        rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, FAIL")
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds)
        self.assertEqual(state, "open", f"a design reviewer FAIL must hold the fix verifier PASS open: {why!r}")
        self.assertIn("FAIL", why, f"the why does not name the failed reviewer: {why!r}")
        self.assertIn("fix verifier", why, f"the why does not name the fix verifier: {why!r}")
        self.assertNotIn("round 1 passed", why, f"the why reads as a passed round: {why!r}")

class ReviewPassEndsChange(unittest.TestCase):
    """review_state for a change whose passing round, or passing fix verifier after a passed round, ends the review, so the rounds after
    it are skipped. A negative net value still holds, a fix verifier FAIL stays open, and a
    design-reviewer FAIL or PARTIAL keeps a PASS open."""

    def test_a_round_one_pass_with_a_fix_pass_reads_done_with_net_not_owed(self):
        # A first-round PASS and a fix verifier PASS, with the net value not owed, read done
        state, why = record_verdict(self, record_text(rounds=REVIEW_PASS, net="not owed", fix=(fix_verifier_line(),)))
        self.assertEqual(state, "done", f"a change whose round 1 and fix check pass must read done (item 741): {why!r}")

    def test_a_round_three_pass_with_a_design_fail_stays_open_and_names_the_design_reviewer(self):
        rounds = REVIEW_FAILED_THREE[:2] + ("Round 3: reviewer, opus, PASS", "Round 3: design-reviewer, opus, FAIL")
        state, why = record_verdict(self, record_text(rounds=rounds, net="not owed"))
        self.assertEqual(state, "open", f"a design reviewer FAIL in round 3 must keep a change's PASS open: {why!r}")
        self.assertIn("in round 3 is FAIL", why, f"why does not name the design reviewer's round 3 FAIL: {why!r}")

    def test_a_failed_round_three_with_a_design_fail_and_a_fix_pass_stays_open_and_does_not_read_as_passed(self):
        # the top round's reviewer line is FAIL, so a PASS fix check and a design reviewer FAIL must not make the why call that round passed
        rounds = (*REVIEW_FAILED_THREE, "Round 3: design-reviewer, opus, FAIL")
        state, why = record_verdict(self, record_text(rounds=rounds, net="not owed", fix=(fix_verifier_line(),)))
        self.assertEqual(state, "open", f"a failed top round with a design reviewer FAIL must keep a change open: {why!r}")
        self.assertNotIn("round 3 passed", why, f"the why calls round 3 passed, but its reviewer line is FAIL: {why!r}")
        self.assertIn("round 3 is FAIL", why, f"the why does not say that round 3 is FAIL: {why!r}")
        self.assertIn("design reviewer", why, f"the why does not name the design reviewer: {why!r}")

    def test_a_failed_granted_round_four_with_a_design_fail_and_a_fix_pass_stays_open_and_does_not_read_as_passed(self):
        # the granted top round's reviewer line is FAIL, so a PASS fix check and a design reviewer FAIL must not make the why call round four passed
        rounds = (*REVIEW_FAILED_THREE, "Round 4: reviewer, opus, FAIL", "Round 4: design-reviewer, opus, FAIL")
        text = record_text(rounds=rounds, net="not owed", fix=(fix_verifier_line(),), grant=(f"Grant: {REVIEW_GRANT_TEXT}",))
        state, why = record_verdict(self, text)
        self.assertEqual(state, "open", f"a failed granted round four with a design reviewer FAIL must keep a change open: {why!r}")
        self.assertNotIn("round 4 passed", why, f"the why calls round 4 passed, but its reviewer line is FAIL: {why!r}")
        self.assertIn("round 4 is FAIL", why, f"the why does not say that round 4 is FAIL: {why!r}")
        self.assertIn("design reviewer", why, f"the why does not name the design reviewer: {why!r}")

    def test_a_fix_pass_with_a_design_fail_on_a_change_stays_open_and_names_the_design_reviewer(self):
        rounds = ("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, FAIL")
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=rounds, net="not owed")
        self.assertEqual(state, "open", f"a fix check PASS must not clear the design reviewer's round 1 FAIL on a change: {why!r}")
        self.assertIn("in round 1 is FAIL", why, f"why does not name the design reviewer's round 1 FAIL: {why!r}")

    def test_a_negative_net_value_keeps_a_change_open_through_a_round_one_pass_and_a_fix_pass(self):
        # control: the negative net value is read first, so a passing round and fix check do not clear it
        state, why = fix_state(self, REVIEW_FIX_PASS, rounds=REVIEW_PASS, net="negative")
        self.assertEqual(state, "open", f"a negative net value must keep a change open through its passing fix check: {why!r}")

    def test_a_fix_fail_on_a_change_after_a_passing_round_one_stays_open(self):
        # control: a failed fix check holds the record open whatever the round said
        state, why = fix_state(self, REVIEW_FIX_FAIL, rounds=REVIEW_PASS, net="not owed")
        self.assertEqual(state, "open", f"a failed fix check must hold a change open: {why!r}")
        self.assertIn("fix verifier failed", why, f"why does not name the failed fix verifier: {why!r}")


if __name__ == "__main__":
    unittest.main()
