#!/usr/bin/env python3
"""Host read cases of the merge tool (decision merge-split-by-family): the FastOnly host reads, the REST routes, the gh stderr hint and the wait step lines,
moved out of merge/test_merge.py. Their bodies are unchanged, but for a `tm.` qualifier on a TestCase of that file.

Run: python3 merge/test_merge_host.py
One class: python3 merge/test_merge_host.py WaitStepLines

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p`.
"""
import contextlib
import io
import json
import os
import pathlib
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    LIST_CALL, MERGE_CALL, NOT_MERGEABLE, PLAIN_403_API, RATE_API_403, RATE_LADDER, REVIEW_MARKER, STATE_READ, STDERR_HINT,
    DraftRunReads, cpu_wait, disk_floor, draft_row, gh_case_setup, install_model_guard, merge, rest_err, sh,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class FastOnlyHost(DraftRunReads):
    """The real Host with its check-run pages scripted, as DraftRunReads does, and no workflow run: head_state then reads the head's check rows
    alone, and Host.fast_only reads the QUEUE_DEFERRED_JOB marker among them."""

    def runs(self, sha):
        return []


class FastOnlyRead(unittest.TestCase):
    """Host.fast_only, on the real Host. Its marker is the QUEUE_DEFERRED_JOB row of the head's check runs: a passing row
    makes the head fast-only, and no such row leaves it not fast-only. Each case reads the head through head_state, which fills the rows fast_only reads."""

    SHA = "d" * 40

    def fast_only(self, rows):
        host = FastOnlyHost({self.SHA: rows}, [])
        host.head_state(7, self.SHA)  # the read that fills the head's check rows
        return host.fast_only(self.SHA)

    def test_a_head_whose_queue_deferred_job_passed_is_fast_only(self):
        self.assertTrue(self.fast_only([draft_row(merge.QUEUE_DEFERRED_JOB, "success")]), "a passing queue-deferred row did not read the head as fast-only")

    def test_a_head_with_no_queue_deferred_row_is_not_fast_only(self):
        self.assertFalse(self.fast_only([draft_row("checks", "success")]), "a head with no queue-deferred row read as fast-only")


