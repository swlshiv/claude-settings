#!/usr/bin/env python3
"""Review state cases of the merge tool (decision merge-split-by-family): review_state over records the form gives, with and without a fix
verifier, and the reader cases over real git (clean merges of main, a lint PASS carry, a replacement, a past head), moved out of
merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_review_read.py
One class: python3 merge/test_merge_review_read.py ReviewFixRules

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule installs test_merge's model guard,
so a case here cannot start `claude -p`.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    ACCEPT_AT, CONFIG, OTHER_TREE, REPLACES_BODY, REPLACES_SOURCE, REVIEW_FAILED_THREE, REVIEW_FIX_FAIL, REVIEW_FIX_PASS,
    REVIEW_FLAGS, REVIEW_GRANT_TEXT, REVIEW_HEAD, REVIEW_MARKER, REVIEW_OLD_HEAD, REVIEW_PASS, SOURCE_HEAD, SOURCE_TREE,
    PullsHost, batch_pull, fix_state, fix_verifier_line, install_model_guard, lint_comment, lint_of, list_line, merge,
    parse_text, posted_body, record_state, record_text, record_verdict, review_comment, review_fn, sh,
)


record = tm.record  # bound, not imported: some bodies also use `record` as a loop variable (ruff F402)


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


class ReviewCleanMainMerge(tm.ReviewEnv):
    """A record stays done when the pull request head is one or more clean merges of main after the record's head (decision pr-review-record).
    A clean merge is a merge commit whose second parent is on origin's main and whose tree is git's clean merge
    of its parents. Any other commit after the record's head makes the record stale, as today. Each case with a negative clause first reads the
    clean merge as done: today's code reads that as stale, so the case is red on the old code for the rule under test."""

    def assert_clean_merge_done(self, fx):
        self.reviewed_line(self.reviewed_host(fx, fx.clean), fx.clean, "done",
                           "control: a clean merge of main after the reviewed head must read done, not stale, before the merge under test is read")

    def test_a_clean_merges_of_main_after_the_reviewed_head_read_done(self):
        fx = self.real_commits()
        self.reviewed_line(self.reviewed_host(fx, fx.fixed), fx.fixed, "done", "the record does not read done at its own head, so the cases below test nothing")
        out = self.reviewed_line(self.reviewed_host(fx, fx.clean), fx.clean, "done", "a clean merge of main after the reviewed head must read done, not stale")
        self.assertNotIn(REVIEW_MARKER, out, "--reviewed printed a review record, but it posts none and a clean merge needs no new one")
        self.reviewed_line(self.reviewed_host(fx, fx.clean2), fx.clean2, "done", "two clean merges of main after the reviewed head must read done, not stale")

    def test_b_a_merge_whose_tree_has_an_extra_file_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        self.reviewed_line(self.reviewed_host(fx, fx.edited), fx.edited, "stale", "a merge whose tree holds one file more than git's clean merge must not read done")

    def test_b_a_conflict_fixed_by_hand_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        self.reviewed_line(self.reviewed_host(fx, fx.conflicted), fx.conflicted, "stale", "a merge of a conflict fixed by hand must not read done")

    def test_c_a_plain_commit_after_the_reviewed_head_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        self.reviewed_line(self.reviewed_host(fx, fx.plain), fx.plain, "stale", "a plain commit after the reviewed head must read stale, as today")

    def test_c_a_plain_commit_after_a_clean_merge_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        self.reviewed_line(self.reviewed_host(fx, fx.clean_plain), fx.clean_plain, "stale",
                           "a plain commit after a clean merge must read stale: the commit read must reach every commit after the record")

    def test_c_a_clean_merge_after_a_plain_commit_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        self.reviewed_line(self.reviewed_host(fx, fx.after_plain), fx.after_plain, "stale",
                           "a clean merge whose first parent is a plain commit must read stale: the plain commit is not a clean merge")

    def test_d_a_merge_of_a_branch_on_the_base_but_not_on_main_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        host = self.reviewed_host(fx, fx.stacked, base="feat-base", compares={**fx.on_main, **fx.on_stack})
        self.reviewed_line(host, fx.stacked, "stale",
                           "a merge whose second parent is on the pull request's base but not on origin's main must not read done")
        self.assertTrue(any(first == fx.feat for first, _ in host.compare_reads), "the walk did not compare the second parent with any base, so the case tests nothing")

    def test_e_a_three_parent_merge_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        self.reviewed_line(self.reviewed_host(fx, fx.octopus), fx.octopus, "stale", "a merge with three parents must not read done")

    def test_f_a_lint_pass_on_the_reviewed_head_carries_to_a_clean_merge_of_main(self):
        # A lane-lint PASS carries across a clean merge of main that the merge tool proves: git's own merge of the two parents, so nothing else changed since the PASS.
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        record = review_comment(1, 7, record_text(head=fx.fixed, rounds=REVIEW_PASS))
        self.reviewed_line(self.reviewed_host(fx, fx.clean, comments=[record, lint_of(7, fx.fixed)]), fx.clean, "done",
                           "a lane-lint PASS of the reviewed head must carry across a clean merge of main that git proves: the merge reads no lint")

    def test_g_a_clean_merge_of_main_after_a_conflict_fixed_by_hand_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        main4 = self.git_commit(fx.main3, {"z.txt": "z\n"})
        fx.on_main[(main4, "main")] = "ahead"  # main4 is local only, so its compare is scripted as main's answer, as clean_merges_after_fixed does
        top = self.git_commit(fx.conflicted, {"z.txt": "z\n"}, main4)
        self.facts(fx, [main4, top])
        host = self.reviewed_host(fx, top)
        out = self.reviewed_line(host, top, "stale", "a clean merge of main after a conflict fixed by hand must not read done: the walk stops at the conflicted merge")
        self.assertNotIn("unknown", list_line(self, out, 7), "the stale line says unknown: the walk stopped on a read, not on the conflicted merge")
        self.assertIn((fx.main3, "main"), host.compare_reads, "the walk did not reach the conflicted merge, so the case tests nothing")

    def test_h_an_empty_commit_after_a_conflict_fixed_by_hand_reads_stale(self):
        fx = self.real_commits()
        self.assert_clean_merge_done(fx)
        top = self.git_commit(fx.conflicted, {})
        self.facts(fx, [top])
        host = self.reviewed_host(fx, top)
        out = self.reviewed_line(host, top, "stale", "an empty commit after a conflict fixed by hand must not read done: the walk stops at the conflicted merge")
        self.assertNotIn("unknown", list_line(self, out, 7), "the stale line says unknown: the walk stopped on a read, not on the conflicted merge")
        self.assertIn(top, host.commit_reads, "the walk did not read the empty commit, so the case tests nothing")

    def test_i_a_clean_merge_of_main_after_a_fix_verifier_under_an_earlier_design_fail_does_not_read_done(self):
        # Catches: the clean-merge re-read of live_review_state reading the newest record alone, so a record with no round line reads done over the
        # earlier design reviewer FAIL. The record is stale only by the clean merge of main, so that re-read decides. Control: the same chain with the
        # design reviewer PASS reads done at the clean merge.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        newest = record_text(head=fx.fixed, rounds=(), fix=(fix_verifier_line(head=fx.pre, verdict="PASS"),))
        self.assertEqual(record_state(self, newest, head=fx.fixed), "done", "scope: the newest record alone must read done at its own head")
        for design, state in (("PASS", "done"), ("FAIL", "open")):
            with self.subTest(design=design):
                earlier = record_text(head=fx.pre, rounds=("Round 1: reviewer, sonnet, PASS", f"Round 1: design-reviewer, opus, {design}"))
                comments = [review_comment(1, 7, earlier), review_comment(2, 7, newest), lint_of(7, fx.clean)]
                self.reviewed_line(self.reviewed_host(fx, fx.clean, comments=comments), fx.clean, state,
                                   f"the newest record must read {state} at the clean merge of main, with the earlier design reviewer {design}")


