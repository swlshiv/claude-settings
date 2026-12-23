#!/usr/bin/env python3
"""Review log parser cases of the merge tool (decision merge-split-by-family): the form review_body prints and parse_review reads back, the
fix check line, and the owner's line that lifts nothing, and the seeded form draws, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_review_log.py
One class: python3 merge/test_merge_review_log.py ReviewRecordForm

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule installs test_merge's model guard,
so a case here cannot start `claude -p`.
"""
import inspect
import argparse
import random
import types
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    ACCEPT_AT, OLD_PARSER_ERRORS, REVIEW_CI_LINE, REVIEW_FAILED_THREE, REVIEW_FIX_PASS, REVIEW_FOOTER, REVIEW_GRANT_TEXT,
    REVIEW_HEAD, REVIEW_MARKER, REVIEW_OLD_HEAD, REVIEW_PASS, body_of, fix_verifier_line, install_model_guard, merge, parse_text,
    posted_body, record_state, record_text, review_fn,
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


# ---- A2: seeded draws through the review-record form. Each method draws from its own stream, random.Random(f"{REVIEW_DRAW_SEED}:{method}"),
# so a failure names the seed, the method, the draw number and the argv. The argument types and parse_review predict each draw: main takes
# an argv exactly when they do, and what it prints reads back as drawn.
REVIEW_DRAW_SEED = "review-record-form"
REVIEW_DRAW_COUNT = 20  # draws per method, and seeded line mutants
DRAW_GRANTS = (None, "#7, item 1 a, owner, 2026-11-08 06:08 CST", "#7, item 2 b, owner, 2026-11-08 06:08 CST",
               "#8, item 1 a, owner, 2026-11-08 06:08 CST", "#7, item 1 A, owner, 2026-11-08 06:08 CST",
               "#7, item 1 a, owner, 2026-13-08 06:08 CST", "#7, item 1 a, owner, 2026-11-08 06:08 PST")
DRAW_ROUNDS = ("1:reviewer:sonnet:PASS", "1:reviewer:sonnet:FAIL", "1:design-reviewer:opus:PASS", "2:reviewer:sonnet:PASS",
               "2:reviewer:sonnet:FAIL", "3:reviewer:opus:PASS", "3:design-reviewer:opus:PARTIAL", "4:reviewer:opus:PASS",
               "0:reviewer:sonnet:PASS", "5:reviewer:sonnet:PASS", "1:qa-reviewer:sonnet:PASS", "1:reviewer:sonnet:MAYBE",
               "1:reviewer:bad model:PASS", "1:reviewer:unknown:PASS")
# A mutant the form reads as the same record, though its text is not the printed form. parse_review takes the digits of `PR: #(\d+)`, so a
# zero-padded number is the same pull request, and the record reads back equal. The reprint differs, so the converse checks the read instead.
# A finding, not a weakened check: the reader accepts non-canonical digits. Named here, never skipped.
SAME_RECORD_READS = ("a zero-padded pull request number",)


def form_variants(body):
    """A printed record as a GitHub post carries it: as printed, with the attribution footer, with CRLF line ends, and with trailing blank lines."""
    return (("as printed", body), ("with the footer", body.rstrip("\n") + REVIEW_FOOTER), ("with CRLF line ends", body.replace("\n", "\r\n")),
            ("with trailing blank lines", body + "\n\n"))


def as_read(text):
    """The lines the form reads of a record: those before the first line that is exactly `---`, without trailing blank lines (the two allowances
    parse_review documents)."""
    lines = text.splitlines()
    if "---" in lines:
        lines = lines[:lines.index("---")]
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