class RestRoutes(tm.Env):
    """c53: the merge tool reads and merges through the REST API (`gh api`), never GraphQL, which a Claude Code cloud session answers with HTTP 403
    (the fake gh answers it that way, and a GraphQL call that reaches it fails the test). Each case pins one way a REST read could count a pending or
    red check as green, drop a check or a pull request, or merge a head nobody read. The fake behaves as gh does: a list read gives one page unless
    --paginate is given, object pages come back to back, and fields without -X make a POST. Not a GhHalf subclass: the GhHalf tests must not run twice."""
    set, calls, gh_host, go, gh_state, reverted = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.go, tm.GhHalf.gh_state, tm.GhHalf.reverted

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    # ---- the checks of a head are the check runs AND the commit statuses

    def test_one_green_check_run_and_one_pending_status_is_pending_in_the_preview_and_not_waited_on(self):
        """The preview shows a pending status that is not required; the wait does not hold on it. Ruling: step merge-waits-required-only, wait only on the required check."""
        self.set(checks_seq=[[("checks", "pass", ""), ("deploy", "pending", "https://x/s", "status")]], runs_seq=[[("checks", "completed", "success")]])
        verdict, detail = self.gh_host().head_read(7)  # the preview reads every check: the pending status shows
        self.assertEqual(verdict, "pending", detail)
        self.assertIn("deploy", detail)
        rc, out = self.go()  # the wait holds on the required checks only
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Still pending", out)
        self.assertNotIn(60, self.paused)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_failed_or_errored_status_is_red(self):
        for bucket in ("fail", "error"):  # the status states failure and error
            with self.subTest(status=bucket):
                self.set(checks_seq=[[("checks", "pass", ""), ("deploy", bucket, "https://x/s", "status")]])
                verdict, detail = self.gh_host().head_read(7)
                self.assertEqual(verdict, "red", detail)
                self.assertIn("deploy", detail)
                rc, out = self.go()
                self.assertEqual(rc, 1, out)
                self.assertIn("a check is red: deploy: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_required_check_that_exists_only_as_a_status_is_found(self):
        self.set(checks_seq=[[("legacy-ci", "pass", "https://x/s", "status")]])
        rc, out = self.go(required=("legacy-ci",))
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Still pending", out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_no_statuses_and_a_pending_combined_state_is_green_when_the_check_runs_are_green(self):
        sha = self.head()
        c, out = self.gh_host().gh(["api", f"repos/{{owner}}/{{repo}}/commits/{sha}/status", "-X", "GET"])
        self.assertEqual(c, 0, out)
        self.assertEqual((json.loads(out)["state"], json.loads(out)["statuses"]), ("pending", []))  # GitHub's own answer for a commit with no statuses
        self.assertEqual(self.gh_host().checks(7, warn=False), {"checks": [("pass", "")]})  # the combined state adds no pending entry
        self.set(runs_seq=[[("checks", "completed", "success")]])
        self.assertEqual(self.gh_host().head_read(7), ("green", ""))
        rc, out = self.go()
        self.assertEqual(rc, 0, out)

    def test_the_checks_are_read_at_the_head_the_pull_request_shows(self):
        head = self.head()
        self.gh_host().head_read(7)
        calls = self.calls()
        self.assertIn(f"GET commits/{head}/check-runs", calls)
        self.assertIn(f"GET commits/{head}/status", calls)

    # ---- a list read takes every page

    def test_two_pages_of_check_runs_with_the_red_one_on_page_two_is_red(self):
        self.set(page_cap=2, checks_seq=[[("lint", "pass", ""), ("checks", "pass", ""), ("e2e", "fail", "https://x/e2e")]])
        self.assertEqual(sorted(self.gh_host().checks(7, warn=False)), ["checks", "e2e", "lint"])
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "red", detail)
        self.assertIn("e2e", detail)
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: e2e: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_two_pages_of_commit_statuses_with_the_red_one_on_page_two_is_red(self):
        self.set(page_cap=2, checks_seq=[[("checks", "pass", ""), ("a", "pass", "u", "status"), ("b", "pass", "u", "status"), ("c", "fail", "u", "status")]])
        self.assertEqual(sorted(self.gh_host().checks(7, warn=False)), ["a", "b", "c", "checks"])
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "red", detail)
        self.assertIn("c", detail)
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_two_pages_of_open_pull_requests_with_the_head_on_page_two_is_found(self):
        lane = "c" * 40
        self.set(page_cap=2, open_prs=[["one", "a" * 40, "main"], ["two", "b" * 40, "main"], ["lane", lane, "main"]])
        got = {d["head"]["ref"]: (d["head"]["sha"], d["base"]["ref"]) for d in self.gh_host().open_pulls()}
        self.assertEqual(got, {"one": ("a" * 40, "main"), "two": ("b" * 40, "main"), "lane": (lane, "main")})

    def test_open_pulls_reads_every_page_of_more_than_a_hundred_open_pull_requests(self):
        self.set(open_prs=[[f"b{i}", f"{i:040x}", "main"] for i in range(250)])
        self.assertEqual(len(self.gh_host().open_pulls()), 250)

    # ---- the proxy refuses the numeric page gh follows from a Link header, so a list read asks for each page by number

    @staticmethod
    def open_pr_rows(n):
        return [[f"b{i}", f"{i:040x}", "main"] for i in range(n)]

    def list_reads(self):
        return len([c for c in self.calls().splitlines() if c.startswith(LIST_CALL)])

    def test_open_pull_requests_past_one_hundred_all_come_back_when_the_proxy_refuses_a_paginated_read(self):
        # Scope first: the paginated read of two pages is the one the proxy refuses, so the pass below is the reader's own paging.
        for n in (101, 194):
            with self.subTest(open_prs=n):
                self.set(proxy_refuses_paged=True, open_prs=self.open_pr_rows(n))
                host = self.gh_host()
                code, out = host.api("pulls", "--paginate", "--slurp", fields={"state": "open", "per_page": 100})
                self.assertNotEqual(code, 0, "the proxy must refuse the paginated read of two pages: " + out)
                self.assertIn("repositories/", out)
                try:
                    got = host.pages("pulls", fields={"state": "open"})
                except merge.Stop as e:
                    self.fail(f"paged read of {n} open pull requests stopped: {e}")
                self.assertEqual(len(got), n, "a paged read of open pull requests dropped items")
                self.assertEqual(sorted(d["number"] for d in got), list(range(101, 101 + n)))

    def test_open_pull_requests_of_zero_and_one_hundred_come_back_whole_and_the_read_stops(self):
        # The control: one page is one read, and a list of exactly 100 has no next link, so it ends there.
        for n in (0, 100):
            with self.subTest(open_prs=n):
                self.set(proxy_refuses_paged=True, open_prs=self.open_pr_rows(n))
                host = self.gh_host()
                before = self.list_reads()
                try:
                    got = host.pages("pulls", fields={"state": "open"})
                except merge.Stop as e:
                    self.fail(f"paged read of {n} open pull requests stopped: {e}")
                self.assertEqual(sorted(d["number"] for d in got), list(range(101, 101 + n)))
                self.assertEqual(self.list_reads() - before, 1, "one page of 100 has no next link: one call")

    def test_check_runs_past_one_hundred_all_come_back_when_the_proxy_refuses_a_paginated_read(self):
        names = [f"run{i:03d}" for i in range(194)]
        self.set(proxy_refuses_paged=True, checks_seq=[[(name, "pass", "") for name in names]])
        host = self.gh_host()
        code, out = host.api(f"commits/{self.head()}/check-runs", "--paginate", "--slurp", fields={"per_page": 100})
        self.assertNotEqual(code, 0, "the proxy must refuse the paginated read of two pages: " + out)
        self.assertIn("repositories/", out)
        try:
            got = host.checks(7, warn=False)
        except merge.Stop as e:
            self.fail(f"paged read of 194 check runs stopped: {e}")
        self.assertEqual(sorted(got), sorted(names))

    def test_review_comments_past_one_hundred_are_all_read_when_the_proxy_refuses_a_paginated_read(self):
        since = "2000-01-01T00:00:00Z"
        comments = [{"id": i, "body": REVIEW_MARKER + "\n", "issue_url": f"https://api.github.com/repos/o/r/issues/{i}", "created_at": "2026-01-01T00:00:00Z"}
                    for i in range(1, 151)]
        self.set(proxy_refuses_paged=True, issue_comments=comments)
        host = self.gh_host()
        code, out = host.api("issues/comments", "--paginate", "--slurp", fields={"per_page": 100, "sort": "created", "direction": "asc", "since": since})
        self.assertNotEqual(code, 0, "the proxy must refuse the paginated read of two pages: " + out)
        self.assertIn("repositories/", out)
        try:
            found = host.review_comments(since)
        except merge.Stop as e:
            self.fail(f"review record read of 150 issue comments stopped: {e}")
        self.assertEqual(sorted(found), list(range(1, 151)), "a review record on some pull request was not read")

    # A later page that fails (a 403 the proxy gives, or a 502 gh retries) must stop the read. A reader that keeps the items of the pages before it
    # would return a short list, which reads as fewer open pull requests or check runs than there are.
    LATER_PAGE_FAILURES = ((403, "Resource not accessible by integration"), (502, "Bad Gateway"))

    def test_a_later_page_that_fails_stops_the_open_pr_read_and_returns_nothing(self):
        for code, text in self.LATER_PAGE_FAILURES:
            with self.subTest(code=code):
                self.set(open_prs=self.open_pr_rows(194), fail_page={"page": 2, "text": rest_err(code, text)})
                got, stopped = None, False
                try:
                    got = self.gh_host().pages("pulls", fields={"state": "open"})
                except merge.Stop:
                    stopped = True
                self.assertTrue(stopped, f"page 2 answered {code}, and the read returned {len(got or [])} open pull requests instead of stopping")

    def test_a_later_page_that_fails_stops_the_check_run_read_and_returns_nothing(self):
        names = [f"run{i:03d}" for i in range(194)]
        for code, text in self.LATER_PAGE_FAILURES:
            with self.subTest(code=code):
                self.set(checks_seq=[[(name, "pass", "") for name in names]], fail_page={"page": 2, "text": rest_err(code, text)})
                got, stopped = None, False
                try:
                    got = self.gh_host().checks(7, warn=False)
                except merge.Stop:
                    stopped = True
                self.assertTrue(stopped, f"page 2 answered {code}, and the read returned {len(got or {})} check runs instead of stopping")

    # ---- every conclusion and state lands in one bucket

    RUN_BUCKETS = [("completed", "success", "pass"), ("completed", "neutral", "skipping"), ("completed", "skipped", "skipping"),
                   ("completed", "cancelled", "cancel"), ("completed", "failure", "fail"), ("completed", "timed_out", "fail"),
                   ("completed", "action_required", "fail"), ("completed", "startup_failure", "fail"), ("completed", "stale", "fail"),
                   ("completed", "a_conclusion_github_adds_later", "fail"), ("completed", None, "fail"),
                   ("queued", None, "pending"), ("in_progress", None, "pending"), ("waiting", None, "pending"), ("queued", "failure", "pending")]
    STATUS_BUCKETS = [("success", "pass"), ("pending", "pending"), ("failure", "fail"), ("error", "fail"), ("a_state_github_adds_later", "fail")]

    def test_each_check_run_conclusion_and_status_state_maps_to_its_bucket(self):
        runs = [{"id": i, "name": f"run {s}/{c}", "status": s, "conclusion": c, "details_url": f"https://x/run/{i}", "started_at": None, "completed_at": None}
                for i, (s, c, _) in enumerate(self.RUN_BUCKETS)]
        runs.append({"id": 90, "name": "run with no link", "status": "completed", "conclusion": "success", "details_url": None, "started_at": None, "completed_at": None})
        statuses = [{"id": 50 + i, "context": f"status {st}", "state": st, "target_url": f"https://x/status/{i}", "description": ""} for i, (st, _) in enumerate(self.STATUS_BUCKETS)]
        statuses.append({"id": 99, "context": "status with no link", "state": "success", "target_url": None, "description": ""})
        self.set(raw_checks=[{"check_runs": runs, "statuses": statuses}])
        got = self.gh_host().checks(7, warn=False)
        want = {r["name"]: [(b, r["details_url"])] for r, (_, _, b) in zip(runs, self.RUN_BUCKETS)}
        want.update({s["context"]: [(b, s["target_url"])] for s, (_, b) in zip(statuses, self.STATUS_BUCKETS)})
        want.update({"run with no link": [("pass", "")], "status with no link": [("pass", "")]})
        for name, rows in want.items():
            with self.subTest(check=name):
                self.assertEqual(got.get(name), rows)
        self.assertEqual(sorted(got), sorted(want))

    PR_FIELDS = [({"state": "open"}, {"state": "OPEN"}),
                 ({"state": "closed", "merged": False}, {"state": "CLOSED"}),
                 ({"state": "closed", "merged": True}, {"state": "MERGED"}),
                 ({"mergeable": True, "mergeable_state": "clean"}, {"mergeable": "MERGEABLE", "merge_state": "CLEAN"}),
                 ({"mergeable": False, "mergeable_state": "dirty"}, {"mergeable": "CONFLICTING", "merge_state": "DIRTY"}),
                 ({"mergeable": None, "mergeable_state": "unknown"}, {"mergeable": "UNKNOWN", "merge_state": "UNKNOWN"}),
                 ({"mergeable": None, "mergeable_state": None}, {"mergeable": "UNKNOWN", "merge_state": "UNKNOWN"}),
                 ({"mergeable_state": "blocked"}, {"merge_state": "BLOCKED"}), ({"mergeable_state": "behind"}, {"merge_state": "BEHIND"}),
                 ({"mergeable_state": "unstable"}, {"merge_state": "UNSTABLE"}), ({"mergeable_state": "has_hooks"}, {"merge_state": "HAS_HOOKS"}),
                 ({"mergeable_state": "draft"}, {"merge_state": "DRAFT"}),
                 ({"draft": True}, {"draft": True}), ({"draft": False}, {"draft": False}),
                 ({"body": None}, {"body": ""}), ({"body": "Drops-lines: a -- b"}, {"body": "Drops-lines: a -- b"}),
                 ({"merged_at": None}, {"merged_at": None}), ({"merged_at": tm.LANDED_AT}, {"merged_at": tm.LANDED_AT})]

    def test_pull_request_fields_map_to_the_values_the_tool_reads(self):
        head = self.head()
        for raw, want in self.PR_FIELDS:
            with self.subTest(raw=raw):
                self.set(pr_raw=raw)
                info = self.gh_host().pr(7)
                for key, value in want.items():
                    self.assertIn(key, info)
                    self.assertEqual(info[key], value, info)
                self.assertEqual((info["head"], info["branch"], info["base"]), (head, "feat", "main"))

    # ---- the merge: the head guard, and what counts as merged

    def test_a_head_that_moves_between_the_last_read_and_the_merge_is_refused_and_nothing_merges(self):
        self.set(rival_at_merge=True)  # a push lands after the wait's last read and before the merge call
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1, out)  # GitHub answered 409: a refusal is not retried
        sent = re.search(r"sha=([0-9a-f]{40})", self.calls()).group(1)
        self.assertNotEqual(sent, self.head(), "the rival's push must have moved the head after the sha was fixed")
        self.assertIn("Head branch was modified", out)
        self.assertIn("the merge was refused", out)
        self.assertIn("Nothing reverted", out)  # the head is not the claim any more: the revert path runs and leaves the rival's work
        self.assertIsNone(self.gh_state("oid"), "the merge landed on a head nobody read")
        self.assertFalse(self.lock_ref())

    def test_a_merge_sends_the_method_and_the_head_it_was_given(self):
        head = self.head()
        self.set(merge_fail=NOT_MERGEABLE)
        for method in ("merge", "squash", "rebase"):
            with self.subTest(method=method):
                commit, msg = self.gh_host().merge(7, method, head)
                self.assertIsNone(commit)
                self.assertIn("Pull Request is not mergeable", msg)
                self.assertIn(f"{MERGE_CALL} merge_method={method} sha={head}", self.calls())

    def test_a_merge_that_lands_returns_the_merge_commit_of_the_pull_request(self):
        head = self.head()
        commit, msg = self.gh_host().merge(7, "merge", head)
        self.assertEqual((commit, msg), (self.gh_state("oid"), ""))
        self.assertEqual(commit, sh(self.co, "git", "ls-remote", "origin", "refs/heads/main").split("\t")[0])
        self.assertIn(STATE_READ, self.calls())

    def test_a_merge_reply_with_no_merge_behind_it_is_not_a_merge(self):
        # An OPEN pull request carries a merge_commit_sha on REST too (GitHub's test merge), and a lost or untrue reply can say merged. Only
        # merged: true at the head that was sent counts.
        untrue = json.dumps({"sha": "f" * 40, "merged": True, "message": "Pull Request successfully merged"})
        for reply in ("", untrue):
            with self.subTest(reply=reply[:24]):
                self.set(merge_replies=[[reply, False, 0]])  # exit 0, nothing landed
                with self.assertRaises(merge.NetStop):
                    self.gh_host().merge(7, "merge", self.head())
                self.assertIn(STATE_READ, self.calls())

    # ---- the merge state: the old `gh pr merge` (no --admin) refused a BLOCKED or BEHIND pull request itself; the REST PUT does not,
    # and a token that may bypass branch protection merges it. Host.merge reads the pull request right before the PUT.

    def clear_calls(self):
        pathlib.Path(self.state, "calls.log").unlink(missing_ok=True)

    def test_a_merge_of_a_blocked_or_behind_pull_request_sends_no_put_and_is_a_refusal(self):
        head = self.head()
        for state in ("blocked", "behind"):
            with self.subTest(state=state):
                self.clear_calls()
                self.set(pr_raw={"mergeable_state": state})
                commit, msg = self.gh_host().merge(7, "merge", head)
                self.assertIsNone(commit)  # a proven refusal: confirm reverts the claim on it
                self.assertRegex(msg, "(?i)" + state)  # the message names the state
                self.assertIn("GET pulls/7", self.calls())  # it was read, not assumed
                self.assertNotIn(MERGE_CALL, self.calls())
        self.assertIsNone(self.gh_state("oid"))

    def test_a_base_that_moves_after_the_take_sends_no_put_and_is_a_refusal(self):
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/integ")
        head = self.head()
        host = self.gh_host()
        host.pr(7)  # the take reads the base: main
        self.set(base="integ")  # the pull request is retargeted after the take, before the merge call
        commit, msg = host.merge(7, "merge", head)
        self.assertIsNone(commit, msg)  # a proven refusal: confirm reverts the claim on it, and no merge lands on the new base
        self.assertRegex(msg, "(?i)base changed")
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertIsNone(self.gh_state("oid"))

    def test_a_base_that_holds_from_the_take_to_the_merge_call_is_merged(self):
        head = self.head()
        host = self.gh_host()
        host.pr(7)  # the take reads the base: main, and nothing moves it
        commit, msg = host.merge(7, "merge", head)
        self.assertIsNotNone(commit, msg)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_base_the_take_read_refuses_a_later_read_of_another_base(self):
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/integ")
        head = self.head()
        host = self.gh_host()
        host.take_base = "main"  # confirm sets this to the base it read under the lock: main
        self.set(base="integ")  # the pull request is retargeted, and a later pr() read takes the new base
        host.pr(7)
        self.assertEqual(host.base, "integ", "the later pr() read did not move self.base, so the case proves nothing")
        commit, msg = host.merge(7, "merge", head)
        self.assertNotIn(MERGE_CALL, self.calls(), "a merge call went to integ, though the take read main")
        self.assertIsNone(commit, msg)  # a proven refusal: confirm reverts the claim on it
        self.assertRegex(msg, "(?i)base changed")

    def merged_in_state(self, state):
        head = self.head()
        self.set(pr_raw={"mergeable_state": state})
        commit, msg = self.gh_host().merge(7, "merge", head)
        self.assertEqual((commit, msg), (self.gh_state("oid"), ""))
        lines = self.calls().splitlines()
        puts = [i for i, line in enumerate(lines) if line.startswith(MERGE_CALL)]
        self.assertEqual(len(puts), 1, lines)
        self.assertIn("GET pulls/7", lines[:puts[0]])  # the pull request is read before the call, not taken from an earlier read

    def test_a_merge_of_a_clean_pull_request_reads_it_and_then_sends_the_put(self):
        self.merged_in_state("clean")

    def test_a_merge_of_an_unstable_pull_request_reads_it_and_then_sends_the_put(self):
        self.merged_in_state("unstable")  # a failing check that is not required: the old gh merged it too

    def refused_under_the_lock(self, state):
        self.set(merge_state_when_locked=state)  # the preview read says clean; every read after the lock is taken says `state`
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("the merge was refused", out)
        self.assertRegex(out, "(?i)" + state)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())
        self.assertIsNone(self.gh_state("oid"))
        self.assertNotIn("merge #", sh(self.co, "git", "log", "origin/main", "--format=%s"))

    def test_a_pull_request_that_turns_blocked_after_the_preview_is_refused_and_the_claim_reverted(self):
        self.refused_under_the_lock("blocked")

    def test_a_pull_request_that_turns_behind_after_the_preview_is_refused_and_the_claim_reverted(self):
        self.refused_under_the_lock("behind")

    def test_a_pull_request_that_turns_unstable_after_the_preview_is_still_merged(self):
        self.set(merge_state_when_locked="unstable")
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    # ---- mergeable is null while GitHub works it out

    def test_a_pull_request_whose_mergeable_is_null_is_read_again_until_it_answers(self):
        self.set(mergeable_seq=[None, None, True])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertGreaterEqual(self.calls().count("GET pulls/7\n"), 3, self.calls())
        self.assertIn(MERGE_CALL, self.calls())

    # ---- the selector: a number, a URL, a branch name, or the current branch

    def two_open_prs(self):
        self.set(pr_number=41, open_prs=[["other", "d" * 40, "main", 40], ["feat", self.head(), "main", 41]])

    def test_a_pr_number_or_url_is_the_route_number_and_reads_no_list(self):
        for selector in (7, "7", "https://github.com/o/r/pull/7"):
            with self.subTest(selector=selector):
                info = self.gh_host().pr(selector)
                self.assertEqual((info["head"], info["branch"], info["base"]), (self.head(), "feat", "main"))
        self.assertIn("GET pulls/7", self.calls())
        self.assertNotIn(LIST_CALL, self.calls())

    def test_a_pull_request_url_routes_every_call_to_the_repo_in_the_url(self):
        # A host with no repo and no -R reads the repo of the working directory. A URL names its own repo, so every call it makes goes there.
        url = "https://github.com/acme/widgets/pull/7"
        for name, read, least in (("pr", lambda h: h.pr(url), 1), ("head_read", lambda h: h.head_read(url), 3)):
            with self.subTest(read=name):
                pathlib.Path(self.state, "repos.log").unlink(missing_ok=True)
                read(merge.Host(["checks"], "main", minute=60, now=lambda: self.now, pause=lambda s: None))
                used = pathlib.Path(self.state, "repos.log").read_text().split()
                self.assertGreaterEqual(len(used), least, used)
                self.assertEqual(set(used), {"acme/widgets"})

    def test_a_branch_name_resolves_through_the_open_pull_request_list(self):
        self.two_open_prs()
        info = self.gh_host().pr("feat")
        self.assertEqual((info["head"], info["branch"]), (self.head(), "feat"))
        calls = self.calls()
        self.assertIn(LIST_CALL, calls)
        self.assertIn("GET pulls/41", calls)
        self.assertNotIn("GET pulls/7", calls)

    def test_an_empty_selector_is_the_pull_request_of_the_current_branch(self):
        self.two_open_prs()
        cur = os.path.join(self.t, "cur")
        sh(self.t, "git", "clone", "-q", self.bare, cur)
        sh(cur, "git", "checkout", "-q", "feat")
        host = merge.Host(["checks"], "main", minute=60, now=lambda: self.now, pause=lambda s: None, cwd=cur)
        for selector in ("", None):
            with self.subTest(selector=selector):
                info = host.pr(selector)
                self.assertEqual((info["branch"], info["head"]), ("feat", self.head()))
        self.assertIn("GET pulls/41", self.calls())

    def test_the_guards_read_by_branch_name_judges_the_head_of_that_branchs_pull_request(self):
        self.two_open_prs()
        self.set(runs_seq=[[("checks", "completed", "success")]])
        self.assertEqual(self.gh_host().head_read("feat"), ("green", ""))
        self.assertIn(f"GET commits/{self.head()}/check-runs", self.calls())

    def test_a_branch_with_no_open_pull_request_is_a_stop_and_the_guard_reads_it_as_unknown(self):
        self.set(open_prs=[["other", "d" * 40, "main", 40]])
        with self.assertRaises(merge.Stop):
            self.gh_host().pr("feat")
        verdict, detail = self.gh_host().head_read("feat")
        self.assertEqual(verdict, "unknown", detail)

    def test_a_branch_with_two_open_pull_requests_is_a_stop_and_the_guard_reads_it_as_unknown(self):
        self.set(open_prs=[["feat", "a" * 40, "main", 40], ["feat", "b" * 40, "release", 41]])
        with self.assertRaises(merge.Stop):
            self.gh_host().pr("feat")
        verdict, detail = self.gh_host().head_read("feat")
        self.assertEqual(verdict, "unknown", detail)

    # ---- no GraphQL, and the repo of every call

    def test_a_graphql_call_is_refused_with_the_cloud_session_403(self):
        host = self.gh_host()
        for args in (["pr", "view", "7"], ["pr", "list"], ["pr", "checks", "7"], ["pr", "merge", "7"], ["repo", "view"], ["api", "graphql"]):
            with self.subTest(args=args):
                c, out = host.gh(args)
                self.assertEqual(c, 1)
                self.assertIn("GitHub GraphQL is not available from Claude Code sessions; use the REST API", out)
        os.remove(os.path.join(self.state, "graphql.log"))  # these calls were the point of this test; any other GraphQL call fails its test

    def test_every_call_names_the_repo_by_the_hosts_repo_or_the_working_directorys(self):
        head = self.head()
        self.set(merge_fail=NOT_MERGEABLE)
        for repo, want in (("o/r", "o/r"), (None, "{owner}/{repo}")):
            with self.subTest(repo=repo):
                pathlib.Path(self.state, "repos.log").unlink(missing_ok=True)
                host = merge.Host(["checks"], "main", minute=60, now=lambda: self.now, pause=lambda s: None, repo=repo)
                host.pr(7)
                host.open_pulls()
                host.checks(7, warn=False)
                host.head_read(7)
                host.merge(7, "merge", head)
                used = pathlib.Path(self.state, "repos.log").read_text().split()
                self.assertGreaterEqual(len(used), 8, used)
                self.assertEqual(set(used), {want})

    # ---- retries hold on every REST route

    def read_calls(self):
        return {"pr": lambda h: h.pr(7), "list": lambda h: h.open_pulls(),
                "check-runs": lambda h: h.checks(7, warn=False), "status": lambda h: h.checks(7, warn=False)}

    def test_a_502_on_any_rest_read_is_retried_and_the_read_goes_through(self):
        for kind, call in self.read_calls().items():
            with self.subTest(route=kind):
                self.set(route_fail={kind: {"n": 1, "msg": rest_err(502, "Server Error")}}, route_failed={})
                call(self.gh_host())
                self.assertEqual(self.gh_state("route_failed"), {kind: 1})

    def test_four_502s_on_any_rest_read_are_a_network_stop(self):
        for kind, call in self.read_calls().items():
            with self.subTest(route=kind):
                self.set(route_fail={kind: {"n": 9, "msg": rest_err(502, "Server Error")}}, route_failed={})
                with self.assertRaises(merge.NetStop):
                    call(self.gh_host())
                self.assertEqual(self.gh_state("route_failed"), {kind: 4})  # one try and three retries

    def test_a_rate_limit_403_on_the_pull_request_read_waits_the_ladder_and_goes_through(self):
        self.set(route_fail={"pr": {"n": 1, "msg": RATE_API_403}})
        self.gh_host().pr(7)
        self.assertEqual(self.paused, RATE_LADDER[:1])

    def test_a_permission_403_on_the_pull_request_read_is_a_stop_and_is_not_retried(self):
        self.set(route_fail={"pr": {"n": 1, "msg": PLAIN_403_API}})
        with self.assertRaises(merge.Stop) as raised:
            self.gh_host().pr(7)
        self.assertNotIsInstance(raised.exception, merge.NetStop)
        self.assertEqual((self.paused, self.gh_state("route_failed")), ([], {"pr": 1}))