class LintCleanMainMergeCarry(tm.ReviewEnv, tm.RecordsEnv):
    """A lane-lint PASS carries across a clean merge of main. The merge tool proves the merge: two
    parents, the second on the base's main, git's own merge tree of its parents, and nothing else changed since the PASS. Claim or page commits may
    follow the clean merges (ruling own-868-a-lift-carry-limit), judged as the direct form judges them: a claim or page straight on the PASS, against the
    pull request's own base. A claim or page before a merge does not carry. Any other form is not carried, and a read that fails is not carried, never
    passed. The merges of main do not depend on the stamp config, and a claim does. Cases call lint_carried with its
    current signature, through the scripted host of --reviewed (reviewed_host); lint_check and --reviewed each get one case."""

    def setUp(self):
        super().setUp()
        self.use_fake_records()

    def carry(self, fx, live, passed=None, source=(), host=None, root=None, base="main"):
        """-> lint_carried's answer for pull request 7 at `live`, with a lane-lint PASS on `passed` (fx.fixed by default). `host` defaults to the
        scripted host of --reviewed, which reads commits, trees and compares from fx. `root` is the checkout git reads the merges in."""
        root = root or self.co
        host = host or self.reviewed_host(fx, live, base=base)
        host.cwd = root
        return merge.lint_carried(root, merge.DEFAULT_CONFIG, base, 7, [fx.fixed] if passed is None else list(passed), live, host, list(source))

    def test_a_a_lint_pass_carries_across_clean_merges_of_main(self):
        fx = self.real_commits()
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        self.assertTrue(self.carry(fx, claim), "control: a claim commit over the reviewed head does not carry its PASS, so the cases below prove nothing about the host")
        self.assertTrue(self.carry(fx, fx.clean), "a lane-lint PASS on the reviewed head does not carry across one clean merge of main")
        self.assertTrue(self.carry(fx, fx.clean2), "a lane-lint PASS on the reviewed head does not carry across two clean merges of main")

    def test_b_a_claim_after_clean_merges_is_carried(self):
        fx = self.real_commits()
        self.assertEqual(fx.parents[fx.clean], [fx.fixed, fx.main], "fixture: the clean merge's parents are not the reviewed head and main")
        claim = self.claim_over(fx.clean, {"docs/decisions/second.md": record("D-002", "second")})
        second = self.claim_over(claim, {"docs/decisions/third.md": record("D-003", "third")}, message="Claim record numbers\n\nRecord-claim: D-003")
        self.facts(fx, [claim, second])
        self.assertTrue(self.carry(fx, claim), "a claim commit after a clean merge of main did not carry the PASS")
        self.assertTrue(self.carry(fx, second), "two claim commits after a clean merge of main did not carry the PASS")

    def test_b_a_records_page_after_a_clean_merge_is_carried(self):
        fx = self.real_commits()
        page = self.tool_page(fx.clean)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.clean)
        self.assertTrue(self.carry(fx, page), "a generated records page after a clean merge of main did not carry the PASS")

    def test_draft_row_carries_a_lint_pass_across_a_clean_merge_with_the_head_it_passed_on(self):
        # A draft at fx.clean, whose record and lint PASS name fx.fixed, reads ready with lint pass, and its row names fx.fixed, the head the PASS was
        # on. The lint carries across the clean merge (lint_carried is the one home of the carry).
        fx = self.real_commits()
        comments = [review_comment(1, 7, record_text(head=fx.fixed, rounds=REVIEW_PASS)), lint_of(7, fx.fixed)]
        host = self.reviewed_host(fx, fx.clean, comments=comments, draft=True)
        host.cwd = self.co
        self.assertTrue(merge.lint_carried(self.co, merge.DEFAULT_CONFIG, "main", 7, [fx.fixed], fx.clean, host, []),
                        "control: the PASS on fx.fixed does not carry to fx.clean, so the row below proves nothing about the carry")
        lines, _pulls, _totals = merge.reviewed_read(host, None, ledger=[])
        self.assertRegex(list_line(self, "\n".join(lines), 7), rf"^#7 feat7 {fx.clean[:9]} ready:",
                         "scope: the draft at the clean merge does not read ready:\n" + "\n".join(lines))
        rows = {r["number"]: r for r in merge.reviewed_json(host)["rows"]}
        self.assertEqual(rows[7].get("lint"), "pass", "the row of the draft says lint %r: want 'pass', the carried PASS of fx.fixed" % (rows[7].get("lint"),))
        self.assertIn(fx.fixed, rows[7].values(), "the row of the draft does not name fx.fixed, the head its carried PASS was on: %r" % (rows[7],))

    def test_a_draft_whose_lint_pass_carries_across_a_clean_merge_is_a_batch_member(self):
        # The draft at fx.clean has its PASS on fx.fixed, which carries to it, so the set holds the draft: ready_batch_numbers reads the row's lint pass with the
        # head the PASS names. The carry is lint_carried's, the one home.
        fx = self.real_commits()
        comments = [review_comment(1, 7, record_text(head=fx.fixed, rounds=REVIEW_PASS)), lint_of(7, fx.fixed)]
        host = self.reviewed_host(fx, fx.clean, comments=comments, draft=True)
        host.cwd = self.co
        self.assertTrue(merge.lint_carried(self.co, merge.DEFAULT_CONFIG, "main", 7, [fx.fixed], fx.clean, host, []),
                        "control: the PASS on fx.fixed does not carry to fx.clean, so the set below proves nothing about the carry")
        rows = []
        lines, pulls, _totals = merge.reviewed_read(host, None, ledger=rows)
        self.assertRegex(list_line(self, "\n".join(lines), 7), rf"^#7 feat7 {fx.clean[:9]} ready:",
                         "scope: the draft at the clean merge does not read ready:\n" + "\n".join(lines))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [7], "the set holds %r: want [7]: the draft's PASS on fx.fixed carries to its clean merge of main, so it is a member" % (got,))

    def test_a_draft_whose_lint_pass_names_a_head_its_live_head_does_not_carry_is_no_member(self):
        # The stale head is fx.fixed, a real commit in the clone. The live head fx.plain is a commit on it, not a clean merge of main above it, so the PASS
        # does not carry and the draft holds no lint PASS: no member.
        fx = self.real_commits()
        comments = [review_comment(1, 7, record_text(head=fx.plain, rounds=REVIEW_PASS)), lint_of(7, fx.fixed)]
        host = self.reviewed_host(fx, fx.plain, comments=comments, draft=True)
        host.cwd = self.co
        self.assertTrue(self.has_commit(self.co, fx.fixed), "scope: the stale head fx.fixed is not in the clone, so the reader cannot read the PASS's head")
        self.assertFalse(merge.lint_carried(self.co, merge.DEFAULT_CONFIG, "main", 7, [fx.fixed], fx.plain, host, []),
                         "control: the PASS on fx.fixed carries to fx.plain, so the set below proves nothing about the stale head")
        rows = []
        lines, pulls, _totals = merge.reviewed_read(host, None, ledger=rows)
        self.assertRegex(list_line(self, "\n".join(lines), 7), rf"^#7 feat7 {fx.plain[:9]} ready:",
                         "scope: the draft at the live head does not read ready:\n" + "\n".join(lines))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [], "the set holds %r: want none: the draft's PASS names fx.fixed, which does not carry to fx.plain, so it holds no lint PASS" % (got,))

    def test_b_a_hand_edited_records_page_after_a_clean_merge_is_not_carried(self):
        fx = self.real_commits()
        generated = self.tool_page(fx.fixed)
        self.facts(fx, [generated])
        self.assert_page_scope(generated, fx.fixed)
        self.assertTrue(self.carry(fx, generated), "control: a generated records page straight on the reviewed head does not carry, the old direct form")
        hand = self.tool_page(fx.clean, hand="hand line\n")
        self.facts(fx, [hand])
        self.assert_page_scope(hand, fx.clean)
        self.assertIn("hand line", sh(self.co, "git", "show", f"{hand}:{merge.RECORDS_PAGE}"), "fixture: the page commit does not hold the hand edit")
        self.assertFalse(self.carry(fx, hand), "a hand-edited records page after a clean merge of main carried the PASS: the page is the generator's output or no carry")

    def test_c_a_plain_commit_after_a_clean_merge_is_not_carried(self):
        fx = self.real_commits()
        self.assertEqual(fx.parents[fx.clean_plain], [fx.clean], "fixture: the plain commit's parent is not the clean merge")
        self.assertFalse(self.carry(fx, fx.clean_plain), "a plain one-parent commit after a clean merge of main carried the PASS")
        mixed = self.claim_over(fx.clean, {"docs/decisions/second.md": record("D-002", "second"), "notes.txt": "n\n"})
        self.facts(fx, [mixed])
        self.assertFalse(self.carry(fx, mixed), "a claim that also changes notes.txt, after a clean merge of main, carried the PASS")
        self.assertFalse(self.carry(fx, fx.clean, passed=[]), "a clean merge of main with no PASS to carry reads as carried")

    def test_d_a_merge_with_a_hand_edit_is_not_carried(self):
        fx = self.real_commits()
        self.assertEqual(fx.parents[fx.edited], [fx.fixed, fx.main], "fixture: the edited merge's parents are not the reviewed head and main")
        self.assertFalse(self.carry(fx, fx.edited), "a merge with a hand edit on top of git's merge carried the PASS")

    def test_e_a_conflict_resolved_by_hand_is_not_carried(self):
        fx = self.real_commits()
        self.assertEqual(fx.parents[fx.conflicted], [fx.fixed, fx.main3], "fixture: the conflicted merge's parents are not the reviewed head and main3")
        self.assertFalse(self.carry(fx, fx.conflicted), "a merge of a conflict resolved by hand carried the PASS")
        claim = self.claim_over(fx.conflicted, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        self.assertTrue(self.carry(fx, claim, passed=[fx.conflicted]), "control: a claim straight on a PASS on the resolved merge does not carry")
        self.assertFalse(self.carry(fx, claim), "a claim after a merge of a conflict resolved by hand carried the PASS")

    def test_f_a_merge_of_a_branch_the_base_holds_but_main_does_not_is_not_carried(self):
        fx = self.real_commits()
        host = self.reviewed_host(fx, fx.stacked, base="feat-base", compares={**fx.on_main, **fx.on_stack})
        self.assertFalse(self.carry(fx, fx.stacked, base="feat-base", host=host),
                         "a merge of feat, which the pull request's base holds but origin's main does not, carried the PASS")

    def test_g_a_merge_git_cannot_read_is_not_carried(self):
        fx = self.real_commits()
        live = self.fork_merge(fx)  # a merge of main into a commit only this checkout holds: origin, and so a clone of it, lacks the parent
        fork = fx.parents[live][0]
        clone = self.main_only_clone()
        self.assertFalse(self.has_commit(clone, fork), "fixture: the main-only clone holds the unpushed parent, so git can read the merge")
        self.assertFalse(self.carry(fx, live, root=clone), "a merge whose parent the checkout cannot read carried the PASS")
        names_no_tree = PullsHost([batch_pull(7, fx.clean)], {}, commits=fx.parents,
                                  trees={k: v for k, v in fx.trees.items() if k != fx.clean}, compares=fx.on_main)
        self.assertIsNone(names_no_tree.commit_read(fx.clean)[1], "fixture: the host names a tree for the clean merge, so the case below tests nothing")
        self.assertFalse(self.carry(fx, fx.clean, host=names_no_tree), "a merge whose tree the host cannot name carried the PASS")

    def test_h_a_walk_of_clean_merges_reads_exactly_the_cap_and_no_more(self):
        fx = self.real_commits()
        cap = merge.REVIEW_MERGE_WALK
        merges = self.clean_merges_after_fixed(fx, cap + 1)
        self.assertTrue(self.is_ancestor(fx.fixed, merges[cap - 1]), "fixture: the cap-th merge does not sit on the reviewed head")
        self.assertTrue(self.carry(fx, merges[cap - 1]), "%d clean merges of main after the reviewed head, the walk's cap, do not carry the PASS" % cap)
        self.assertFalse(self.carry(fx, merges[cap]), "%d clean merges of main after the reviewed head, past the walk's cap, carried the PASS" % (cap + 1))

    def test_i_an_equal_tree_source_pass_still_carries(self):
        fx = self.real_commits()
        twin = sh(self.co, "git", "commit-tree", fx.trees[fx.fixed], "-p", fx.main, "-m", "A replacement with the reviewed head's tree")
        self.facts(fx, [twin])
        self.assertEqual(fx.trees[twin], fx.trees[fx.fixed], "fixture: the replacement does not hold the reviewed head's tree")
        self.assertTrue(self.carry(fx, twin, source=[fx.fixed]), "a replacement whose tree equals its source's reviewed head lost the source's PASS")
        self.assertFalse(self.carry(fx, twin, source=[fx.clean]), "a source PASS on a head with another tree carried to the replacement")

    def test_j_the_join_goes_ahead_on_a_clean_merge_of_main_with_the_lint_on_the_reviewed_head(self):
        fx = self.real_commits()
        host = self.reviewed_host(fx, fx.clean, comments=[lint_of(7, fx.clean)])
        branch = host.pr(7)["branch"]
        sh(self.co, "git", "push", "-q", "-f", "origin", f"{fx.clean}:refs/heads/{branch}")
        self.assertEqual(sh(self.co, "git", "ls-remote", "origin", f"refs/heads/{branch}").split()[0], fx.clean, "fixture: origin's pull request branch is not the clean merge")
        try:
            merge.lint_check(host, 7, host.pr(7), self.co, merge.DEFAULT_CONFIG)  # control: the lint on the live head, no carry
        except merge.Stop as e:
            self.fail("control: the join refused a clean merge whose own lane lint PASS is on it: " + str(e))
        host = self.reviewed_host(fx, fx.clean, comments=[lint_of(7, fx.fixed)])
        try:
            merge.lint_check(host, 7, host.pr(7), self.co, merge.DEFAULT_CONFIG)
        except merge.Stop as e:
            self.fail("the join refused a clean merge of main whose lane lint PASS is on the reviewed head: " + str(e))

    def test_k_a_clean_merge_carries_when_the_base_has_no_record_kinds(self):
        fx = self.real_commits()
        # A stacked pull request: its own base has no record kinds and main has them. A claim is judged against the pull request's base.
        stacked_base = self.git_commit(fx.seed, {".github/stamp.json": json.dumps(dict(CONFIG, kinds=[]))})
        sh(self.co, "git", "push", "-q", "origin", f"{stacked_base}:refs/heads/no-kinds-base")
        sh(self.co, "git", "fetch", "-q", "origin")
        merged_claim = self.claim_over(fx.clean, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [merged_claim])
        with unittest.mock.patch.object(merge, "default_branch", return_value="main"):
            self.assertTrue(self.carry(fx, fx.clean, base="no-kinds-base"), "control: a clean merge of main does not carry on the stacked pull request")
            self.assertFalse(self.carry(fx, merged_claim, base="no-kinds-base"),
                             "a claim after a clean merge of main carried the PASS on a pull request whose own base has no record kinds")
        self.base_without_kinds(fx)
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        self.assertFalse(self.carry(fx, claim), "fixture: a claim carries under a base with no record kinds, so the case below proves nothing about the stamp config")
        self.assertTrue(self.carry(fx, fx.clean), "a clean merge of main does not carry the PASS when the base has no record kinds")
        page = self.tool_page(fx.clean)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.clean)
        self.assertTrue(self.carry(fx, page), "a records page after a clean merge of main did not carry the PASS when the base has no record kinds")
        after = self.claim_over(fx.clean, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [after])
        self.assertFalse(self.carry(fx, after), "a claim after a clean merge of main carried the PASS under a base with no record kinds")

    def test_l_a_reviewed_line_reads_no_lint_when_the_live_merge_is_unreadable(self):
        fx = self.real_commits()
        live = self.fork_merge(fx)
        clone = self.main_only_clone()

        def line_with_lint(lint_head):
            """-> the `merge --reviewed` line of pull request 7 at `live` in the clone: its record is at `live`, so it reads done at its own head."""
            host = self.reviewed_host(fx, live, comments=[review_comment(1, 7, record_text(head=live, rounds=REVIEW_PASS)), lint_of(7, lint_head)])
            host.cwd = clone
            rc, out, err = self.run_args("--reviewed", host=host)
            self.assertEqual(rc, 0, out + err)
            return list_line(self, out, 7)
        self.assertRegex(line_with_lint(live), rf"^#7 feat7 {live[:9]} done: ", "control: the record at the live head does not read done with its own lint")
        self.assertRegex(line_with_lint(fx.fixed), rf"^#7 feat7 {live[:9]} no lint: ",
                         "a lane-lint PASS on the reviewed head carried to a merge the checkout cannot read, so the line does not read no lint")

    def test_m_a_plain_commit_before_a_clean_merge_is_not_carried(self):
        fx = self.real_commits()
        self.assertEqual(fx.parents[fx.after_plain], [fx.plain, fx.main], "fixture: the clean merge's first parent is not the plain commit")
        self.assertFalse(self.carry(fx, fx.after_plain), "a clean merge of main on a plain commit carried the PASS of the reviewed head")
        changes = {"docs/decisions/second.md": record("D-002", "second")}
        claim = self.claim_over(fx.fixed, changes)
        merged = self.git_commit(claim, {"b.txt": "b\n"}, fx.main)  # claim, then a clean merge of main
        page = self.tool_page(merged)
        first = self.claim_over(fx.clean, changes)
        again = self.git_commit(first, {"c.txt": "c\n"}, fx.main2)  # clean merge, claim, clean merge
        self.facts(fx, [claim, merged, page, first, again])
        for a, b, top in ((claim, fx.main, merged), (first, fx.main2, again)):
            self.assertEqual(self.git_merged(a, b), (0, fx.trees[top]), "fixture: the merge is not git's clean merge")
        for passed, merge_top, top, what in ((claim, merged, page, "claim, merge, page"), (first, again, again, "merge, claim, merge")):
            with self.subTest(what=what):
                self.assertTrue(self.carry(fx, merge_top, passed=[passed]), f"control: a PASS on the claim of {what} does not carry to the merge above it")
                self.assertFalse(self.carry(fx, top), f"{what} carried the PASS of the reviewed head: a claim before a merge does not carry")

    def test_p_a_default_branch_failure_is_not_carried_and_never_falls_back_to_the_pull_request_base(self):
        fx = self.real_commits()
        stacked = self.reviewed_host(fx, fx.stacked, base="feat-base", compares={**fx.on_main, **fx.on_stack})
        clean = self.reviewed_host(fx, fx.clean, base="feat-base", compares={**fx.on_main, **fx.on_stack})
        with unittest.mock.patch.object(merge, "default_branch", return_value="main"):
            self.assertTrue(self.carry(fx, fx.clean, base="feat-base", host=clean), "control: a clean merge of main does not carry on a stacked pull request while the default branch reads main")
        with unittest.mock.patch.object(merge, "default_branch", side_effect=merge.Stop("fixture: the default branch cannot be read")):
            self.assertFalse(self.carry(fx, fx.stacked, base="feat-base", host=stacked),
                             "a merge of the pull request's base carried the PASS when the default branch cannot be read: the carry must not fall back to the base")

    def test_q_an_unknown_merge_state_in_the_walk_is_not_carried(self):
        fx = self.real_commits()
        fork = self.git_commit(fx.main, {"n.txt": "n\n"})  # a commit of main that only this checkout holds
        fx.on_main[(fork, "main")] = "ahead"
        tree = sh(self.co, "git", "merge-tree", "--write-tree", fx.fixed, fork).split()[0]  # git's own merge of the reviewed head and fork
        live = sh(self.co, "git", "commit-tree", tree, "-p", fx.fixed, "-p", fork, "-m", "fixture")
        self.facts(fx, [fork, live])
        self.assertEqual(fx.parents[live], [fx.fixed, fork], "fixture: the merge's parents are not the reviewed head and the unpushed commit")
        self.assertTrue(self.carry(fx, live), "control: git reads this merge in the checkout, and a clean merge of main on the reviewed head carries")
        clone = self.main_only_clone()
        self.assertFalse(self.has_commit(clone, fork), "fixture: the main-only clone holds the unpushed commit, so git can read the merge")
        self.assertFalse(self.carry(fx, live, root=clone), "a merge whose merge state is unknown carried the PASS: an unknown read is no carry")

    def generated_page_carries(self, fx):
        """-> the generator's records page committed straight on the linted head, after its scope checks, and asserts that it carries the PASS. On a
        base with no record kinds the old code refuses every claim, so this carry is the one red assert the no-kinds cases below share."""
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        self.assertTrue(self.carry(fx, page), "a generator-proved records page directly over the linted head did not carry the PASS on a base with no record kinds")
        return page

    def test_r_a_generated_page_on_the_linted_head_carries_when_the_base_has_no_record_kinds(self):
        fx = self.real_commits()
        self.base_without_kinds(fx)
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        self.assertFalse(self.carry(fx, claim), "control: a claim commit over the linted head carried the PASS on a base with no record kinds")
        self.generated_page_carries(fx)

    def test_s_a_page_subject_commit_with_another_file_and_a_hand_edited_page_are_not_carried_when_the_base_has_no_record_kinds(self):
        fx = self.real_commits()
        self.base_without_kinds(fx)
        self.generated_page_carries(fx)
        page_and_notes = self.tool_page(fx.fixed, changes={"notes.txt": "notes\n"})
        self.facts(fx, [page_and_notes])
        self.assert_page_scope(page_and_notes, fx.fixed, files=[merge.RECORDS_PAGE, "notes.txt"])
        self.assertFalse(self.carry(fx, page_and_notes), "a generated records page that also touches notes.txt carried the PASS on a base with no record kinds")
        hand = self.tool_page(fx.fixed, hand="hand line\n")
        self.facts(fx, [hand])
        self.assert_page_scope(hand, fx.fixed)
        self.assertIn("hand line", sh(self.co, "git", "show", f"{hand}:{merge.RECORDS_PAGE}"), "fixture: the page commit does not hold the hand edit")
        self.assertFalse(self.carry(fx, hand), "a hand-edited records page carried the PASS on a base with no record kinds")

    def test_t_the_join_accepts_a_generated_page_over_a_lint_pass_when_the_base_has_no_record_kinds(self):
        fx = self.real_commits()
        self.base_without_kinds(fx)
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        live = self.reviewed_host(fx, page, comments=[lint_of(7, page)])
        try:
            merge.lint_check(live, 7, live.pr(7), self.co, merge.DEFAULT_CONFIG)  # control: a lint PASS on the live head needs no carry
        except merge.Stop as e:
            self.fail("control: the join refused a records page whose own lane lint PASS is on it: " + str(e))
        host = self.reviewed_host(fx, page, comments=[lint_of(7, fx.fixed)])
        branch = host.pr(7)["branch"]
        sh(self.co, "git", "push", "-q", "-f", "origin", f"{page}:refs/heads/{branch}")
        self.assertEqual(sh(self.co, "git", "ls-remote", "origin", f"refs/heads/{branch}").split()[0], page, "fixture: origin's pull request branch is not the records page")
        try:
            merge.lint_check(host, 7, host.pr(7), self.co, merge.DEFAULT_CONFIG)
        except merge.Stop as e:
            self.fail("the join refused a generated records page over the lint PASS of the reviewed head, on a base with no record kinds: " + str(e))


