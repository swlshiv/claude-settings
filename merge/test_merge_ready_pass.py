#!/usr/bin/env python3
"""Ready pass cases of the merge tool (decision merge-split-by-family): the draft step, its ready checks, the records page state read and
the close of replaced pull requests, moved out of merge/test_merge.py. Their bodies are unchanged. The code under test is
merge/merge_ready_pass.py, which merge.py loads as `merge._rp`: a case that patches a name that code reads itself patches merge._rp.

Run: python3 merge/test_merge_ready_pass.py
One class: python3 merge/test_merge_ready_pass.py DraftReady

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p` and the ready checks read no live CPU load or disk.
"""
import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    CONCEPT_PAGE, CONFIG, DEBT_TEXT, DRAFT_RUN, MERGE_CALL, NET_TLS, NOT_FOUND, NOT_MERGEABLE, OTHER_PR_BODY, OWN_PR_BODY,
    OWN_SESSION_LINK, READY_SHA, REAL_CPU_WAIT, REAL_GENERATOR, RECORDS_ONLY, ReadyRunsHost, _test_temp, aligned,
    check_run_reads, complete_config, concept_page_text, concept_store, cpu_wait, disk_floor, draft_row, fake_generator, gh_case_setup,
    guard_load_brake, hook_catalog, install_model_guard, job_link, load_stand_in, merge, merge_guard, names_kind, no_sleep, put,
    put_base_config, put_lf, ready_workflow, rest_err, run_steps, sh, shallow_clone, stamp,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class CloseReplaced(tm.Env):
    """The draft step (`merge <pr> --ready`) closes each open pull request that the lane's body names as replaced or carried, `Replaces #N` or
    `Carries #N`, with a pointer comment to the kept pull request (step close-replaced-at-open; decision session-tiers, the replaced drafts).
    A name counts only as the body's own text: not inside a code span or fence, not on a quote line, not the pull request itself, not in another
    repo, and not as `see #N` or `related #N`. A number list counts only when the line or sentence ends right after it, so `Replaces #1 in the docs`
    names nothing. Each case reads the fake gh's calls: at most one read of each named pull request, one
    `PATCH pulls/<N> state=closed` and one pointer comment for each open one, and no call at all to a pull request the body does not close.
    The close does not wait on the ready mark: a mark the host refuses (ready_fail) and the step still closes. A batch integration PR closes none
    of its members at --ready; a landed `--confirm` of it closes each open member, with a `Merged in #N as <sha>` pointer (owner goal, 10:47 CST
    Nov 20: members close only after it merges). Not a GhHalf subclass: the GhHalf tests must not run twice."""
    set, calls, gh_host, go, gh_state = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.go, tm.GhHalf.gh_state

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def ready(self, number, body, named=(), **state):
        """`merge <number> --ready` on a draft lane whose body is `body`. `named` is [(pull request number, "open" | "closed" | "merged")]: each one
        a pull request of this repo. -> (rc, stdout and stderr together)."""
        rows = [[f"named-{n}", f"{n:040x}", "main", n] for n, _s in named]
        extra = {str(n): {"state": "open" if s == "open" else "closed", "merged": s == "merged"} for n, s in named}
        self.set(pr_number=number, draft=True, body=body, open_prs=rows, pr_extra=extra, **state)
        return self.run_merge(str(number), "--ready", host=self.gh_host())

    def lines_naming(self, n):
        """The fake gh's calls that name pull request n: its reads, its close and the comments on it."""
        return [line for line in self.calls().splitlines() if re.search(rf"(?:pulls|issues)/{n}(?:\s|/|$)", line)]

    def reads_of(self, n):
        """How many times the step read pull request n, one `GET pulls/<n>` each (a query string on the line does not change the count)."""
        return sum(1 for line in self.calls().splitlines() if re.fullmatch(rf"GET pulls/{n}(?: .*)?", line))

    def posts_on(self, n):
        """The comment bodies posted on pull request n."""
        return [p["body"] for p in self.gh_state("posted") or [] if p["n"] == n]

    def assert_closed_with_pointer(self, n, by, out):
        """Pull request n was closed, and exactly one comment on it names the kept pull request `by`."""
        self.assertIn(f"PATCH pulls/{n} state=closed", self.calls().splitlines(), f"#{n} stayed open, though the body names it as replaced by #{by}:\n{out}")
        posted = self.posts_on(n)
        self.assertEqual(len(posted), 1, f"#{n} got {len(posted)} comments, want one pointer to #{by}:\n{out}")
        self.assertIn(f"#{by}", posted[0], f"the pointer on #{n} does not name #{by}:\n{posted[0]}")

    def assert_untouched(self, n, out):
        """Nothing read, closed or commented on pull request n: the body does not name it as replaced."""
        self.assertEqual(self.lines_naming(n), [], f"#{n} was read or changed, though the body does not name it as replaced:\n{out}")
        self.assertEqual(self.posts_on(n), [], f"#{n} got a comment, though the body does not name it as replaced:\n{out}")

    def confirm_integration(self, numbers, dropped=(), merged=(), closed=(), **state):
        """`merge 7 --confirm` on batch integration PR #7 (head `batch-x`), whose freeze block names `numbers` (`dropped` marked). Each member is
        open, except those in `merged`: GitHub marks them MERGED, so they are listed and read closed and merged. Those in `closed` are closed by
        hand, not merged. `state` sets more fields of the fake gh (checks_seq, merge_fail, post_fail, close_fail, pr_read_fail).
        -> (rc, stdout and stderr together)."""
        self.push_branch(merge.integration_branch("x"))
        extra = {str(n): {"state": "closed", "merged": True} for n in merged}
        extra.update({str(n): {"state": "closed", "merged": False} for n in closed})
        self.set(pr_number=7, body="\n".join(merge.freeze_lines("x", {n: f"{n:040x}" for n in numbers}, dropped=dropped)),
                 head_ref=merge.integration_branch("x"), open_prs=[[f"named-{n}", f"{n:040x}", "main", n] for n in numbers], pr_extra=extra, **state)
        self.host.branch = merge.integration_branch("x")  # the claim hook (claim_push_fires_on_claim) reads the branch a claim lands on, so the second step runs
        return self.go()

    def assert_not_closed(self, n, out):
        """Pull request n got no close and no comment: nothing in this step closes it, and nothing points to it."""
        self.assertNotIn(f"PATCH pulls/{n} state=closed", self.calls().splitlines(), f"#{n} was closed by this step, though it is not closed by it:\n{out}")
        self.assertEqual(self.posts_on(n), [], f"#{n} got a comment from this step, though it gets none:\n{out}")

    def assert_merged_pointer(self, n, by, oid, out):
        """Pull request n got one comment that says `Merged in #by as <sha>`, and the sha is the merge commit `oid` (a prefix of 7 or more digits names it too)."""
        posted = self.posts_on(n)
        self.assertEqual(len(posted), 1, f"#{n} got {len(posted)} comments, want one that says #{by} merged as its commit:\n{out}")
        m = re.search(rf"Merged in #{by} as ([0-9a-f]{{7,40}})\b", posted[0])
        self.assertIsNotNone(m, f"the comment on #{n} does not say `Merged in #{by} as <sha>`:\n{posted[0]}")
        self.assertTrue(oid.startswith(m.group(1)), f"the comment on #{n} names {m.group(1)}, and the merge commit is {oid}:\n{posted[0]}")

    def test_a_landed_confirm_closes_each_open_member_with_a_merged_pointer(self):  # owner goal, 10:47 CST Nov 20: members close only after it merges
        members = list(range(3301, 3311))  # ten open members
        rc, out = self.confirm_integration(members)
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls(), "precondition: the integration PR did not merge, so no member can close after it:\n" + out)
        oid = self.gh_state("oid")
        for n in members:
            with self.subTest(n=n):
                self.assertIn(f"PATCH pulls/{n} state=closed", self.calls().splitlines(), f"#{n} stayed open after #7 merged:\n{out}")
                self.assert_merged_pointer(n, 7, oid, out)

    def test_a_landed_confirm_leaves_a_dropped_member_open(self):  # owner goal, 10:47 CST Nov 20; the dropped lane is the control
        rc, out = self.confirm_integration([3301, 3302], dropped=[3302])
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls(), "precondition: the integration PR did not merge, so no member can close after it:\n" + out)
        self.assert_merged_pointer(3301, 7, self.gh_state("oid"), out)
        self.assert_not_closed(3302, out)

    def test_a_member_github_marks_merged_gets_only_the_pointer_and_no_close(self):  # C5: the close is skipped for a MERGED member
        rc, out = self.confirm_integration([3301, 3302], merged=[3302])
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls(), "precondition: the integration PR did not merge, so no member can close after it:\n" + out)
        oid = self.gh_state("oid")
        self.assert_merged_pointer(3302, 7, oid, out)
        self.assertNotIn("PATCH pulls/3302 state=closed", self.calls().splitlines(), f"#3302 was closed, though GitHub already marks it merged:\n{out}")
        self.assertIn("PATCH pulls/3301 state=closed", self.calls().splitlines(), f"the open member #3301 stayed open after #7 merged:\n{out}")
        self.assert_merged_pointer(3301, 7, oid, out)

    def test_a_refused_confirm_closes_no_member(self):  # owner goal, 10:47 CST Nov 20; green on the old code, a guard for the close after a landed merge
        rc, out = self.confirm_integration([3301, 3302], merge_fail=NOT_MERGEABLE)
        self.assertNotEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls(), "precondition: the merge call was never sent, so the refusal is not the one under test:\n" + out)
        self.assertIn("not mergeable", out, "precondition: the confirm did not stop at GitHub's refusal of the merge:\n" + out)
        for n in (3301, 3302):
            with self.subTest(n=n):
                self.assert_not_closed(n, out)

    def test_a_red_confirm_closes_no_member(self):  # owner goal, 10:47 CST Nov 20; green on the old code, a guard for the close after a landed merge
        rc, out = self.confirm_integration([3301, 3302], checks_seq=[[("checks", "fail", "https://x/y")]])
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn(MERGE_CALL, self.calls(), f"precondition: the merge was sent though a required check is red, so the red is not the one under test:\n{out}")
        self.assertIn("checks: fail", out, f"precondition: the confirm did not stop at the red check:\n{out}")
        for n in (3301, 3302):
            with self.subTest(n=n):
                self.assert_not_closed(n, out)

    def test_a_rerun_after_a_lost_merge_reply_closes_each_open_member(self):  # the lost reply stops the first run before any member; the rerun reads the merged PR and closes them
        members = list(range(3301, 3311))  # ten open members
        rc, out = self.confirm_integration(members, merge_replies=[[NET_TLS, True], [NET_TLS, False]], state_read_fail=NOT_FOUND)  # the merge lands, its reply is lost, and the state read after it fails
        self.assertEqual(self.calls().count(MERGE_CALL), 1, f"precondition: the merge call was not sent once, so the lost reply is not the one under test:\n{out}")
        self.assertNotIn("reverted on", out, f"precondition: the first run reverted the merge, so the rerun is not the one under test:\n{out}")
        oid = self.gh_state("oid")
        self.assertTrue(oid, f"precondition: the merge did not land on the base, so there is no merge commit for the rerun to name:\n{out}")
        self.set(state_read_fail=None)  # the rerun's read of pull request 7 answers: merged at the merge commit
        _, rerun_out = self.go()
        self.assertEqual(self.calls().count(MERGE_CALL), 1, f"the rerun sent a second merge call for a pull request that is merged:\n{rerun_out}")
        for n in members:
            with self.subTest(n=n):
                self.assertIn(f"PATCH pulls/{n} state=closed", self.calls().splitlines(), f"#{n} stayed open after #7 merged, and the rerun did not close it:\n{rerun_out}")
                self.assert_merged_pointer(n, 7, oid, rerun_out)

    def assert_refused_after_the_landed_merge(self, knob, text):
        """Integration PR #7 with two open members, and GitHub refuses (`text`, through `knob`) the post-merge pointer or close of member 3301. The merge
        lands before that refusal: the run exits non-zero, names the landed merge and the member, and reverts nothing."""
        rc, out = self.confirm_integration([3301, 3302], **{knob: {"3301": text}})
        self.assertEqual(self.calls().count(MERGE_CALL), 1, f"precondition: the merge call was not sent once, so the refusal after it is not the one under test:\n{out}")
        self.assertNotIn("reverted on", out, f"the merge landed, and a refusal after it reverted it:\n{out}")
        self.assertNotEqual(rc, 0, f"a refused post-merge call on #3301 exited 0:\n{out}")
        self.assertRegex(out, r"the merge of #7 landed, and a lane it carries was not closed: .*#3301",
                         f"the output does not name the landed merge and the member #3301 that was refused:\n{out}")

    def test_a_refused_comment_after_the_landed_merge_exits_nonzero_and_keeps_the_merge(self):  # F3: the post-merge refusal is reported, and never undoes the merge
        self.assert_refused_after_the_landed_merge("post_fail", rest_err(403, "Resource not accessible by integration"))

    def test_a_refused_close_after_the_landed_merge_exits_nonzero_and_keeps_the_merge(self):  # F3: the post-merge refusal is reported, and never undoes the merge
        self.assert_refused_after_the_landed_merge("close_fail", rest_err(422, "Unprocessable Entity"))

    def test_a_member_unreadable_after_the_merge_gets_an_unknown_line_and_no_pointer(self):  # F4: the unknown member is named, and the open sibling still closes
        rc, out = self.confirm_integration([3301, 3302], closed=[3302], pr_read_fail={"3302": NOT_FOUND})
        self.assertEqual(self.calls().count(MERGE_CALL), 1, f"precondition: the merge call was not sent once:\n{out}")
        self.assertIn("PATCH pulls/3301 state=closed", self.calls().splitlines(), f"control: the open member #3301 stayed open after #7 merged, so the loop did not go on:\n{out}")
        self.assert_merged_pointer(3301, 7, self.gh_state("oid"), out)
        self.assertIn("#3302 UNKNOWN", out, f"the closed and unreadable member #3302 has no UNKNOWN line:\n{out}")
        self.assertEqual(rc, 0, f"an unreadable member exited the landed merge non-zero:\n{out}")
        self.assert_not_closed(3302, out)

    def test_a_member_closed_by_hand_gets_no_pointer_and_no_close(self):  # F4: a member closed by hand is skipped without a line
        rc, out = self.confirm_integration([3301, 3302], closed=[3302])
        self.assertEqual(self.calls().count(MERGE_CALL), 1, f"precondition: the merge call was not sent once:\n{out}")
        self.assertIn("PATCH pulls/3301 state=closed", self.calls().splitlines(), f"control: the open member #3301 stayed open after #7 merged:\n{out}")
        self.assert_merged_pointer(3301, 7, self.gh_state("oid"), out)
        self.assertEqual(rc, 0, f"a member closed by hand exited the landed merge non-zero:\n{out}")
        self.assert_not_closed(3302, out)
        self.assertNotIn("#3302 UNKNOWN", out, f"a member closed by hand got an UNKNOWN line, though it is closed and merged nowhere:\n{out}")

    def test_a_replaces_line_closes_the_named_open_pull_request_at_ready(self):
        rc, out = self.ready(3210, "Replaces #1636", named=[(1636, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_refused_ready_mark_still_closes_the_named_open_pull_request(self):  # the close does not wait on the mark: a refused `gh pr ready` leaves the pull request a draft, and the close stands
        rc, out = self.ready(3210, "Replaces #1636", named=[(1636, "open")], ready_fail="HTTP 422: Unprocessable Entity")
        self.assertIn("stays a draft", out, "scope: the refused mark was not printed as a draft that stays: " + out)  # the mark was refused, so the close runs past a draft
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_carries_line_closes_the_named_open_pull_request_at_ready(self):  # the #3277 behind #3278 incident
        rc, out = self.ready(3278, "Carries #3277", named=[(3277, "open")])
        self.assert_closed_with_pointer(3277, 3278, out)
        self.assertEqual(rc, 0, out)

    def test_a_name_inside_a_fenced_code_block_closes_nothing(self):
        rc, out = self.ready(3210, "Replaces #1636\n\n```\nReplaces #1700\n```\n", named=[(1636, "open"), (1700, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assert_untouched(1700, out)

    def test_a_name_inside_an_inline_code_span_closes_nothing(self):
        rc, out = self.ready(3210, "Replaces #1636\n\nThe old form was `Replaces #1700`.", named=[(1636, "open"), (1700, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assert_untouched(1700, out)

    def test_a_name_on_a_quote_line_closes_nothing(self):
        rc, out = self.ready(3210, "Replaces #1636\n\n> Replaces #1700", named=[(1636, "open"), (1700, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assert_untouched(1700, out)

    def test_a_pull_request_that_names_itself_is_not_closed_and_the_other_name_is(self):
        rc, out = self.ready(3210, "Replaces #3210\nReplaces #1636", named=[(1636, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assertNotIn("PATCH pulls/3210 state=closed", self.calls().splitlines(), "the step closed its own pull request:\n" + out)
        self.assertEqual(self.posts_on(3210), [], "the step commented on its own pull request:\n" + out)

    def test_a_named_pull_request_already_closed_or_merged_gets_no_close_and_no_comment(self):
        rc, out = self.ready(3210, "Replaces #1636\nReplaces #1700\nReplaces #1701", named=[(1636, "open"), (1700, "closed"), (1701, "merged")])
        self.assert_closed_with_pointer(1636, 3210, out)
        for n in (1700, 1701):
            with self.subTest(n=n):
                self.assertNotIn(f"PATCH pulls/{n} state=closed", self.calls().splitlines(), f"#{n} was closed again:\n{out}")
                self.assertEqual(self.posts_on(n), [], f"#{n} got a pointer comment though it is not open:\n{out}")

    def test_a_name_in_another_repo_is_never_closed_here(self):
        body = "Replaces other/repo#1800\nReplaces https://github.com/other/repo/pull/1801\nReplaces #1636"
        rc, out = self.ready(3210, body, named=[(1636, "open"), (1800, "open"), (1801, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assert_untouched(1800, out)
        self.assert_untouched(1801, out)
        p = pathlib.Path(self.state, "repos.log")
        self.assertNotIn("other/repo", set(p.read_text().split()) if p.exists() else set(), "the step called another repo's pull requests:\n" + out)

    def test_see_and_related_names_close_nothing(self):
        rc, out = self.ready(3210, "Replaces #1636\n\nSee #1700 and related #1701.", named=[(1636, "open"), (1700, "open"), (1701, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assert_untouched(1700, out)
        self.assert_untouched(1701, out)

    def test_a_refused_close_stops_the_step_and_names_the_pull_request(self):
        rc, out = self.ready(3210, "Replaces #1636", named=[(1636, "open")], close_fail=rest_err(422, "Unprocessable Entity"))
        self.assertIn("PATCH pulls/1636 state=closed", self.calls().splitlines(), "the close of #1636 was never sent:\n" + out)
        self.assertNotEqual(rc, 0, "a refused close left the step at exit 0, so the lane read as done:\n" + out)
        self.assertIn("1636", out, "the stop does not name #1636:\n" + out)

    def test_each_named_open_pull_request_costs_at_most_one_read_one_close_and_one_comment(self):
        named = [(1636, "open"), (1637, "open"), (1638, "open")]
        rc, out = self.ready(3210, "Replaces #1636\nReplaces #1637\nReplaces #1638", named=named)
        for n, _s in named:
            with self.subTest(n=n):
                self.assertEqual(self.calls().splitlines().count(f"PATCH pulls/{n} state=closed"), 1, f"the close of #{n} was not one call:\n{out}")
                self.assertLessEqual(self.reads_of(n), 1, f"#{n} was read more than once:\n{out}")
                self.assertEqual(len(self.posts_on(n)), 1, f"#{n} did not get one pointer comment:\n{out}")

    def test_a_body_that_names_no_pull_request_closes_nothing(self):  # control: green on the old code
        rc, out = self.ready(3210, "Lane work. See the record.", named=[(1636, "open")])
        self.assertEqual(rc, 0, out)
        self.assert_untouched(1636, out)

    def test_a_preview_of_the_lane_closes_nothing(self):  # control: green on the old code; the close belongs to the ready act only
        self.set(pr_number=3210, draft=True, body="Replaces #1636", open_prs=[["named-1636", f"{1636:040x}", "main", 1636]])
        rc, out = self.run_merge("3210", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assert_untouched(1636, out)

    def test_a_replaces_list_joined_by_and_closes_every_number_in_it(self):
        rc, out = self.ready(3210, "Replaces #12, #13, and #14", named=[(12, "open"), (13, "open"), (14, "open")])
        for n in (12, 13, 14):
            with self.subTest(n=n):
                self.assert_closed_with_pointer(n, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_replaces_line_with_pr_before_the_number_closes_it(self):
        rc, out = self.ready(3210, "Replaces PR #1636", named=[(1636, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_replaces_line_with_a_colon_closes_the_number(self):
        rc, out = self.ready(3210, "Replaces: #1636", named=[(1636, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_bold_replaces_word_closes_the_number(self):
        rc, out = self.ready(3210, "**Replaces** #1636", named=[(1636, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_bullet_replaces_line_closes_the_number(self):  # control: green on the old code
        rc, out = self.ready(3210, "- Replaces #1636", named=[(1636, "open")])
        self.assert_closed_with_pointer(1636, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_prose_this_replaces_closes_nothing(self):  # control: green on the old code
        rc, out = self.ready(3210, "This replaces #1636 in the old lane.", named=[(1636, "open")])
        self.assertEqual(rc, 0, out)
        self.assert_untouched(1636, out)

    def test_an_integration_pr_at_ready_closes_none_of_its_open_lanes(self):  # owner goal, 10:47 CST Nov 20: members close only after it merges
        lanes = {3301: "a" * 40, 3302: "b" * 40, 3303: "c" * 40}
        self.push_branch(merge.integration_branch("x"))
        body = "\n".join(merge.freeze_lines("x", lanes, dropped=[3303]))
        rc, out = self.ready(7, body, named=[(3301, "open"), (3302, "open"), (3303, "open")], head_ref=merge.integration_branch("x"))
        self.assertEqual(rc, 0, out)
        for n in (3301, 3302, 3303):
            with self.subTest(n=n):
                self.assert_not_closed(n, out)

    def test_a_name_with_words_after_its_number_closes_nothing(self):  # step 4: a number list counts only at the end of its line or sentence
        rc, out = self.ready(3210, "Replaces #1636 in the docs", named=[(1636, "open")])
        self.assert_untouched(1636, out)
        self.assertEqual(rc, 0, out)

    def test_a_possessive_after_a_replaces_number_closes_nothing(self):
        rc, out = self.ready(3210, "Replaces #1637's polling with webhooks", named=[(1637, "open")])
        self.assert_untouched(1637, out)
        self.assertEqual(rc, 0, out)

    def test_a_carries_line_with_a_word_after_its_number_closes_nothing(self):
        rc, out = self.ready(3210, "Carries #1638 forward", named=[(1638, "open")])
        self.assert_untouched(1638, out)
        self.assertEqual(rc, 0, out)

    def test_a_replaces_list_followed_by_a_clause_names_none_of_its_numbers(self):
        rc, out = self.ready(3210, "Replaces #1639, #1640, and see #1641", named=[(1639, "open"), (1640, "open"), (1641, "open")])
        for n in (1639, 1640, 1641):
            with self.subTest(n=n):
                self.assert_untouched(n, out)
        self.assertEqual(rc, 0, out)

    def test_a_replaces_list_ending_in_a_period_still_closes_every_number(self):  # control: green on the old code
        rc, out = self.ready(3210, "Replaces #1642, #1643, and #1644.", named=[(1642, "open"), (1643, "open"), (1644, "open")])
        for n in (1642, 1643, 1644):
            with self.subTest(n=n):
                self.assert_closed_with_pointer(n, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_replaces_line_ending_in_a_period_still_closes_its_number(self):  # control: green on the old code
        rc, out = self.ready(3210, "Replaces #1645.", named=[(1645, "open")])
        self.assert_closed_with_pointer(1645, 3210, out)
        self.assertEqual(rc, 0, out)

    def test_a_carries_line_naming_a_dropped_lane_of_an_integration_pr_closes_nothing_at_ready(self):
        lanes = {3301: "a" * 40, 3302: "b" * 40}
        self.push_branch(merge.integration_branch("x"))
        body = "\n".join(["Carries #3302", *merge.freeze_lines("x", lanes, dropped=[3302])])
        rc, out = self.ready(7, body, named=[(3301, "open"), (3302, "open")], head_ref=merge.integration_branch("x"))
        self.assert_not_closed(3301, out)  # owner goal, 10:47 CST Nov 20: the kept lane closes after the integration PR merges, not at --ready
        self.assert_untouched(3302, out)
        self.assertEqual(rc, 0, out)

    @staticmethod
    def replaces_list(sep, ending):
        """One Replaces line that names 40 distinct pull requests (#1000, #1007, ...) joined by `sep`, then `ending`."""
        return "Replaces " + sep.join(f"#{1000 + 7 * i}" for i in range(40)) + ending

    def replaced_names_timed(self, body):
        """`merge.replaced_names` on pull request 3210 whose body is `body`. The cases here call that function directly, not the ready act.
        It runs in a child process: a backtracking regex holds the GIL, so a thread could not stop it. The child is killed at 10 s, and that fails the case.
        The clock runs in the child, around the call only, so the import of merge is not counted. -> (the names, the seconds the call took)."""
        code = ("import json, sys, time\n"
                "sys.path.insert(0, sys.argv[1])\n"
                "import merge\n"
                "t0 = time.monotonic()\n"
                "names = merge.replaced_names({'branch': 'lane', 'body': sys.argv[2]}, 3210)\n"
                "print(json.dumps({'elapsed': time.monotonic() - t0, 'names': names}))\n")
        try:
            r = subprocess.run([sys.executable, "-B", "-c", code, HERE, body], capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            self.fail("replaced_names did not return within 10 s on a 40-number Replaces list: the number-list regex backtracks")
        self.assertEqual(r.returncode, 0, "the child that calls replaced_names exited %d:\n%s" % (r.returncode, r.stderr))
        got = json.loads(r.stdout)
        return got["names"], got["elapsed"]

    def test_backtrack_comma_space_list_then_a_clause_returns_fast_and_names_none(self):
        """The line does not end at its number list, so it names none. Head takes past the 10 s kill on this body."""
        names, elapsed = self.replaced_names_timed(self.replaces_list(", ", " from the backlog"))
        self.assertLess(elapsed, 2, "replaced_names took %.2f s on a 40-number list joined by ', ' then a clause; the bound is 2 s" % elapsed)
        self.assertEqual(names, [], "a line whose number list does not end the line names none, and replaced_names named %s" % names)

    def test_backtrack_comma_space_list_ending_in_a_period_names_all_forty(self):  # control: green on the old code
        names, elapsed = self.replaced_names_timed(self.replaces_list(", ", "."))
        self.assertLess(elapsed, 2, "replaced_names took %.2f s on a 40-number list ending in '.'; the bound is 2 s" % elapsed)
        self.assertEqual(names, [1000 + 7 * i for i in range(40)], "the period-ended list should name all 40 numbers in order, and it named %s" % names)

    def test_backtrack_and_amp_and_comma_lists_then_a_clause_return_fast_and_name_none(self):  # control: green on the old code
        for sep in (" and ", " & ", ","):
            with self.subTest(sep=sep):
                names, elapsed = self.replaced_names_timed(self.replaces_list(sep, " from the backlog"))
                self.assertLess(elapsed, 2, "replaced_names took %.2f s on a 40-number list joined by %r then a clause; the bound is 2 s" % (elapsed, sep))
                self.assertEqual(names, [], "a line whose number list does not end the line names none, and replaced_names named %s" % names)


class ReadyChecksRun(unittest.TestCase):
    """The draft step's ready checks run through ci-job with --pinned: a child's pin names a claude-settings commit, so the
    check runs that commit's harness, never the local copy's. The argv keeps its step names and base as before."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_dir = _test_temp.run_folder()  # test-temp-standard: the plain repo below is made in this run's folder
        cls.addClassCleanup(shutil.rmtree, cls.run_dir, True)

    def ci_job_calls(self, checks, events=None, head=None, workflows=None, covered=None):
        """Runs run_ready_checks on a plain repo, with ci-job stubbed to a pass. -> the argv of each ci-job call. `events`, when given,
        takes "ci-job" at each ci-job call and ("wait", caller) at each CPU wait, in the order they happen. `head` is the head's
        .github/stamp.json (text, or a dict to dump), and `workflows` maps each file name under .github/workflows to its text or bytes;
        None writes none. `covered` is checks_run's. A refusal fails the case. What run_ready_checks prints is kept in self.printed."""
        calls, stop = self.checks_run(checks, events, head, workflows, covered)
        if stop is not None:
            self.fail("run_ready_checks refused before its checks ran: %s" % stop)
        return calls

    def checks_run(self, checks, events=None, head=None, workflows=None, covered=None, part=None, closes=None):
        """Runs run_ready_checks as ci_job_calls does, with `covered` as its draft-run rows (the `covered` half of draft_ready_read).
        -> (the argv of each ci-job call, the text of a refusal or None). A refusal is the answer, never an error with a traceback.
        What run_ready_checks prints is kept in self.printed. `closes`, when given, makes it the pre-ready run (`pre`) of a head that
        closes a debt (True) or none (False): the debt read answers it, the clash read passes, and the debt-close lint adds
        "debt retire" to `events`."""
        events = [] if events is None else events
        wt = tempfile.mkdtemp(dir=self.run_dir)
        sh(wt, "git", "init", "-q")
        sh(wt, "git", "checkout", "-q", "-B", "main")
        put(os.path.join(wt, "a.txt"), "a\n")
        if head is not None:
            put(os.path.join(wt, ".github", "stamp.json"), head if isinstance(head, str) else json.dumps(head))
        for name, text in (workflows or {}).items():
            put(os.path.join(wt, ".github", "workflows", name), text)
        sh(wt, "git", "add", "-A"); sh(wt, "git", "commit", "-qm", "a")
        calls, real, stop = [], merge.sh, None
        def stub(args, *a, **k):
            if args[1:2] == [merge.CI_JOB]:
                calls.append(list(args))
                events.append("ci-job")
                steps = [args[i + 1] for i, a in enumerate(args) if a == "--step"]  # ci-job reports each step it was asked for, by its bare name
                return 0, "\n".join("PASS " + s for s in steps)  # a step with no line reads unknown (step_verdicts)
            return real(args, *a, **k)
        out = io.StringIO()
        kwargs = {"part": part} if part else {}  # part only when given
        with contextlib.ExitStack() as stubs, contextlib.redirect_stdout(out), unittest.mock.patch.object(merge, "sh", stub), \
                cpu_wait.patched(cpu_wait.Recorder(events)):
            if closes is not None:
                kwargs["pre"] = (wt, None, {"head": "HEAD", "body": ""})
                debt = types.SimpleNamespace(Unknown=type("Unknown", (Exception,), {}), closes=lambda *_a: ("a debt",) if closes else None)

                def lint(*_a):
                    events.append("debt retire")
                    return "pass", "debt retire", ""
                stubs.enter_context(unittest.mock.patch.object(merge, "load_debt_retire", lambda: debt))
                stubs.enter_context(unittest.mock.patch.object(merge._rp, "clash_verdict", lambda *_a, **_k: ("pass", "open-PR clash", "")))
                stubs.enter_context(unittest.mock.patch.object(merge._rp, "debt_verdict", lint))
            try:
                merge.run_ready_checks(wt, 7, "main", checks, covered=covered, **kwargs)
            except merge.Stop as e:  # a refusal is the answer, never an error with a traceback
                stop = str(e)
        self.printed = out.getvalue()
        return calls, stop

    def test_a_retired_name_is_not_passed_as_a_step(self):
        """A name the head's merge.readyChecks drops, when no workflow of the head holds a step of that name, is not run (ready_list_at_head)."""
        calls = self.ci_job_calls(["check invariants", "retired step"], head=stamp(["check invariants"]),
                                  workflows={"checks.yml": ready_workflow("checks", "check invariants")})
        self.assertEqual(run_steps(calls), [("checks", "check invariants")], "the retired step was passed to ci-job as --step: %s" % (calls,))

    def test_a_retired_name_prints_one_left_out_line(self):
        """The retired name prints one `left out ready check NAME` line (ready_list_at_head)."""
        self.ci_job_calls(["check invariants", "retired step"], head=stamp(["check invariants"]),
                          workflows={"checks.yml": ready_workflow("checks", "check invariants")})
        left = [line for line in self.printed.splitlines() if "left out ready check" in line]
        self.assertEqual(len(left), 1, "the left-out lines are not one for the one retired name: %r" % (left,))
        self.assertTrue(left[0].startswith("merge: left out ready check retired step: "), "the left-out line does not name the retired step: %r" % (left[0],))

    def test_a_dropped_name_whose_step_still_stands_is_passed(self):
        """A name the head's merge.readyChecks drops still runs while a workflow of the head holds its step: in checks.yml, or in
        another workflow file, where a `<job>:<step>` entry runs on its own job. The step may quote its name, end it with a comment, write
        a flow mapping or space out its dash; its job may end with a comment or sit at 4 spaces; a name may hold a `#` or a lone quote
        (ready_list_at_head)."""
        job_top = ready_workflow("checks")  # the file up to its first step: the job line and its `steps:` key
        rows = (
            ("in checks.yml", ["check invariants", "records page"],
             {"checks.yml": ready_workflow("checks", "check invariants", "records page")},
             [("checks", "check invariants"), ("checks", "records page")]),
            ("in another workflow file", ["check invariants", "docs:debt retire"],
             {"checks.yml": ready_workflow("checks", "check invariants"), "docs.yml": ready_workflow("docs", "debt retire")},
             [("checks", "check invariants"), ("docs", "debt retire")]),
            ("a quoted name", ["check invariants", "records page"],
             {"checks.yml": job_top + '      - name: "records page"\n        run: "true"\n'},
             [("checks", "check invariants"), ("checks", "records page")]),
            ("a comment after the name", ["check invariants", "records page"],
             {"checks.yml": job_top + '      - name: records page  # note\n        run: "true"\n'},
             [("checks", "check invariants"), ("checks", "records page")]),
            ("a flow mapping", ["check invariants", "records page"],
             {"checks.yml": job_top + "      - {name: records page, run: true}\n"},
             [("checks", "check invariants"), ("checks", "records page")]),
            ("a dash with spaces after it", ["check invariants", "records page"],
             {"checks.yml": job_top + '      -   name: records page\n        run: "true"\n'},
             [("checks", "check invariants"), ("checks", "records page")]),
            ("a job key with a comment", ["check invariants", "records page"],
             {"checks.yml": "name: checks\non: pull_request\njobs:\n  checks:  # note\n    runs-on: ubuntu-latest\n    steps:\n"
                            '      - name: records page\n        run: "true"\n'},
             [("checks", "check invariants"), ("checks", "records page")]),
            ("jobs indented by 4", ["check invariants", "records page"],
             {"checks.yml": "name: checks\non: pull_request\njobs:\n    checks:\n        runs-on: ubuntu-latest\n        steps:\n"
                            '            - name: records page\n              run: "true"\n'},
             [("checks", "check invariants"), ("checks", "records page")]),
            ("a name with a #", ["check invariants", "records # page"],
             {"checks.yml": job_top + '      - name: "records # page"\n        run: "true"\n'},
             [("checks", "check invariants"), ("checks", "records # page")]),
            ("a name with a lone quote", ["check invariants", "Don't merge check"],
             {"checks.yml": job_top + "      - name: Don't merge check\n        run: \"true\"\n"},
             [("checks", "check invariants"), ("checks", "Don't merge check")]),
        )
        for where, checks, workflows, want in rows:
            with self.subTest(where=where):
                calls = self.ci_job_calls(checks, head=stamp(["check invariants"]), workflows=workflows)
                self.assertEqual(run_steps(calls), want, "a dropped name whose step still stands was not run (%s): %s" % (where, calls))

    def assert_left_out_once(self, name):
        """The run printed one `left out ready check NAME` line, and it names NAME (ready_list_at_head)."""
        left = [line for line in self.printed.splitlines() if "left out ready check" in line]
        self.assertEqual(len(left), 1, "the left-out lines are not one for the one retired name %s: %r" % (name, left))
        self.assertTrue(left[0].startswith("merge: left out ready check %s: " % name), "the left-out line does not name %s: %r" % (name, left[0]))

    def test_a_qualified_name_whose_step_moved_to_another_job_is_retired(self):
        """A `<job>:<step>` name is retired when only another job of the head holds its step: the job it names does not run it, and the
        left-out line names it (ready_list_at_head)."""
        calls = self.ci_job_calls(["check invariants", "checks:debt retire"], head=stamp(["check invariants", "docs:debt retire"]),
                                  workflows={"checks.yml": ready_workflow("checks", "check invariants"),
                                             "docs.yml": ready_workflow("docs", "debt retire")})
        self.assertEqual(run_steps(calls), [("checks", "check invariants")],
                         "a name whose step moved to job docs ran in job checks: %s" % (calls,))
        self.assert_left_out_once("checks:debt retire")

    def test_a_qualified_name_whose_own_job_lost_its_step_is_retired_while_another_job_keeps_the_name(self):
        """Two jobs hold a step of one name, and the head drops it from the job the name names: that name is retired, and the other job's
        entry still runs (ready_list_at_head)."""
        calls = self.ci_job_calls(["check invariants", "checks:records page", "docs:records page"],
                                  head=stamp(["check invariants", "docs:records page"]),
                                  workflows={"checks.yml": ready_workflow("checks", "check invariants"),
                                             "docs.yml": ready_workflow("docs", "records page")})
        self.assertEqual(run_steps(calls), [("checks", "check invariants"), ("docs", "records page")],
                         "a name whose own job lost its step ran there, or the other job's entry did not run: %s" % (calls,))
        self.assert_left_out_once("checks:records page")

    def test_a_bare_name_whose_step_moved_out_of_checks_is_retired(self):
        """A bare name is a step of job checks: it is retired when checks no longer holds the step, though another job of the head does
        (ready_list_at_head)."""
        calls = self.ci_job_calls(["check invariants", "debt retire"], head=stamp(["check invariants"]),
                                  workflows={"checks.yml": ready_workflow("checks", "check invariants"),
                                             "docs.yml": ready_workflow("docs", "debt retire")})
        self.assertEqual(run_steps(calls), [("checks", "check invariants")],
                         "a bare name whose step moved to job docs ran in job checks: %s" % (calls,))
        self.assert_left_out_once("debt retire")

    def test_a_bare_name_whose_checks_lost_its_step_is_retired_while_another_job_keeps_the_name(self):
        """Checks and job docs hold a step of one name, and the head drops it from checks: the bare name is retired, and the docs entry
        still runs (ready_list_at_head)."""
        calls = self.ci_job_calls(["check invariants", "records page", "docs:records page"],
                                  head=stamp(["check invariants", "docs:records page"]),
                                  workflows={"checks.yml": ready_workflow("checks", "check invariants"),
                                             "docs.yml": ready_workflow("docs", "records page")})
        self.assertEqual(run_steps(calls), [("checks", "check invariants"), ("docs", "records page")],
                         "a bare name whose checks lost its step ran in job checks, or the docs entry did not run: %s" % (calls,))
        self.assert_left_out_once("records page")

    def test_a_qualified_name_whose_job_the_head_lacks_falls_back_to_the_bare_search(self):
        """A `<job>:<step>` name whose job no workflow of the head holds is decided by the bare-name search: a workflow that holds the
        step keeps the name, so it runs (ready_list_at_head)."""
        calls = self.ci_job_calls(["check invariants", "docs:debt retire"], head=stamp(["check invariants"]),
                                  workflows={"checks.yml": ready_workflow("checks", "check invariants", "debt retire")})
        self.assertEqual(run_steps(calls), [("checks", "check invariants"), ("docs", "debt retire")],
                         "a name whose job the head lacks was retired though a workflow of the head holds its step: %s" % (calls,))

    def test_a_step_moved_to_another_job_of_the_same_workflow_file_is_retired(self):
        """Two jobs in one workflow file: the job a qualified name names no longer holds its step, though the other job of the file holds
        the same text in a `run: |` block. The name is retired and its left-out line names it, and every other name runs: a job's block ends
        at the next job key, not at the end of the file (ready_list_at_head, job_block)."""
        two_jobs = ("name: checks\non: pull_request\njobs:\n"
                    "  checks-rest:\n    runs-on: ubuntu-latest\n    steps:\n      - name: records page\n        run: \"true\"\n"
                    "  checks-2:\n    runs-on: ubuntu-latest\n    steps:\n      - name: Map check\n        run: |\n          echo \"Map check\"\n"
                    "      - name: Rule audit\n        run: \"true\"\n")
        calls = self.ci_job_calls(["check invariants", "checks-rest:Map check", "checks-2:Rule audit"],
                                  head=stamp(["check invariants", "checks-2:Map check", "checks-2:Rule audit"]),
                                  workflows={"checks.yml": two_jobs})
        self.assertEqual(run_steps(calls), [("checks", "check invariants"), ("checks-2", "Rule audit")],
                         "a name whose job no longer holds its step ran in the other job of its file: %s" % (calls,))
        self.assert_left_out_once("checks-rest:Map check")

    def test_the_ready_checks_run_ci_job_with_pinned(self):
        calls = self.ci_job_calls(["check invariants"])
        self.assertEqual(len(calls), 1, calls)  # precondition: one ci-job run for the one ready check
        self.assertIn("--pinned", calls[0], "the ready checks did not pass --pinned to ci-job: %s" % calls[0])

    def test_the_ready_checks_wait_for_the_cpu_as_ready_checks_before_the_first_ci_job_run(self):
        """The ready checks wait while the CPU is over the brake's limit, as the caller `ready-checks`, and the wait comes before the
        first ci-job run: a loaded machine starts no check (decision machine-load-brake)."""
        events = []
        self.ci_job_calls(["check invariants"], events=events)
        self.assertIn("ci-job", events, "precondition: the ready checks ran ci-job: %s" % (events,))
        self.assertIn(("wait", "ready-checks"), events, "the ready checks did not wait for the CPU as ready-checks: %s" % (events,))
        self.assertLess(events.index(("wait", "ready-checks")), events.index("ci-job"),
                        "the ready checks ran ci-job before the CPU wait: %s" % (events,))

    def test_the_ready_checks_keep_their_step_names_and_base(self):  # the control: the argv --pinned joins is unchanged
        calls = self.ci_job_calls(["check invariants", "records page"])
        self.assertEqual(len(calls), 1, calls)
        argv = [a for a in calls[0][2:] if a != "--pinned"]
        self.assertEqual(argv, ["checks", "--step", "check invariants", "--step", "records page", "--base", "origin/main", "--scoped"], calls[0])

    def test_a_row_the_draft_run_passed_waits_once_as_ready_checks_before_the_uncovered_row_runs(self):  # control: green on the old code, which waits as ready-checks
        events = []
        calls, stop = self.checks_run(["check invariants", "records page"], events=events, covered={"check invariants": ("pass", job_link(7, 3))})
        self.assertIsNone(stop, "the ready checks refused: %s" % stop)
        self.assertEqual(events, [("wait", "ready-checks"), "ci-job"], "the uncovered row did not run after one CPU wait as ready-checks: %r" % (events,))

    def test_a_row_the_draft_run_failed_refuses_before_any_ci_job_run(self):
        calls, stop = self.checks_run(["check invariants", "records page"], covered={"check invariants": ("fail", job_link(7, 3))})
        self.assertIsNotNone(stop, "a row the draft run failed did not refuse the ready checks: the ci-job calls were %r" % (calls,))
        self.assertIn("FAIL in the draft run on GitHub", stop, "the refusal does not name the draft run: %s" % stop)
        self.assertEqual(calls, [], "a ready check ran locally though the draft run failed another row: %r" % (calls,))

    def test_a_row_the_draft_run_passed_is_not_rerun_and_the_rest_still_run(self):
        calls, stop = self.checks_run(["check invariants", "records page"], covered={"check invariants": ("pass", job_link(7, 3))})
        self.assertIsNone(stop, "a row the draft run passed refused the ready checks: %s" % stop)
        self.assertEqual(len(calls), 1, "the ci-job calls were %r, not one for the row the draft run did not run" % (calls,))
        argv = [a for a in calls[0][2:] if a != "--pinned"]
        self.assertEqual(argv, ["checks", "--step", "records page", "--base", "origin/main", "--scoped"],
                         "the row the draft run passed was rerun here, or the other row was lost: %r" % (calls,))
        every = {"check invariants": ("pass", job_link(7, 3))}
        # A CPU wait is for a local test run: with every row covered, only a call that runs the debt-close lint still runs one (its Retire
        # tests). The checks part runs no lint: on a queued base the merge queue run judges the close (ruling own-855-a-keep-debt-close-route-a,
        # owner, 11:39 CST Nov 15 2026, "Keep: the pick stands").
        for case, kwargs, want in (
                ("every row covered", {}, []),
                ("every row covered, the pre-ready run of a head that closes no debt", {"closes": False}, ["debt retire"]),
                ("every row covered, a debt close", {"closes": True}, [("wait", "ready-checks"), "debt retire"]),
                ("every row covered, the checks part of a debt close", {"closes": True, "part": "checks"}, [])):
            with self.subTest(case=case):
                events = []
                calls, stop = self.checks_run(["check invariants"], events=events, covered=every, **kwargs)
                self.assertIsNone(stop, "every row covered refused the ready checks: %s" % stop)
                self.assertEqual(calls, [], "every row covered still ran ci-job: %r" % (calls,))
                self.assertEqual(events, want, "the CPU wait did not follow the local test run that is left: %r" % (events,))
        with self.subTest(case="an uncovered row, the checks part of a debt close"):
            events = []
            calls, stop = self.checks_run(["check invariants"], events=events, closes=True, part="checks")
            self.assertIsNone(stop, "an uncovered row refused the checks part: %s" % stop)
            self.assertEqual(events, [("wait", "ready-checks"), "ci-job"], "the uncovered row did not wait for the CPU before it ran: %r" % (events,))
        with self.subTest(case="every row covered, a full disk"):
            events = []
            with unittest.mock.patch.object(merge, "refuse_full_disk", unittest.mock.Mock(side_effect=merge.Stop("the stand-in floor"))):
                calls, stop = self.checks_run(["check invariants"], events=events, covered=every)
            self.assertEqual((stop, events), ("the stand-in floor", []), "a full disk did not refuse first with every row covered")

    def test_a_head_that_cannot_say_what_it_retires_drops_nothing(self):
        """A head whose stamp has no readyChecks, a readyChecks of the wrong type, or a workflow it cannot read drops no name:
        every name of main's list still runs (ready_list_at_head)."""
        checks = ["check invariants", "records page"]
        rows = (
            ("no readyChecks", json.dumps({"merge": {}}), {"checks.yml": ready_workflow("checks", "check invariants")}),
            ("a readyChecks of the wrong type", stamp("check invariants"), {"checks.yml": ready_workflow("checks", "check invariants")}),
            ("an unreadable workflow", stamp(["check invariants"]),
             {"checks.yml": ready_workflow("checks", "check invariants", "records page").encode() + b"\xff\xfe\n"}),
        )
        for where, head, workflows in rows:
            with self.subTest(where=where):
                calls = self.ci_job_calls(checks, head=head, workflows=workflows)
                self.assertEqual(run_steps(calls), [("checks", "check invariants"), ("checks", "records page")],
                                 "a name was dropped (%s): %s" % (where, calls))
        with self.subTest(where="a qualified name, with the checks workflow unreadable"):
            calls = self.ci_job_calls(["check invariants", "docs:debt retire"], head=stamp(["check invariants"]),
                                      workflows={"checks.yml": ready_workflow("checks", "check invariants").encode() + b"\xff\xfe\n"})
            self.assertEqual(run_steps(calls), [("checks", "check invariants"), ("docs", "debt retire")],
                             "a qualified name was dropped on an unreadable workflow: %s" % (calls,))

    def test_a_list_where_every_name_is_retired_drops_none(self):
        """A head that retires every name of main's list drops none, so the run keeps them all and is never empty, a qualified name
        counted the same as a bare one (ready_list_at_head)."""
        calls = self.ci_job_calls(["records page", "debt retire"], head=stamp(["check invariants"]),
                                  workflows={"checks.yml": ready_workflow("checks", "check invariants")})
        self.assertEqual(run_steps(calls), [("checks", "records page"), ("checks", "debt retire")],
                         "a list that retires every name ran fewer names than it holds: %s" % (calls,))
        with self.subTest(names="qualified"):
            calls = self.ci_job_calls(["checks:records page", "docs:debt retire"], head=stamp(["check invariants"]),
                                      workflows={"checks.yml": ready_workflow("checks", "check invariants"),
                                                 "docs.yml": ready_workflow("docs", "other step")})
            self.assertEqual(run_steps(calls), [("checks", "records page"), ("docs", "debt retire")],
                             "a list whose qualified names are all retired ran fewer names than it holds: %s" % (calls,))

    def test_the_debt_part_ignores_covered_rows_and_runs_no_ci_job(self):
        """run_ready_checks with part "debt" runs the debt-close lint alone: a covered fail row does not refuse it, no ci-job step runs,
        and it takes no CPU wait, since the checks part met the disk floor and the wait (pre_ready_rows)."""
        events = []
        calls, stop = self.checks_run(["check invariants"], events=events, covered={"check invariants": ("fail", job_link(7, 3))}, part="debt")
        self.assertIsNone(stop, "the debt part refused on a covered fail row: %s" % (stop,))
        self.assertEqual(calls, [], "the debt part ran a ci-job step: %r" % (calls,))
        self.assertEqual(events, [], "the debt part waited for the CPU or ran a job: %r" % (events,))

    def test_a_covered_fail_on_a_name_the_head_retires_refuses_nothing(self):
        """A draft-run fail on a row the head's merge.readyChecks retires is dropped before the covered-fail refusal (ready_list_at_head):
        the refusal names no retired row, and the row that stands still runs once."""
        calls, stop = self.checks_run(["check invariants", "retired step"], head=stamp(["check invariants"]),
                                      workflows={"checks.yml": ready_workflow("checks", "check invariants")},
                                      covered={"retired step": ("fail", job_link(7, 3))})
        self.assertIsNone(stop, "a covered fail on a retired name refused the ready checks: %s" % (stop,))
        self.assertEqual(run_steps(calls), [("checks", "check invariants")], "the row that stands did not run once: %s" % (calls,))


class ReadyRecordCites(tm.Env):
    """`merge <pr> --ready` runs the records-and-rules check before the ready mark: the cites action's checks.yml step, named in the base's
    merge.readyChecks, run by ci-job on the head's tree with the PR's base and body. A PR that changes a record a rule sentence cites, leaves
    that sentence as it was, and has no `Rules checked:` body line is refused here, so no full CI rerun (about 42 minutes) is spent on it.
    The fixture runs the real action.yml, read from this repo, and the real probe through a
    launcher that runs lint/compliance_probes.py in place: nothing from this repo is committed into the fixture. The shared aligned fixture
    text is lint/test_compliance_probes.py's. A refusal names the probe's own line for the record and the fix. Each case reads the
    ready mark on the FakeHost (`readies`) and the run's output."""

    CITES_STEP = "Rules and records move together"  # the checks.yml step that uses $/actions/claude-md-cites
    OTHER_STEP = "Other check"  # a passing step of the same job, for the control that names no cites step
    RECORD = aligned.ALIGNED_RECORD
    SLUG = aligned.ALIGNED_ROUND
    REAL_ACTION = os.path.join(os.path.dirname(HERE), "actions", "claude-md-cites", "action.yml")
    REAL_PROBES = os.path.join(os.path.dirname(HERE), "lint", "compliance_probes.py")
    REAL_MERGE_CONFIG = os.path.join(os.path.dirname(HERE), ".github", "stamp.json")
    REAL_CHECKS = os.path.join(os.path.dirname(HERE), ".github", "workflows", "checks.yml")
    WORKFLOW = ("name: checks\non: pull_request\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
                "      - name: %s\n        if: ${{ github.event_name == 'pull_request' }}\n        uses: $/actions/claude-md-cites\n"
                "      - name: %s\n        run: python3 -c 'pass'\n") % (CITES_STEP, OTHER_STEP)
    LAUNCHER = ("import os, runpy, sys\nREAL = %r\nsys.path.insert(0, os.path.dirname(REAL))\nrunpy.run_path(REAL, run_name='__main__')\n"
                % REAL_PROBES)  # the probe's own folder first, so its sibling modules import; the probe file itself is not copied

    def setUp(self):
        super().setUp()
        with open(self.REAL_ACTION, encoding="utf-8") as f:
            action = f.read()  # the action as this repo ships it, so the fixture runs the real steps
        unit, _line = aligned.unit_file(aligned.ALIGNED_CITE)
        self.main_moves({".github/stamp.json": complete_config(readyChecks=[self.CITES_STEP]), ".github/workflows/checks.yml": self.WORKFLOW,
                         "actions/claude-md-cites/action.yml": action, "lint/compliance_probes.py": self.LAUNCHER, "CLAUDE.md": unit,
                         self.RECORD: aligned.aligned_record(aligned.ALIGNED_LINE38)})

    def main_moves(self, files):
        """Commit `files` to main and push it, then merge main into feat, so the PR's diff holds only what a case's feat_moves adds."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        for path, text in files.items():
            put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "main moves"); sh(o, "git", "push", "-q", "origin", "main")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat"); sh(o, "git", "merge", "-q", "--no-edit", "main"); sh(o, "git", "push", "-q", "origin", "feat")

    def feat_moves(self, files):
        """Commit `files` to the PR's branch and push it: the PR's own change."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        for path, text in files.items():
            put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "feat moves"); sh(o, "git", "push", "-q", "origin", "feat")

    def ready(self, body=""):
        """`merge 7 --ready` on this PR, a draft whose body is `body` (None: the body cannot be read). -> (rc, stdout and stderr together)."""
        self.host.draft = True
        self.host.body = body
        return self.run_merge("7", "--ready")

    def changed_record(self):
        return {self.RECORD: aligned.aligned_record(aligned.ALIGNED_LINE38_NEW)}  # the record's line 38 moves; its citing sentence does not

    def assert_scope(self, record):
        """Scope before the subject: the PR changes the cited record when `record` is True, and no cited record otherwise; the citing
        sentence's file (CLAUDE.md) is never changed. Read from the checkout's refs, the diff the probe reads."""
        sh(self.co, "git", "fetch", "-q", "origin")
        paths = set(sh(self.co, "git", "diff", "--name-only", "origin/main", "origin/feat").split())
        self.assertEqual(("CLAUDE.md" in paths, self.RECORD in paths), (False, record), "scope: the PR changes %s" % sorted(paths))

    def test_a_cited_record_changed_without_the_rules_line_is_refused_before_the_ready_mark(self):
        self.feat_moves(self.changed_record())
        self.assert_scope(record=True)
        rc, out = self.ready()
        gaps = [ln for ln in out.splitlines() if "the record changed and this sentence did not" in ln]
        self.assertTrue(any(self.SLUG in ln for ln in gaps), "the refusal does not name the cited record %s:\n%s" % (self.SLUG, out))
        self.assertIn("Rules checked:", out, "the refusal does not name the Rules checked fix:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.host.readies, [], "the ready mark went ahead with a cited record changed and no Rules checked line:\n" + out)

    def test_the_same_pr_passes_the_check_once_its_body_carries_the_rules_checked_line(self):
        self.feat_moves(self.changed_record())
        self.assert_scope(record=True)
        rc, out = self.ready(body=aligned.ALIGNED_RULES_CHECKED)
        self.assertIn("pass %s" % self.CITES_STEP, out, "the records-and-rules check did not pass with its Rules checked line:\n" + out)
        self.assertEqual((rc, self.host.readies), (0, [7]), "the PR with its Rules checked line was not marked ready:\n" + out)

    def test_a_pr_that_changes_no_cited_record_passes_the_check_and_is_marked_ready(self):
        self.feat_moves({"README.md": "a change that cites no record\n"})
        self.assert_scope(record=False)
        rc, out = self.ready()
        self.assertIn("pass %s" % self.CITES_STEP, out, "the records-and-rules check did not pass on a PR that cites no changed record:\n" + out)
        self.assertEqual((rc, self.host.readies), (0, [7]), "a PR that changes no cited record was not marked ready:\n" + out)

    def test_the_cites_step_adds_no_ci_job_start_of_its_own(self):  # the cost pin: its probe runs inside its job's one ci-job start (AlignedCost pins the probe's starts)
        self.main_moves({".github/stamp.json": complete_config(readyChecks=[self.CITES_STEP, self.OTHER_STEP])})
        self.feat_moves({"README.md": "a change that cites no record\n"})
        starts, real = [], merge.sh
        def counted(args, *a, **k):
            if args[1:2] == [merge.CI_JOB]:
                starts.append(list(args))
            return real(args, *a, **k)
        with unittest.mock.patch.object(merge, "sh", counted):
            _rc, out = self.ready()
        self.assertEqual(len(starts), 1, "the ready run started ci-job %d times for one job of two steps, the cites step included:\n%s\n%s" % (len(starts), starts, out))

    def test_an_unreadable_body_is_unknown_naming_the_body_and_refuses_the_ready_mark(self):
        self.feat_moves(self.changed_record())
        self.assert_scope(record=True)
        rc, out = self.ready(body=None)
        self.assertIn("the pull request body cannot be read", out, "the refusal does not name the unreadable body:\n" + out)
        self.assertIn("unknown %s" % self.CITES_STEP, out, "the records-and-rules check did not read as unknown:\n" + out)
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [], "the ready mark went ahead with an unreadable body:\n" + out)

    def test_the_merge_config_names_the_cites_step_as_checks_yml_writes_it(self):
        import workflow_steps  # the one workflow reader (lint/workflow_steps.py), as ci-job reads the file
        with open(self.REAL_CHECKS, encoding="utf-8") as f:
            text = f.read()
        found = []
        for job in re.findall(r"^  ([\w-]+):\s*$", text.split("\njobs:", 1)[-1], re.M):
            for step in workflow_steps.step_blocks(workflow_steps.job_block(text, job)):
                if (workflow_steps.step_key(step, "uses") or "").split(" #")[0] == "$/actions/claude-md-cites":
                    found.append((job, workflow_steps.step_key(step, "name")))
        self.assertEqual(len(found), 1, "checks.yml does not hold one step that uses the cites action: %r" % found)
        job, name = found[0]
        want = name if job == "checks" else "%s:%s" % (job, name)  # ready_job_groups: an entry names its job only when it is not `checks`
        with open(self.REAL_MERGE_CONFIG, encoding="utf-8") as f:
            ready = json.load(f)["merge"].get("readyChecks") or []
        self.assertIn(want, ready, "the merge config's readyChecks does not name the cites step %r: %r" % (want, ready))

    def test_a_ready_list_that_does_not_name_the_cites_step_marks_ready_as_before(self):  # the control: today's behaviour without the entry
        self.main_moves({".github/stamp.json": complete_config(readyChecks=[self.OTHER_STEP])})
        self.feat_moves(self.changed_record())
        self.assert_scope(record=True)
        rc, out = self.ready()
        self.assertIn("pass %s" % self.OTHER_STEP, out, "the other ready check did not pass:\n" + out)
        self.assertEqual((rc, self.host.readies), (0, [7]), "a ready list without the cites step refused a PR the cites probe would refuse:\n" + out)


class ReadyPageState(tm.RecordsEnv):
    """ready_page_state(root, n, host): the state of the records page on a pull request's head, read before the pull request
    is marked ready (decision records-index-at-merge: where the page is tracked, the merge tool rebuilds it before the branch goes ready).
    -> "current", "stale" or "skip". A read that cannot run raises Stop. Nothing is pushed, claimed or locked.
    The real generator runs here, not the fake of RecordsRebuild, so each page is what lint/hook_catalog.py writes.
    Skip: the base is not the default branch, the head holds a Record-claim, or the head lacks the base tip (a False answer).
    An unknown answer about the base tip (None) raises Stop, never a skip.
    """
    def setUp(self):
        tm.Env.setUp(self)  # the real generator (merge.RECORDS as merge.py names it), not RecordsEnv's fake

    def ready_state(self, n=7, root=None):
        fn = getattr(merge, "ready_page_state", None)
        self.assertIsNotNone(fn, "merge.ready_page_state is not defined")  # a missing name is a FAIL with a reason, not an ERROR
        return fn(root or self.co, n, self.host)

    def cut(self, branch, base, files, msg="records", drop=(), page=False):
        """A new branch on origin, cut from origin/<base>: files are written and the paths in drop removed, in one commit pushed from
        the second clone. page=True runs the real generator on that tree first, so the commit carries the page it writes."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", branch, f"origin/{base}")
        for rel in drop:
            sh(o, "git", "rm", "-q", rel)
        for rel, text in files.items():
            put_lf(os.path.join(o, rel), text)
        if page:
            sh(o, sys.executable, merge.RECORDS, "--root", o, "--records-only")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", msg); sh(o, "git", "push", "-q", "origin", branch)

    def no_kinds(self):
        """The base stamps no record kinds, so the generator writes no page for the repo (the claude-settings shape)."""
        self.on("main", {".github/stamp.json": json.dumps(dict(CONFIG, kinds=[]))}, "no stamp kinds")

    def origin_text(self, ref, path):
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "show", f"origin/{ref}:{path}")

    def test_a_page_the_generator_writes_for_the_head_is_current(self):
        self.cut("feat-current", "main", {"debts/gap-one.md": DEBT_TEXT}, page=True)
        self.host.branch = "feat-current"
        self.assertIn("gap-one", self.origin_text("feat-current", "docs/records.md"))  # scope: the page is on the head
        refs_before = self.refs()
        self.assertEqual(self.ready_state(), "current")
        self.assertEqual(self.refs(), refs_before, "the read pushed")
        self.assertEqual(self.worktrees(), 1, "the read left a worktree behind")
        self.assertFalse(self.lock_ref(), "the read took the merge lock")
        self.assertEqual(self.host.readies, [], "the read marked the pull request ready")

    def test_a_head_with_a_debt_and_no_page_is_stale_and_the_read_leaves_no_trace(self):
        self.cut("feat-stale", "main", {"debts/gap-one.md": DEBT_TEXT})
        self.host.branch = "feat-stale"
        self.assertNotIn("docs/records.md", self.tree_names("origin/feat-stale"))  # scope: the head has no page to match
        refs_before = self.refs()
        self.assertEqual(self.ready_state(), "stale")
        self.assertEqual(self.refs(), refs_before, "the read pushed a page: a stale read must not write")
        self.assertEqual(self.worktrees(), 1, "the read left a worktree behind")
        self.assertFalse(self.lock_ref(), "the read took the merge lock")
        self.assertEqual(self.host.readies, [], "the read marked the pull request ready")

    def test_a_full_size_page_round_trips_as_current(self):
        # Full size: thirty debts on the head, each row in the page the generator writes for all of them.
        files = {f"debts/gap-{i:02d}.md": DEBT_TEXT.replace("Gap one", f"Gap {i:02d}") for i in range(1, 31)}
        self.cut("feat-full", "main", files, page=True)
        self.host.branch = "feat-full"
        self.assertEqual(self.origin_text("feat-full", "docs/records.md").count("| `gap-"), 30)  # scope: all thirty rows are on the page
        self.assertEqual(self.ready_state(), "current")

    def test_a_repo_with_no_record_kinds_has_no_page_to_match_and_is_current(self):
        # The empty state: the base config names no record kinds, so the generator writes no page and the head needs none.
        self.no_kinds()
        self.cut("feat-empty", "main", {"notes.txt": "a note\n"})
        self.host.branch = "feat-empty"
        self.assertNotIn("docs/records.md", self.tree_names("origin/feat-empty"))  # scope: no page on the head
        self.assertEqual(self.ready_state(), "current")

    def test_a_head_holding_a_record_claim_is_skipped(self):
        self.cut("feat-claim", "main", {"debts/gap-one.md": DEBT_TEXT}, msg="Claim record numbers\n\nRecord-claim: D-002")
        self.host.branch = "feat-claim"
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "log", "-1", "--format=%(trailers:key=Record-claim,valueonly)", "origin/feat-claim").strip(), "D-002")  # scope: a claim is held
        self.assertEqual(self.ready_state(), "skip")

    def test_a_pull_request_into_a_base_that_is_not_the_default_is_skipped(self):
        self.cut("dev", "main", {"dev.txt": "dev side\n"})
        self.cut("feat-dev", "dev", {"debts/gap-one.md": DEBT_TEXT})
        self.host.branch, self.host.base = "feat-dev", "dev"  # scope: the pull request targets dev, not main
        self.assertEqual(self.host.pr(7)["base"], "dev")
        self.assertEqual(self.ready_state(), "skip")

    def test_a_head_that_lacks_the_base_tip_is_skipped(self):
        self.cut("feat-behind", "main", {"debts/gap-one.md": DEBT_TEXT})
        self.main_moves()  # main moves on after the head was cut, by a change the merge tool does not take as small
        self.host.branch = "feat-behind"
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(subprocess.run(["git", "merge-base", "--is-ancestor", "origin/main", "origin/feat-behind"], cwd=self.co).returncode, 1,
                         "scope: the head holds the base tip, so there is no lack to skip for")
        self.assertEqual(self.ready_state(), "skip")

    def test_a_page_that_cannot_be_rebuilt_raises(self):
        self.cut("feat-bad", "main", {"debts/bad.md": "# Bad\n\n- **Where.** x\n"})
        self.host.branch = "feat-bad"
        self.assertNotIn("**What.**", self.origin_text("feat-bad", "debts/bad.md"))  # scope: the record has no What, so the generator refuses it
        with self.assertRaises(merge.Stop) as cm:
            self.ready_state()
        # A bare Stop would pass on any refusal; the rebuild refusal is the one that names "cannot be rebuilt".
        self.assertIn("cannot be rebuilt", str(cm.exception), "the Stop is not the rebuild refusal: " + str(cm.exception))

    def test_an_ancestry_read_that_cannot_answer_stops_the_read(self):
        """A shallow clone holds main's tip and cuts its path to the head, so the ancestry read answers unknown, never False.
        The read stops, and the ready mark is refused as unknown. A skip would let a stale page through (decision guard-hooks-fail-closed)."""
        self.cut("feat-behind", "main", {"debts/gap-one.md": DEBT_TEXT})
        self.main_moves()  # main moves on after the head was cut, so the head lacks the base tip
        self.host.branch = "feat-behind"
        sh(self.co, "git", "fetch", "-q", "origin")
        main_tip = sh(self.co, "git", "rev-parse", "refs/remotes/origin/main")
        head = sh(self.co, "git", "rev-parse", "refs/remotes/origin/feat-behind")
        shallow = os.path.join(self.t, "shallow")
        error = shallow_clone.make(self.bare, shallow, main_tip)  # holds main's tip; the head's commits are fetched below
        if error:
            raise RuntimeError("shallow fixture could not be built: " + error)
        sh(shallow, "git", "fetch", "-q", "origin", "+refs/heads/feat-behind:refs/remotes/origin/feat-behind")
        tmp, wt = merge.add_worktree(shallow, head)
        try:  # scope before subject: the read in the worktree that ready_page_state makes is the unknown one
            facts = shallow_clone.facts(shallow, main_tip, head)
            self.assertTrue(facts["shallow"] and facts["pin_present"] and facts["ancestor_rc"] == 1,
                            "scope: the clone does not reach the unknown shape: %r" % (facts,))
            self.assertEqual(sh(wt, "git", "rev-parse", "--is-shallow-repository"), "true", "scope: the worktree is not shallow")
            self.assertIsNone(merge.ancestor(wt, "refs/remotes/origin/main", head), "scope: the ancestry read in the worktree is not unknown")
        finally:
            merge.drop_worktree(shallow, tmp, wt)
        try:
            got = self.ready_state(root=shallow)
        except merge.Stop as stop:
            text = str(stop)
            self.assertNotIn("git fetch", text, "the Stop is a failed fetch, not the unknown ancestry: " + text)
            self.assertNotIn("cannot make the worktree", text, "the Stop is a failed worktree, not the unknown ancestry: " + text)
            return
        self.fail("ready_page_state read an unknown ancestry as %r, want Stop" % (got,))


    def test_a_page_the_base_dropped_is_never_stale_on_a_head_that_lacks_the_base_tip(self):  # control: green on the old code, the read skips a head without the tip
        """A head cut while main tracked the records page, then main dropped it. The head lacks main's tip, so the read skips the head and never says stale."""
        self.on("main", {merge.RECORDS_PAGE: "old page\n"})
        self.cut("feat-dropped", "main", {"debts/gap-one.md": DEBT_TEXT})
        DraftReady.main_drops_pages(self, (merge.RECORDS_PAGE,))
        self.host.branch = "feat-dropped"
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertIn(merge.RECORDS_PAGE, self.tree_names("origin/feat-dropped"), "scope: the head does not track the records page the base dropped")
        self.assertNotIn(merge.RECORDS_PAGE, self.tree_names("origin/main"), "scope: origin/main still tracks the records page it dropped")
        self.assertNotEqual(self.ready_state(), "stale", "a page the base no longer tracks reads as stale on a head that lacks the base tip")


class DraftReady(tm.DraftReady):
    """The draft step cases of the ready pass. The helpers and setUp are tm.DraftReady's, in merge/test_merge.py, which holds no case."""

    def setUp(self):
        super().setUp()
        self.host.repo = tm.FAKE_REPO  # a Host names its repo: a ready pass that reads it finds a repo other than claude-settings

    def queued_in(self, repo):
        """The base has a merge queue, and the host names no repo of its own, so the repo name is read through host.api and reads `repo`."""
        self.host.queue = tm.QUEUE_RULE
        self.host.repo = None
        self.host.api = lambda _path: (0, json.dumps({"full_name": repo}))

    def close_with_no_tracked_page(self):
        """PR 7 is a draft that closes a debt whose Retire test is red, on a repo that ignores the records page, as claude-settings does: the
        ready pass rebuilds no page, so it has no page to push first."""
        self.ready_checks_on_main()
        self.main_moves({".gitignore": (merge.RECORDS_PAGE + "\n").encode()})
        self.debt_close_on_green_head(1)
        self.host.draft = True

    def test_a_lane_draft_the_host_will_not_mark_ready_stays_a_draft_with_its_reason(self):  # re-pointed from the batch's --ready (act 4)
        self.lane(101)
        self.host.batch_pulls[101]["draft"] = True
        self.host.ready_refuse = "no mark-ready route is open to this session"
        rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(self.host.readies, [101], "the draft confirm did not ask the host to mark #101 ready once: %s" % out)
        self.assertIn(self.host.ready_refuse, out, "the refused ready's reason is not printed: %s" % out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "the draft went ready though the host refused it: %s" % out)
        self.assertFalse(getattr(self.host, "merged", False), "a draft confirm merged #101: %s" % out)

    def test_a_row_the_draft_run_passed_marks_the_draft_ready_with_no_local_run(self):
        self.ready_checks_on_main()
        self.lane(101)
        self.host.batch_pulls[101]["draft"] = True
        self.covered_by_draft_run("pass")
        with self.ready_check_answers("fail") as ran:  # a local run would fail: the mark ready proves none ran
            rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(ran, [], "the draft confirm ran a ready check here though the draft run passed it: %s" % out)
        self.assertEqual(self.host.readies, [101], "a row the draft run passed did not let the draft confirm mark #101 ready once: %s" % out)
        self.assertEqual(rc, 0, "exit %s, not 0, for a draft whose ready row the draft run passed: %s" % (rc, out))

    def test_a_row_the_draft_run_failed_refuses_the_ready_mark_with_no_local_run(self):
        self.ready_checks_on_main()
        self.lane(101)
        self.host.batch_pulls[101]["draft"] = True
        self.covered_by_draft_run("fail")
        with self.ready_check_answers("pass") as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(ran, [], "the draft confirm ran a ready check here though the draft run failed it: %s" % out)
        self.assertIn("FAIL in the draft run on GitHub", out, "the refusal does not name the draft run: %s" % out)
        self.assertEqual(self.host.readies, [], "a row the draft run failed marked #101 ready: %s" % out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "a row the draft run failed took the draft out of draft: %s" % out)
        self.assertEqual(rc, 1, "exit %s, not 1, for a row the draft run failed: %s" % (rc, out))

    def test_a_rebuilt_page_runs_every_row_here_though_the_draft_run_passed_it(self):
        self.ready_checks_on_main()
        self.lane(101, debt=True)  # the commit adds a debt, so the rebuilt page changes after the draft run
        self.host.batch_pulls[101]["draft"] = True
        self.covered_by_draft_run("pass")
        with self.ready_check_answers("pass") as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "a rebuilt page took the draft run's pass for its row, though the page changed after that run: %s" % out)
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")

    def test_a_debt_close_is_refused_though_the_draft_run_passed_the_ready_rows(self):
        """A covered pass skips the ready row, never the debt-close lint: the rebuilt page deletes a debt, and the lint refuses the close."""
        self.page_citing_close()
        self.covered_by_draft_run("pass")
        rc, out, ran = self.run_draft_on_close("--confirm", [])
        self.assertIn("fail debt retire", out, "the debt-close lint did not refuse a close whose draft run passed the ready rows: %s" % out)
        self.assertEqual(rc, 1, "the draft exited %s, not 1, with a red debt close the draft run did not see: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a draft with a refused debt close was marked ready: %s" % out)
        self.assertTrue(self.host.draft, "a draft with a refused debt close left draft: %s" % out)

    def test_a_lane_draft_with_a_failing_ready_check_is_not_marked_ready(self):  # re-pointed from the batch's --ready (act 4)
        self.ready_checks_on_main()
        self.lane(101)
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("fail") as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "the draft confirm ran no ready check, though merge.readyChecks names one: %s" % out)
        self.assertEqual(self.host.readies, [], "a failing ready check did not refuse the ready mark: %s" % out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "a failing ready check marked #101 ready: %s" % out)
        self.assertEqual(rc, 1, "a failing ready check exited %s, not 1: %s" % (rc, out))

    def test_a_lane_draft_with_passing_ready_checks_is_marked_ready(self):  # the control of the case above
        self.ready_checks_on_main()
        head = self.lane(101)
        self.host.batch_pulls[101]["draft"] = True
        self.queued_in(merge.SETTINGS_REPO)  # this head closes no debt, so no line hands a close to the queue
        handed, real_ready = [], self.host.ready  # handed: the head the host holds when it is asked to mark, the only one a cloud ready() marks

        def ready(n):
            handed.append(getattr(self.host, "passed_head", None))
            return real_ready(n)
        self.host.ready = ready
        with self.ready_check_answers("pass") as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "setup: the draft confirm ran no ready check: %s" % out)
        self.assertEqual(handed, [head], "the draft step did not hand the checked head to the host before the ready mark: %s" % out)
        self.assertNotIn("merge queue", out, "a draft that closes no debt printed a merge queue line: %s" % out)
        self.assertEqual(self.host.readies, [101], "passing ready checks did not let the draft confirm mark #101 ready once: %s" % out)
        self.assertFalse(self.host.batch_pulls[101]["draft"], "#101 is still a draft after its checks passed: %s" % out)
        self.assertEqual(rc, 0, "a draft confirm with its checks passing exited %s: %s" % (rc, out))

    def test_a_lane_draft_whose_ubuntu_leg_failed_is_not_marked_ready(self):
        head = self.draft_run_rows_on_lane_draft([draft_row("touched"), draft_row("run (ubuntu-latest)", "failure", job=3)])
        self.assertEqual(self.host.pr_info(101)["head"], head, "precondition: the draft-run rows are not keyed by the head the ready pass reads")
        rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(self.host.readies, [], "the ready pass marked #101 ready though its draft run failed on ubuntu-latest: %s" % out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "#101 went ready with a failed draft run: %s" % out)
        self.assertEqual(rc, 1, "a ready pass refused for its draft run exited %s, not 1: %s" % (rc, out))
        self.assertIn("ubuntu-latest", out, "the refusal does not name the failed draft-run job: %s" % out)

    def test_a_lane_draft_with_no_draft_run_on_its_head_is_not_marked_ready(self):
        head = self.draft_run_rows_on_lane_draft([], workflow=True)
        self.assertEqual(self.host.pr_info(101)["head"], head, "precondition: the draft-run rows are not keyed by the head the ready pass reads")
        rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(self.host.readies, [], "the ready pass marked #101 ready though its head has no draft run: %s" % out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "#101 went ready with no draft run on its head: %s" % out)
        self.assertEqual(rc, 1, "a ready pass refused for a missing draft run exited %s, not 1: %s" % (rc, out))

    def test_a_lane_draft_with_no_draft_run_and_no_draft_workflow_is_marked_ready(self):  # control for the case above: no draft workflow, so no draft run is owed
        self.draft_run_rows_on_lane_draft([])
        rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(self.host.readies, [101], "a head with no draft workflow and no draft run was not marked ready once: %s" % out)
        self.assertFalse(self.host.batch_pulls[101]["draft"], "#101 is still a draft though its head owes no draft run: %s" % out)
        self.assertEqual(rc, 0, "a ready pass for a head that owes no draft run exited %s, not 0: %s" % (rc, out))

    def test_a_lane_draft_whose_draft_run_passed_on_every_job_is_marked_ready(self):  # control: green on the old code
        self.draft_run_rows_on_lane_draft([draft_row("touched"), draft_row("run (ubuntu-latest)", job=3)])
        rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(self.host.readies, [101], "a draft whose draft run passed was not marked ready once: %s" % out)
        self.assertFalse(self.host.batch_pulls[101]["draft"], "#101 is still a draft after its draft run passed: %s" % out)
        self.assertEqual(rc, 0, "a draft confirm whose draft run passed exited %s: %s" % (rc, out))

    def test_a_lane_draft_with_no_draft_run_under_required_checks_none_is_marked_ready(self):  # control: green on the old code
        # The lane lint's exemption (merge.py, the lane lint's draft read): a base with requiredChecks "none" names no check, so it reads no draft run.
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none"))))
        self.draft_run_rows_on_lane_draft([])
        rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(check_run_reads(self.host.draft_reads), [], "under requiredChecks none the ready pass read the head's check runs for a draft run: %s" % out)
        self.assertEqual(self.host.readies, [101], "under requiredChecks none a head with no draft run was not marked ready: %s" % out)
        self.assertEqual(rc, 0, "a ready pass under requiredChecks none exited %s, not 0: %s" % (rc, out))

    def test_a_green_draft_run_on_the_lane_stands_over_the_tools_page_commit(self):  # red on the old code: the run is read on the page commit
        lane, page = self.draft_on_top(101, lane_rows=self.green_rows())
        self.assert_page_scope_on(page, lane)
        rc, out = self.ready_text()
        self.assertEqual(self.host.readies, [101], f"a green draft run on the lane commit did not stand under the tool's page commit, so #101 was not marked ready once: {out}")
        self.assertEqual(rc, 0, f"a green draft run under the tool's page commit exited {rc}, not 0: {out}")

    def test_a_green_draft_run_on_the_lane_stands_over_a_page_commit_whose_own_run_is_unfinished(self):  # red on the old code: the page's run holds it
        lane, page = self.draft_on_top(101, lane_rows=self.green_rows(), page_rows=[draft_row("touched", status="in_progress")])
        self.assert_page_scope_on(page, lane)
        rc, out = self.ready_text()
        self.assertEqual(self.host.readies, [101], f"a green draft run on the lane commit did not stand while the page commit's own run was unfinished, so #101 was not marked ready once: {out}")
        self.assertEqual(rc, 0, f"the draft exited {rc}, not 0, over a page commit whose run is unfinished: {out}")

    def test_an_unfinished_draft_run_on_the_lane_commit_still_refuses_under_the_tools_page(self):  # control: green on the old code, which reads the page's (no) run
        lane, page = self.draft_on_top(101, lane_rows=[draft_row("touched", status="in_progress")])
        self.assert_page_scope_on(page, lane)
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "an unfinished run on the proven commit")

    def test_a_red_draft_run_on_the_tools_page_commit_still_refuses_over_a_green_lane_run(self):  # control: green on the old code, which reads the red page
        lane, page = self.draft_on_top(101, lane_rows=self.green_rows(), page_rows=[draft_row("touched", "failure", job=1)])
        self.assert_page_scope_on(page, lane)
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "a red run on the live page commit")

    def test_a_red_draft_run_on_the_lane_commit_still_refuses_under_the_tools_page(self):  # control: green on the old code, which refuses the unread page
        lane, page = self.draft_on_top(101, lane_rows=[draft_row("touched", "failure")])
        self.assert_page_scope_on(page, lane)
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "a red run on the proven commit")

    def test_an_unread_draft_run_on_the_lane_commit_still_refuses_under_the_tools_page(self):  # control: green on the old code, which refuses the unread page
        lane, page = self.draft_on_top(101, lane_rows=None)
        self.assert_page_scope_on(page, lane)
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "an unread run on the proven commit")

    def test_a_lane_commit_on_top_of_a_green_lane_run_still_refuses_the_ready_mark(self):  # control: green on the old code
        lane, top = self.draft_on_top(101, lane_rows=self.green_rows(), changes={"lanes/101-again.txt": "more\n"}, generate=False, message="lane 101 again")
        self.assertEqual(sh(self.co, "git", "log", "-1", "--format=%s", top), "lane 101 again", "scope: the top commit is not the lane commit")
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "a lane commit on top of a green run")

    def test_a_hand_edited_records_page_under_the_page_subject_still_refuses_the_ready_mark(self):  # control: green on the old code
        lane, top = self.draft_on_top(101, lane_rows=self.green_rows(), changes={merge.RECORDS_PAGE: "hand edit\n"}, generate=False, debt=False)
        self.assert_page_scope_on(top, lane)  # the hand page has the page's shape; only its content is not the generator's
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "a hand-edited records page under the page subject")

    def test_a_hand_commit_under_the_page_subject_still_refuses_the_ready_mark(self):  # control: green on the old code
        lane, top = self.draft_on_top(101, lane_rows=self.green_rows(), changes={"lanes/101-hand.txt": "hand\n"}, generate=False, debt=False)
        self.assertEqual(sh(self.co, "git", "log", "-1", "--format=%s", top), merge.PAGE_SUBJECT, "scope: the hand commit does not carry the page subject")
        self.assertEqual(sh(self.co, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", top), "lanes/101-hand.txt", "scope: the hand commit changes another file than the lane file")
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "a hand commit under the page subject")

    def test_a_hand_edited_catalog_under_the_page_subject_still_refuses_the_ready_mark(self):  # control: green on the old code
        lane, top = self.draft_on_top(101, lane_rows=self.green_rows(), changes={"docs/catalog.md": "hand edit\n"}, generate=False, debt=False)
        self.assertEqual(sh(self.co, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", top), "docs/catalog.md", "scope: the catalog commit changes another file")
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "a hand-edited catalog under the page subject")

    def test_a_page_commit_over_a_lane_commit_over_a_green_lane_run_still_refuses_the_ready_mark(self):  # control: green on the old code
        lane, middle = self.draft_on_top(101, lane_rows=self.green_rows(), changes={"lanes/101-again.txt": "more\n"}, generate=False, message="lane 101 again")
        top = self.page_over_lane(101)  # the tool's page, generated over the lane commit above it
        self.assertEqual(self.host.pr_info(101)["head"], top, "scope: the pull request's head is not the page commit")
        self.assert_page_scope_on(top, middle)
        rc, out = self.ready_text()
        self.assert_refused_ready(rc, out, "a page commit over a lane commit over a green run")

    def test_fast_checks_refuses_a_red_debt_close_even_with_green_head_ci(self):
        """The pre-ready route (--fast-checks: pre_ready_rows, debt_verdict, debt_check) runs the debt-close lint with no CI gate: a host that reads
        green CI on the head does not lift a close whose Retire check is red. The CI gate applies to the preview only."""
        self.ready_checks_on_main()
        self.debt_close_on_green_head(1)  # the close's own Retire test is red
        with self.ready_check_answers("pass") as ran:
            rc, out, err = self.run_args("7", "--fast-checks")
        text = out + err
        self.assertTrue(ran, "scope: the pre-ready run made no ready-check call: " + text)
        self.assertIn("pass check invariants", text, "scope: the ready check is not a pass: " + text)
        self.assertIn("pass open-PR clash", text, "scope: the open-PR clash is not a pass: " + text)
        self.assertIn("fail debt retire", text, "the pre-ready run did not fail the debt-close lint for a red Retire check with green head CI: " + text)
        self.assertEqual(rc, 1, "the pre-ready run exited %s, not 1, with a red debt close: %s" % (rc, text))
        names_kind(self, text, "retire-target", "red")

    def test_fast_checks_passes_a_debt_close_whose_retire_check_holds_with_green_head_ci(self):
        """The control of the case above: the same pre-ready route, green head CI, and a close whose Retire check holds. The debt line passes."""
        self.ready_checks_on_main()
        self.debt_close_on_green_head(0)
        with self.ready_check_answers("pass") as ran:
            rc, out, err = self.run_args("7", "--fast-checks")
        text = out + err
        self.assertTrue(ran, "scope: the pre-ready run made no ready-check call: " + text)
        self.assertIn("pass open-PR clash", text, "scope: the open-PR clash is not a pass: " + text)
        self.assertIn("pass debt retire", text, "the debt-close lint did not pass a close whose Retire check holds: " + text)
        self.assertEqual(rc, 0, "the pre-ready run exited %s, not 0, with a passing debt close: %s" % (rc, text))

    def test_a_failing_ready_check_on_a_debt_close_pushes_nothing(self):  # red on the old code: the page goes out before the check that fails
        self.page_citing_close()
        events = []
        tm.DebtRetire.spy_checks(self, events)
        tm.DebtRetire.spy_pushes(self, events)
        self.spy_rebuilds(events)
        buf = io.StringIO()
        with self.ready_check_answers("fail", events=events) as ran:
            rc = self.run_merge("7", "--ready", stdout=buf, stderr=buf)[0]
        out = buf.getvalue()
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertEqual([e for e in events if e[0] == "push"], [], f"a failing ready check came after the records page was pushed (run order: {events})")
        self.assertEqual(rc, 1, "a failing ready check exited %s, not 1: %s" % (rc, out))
        self.assertIn("nothing was pushed", out, "the refusal of a failing ready check does not say nothing was pushed: " + out)
        self.assertNotIn("before the checks ran", out, "the refusal says the page was pushed before the checks ran: " + out)
        self.assertEqual(self.host.readies, [], "a failing ready check marked #7 ready: " + out)

    def test_a_draft_run_not_finished_prints_the_quick_checks_before_it_refuses(self):  # red on the old code: the refused run prints a ready pass line the guard reads
        rc, out, ran, events = self.wait_with_quick_checks("pass")
        self.assertTrue(ran, "the quick checks made no ci-job call while the draft run was not finished: " + out)
        refusal = out.find("is not finished, not a pass")
        self.assertNotEqual(refusal, -1, "scope: the draft run was not refused as not finished: " + out)
        before = out[:refusal].splitlines()
        self.assertTrue(any("check invariants" in line and "pass" in line for line in before), "the quick checks' result, a pass, was not printed before the refusal: " + out)
        self.assertEqual(merge_guard._ready_stood_shas(out, merge), set(), "the refused draft run prints a line the ready-mark guard reads as a pass for the head: " + out)
        self.assertEqual(rc, 1, "a draft run not finished exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a draft run not finished marked #101 ready: " + out)
        self.assertEqual(self.lane_pushes(), [], "a draft run not finished pushed to the lane: " + out)

    def test_a_failing_quick_check_while_the_draft_run_is_not_finished_prints_it_and_pushes_nothing(self):  # red on the old code: no check line
        rc, out, ran, events = self.wait_with_quick_checks("fail")
        self.assertTrue(ran, "the quick checks made no ci-job call while the draft run was not finished: " + out)
        failure, refusal = out.find("FAIL: lint-marker"), out.find("is not finished, not a pass")
        self.assertNotEqual(failure, -1, "a failing quick check was not printed while the draft run was not finished: " + out)
        self.assertNotEqual(refusal, -1, "scope: the draft run was not refused as not finished: " + out)
        self.assertLess(failure, refusal, "the failing quick check came after the refusal for the draft run: " + out)
        self.assertEqual(rc, 1, "a failing quick check on a draft run not finished exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a failing quick check marked #101 ready: " + out)
        self.assertEqual(self.lane_pushes(), [], "a failing quick check pushed to the lane: " + out)

    def test_a_busy_mac_with_an_unfinished_draft_run_runs_no_ready_check_and_waits_for_no_cpu(self):  # red on the old code: the quick checks run and wait
        rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass")
        self.assertEqual(ran, [], "a busy Mac with the draft run not finished ran a ready check, when it is refused at once: %s" % out)
        self.assertEqual(waits, [], "a busy Mac with the draft run not finished waited for the CPU, when it is refused at once: %s" % out)
        self.assertEqual(rc, 1, "a busy Mac with the draft run not finished exited %s, not 1: %s" % (rc, out))

    def test_a_busy_mac_refusal_names_the_unfinished_run_and_the_limit(self):  # red on the old code: the refusal names no limit
        rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass")
        self.assertIn("is not finished", out, "the refusal does not say the draft run is not finished: %s" % out)
        self.assertIn("the Mac is over the load brake's limit", out, "the refusal does not say the Mac is over the limit: %s" % out)
        self.assertNotIn("cloud session", out, "a local refusal speaks of a cloud session: %s" % out)

    def test_a_busy_cloud_session_refusal_names_the_session_not_a_mac(self):  # red on the old code: the refusal says the Mac
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}):
            rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass")
        self.assertIn("this cloud session is over the load brake's limit", out, "the refusal does not name the cloud session as over the limit: %s" % out)
        self.assertNotIn("the Mac is over", out, "a cloud refusal says the Mac is over the limit: %s" % out)

    def test_a_busy_mac_refusal_prints_no_ready_pass_line_for_the_ready_mark_guard(self):  # control: the new line is no ready pass for the guard
        rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass")
        self.assertEqual(merge_guard._ready_stood_shas(out, merge), set(), "the busy refusal prints a line the ready-mark guard reads as a pass for the head: %s" % out)

    def test_a_busy_mac_with_an_unfinished_checks_run_refuses_at_once_with_no_worktree_wait_or_ci_job_run(self):  # red on the old code: the rows wait and run here
        with unittest.mock.patch.object(merge, "open_worktree", side_effect=merge.Stop("a worktree was opened")) as opened:
            rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass", touched="completed", checks_read=lambda sha, groups: None)
        self.assertIn("the `checks` run of the draft", out, "scope: the refusal for the unfinished checks run was not printed: %s" % out)
        self.assertNotIn("not finished, not a pass", out, "scope: the lane-touched-tests refusal was printed, not the busy one: %s" % out)
        self.assertEqual(ran, [], "a busy Mac with an unfinished checks run ran a ready check, when it is refused at once: %s" % out)
        self.assertEqual(waits, [], "a busy Mac with an unfinished checks run waited for the CPU, when it is refused at once: %s" % out)
        self.assertEqual(opened.call_count, 0, "a busy Mac with an unfinished checks run opened a worktree, when it is refused at once: %s" % out)
        self.assertEqual(rc, 1, "a busy Mac with an unfinished checks run exited %s, not 1: %s" % (rc, out))
        self.assertIn("is not finished", out, "the refusal does not say the checks run is not finished: %s" % out)
        self.assertIn("limit", out, "the refusal does not name the Mac's limit: %s" % out)

    def test_a_busy_mac_on_another_base_with_an_unfinished_checks_run_refuses_at_once_with_no_worktree_wait_or_ci_job_run(self):  # red on the old code: the busy refusal is gated on the default base, so the rows wait and run here
        with unittest.mock.patch.object(merge, "open_worktree", side_effect=merge.Stop("a worktree was opened")) as opened, \
                unittest.mock.patch.object(merge._rp, "open_merge_worktree", side_effect=merge.Stop("a worktree was opened")) as opened_merge:
            rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass", touched="completed", checks_read=lambda sha, groups: None, base="other-base")
        self.assertEqual(ran, [], "a busy Mac on another base with an unfinished checks run ran a ready check, when it is refused at once: %s" % out)
        self.assertEqual(waits, [], "a busy Mac on another base with an unfinished checks run waited for the CPU, when it is refused at once: %s" % out)
        self.assertEqual(opened.call_count, 0, "a busy Mac on another base with an unfinished checks run opened a worktree, when it is refused at once: %s" % out)
        self.assertEqual(opened_merge.call_count, 0, "a busy Mac on another base with an unfinished checks run opened a merge worktree (open_merge_worktree), when it is refused at once: %s" % out)
        self.assertEqual(rc, 1, "a busy Mac on another base with an unfinished checks run exited %s, not 1: %s" % (rc, out))
        self.assertIn("the `checks` run of the draft", out, "the refusal for the unfinished checks run was not printed: %s" % out)
        self.assertIn("is not finished", out, "the refusal does not say the checks run is not finished: %s" % out)
        self.assertIn("limit", out, "the refusal does not name the Mac's limit: %s" % out)

    def test_both_busy_lines_print_no_ready_pass_line_for_the_ready_mark_guard(self):  # red on the old code: a busy line the guard reads as a pass for the head
        head = "e" * 40
        fields = dict(busy="the Mac is over the load brake's limit (5-minute load 9.00 per CPU, limit 4.00)", sha=head[:9], n=101, checks="check invariants")
        refusal = f"merge: the draft run of lane-touched-tests on {head[:9]} is not finished, not a pass, so #101 stays a draft and nothing was pushed."
        for name, fmt in (("waiting", merge.READY_BUSY_WAITING_FMT), ("unfinished", merge.READY_BUSY_UNFINISHED_FMT)):
            with self.subTest(line=name):
                text = "\n".join([fmt.format(**fields), refusal])  # the full kwarg set: a mutant that adds a field still formats, and fails on its assert
                self.assertIn(head[:9], text, "the text names no head, so an empty read of it proves nothing: %r" % text)
                self.assertEqual(merge_guard._ready_stood_shas(text, merge), set(), "the %s busy line is read by the ready-mark guard as a pass for the head: %r" % (name, text))

    def test_a_busy_mac_with_no_draft_run_waits_once_and_runs_the_rows_as_today(self):  # control: green on the old code, which waits and runs the rows
        self.ready_checks_on_main()
        self.draft_run_rows_on_lane_draft([])  # no draft workflow on the head: no run is owed, so the rows run here
        events = []
        waits = cpu_wait.Recorder(events)
        load_stand_in(self, per_cpu=9.0, limit=4.0)
        with cpu_wait.patched(waits), self.ready_check_answers("pass", events=events) as ran:
            rc, out = self.ready_text()
        self.assertEqual(waits.callers, ["ready-checks"], "a busy Mac with no draft run did not wait once for the CPU as ready-checks: %r\n%s" % (waits.callers, out))
        self.assertTrue(ran, "a busy Mac with no draft run ran no ready check: %s" % out)
        self.assertEqual(rc, 0, "a busy Mac with no draft run and passing rows exited %s, not 0: %s" % (rc, out))

    def idle_with_unfinished_checks_run(self, touched):
        """busy_wait_with_quick_checks on an idle Mac whose head has an unfinished `checks` run. open_worktree is watched, never stopped, so a run that goes on runs its row."""
        with unittest.mock.patch.object(merge, "open_worktree", wraps=merge.open_worktree) as opened:
            rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass", touched=touched, checks_read=lambda sha, groups: None, per_cpu=0.5)
        return rc, out, ran, waits, opened.call_count

    def assert_names_the_run_on_github_and_no_busy_mac(self, out):
        self.assertIn("`checks` run", out, "the message does not name the unfinished checks run: %s" % out)
        self.assertIn("GitHub", out, "the message does not say the checks run is on GitHub: %s" % out)
        self.assertNotIn("over the load brake's limit", out, "an idle Mac is told it is over the load limit: %s" % out)
        self.assertNotIn("busy", out, "an idle Mac is told it is busy: %s" % out)

    def test_an_idle_mac_with_an_unfinished_checks_run_refuses_with_no_row_worktree_push_or_mark(self):  # red on the old code: the idle Mac runs the row and marks the draft ready
        rc, out, ran, waits, opened = self.idle_with_unfinished_checks_run("completed")
        self.assertEqual(ran, [], "an idle Mac ran a ready check while the checks run on GitHub was not finished: %s" % out)
        self.assertEqual(waits, [], "an idle Mac waited for the CPU while the checks run was not finished: %s" % out)
        self.assertEqual(opened, 0, "an idle Mac opened a worktree while the checks run was not finished: %s" % out)
        self.assertEqual(self.lane_pushes(), [], "an idle Mac pushed to the lane while the checks run was not finished: %s" % out)
        self.assertEqual(self.host.readies, [], "an idle Mac marked #101 ready while the checks run was not finished: %s" % out)
        self.assertEqual(rc, 1, "an unfinished checks run exited %s, not 1: %s" % (rc, out))
        self.assert_names_the_run_on_github_and_no_busy_mac(out)

    def test_an_idle_mac_with_both_runs_unfinished_refuses_and_runs_no_row(self):  # red on the old code: the waiting pass runs the row
        rc, out, ran, waits, opened = self.idle_with_unfinished_checks_run("in_progress")
        self.assertEqual(ran, [], "an idle Mac ran a ready check while both runs were not finished: %s" % out)
        self.assertEqual(waits, [], "an idle Mac waited for the CPU while both runs were not finished: %s" % out)
        self.assertEqual(opened, 0, "an idle Mac opened a worktree while both runs were not finished: %s" % out)
        self.assertEqual(self.lane_pushes(), [], "an idle Mac pushed to the lane while both runs were not finished: %s" % out)
        self.assertEqual(self.host.readies, [], "an idle Mac marked #101 ready while both runs were not finished: %s" % out)
        self.assertEqual(rc, 1, "two unfinished runs exited %s, not 1: %s" % (rc, out))
        self.assert_names_the_run_on_github_and_no_busy_mac(out)

    def assert_idle_mac_runs_the_row_and_marks_ready(self, checks_read):
        rc, out, ran, waits, events = self.busy_wait_with_quick_checks("pass", touched="completed", checks_read=checks_read, per_cpu=0.5)
        self.assertTrue(ran, "an idle Mac ran no ready check, though no unfinished checks run covers it: %s" % out)
        self.assertEqual(self.host.readies, [101], "an idle Mac with passing rows did not mark #101 ready once: %s" % out)
        self.assertEqual(rc, 0, "an idle Mac with passing rows exited %s, not 0: %s" % (rc, out))

    def test_an_idle_mac_on_a_head_with_no_checks_run_runs_the_row_here(self):  # control: {} is no run, None is an unfinished one
        self.assert_idle_mac_runs_the_row_and_marks_ready(lambda sha, groups: {})

    def test_an_idle_mac_whose_read_of_the_checks_run_fails_runs_the_row_here(self):  # control
        def read(sha, groups):
            raise merge.Stop("the workflow runs of the head could not be read")
        self.assert_idle_mac_runs_the_row_and_marks_ready(read)

    def test_a_red_check_with_an_unfinished_checks_run_refuses_as_red_not_as_waiting(self):  # control: a red head refuses before any wait
        self.host.state = "red: checks FAILURE"
        rc, out, ran, waits, opened = self.idle_with_unfinished_checks_run("completed")
        self.assertIn("has a red check", out, "a red check with the checks run unfinished was not refused as red: %s" % out)
        self.assertNotIn("is not finished", out, "a red check was refused as a wait: %s" % out)
        self.assertEqual(ran, [], "a red head ran a ready check: %s" % out)
        self.assertEqual(rc, 1, "a red head exited %s, not 1: %s" % (rc, out))

    def test_a_waiting_draft_does_not_rerun_a_row_the_checks_run_already_passed(self):  # red on the old code: the waiting pass reruns the row
        self.ready_checks_on_main()
        self.draft_run_rows_on_lane_draft([draft_row("touched", status="in_progress")], workflow=True)
        self.host.draft_ready_rows = lambda sha, groups: {"check invariants": ("pass", job_link(DRAFT_RUN, 2))}  # the checks run passed this head
        with self.ready_check_answers("pass") as ran:
            rc, out = self.ready_text()
        self.assertEqual(ran, [], "the waiting draft reran a row the checks run already passed on this head: %r\n%s" % (ran, out))
        self.assertEqual(rc, 1, "a waiting draft exited %s, not 1: %s" % (rc, out))

    def test_a_ready_run_reads_the_load_for_its_rows_and_once_more_for_the_cpu_wait(self):  # cost pin: the real CPU wait runs here, so its first poll reads the load and the mode file again
        self.ready_checks_on_main()
        self.draft_run_rows_on_lane_draft([draft_row("touched")], workflow=True)
        reads = []
        load_stand_in(self, per_cpu=0.5, limit=4.0, reads=reads)

        def real_wait(caller, **kwargs):  # the brake's own wait, not cpu_wait's quiet stand-in; a sleep fails the case, and a time cap bounds it
            return REAL_CPU_WAIT(caller, sleep=no_sleep, limit_s=60, platform="darwin")  # load_stand_in's limit is darwin's: Windows would read the busy share instead
        with unittest.mock.patch.object(guard_load_brake, "wait_for_cpu", real_wait), self.ready_check_answers("pass"):
            rc, out = self.ready_text()
        self.assertEqual(reads.count("load"), 2, "a --ready run read the load %d times, want two (ready_load_word for the rows, then the CPU wait's first poll): %r\n%s" % (reads.count("load"), reads, out))
        self.assertEqual(reads.count("mode"), 2, "a --ready run opened the brake mode file %d times, want two (one per load judge): %r\n%s" % (reads.count("mode"), reads, out))

    def test_a_waiting_draft_checks_the_tree_it_would_push_so_its_stale_catalog_passes(self):  # red on the old code: the waiting check reads the stale catalog as it stands
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        self.draft_run_rows_on_lane_draft([draft_row("touched", status="in_progress")], workflow=True,
                                          files={"hooks/guard.sh": "echo guard\n", merge.CATALOG_PAGE: "stale catalog\n"})
        with self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.ready_text()
        self.assertTrue(ran, "scope: the quick checks made no ci-job call while the draft run was not finished: " + out)
        refusal = out.find("is not finished, not a pass")
        self.assertNotEqual(refusal, -1, "scope: the draft run was not refused as not finished: " + out)
        self.assertEqual(self.checked_page(merge.CATALOG_PAGE), "catalog\n- hooks/guard.sh",
                         "the waiting check read a catalog other than the page the tool would push: " + out)
        self.assertIn("pass Hook catalog check", out[:refusal], "the catalog check did not pass before the refusal: " + out)
        self.assertEqual(rc, 1, "a draft run not finished exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a draft run not finished marked #101 ready: " + out)
        self.assertEqual(self.lane_pushes(), [], "the waiting checks pushed to the lane: " + out)

    def test_a_second_ready_on_the_same_head_and_main_hands_ci_job_the_same_cache_key(self):  # red on the old code: the scratch page commit takes the clock, and ci-job keys on its sha
        head = self.stale_waiting_lane()
        keys = []
        self.waiting_run_keys(1800000000, keys)
        self.waiting_run_keys(1800000060, keys)
        self.assertEqual(len(keys), 2, "scope: the two runs made %d ready-check calls, not 2" % len(keys))
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertNotEqual(self.check_reads[0][0], sh(self.co, "git", "rev-parse", f"{head}^{{tree}}"),
                            "scope: the first run's check read the head's own tree, so no page commit was made for the waiting pass")
        self.assertEqual(keys[0][0], keys[1][0], "the second --ready hands ci-job another head to key on than the first: %s, then %s"
                         % (keys[0][0][:9], keys[1][0][:9]))
        self.assertEqual(keys[0][1:], keys[1][1:], "the second --ready hands ci-job another parents, message, tree or base than the first")

    def test_a_moved_main_gives_the_waiting_ready_checks_another_cache_key(self):  # control: green on the old code, which keys on the base's sha
        self.stale_waiting_lane()
        keys = []
        self.waiting_run_keys(1800000000, keys)
        self.main_moves()
        self.waiting_run_keys(1800000000, keys)
        self.assertEqual(len(keys), 2, "scope: the two runs made %d ready-check calls, not 2" % len(keys))
        self.assertEqual(keys[0][0], keys[1][0], "scope: the head the waiting checks key on moved between two runs on one clock: %s, then %s"
                         % (keys[0][0][:9], keys[1][0][:9]))
        self.assertNotEqual(keys[0][3], keys[1][3], "a moved main left the base sha the cache key reads the same, so main is not in the key")

    def test_a_waiting_draft_on_another_base_rebuilds_no_page_and_checks_the_head_as_it_stands(self):  # red on the old code: the waiting pass rebuilds the stale catalog for a base that is not the default
        self.use_fake_generator()
        self.ready_checks_on_main()
        head = self.lane(101, workflow=True, files={"hooks/guard.sh": "echo guard\n", merge.CATALOG_PAGE: "stale catalog\n"})
        self.point_lane_at_base("other-base")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(self.page_at(head, merge.CATALOG_PAGE), "stale catalog", "scope: the head does not carry the stale catalog")
        rc, out = self.waiting_stale_catalog_refusal(head)
        self.assertEqual(self.checked_page(merge.CATALOG_PAGE), "stale catalog",
                         "the waiting pass rebuilt the stale catalog for base feat, which is not the default branch: " + out)

    def test_a_waiting_draft_on_a_record_claim_head_rebuilds_no_page(self):  # red on the old code: the waiting pass rebuilds the stale catalog on a head the draft step stops as a claim
        self.use_fake_generator()
        self.ready_checks_on_main()
        head = self.lane(101, claim=True, workflow=True, files={"hooks/guard.sh": "echo guard\n", merge.CATALOG_PAGE: "stale catalog\n"})
        self.assertIn("Record-claim: D-002", self.commit_message(head), "scope: the head is not a Record-claim head")
        self.assertEqual(self.page_at(head, merge.CATALOG_PAGE), "stale catalog", "scope: the head does not carry the stale catalog")
        rc, out = self.waiting_stale_catalog_refusal(head)
        self.assertEqual(self.checked_page(merge.CATALOG_PAGE), "stale catalog",
                         "the waiting pass rebuilt the stale catalog on a Record-claim head: " + out)

    def test_a_waiting_draft_rebuilds_no_page_the_default_base_dropped(self):  # red on the old code: the waiting pass rebuilds the catalog main dropped, since it names no base
        self.use_fake_generator()
        self.ready_checks_on_main()
        self.main_keeps_pages((merge.CATALOG_PAGE,), text="stale catalog\n")
        head = self.lane(101, workflow=True, files={"hooks/guard.sh": "echo guard\n", merge.CATALOG_PAGE: "stale catalog\n"})
        self.main_drops_pages((merge.CATALOG_PAGE,))
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", head, "--", merge.CATALOG_PAGE), merge.CATALOG_PAGE,
                         "scope: the lane head does not track the catalog main dropped")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", merge.CATALOG_PAGE), "",
                         "scope: origin/main still tracks the catalog it dropped")
        rc, out = self.waiting_stale_catalog_refusal(head)
        self.assertEqual(self.checked_page(merge.CATALOG_PAGE), "stale catalog",
                         "the waiting pass rebuilt the catalog the default base dropped: " + out)

    def test_a_failing_check_while_the_draft_run_is_not_finished_names_the_lanes_head_not_the_scratch_commit(self):  # red on the old code: the refusal names the scratch page commit the check ran on
        head = self.stale_waiting_lane()  # the stale catalog makes the waiting pass commit a scratch page commit, so its head differs from the lane's
        with self.ready_check_answers("fail") as ran:
            rc, out = self.ready_text()
        self.assertTrue(ran, "scope: the waiting ready checks made no ci-job call: " + out)
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertNotEqual(self.check_reads[0][0], sh(self.co, "git", "rev-parse", f"{head}^{{tree}}"),
                            "scope: the failed check read the head's own tree, so the waiting pass made no scratch commit")
        self.assertIn("the ready checks of %s against main FAIL" % head[:9], out,
                      "the failed check of the waiting run does not name the lane's head %s: %s" % (head[:9], out))
        self.assertIn("is not finished, not a pass", out, "scope: the draft run was not refused as not finished: " + out)
        self.assertEqual(rc, 1, "a failing check while the draft run is not finished exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a failing check while the draft run is not finished marked #101 ready: " + out)
        self.assertEqual(self.lane_pushes(), [], "a failing check while the draft run is not finished pushed to the lane: " + out)

    def test_a_finished_green_ready_run_reads_as_a_pass_for_its_head(self):  # control: the reader finds the head a passing ready run stood for
        self.ready_checks_on_main()
        head = self.lane(101, workflow=True)  # no debt: the page is current, so the head is the one the pass line names
        self.host.batch_pulls[101]["draft"] = True
        self.host.draft_rows = {head: self.green_rows()}
        with self.ready_check_answers("pass"):
            rc, out = self.ready_text()
        self.assertEqual(rc, 0, "a finished green ready run exited %s, not 0: %s" % (rc, out))
        self.assertIn(head[:9], merge_guard._ready_stood_shas(out, merge), "the ready-mark guard finds no pass for the head of a finished green ready run: " + out)

    def test_a_ready_pass_does_not_rebuild_a_page_main_no_longer_tracks(self):  # red on the old code: the rebuild commits the pages main dropped
        self.untracked_lane()
        rc, out = self.ready_text()
        self.assertEqual(rc, 0, "the ready pass exited %s, not 0, for a page main no longer tracks: %s" % (rc, out))
        self.assertEqual(self.host.readies, [101], "the ready pass did not mark #101 ready over a page main no longer tracks: " + out)
        for rel in (merge.RECORDS_PAGE, hook_catalog.PAGE):
            self.assertEqual(self.page_pushes(rel), [], f"the ready pass committed a rebuild of {rel}, which main no longer tracks: {out}")
            self.assertEqual(len([line for line in out.splitlines() if rel in line]), 1, f"the ready pass does not say in one line that it skips {rel}: {out}")

    def test_a_ready_pass_does_not_bring_back_a_records_page_main_dropped_while_main_keeps_the_catalog(self):  # red on the old code: the catalog run writes the records page back
        rels = (merge.RECORDS_PAGE, hook_catalog.PAGE)
        self.main_keeps_pages(rels)
        head = self.lane(101, debt=True, workflow=True)
        self.main_drops_pages((merge.RECORDS_PAGE,))
        self.host.batch_pulls[101]["draft"] = True
        self.host.draft_rows = {head: self.green_rows()}
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", hook_catalog.PAGE), hook_catalog.PAGE, "scope: origin/main does not track the catalog it kept")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", merge.RECORDS_PAGE), "", "scope: origin/main still tracks the records page it dropped")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", head, "--", merge.RECORDS_PAGE), merge.RECORDS_PAGE, "scope: the lane head does not track the records page")
        rc, out = self.ready_text()
        self.assertEqual(rc, 0, "the ready pass exited %s, not 0, for a records page main dropped beside the catalog it kept: %s" % (rc, out))
        self.assertEqual(self.page_pushes(merge.RECORDS_PAGE), [], "the ready pass committed the records page main dropped, while main keeps the catalog: " + out)
        self.assertEqual(self.host.readies, [101], "the ready pass did not mark #101 ready over a records page main dropped: " + out)

    def test_a_ready_pass_still_rebuilds_a_page_main_tracks(self):  # control: the rebuild commits the page as today
        rels = (merge.RECORDS_PAGE,)
        self.main_keeps_pages(rels)
        head = self.lane(101, debt=True, workflow=True)
        self.host.batch_pulls[101]["draft"] = True
        self.host.draft_rows = {head: self.green_rows()}
        self.assert_lane_tracks_and_main_does_not(head, rels, tracks=True)
        rc, out = self.ready_text()
        self.assertEqual(rc, 0, "the ready pass exited %s, not 0, for a page main tracks: %s" % (rc, out))
        self.assertTrue(self.page_pushes(merge.RECORDS_PAGE), "the records page main still tracks was not rebuilt and pushed: " + out)
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")

    def test_a_ready_pass_commits_no_concept_page_main_dropped_beside_one_it_keeps(self):  # red on the old code: the concept write commits the page main dropped
        kept = "docs/concepts/second-pilot.md"
        concept_store(self, "Keep the merge pilot small.")
        self.main_keeps_pages((CONCEPT_PAGE, kept), text=concept_page_text(block=""))  # main holds each block empty (decision records-index-at-merge)
        head = self.lane(101, workflow=True, files={CONCEPT_PAGE: concept_page_text(purpose="Purpose: the lane's own edit.\n", block=""), kept: concept_page_text(block="")})  # the lane's own edit to the page main drops
        self.main_drops_pages((CONCEPT_PAGE,), start=head)  # main's drop sits on the lane's head: a merge of a lane edit with the drop would conflict
        self.host.batch_pulls[101]["draft"] = True
        self.host.draft_rows = {head: self.green_rows()}
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertNotEqual(self.page_at(head, CONCEPT_PAGE), self.page_at(self.parents(head)[0], CONCEPT_PAGE),
                            "scope: the lane head's concept page is the copy at the cut, so the lane made no edit to it")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", head, "--", CONCEPT_PAGE), CONCEPT_PAGE, "scope: the lane head does not track the concept page main dropped")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", CONCEPT_PAGE), "", "scope: origin/main still tracks the concept page it dropped")
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", kept), kept, "scope: origin/main does not track the concept page it kept")
        rc, out = self.ready_text()
        self.assertEqual(self.page_pushes(CONCEPT_PAGE), [], "the ready pass committed a concept page main dropped, so main would track it again: " + out)
        self.assertEqual(self.page_pushes(kept), [], "the ready pass committed the concept page main keeps, though its block is empty and nothing is stale: " + out)
        self.assertEqual(rc, 0, "the ready pass exited %s, not 0, for empty concept blocks main dropped or keeps: %s" % (rc, out))
        self.assertEqual(self.host.readies, [101], "the draft did not go ready once, though the ready pass pushed no page: " + out)

    def test_a_base_tree_that_cannot_be_read_stops_the_ready_pass_and_never_reads_as_untracked(self):  # red on the old code: the base is never read
        self.untracked_lane(rels=(merge.RECORDS_PAGE,))  # the base's read of the page fails below, so it must not read as "main dropped it"
        real = merge.git

        def unreadable(cwd, *a, input=None):
            if a[:1] == ("ls-tree",) and merge.RECORDS_PAGE in a and any(x.startswith("origin/") for x in a):
                return 128, "fatal: origin/main cannot be read"
            return real(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", unreadable):
            rc, out = self.ready_text()
        self.assertNotEqual(rc, 0, "a base tree that cannot be read did not stop the ready pass: " + out)
        self.assertEqual(self.lane_pushes(), [], "a base tree that cannot be read still pushed to the lane: " + out)
        self.assertEqual(self.host.readies, [], "a base tree that cannot be read still marked #101 ready: " + out)
        self.assertNotRegex(out, r"was dropped by origin/", "a base tree that cannot be read reads as a page the base dropped: " + out)

    def test_a_confirm_on_a_base_that_dropped_the_page_repairs_nothing_and_stops_nothing(self):  # red on the old code: the heal rebuilds the page
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none"))))
        rels = (merge.RECORDS_PAGE,)
        self.main_keeps_pages(rels)
        head = self.lane(101, debt=True)
        self.main_drops_pages(rels)
        self.assert_lane_tracks_and_main_does_not(head, rels)
        self.host.branch = "lane-101"  # the fake host merges the branch the pull request names; `feat` is the default and no lane's branch
        rc, out = self.run_merge("101", "--confirm")
        self.assertEqual(self.page_pushes(merge.RECORDS_PAGE), [], "the confirm healed a records page the base no longer tracks: " + out)
        self.assertNotIn("modify/delete", out, "the confirm rebuilt the records page the base dropped, so the merge of the base conflicts on that page: " + out)
        self.assertEqual(rc, 0, "the confirm exited %s, not 0, for a page the head did not change and the base dropped: %s" % (rc, out))
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(subprocess.run(["git", "merge-base", "--is-ancestor", head, "origin/main"], cwd=self.co).returncode, 0,
                         "the confirm did not merge the lane head into origin/main, which still exists after the merge: " + out)

    def test_ready_pushes_the_rebuilt_page_before_the_debt_retire_refusal(self):
        self.assert_page_pushed_before_the_debt_refusal("--ready")

    def test_confirm_on_a_draft_pushes_the_rebuilt_page_before_the_debt_retire_refusal(self):
        self.assert_page_pushed_before_the_debt_refusal("--confirm")

    def test_a_failing_debt_close_still_refuses_ready_and_marks_nothing(self):  # control: green on the old code
        self.queued_in(merge.SETTINGS_REPO)  # a head with a rebuilt page keeps its local lint, on a queued base too
        self.assert_failing_close_still_refused("--ready")

    def test_a_failing_debt_close_still_refuses_a_draft_confirm_and_marks_nothing(self):  # control: green on the old code
        self.assert_failing_close_still_refused("--confirm")

    def test_a_queued_claude_settings_draft_leaves_a_debt_close_to_the_merge_queue(self):
        """On a queued claude-settings base the merge queue run judges a debt close, so --ready runs no Retire test here (ruling
        own-855-a-keep-debt-close-route-a, owner, 11:39 CST Nov 15 2026, "Keep: the pick stands"). The repo name is compared casefolded."""
        self.close_with_no_tracked_page()
        self.queued_in(merge.SETTINGS_REPO.upper())
        head = self.head("feat")
        events = []
        tm.DebtRetire.spy_checks(self, events)
        with self.ready_check_answers("pass", events=events) as ran:
            rc, out, err = self.run_args("7", "--ready")
        out += err
        self.assertNotIn("records page pushed", out, "scope: the run pushed a page, so it took the page-first path: %s" % out)
        self.assertEqual(self.host.readies, [7], "a queued claude-settings draft that closes a debt was not marked ready once: %s" % out)
        self.assertEqual(rc, 0, "the draft exited %s, not 0: %s" % (rc, out))
        self.assertTrue(ran, "the ready checks made no ci-job call: %s" % out)
        self.assertNotIn(("check", "debt"), events, "the debt-close lint ran here though the merge queue judges the close (run order: %s)" % events)
        queued = [line for line in out.splitlines() if "merge queue" in line]
        self.assertEqual(len(queued), 1, "the lines that name the merge queue are not one: %r in %s" % (queued, out))
        self.assertNotRegex(queued[0], r"(?i)\bpass", "the merge queue line says pass for a close nothing judged yet: %s" % queued[0])
        self.assertNotIn("pass debt retire", out, "the run says the debt-close lint passed, and it did not run: %s" % out)
        self.assertIn("pass open-PR clash", out, "the open-PR clash was not read: %s" % out)
        self.assertIn(merge.READY_PASS_FMT.format(checks="check invariants", sha=head[:9]), out, "the ready checks' pass line was not said: %s" % out)

    def test_a_debt_close_is_linted_here_unless_the_queue_judges_it(self):  # control: green on the old code
        """Every other draft keeps the local lint: no merge queue, another repo, a queue or repo name that cannot be read, and --fast-checks.
        A clash still refuses on a queued claude-settings base. No refused run pushes or marks, so one fixture serves every row."""
        self.close_with_no_tracked_page()
        self.host.repo = None  # each row's repo name is read through host.api

        def raises(error):
            def read(*_a):
                raise error
            return read

        def named(code, reply):
            return lambda _path: (code, reply)
        settings = named(0, json.dumps({"full_name": merge.SETTINGS_REPO}))
        queued = lambda: tm.QUEUE_RULE  # noqa: E731
        rows = (
            ("no merge queue", "--ready", lambda: None, settings),
            ("another repo", "--ready", queued, named(0, json.dumps({"full_name": tm.FAKE_REPO}))),
            ("the queue read stops", "--ready", raises(merge.Stop("cannot read the rules of main")), settings),
            ("the repo read fails", "--ready", queued, named(1, "gh: HTTP 500 (HTTP 500)")),
            ("the repo read raises", "--ready", queued, raises(OSError("gh could not run"))),
            ("the repo reply names no repo", "--ready", queued, named(0, "{}")),
            ("--fast-checks on a queued claude-settings base", "--fast-checks", queued, settings),
        )
        for case, route, queue_rule, api in rows:
            with self.subTest(case=case), unittest.mock.patch.object(self.host, "queue_rule", queue_rule), \
                    unittest.mock.patch.object(self.host, "api", api, create=True), self.ready_check_answers("pass"):
                self.host.draft, self.host.readies = True, []  # a row that wrongly marked the draft ready does not reach the next
                rc, out, err = self.run_args("7", route)
                self.assertIn("fail debt retire", out + err, "the debt-close lint did not run and refuse here: %s" % (out + err))
                self.assertEqual(rc, 1, "exited %s, not 1, with a red debt close: %s" % (rc, out + err))
                self.assertEqual(self.host.readies, [], "a draft with a red debt close was marked ready: %s" % (out + err))
        with self.subTest(case="a clash on a queued claude-settings base"), self.ready_check_answers("pass"), \
                unittest.mock.patch.object(merge._rp, "clash_verdict", lambda *_a, **_k: ("fail", merge._rp.CLASH_ROW_NAME, "a stand-in clash")):
            self.queued_in(merge.SETTINGS_REPO)
            self.host.draft, self.host.readies = True, []
            rc, out, err = self.run_args("7", "--ready")
            self.assertIn("a stand-in clash", out + err, "the clash read did not refuse: %s" % (out + err))
            self.assertEqual((rc, self.host.readies), (1, []), "a clash did not refuse the draft: %s" % (out + err))

    def test_a_draft_that_deletes_no_debt_pushes_and_leaves_the_mark_to_the_next_run(self):
        """A draft that adds a debt and deletes none. Its head has no row for the debt, so the rebuild changes the page. The run is today's:
        the rebuild, then the debt-close lint (it passes: nothing closes), then the push, then the ready mark."""
        self.ready_checks_on_main()
        self.lane(101, debt=True)
        self.host.batch_pulls[101]["draft"] = True
        events = []
        tm.DebtRetire.spy_checks(self, events)
        tm.DebtRetire.spy_pushes(self, events)
        self.spy_rebuilds(events)
        with self.ready_check_answers("pass") as ran:
            rc, out, err = self.run_args("101", "--ready")
        out += err
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertIn("pass debt retire", out, "scope: the debt-close lint did not pass a draft that closes nothing: " + out)
        self.assertEqual(rc, 0, "the draft that deletes no debt exited %s, not 0: %s" % (rc, out))
        self.assertEqual(events, [("rebuild",), ("check", "debt"), ("push", "lane-101")], f"the draft that deletes no debt ran in another order than today (run order: {events})")
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")

    def test_ready_alone_marks_a_lane_draft_ready_once_and_merges_nothing(self):  # per-lane, from the Q2 pick: --ready is not batch-only
        self.lane(101)
        self.host.batch_pulls[101]["draft"] = True
        rc, out, err = self.run_args("101", "--ready")
        self.assertEqual(rc, 0, "--ready alone on a lane draft exited %s: %s" % (rc, out + err))  # old code: --ready goes with --batch-build only
        self.assertEqual(self.host.readies, [101], "--ready alone did not ask the host to mark #101 ready once: %s" % (out + err))
        self.assertFalse(self.host.batch_pulls[101]["draft"], "#101 is still a draft after --ready: %s" % (out + err))
        self.assertFalse(getattr(self.host, "merged", False), "--ready merged #101: %s" % (out + err))
        self.run_args("101", "--ready")  # the second run finds #101 ready already
        self.assertEqual(self.host.readies, [101], "a second --ready on a ready lane asked the host to mark it ready again")

    def test_a_ready_pass_rebuilds_a_stale_catalog_in_one_commit_and_the_catalog_check_then_passes(self):
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        head = self.lane(101, files={"hooks/guard.sh": "echo guard\n", "docs/catalog.md": "stale catalog\n"})
        tracked = self.tracked_names(head)
        self.assertIn(merge.CATALOG_PAGE, tracked, "scope: the head tracks no catalog, so the pass names no catalog run: " + str(tracked))
        self.assertNotIn(CONCEPT_PAGE, tracked, "scope: the head tracks a concept page, so the pass may name a concept run: " + str(tracked))
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        pushed = self.lane_pushes(101)
        self.assertTrue(pushed, "the ready pass pushed no commit for the stale catalog, so the catalog check refused the draft: " + out)
        self.assertIn("docs/catalog.md", self.pushed_files(pushed[-1]), "the ready pass did not rebuild the stale catalog page into its commit: " + out)
        self.assertEqual(len(pushed), 1, "the ready pass pushed more than one commit for its pages: %s" % pushed)
        self.assertEqual(self.parents(pushed[-1]), [head], "the page commit does not stack on the lane's head: " + out)
        message = self.commit_message(pushed[-1])
        plain = "python3 lint/" + os.path.basename(REAL_GENERATOR)  # the plain run: the catalog's own write, as rebuild_pages starts it
        self.assertEqual(self.verified_runs(pushed[-1]), [merge._GENERATOR, plain], "the ready pass's Verified line does not name exactly the runs it made (records, then the catalog): " + message)
        self.assertIn(f"Drops-lines: {merge.CATALOG_PAGE} -- ", message, "the ready pass's commit does not drop the rebuilt catalog's lines: " + message)
        self.assertEqual(rc, 0, "the draft with a rebuilt catalog exited %s, not 0: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")

    def test_a_ready_pass_whose_catalog_the_generator_still_leaves_stale_refuses_on_the_hook_catalog_check(self):  # control: green on the old code
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        self.lane(101, files={"hooks/guard.sh": "echo guard\n", "docs/catalog.md": "stale catalog\n"})
        self.host.batch_pulls[101]["draft"] = True
        with unittest.mock.patch.dict(os.environ, {"RECORDS_MODE": "silent"}), self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertIn("Hook catalog check", out, "the refusal does not name the Hook catalog check: " + out)
        self.assertEqual(rc, 1, "a stale catalog the pass cannot rebuild exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a draft whose catalog stayed stale was marked ready: " + out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "a draft whose catalog stayed stale left draft: " + out)
        self.assertEqual(self.lane_pushes(101), [], "a pass that rebuilt nothing pushed a commit: " + out)

    def test_a_ready_pass_whose_pages_are_current_pushes_no_commit(self):  # control: green on the old code
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        self.lane(101, files={"hooks/guard.sh": "echo guard\n"}, plain=True)
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertEqual(self.lane_pushes(101), [], "a ready pass whose pages were current pushed a commit: " + out)
        self.assertEqual(rc, 0, "a draft with current pages exited %s, not 0: %s" % (rc, out))
        self.assertEqual(self.host.readies, [101], "a draft with current pages was not marked ready once: " + out)

    def test_a_ready_pass_leaves_an_empty_concept_block_alone_and_the_concept_check_then_passes(self):  # red on the old code: the concept write commits a block the store fills
        concept_store(self, "Keep the merge pilot small.")
        self.hook_catalog_check_on_main()
        head = self.lane(101, files={CONCEPT_PAGE: concept_page_text(records=("first",), block="")})  # the seed's decision, listed so the check sees no decision on no page
        tracked = self.tracked_names(head)
        self.assertIn(CONCEPT_PAGE, tracked, "scope: the head tracks no concept page, so the pass names no concept run: " + str(tracked))
        self.assertNotIn(merge.CATALOG_PAGE, tracked, "scope: the head tracks a catalog, so the pass may name a catalog run: " + str(tracked))
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertEqual(self.page_pushes(CONCEPT_PAGE), [], "the ready pass committed a concept page whose block is empty on main, so the store filled it in its commit: " + out)
        self.assertEqual(self.checked_page(CONCEPT_PAGE), self.page_at(head, CONCEPT_PAGE), "the concept check read a concept page other than the lane's: " + out)
        self.assertEqual(rc, 0, "the draft with an empty concept block exited %s, not 0: %s" % (rc, out))
        self.assertEqual(self.host.readies, [101], "the concept check passed, but the draft did not go ready once: " + out)

    def test_a_ready_pass_leaves_a_catalog_the_head_generator_already_renders(self):  # new: none covers a head whose own generator renders the catalog differently
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        self.lane(101, files={"hooks/guard.sh": "echo guard\n", "docs/records.md": "records\n", merge.CATALOG_PAGE: "head catalog\n- hooks/guard.sh\n",
                                     "lint/hook_catalog.py": fake_generator(catalog="head catalog")})
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertEqual(self.checked_page(merge.CATALOG_PAGE), "head catalog\n- hooks/guard.sh",
                         "the ready pass checked the tool's catalog render in place of the head's own generator's: " + out)
        self.assertEqual(self.host.readies, [101], "the head's own catalog check did not let the draft go ready once: " + out)
        self.assertEqual(rc, 0, "the draft with the head's own catalog exited %s, not 0: %s" % (rc, out))

    def test_a_ready_pass_in_a_repo_that_tracks_no_catalog_makes_none_and_does_not_stop(self):
        self.use_fake_generator()
        self.lane(101, debt=True, files={"hooks/guard.sh": "echo guard\n"})  # hooks/ and no docs/catalog.md, and no settings.json for a plain run to read
        self.host.batch_pulls[101]["draft"] = True
        with unittest.mock.patch.dict(os.environ, {"RECORDS_MODE": "no-settings"}):
            rc, out = self.run_merge("101", "--confirm")
        plain = [args for args in tm.RecordsEnv.generator_calls(self) if RECORDS_ONLY not in args and "--concepts" not in args]
        self.assertEqual(plain, [], "the ready pass ran the plain catalog generator in a repo that tracks no docs/catalog.md: %s" % out)
        self.assertEqual(rc, 0, "a repo with hooks/ and no catalog stopped its ready pass (exit %s): %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")
        pushed = self.lane_pushes(101)
        self.assertEqual([self.pushed_files(sha) for sha in pushed], [[merge.RECORDS_PAGE]], "the ready pass's commit is not the records page alone: %s" % out)
        self.assertIn(merge.VERIFIED_PAGE, self.commit_message(pushed[-1]), "the ready pass's records-page commit does not carry the records page's own Verified line")

    def test_a_ready_pass_leaves_a_concept_page_the_head_generator_already_renders(self):  # new: none covers a head whose own concept render differs from the tool's
        self.use_fake_generator(concept="tool block\n")
        self.hook_catalog_check_on_main()
        head = self.lane(101, files={"docs/records.md": "records\n", CONCEPT_PAGE: concept_page_text(block="head block\n"),
                                     "lint/hook_catalog.py": fake_generator(concept="head block\n")})
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertEqual(self.checked_page(CONCEPT_PAGE), self.page_at(head, CONCEPT_PAGE),
                         "the ready pass checked the tool's concept block in place of the head's own generator's: " + out)
        self.assertEqual(self.host.readies, [101], "the head's own concept check did not let the draft go ready once: " + out)
        self.assertEqual(rc, 0, "the draft with the head's own concept page exited %s, not 0: %s" % (rc, out))

    def test_a_ready_pass_whose_head_tracks_a_concept_page_runs_no_concept_write_and_fetches_no_store(self):
        concept_store(self, "Keep the merge pilot small.")  # origin holds a store, so a fetch of it would succeed
        self.use_fake_generator(concept="fresh block\n")  # a concept write would change the page below
        head = self.lane(101, files={"hooks/guard.sh": "echo guard\n", "docs/catalog.md": "stale catalog\n", CONCEPT_PAGE: concept_page_text()})
        self.assertIn(CONCEPT_PAGE, self.tracked_names(head), "scope: the head tracks no concept page, so the case probes nothing")
        self.host.batch_pulls[101]["draft"] = True
        real_git, fetched = merge.git, []

        def spy(cwd, *a, input=None):
            if a[:1] == ("fetch",) and any("roadmap" in x for x in a):
                fetched.append(a)
            return real_git(cwd, *a, input=input)

        with unittest.mock.patch.object(merge, "git", side_effect=spy):
            rc, out = self.run_merge("101", "--confirm")
        concept = [args for args in tm.RecordsEnv.generator_calls(self) if "--concepts" in args]
        self.assertEqual(concept, [], "the ready pass ran a concept write for a head that tracks a concept page: %s" % out)
        self.assertEqual(fetched, [], "the ready pass fetched the record branch, which only a concept write reads: %s" % out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [], "the draft step pushed the catalog, so it did not mark the draft ready: %s" % out)
        pushed = self.lane_pushes(101)
        self.assertTrue(pushed, "control: the ready pass pushed no commit for the tracked catalog: %s" % out)
        self.assertIn("docs/catalog.md", self.pushed_files(pushed[-1]), "control: the ready pass did not rebuild the tracked catalog: %s" % out)
        self.assertNotIn(CONCEPT_PAGE, self.pushed_files(pushed[-1]), "the ready pass's commit holds the concept page: %s" % out)

    def test_a_ready_pass_that_cannot_read_the_tracked_pages_stops_and_pushes_nothing(self):  # new: none covers a failed read of the tracked pages
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        self.lane(101, debt=True, files={"hooks/guard.sh": "echo guard\n", "docs/catalog.md": "stale catalog\n"})
        self.host.batch_pulls[101]["draft"] = True
        real_git, reached = merge.git, []

        def unreadable_tracks(cwd, *a, input=None):
            if a[:2] == ("ls-tree", "-r") and merge.CATALOG_PAGE in a:
                reached.append(a)
                return 128, "fatal: cannot read the tree"
            return real_git(cwd, *a, input=input)

        with unittest.mock.patch.object(merge, "git", side_effect=unreadable_tracks), self.ready_check_answers("pass", generator=True):
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(reached, "fixture: the tracked-page read never ran, so the stop below tests nothing: " + out)
        self.assertIn("cannot read which generated pages the head tracks", out, "the ready pass does not name the tracked-page read it could not make: " + out)
        self.assertEqual(self.lane_pushes(101), [], "the ready pass pushed a commit after it could not read which pages the head tracks, so it rebuilt blind: " + out)
        self.assertEqual(self.host.readies, [], "the ready pass marked the draft ready after the tracked-page read failed: " + out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "the draft left draft after the tracked-page read failed: " + out)
        self.assertNotEqual(rc, 0, "the ready pass exited 0 after the tracked-page read failed: " + out)

    def test_a_ready_pass_that_cannot_tell_which_pages_its_rebuild_changed_stops_and_pushes_nothing(self):  # new: none covers a failed diff of the rebuild
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        self.lane(101, debt=True, files={"hooks/guard.sh": "echo guard\n", "docs/catalog.md": "stale catalog\n"})
        self.host.batch_pulls[101]["draft"] = True
        real_git, reached = merge.git, []

        def unreadable_diff(cwd, *a, input=None):
            if a[:2] == ("diff-tree", "--name-only") and "--no-commit-id" not in a:
                reached.append(a)
                return 128, "fatal: cannot diff the trees"
            return real_git(cwd, *a, input=input)

        with unittest.mock.patch.object(merge, "git", side_effect=unreadable_diff), self.ready_check_answers("pass", generator=True):
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(reached, "fixture: the rebuild's diff never ran, so the stop below tests nothing: " + out)
        self.assertIn("cannot tell which pages the rebuild changed", out, "the ready pass does not name the rebuild diff it could not read: " + out)
        self.assertEqual(self.lane_pushes(101), [], "the ready pass pushed a commit after it could not tell which pages its rebuild changed: " + out)
        self.assertEqual(self.host.readies, [], "the ready pass marked the draft ready after its rebuild diff failed: " + out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "the draft left draft after its rebuild diff failed: " + out)
        self.assertNotEqual(rc, 0, "the ready pass exited 0 after its rebuild diff failed: " + out)

    def test_a_ready_pass_that_git_cannot_put_back_a_page_the_base_dropped_stops_and_pushes_nothing(self):  # red on the old code: the restore's return code is never read
        self.untracked_lane(rels=(merge.RECORDS_PAGE,))  # main dropped the records page, which the lane still tracks
        real_git, reached = merge.git, []

        def unrestorable(cwd, *a, input=None):
            if a[:3] == ("checkout", "HEAD", "--") and merge.RECORDS_PAGE in a:
                reached.append(a)
                return 128, "fatal: cannot restore the page"
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", side_effect=unrestorable):
            rc, out = self.ready_text()
        self.assertTrue(reached, "fixture: the restore of the dropped records page never ran, so the stop below tests nothing: " + out)
        self.assertIn("cannot put back " + merge.RECORDS_PAGE, out, "the ready pass does not name the page git could not put back: " + out)
        self.assertEqual(self.lane_pushes(), [], "the ready pass pushed after git could not put back a page the base dropped: " + out)
        self.assertEqual(self.host.readies, [], "the ready pass marked #101 ready after git could not put back a page the base dropped: " + out)
        self.assertNotEqual(rc, 0, "the ready pass exited 0 after git could not put back a page the base dropped: " + out)

    def test_a_ready_pass_over_a_concept_page_whose_block_holds_text_refuses_on_the_hook_catalog_check(self):
        concept_store(self, "Keep the merge pilot small.")
        self.hook_catalog_check_on_main()
        self.lane(101, files={CONCEPT_PAGE: concept_page_text()})
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass", generator=True) as ran:
            rc, out = self.run_merge("101", "--confirm")
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertEqual(self.lane_pushes(101), [], "the ready pass pushed a commit for a concept page whose block holds text: " + out)
        self.assertIn("Hook catalog check", out, "the refusal does not name the Hook catalog check: " + out)
        self.assertEqual(rc, 1, "a concept page whose block holds text exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a draft whose concept block holds text was marked ready: " + out)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "a draft whose concept block holds text left draft: " + out)

    def test_a_standing_ready_with_its_own_link_in_the_body_prints_no_session_line(self):
        self.assertIn(OWN_SESSION_LINK, OWN_PR_BODY, "P7, the scope before the subject: the case's body does not name this session")
        rc, out, err = self.ready_as("standing", OWN_PR_BODY)
        self.assertEqual(self.session_note(out + err), [], "--ready named this session's link as missing from a body that holds it: %s" % (out + err))
        self.assertEqual(rc, 0, "--ready with the session's own link was refused: %s" % (out + err))
        self.assertEqual(self.host.readies, [101], "--ready did not mark #101 ready: %s" % (out + err))

    def test_a_standing_ready_without_a_session_link_makes_no_refusal_claim(self):
        for n, body in ((101, "Small edit.\n"), (102, "")):  # an empty body is the state a pull request opened with no text holds
            with self.subTest(body=body):
                self.assertNotIn("claude.ai/code/", body, "P7, the scope before the subject: the case's body names a session link")
                rc, out, err = self.ready_as("standing", body, n=n)
                self.assertNotIn("will refuse", out + err, "--ready says --confirm will refuse a body with no session link, which the gate no longer does: %s" % (out + err))
                self.assertEqual(rc, 0, "the missing link refused --ready: %s" % (out + err))
                self.assertIn(n, self.host.readies, "--ready did not go on to mark #%d ready: %s" % (n, out + err))

    def test_a_standing_ready_with_only_another_sessions_link_makes_no_refusal_claim(self):
        self.assertNotIn(OWN_SESSION_LINK, OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session, so no link is missing")
        self.assertIn("claude.ai/code/session_", OTHER_PR_BODY, "the case's body holds no session link at all")
        rc, out, err = self.ready_as("standing", OTHER_PR_BODY)
        self.assertNotIn("will refuse", out + err, "--ready says --confirm will refuse another session's body, which the gate no longer does: %s" % (out + err))
        self.assertEqual(rc, 0, "another session's link refused --ready: %s" % (out + err))
        self.assertIn(101, self.host.readies, "--ready did not mark #101 ready: %s" % (out + err))

    def test_a_batch_runner_or_an_unrecorded_session_gets_no_session_line_on_ready(self):
        # the body names no session, so only the recorded role decides whether the line is printed. A lane is not driven here: its own-pull-request
        # check needs the lane fixture's repo name and step, which only LaneOwnMerge sets up.
        for n, role in ((101, "batch-runner"), (102, None)):
            with self.subTest(role=role):
                rc, out, err = self.ready_as(role, "Small edit.\n", n=n)
                self.assertEqual(self.session_note(out + err), [], "a session with role %r got the standing session's line on --ready: %s" % (role, out + err))
                self.assertEqual(rc, 0, "a session with role %r was refused its --ready: %s" % (role, out + err))
                self.assertIn(n, self.host.readies, "a session with role %r did not get #%d marked ready: %s" % (role, n, out + err))

    def test_a_standing_ready_without_its_link_goes_on_to_the_ready_mark(self):
        rc, out, err = self.ready_as("standing", "Small edit.\n")
        self.assertNotIn("will refuse", out + err, "--ready says --confirm will refuse a body with no session link: %s" % (out + err))
        self.assertEqual(rc, 0, "a body with no session link refused --ready: %s" % (out + err))
        self.assertEqual(self.host.readies, [101], "--ready did not go on to mark #101 ready: %s" % (out + err))
        self.assertFalse(self.host.batch_pulls[101]["draft"], "#101 is still a draft after --ready: %s" % (out + err))
        self.assertFalse(getattr(self.host, "merged", False), "--ready merged #101: %s" % (out + err))

    def test_a_draft_that_lacks_the_tip_with_a_stale_page_pushes_only_the_page_commit_on_the_kept_head(self):
        old = self.shared_lane(101, debt=True)
        self.main_shares_a_file()  # main moves on: the lane lacks its tip, and the merge with the tip is clean
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        pushed = self.head("lane-101")
        self.assertEqual(self.parents(pushed), [old], "the push is not the records page commit on the kept head alone:\n" + text)
        self.assertEqual(self.log1("%s", pushed), merge.PAGE_SUBJECT, "the pushed head is not the records page commit:\n" + text)
        self.assertEqual(self.lane_pushes(), [pushed], "the run pushed the lane other than once:\n" + text)
        self.assertIn("The green draft run stands.", text, "the preview does not say the green draft run stands:\n" + text)
        self.assertEqual(rc, 0, text)

    def test_a_draft_that_lacks_the_tip_keeps_the_head_when_main_moves_on_a_file_the_pull_request_edits(self):
        old = self.shared_lane(101, page=True, debt=True)
        self.main_shares_a_file()
        tip = self.rev("origin/main")
        base = sh(self.co, "git", "merge-base", old, tip)
        self.assertEqual(self.touched(base, old) & self.touched(base, tip), {self.SHARED},  # scope before the subject
                         "scope: the pull request and main's new commit do not both touch shared.txt: %s / %s"
                         % (sorted(self.touched(base, old)), sorted(self.touched(base, tip))))
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(self.head("lane-101"), old, "a draft that lacks main's tip was pushed to, though its merge with the tip is clean:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "the run pushed to the lane:\n" + text)
        self.assertNotIn("is merged into lane-101", text)  # READY_MERGED_FMT, the line a merge prints
        self.assertIn("The green draft run stands.", text, "the preview does not say the green draft run stands:\n" + text)
        self.assertEqual(self.host.readies, [101], "the draft was not marked ready once:\n" + text)
        self.assertEqual(rc, 0, text)

    def test_a_draft_that_lacks_the_tip_keeps_the_head_when_main_moves_on_other_files(self):
        old = self.lane(101, page=True, debt=True)
        self.main_moves()  # main gains elsewhere.txt, a file the pull request does not touch
        tip = self.rev("origin/main")
        base = sh(self.co, "git", "merge-base", old, tip)
        self.assertTrue(self.touched(base, old) and not self.touched(base, old) & self.touched(base, tip),  # scope before the subject
                        "scope: the pull request's files and main's new files are not disjoint: %s / %s"
                        % (sorted(self.touched(base, old)), sorted(self.touched(base, tip))))
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(self.head("lane-101"), old, "a draft that lacks main's tip was pushed to, though its merge with the tip is clean:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "the run pushed to the lane:\n" + text)
        self.assertNotIn("is merged into lane-101", text)  # READY_MERGED_FMT, the line a merge prints
        self.assertIn("The green draft run stands.", text, "the preview does not say the green draft run stands:\n" + text)
        self.assertEqual(self.host.readies, [101], "the draft was not marked ready once:\n" + text)
        self.assertEqual(rc, 0, text)

    def test_the_ready_checks_of_a_draft_that_lacks_the_tip_read_the_kept_head_before_any_push(self):
        self.ready_checks_on_main()
        old = self.shared_lane(101, debt=True)
        self.main_shares_a_file()
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass") as ran:
            rc, text = self.ready_run()
        pushed = self.head("lane-101")
        self.assertTrue(self.check_reads, "setup: no ready check ran, though merge.readyChecks names one:\n" + text)
        checked, pushes_before = self.check_reads[0]
        self.assertEqual(sh(self.co, "git", "show", f"{checked}:{self.SHARED}").splitlines(), self.SHARED_LANE.splitlines(),
                         "the ready checks read main's version of shared.txt, not the kept head's:\n" + text)
        self.assertEqual(checked, self.rev(f"{pushed}^{{tree}}"), "the ready checks read a tree other than the one pushed:\n" + text)
        self.assertEqual(self.parents(pushed), [old], "the pushed head does not sit on the kept head:\n" + text)
        self.assertEqual(pushes_before, [], "a push to the lane landed before the ready checks ran:\n" + text)
        self.assertEqual(len(ran), 1, "the ready checks did not run once:\n" + text)
        self.assertEqual(rc, 0, text)

    def test_a_draft_that_holds_the_tip_with_a_current_page_pushes_nothing(self):  # control: green on the old code
        old = self.lane(101, page=True, debt=True)
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(rc, 0, text)
        self.assertIn("is current. Nothing was pushed.", text)
        self.assertEqual(self.head("lane-101"), old, "a head that holds the tip was pushed to:\n" + text)
        self.assertEqual(self.lane_pushes(), [])
        self.assertEqual(self.host.readies, [101])

    def test_a_draft_that_holds_the_tip_with_a_stale_page_pushes_only_the_page_commit(self):  # control: green on the old code
        old = self.lane(101, debt=True)
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(rc, 0, text)
        self.assertIn("the records page pushed to lane-101", text)
        pushed = self.head("lane-101")
        self.assertEqual(self.parents(pushed), [old], "the page commit does not sit on the old head alone:\n" + text)
        self.assertEqual(self.log1("%s", pushed), merge.PAGE_SUBJECT, "the pushed head is not the records page commit:\n" + text)
        self.assertEqual(self.lane_pushes(), [pushed], "the run pushed the lane other than once:\n" + text)
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")

    def test_a_draft_whose_merge_with_the_tip_conflicts_stops_and_pushes_nothing(self):  # control: green on the old code
        old = self.lane(101)
        self.main_moves({"lanes/101.txt": "main side\n"})  # main adds the lane's own file with other text: an add-add conflict
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(rc, 1, text)
        self.assertIn("BEHIND:", text)
        self.assertEqual(self.head("lane-101"), old, "a conflicted draft was pushed to:\n" + text)
        self.assertEqual(self.lane_pushes(), [])
        self.assertEqual(self.host.readies, [], "a conflicted draft was marked ready:\n" + text)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "a conflicted draft went ready:\n" + text)

    def test_a_draft_on_a_base_other_than_main_pushes_nothing(self):  # control: green on the old code
        old = self.lane(101)
        self.main_moves()
        sh(self.other, "git", "push", "-q", "origin", "main:refs/heads/release")  # release at main's new tip, which the lane lacks
        self.host.batch_pulls[101].update(base="release", draft=True)
        rc, text = self.ready_run()
        self.assertEqual(rc, 0, text)
        self.assertIn("is not the default branch", text)
        self.assertEqual(self.head("lane-101"), old, "a draft on another base was pushed to:\n" + text)
        self.assertEqual(self.lane_pushes(), [])

    def test_a_conflicting_head_on_another_base_prints_the_conflict_before_the_unfinished_run_refusal(self):  # red on the old code: the conflict stop replaces the refusal
        old = self.other_base_lane(checks=True, main_files={"lanes/101.txt": "main side\n"}, workflow=True)  # main adds the lane's own file with other text: an add-add conflict on release
        self.host.draft_rows = {old: [draft_row("touched", status="in_progress")]}
        rc, out = self.ready_text()
        conflict, refusal = out.find("fail merge with release"), out.find("is not finished, not a pass")
        self.assertNotEqual(conflict, -1, "the head's conflict with release was not printed: " + out)
        self.assertNotEqual(refusal, -1, "the draft run that is not finished was not refused: the conflict stop replaced the refusal: " + out)
        self.assertLess(conflict, refusal, "the conflict came after the unfinished-run refusal: " + out)
        self.assertEqual(rc, 1, "a conflicting draft on release exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.lane_pushes(), [], "a conflicting draft pushed to the lane: " + out)
        self.assertEqual(self.host.readies, [], "a conflicting draft was marked ready: " + out)

    # The four pins below pin lines the built draft step prints: they are green on the built code, by design (the coordinator's
    # ruling for this lane), so no red run is claimed for them.
    def test_a_draft_on_another_base_names_its_dry_merge_and_passes_on_that_sha(self):
        old = self.other_base_lane(checks=True)
        with self.ready_check_answers("pass") as ran:
            rc, text = self.ready_run()
        self.assertTrue(ran, "setup: no ready check ran, though merge.readyChecks names one:\n" + text)
        dry = re.search(r"^merge: the dry merge of ([0-9a-f]{9}) into release is ([0-9a-f]{9})\.$", text, re.M)
        self.assertIsNotNone(dry, "the draft on release printed no dry-merge line:\n" + text)
        self.assertEqual(dry.group(1), old[:9], "the dry-merge line names a head other than the lane's:\n" + text)
        self.assertEqual(rc, 0, text)
        passed = "merge: the ready checks (check invariants) pass on %s." % dry.group(2)
        self.assertIsNotNone(re.search("^" + re.escape(passed) + "$", text, re.M),
                             "the pass line is not the old words over the dry merge's sha:\n" + text)
        self.assertLess(dry.start(), text.index(passed), "the pass line came before the dry-merge line:\n" + text)
        parent = sh(self.co, "git", "rev-parse", dry.group(2) + "^1").strip()
        self.assertTrue(parent.startswith(old[:9]), "the dry merge's first parent is not the lane's head:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "a draft on another base pushed to the lane:\n" + text)

    def test_fast_checks_on_another_base_passes_on_its_dry_sha_and_prints_no_dry_merge_line(self):  # control: the dry line is draft_step's alone
        self.other_base_lane(checks=True)
        with self.ready_check_answers("pass") as ran:
            rc, out, err = self.run_args("101", "--fast-checks")
        text = out + err
        self.assertTrue(ran, "setup: no ready check ran, though merge.readyChecks names one:\n" + text)
        self.assertEqual(rc, 0, text)
        self.assertNotIn("the dry merge of", text, "--fast-checks printed the dry-merge line, which only the draft step prints:\n" + text)
        self.assertRegex(text, r"(?m)^merge: the ready checks \(check invariants\) pass on [0-9a-f]{9}\.$", "--fast-checks printed no pass line:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "--fast-checks pushed to the lane:\n" + text)

    def test_a_draft_on_another_base_with_no_ready_checks_names_its_head_on_the_unchecked_line(self):
        old = self.other_base_lane(checks=False)
        rc, text = self.ready_run()
        self.assertEqual(rc, 0, text)
        self.assertIn("merge: the draft step ran no checks on #101 at %s. Nothing was pushed." % old[:9], text.splitlines(),
                      "no unchecked line names the lane's head:\n" + text)
        self.assertIn("merge: this repo declares no ready checks (merge.readyChecks), so the draft step runs none.", text.splitlines())
        self.assertNotIn("the dry merge of", text, "a base with no ready checks made a dry merge, so it would have a worktree:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "a draft on another base pushed to the lane:\n" + text)

    def test_a_draft_on_main_passes_in_the_same_words_as_before(self):
        self.ready_checks_on_main()
        old = self.lane(101)
        self.host.batch_pulls[101]["draft"] = True
        with self.ready_check_answers("pass") as ran:
            rc, text = self.ready_run()
        self.assertTrue(ran, "setup: no ready check ran, though merge.readyChecks names one:\n" + text)
        self.assertEqual(rc, 0, text)
        self.assertIn("merge: the ready checks (check invariants) pass on %s." % old[:9], text.splitlines(),
                      "the pass line changed its words or its sha:\n" + text)
        self.assertNotIn("the dry merge of", text, "a draft on main made a dry merge:\n" + text)

    def test_a_draft_whose_head_holds_a_record_claim_is_stopped_and_pushes_nothing(self):  # control: green on the old code
        old = self.lane(101, claim=True)
        self.main_moves()  # the lane lacks main's tip, and its merge with the tip is clean: only the claim stops the run
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(rc, 1, text)
        self.assertIn("holds a Record-claim", text)
        self.assertEqual(self.head("lane-101"), old, "a draft that holds a claim was pushed to:\n" + text)
        self.assertEqual(self.lane_pushes(), [])
        self.assertEqual(self.host.readies, [])

    def test_a_refused_push_of_the_records_page_leaves_the_draft_unmarked(self):  # control: green on the old code
        old = self.lane(101, debt=True)
        self.main_moves()  # main moves on; the head is kept, and its stale page is the one push the run makes
        self.refuse_pushes()  # every push to origin is refused from here on
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(rc, 1, text)
        self.assertIn(self.PUSH_REFUSAL, text, "the run did not stop at the refused push:\n" + text)
        self.assertEqual(self.head("lane-101"), old, "a refused push moved the lane:\n" + text)
        self.assertEqual(self.host.readies, [], "a draft whose push was refused was marked ready:\n" + text)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "a draft whose push was refused went ready:\n" + text)

    def test_a_merge_that_cannot_be_read_stops_and_pushes_nothing(self):  # control: green on the old code
        old = self.lane(101)
        self.main_moves()
        self.merge_tree_faults((128, "fatal: simulated merge-tree failure"))  # every merge-tree call of the run exits 128
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(rc, 1, text)
        self.assertIn("UNKNOWN:", text)
        self.assertEqual(self.head("lane-101"), old, "a merge that could not be read moved the lane:\n" + text)
        self.assertEqual(self.lane_pushes(), [])
        self.assertEqual(self.host.readies, [], "a draft whose merge could not be read was marked ready:\n" + text)
        self.assertTrue(self.host.batch_pulls[101]["draft"], "a draft whose merge could not be read went ready:\n" + text)

    def test_a_confirm_on_a_draft_that_lacks_the_tip_with_a_current_page_pushes_no_merge(self):
        old = self.lane(101, page=True, debt=True)
        self.main_moves()
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.run_merge("101", "--confirm")
        self.assertEqual(self.head("lane-101"), old, "a --confirm on a draft pushed a merge of main:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "a --confirm on a draft pushed to the lane:\n" + text)
        self.assertEqual(rc, 0, text)
        self.assertIn("is current. Nothing was pushed.", text)

    def test_a_confirm_on_a_draft_that_lacks_the_tip_with_a_stale_page_pushes_only_the_page_commit(self):
        old = self.lane(101, debt=True)
        self.main_moves()
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.run_merge("101", "--confirm")
        pushed = self.head("lane-101")
        self.assertEqual(self.parents(pushed), [old], "the pushed head is not the page commit on the old head alone; a merge of main went with it:\n" + text)
        self.assertEqual(self.log1("%s", pushed), merge.PAGE_SUBJECT, "the pushed head is not the records page commit:\n" + text)
        self.assertEqual(self.lane_pushes(), [pushed], "the run pushed the lane other than once:\n" + text)
        self.assertEqual(rc, 0, text)

    def test_ready_on_a_pull_request_that_is_ready_already_pushes_nothing_though_main_moved(self):  # the guard in the --ready dispatch
        old = self.lane(101, debt=True)
        self.main_moves()
        self.host.batch_pulls[101]["draft"] = False  # already ready: the guard must leave it alone, with no push and no mark
        rc, text = self.ready_run()
        self.assertEqual(self.head("lane-101"), old, "--ready on a ready pull request pushed to its head:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "--ready on a ready pull request pushed to the lane:\n" + text)
        self.assertEqual(rc, 0, text)
        self.assertIn("is ready already", text)
        self.assertEqual(self.host.readies, [], "--ready on a ready pull request asked the host to mark it ready:\n" + text)
        self.assertFalse(self.host.batch_pulls[101]["draft"], "a ready pull request went back to draft:\n" + text)

    def test_a_pull_request_that_turns_draft_after_its_preview_read_pushes_no_merge_of_main(self):  # mutant: merge_main=True on the turned-draft call
        old = self.lane(101, page=True, debt=True)
        self.main_moves()  # main moves on, and the merge with the tip is clean: the confirm's preview says the green run stands
        self.host.batch_pulls[101]["draft"] = False  # ready at the preview read, a draft from the read after the lock on
        real, reads = self.host.pr, []

        def turning(number):
            info = real(number)
            info["draft"] = bool(reads)
            reads.append(number)
            return info
        with unittest.mock.patch.object(self.host, "pr", side_effect=turning):
            rc, text = self.run_merge("101", "--confirm")
        self.assertEqual(len(reads), 2, "setup: the run did not read the pull request at the preview and again after the lock:\n" + text)
        self.assertEqual(self.head("lane-101"), old, "a confirm of a pull request that turned draft pushed a merge of main:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "a confirm of a pull request that turned draft pushed to the lane:\n" + text)
        self.assertEqual(rc, 0, text)
        self.assertIn("is current. Nothing was pushed.", text)
        self.assertIn("The green run stands.", text, "the confirm's draft step did not print its own preview line, so it ran with the --ready flag:\n" + text)

    def test_a_head_that_is_an_ancestor_of_main_is_kept_not_fast_forwarded(self):
        old = self.lane(101, page=True, debt=True)
        self.main_moves(start="origin/lane-101")  # main moves on from the lane's own commit, so the head is an ancestor of main's tip
        tip = self.rev("origin/main")
        self.assertEqual(self.parents(tip), [old], "setup: main's tip is not a child of the head")
        self.host.batch_pulls[101]["draft"] = True
        rc, text = self.ready_run()
        self.assertEqual(self.head("lane-101"), old, "a head that is an ancestor of main was moved, not kept:\n" + text)
        self.assertEqual(self.lane_pushes(), [], "the run pushed to the lane:\n" + text)
        self.assertNotIn("is merged into lane-101", text)  # READY_MERGED_FMT, the line a merge prints
        self.assertIn("The green draft run stands.", text, "the preview does not say the green draft run stands:\n" + text)
        self.assertEqual(self.host.readies, [101], "the draft was not marked ready once:\n" + text)
        self.assertEqual(rc, 0, text)


class DraftReadyCovered(unittest.TestCase):
    """merge.draft_ready_read asks the host for the ready rows of the head, never for the records row (DRAFT_READY_NOT_READ). A read that
    stops gives no row, and the run says that each row runs here."""

    def test_the_records_row_is_never_asked_of_the_draft_run(self):
        asked = []

        def read(sha, groups):
            asked.extend(bare for group in groups.values() for _, bare in group)
            return {declared: ("pass", "https://x/2") for group in groups.values() for declared, _ in group}  # a host answers only the rows it is asked
        got = merge.draft_ready_read(unittest.mock.Mock(draft_ready_rows=read), {"head": READY_SHA}, [merge.RECORDS_STEP, "check invariants"])[0]
        self.assertNotIn(merge.RECORDS_STEP, asked, "the draft run was asked for the records row, which reads the PR body: %r" % (asked,))
        self.assertEqual(got, {"check invariants": ("pass", "https://x/2")}, "the covered rows named the records row or lost the other: %r" % (got,))

    def test_a_read_that_stops_gives_no_row_and_says_each_row_runs_here(self):
        def read(sha, groups):
            raise merge.Stop("the workflow runs of the head could not be read")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            got = merge.draft_ready_read(unittest.mock.Mock(draft_ready_rows=read), {"head": READY_SHA}, ["check invariants"])[0]
        self.assertEqual(got, {}, "a read that stopped left rows covered: %r" % (got,))
        self.assertIn("were not read from the draft run", out.getvalue(), "the stopped read was not named: %r" % out.getvalue())

    # The records row is covered by the body-edit run's commit status on the head. These cases read it through the real Host.records_body_status,
    # so a status by another creator, in another state, or for another body is read as the row not covered.
    RECORDS_BODY = "Fixes the é case.\r\nsecond line\r\n"  # CRLF and a non-ASCII byte: the hash is of the body's bytes as held

    def records_hash(self, body):
        import hashlib
        return "body-sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()

    def records_status(self, state, description, creator=None):
        return {"context": merge.Host.RECORDS_BODY_CONTEXT, "state": state, "description": description,
                "target_url": "https://x/records-body", "creator": {"login": creator or merge.Host.RECORDS_BODY_CREATOR}}

    def records_read(self, statuses, body=None, error=None):
        host = ReadyRunsHost({READY_SHA: []}, {}, statuses_of={READY_SHA: list(statuses)}, statuses_error=error)
        return merge.draft_ready_read(host, {"head": READY_SHA, "body": self.RECORDS_BODY if body is None else body}, [merge.RECORDS_STEP])

    def test_a_records_status_whose_hash_is_the_body_held_covers_the_row_as_pass_or_fail_with_its_link(self):
        for state, verdict in (("success", "pass"), ("failure", "fail")):
            with self.subTest(state=state):
                covered, _ = self.records_read([self.records_status(state, self.records_hash(self.RECORDS_BODY))])
                self.assertEqual(covered, {merge.RECORDS_STEP: (verdict, "https://x/records-body")}, "a %s records status of the body held read as %r" % (state, covered))

    def test_a_records_status_of_another_body_reads_nothing(self):
        covered, _ = self.records_read([self.records_status("success", self.records_hash(self.RECORDS_BODY + "edited\r\n"))])
        self.assertEqual(covered, {}, "a records status of an edited body covered the row: %r" % (covered,))

    def test_a_records_status_by_another_creator_reads_nothing(self):
        covered, _ = self.records_read([self.records_status("success", self.records_hash(self.RECORDS_BODY), creator="someone-else")])
        self.assertEqual(covered, {}, "a records status by another creator covered the row: %r" % (covered,))

    def test_a_records_status_in_another_state_reads_nothing(self):
        for state in ("pending", "error"):
            with self.subTest(state=state):
                covered, _ = self.records_read([self.records_status(state, self.records_hash(self.RECORDS_BODY))])
                self.assertEqual(covered, {}, "a %s records status covered the row: %r" % (state, covered))

    def test_no_records_status_reads_nothing(self):  # control: the row runs here
        covered, _ = self.records_read([])
        self.assertEqual(covered, {}, "a head with no records status covered the row: %r" % (covered,))

    def test_a_records_status_read_that_stops_prints_one_line_and_reads_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            covered, _ = self.records_read([], error="the commit statuses could not be read")
        lines = out.getvalue().splitlines()
        self.assertEqual(covered, {}, "a stopped records read covered the row: %r" % (covered,))
        self.assertEqual(len(lines), 1, "a stopped records read printed %d lines, not one: %r" % (len(lines), lines))
        self.assertIn("the records row was not read", lines[0], "the stopped records read was not named: %r" % lines[0])

    # draft_ready_read at the function level, with a host that answers what the draft run and the records read answer.
    def test_a_draft_run_not_finished_gives_no_row_and_says_unfinished(self):
        host = unittest.mock.Mock(draft_ready_rows=lambda sha, groups: None)
        got = merge.draft_ready_read(host, {"head": READY_SHA}, ["check invariants"])
        self.assertEqual(got, ({}, True), "a draft run not finished was read as %r, not as no row and unfinished" % (got,))

    def test_a_head_with_no_draft_run_gives_no_row_and_is_not_unfinished(self):  # control
        host = unittest.mock.Mock(draft_ready_rows=lambda sha, groups: {})
        got = merge.draft_ready_read(host, {"head": READY_SHA}, ["check invariants"])
        self.assertEqual(got, ({}, False), "a head with no draft run was read as %r, not as no row and not unfinished" % (got,))

    def test_a_records_status_that_matches_the_body_covers_the_records_row_at_function_level(self):
        body = "Fixes the é case.\r\nsecond line\r\n"
        host = unittest.mock.Mock(draft_ready_rows=lambda sha, groups: {},
                                  records_body_status=lambda sha: ("success", self.records_hash(body), "https://x/records-body"))
        covered, unfinished = merge.draft_ready_read(host, {"head": READY_SHA, "body": body}, [merge.RECORDS_STEP, "check invariants"])
        self.assertEqual(covered, {merge.RECORDS_STEP: ("pass", "https://x/records-body")}, "a records status matching the body held did not cover the records row: %r" % (covered,))
        self.assertFalse(unfinished, "a finished draft run read as unfinished")


if __name__ == "__main__":
    unittest.main()