class GhStderrHint(tm.Env):
    """Host reads against the REST shim (FAKE_GH_PR) with STDERR_HINT on stderr for the route a case names (the shim's stderr_hint knob).
    A read gives gh's stdout alone. A failed call keeps its stderr text (the shim's errors_on_stderr knob).
    Not a GhHalf subclass: the GhHalf tests must not run twice."""
    set, gh_host = tm.GhHalf.set, tm.GhHalf.gh_host

    def setUp(self):  # the fake-gh setup of GhHalf.setUp, without its tests
        tm.Env.setUp(self)
        gh_case_setup(self)

    def parsed(self, call, what):
        """The value of `call`. A reply that does not parse, or a read the Host refuses as unreadable, fails this case by name: the stderr text reached it."""
        try:
            return call()
        except (ValueError, merge.Stop) as e:
            self.fail(f"{what} did not read: gh's stderr text reached the reply ({' '.join(str(e).split())[:200]})")

    def test_a_pull_request_read_with_a_stderr_hint_parses(self):
        self.set(stderr_hint={"pulls/7": STDERR_HINT})
        info = self.parsed(lambda: self.gh_host().read_pr(7), "read_pr(7)")
        self.assertEqual((info["branch"], info["state"]), ("feat", "OPEN"), "read_pr(7) did not give pull request 7's fields")

    def test_the_files_read_with_a_stderr_hint_parses(self):
        self.set(pull_files=[{"filename": "lane.py", "patch": "+x"}], stderr_hint={"pulls/7/files": STDERR_HINT})
        files = self.parsed(lambda: self.gh_host().pull_files(7), "pull_files(7)")
        self.assertEqual([f["filename"] for f in files], ["lane.py"], "pull_files(7) did not give the seeded file")

    def test_a_header_read_with_a_stderr_hint_splits_its_headers_and_gives_its_body(self):
        self.set(stderr_hint={"pulls/7": STDERR_HINT})
        h = self.gh_host()
        c, out = h.api("pulls/7")
        self.assertEqual(h.budget["remaining"], 4999, "the reply's header block was not split off, so its budget was not read")  # green on the old code: the split holds
        self.assertEqual(c, 0, out)
        self.assertEqual(self.parsed(lambda: json.loads(out), "the body of api(pulls/7)")["number"], 7, "the body of api(pulls/7) is not pull request 7")

    def test_a_default_branch_read_with_a_stderr_hint_gives_the_name(self):
        self.set(default_branch="trunk", stderr_hint={"(repo)": STDERR_HINT})
        name = self.parsed(lambda: merge.host_default_branch(self.co), "host_default_branch")
        self.assertEqual(name, "trunk", "host_default_branch did not give the repo's default branch")

    def test_a_failed_read_still_shows_its_stderr_text(self):  # control: green on the old code, and must stay green
        self.set(route_fail={"pr": {"n": 1, "msg": "gh: could not read this pull request (HTTP 404) from stderr"}}, errors_on_stderr=True)
        with self.assertRaises(merge.Stop) as raised:
            self.gh_host().read_pr(7)
        self.assertIn("could not read this pull request (HTTP 404) from stderr", str(raised.exception), "a failed read dropped its stderr text from the refusal")

    def test_a_read_with_empty_stderr_parses(self):  # control: green on the old code
        info = self.gh_host().read_pr(7)
        self.assertEqual(info["branch"], "feat", "read_pr(7) with no stderr text did not give pull request 7")


class WaitStepLines(unittest.TestCase):
    """Each long step prints its name before its first gh call can block: the check read and the merge call.
    A probe stands in for `gh`. It snapshots stdout at the first call, then raises. No shim, no git repo."""
    class Probe(Exception):
        pass

    def first_call_text(self, host, step):
        """-> the stdout printed before the first gh call that `step` makes."""
        out, seen = io.StringIO(), []

        def gh(args, cwd=None):
            seen.append(out.getvalue())
            raise self.Probe(args)

        host.gh = gh
        with contextlib.redirect_stdout(out), self.assertRaises(self.Probe):
            step(host)
        self.assertTrue(seen, "no gh call was made")
        return seen[0]

    def test_the_merge_step_is_named_before_the_merge_call(self):
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: 0.0, pause=lambda s: None)
        before = self.first_call_text(host, lambda h: h.merge(7, "merge", "sha"))
        self.assertRegex(before, r"(?m)^merge: merging #7", f"printed before the merge call: {before!r}")


if __name__ == "__main__":
    unittest.main()