class ReviewUnknownReads(tm.ReviewEnv):
    """A commit the checkout lacks reads unknown, never a conflict. A main-only clone fetches origin's heads once when a parent is missing, so a
    head on origin reads done there, while a commit that only a fork holds stays unknown: the record reads stale with the word unknown, and a fix
    check on that merge exits 2 (decision pr-review-record; merge/merge.py merge_tree; merge/merge_review_read.py merge_state and live_review_state)."""

    def test_a_commit_the_checkout_lacks_reads_unknown_not_conflict(self):
        fx = self.real_commits()
        clone = self.main_only_clone()
        self.assertFalse(self.has_commit(clone, fx.fixed), "fixture: the main-only clone holds fixed, so the read below is not of a missing commit")
        state, _files = merge.conflicting_files(self.co, fx.fixed, fx.main3)
        self.assertEqual(state, "conflict", "control: two commits the checkout holds, and that conflict, read %r, not conflict" % state)
        state, _files = merge.conflicting_files(clone, fx.fixed, fx.main3)
        self.assertEqual(state, "unknown", "a merge of a commit the checkout lacks read %r, not unknown: a missing commit is no conflict" % state)

    def test_a_head_on_origin_reads_done_in_a_main_only_clone(self):
        fx = self.real_commits()
        clone = self.main_only_clone()
        self.assertFalse(self.has_commit(clone, fx.fixed), "fixture: the main-only clone holds fixed, so the fetch of origin's heads is not tested")
        host = self.reviewed_host(fx, fx.clean)
        host.cwd = clone
        self.reviewed_line(host, fx.clean, "done", "a clean merge whose parent is on origin must read done in a main-only clone: one fetch of origin's heads brings it")

    def test_a_fork_head_reads_stale_and_says_unknown(self):
        fx = self.real_commits()
        live = self.fork_merge(fx)
        fork = fx.parents[live][0]
        clone = self.main_only_clone()
        self.assertTrue(self.has_commit(self.co, fork), "fixture: the checkout lacks the fork commit")
        self.assertFalse(self.has_commit(clone, fork), "fixture: the main-only clone holds the fork commit, so no fetch can hide the missing commit")
        host = self.reviewed_host(fx, live)
        host.cwd = clone
        out = self.reviewed_line(host, live, "stale", "a fork head the checkout cannot read must read stale")
        self.assertIn("unknown", list_line(self, out, 7), "the stale line does not say unknown, so a failed read reads as a plain stale record")

    def test_a_fix_verifier_on_a_merge_git_cannot_read_exits_two(self):
        fx = self.real_commits()
        live = self.fork_merge(fx)
        fork = fx.parents[live][0]
        clone = self.main_only_clone()
        # The earlier record reads done on its own head with a PASS fix check, so only the merge's read can refuse the new fix check.
        prior = review_comment(1, 7, record_text(head=fork, rounds=REVIEW_PASS, fix=(fix_verifier_line(head=fx.pre),)))
        host = self.record_host(prior, head=live, commits=fx.parents, trees=fx.trees, compares=fx.on_main)
        host.cwd = clone
        rc, out, err = self.run_args("7", "--review-record", "--head", live, *REVIEW_FLAGS[:-1], "1:reviewer:sonnet:PASS",
                                     "--fix-check", f"{fork}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS", host=host)
        self.assertEqual(rc, 2, "a fix check on a merge git cannot read was accepted (rc %r):\n%s%s" % (rc, out, err))
        self.assertIn("unknown", err, "the refusal does not say the merge is unknown:\n" + err)
        self.assertNotIn(REVIEW_MARKER, out, "a refused fix check still printed a record")