class ReviewLogDraws(tm.Env):
    """Seeded draws through the review form's flags, run through the real main on FakeHost. The live head is the head of the feature branch, so a
    drawn record prints. A draw the form takes must read back as drawn, in every variant form_variants names; a draw it refuses exits 2
    or 1 and prints no record."""

    def setUp(self):
        super().setUp()
        self.live = self.head()

    def run_draws(self, method, make):
        rng = random.Random(f"{REVIEW_DRAW_SEED}:{method}")
        taken = [self.check_draw(method, k, make(rng)) for k in range(REVIEW_DRAW_COUNT)]
        self.assertTrue(any(taken) and not all(taken), f"seed {REVIEW_DRAW_SEED!r}, {method}: the {REVIEW_DRAW_COUNT} draws must reach both a taken "
                        f"and a refused argv (taken {sum(taken)})")

    def base_draw(self, rng):
        def mostly(valid, junk):  # the valid value four times in five, so a stream takes some draws as well as refuses some
            return rng.choice(valid) if rng.random() < 0.8 else rng.choice(junk)
        # --kind takes no value but docs-only, which a draw leaves out: the flag is drawn absent, or as a value the form refuses
        return {"head": mostly((self.live,), (self.live[:39], self.live.upper())), "kind": mostly((None,), ("normal", "delete-only", "bogus")),
                "net": mostly(merge.REVIEW_NETS, ("huge",)), "rounds": ["1:reviewer:sonnet:PASS"]}

    def round_draw(self, rng):
        if rng.random() < 0.5:  # a chain that reads as drawn, one token of it maybe changed
            chain = [f"{i}:reviewer:sonnet:{rng.choice(('PASS', 'FAIL'))}" for i in range(1, rng.randint(1, 3) + 1)]
            if rng.random() < 0.3:
                chain[rng.randrange(len(chain))] = rng.choice(DRAW_ROUNDS)
        else:
            chain = [rng.choice(DRAW_ROUNDS) for _ in range(rng.randint(1, 3))]
        return {"head": self.live, "net": "not owed", "rounds": chain}

    def fix_tokens(self):
        return (None, f"{REVIEW_OLD_HEAD}:reviewer:sonnet:PASS", f"{REVIEW_OLD_HEAD}:reviewer:haiku:FAIL", f"{REVIEW_OLD_HEAD}:reviewer:sonnet:PARTIAL",
                f"{REVIEW_OLD_HEAD}:design-reviewer:sonnet:PASS", f"{self.live}:reviewer:sonnet:PASS", f"{REVIEW_OLD_HEAD[:38]}:reviewer:sonnet:PASS")

    def fix_draw(self, rng):
        return {"head": self.live, "net": "not owed", "rounds": ["1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:PASS"],
                "fix": rng.choice(self.fix_tokens())}

    def grant_draw(self, rng):
        return {"head": self.live, "net": "not owed",
                "rounds": ["1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:FAIL", "4:reviewer:sonnet:PASS"],
                "grant": rng.choice(DRAW_GRANTS)}

    def test_the_base_flags_are_taken_exactly_when_the_form_takes_them(self):
        self.run_draws("base", self.base_draw)

    def test_the_round_flags_are_taken_exactly_when_the_form_takes_them(self):
        self.run_draws("rounds", self.round_draw)

    def test_the_fix_verifier_flag_is_taken_exactly_when_the_form_takes_it(self):
        self.run_draws("fix", self.fix_draw)

    def test_the_grant_flag_is_taken_exactly_when_the_form_takes_it(self):
        self.run_draws("grant", self.grant_draw)

    def test_a_line_mutant_parses_to_none_or_reads_back_as_it_was_printed(self):
        canon = self.canonical_record()
        rec = review_fn(self, "parse_review")(canon)
        self.assertIsNotNone(rec, "control: the canonical record does not parse:\n" + canon)
        self.assertEqual(self.form_failures(rec), [], "control: the canonical record holds a failure")
        for label, text in form_variants(canon)[1:]:
            self.assertEqual(review_fn(self, "parse_review")(text), rec, f"seed {REVIEW_DRAW_SEED!r}, variant {label!r}: reads back other than the canonical record")
        refused = 0
        for label, text in self.line_mutants(canon):
            where = f"seed {REVIEW_DRAW_SEED!r}, mutant {label!r}, text {text!r}"
            got = review_fn(self, "parse_review")(text)
            if got is None:
                refused += 1
                continue
            self.assertEqual(self.form_failures(got), [], f"{where}: parsed, and holds a failure")
            if label in SAME_RECORD_READS:  # the form reads the text as the same record, though its printed form differs
                self.assertEqual(got, rec, f"{where}: parsed as another record")
                continue
            self.assertEqual(review_fn(self, "review_body")(**got).splitlines(), as_read(text), f"{where}: parsed, and reprints other than it read")
        self.assertGreater(refused, 0, "no mutant was refused: the mutants never reach the form's refusals")

    def canonical_record(self):
        rounds = [(1, "reviewer", "sonnet", "FAIL"), (2, "reviewer", "sonnet", "FAIL"), (3, "reviewer", "opus", "FAIL"), (4, "reviewer", "opus", "PASS")]
        return body_of(self, rounds, "zero", fix=(REVIEW_OLD_HEAD, "reviewer", "sonnet", "PASS"),
                       grant=REVIEW_GRANT_TEXT)

    def line_mutants(self, canon):
        """Each line dropped, repeated and swapped with its neighbour; one named edit per refusal the form makes; the line after the CI line;
        and REVIEW_DRAW_COUNT seeded single-character edits."""
        lines = canon.splitlines()
        for i in range(len(lines)):
            yield f"drop line {i}", "\n".join(lines[:i] + lines[i + 1:]) + "\n"
            yield f"repeat line {i}", "\n".join(lines[:i + 1] + lines[i:]) + "\n"
        for i in range(len(lines) - 1):
            yield f"swap lines {i} and {i + 1}", "\n".join(lines[:i] + [lines[i + 1], lines[i]] + lines[i + 2:]) + "\n"
        for label, old, new in (
                ("another pull request's number", "PR: #7", "PR: #8"),
                ("a zero-padded pull request number", "PR: #7", "PR: #007"),
                ("another pull request's grant", "Grant: #7,", "Grant: #8,"),
                ("a round above the ceiling", "Round 4:", "Round 5:"),
                ("a round out of order", "Round 2:", "Round 4:"),
                ("a lower-case verdict", "PASS", "pass"),
                ("a trailing space on Net value", "Net value: zero", "Net value: zero "),
                ("a fix check on the record's own head", REVIEW_OLD_HEAD, REVIEW_HEAD),
                ("an upper-case head", REVIEW_HEAD, REVIEW_HEAD.upper())):
            yield label, canon.replace(old, new, 1)
        yield "a field after the CI line", canon + "Net value: positive\n"
        yield "a blank line inside the record", canon.replace("\n", "\n\n", 1)
        rng = random.Random(f"{REVIEW_DRAW_SEED}:line-mutants")
        for k in range(REVIEW_DRAW_COUNT):
            i = rng.randrange(len(canon))
            c = rng.choice(" ,:#\t.0aZ-")
            yield f"seeded edit {k}: character {i} to {c!r}", canon[:i] + c + canon[i + 1:]

    def form_failures(self, rec):
        """What a parsed record may not hold beyond its text, since each one claims a review the form does not show: a grant for another pull
        request, a fix verifier that reviews the record's own head, rounds that open at neither the first nor the last allowed round, rounds
        past the ceiling (the last round, or one more with a grant), and rounds that do not rise by 0 or 1 at each step."""
        bad = []
        if rec["grant"] is not None:
            bound = review_fn(self, "grant_pr")(rec["grant"])
            if bound is None or bound[0] != rec["n"]:
                bad.append(f"the grant binds to another pull request ({rec['grant']!r}), not #{rec['n']}")
        if rec["fix"] is not None and rec["fix"][0] == rec["head"]:
            bad.append("the fix check reviews the record's own head")
        nums = [r[0] for r in rec["rounds"]]
        ceiling = merge.REVIEW_LAST_ROUND + (rec["grant"] is not None)
        if nums and nums[0] not in (1, merge.REVIEW_LAST_ROUND):
            bad.append(f"the rounds open at {nums[0]}")
        if any(i < 1 or i > ceiling for i in nums):
            bad.append(f"a round is outside 1..{ceiling}: {nums}")
        if any(b - a not in (0, 1) for a, b in zip(nums, nums[1:])):  # a round may repeat: a reviewer and a design reviewer share one
            bad.append(f"the rounds do not rise by 0 or 1: {nums}")
        return bad

    def type_refuses(self, name, text):
        try:
            review_fn(self, name)(text)
        except argparse.ArgumentTypeError:
            return True
        return False

    def drawn_fields(self, d):
        """The values a draw names, each through its own argument type; None where the draw names none."""
        def typed(name, text):
            return None if text is None else review_fn(self, name)(text)
        return {"rounds": [review_fn(self, "round_arg")(r) for r in d["rounds"]], "fix": typed("fix_verifier_arg", d.get("fix")),
                "grant": typed("grant_arg", d.get("grant"))}

    def form_accepts(self, d):
        """-> (accepts, why): whether the form takes draw d, from each value's own argument type and from parse_review of the body it would print."""
        if d.get("kind") not in (None, "docs-only") or d["net"] not in merge.REVIEW_NETS:
            return False, "a choice flag takes no such value"
        typed = [("head_arg", [d["head"]]), ("round_arg", d["rounds"])]
        for name, key in (("fix_verifier_arg", "fix"), ("grant_arg", "grant")):
            if d.get(key) is not None:
                typed.append((name, [d[key]]))
        for name, texts in typed:
            for text in texts:
                if self.type_refuses(name, text):
                    return False, f"{name} refuses {text!r}"
        fields = self.drawn_fields(d)
        # The model rules the --review-record branch of merge.main applies before parse_review (decision agent-model-cap, the round rows): every
        # fix verifier runs the fix model, a reviewer's second and later rounds run its row's model, and a grant names this pull request.
        if fields["fix"] is not None and fields["fix"][2].lower() != review_fn(self, "review_round_model")(merge.REVIEW_FIX_ROW):
            return False, "the fix check names a model other than the fix model"
        for n, role, model, _verdict in fields["rounds"]:
            if role == merge.REVIEW_ROLES[0] and n >= 2 and review_fn(self, "review_round_model")(n) not in model.lower():
                return False, f"round {n} names a model other than its row's"
        if fields["grant"] is not None and review_fn(self, "grant_pr")(fields["grant"])[0] != 7:
            return False, "the grant names another pull request"
        # The stand-in holds each field round_three_refusal reads: the rounds, the head, the kind and the net value. An older
        # round_three_refusal also reads a guard, which no draw sets, so the stand-in holds it as None.
        shown = types.SimpleNamespace(round=fields["rounds"], head=d["head"], kind=d.get("kind") or "normal", net_value=d["net"], guard=None)
        if review_fn(self, "round_three_refusal")(shown, []):  # the round chain, read from the draw alone: this fixture holds no earlier record
            return False, "round_three_refusal: a round 3 follows a round 2 that reads done"
        fn = review_fn(self, "review_body")
        self.assertNotIn("guard", inspect.signature(fn).parameters, "merge.review_body still takes a guard argument, so it prints the old form")
        body = fn(7, d["head"], fields["rounds"], d["net"], fix=fields["fix"], grant=fields["grant"])
        if review_fn(self, "parse_review")(body) is None:
            return False, "parse_review refuses the body the form would print"
        return True, ""

    def argv_of(self, d):
        argv = ["7", "--review-record", "--head", d["head"], "--net-value", d["net"]]
        if d.get("kind") is not None:
            argv += ["--kind", d["kind"]]
        for r in d["rounds"]:
            argv += ["--round", r]
        for flag, key in (("--fix-check", "fix"), ("--grant", "grant")):
            if d.get(key) is not None:
                argv += [flag, d[key]]
        return argv

    def check_draw(self, method, k, d):
        argv = self.argv_of(d)
        where = f"seed {REVIEW_DRAW_SEED!r}, {method} draw {k}, argv {argv!r}"
        rc, out, err = self.run_args(*argv)
        self.assertNotIn("Traceback", err, where)
        for old in OLD_PARSER_ERRORS:
            self.assertNotIn(old, err, f"{where}: a parser that lacks the flag refused it")
        accepts, why = self.form_accepts(d)
        if not accepts:  # every refusal the form makes before any host read exits 2
            self.assertEqual(rc, 2, f"{where}: the form refuses it ({why}), and main exited {rc}; stderr {err.strip()!r}")
            return False
        if d.get("fix") is not None and rc != 0 and "usage:" not in err and "--fix-check" in err:
            return False  # the fix check's history rule (the newest earlier log, git's descent) is a host read: this fixture has no earlier log to pass it
        self.assertEqual(rc, 0, f"{where}: the form takes it, and main exited {rc}; stderr {err.strip()!r}")
        fields = self.drawn_fields(d)
        want = {"n": 7, "head": d["head"], "kind": "normal", "net": d["net"], **fields}
        body = posted_body(self, out)
        for label, text in form_variants(body):
            got = review_fn(self, "parse_review")(text)
            self.assertEqual(got, want, f"{where}: the printed record ({label}) reads back other than drawn")
        self.assertEqual(self.form_failures(got), [], f"{where}: the printed record holds a failure")
        return True


if __name__ == "__main__":
    unittest.main()