class ReviewCleanMainWalk(tm.ReviewEnv):
    """The walk over clean merges of main reads at most REVIEW_MERGE_WALK merge commits (50). A record reads done for a head 50 merges on, and
    stale for one 51 on, and the walk costs one commit read and one compare for each merge commit (decision pr-review-record)."""

    def test_fifty_clean_merges_read_done_and_fifty_one_read_stale(self):
        cap = merge.REVIEW_MERGE_WALK
        fx = self.real_commits()
        merges = self.clean_merges_after_fixed(fx, cap + 1)
        with self.subTest("the cap"):
            self.reviewed_line(self.reviewed_host(fx, merges[cap - 1]), merges[cap - 1], "done",
                               "%d clean merges of main after the reviewed head must read done: the walk reads that many commits" % cap)
        with self.subTest("one past the cap"):
            out = self.reviewed_line(self.reviewed_host(fx, merges[cap]), merges[cap], "stale",
                                     "%d clean merges of main after the reviewed head must read stale, past the walk's cap" % (cap + 1))
            self.assertNotIn("unknown", list_line(self, out, 7), "the stale line says unknown: the walk stopped on a read, not on the cap")

    def test_a_clean_merges_after_the_head_read_one_commit_and_one_compare_per_merge_commit(self):
        fx = self.real_commits()
        merges = self.clean_merges_after_fixed(fx, 3)
        host = self.reviewed_host(fx, merges[-1])
        self.reviewed_line(host, merges[-1], "done", "fixture: three clean merges of main after the reviewed head do not read done")
        self.assertEqual(host.commit_reads, list(reversed(merges)), "the walk reads the commits %r, not one read of each merge commit, newest first"
                         % host.commit_reads)
        holds = [c for c in host.compare_reads if c[1] == "main"]
        self.assertEqual(holds, [(fx.parents[m][1], "main") for m in reversed(merges)],
                         "the walk does not compare each merge's second parent with main once, newest first")


class ReviewEmptyCommits(tm.ReviewEnv):
    """An empty commit makes the record stale, after the reviewed head or after a clean merge of main. Only clean merges of main keep a record:
    owner, Nov 10 14:07 CST ("a review log survives a clean main merge"), and waiting-page item 514, option b, Nov 11 14:38 CST, which drops the
    reading that an empty commit keeps it too."""

    def test_an_empty_commit_on_the_reviewed_head_reads_stale(self):
        fx = self.real_commits()
        self.reviewed_line(self.reviewed_host(fx, fx.fixed), fx.fixed, "done",
                           "control: the record does not read done at its own head, so the case below tests nothing")
        out = self.reviewed_line(self.reviewed_host(fx, fx.empty), fx.empty, "stale",
                                 "an empty commit on the reviewed head must read stale: only clean merges of main keep a record")
        self.assertNotIn("unknown", list_line(self, out, 7), "the stale line says unknown: a failed read stands in for the empty commit's rule")

    def test_an_empty_commit_after_a_clean_merge_of_main_reads_stale(self):
        fx = self.real_commits()
        self.reviewed_line(self.reviewed_host(fx, fx.clean), fx.clean, "done",
                           "control: a clean merge of main after the reviewed head must read done, before the case below is read")
        out = self.reviewed_line(self.reviewed_host(fx, fx.clean_empty), fx.clean_empty, "stale",
                                 "an empty commit after a clean merge of main must read stale: only clean merges of main keep a record")
        self.assertNotIn("unknown", list_line(self, out, 7), "the stale line says unknown: a failed read stands in for the empty commit's rule")


class ReviewPastHead(tm.ReviewEnv):
    """`merge <pr> --review-record --head SHA` takes an earlier head of the pull request, one the pull request had before its live head (decision
    pr-review-record). A head the pull request never had is still refused. The live head's own record is the control for both cases."""

    def host_at(self, fx, live):
        """Pull request 7 at `live`, with the repo's commits, trees and compares as fx gives them, and no review comments."""
        return PullsHost([batch_pull(7, live)], {}, commits=fx.parents, trees=fx.trees, compares=fx.on_main)

    def record_argv(self, head):
        """The argv of a first-round PASS record for pull request 7 at `head`."""
        return ("7", "--review-record", "--head", head, "--round", "1:reviewer:sonnet:PASS")

    def test_a_record_for_an_earlier_head_of_the_pull_request_is_accepted(self):
        # fixed is a commit the pull request had before plain, its live head: plain is a commit on fixed. The record is for fixed.
        fx = self.real_commits()
        host = self.host_at(fx, fx.plain)
        rc, out, err = self.run_args(*self.record_argv(fx.plain), host=host)
        self.assertEqual(rc, 0, "control: the live head's own record was refused:\n" + out + err)
        rc, out, err = self.run_args(*self.record_argv(fx.fixed), host=host)
        self.assertEqual(rc, 0, "a record for an earlier head of the pull request was refused:\n" + out + err)
        self.assertEqual(parse_text(self, posted_body(self, out))["head"], fx.fixed)

    def test_a_record_for_a_head_the_pull_request_never_had_is_refused(self):
        # feat is a branch off seed. Its commit is in no history of plain, so the pull request never had it.
        fx = self.real_commits()
        host = self.host_at(fx, fx.plain)
        rc, out, err = self.run_args(*self.record_argv(fx.plain), host=host)
        self.assertEqual(rc, 0, "control: the live head's own record was refused:\n" + out + err)
        rc, out, err = self.run_args(*self.record_argv(fx.feat), host=host)
        self.assertNotEqual(rc, 0, "a record for a head the pull request never had was accepted:\n" + out + err)
        self.assertNotIn(REVIEW_MARKER, out, "a refused record still printed a record")
        self.assertIn("the pull request head is", err, "the refusal does not name the head mismatch:\n" + err)
        self.assertNotIn("Traceback", err)

    def test_a_head_that_main_holds_is_refused_as_a_past_head(self):
        # after_main is a commit on main's second commit, which main holds. The walk from the live head reaches main2 before any other commit, and
        # main holds main2, so the walk stops there: main2 is no past head of the pull request.
        fx = self.real_commits()
        after_main = self.git_commit(fx.main2, {"g.txt": "g\n"})
        host = PullsHost([batch_pull(7, after_main)], {}, commits={**fx.parents, after_main: [fx.main2]}, trees=fx.trees, compares=fx.on_main)
        rc, out, err = self.run_args(*self.record_argv(after_main), host=host)
        self.assertEqual(rc, 0, "control: the live head's own record was refused:\n" + out + err)
        rc, out, err = self.run_args(*self.record_argv(fx.main2), host=host)
        self.assertNotEqual(rc, 0, "a record for a head main holds was accepted as a past head:\n" + out + err)
        self.assertNotIn(REVIEW_MARKER, out, "a refused record still printed a record")
        self.assertIn("not the reviewed", err, "the refusal does not name the head mismatch:\n" + err)
        self.assertNotIn("Traceback", err)


OLDER_SOURCE_HEAD = "4d" * 20  # an earlier head of the source, which holds SOURCE_TREE too; its record is older than the one at SOURCE_HEAD


class ReplacementCarry(tm.ReviewEnv):
    """`merge --reviewed` reads a replacement pull request (its body names `Replaces #6`) with the newest record on #6 and #6's lane-lint PASS,
    when the tree of #6's record head equals the tree of the replacement's live head (step review-carries-by-tree; decision pr-review-record).
    The carried record reads as it reads at its own head: a carry changes the head test only. #6 is in no open-pull-request list here, so the
    carry must not need #6 to be open. Every host holds root commits and the trees the case names, so no git read runs, except in the
    merge_carry cases: those build real commits (merge_carry_fixture), so merge-tree reads real objects.
    Case 1 is the control for 2 to 4, which change one thing each; 6a is the control for 6b."""

    def carry_host(self, *comments, body=REPLACES_BODY, tree=SOURCE_TREE, per_issue=None, per_issue_error=None):
        """Pull request 7 at REVIEW_HEAD, tree `tree`, with its body and the comments given. The source's heads SOURCE_HEAD and OLDER_SOURCE_HEAD
        hold SOURCE_TREE. `per_issue` maps an issue number to the comments `issues/<n>/comments` answers (the source's, when the repo-wide list lacks them)."""
        heads = (REVIEW_HEAD, SOURCE_HEAD, OLDER_SOURCE_HEAD)
        return PullsHost([batch_pull(7, REVIEW_HEAD)], {}, comments=list(comments), bodies={7: body}, commits={h: [] for h in heads},
                         trees={REVIEW_HEAD: tree, SOURCE_HEAD: SOURCE_TREE, OLDER_SOURCE_HEAD: SOURCE_TREE}, per_issue=per_issue,
                         per_issue_error=per_issue_error)

    def source_record(self, head=SOURCE_HEAD, **kw):
        """The record of the source, #6, at `head` (SOURCE_HEAD unless named), on #6's own issue. `kw` goes to record_text (rounds, net, fix)."""
        return review_comment(1, REPLACES_SOURCE, record_text(n=REPLACES_SOURCE, head=head, **{"rounds": REVIEW_PASS, **kw}))

    def source_lint(self):
        """The lane-lint PASS of the source at SOURCE_HEAD."""
        return lint_of(REPLACES_SOURCE, SOURCE_HEAD)

    def source_issue(self, *comments):
        """The source's own comment list, #6's, as `per_issue` takes it: the comments the source's issue holds, oldest first. A carry reads them here."""
        return {REPLACES_SOURCE: list(comments)}

    def assert_not_done(self, out, msg):
        """Pull request 7's line does not read done."""
        self.assertNotRegex(out, r"(?m)^#7 .* done: ", msg + ":\n" + out)

    def test_replacement_1_a_same_tree_takes_the_source_record_and_lint_and_reads_done(self):
        host = self.carry_host(per_issue=self.source_issue(self.source_record(), self.source_lint()))
        self.reviewed_line(host, REVIEW_HEAD, "done", "a same-tree replacement did not take its source's record and lint PASS")

    def test_replacement_2_a_different_tree_is_not_carried(self):
        host = self.carry_host(per_issue=self.source_issue(self.source_record(), self.source_lint()), tree=OTHER_TREE)
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assert_not_done(out, "a replacement whose tree differs from its source's read done")

    def test_replacement_3_a_same_tree_without_a_replaces_line_is_not_carried(self):
        for label, body in (("no body", ""), ("a body that names #6 without Replaces", "Fixes #6\n"), ("a body that names itself", "Replaces #7\n")):
            with self.subTest(label=label):
                rc, out, err = self.run_args("--reviewed", host=self.carry_host(per_issue=self.source_issue(self.source_record(), self.source_lint()), body=body))
                self.assertEqual(rc, 0, out + err)
                self.assert_not_done(out, f"a same-tree replacement with {label} read done")

    def test_replacement_4_a_source_record_whose_pr_line_names_another_number_is_not_carried(self):
        misfiled = review_comment(1, REPLACES_SOURCE, record_text(n=9, head=SOURCE_HEAD, rounds=REVIEW_PASS))  # on #6's issue, but PR: #9
        rc, out, err = self.run_args("--reviewed", host=self.carry_host(per_issue=self.source_issue(misfiled, self.source_lint())))
        self.assertEqual(rc, 0, out + err)
        self.assert_not_done(out, "a source record whose PR line names #9 was carried to #7")

    def test_replacement_5a_a_held_or_failed_source_never_reads_done_on_the_replacement(self):
        failed_fix = fix_verifier_line(verdict="FAIL", head="1e" * 20)
        for label, record in (("held", self.source_record(net="negative")), ("a failed fix check", self.source_record(fix=(failed_fix,)))):
            with self.subTest(label=label):
                rc, out, err = self.run_args("--reviewed", host=self.carry_host(per_issue=self.source_issue(record, self.source_lint())))
                self.assertEqual(rc, 0, out + err)
                self.assert_not_done(out, f"a replacement read done from a source whose record is {label}")

    def test_replacement_5b_a_negative_source_record_reads_open_on_the_replacement(self):
        self.reviewed_line(self.carry_host(per_issue=self.source_issue(self.source_record(net="negative"), self.source_lint())), REVIEW_HEAD, "open",
                           "the carried record does not read its own verdict, open, on the replacement")

    def test_replacement_5d_an_owner_accepted_source_record_reads_no_record_on_the_replacement(self):
        # the owner's line is no line of the form, so the source record does not parse: the replacement has no record, and reads no done
        record = self.source_record(net="negative", fix=(f"Owner accepted: own-{REPLACES_SOURCE}-a, {ACCEPT_AT}",))
        self.reviewed_line(self.carry_host(per_issue=self.source_issue(record, self.source_lint())), REVIEW_HEAD, "no record",
                           "a carried source record with the owner's line reads other than no record on the replacement")

    def test_replacement_5c_a_failed_fix_verifier_on_the_source_reads_open_on_the_replacement(self):
        failed_fix = fix_verifier_line(verdict="FAIL", head="1e" * 20)
        self.reviewed_line(self.carry_host(per_issue=self.source_issue(self.source_record(fix=(failed_fix,)), self.source_lint())), REVIEW_HEAD, "open",
                           "the carried record does not read its own verdict, open, on the replacement")

    def test_replacement_6a_a_same_tree_source_lint_pass_counts_for_the_replacement(self):
        # the replacement has its own done record at its live head, so only the lint differs between 6a and 6b
        own = review_comment(2, 7, record_text(head=REVIEW_HEAD, rounds=REVIEW_PASS))
        self.reviewed_line(self.carry_host(own, per_issue=self.source_issue(self.source_lint())), REVIEW_HEAD, "done",
                           "a same-tree source's lane-lint PASS did not count for the replacement's head")

    def test_replacement_6b_a_different_tree_source_lint_pass_does_not_count(self):
        own = review_comment(2, 7, record_text(head=REVIEW_HEAD, rounds=REVIEW_PASS))
        self.reviewed_line(self.carry_host(own, per_issue=self.source_issue(self.source_lint()), tree=OTHER_TREE), REVIEW_HEAD, "no lint",
                           "a lint PASS on a source whose tree differs counted for the replacement")

    def test_round2_case1_a_window_holding_only_a_fail_on_the_source_still_reads_the_source_in_full(self):
        # The repo-wide window holds one FAIL lint of #6 and no other comment of #6. The record and the PASS sit in #6's own list, which the carry reads.
        window = [lint_comment(601, SOURCE_HEAD, verdict="FAIL", n=REPLACES_SOURCE)]
        full = [self.source_record(), self.source_lint()]
        self.reviewed_line(self.carry_host(*window, per_issue={REPLACES_SOURCE: full}), REVIEW_HEAD, "done",
                           "a window that held only a FAIL of the source was taken as the source's whole list, so its record did not carry")

    def test_round2_case2_a_crlf_body_names_its_source(self):
        # A body written by a CRLF client ends each line in \r\n. Its Replaces line still names #6.
        body = "Replaces #6\r\n\r\nThe same change, re-cut.\r\n"
        self.reviewed_line(self.carry_host(per_issue=self.source_issue(self.source_record(), self.source_lint()), body=body), REVIEW_HEAD, "done",
                           "a Replaces line ending in CRLF did not name its source, so nothing carried")

    def test_round2_the_newest_source_record_is_the_last_row_the_source_read_gives(self):
        # The source's own list, oldest first as an issue's comments come: an older FAIL record at OLDER_SOURCE_HEAD, then the PASS record at SOURCE_HEAD.
        # The carry takes the last row, so the PASS carries. Control: the window is empty, so the per-issue read is the one that runs.
        older = review_comment(1, REPLACES_SOURCE, record_text(n=REPLACES_SOURCE, head=OLDER_SOURCE_HEAD, rounds=REVIEW_FAILED_THREE),
                               created="2026-10-01T00:00:00Z")
        newer = review_comment(2, REPLACES_SOURCE, record_text(n=REPLACES_SOURCE, head=SOURCE_HEAD, rounds=REVIEW_PASS),
                               created="2026-10-02T00:00:00Z")
        self.reviewed_line(self.carry_host(per_issue={REPLACES_SOURCE: [older, newer, self.source_lint()]}), REVIEW_HEAD, "done",
                           "the carry did not take the last record of the source's list, its newest")

    def join(self, host):
        """The join's lane-lint check for pull request 7 (lint_check), on the host's own read of pull request 7."""
        return merge.lint_check(host, 7, host.pr(7), self.co, merge.DEFAULT_CONFIG)

    def test_round2_case4_the_join_carries_the_source_lint_by_tree_and_refuses_a_different_tree(self):
        # The replacement has no lint of its own, and the repo-wide window holds none of #6's comments, so the per-issue read of #6 runs.
        per_issue = {REPLACES_SOURCE: [self.source_lint()]}
        host = self.carry_host(per_issue=per_issue)
        try:
            self.join(host)  # no Stop: the source's PASS carries by tree
        except merge.Stop as e:  # a refusal of a join that should carry is a failure that names it, not an error
            self.fail("the join refused a head whose tree matches its source's lane-lint PASS: " + str(e))
        self.assertIn(f"issues/{REPLACES_SOURCE}/comments", [rel for rel, _ in host.list_calls], "the join did not read the source's own comment list")
        host = self.carry_host(per_issue=per_issue, tree=OTHER_TREE)
        with self.assertRaises(merge.Stop) as refused:
            self.join(host)
        self.assertIn("not ready to join", str(refused.exception), "a different tree joined on the source's lint")

    def unknown_line(self, host, msg):
        """`merge --reviewed` on `host`: pull request 7's line reads unknown, and no state of it reads done."""
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} unknown: ", msg + ":\n" + out)

    def test_round3_1a_an_unreadable_source_never_reads_done(self):
        # The replacement holds its own lane-lint PASS at its head, so a carry that read done would print done. An unread source must print unknown.
        lint_own = lint_of(7, REVIEW_HEAD)
        with self.subTest(read="the source's list"):
            host = self.carry_host(lint_own, per_issue_error={REPLACES_SOURCE: "reading the comments of #6 failed"})
            self.unknown_line(host, "an unreadable source list carried as done")
        with self.subTest(read="the source's tree"):
            # the source head is not in the commit reads, so its commit read answers 404 and the tree is unknown
            host = PullsHost([batch_pull(7, REVIEW_HEAD)], {}, comments=[lint_own], bodies={7: REPLACES_BODY}, commits={REVIEW_HEAD: []},
                             trees={REVIEW_HEAD: SOURCE_TREE}, per_issue={REPLACES_SOURCE: [self.source_record(), self.source_lint()]})
            self.unknown_line(host, "an unreadable source tree carried as done")

    def test_round3_1b_a_lint_whose_tree_read_fails_does_not_carry(self):
        # The replacement has its own done record, so only the source's lint could carry. Its tree read fails: the lint must not carry.
        own = review_comment(2, 7, record_text(head=REVIEW_HEAD, rounds=REVIEW_PASS))
        host = PullsHost([batch_pull(7, REVIEW_HEAD)], {}, comments=[own], bodies={7: REPLACES_BODY}, commits={REVIEW_HEAD: []},
                         trees={REVIEW_HEAD: SOURCE_TREE}, per_issue={REPLACES_SOURCE: [self.source_lint()]})
        self.reviewed_line(host, REVIEW_HEAD, "no lint", "a lint whose tree could not be read carried to the replacement's head")

    def test_round3_1d_two_commits_that_name_no_tree_are_not_the_same_tree(self):
        # Neither head's commit read names a tree, so no tree can match: the carry is unknown, and it must not print done.
        lint_own = lint_of(7, REVIEW_HEAD)
        host = PullsHost([batch_pull(7, REVIEW_HEAD)], {}, comments=[lint_own], bodies={7: REPLACES_BODY}, commits={REVIEW_HEAD: [], SOURCE_HEAD: []},
                         trees={}, per_issue={REPLACES_SOURCE: [self.source_record(), self.source_lint()]})
        self.unknown_line(host, "two commits that name no tree counted as one tree")

    def test_round3_3a_two_different_sources_name_no_source(self):
        # The lines name #6 and #9 in either order. Nothing guesses the lower number: no source, so nothing carries.
        for label, body in (("6 then 9", "Replaces #6\nReplaces #9\n"), ("9 then 6", "Replaces #9\nReplaces #6\n")):
            with self.subTest(label=label):
                host = self.carry_host(per_issue=self.source_issue(self.source_record(), self.source_lint()), body=body)
                rc, out, err = self.run_args("--reviewed", host=host)
                self.assertEqual(rc, 0, out + err)
                self.assert_not_done(out, f"two different source numbers ({label}) carried the record of #6")

    def test_round3_3b_a_carries_line_names_its_source(self):
        # The Carries alias of the Replaces line names the same source, so a replacement that uses it carries too.
        self.reviewed_line(self.carry_host(per_issue=self.source_issue(self.source_record(), self.source_lint()), body="Carries #6\n"),
                           REVIEW_HEAD, "done", "a Carries #6 line did not name its source")

    def merge_carry_host(self, fx, live, *source_comments, **kw):
        """Pull request 7 at `live`, a replacement whose body says `Replaces #6`, with the commits and trees of `fx`, and #6's own comment list as
        `source_comments` give it. Git runs in the checkout (host.cwd), so merge-tree reads the fixture's objects. `kw` goes to PullsHost."""
        host = PullsHost([batch_pull(7, live)], {}, bodies={7: REPLACES_BODY}, commits=fx.parents, trees=fx.trees,
                         per_issue={REPLACES_SOURCE: list(source_comments)}, **kw)
        host.cwd = self.co
        return host

    def merge_carried(self, host, live):
        """-> (state, why) of pull request 7 at `live` with no record of its own, carried from #6: live_review_state, which the line and the fix
        verifier's read both reach through the same carry."""
        return review_fn(self, "live_review_state")(host, None, live, "main", source=REPLACES_SOURCE)

    def merge_carry_review_args(self, live, fix):
        """The argv of `merge 7 --review-record` at `live`, with the fix verifier `fix` as its `--fix-check` value."""
        return ("7", "--review-record", *REVIEW_FLAGS, "--head", live, "--fix-check", fix)

    def test_merge_carry_1_a_live_tree_that_is_git_merge_of_record_head_and_main_reads_done(self):
        fx = self.merge_carry_fixture()
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.L, self.source_record(fx.H)), fx.L)
        self.assertEqual(state, "done", f"a live tree that is git's merge of the record's Head and main read {state}, not done: {why}")
        self.assertIn("carried from #6 by tree", why, "the why does not say the record carried from #6 by tree: " + why)
        self.assertIn("clean merge of main", why, "the why does not say the carry took a clean merge of main: " + why)

    def test_merge_carry_2_a_live_tree_one_edit_past_git_merge_is_not_carried(self):  # mutant pin: green on the code before the change
        fx = self.merge_carry_fixture()
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.L2, self.source_record(fx.H)), fx.L2)
        self.assertEqual(state, "none", f"a live tree one file past git's merge of the record's Head and main was carried: {state}: {why}")

    def test_merge_carry_3a_a_tree_that_is_git_conflicted_merge_is_not_carried(self):  # pin: green on the code before the change
        fx = self.merge_carry_fixture()
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.Lc, self.source_record(fx.Hc)), fx.Lc)
        self.assertEqual(state, "none", f"a live tree equal to git's conflicted merge of the record's Head and main was carried: {state}: {why}")

    def test_merge_carry_3b_a_merge_tree_that_cannot_run_reads_unknown_never_done(self):
        fx = self.merge_carry_fixture()
        self.merge_tree_faults((128, "fatal: unreadable"))
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.L, self.source_record(fx.H)), fx.L)
        self.assertEqual(state, "unknown", f"a merge-tree that cannot run read {state}, not unknown: {why}")

    def test_merge_carry_4_an_equal_tree_still_carries_with_its_old_why(self):  # control: green on the code before the change
        fx = self.merge_carry_fixture()
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.H_eq, self.source_record(fx.H)), fx.H_eq)
        self.assertEqual(state, "done", f"an equal-tree carry read {state}, not done: {why}")
        self.assertTrue(why.startswith("carried from #6 by tree"), "an equal-tree carry's why changed: " + why)
        self.assertNotIn("clean merge of main", why, "an equal-tree carry names a clean merge of main, which it did not take: " + why)

    def test_merge_carry_5_a_held_or_open_source_keeps_its_verdict_on_the_merge_carried_tree(self):
        fx = self.merge_carry_fixture()
        failed_round = ("Round 1: reviewer, sonnet, FAIL",)
        for label, record, want in (("negative", self.source_record(fx.H, net="negative"), "open"),
                                    ("open", self.source_record(fx.H, rounds=failed_round), "open")):
            with self.subTest(label=label):
                state, why = self.merge_carried(self.merge_carry_host(fx, fx.L, record), fx.L)
                self.assertEqual(state, want, f"a {label} source record read {state} on the merge-carried tree, not {want}: {why}")

    def test_merge_carry_6a_a_fix_verifier_on_a_replacement_with_no_log_takes_the_source_log_by_merge_tree(self):
        fx = self.merge_carry_fixture()
        fix = f"{fx.H}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.merge_carry_review_args(fx.L, fix), host=self.merge_carry_host(fx, fx.L, self.source_record(fx.H)))
        self.assertEqual(rc, 0, "a fix verifier on a head whose tree is git's merge of the source's Head and main was refused:\n" + out + err)
        self.assertIn(fix_verifier_line(head=fx.H), out.splitlines(), "the printed record does not carry the fix line:\n" + out)

    def test_merge_carry_6b_a_fix_verifier_on_a_head_one_edit_past_git_merge_is_refused(self):  # pin: green on the code before the change
        fx = self.merge_carry_fixture()
        fix = f"{fx.H}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.merge_carry_review_args(fx.L2, fix), host=self.merge_carry_host(fx, fx.L2, self.source_record(fx.H)))
        self.assertEqual(rc, 2, "a fix verifier on a head one edit past git's merge was accepted:\n" + out + err)

    def test_merge_carry_6c_a_fix_verifier_whose_merge_tree_cannot_run_is_refused_as_unknown(self):
        fx = self.merge_carry_fixture()
        self.merge_tree_faults((128, "fatal: unreadable"))
        fix = f"{fx.H}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.merge_carry_review_args(fx.L, fix), host=self.merge_carry_host(fx, fx.L, self.source_record(fx.H)))
        self.assertEqual(rc, 2, "a fix verifier with a merge-tree that cannot run was not refused:\n" + out + err)
        self.assertIn("unknown", err, "a merge-tree that cannot run refused the fix verifier without naming the read unknown:\n" + err)

    def test_merge_carry_7_the_restart_text_for_a_merge_carried_head_is_unchanged(self):  # pin: green on the code before the change
        fx = self.merge_carry_fixture()
        host = self.merge_carry_host(fx, fx.L, self.source_record(fx.H))
        last = parse_text(self, record_text(n=7, head=fx.H, rounds=REVIEW_PASS))
        model = merge.review_round_model(merge.REVIEW_FIX_ROW)
        with self.subTest(head="a merge-carried head reads as a different tree"):
            want = (f"First, a fix verifier on the delta: post the earlier rounds again, with --fix-check {fx.H}:reviewer:{model}:PASS, after a reviewer "
                    "has read only the diff since that head. A new branch with a new PR is the last resort.")
            self.assertEqual(review_fn(self, "restart_remedies")(host, 7, last, fx.L), want)
        with self.subTest(head="an equal-tree head"):
            want = ("First, carry by tree: this head holds the tree the earlier record reviewed, so open a new PR for it whose body has the line `Replaces #7`; "
                    "the record and the lane lint carry to it. A new branch with a new PR is the last resort.")
            self.assertEqual(review_fn(self, "restart_remedies")(host, 7, last, fx.H_eq), want)

    def test_merge_carry_8_a_re_cut_with_its_own_lint_reads_done_through_reviewed(self):
        fx = self.merge_carry_fixture()
        host = self.merge_carry_host(fx, fx.L, self.source_record(fx.H), comments=[lint_of(7, fx.L)])
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("no record: #7", out, "a re-cut whose tree is git's merge of its source's Head and main read no record through --reviewed:\n" + out)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {fx.L[:9]} done: ", "the re-cut did not read done through --reviewed:\n" + out)

    def test_merge_carry_9_the_lane_lint_carries_by_equal_tree_only(self):  # pin: green on the code before the change
        fx = self.merge_carry_fixture()
        host = self.merge_carry_host(fx, fx.L)
        self.assertTrue(merge.lint_carried(self.co, None, "main", 7, [], fx.H_eq, host, [fx.H]), "control: an equal-tree lane-lint PASS did not carry")
        self.assertFalse(merge.lint_carried(self.co, None, "main", 7, [], fx.L, host, [fx.H]),
                         "a lane-lint PASS on the record's Head carried to a live tree that only git's merge gives: the lint must stay equal-tree")

    def test_merge_carry_10_a_source_with_no_record_carries_nothing_even_when_a_merge_tree_is_clean(self):  # empty-state pin
        fx = self.merge_carry_fixture()
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.L), fx.L)
        self.assertEqual(state, "none", f"a source with no record carried to a clean merge tree: {state}: {why}")

    def test_merge_carry_11_a_main_moved_past_the_live_heads_parent_reads_none(self):  # pin: green on the code before the change
        # L's first parent is the old main tip M, and its tree is git's merge of H and M. Main then moves to M2, so the carry must read the current
        # tip, not L^1 or M: against M2 the merge of H differs from L's tree, so nothing carries.
        fx = self.merge_carry_fixture()
        M2 = self.git_commit(fx.M, {"c.txt": "main moved again\n"}, message="fixture: main moved again")
        sh(self.co, "git", "push", "-q", "origin", f"{M2}:refs/heads/main")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(self.main_tip(), M2, "fixture: origin/main is not the moved main tip M2")
        L = self.git_commit(fx.M, {}, tree=fx.merged, message="fixture: re-cut of H on M, for the moved-main case")
        self.facts(fx, [M2, L])
        self.assertEqual(sh(self.co, "git", "rev-parse", f"{L}^1"), fx.M, "fixture: the first parent of L is not the old main tip M")
        rc, moved = self.git_merged(fx.H, M2)
        self.assertEqual(rc, 0, "fixture: git's merge of the record's Head and the moved main is not clean")
        self.assertNotEqual(moved, fx.merged, "fixture: git's merge with the moved main has L's tree, so the case cannot tell the tips apart")
        state, why = self.merge_carried(self.merge_carry_host(fx, L, self.source_record(fx.H)), L)
        self.assertEqual(state, "none", f"a live tree that is git's merge of the record's Head and the old main tip carried against the moved main tip M2: {state}: {why}")

    def no_default_branch(self):
        """The checkout reads no default branch: origin/HEAD is removed, and the gh read of the repo's default branch stops. The patch lasts the test."""
        sh(self.co, "git", "remote", "set-head", "origin", "--delete")
        patch = unittest.mock.patch.object(merge, "host_default_branch", side_effect=merge.Stop("no gh remote answers the default branch"))
        patch.start()
        self.addCleanup(patch.stop)

    def test_merge_carry_12_a_live_tree_merged_with_the_remotes_newer_main_reads_done(self):
        fx = self.merge_carry_fixture()
        _M2, L = self.stale_tip_fixture(fx)
        state, why = self.merge_carried(self.merge_carry_host(fx, L, self.source_record(fx.H)), L)
        self.assertEqual(state, "done", f"a live tree that is git's merge of the record's Head and the remote's main M2 read {state} while the checkout's main was M: {why}")

    def test_merge_carry_13_a_live_tree_merged_with_the_older_main_reads_none_once_the_remote_moved(self):
        fx = self.merge_carry_fixture()
        self.stale_tip_fixture(fx)
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.L, self.source_record(fx.H)), fx.L)
        self.assertEqual(state, "none", f"a live tree merged with the old main tip M carried after the remote's main moved to M2: {state}: {why}")

    def test_merge_carry_14_the_fix_verifier_source_check_takes_a_live_tree_merged_with_the_remotes_newer_main(self):
        fx = self.merge_carry_fixture()
        _M2, L = self.stale_tip_fixture(fx)
        fix = f"{fx.H}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.merge_carry_review_args(L, fix), host=self.merge_carry_host(fx, L, self.source_record(fx.H)))
        self.assertEqual(rc, 0, "the fix verifier's source check refused a live tree merged with the remote's newer main, while the checkout's main was stale:\n" + out + err)
        self.assertIn(fix_verifier_line(head=fx.H), out.splitlines(), "the printed record does not carry the fix line:\n" + out)

    def test_merge_carry_15_a_source_head_the_checkout_lacks_is_fetched_once_and_carries(self):  # pin: green on the code before the change, which fetches branch heads
        fx = self.merge_carry_fixture()
        sh(self.co, "git", "push", "-q", self.bare, f"{fx.H}:refs/heads/fixture-h")
        clone = self.main_only_clone()
        self.assertFalse(self.has_commit(clone, fx.H), "fixture: the main-only clone already holds the source head")
        host = self.merge_carry_host(fx, fx.L, self.source_record(fx.H))
        host.cwd = clone
        state, why = self.merge_carried(host, fx.L)
        self.assertEqual(state, "done", f"a source head the checkout lacked, on a remote branch head, read {state} after its one fetch: {why}")
        self.assertTrue(self.has_commit(clone, fx.H), "the source head was not fetched into the checkout")

    def test_merge_carry_16_the_fix_verifier_source_check_carries_an_equal_tree_without_reading_the_default_branch(self):
        fx = self.merge_carry_fixture()
        self.no_default_branch()
        fix = f"{fx.H}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.merge_carry_review_args(fx.H_eq, fix), host=self.merge_carry_host(fx, fx.H_eq, self.source_record(fx.H)))
        self.assertEqual(rc, 0, "the fix verifier's source check refused an equal-tree replacement because no default branch was read, which an equal tree does not need:\n" + out + err)
        self.assertIn(fix_verifier_line(head=fx.H), out.splitlines(), "the printed record does not carry the fix line:\n" + out)

    def test_merge_carry_17_unequal_trees_without_a_default_branch_refuse_the_fix_verifier_as_unknown(self):  # pin: green on the code before the change
        fx = self.merge_carry_fixture()
        self.no_default_branch()
        fix = f"{fx.H}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.merge_carry_review_args(fx.L, fix), host=self.merge_carry_host(fx, fx.L, self.source_record(fx.H)))
        self.assertEqual(rc, 2, "a fix verifier on a tree that needs the default branch was not refused:\n" + out + err)
        self.assertIn("unknown", err, "the refusal does not name the unknown read of the default branch:\n" + err)

    def test_merge_carry_18_a_failed_fetch_of_main_reads_the_reviewed_line_unknown(self):
        fx = self.merge_carry_fixture()
        self.remote_main_gone()
        host = self.merge_carry_host(fx, fx.L, self.source_record(fx.H), comments=[lint_of(7, fx.L)])
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {fx.L[:9]} unknown: ", "a failed fetch of main did not read the --reviewed line unknown:\n" + out)

    def test_merge_carry_19_a_failed_fetch_of_main_refuses_the_fix_verifier_source_check_as_unknown(self):
        fx = self.merge_carry_fixture()
        self.remote_main_gone()
        fix = f"{fx.H}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.merge_carry_review_args(fx.L, fix), host=self.merge_carry_host(fx, fx.L, self.source_record(fx.H)))
        self.assertEqual(rc, 2, "a fix verifier was accepted on a tree that needs main, when main's fetch failed:\n" + out + err)
        self.assertIn("carries by tree is unknown", err, "a failed fetch of main did not refuse the source check as unknown:\n" + err)
        self.assertNotIn(REVIEW_MARKER, out, "a refused fix verifier printed a record")

    def test_merge_carry_20_a_second_carry_after_a_failed_fetch_of_main_is_unknown_and_fetches_no_more(self):
        fx = self.merge_carry_fixture()
        self.remote_main_gone()
        calls = self.count_main_fetches()
        host = self.merge_carry_host(fx, fx.L, self.source_record(fx.H))
        for label in ("first", "second"):
            with self.subTest(carry=label):
                state, why = self.merge_carried(host, fx.L)
                self.assertEqual(state, "unknown", f"the {label} carry in one run read {state}, not unknown, after main's fetch failed: {why}")
        self.assertEqual(len(calls), 1, f"main was fetched {len(calls)} times in one run whose fetch failed, not once")

    def test_merge_carry_21_an_equal_tree_carries_with_no_fetch_even_when_main_cannot_be_fetched(self):
        fx = self.merge_carry_fixture()
        self.remote_main_gone()
        calls = self.count_main_fetches()
        state, why = self.merge_carried(self.merge_carry_host(fx, fx.H_eq, self.source_record(fx.H)), fx.H_eq)
        self.assertEqual(state, "done", f"an equal-tree carry read {state}, not done, while main could not be fetched: {why}")
        self.assertEqual(calls, [], "an equal-tree carry fetched main, which it needs no tip for")

    def test_merge_carry_22_two_carries_in_one_run_fetch_main_once(self):
        fx = self.merge_carry_fixture()
        calls = self.count_main_fetches()
        host = self.merge_carry_host(fx, fx.L, self.source_record(fx.H))
        for label in ("first", "second"):
            with self.subTest(carry=label):
                state, why = self.merge_carried(host, fx.L)
                self.assertEqual(state, "done", f"the {label} carry in one run read {state}, not done: {why}")
        self.assertEqual(len(calls), 1, f"main was fetched {len(calls)} times in one run with two carries, not once")


if __name__ == "__main__":
    unittest.main()
