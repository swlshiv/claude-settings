#!/usr/bin/env python3
"""Transport cases of the merge tool (decision merge-split-by-family): network error and rate-limit lines, the retry by method, the
GitHub API budget, and the App token on reads, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_net.py
One class: python3 merge/test_merge_net.py NetErrorLines

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p` and the ready checks read no live CPU load or disk.
"""
import base64
import contextlib
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    NET_DEADLINE, NET_REFUSED, NET_TLS, NOT_FOUND, PLAIN_403, PLAIN_403_API, PLAIN_403_BRANCH, R429, RATE_403,
    RATE_API_403, RATE_API_SECONDARY_403, RATE_GQL_403, RATE_GQL_ALREADY, RATE_SECONDARY_403, REQUIRED_CHECK, RESET_CST,
    RESET_EPOCH, cpu_wait, disk_floor, gh_case_setup, gh_i, install_model_guard, merge, sh, sha_of,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class NetErrorLines(unittest.TestCase):
    """merge.is_net on the output of one failed gh or git call: a wrapped 5xx or 429 line, and a JSON body with gh's
    error line after it. The false-match cases must not match: a PR title, a check name, a refusal that quotes a 5xx."""
    def test_a_wrapped_5xx_or_429_line_is_a_network_error(self):
        for out in ("failed to get runs: HTTP 502: 502 Bad Gateway (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)",
                    "failed to get runs: HTTP 429: Too Many Requests (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)"):
            with self.subTest(out=out):
                self.assertTrue(merge.is_net(1, out))

    def test_a_json_body_with_gh_error_line_after_it_is_a_network_error(self):
        self.assertTrue(merge.is_net(1, '{"message":"Server Error"}gh: Server Error (HTTP 502)'))

    def test_the_jq_html_body_parse_error_line_is_a_network_error(self):
        # `gh api --jq` on a 5xx HTML gateway page prints only this parse error. A title that quotes it is refusal text.
        self.assertTrue(merge.is_net(1, "invalid character '<' looking for beginning of value"))
        self.assertFalse(merge.is_net(1, 'GraphQL: Pull Request is not mergeable: #7 "invalid character \'<\' looking for beginning of value"'))

    def test_a_json_check_list_is_never_a_network_error(self):
        # gh's JSON answer names checks: a check named "build: HTTP 500 guard" is a red check, not a network error
        for out in ('[{"name":"build: HTTP 500 guard","bucket":"fail","link":""}]',
                    '[{"name":"checks: HTTP 502","bucket":"fail","link":""}]',
                    '[{"name":"EOF lint","bucket":"fail","link":""}]'):
            with self.subTest(out=out):
                self.assertFalse(merge.is_net(1, out))

    def test_a_pr_title_or_refusal_that_quotes_a_5xx_is_not_a_network_error(self):
        for out in ('GraphQL: Pull Request is not mergeable: #7 "Fix (HTTP 502 retry)"',
                    "GraphQL: Pull Request is not mergeable: #502 Bad Gateway fix",
                    'GraphQL: Pull Request is not mergeable: #7 "Fix: HTTP 502: proxy"'):
            with self.subTest(out=out):
                self.assertFalse(merge.is_net(1, out))

    def test_a_refusal_that_quotes_a_wrapped_5xx_or_429_line_is_not_a_network_error(self):
        # An unanchored `HTTP 5xx (url)` alternative would match refusal text. A real refusal must revert, not retry into NetStop.
        for out in ("X Pull request #7 is not mergeable: Retry on HTTP 502 (https://github.com/o/r/issues/12)",
                    "X Pull request #7 is not mergeable: Retry on HTTP 429 (https://github.com/o/r/issues/12)"):
            with self.subTest(out=out):
                self.assertFalse(merge.is_net(1, out))

    def test_a_real_server_error_or_wrapped_run_line_is_a_network_error(self):
        # The anchor must keep the 5xx and 429 forms gh really prints, bare or after `: `.
        for out in ("Server Error (HTTP 502)",
                    "HTTP 502 (https://api.github.com/repos/o/r/branches/main/protection/required_status_checks)",
                    "failed to get runs: HTTP 502 (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)",
                    "HTTP 429: Too Many Requests",
                    "failed to get runs: HTTP 429: Too Many Requests (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)"):
            with self.subTest(out=out):
                self.assertTrue(merge.is_net(1, out))

    def test_a_wrapped_5xx_with_no_space_after_its_colon_is_not_a_network_error(self):
        # The anchor must keep the space in `: ` before the message, or `HTTP 502:x (url)` matches.
        self.assertFalse(merge.is_net(1, "failed to get runs: HTTP 502:x (https://x)"))

    def test_each_network_string_a_retried_path_once_drove_is_a_network_error(self):
        """The one matcher, is_net, for every retried path: the git fetch after the claim push, a lost merge reply, the
        required-checks read and the merge reply. These rows held full git flows before (M13). One e2e case per path stays."""
        for out in ("fatal: unable to access 'https://github.com/swlshiv/claude-settings/': Empty reply from server",
                    "fatal: unable to access 'https://github.com/swlshiv/claude-settings/': GnuTLS recv error (-9): Error decoding the received TLS packet.",
                    "fatal: unable to access 'https://github.com/swlshiv/claude-settings/': Failed sending data to the peer",
                    "kex_exchange_identification: Connection closed by remote host\nfatal: Could not read from remote repository.",
                    NET_DEADLINE,
                    NET_REFUSED,
                    "gh: HTTP 503",
                    "gh: HTTP 500",
                    "HTTP 502 (https://api.github.com/repos/o/r/branches/main/protection/required_status_checks)",
                    '{"message":"Server Error"}gh: Server Error (HTTP 502)',
                    "HTTP 429: Too Many Requests"):
            with self.subTest(out=out):
                self.assertTrue(merge.is_net(1, out))


class RateLimitLines(unittest.TestCase):
    """merge.is_net on a rate-limited gh call. A rate-limit 403 is a network fault. A permission 403 is a refusal.
    These scan gh's output, not source text, so the string-opener cases of building-scanner-respects-strings do not apply."""
    def test_a_rate_limit_403_is_a_network_error(self):
        for out in (RATE_403, RATE_SECONDARY_403, RATE_GQL_403, RATE_API_403, RATE_API_SECONDARY_403, "Retry-After: 17\n" + RATE_403):
            with self.subTest(out=out[:70]):
                self.assertTrue(merge.is_net(1, out))

    def test_a_graphql_rate_limit_already_exceeded_is_a_network_error(self):
        self.assertTrue(merge.is_net(1, RATE_GQL_ALREADY))
        self.assertTrue(merge.is_net(1, "Retry-After: 17\n" + RATE_GQL_ALREADY))

    def test_a_403_that_is_not_a_rate_limit_is_not_a_network_error(self):
        for out in (PLAIN_403, PLAIN_403_BRANCH, PLAIN_403_API):  # the same shapes as the rate-limit texts
            with self.subTest(out=out[:70]):
                self.assertFalse(merge.is_net(1, out))

    def test_a_refusal_or_check_that_quotes_a_rate_limit_is_not_a_network_error(self):
        for out in ('GraphQL: Pull Request is not mergeable: #7 "Handle API rate limit exceeded"',
                    'GraphQL: Pull Request is not mergeable: #7 "Back off on a secondary rate limit"',
                    'GraphQL: Pull Request is not mergeable: #7 "Fix: HTTP 403: API rate limit exceeded"',
                    'GraphQL: Pull Request is not mergeable: #7 "Fix: GraphQL: API rate limit already exceeded"',
                    '[{"name":"API rate limit exceeded guard","bucket":"fail","link":""}]'):
            with self.subTest(out=out[:70]):
                self.assertFalse(merge.is_net(1, out))


class MethodSafeRetry(unittest.TestCase):
    """retry_net on a 5xx or network error resends only a safe method: GET, or a call its caller marks idempotent by design.
    A PUT merge that got a 502 may have landed, so it is never resent (lane retry-net-method-safe: a PUT merge went 4 times). A rate limit
    is a refusal that ran nothing, so any method still waits and retries. The method is the LAST -X of the command.
    A write with a `landed()` check (decision standing-merge-grant) is checked first: landed means no resend, not landed means resend, unknown means stop."""
    ERR = "failed to get runs: HTTP 502: 502 Bad Gateway (https://api.github.com/repos/o/r/pulls/7/merge)"

    def setUp(self):
        self.pauses, self.calls = [], 0

    def retry(self, reply, **kw):
        self.calls = 0
        def call():
            self.calls += 1
            return reply
        return merge.retry_net(call, self.pauses.append, **kw)

    def test_a_get_is_still_retried_on_a_502(self):
        self.assertEqual(self.retry((1, self.ERR), method="GET"), (1, self.ERR, 3))
        self.assertEqual(self.calls, 4)

    def test_a_put_or_post_or_patch_or_delete_is_resent_0_times_on_a_502(self):
        for method in ("PUT", "POST", "PATCH", "DELETE", "put"):
            with self.subTest(method=method):
                self.assertEqual(self.retry((1, self.ERR), method=method), (1, self.ERR, 0))
                self.assertEqual(self.calls, 1)
        self.assertEqual(self.pauses, [])

    def test_a_put_that_never_says_it_is_idempotent_is_not_resent_on_a_network_error(self):
        self.assertEqual(self.retry((1, NET_TLS), method="PUT"), (1, NET_TLS, 0))

    def test_a_write_that_landed_is_not_resent_and_reads_as_done(self):
        self.assertEqual(self.retry((1, self.ERR), method="PUT", landed=lambda: True), (0, "", 0))
        self.assertEqual(self.calls, 1)

    def test_a_write_that_did_not_land_is_resent_up_to_three_times(self):
        self.assertEqual(self.retry((1, self.ERR), method="PUT", landed=lambda: False), (1, self.ERR, 3))
        self.assertEqual(self.calls, 4)

    def test_a_write_that_did_not_land_goes_through_on_the_next_try(self):
        self.calls = 0
        def call():
            self.calls += 1
            return (1, self.ERR) if self.calls == 1 else (0, "{}")
        self.assertEqual(merge.retry_net(call, self.pauses.append, method="POST", landed=lambda: False), (0, "{}", 1))
        self.assertEqual(self.pauses, [merge.NET_PAUSE])

    def test_a_write_whose_check_cannot_tell_is_not_resent(self):
        self.assertEqual(self.retry((1, self.ERR), method="PUT", landed=lambda: None), (1, self.ERR, 0))
        self.assertEqual(self.calls, 1)

    def test_a_rate_limit_never_asks_the_check(self):
        asked = []
        self.assertEqual(self.retry((1, R429), method="PUT", landed=lambda: asked.append(1)), (1, R429, 3))
        self.assertEqual(asked, [])

    def test_acquire_takes_the_lock_when_the_ref_post_landed_with_a_lost_reply(self):  # a resend would read "already exists" as another run's lock
        state = {"ref": None}
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            a = " ".join(args)
            if "git/ref/heads/merge-lock/" in a:
                return (0, state["ref"]) if state["ref"] else (1, "gh: Not Found (HTTP 404)")
            if "git/ref/heads/main" in a:
                return 0, "head1"
            if "git/commits/head1" in a:
                return 0, "tree1"
            if "-X POST" in a and "git/commits" in a:
                return 0, "c1"
            if "-X POST" in a and "git/refs" in a:
                state["ref"] = "c1"  # the ref is made, its reply is lost
                return 1, self.ERR
            return 1, "unhandled " + a
        lock = merge.GhLock(now=lambda: 1000.0, pause=self.pauses.append)
        with unittest.mock.patch.object(merge, "sh", sh):
            self.assertEqual(lock.acquire("main", 600), "c1")

    def merge_lost_reply(self, pr_reads, head="a" * 40, put_replies=None, during_wait=None, after_puts=1):
        """Host.merge with every PUT answering a 502 and the PR reads `pr_reads` (one JSON dict per read, the last repeats). -> (puts, result or the stop raised).
        `put_replies`: the (rc, out) of each PUT in place of the 502, the last repeats; after one with rc 0 the PR reads merged.
        `during_wait`: the PR fields that change while the tool pauses; a str is the raw reply of every PR read after a pause.
        `after_puts`: the change waits for that many merge calls."""
        puts, reads, changed, raw = [], [], {}, []
        def pr_json(d):
            base = {"number": 7, "head": {"sha": head, "ref": "feat"}, "base": {"ref": "main"}, "state": "open", "merged": False, "mergeable": True,
                    "mergeable_state": "clean", "merge_commit_sha": None}
            return json.dumps({**base, **d, **changed})
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            a = " ".join(args)
            if "-X PUT" in a:
                puts.append(a)
                c, out = put_replies[min(len(puts), len(put_replies)) - 1] if put_replies else (1, self.ERR)
                if not c:
                    changed.update(merged=True, state="closed", merge_commit_sha="m1")
                return c, out
            reads.append(a)
            if raw and "pulls/7" in a:
                return 0, raw[0]
            r = pr_reads[min(len(reads), len(pr_reads)) - 1]
            return (0, r) if isinstance(r, str) else (0, pr_json(r))  # a str is the raw reply
        def pause(seconds):
            self.pauses.append(seconds)
            if len(puts) < after_puts:
                return
            if isinstance(during_wait, str):
                raw[:] = [during_wait]
            else:
                changed.update(during_wait or {})
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: 1000.0, pause=pause)
        with unittest.mock.patch.object(merge, "sh", sh):
            try:
                got = host.merge(7, "squash", head)
            except (merge.NetStop, merge.Stop, ValueError) as e:  # ValueError: a PR read that is not JSON
                got = e
        return len(puts), got

    def test_a_merge_lost_to_a_502_that_reads_merged_at_this_head_is_sent_once_and_carries_on(self):
        merged = {"merged": True, "state": "closed", "merge_commit_sha": "m1"}
        for label, reads, during_wait in (("at the first read", [{}, merged], None), ("in the wait", [{}], merged),
                                          ("in the wait, reading behind", [{}], {**merged, "mergeable_state": "behind"})):
            with self.subTest(merged=label):
                puts, got = self.merge_lost_reply(reads, during_wait=during_wait)
                self.assertEqual(puts, 1, f"merged {label}, and the merge call was sent again")
                self.assertEqual(got, ("m1", ""), f"merged {label}, and not reported as merged")

    def test_a_merge_lost_to_a_502_that_reads_merged_at_another_head_is_sent_once_and_stops(self):  # not this run's merge: a resend is the incident
        puts, got = self.merge_lost_reply([{}, {"merged": True, "state": "closed", "merge_commit_sha": "m1", "head": {"sha": "b" * 40, "ref": "feat"}}])
        self.assertEqual(puts, 1)
        self.assertIsInstance(got, merge.Stop)
        self.assertNotIsInstance(got, merge.NetStop)

    def test_a_merge_lost_to_a_502_that_reads_closed_unmerged_is_sent_once_and_stops(self):
        puts, got = self.merge_lost_reply([{}, {"state": "closed"}])
        self.assertEqual(puts, 1)
        self.assertIsInstance(got, merge.NetStop, "the closed pull request's stop returns as a refusal, which reverts the claim")
        self.assertIn("closed", str(got), "the stop does not say the pull request is closed")
        self.assertNotIn("Run again", str(got), "the stop tells the reader of a closed pull request to run again")

    def test_a_merge_lost_to_a_502_that_reads_open_is_resent_up_to_three_times(self):
        puts, got = self.merge_lost_reply([{}])
        self.assertEqual(puts, 4)
        self.assertIsInstance(got, merge.NetStop)

    def test_a_merge_lost_to_a_502_whose_pr_read_is_not_json_is_sent_once(self):
        puts, got = self.merge_lost_reply([{}, "not json"])
        self.assertEqual(puts, 1)
        self.assertIsInstance(got, merge.NetStop)

    def test_a_merge_lost_to_a_502_whose_state_is_neither_open_nor_merged_is_sent_once(self):
        puts, got = self.merge_lost_reply([{}, {"state": "weird"}])
        self.assertEqual(puts, 1)
        self.assertIsInstance(got, merge.NetStop)

    def test_a_lost_or_rate_limited_merge_is_resent_once_when_base_and_head_hold(self):
        for label, reply in (("rate limit", R429), ("502", self.ERR)):
            with self.subTest(reply=label):
                self.pauses = []
                puts, got = self.merge_lost_reply([{}], put_replies=[(1, reply), (0, "{}")])
                self.assertEqual((puts, got), (2, ("m1", "")))
                if reply == R429:
                    self.assertEqual(self.pauses, [60], "the merge call's rate limit wait is not the 60 s wait")

    def test_a_pr_that_changes_in_the_wait_stops_the_merge_before_the_resend(self):
        changes = (("base changed", {"base": {"ref": "integ"}}), ("head moved", {"head": {"sha": "b" * 40, "ref": "feat"}}),
                   ("reads BEHIND", {"mergeable_state": "behind"}), ("is closed", {"state": "closed"}))
        for wait, reply in (("rate", R429), ("502", self.ERR)):
            for words, moved in changes:
                with self.subTest(wait=wait, moved=words):
                    self.pauses = []
                    puts, got = self.merge_lost_reply([{}], put_replies=[(1, reply), (0, "{}")], during_wait=moved)
                    self.assertTrue(self.pauses, "scope: the merge call never waited")
                    self.assertEqual(puts, 1, f"'{words}' during the {wait} wait, and the merge call was sent again")
                    self.assertFalse(isinstance(got, tuple) and got[0], f"'{words}', and the merge reads as landed: {got}")
                    self.assertNotIn("network error", str(got), f"'{words}' is reported as a network error")
                    self.assertIn(words, str(got), "the stop does not name what happened")
                    self.assertNotIn("no merge call was sent", str(got).lower(), "one merge call was sent, and the stop says none was")
                    if wait != "rate":
                        continue
                    self.assertEqual(self.pauses, [60], "the merge call's rate limit wait is not the 60 s wait")
                    if words == "is closed":
                        self.assertIsInstance(got, merge.NetStop, "the closed pull request's stop returns as a refusal, which reverts the claim")
                        self.assertNotIn("Run again", str(got), "the stop tells the reader of a closed pull request to run again")
                    elif words in ("base changed", "head moved"):
                        self.assertIsInstance(got, tuple, f"'{words}' on an open pull request is no plain refusal")

    def test_a_change_seen_after_two_merge_calls_does_not_miscount_them(self):
        for wait, reply in (("rate", R429), ("502", self.ERR)):
            for words, moved in (("base changed", {"base": {"ref": "integ"}}), ("head moved", {"head": {"sha": "b" * 40, "ref": "feat"}}),
                                 ("reads BEHIND", {"mergeable_state": "behind"}), ("is closed", {"state": "closed"})):
                with self.subTest(wait=wait, moved=words):
                    puts, got = self.merge_lost_reply([{}], put_replies=[(1, reply)], during_wait=moved, after_puts=2)
                    self.assertEqual(puts, 2, "scope: the change was not seen after two merge calls")
                    self.assertIn(words, str(got), "the stop does not name what happened")
                    for untrue in ("no merge call was sent", "one merge call was sent"):
                        self.assertNotIn(untrue, str(got).lower(), "two merge calls were sent, and the stop says otherwise")

    def test_a_failed_read_before_the_resend_says_the_merge_may_have_landed(self):
        puts, got = self.merge_lost_reply([{}], during_wait="not json")
        self.assertEqual(puts, 1, "the read before the resend failed, and the merge call was sent again")
        self.assertIn("may have landed", str(got), "the read before the resend failed, and the stop does not say the merge may have landed")

    def take_with_ref_reads(self, ref_reads):
        """GhLock.acquire where the ref POST answers a 502 and the ref reads `ref_reads` (each a (code, text), the last repeats). -> (ref POSTs, result or the stop raised)."""
        posts, reads = [], []
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            a = " ".join(args)
            if "git/ref/heads/merge-lock/" in a:
                reads.append(a)
                return ref_reads[min(len(reads), len(ref_reads)) - 1] if len(reads) > 1 else (1, "gh: Not Found (HTTP 404)")  # the first read is acquire's own: no lock
            if "git/ref/heads/main" in a:
                return 0, "head1"
            if "git/commits/head1" in a:
                return 0, "tree1"
            if "-X POST" in a and "git/commits" in a:
                return 0, "c1"
            if "-X POST" in a and "git/refs" in a:
                posts.append(a)
                return (1, "gh: Reference already exists (HTTP 422)") if len(posts) > 1 else (1, self.ERR)
            return 1, "unhandled " + a
        lock = merge.GhLock(now=lambda: 1000.0, pause=self.pauses.append)
        with unittest.mock.patch.object(merge, "sh", sh):
            try:
                got = lock.acquire("main", 600)
            except (merge.NetStop, merge.Stop, merge.Held) as e:
                got = e
        return len(posts), got

    def test_a_lock_ref_post_lost_to_a_502_that_reads_another_runs_sha_is_sent_once_and_never_taken(self):
        posts, got = self.take_with_ref_reads([(0, "other-sha")])
        self.assertEqual(posts, 1)
        self.assertIsInstance(got, merge.NetStop)

    def test_a_lock_ref_post_lost_to_a_502_whose_ref_read_is_a_5xx_with_404_text_is_sent_once(self):
        posts, got = self.take_with_ref_reads([(1, "gh: Server Error (HTTP 502) https://api.github.com/repos/o/r/git/ref/heads/merge-lock/main/404")])
        self.assertEqual(posts, 1)
        self.assertIsInstance(got, merge.NetStop)

    def test_a_lock_ref_post_lost_to_a_502_that_reads_no_ref_is_resent_and_a_422_is_held(self):
        posts, got = self.take_with_ref_reads([(1, "gh: Not Found (HTTP 404)")])
        self.assertEqual(posts, 2)
        self.assertIsInstance(got, merge.Held)

    def test_an_idempotent_call_is_resent(self):
        self.assertEqual(self.retry((1, self.ERR), method="POST", idempotent=True), (1, self.ERR, 3))
        self.assertEqual(self.calls, 4)

    def test_a_put_is_still_retried_on_a_rate_limit_because_a_refusal_ran_nothing(self):
        self.assertEqual(self.retry((1, R429), method="PUT"), (1, R429, 3))
        self.assertEqual(self.calls, 4)
        self.assertEqual(self.pauses, [60, 300, 900])

    def test_the_last_x_names_the_method(self):
        for args, want in ((["api", "r", "-X", "GET", "-X", "PUT"], "PUT"), (["api", "r", "-X", "PUT", "-X", "GET"], "GET"),
                           (["api", "r", "-X", "put"], "PUT"), (["api", "r"], "GET"), (["run", "list"], "GET"),
                           (["api", "r", "-f", "a=b"], "POST"), (["api", "r", "--input", "f.json"], "POST"), (["api", "r", "--method=PATCH"], "PATCH")):
            with self.subTest(args=args):
                self.assertEqual(merge.net_method(args), want)

    def test_host_gh_sends_a_put_merge_once_on_a_502(self):
        calls = []
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            calls.append(args)
            return 1, self.ERR
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: 1000.0, pause=self.pauses.append)
        with unittest.mock.patch.object(merge, "sh", sh), self.assertRaises(merge.NetStop):
            host.gh(["api", "repos/o/r/pulls/7/merge", "-X", "GET", "-X", "PUT"])
        self.assertEqual(len(calls), 1)

    def test_net_method_reads_the_attached_and_long_forms(self):
        for args, want in ((["api", "r", "-XPUT"], "PUT"), (["api", "r", "-X=PATCH"], "PATCH"), (["api", "r", "--input=f.json"], "POST"),
                           (["api", "r", "--field=a=b"], "POST"), (["api", "r", "--raw-field=a=b"], "POST"), (["api", "r", "-fa=b"], "POST"),
                           (["api", "r", "-X", "GET", "-f", "a=b"], "GET"), (["api", "r", "-i", "--jq", ".x"], "GET")):
            with self.subTest(args=args):
                self.assertEqual(merge.net_method(args), want)

    def test_acquire_resends_the_lock_commit_post_after_a_502(self):  # the real call in GhLock.acquire: a commit no ref names, idempotent by design
        posts = []
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            a = " ".join(args)
            if "git/ref/heads/merge-lock/" in a:
                return 1, "gh: Not Found (HTTP 404)"
            if "git/ref/heads/main" in a:
                return 0, "head1"
            if "git/commits/head1" in a:
                return 0, "tree1"
            if "-X POST" in a and "git/commits" in a:
                posts.append(a)
                return (1, self.ERR) if len(posts) == 1 else (0, "c1")
            if "-X POST" in a and "git/refs" in a:
                return 0, "{}"
            return 1, "unhandled " + a
        lock = merge.GhLock(now=lambda: 1000.0, pause=self.pauses.append)
        with unittest.mock.patch.object(merge, "sh", sh):
            self.assertEqual(lock.acquire("main", 600), "c1")
        self.assertEqual(len(posts), 2)

    def test_a_patch_flagged_idempotent_on_host_api_is_resent_after_a_502(self):  # a PATCH that sets a value: a resend writes the same value
        seq = [(1, self.ERR), (0, "{}")]
        calls = []
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            calls.append(args)
            return seq[min(len(calls), len(seq)) - 1]
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: 1000.0, pause=self.pauses.append)
        reply = None
        with unittest.mock.patch.object(merge, "sh", sh):
            try:
                reply = host.api("pulls/7", method="PATCH", body={"body": "b"}, idempotent=True)
            except merge.NetStop:  # a 502 that is not resent stops the call: the count below names the cause
                pass
        self.assertEqual(len(calls), 2, "a PATCH flagged idempotent was not resent after its 502")
        self.assertEqual(reply[0], 0, "the resent PATCH flagged idempotent did not succeed")

    def test_host_gh_still_retries_a_get_on_a_502(self):
        calls = []
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            calls.append(args)
            return 1, self.ERR
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: 1000.0, pause=self.pauses.append)
        with unittest.mock.patch.object(merge, "sh", sh), self.assertRaises(merge.NetStop):
            host.gh(["api", "repos/o/r/pulls/7", "-X", "GET"])
        self.assertEqual(len(calls), 4)


# ---- The GitHub API budget (the brief for PR 1 of the GitHub API budget work): the budget of each reply, the refusal of a bulk read below the floor, the in-run memo,
# `-i` on every api call, and `merge --audit-prs`. The cases run the real Host through the fake gh, because the budget and the -i flag are read in
# Host.gh, which PullsHost replaces. The floor is a tenth of the limit the replies name. The reset is the clock time in CST (UTC-6).
def bulk_kw():
    """{"bulk": True} when Host.pages takes the mark. The old code does not, so its read goes out unmarked, and the case fails on the call that
    went out, never on a TypeError (P3)."""
    return {"bulk": True} if "bulk" in inspect.signature(merge.Host.pages).parameters else {}


def refusal_of(read):
    """-> the text of the exception `read` raises, or None when it returns. A refusal's class is the builder's, so any exception is read as the refusal, and the case checks its text."""
    try:
        read()
    except Exception as e:
        return str(e)
    return None


def recorded_ints(obj):
    """The whole numbers an object holds in its own attributes, one level down. Where a Host keeps a budget is the builder's choice, so a case reads the values."""
    found = set()
    for v in vars(obj).values():
        for x in (v.values() if isinstance(v, dict) else v if isinstance(v, (list, tuple, set)) else (v,)):
            if isinstance(x, int) and not isinstance(x, bool):
                found.add(x)
    return found


class GhApiBudget(tm.Env):
    """Each case primes the budget with one ordinary read, then makes the call under test. The priming read is never bulk, so it is never refused."""
    set, calls, gh_host, gh_state = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.gh_state

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def budget(self, remaining, limit=5000, reset=RESET_EPOCH):
        self.set(ratelimit={"remaining": remaining, "limit": limit, "reset": reset})

    def call_count(self):
        return len([l for l in self.calls().splitlines() if l.strip()])

    def gh_api_argv(self, app=None, owner_replies=None):
        """Spies on merge.sh, the seam every gh call passes through. -> the argv of each `gh api` call, in order. Each argv is a CallArgv: its `token`
        is the GH_TOKEN the call was sent with, None for the owner's login. With `app` (an AppFixture), a call that carries an App token is answered by
        the fixture, and never reaches the fake gh. `owner_replies` maps a route to the (rc, out) an owner call of it gets."""
        seen, real = [], merge.sh

        def spy(args, *a, **k):
            if list(args[:2]) == ["gh", "api"]:
                argv = CallArgv(args)
                argv.token = (k.get("env") or {}).get("GH_TOKEN")
                seen.append(argv)
                if app is not None and is_app_token(argv.token):
                    return app.answer(argv)
                if argv.token is None and route_rel(argv) in (owner_replies or {}):
                    return owner_replies[route_rel(argv)]
            return real(args, *a, **k)
        patch = unittest.mock.patch.object(merge, "sh", spy)
        patch.start()
        self.addCleanup(patch.stop)
        return seen

    def primed_host(self):
        """A Host whose one ordinary read has recorded the budget the replies carry."""
        h = self.gh_host()
        h.pages("pulls", fields={"state": "open"})
        return h

    def bulk_read_below(self, remaining, limit):
        """-> (refusal or None, calls before, calls after) of one bulk read at `remaining` of `limit`."""
        self.budget(remaining, limit)
        h = self.primed_host()
        before = self.call_count()
        refusal = refusal_of(lambda: h.pages("pulls", fields={"state": "open"}, **bulk_kw()))
        return refusal, before, self.call_count()

    # ---- the budget of each reply, and -i on every call

    def test_every_api_and_pages_call_passes_dash_i(self):
        seen = self.gh_api_argv()
        h = self.gh_host()
        h.api("pulls/7")
        h.pages("pulls", fields={"state": "open"})
        h.api("issues/7/comments", method="POST", fields={"body": "x"})
        self.assertEqual(len(seen), 3, f"the three calls did not each reach gh: {seen}")  # scope: the calls, before their flags
        for argv in seen:
            self.assertIn("-i", argv, f"a gh api call went out without -i, so its reply's budget headers are not read: {' '.join(argv)}")

    def test_an_api_call_returns_its_body_with_no_header_block(self):  # control: green on the old code
        c, out = self.gh_host().api("pulls/7")
        self.assertEqual(c, 0, out)
        self.assertEqual(json.loads(out)["number"], 7, "the reply kept its header block, or is not the body: " + out[:120])

    def test_the_budget_of_one_reply_is_recorded_with_no_extra_call(self):
        self.budget(499)
        h = self.primed_host()
        self.assertEqual(self.call_count(), 1, "recording the budget made a gh call of its own")  # scope: the one call, before its record
        self.assertIn(499, recorded_ints(h), "the Host holds no remaining count of 499 from the reply's X-Ratelimit-Remaining")
        self.assertIn(5000, recorded_ints(h), "the Host holds no limit of 5000 from the reply's X-Ratelimit-Limit")

    # ---- the refusal: a bulk read below a tenth of the limit

    def test_a_bulk_read_just_under_a_tenth_of_a_15000_limit_is_refused_before_any_call(self):
        refusal, before, after = self.bulk_read_below(1499, 15000)
        self.assertIsNotNone(refusal, f"a bulk read at 1499 of 15000 went out: it was not refused (calls {before} then {after})")
        self.assertIn("1499", refusal, "the refusal does not name the remaining count 1499: " + refusal)
        self.assertIn(RESET_CST, refusal, f"the refusal does not name the reset time {RESET_CST}: " + refusal)
        self.assertEqual(after, before, "the refused read still made a gh call")

    def test_a_bulk_read_at_exactly_a_tenth_of_a_15000_limit_goes_out(self):  # control: green on the old code
        refusal, before, after = self.bulk_read_below(1500, 15000)
        self.assertIsNone(refusal, "a bulk read at 1500 of 15000 is not under the floor, and was refused: " + str(refusal))
        self.assertEqual(after, before + 1, "the read at the floor did not go out")

    def test_a_bulk_read_under_a_tenth_of_a_5000_limit_is_refused(self):
        refusal, before, after = self.bulk_read_below(499, 5000)
        self.assertIsNotNone(refusal, f"a bulk read at 499 of 5000 went out: it was not refused (calls {before} then {after})")
        self.assertIn("499", refusal, "the refusal does not name the remaining count 499: " + refusal)
        self.assertEqual(after, before, "the refused read still made a gh call")

    def test_a_bulk_read_of_1000_of_5000_goes_out_because_the_floor_is_a_fraction(self):  # control: an absolute floor of 1500 would refuse it
        refusal, before, after = self.bulk_read_below(1000, 5000)
        self.assertIsNone(refusal, "a bulk read at 1000 of 5000 is above a tenth of the limit, and was refused: " + str(refusal))
        self.assertEqual(after, before + 1, "the read above the floor did not go out")

    def test_a_bulk_read_is_never_refused_without_a_usable_budget(self):  # control: green on the old code
        for label, rl in (("header missing", {"remaining": None, "limit": 5000}),
                          ("remaining not a number", {"remaining": "lots", "limit": 5000}),
                          ("limit missing", {"remaining": 1, "limit": None})):
            with self.subTest(replies=label):
                self.set(ratelimit=rl)
                h = self.primed_host()
                before = self.call_count()
                refusal = refusal_of(lambda: h.pages("pulls", fields={"state": "open"}, **bulk_kw()))
                self.assertIsNone(refusal, f"a bulk read was refused with no usable budget ({label}): {refusal}")
                self.assertEqual(self.call_count(), before + 1, f"the read did not go out ({label})")

    def test_an_ordinary_read_and_a_write_are_never_refused_below_the_floor(self):  # control: green on the old code
        self.budget(1, 5000)
        h = self.primed_host()
        before = self.call_count()
        c, out = h.api("pulls/7")
        self.assertEqual(c, 0, "an ordinary read below the floor was refused or failed: " + out)
        c2, out2 = h.api("issues/7/comments", method="POST", fields={"body": "x"})
        self.assertEqual(c2, 0, "a write below the floor was refused or failed: " + out2)
        self.assertEqual(self.call_count(), before + 2, "a read or a write below the floor did not go out")

    # ---- the in-run memo: a repeated GET is one call, and a write clears it

    def test_a_repeated_get_of_the_same_route_and_query_is_one_call(self):
        h = self.gh_host()
        first = h.pages("pulls", fields={"state": "open"})
        second = h.pages("pulls", fields={"state": "open"})
        self.assertEqual(self.call_count(), 1, "the second identical GET went to gh: the run keeps no memo of its reads")
        self.assertEqual(second, first, "the memo returned a different body than the read it repeats")

    def test_a_repeated_get_with_a_different_query_is_a_new_call(self):  # control: green on the old code
        h = self.gh_host()
        h.api("pulls/7", fields={"a": "1"})
        h.api("pulls/7", fields={"a": "2"})
        self.assertEqual(self.call_count(), 2, "two GETs with different queries were not two calls")

    def test_a_write_clears_the_memo(self):  # control: green on the old code, and it must stay green when the memo lands
        h = self.gh_host()
        h.api("pulls/7")
        h.api("issues/7/comments", method="POST", fields={"body": "x"})
        h.api("pulls/7")
        self.assertEqual(self.call_count(), 3, "a GET after a write was served without a call")

    def test_a_get_with_memo_off_is_sent_each_time(self):  # pins the head: memo=False always reads
        h = self.gh_host()
        h.api("pulls/7", memo=False)
        self.assertEqual(self.call_count(), 1, "the first GET with memo=False made no call")  # scope: the first call, before the repeat
        h.api("pulls/7", memo=False)
        self.assertEqual(self.call_count(), 2, "the second GET with memo=False was served from the memo, so it made no call")

    def test_read_pr_reads_the_pull_request_each_time(self):  # pins the head: read_pr never reads the memo, so a poll sees the head move
        h = self.gh_host()
        h.read_pr(7)
        self.assertEqual(self.call_count(), 1, "the first read_pr(7) made no call")  # scope: the first read, before the repeat
        h.read_pr(7)
        self.assertEqual(self.call_count(), 2, "the second read_pr(7) was served from the memo, so a poll would see the head it read before a push")

    def test_a_bulk_read_after_an_identical_ordinary_read_is_sent(self):  # pins the head: a bulk page reads fresh, never the memo
        h = self.primed_host()
        self.assertEqual(self.call_count(), 1, "the ordinary read made no call")  # scope: the priming read, before the bulk read
        h.pages("pulls", fields={"state": "open"}, **bulk_kw())
        self.assertEqual(self.call_count(), 2, "the bulk read after an identical ordinary read was served from the memo, so it made no call")

    # ---- the merge's own reads under its lock, the pushed-head poll, and a header block with no budget in it

    def test_a_head_whose_checks_turn_red_after_a_green_read_before_the_lock_is_not_merged(self):  # pins the head: confirm reads the checks fresh under the lock
        self.leave_no_pending_record()  # no claim, so the merge runs in one step and the head's checks are read under the lock
        head = self.head()
        self.set(checks_seq=[[(REQUIRED_CHECK, "pass", "")], [(REQUIRED_CHECK, "fail", "https://x/checks")]])
        h = self.gh_host(required=[REQUIRED_CHECK])
        self.assertTrue(merge.rollup_green(h, 7, head), "scope: the read before the lock did not see the head's checks green")  # the read lint_check makes before the lock
        rc, out = self.run_merge("7", "--confirm", host=h)
        self.assertNotEqual(rc, 0, "the merge went out on a head whose checks read red under the lock, after a green read before it: " + out)
        self.assertIn("not green", out, "the refusal does not say the head's checks are not green: " + out)
        self.assertEqual(self.gh_state("merge_fields") or [], [], "a merge call was sent for the head whose checks read red under the lock")

    def test_a_head_whose_checks_stay_green_after_a_green_read_before_the_lock_is_merged(self):  # control: green on the old code and the new
        self.leave_no_pending_record()
        head = self.head()
        self.set(checks_seq=[[(REQUIRED_CHECK, "pass", "")], [(REQUIRED_CHECK, "pass", "")]])
        h = self.gh_host(required=[REQUIRED_CHECK])
        self.assertTrue(merge.rollup_green(h, 7, head), "scope: the read before the lock did not see the head's checks green")
        rc, out = self.run_merge("7", "--confirm", host=h)
        self.assertEqual(rc, 0, "the merge of a head whose checks stay green was refused: " + out)
        self.assertEqual(len(self.gh_state("merge_fields") or []), 1, "the merge call was not sent once")

    def test_the_pushed_head_poll_sees_the_pushed_head_on_its_second_read(self):  # pins the head: the poll reads the pull request fresh, never the memo
        h = self.gh_host()
        prior = h.pr(7)  # the read before the push, the poll's starting point; the run's memo now holds the prior head
        pushed = self.competitor_push()
        self.assertNotEqual(prior["head"], pushed, "scope: the push did not move the head")
        self.set(lag={"n": 1, "prior": prior["head"]})  # GitHub shows the prior head on the poll's first read, then the pushed one
        got = merge.wait_pushed_head(h, 7, prior, h.now() + merge.PUSHED_HEAD_WAIT_MINUTES * 60, want=pushed)
        self.assertIsNotNone(got, "the poll ended at its bound on the prior head: its reads were served from the memo, so it never saw the push")
        self.assertEqual(got["head"], pushed, "the poll returned a head other than the pushed one")

    def test_the_pushed_head_poll_with_no_read_before_it_returns_the_pushed_head_at_once(self):  # control: green on the old code and the new
        prior = self.head()
        pushed = self.competitor_push()
        h = self.gh_host()
        got = merge.wait_pushed_head(h, 7, {"head": prior}, h.now() + merge.PUSHED_HEAD_WAIT_MINUTES * 60, want=pushed)
        self.assertIsNotNone(got, "the poll ended at its bound with no read before it, although GitHub shows the pushed head")
        self.assertEqual(got["head"], pushed, "the poll returned a head other than the pushed one")

    def test_a_reply_with_a_header_block_and_no_budget_header_makes_the_next_bulk_read_go_out(self):  # pins the head: an unknown budget never refuses
        self.budget(100, 15000)
        h = self.primed_host()  # the budget is now 100 of 15000
        self.assertIsNotNone(refusal_of(lambda: h.pages("pulls", fields={"state": "open"}, **bulk_kw())),
                             "control: a bulk read at 100 of 15000 was not refused, so the budget of the priming reply was not recorded")
        self.set(ratelimit={"remaining": None, "limit": None, "reset": None})  # the next reply has a header block and no X-Ratelimit line
        before = self.call_count()
        h.api("pulls/7")  # an ordinary read, sent: its header block resets the budget to unknown
        self.assertEqual(self.call_count(), before + 1, "scope: the ordinary read after the header-less reply made no call")
        before = self.call_count()
        refusal = refusal_of(lambda: h.pages("pulls", fields={"state": "open"}, **bulk_kw()))
        self.assertIsNone(refusal, "a bulk read was refused after a reply with no budget header, so the old budget was kept: " + str(refusal))
        self.assertEqual(self.call_count(), before + 1, "the bulk read after a reply with no budget header was not sent")


# ---- The App token on allowlisted reads: a GET through Host.api, on the routes the App may read, sent with a token minted from the App's key. A case
# turns the App on with an AppFixture (its own folder, the fake mint, a synthetic clock, the replies GitHub gives an App call). The owner's calls go to the
# fake gh as before, and the spy in GhApiBudget.gh_api_argv records which token each call carried.
APP_TOKEN_PREFIX = "ghs_test_"  # every token the fake mint returns starts so: the spy reads an App call by it
APP_CLOCK = [1900000000]  # the synthetic clock's base. Each AppFixture takes a base 100000 s on, so a token an earlier case cached has expired by then
APP_REPO = "o/r"  # the repo the App cases name; app.json lists it
BAD_CREDENTIALS = '{"message":"Bad credentials","documentation_url":"https://docs.github.com/rest","status":"401"}gh: Bad credentials (HTTP 401)'
RATE_LIMITED = ('{"message":"API rate limit exceeded for installation ID 77.","documentation_url":"https://docs.github.com/rest/overview/resources-in-the-rest-api#rate-limiting"}'
                "\ngh: API rate limit exceeded for installation ID 77. (HTTP 429)")  # what the App's 429 reply says, gh's last line included


def is_app_token(token):
    return bool(token) and token.startswith(APP_TOKEN_PREFIX)


class CallArgv(list):
    """One gh api call's argv. `token` is the GH_TOKEN the call was sent with, None for the owner's login."""
    token = None


def route_rel(argv):
    """The route under repos/<owner>/<name>/ of one gh api call, '' for the repo itself."""
    parts = argv[2].split("/", 3)
    return parts[3] if len(parts) > 3 else ""


def printed_lines(buf):
    return [l for l in buf.getvalue().splitlines() if l.strip()]


class AppFixture:
    """One case's App. It owns a folder of its own (key.pem and app.json), fakes the mint and the clock every App call reads (time.time), and gives the
    replies GitHub gives an App call (`answer`). `start` patches the seams, and clears the owner's token variables, so the owner's calls run as they do on
    a machine with no App. Every patch stops at cleanup."""

    def __init__(self, test, repos=(APP_REPO,)):
        self.test, self.repos = test, repos
        self.dir = os.path.join(test.t, "app")
        self.minted = []  # (app_id, installation_id, key_path) of each mint call
        self.tokens = []  # the token each successful mint returned, in order
        self.app_ids = {}  # token -> the app_id it was minted for
        self.mint_error = None  # an exception the mint raises, when set
        self.headers = {"X_Ratelimit_Remaining": 4999, "X_Ratelimit_Limit": 5000, "X_Ratelimit_Reset": RESET_EPOCH}  # the budget each App reply names
        self.status = {}  # route -> the HTTP status an App GET of it answers; 200 unless set
        self.pages = {}  # route -> the JSON text of each page of a list read, page 1 first
        APP_CLOCK[0] += 100000
        self.clock = [APP_CLOCK[0]]

    def write(self, key=True, app_json=True):
        os.makedirs(self.dir, exist_ok=True)
        if key:
            with open(os.path.join(self.dir, "key.pem"), "w", encoding="utf-8") as f:
                f.write("not a key: the mint is faked, so no case reads this file as one\n")
        if app_json:
            with open(os.path.join(self.dir, "app.json"), "w", encoding="utf-8") as f:
                json.dump({"app_id": 4242, "installation_id": 77, "repos": list(self.repos)}, f)

    def share(self):
        """Add the shim's shared App (repos ["*"], app_id 9001) under CLAUDE_GH_APPS_DIR. Call after `start`, whose cleanup restores the variable."""
        apps = os.path.join(self.test.t, "gh-apps")
        folder = os.path.join(apps, "shared")
        os.makedirs(folder)
        with open(os.path.join(folder, "key.pem"), "w", encoding="utf-8") as f:
            f.write("not a key: the mint is faked\n")
        with open(os.path.join(folder, "app.json"), "w", encoding="utf-8") as f:
            json.dump({"app_id": 9001, "installation_id": 78, "repos": ["*"]}, f)
        os.environ["CLAUDE_GH_APPS_DIR"] = apps

    def mint(self, app_id, installation_id, key_path, **_):
        self.minted.append((app_id, installation_id, key_path))
        if self.mint_error is not None:
            raise self.mint_error
        token = f"{APP_TOKEN_PREFIX}{self.clock[0]}_{len(self.tokens) + 1}"
        self.tokens.append(token)
        self.app_ids[token] = app_id
        return token, self.clock[0] + 3600  # good for an hour from the clock now

    def answer(self, argv):
        """-> (rc, out) of one App call, as `gh api -i` prints it: the header block, the body, and gh's own error line on a failure."""
        rel = route_rel(argv)
        code = self.status.get(rel, 200)
        if code >= 400:
            text = {401: BAD_CREDENTIALS, 403: PLAIN_403_API, 404: NOT_FOUND, 429: RATE_LIMITED}[code]
            return 1, gh_i(code, text, **({"retry_after": 60} if code == 429 else {}))
        headers = dict(self.headers)
        pages = self.pages.get(rel)
        page = next((int(a.split("=", 1)[1]) for a in argv if a.startswith("page=")), 1)
        body = pages[page - 1] if pages and page <= len(pages) else "[]"
        if pages and page < len(pages):
            headers["Link"] = f'<https://api.github.com/repositories/1/{rel}?page={page + 1}>; rel="next"'
        return 0, gh_i(200, body, **headers)

    def start(self):
        env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "GH_REPO")}
        env["CLAUDE_MERGE_APP_DIR"] = self.dir
        for p in (unittest.mock.patch.dict(os.environ, env, clear=True),
                  unittest.mock.patch.object(merge, "mint_app_token", self.mint, create=True),
                  unittest.mock.patch.object(merge.gh_app, "mint_app_token", self.mint),  # the shim's own token path
                  unittest.mock.patch.object(merge, "APP_READS", True, create=True),
                  unittest.mock.patch("time.time", lambda: self.clock[0])):
            p.start()
            self.test.addCleanup(p.stop)
        merge.reset_app_state()  # the token cache and any failed mint of an earlier case go; the order of the cases is alphabetical, not a choice


class AppTokenReads(tm.Env):
    """The App token on the reads the App may send, and what the App does not carry: a refused App read sent again as the owner, the mint's failure,
    the token's life in the process, and the budget each identity's reads are judged by. The owner's calls run through the fake gh; the App's calls are
    answered by the case's AppFixture."""
    set, calls, gh_host, gh_state = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.gh_state
    gh_api_argv = GhApiBudget.gh_api_argv

    def setUp(self):
        super().setUp()
        gh_case_setup(self)
        self.set(list_all_states=True)  # the closed and all pulls reads are opt-in in the fake gh, and two cases read them

    def app(self, repos=(APP_REPO,)):
        app = AppFixture(self, repos)
        app.write()
        app.start()
        return app

    def new_host(self, repo=APP_REPO):
        return self.gh_host(repo=repo)

    def test_an_allowlisted_get_carries_the_app_token_minted_from_app_json(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        c, out = h.api("pulls/7/files")
        self.assertEqual(len(app.minted), 1, f"the read of pulls/7/files made {len(app.minted)} mint calls, want 1")
        self.assertEqual(app.minted[0][:2], (4242, 77), "the mint did not get the app_id and installation_id of app.json: " + repr(app.minted[0]))
        self.assertEqual(os.path.dirname(app.minted[0][2]), app.dir, "the mint did not get a key path in the App folder: " + repr(app.minted[0][2]))
        self.assertEqual(os.path.basename(app.minted[0][2]), "key.pem", "the mint did not get the key.pem path: " + repr(app.minted[0][2]))
        self.assertEqual(c, 0, out)
        self.assertEqual(sent[-1].token, app.tokens[0], "the read of pulls/7/files was not sent with the App token it minted: sent with " + repr(sent[-1].token))

    def test_every_allowlisted_route_carries_the_app_token(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        sha = sha_of(7)
        routes = ("pulls/7/files", "issues/comments", "issues/7/events", f"commits/{sha}", f"commits/{sha}/check-runs",
                  f"commits/{sha}/status", f"commits/{sha}/pulls", "compare/main...feat", "actions/runs", "rules/branches/main")
        for rel in routes:
            with self.subTest(route=rel):
                h.api(rel)
                self.assertTrue(is_app_token(sent[-1].token), f"the read of {rel} was sent with {sent[-1].token!r}, not an App token")

    def test_a_pages_list_read_carries_the_app_token_on_every_page(self):
        app = self.app()
        app.pages["pulls"] = [json.dumps([{"number": 1}]), json.dumps([{"number": 2}])]
        sent = self.gh_api_argv(app=app)
        rows = self.new_host().pages("pulls", fields={"state": "open"})
        reads = [a for a in sent if route_rel(a) == "pulls"]
        self.assertEqual(len(reads), 2, f"the list read made {len(reads)} calls, want one per page of the App's two pages")
        self.assertEqual([is_app_token(a.token) for a in reads], [True, True], f"a page of the list read was sent without the App token: {[a.token for a in reads]}")
        self.assertEqual([r["number"] for r in rows], [1, 2], "the list read did not return every page: " + repr(rows))

    def test_a_route_outside_the_allowlist_never_carries_the_app_token(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        h.api("pulls/7/files")  # the App is on: an allowlisted read carries its token, so the refusals below are not for want of the App
        self.assertTrue(is_app_token(sent[-1].token), "scope: the App read of pulls/7/files was sent with " + repr(sent[-1].token))
        refused = (("GET", "pulls/7", {}), ("PATCH", "pulls/7", {"fields": {"state": "open"}}),
                   ("POST", "issues/7/comments", {"body": {"body": "x"}}))
        for method, rel, kw in refused:
            with self.subTest(method=method, route=rel):
                h.api(rel, method=method, **kw)
                self.assertIsNone(sent[-1].token, f"{method} {rel or '(repo)'} was sent with an App token, and it is not on the App's allowlist")

    def test_a_read_inside_shared_deadline_carries_no_app_token(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        h.api("pulls/7/files")
        self.assertTrue(is_app_token(sent[-1].token), "scope: the App read of pulls/7/files was sent with " + repr(sent[-1].token))
        with merge.shared_deadline(120):
            h.api("issues/comments")
        self.assertIsNone(sent[-1].token, "a read inside shared_deadline was sent with an App token: " + repr(sent[-1].token))

    def test_a_read_given_its_own_token_keeps_that_token_and_mints_nothing(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        h.api("pulls/7/files")
        self.assertTrue(is_app_token(sent[-1].token), "scope: the App read of pulls/7/files was sent with " + repr(sent[-1].token))
        h.api("issues/comments", token="ghp_given_by_caller")
        self.assertEqual(sent[-1].token, "ghp_given_by_caller", "a read given its own token was sent with " + repr(sent[-1].token))
        self.assertEqual(len(app.minted), 1, f"a read given its own token minted an App token: {len(app.minted)} mints in all, want 1")

    def test_a_repo_outside_app_json_gets_no_app_token(self):
        app = self.app(repos=("o/r",))
        sent = self.gh_api_argv(app=app)
        self.new_host(repo="o/r").api("pulls/7/files")
        self.assertTrue(is_app_token(sent[-1].token), "scope: a read of o/r, which app.json lists, was sent with " + repr(sent[-1].token))
        self.new_host(repo="o/other").api("pulls/7/files")
        self.assertIsNone(sent[-1].token, "a read of o/other, which app.json does not list, was sent with an App token")

    def test_the_repo_comes_from_the_origin_remote_when_the_host_names_none(self):
        app = self.app(repos=("o/r",))
        sent = self.gh_api_argv(app=app)
        listed, elsewhere = os.path.join(self.t, "listed-clone"), os.path.join(self.t, "elsewhere-clone")
        for path, url in ((listed, "https://github.com/o/r.git"), (elsewhere, "https://github.com/o/other.git")):
            os.makedirs(path)
            sh(path, "git", "init", "-q")
            sh(path, "git", "remote", "add", "origin", url)
        merge.Host(cwd=listed).api("pulls/7/files")
        self.assertTrue(is_app_token(sent[-1].token), "a Host with no repo, in a clone whose origin is o/r, was not sent the App token: " + repr(sent[-1].token))
        merge.Host(cwd=elsewhere).api("pulls/7/files")
        self.assertIsNone(sent[-1].token, "a clone whose origin is o/other was sent an App token, and app.json lists o/r only")

    def test_no_app_folder_key_or_app_json_means_no_token_and_no_line(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        self.new_host().api("pulls/7/files")
        self.assertTrue(is_app_token(sent[-1].token), "scope: the App read was sent with " + repr(sent[-1].token))
        losses = (("no App folder", lambda: shutil.rmtree(app.dir)),
                  ("no key.pem", lambda: os.remove(os.path.join(app.dir, "key.pem"))),
                  ("no app.json", lambda: os.remove(os.path.join(app.dir, "app.json"))))
        for label, lose in losses:
            with self.subTest(case=label):
                app.write()
                lose()
                app.clock[0] += 2 * 3600  # the token minted above has expired: only a mint could give the next read an App token
                minted, buf = len(app.minted), io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    self.new_host().api("pulls/7/files")
                self.assertIsNone(sent[-1].token, f"{label}: the read was sent with {sent[-1].token!r}")
                self.assertEqual(len(app.minted), minted, f"{label}: the read minted a token")
                self.assertEqual(printed_lines(buf), [], f"{label}: the read printed a line")

    def test_a_bare_host_with_app_reads_off_never_mints(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        self.new_host().api("pulls/7/files")
        self.assertTrue(is_app_token(sent[-1].token), "scope: the App read was sent with " + repr(sent[-1].token))
        app.clock[0] += 2 * 3600  # the token has expired, so only a mint could give the next read an App token
        with unittest.mock.patch.object(merge, "APP_READS", False):
            self.new_host().api("pulls/7/files")
        self.assertEqual(len(app.minted), 1, f"a Host with App reads off minted a token: {len(app.minted)} mints in all, want 1")
        self.assertIsNone(sent[-1].token, "a Host with App reads off was sent an App token: " + repr(sent[-1].token))

    def test_main_turns_app_reads_on_for_its_run(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        with unittest.mock.patch.object(merge, "APP_READS", False):  # the flag is off: main, not the case, must turn it on
            rc, out, err = self.run_args("--audit-prs", host=self.new_host())
        reads = [a for a in sent if route_rel(a) == "pulls"]
        self.assertTrue(reads, "the audit read no pull request list, so it shows nothing about the flag: " + out + err)
        self.assertTrue(is_app_token(reads[0].token), "the audit's pull request list was sent with " + repr(reads[0].token) + ": main did not turn App reads on")

    def test_one_mint_serves_every_read_until_25_minutes_remain(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h, other = self.new_host(), self.new_host()
        h.api("pulls/7/files")
        self.assertEqual(len(app.minted), 1, f"the first App read made {len(app.minted)} mint calls, want 1")
        other.api("issues/comments")  # a second Host in the same process
        self.assertEqual(len(app.minted), 1, "a second Host in the same process minted again, with an hour left on the token")
        self.assertEqual(sent[-1].token, app.tokens[0], "the second Host was not sent the token the first minted")
        app.clock[0] += 20 * 60  # 40 minutes remain
        other.api("issues/7/events")
        self.assertEqual(len(app.minted), 1, "the token was minted again with 40 minutes left, and the rule is under 25 minutes")
        app.clock[0] += 25 * 60  # 15 minutes remain
        other.api("compare/main...feat")
        self.assertEqual(len(app.minted), 2, f"the token was not minted again with 15 minutes left: {len(app.minted)} mints in all, want 2")
        self.assertEqual(sent[-1].token, app.tokens[1], "the read after the re-mint was not sent with the new token")

    def three_reads_with_no_token(self, app):
        """Three App-route reads of a host whose App cannot give a token: each goes as the owner, and one line says so once."""
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        results, buf = [], io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            for state in ("open", "closed", "all"):
                results.append(h.api("pulls", fields={"state": state}))
        self.assertEqual([c for c, _ in results], [0, 0, 0], "a read failed or stopped after the token failed: " + repr([o[:80] for _, o in results]))
        self.assertEqual([a.token for a in sent], [None, None, None], "a read after the failed token was sent with a token: " + repr([a.token for a in sent]))
        lines = printed_lines(buf)
        self.assertEqual(len(lines), 1, f"the failed token printed {len(lines)} lines, want one: {lines}")
        self.assertIn("the App token could not be made", lines[0])

    def test_a_mint_failure_prints_one_line_and_the_reads_go_on_as_the_owner(self):
        app = self.app()
        app.mint_error = RuntimeError("the App key was refused")
        self.three_reads_with_no_token(app)
        self.assertEqual(len(app.minted), 1, f"the failed mint was tried {len(app.minted)} times in one run, want once")

    def test_a_broken_app_json_prints_one_line_and_the_reads_go_on_as_the_owner(self):
        app = self.app()
        with open(os.path.join(app.dir, "app.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        self.three_reads_with_no_token(app)

    def test_an_app_401_403_or_429_is_sent_again_with_no_token_and_a_401_drops_the_token(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        for code, state in ((403, "open"), (401, "closed"), (429, "all"), (404, "open")):
            with self.subTest(status=code):
                app.status = {"pulls": code}
                before, buf, waits = len(sent), io.StringIO(), len(self.paused)
                try:
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                        c, out = h.api("pulls", fields={"state": state}, memo=False)
                except Exception as e:  # a read the App's refusal stops is a failed case, with its cause
                    self.fail(f"the App's {code} stopped the read instead of sending it to the owner, after {len(self.paused) - waits} waits: "
                              f"{type(e).__name__}: {' '.join(str(e).split())[:160]}")
                if code == 429:
                    self.assertEqual(self.paused[waits:], [], f"an App 429 waited before the owner's read went out: {self.paused[waits:]}")
                again = sent[before:]
                self.assertEqual([is_app_token(a.token) for a in again], [True, False],
                                 f"an App {code} was not sent again with no token: {[a.token for a in again]}")
                self.assertEqual(c, 0, f"the owner's read of pulls, sent again after an App {code}, failed: {out[:120]}")
                lines = printed_lines(buf)
                self.assertEqual(len(lines), 1, f"an App {code} printed {len(lines)} lines, want one naming the route: {lines}")
                self.assertIn("pulls", lines[0], f"the line does not name the route: {lines[0]}")
                self.assertFalse([t for t in app.tokens if t in buf.getvalue()], f"an App {code} printed an App token")
                # the token after the refusal: a 403 keeps the cached token, a 401 drops it, so the next App read mints again
                app.status = {}
                minted = len(app.minted)
                h.api("issues/comments", memo=False)
                if code == 403:
                    self.assertEqual(len(app.minted), minted, "an App 403 dropped the cached token: the next App read minted again")
                    self.assertEqual(sent[-1].token, app.tokens[-1], "the App read after an App 403 was not sent with the kept token")
                if code == 401:
                    self.assertEqual(len(app.minted), minted + 1,
                                     f"after an App 401 the next App read minted {len(app.minted) - minted} times, want one: the revoked token was reused")
                    self.assertEqual(sent[-1].token, app.tokens[-1], "the App read after an App 401 was not sent with the token minted in its place")

    def test_an_app_404_goes_again_once_and_the_owners_404_stands(self):
        # A private repo outside an App's installation answers 404: the read goes again once, as the owner, and that answer stands.
        app = self.app()
        app.status = {"actions/runs": 404}
        sent = self.gh_api_argv(app=app, owner_replies={"actions/runs": (1, gh_i(404, NOT_FOUND))})  # a real 404: the owner's read fails too
        c, out = self.new_host().api("actions/runs")
        reads = [a for a in sent if route_rel(a) == "actions/runs"]
        self.assertEqual([is_app_token(a.token) for a in reads], [True, False],
                         "an App 404 was not sent again once as the owner: " + repr([a.token for a in reads]))
        self.assertNotEqual(c, 0, "the owner's 404 was answered as a success: " + out[:120])

    def test_a_repo_only_the_shared_app_lists_is_read_with_it_and_a_listed_repo_keeps_the_merge_app(self):
        app = self.app()
        app.share()
        sent = self.gh_api_argv(app=app)
        for repo, app_id, label in (("o/child", 9001, "the shared App"), (APP_REPO, 4242, "the merge App")):
            for rel in ("issues/comments", "rules/branches/main"):
                with self.subTest(repo=repo, route=rel):
                    self.new_host(repo=repo).api(rel)
                    self.assertEqual(app.app_ids.get(sent[-1].token), app_id, f"the read of {rel} in {repo} was not sent with {label}: sent with {sent[-1].token!r}")

    def test_a_failed_mint_of_the_shared_app_reads_as_the_owner_and_is_not_tried_again(self):
        app = self.app()
        app.share()
        app.mint_error = RuntimeError("the App key was refused")
        sent = self.gh_api_argv(app=app)
        h, buf = self.new_host(repo="o/child"), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            for rel in ("issues/comments", "issues/7/events", "compare/main...feat"):
                h.api(rel)
        self.assertEqual([m[0] for m in app.minted], [9001], f"the shared App's mint was not tried exactly once: {app.minted}")
        self.assertEqual([a.token for a in sent], [None, None, None], f"a read after the failed mint carried a token: {[a.token for a in sent]}")
        self.assertEqual(len(printed_lines(buf)), 1, f"the failed mint did not print one line: {printed_lines(buf)}")

    def test_an_owner_rate_limit_goes_to_the_app_with_no_wait(self):
        app = self.app()
        limited = (1, gh_i(403, RATE_API_403, x_ratelimit_remaining=0, x_ratelimit_reset=APP_CLOCK[0] + 900))
        sent = self.gh_api_argv(app=app, owner_replies={"pulls/7": limited})  # pulls/{n} is the owner's read
        h, buf, failure = self.new_host(), io.StringIO(), None
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                c, out = h.api("pulls/7", memo=False)
            except merge.NetStop as e:
                failure = str(e)
        self.assertEqual(self.paused, [], f"the owner's rate limit was waited out with an App at hand: {self.paused}")
        self.assertIsNone(failure, "the read stopped on the owner's rate limit: " + str(failure)[:160])
        self.assertEqual([is_app_token(a.token) for a in sent], [False, True], f"the rate-limited read did not go to the App: {[a.token for a in sent]}")
        self.assertEqual(c, 0, out[:160])
        self.assertFalse([t for t in app.tokens if t in buf.getvalue()], "the App token was printed")

    def idle_sweep(self, owner_repo, cwd=None):
        """`merge --draft-idle` (merge.draft_idle) on a real Host with the App on: the owner's login gets `owner_repo`, one (rc, out), for the
        repository read, and the App's open list is empty. `cwd`: a Host that names no repo, in that clone. -> (rc, text, each `gh api` argv)."""
        app = self.app()
        sent = self.gh_api_argv(app=app, owner_replies={"": owner_repo})
        h = merge.Host(cwd=cwd, pause=lambda s: None) if cwd else self.new_host()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = merge.draft_idle(h)
        return rc, buf.getvalue(), sent

    def test_draft_idle_judges_push_by_the_owners_read_of_the_repository_the_host_resolves(self):
        clone = os.path.join(self.t, "fork-clone")
        os.makedirs(clone)
        sh(clone, "git", "init", "-q")
        sh(clone, "git", "remote", "add", "origin", f"https://github.com/{APP_REPO}.git")
        # the host names no repo, so gh fills the route as it does for the draft call: a fork's checkout is judged by what it resolves to
        rc, text, sent = self.idle_sweep((0, gh_i(200, '{"permissions": {"push": false}}')), cwd=clone)
        reads = [(a[2], a.token) for a in sent if route_rel(a) == ""]
        self.assertEqual(reads, [("repos/{owner}/{repo}", None)],
                         f"the push permission was not read once, with the owner's login, on the route gh resolves: {reads} {text}")
        self.assertEqual([a[2] for a in sent if route_rel(a) == "pulls"], [], "the open list was read though the owner cannot push: " + text)
        self.assertEqual(rc, 0, f"a skipped repository exited {rc}: {text}")

    def test_draft_idle_lists_the_pulls_when_the_owners_login_may_push(self):
        rc, text, sent = self.idle_sweep((0, gh_i(200, '{"permissions": {"push": true}}')))
        self.assertEqual([(route_rel(a), is_app_token(a.token)) for a in sent], [("", False), ("pulls", True)],
                         f"the calls (route, App token) were not the owner's repository read, then the App's list read: {text}")
        self.assertEqual(rc, 0, f"a sweep of an empty list exited {rc}: {text}")

    def test_draft_idle_reads_an_unread_push_permission_as_unknown_and_lists_nothing(self):
        limited = (1, gh_i(403, RATE_API_403, x_ratelimit_remaining=0, x_ratelimit_reset=APP_CLOCK[0] + 900))
        cases = (("no permissions", (0, gh_i(200, '{"full_name": "o/r"}'))), ("no push", (0, gh_i(200, '{"permissions": {"pull": true}}'))),
                 ("null push", (0, gh_i(200, '{"permissions": {"push": null}}'))), ("not JSON", (0, gh_i(200, "<html>"))),
                 ("HTTP 404", (1, gh_i(404, NOT_FOUND))), ("the owner's rate limit", limited))
        for name, reply in cases:
            with self.subTest(answer=name):
                rc, text, sent = self.idle_sweep(reply)
                self.assertTrue([a for a in sent if route_rel(a) == ""], "the repository was not read for the push permission: " + text)
                self.assertEqual([a.token for a in sent if route_rel(a) == "" and a.token], [], "the push permission was read with an App token: " + text)
                self.assertEqual([a[2] for a in sent if route_rel(a) == "pulls"], [], "the open list was read on an unknown push permission: " + text)
                self.assertIn("unknown", text, "an unread push permission is not printed as unknown: " + text)
                self.assertEqual(rc, 1, f"an unread push permission exited {rc}: {text}")

    def test_a_bulk_read_is_refused_only_by_the_budget_of_the_identity_that_sends_it(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        self.set(ratelimit={"remaining": 4999, "limit": 5000, "reset": RESET_EPOCH})  # the owner's replies name 4999 of 5000
        h = self.new_host()
        h.api("pulls/7")  # the owner's reply: 4999 of 5000
        app.headers = dict(app.headers, X_Ratelimit_Remaining=100)  # the App's replies name 100 of 5000
        h.api("pulls/7/files")  # an App read, not bulk: sent, and its reply names the App's budget
        refusal = refusal_of(lambda: h.pages("pulls", fields={"state": "open"}, **bulk_kw()))
        self.assertIsNotNone(refusal, "a bulk read sent as the App, at 100 of 5000, went out: it was judged by the owner's budget of 4999")
        self.assertIn("100", refusal, "the refusal does not name the App's 100 calls left: " + str(refusal))
        before = len(sent)
        owner_refusal = refusal_of(lambda: h.api("pulls/7", bulk=True, memo=False))  # control: green on the old code. The owner's bulk read is judged by the owner's 4999
        self.assertIsNone(owner_refusal, "an owner bulk read at 4999 of 5000 was refused on the App's budget: " + str(owner_refusal))
        self.assertEqual(len(sent) - before, 1, "the owner's bulk read was not sent")

    def test_a_write_below_the_floor_never_refuses_an_app_bulk_read(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        h = self.new_host()
        h.api("pulls/7/files")  # the App's reply names 4999 of 5000
        self.set(ratelimit={"remaining": 5, "limit": 5000, "reset": RESET_EPOCH})  # from here the owner's replies name 5 of 5000
        h.api("issues/7/comments", method="POST", body={"body": "x"})  # a write, sent as the owner: its reply names 5 of 5000
        before = len(sent)
        refusal = refusal_of(lambda: h.pages("pulls", fields={"state": "open"}, **bulk_kw()))
        self.assertIsNone(refusal, "a bulk App read was refused on the budget a write named, 5 of 5000: " + str(refusal))
        self.assertTrue(len(sent) > before and is_app_token(sent[before].token), "the bulk App read was not sent with the App token")
        owner_refusal = refusal_of(lambda: h.api("pulls/7", bulk=True, memo=False))  # control: an owner bulk read is judged by the write's budget, so it is refused
        self.assertIsNotNone(owner_refusal, "control: an owner bulk read at 5 of 5000 was not refused, so the write's budget never reached the owner's reads")

    def test_the_real_mint_has_timeouts_posts_a_signed_jwt_and_a_refused_post_raises(self):
        # The one case that runs the real mint: a throwaway key from openssl in this case's folder, urlopen faked, no network. The openssl call
        # and the POST each carry a finite timeout. The key's body and the token may not reach an argv or the output; a POST the App refuses,
        # or one that times out, raises.
        import urllib.error
        key, pub = os.path.join(self.t, "throwaway-key.pem"), os.path.join(self.t, "throwaway-pub.pem")
        subprocess.run(["openssl", "genrsa", "-out", key, "2048"], check=True, capture_output=True)
        subprocess.run(["openssl", "rsa", "-in", key, "-pubout", "-out", pub], check=True, capture_output=True)
        with open(key, encoding="utf-8") as f:
            key_body = f.read().splitlines()[1]  # one base64 line of the PEM
        fixed = 1900000000
        posted, url_timeouts = [], []

        def fake_urlopen(request, *a, **k):
            posted.append(request)
            url_timeouts.append(k.get("timeout", a[1] if len(a) > 1 else None))  # urlopen(request, data, timeout): the timeout by keyword or position
            return io.BytesIO(json.dumps({"token": "ghs_throwaway_mint", "expires_at": "2026-12-13T14:46:00Z"}).encode())
        real_sh, calls = merge.sh, []

        def spy_sh(args, *a, **k):
            calls.append((list(args), k))
            return real_sh(args, *a, **k)
        out = io.StringIO()
        with unittest.mock.patch.dict(os.environ), unittest.mock.patch("urllib.request.urlopen", fake_urlopen), \
                unittest.mock.patch.object(merge, "sh", spy_sh), unittest.mock.patch("time.time", lambda: fixed), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            os.environ.pop(merge.gh_app.APP_API_ENV, None)  # the file pins the mint seam to a closed port; this case asserts the real host, and urlopen is faked, so no request leaves
            token, _expires = merge.mint_app_token(4242, 77, key)

        def finite(t):
            return isinstance(t, (int, float)) and not isinstance(t, bool) and 0 < t < float("inf")
        openssl = [k for a, k in calls if a[:1] == ["openssl"]]
        self.assertTrue(openssl, "the mint ran no openssl call through sh")
        with self.subTest(call="openssl sign"):
            self.assertTrue(all(finite(k.get("timeout")) for k in openssl),
                            "the openssl sign call has no finite timeout: " + repr([k.get("timeout") for k in openssl]))
        with self.subTest(call="token POST"):
            self.assertTrue(url_timeouts and finite(url_timeouts[0]), "the POST has no finite timeout: " + repr(url_timeouts))
        self.assertEqual(token, "ghs_throwaway_mint", "the mint did not return the token the POST got back: " + repr(token))
        self.assertEqual(len(posted), 1, f"the mint made {len(posted)} POSTs, want one")
        self.assertEqual(posted[0].get_method(), "POST", "the mint did not POST: " + posted[0].get_method())
        self.assertEqual(posted[0].full_url, "https://api.github.com/app/installations/77/access_tokens", "the mint POSTed to " + posted[0].full_url)
        auth = posted[0].get_header("Authorization") or ""
        self.assertTrue(auth.startswith("Bearer "), "the mint sent no Bearer token: " + auth[:20])
        parts = auth[len("Bearer "):].split(".")
        self.assertEqual(len(parts), 3, "the Bearer value is not a three-part JWT")

        def unb64(s):
            return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
        claims = json.loads(unb64(parts[1]))
        self.assertEqual(str(claims.get("iss")), "4242", "the JWT's iss is not the App's id: " + repr(claims.get("iss")))
        self.assertTrue(claims["iat"] <= fixed < claims["exp"] and claims["exp"] - claims["iat"] <= 600,
                        "the JWT's lifetime is not a window of at most ten minutes around the clock: " + repr(claims))
        signed_file, sig_file = os.path.join(self.t, "jwt-signed.txt"), os.path.join(self.t, "jwt-sig.bin")
        with open(signed_file, "wb") as f:
            f.write((parts[0] + "." + parts[1]).encode())
        with open(sig_file, "wb") as f:
            f.write(unb64(parts[2]))
        verify = subprocess.run(["openssl", "dgst", "-sha256", "-verify", pub, "-signature", sig_file, signed_file], capture_output=True, text=True)
        self.assertEqual(verify.returncode, 0, "the JWT's signature does not verify with the App key's public half: " + " ".join((verify.stdout + verify.stderr).split())[:160])
        seen = " ".join(" ".join(a) for a, _k in calls)
        self.assertNotIn(key_body, seen, "the PEM key's body went into an argv")
        self.assertNotIn("ghs_throwaway_mint", seen, "the token went into an argv")
        self.assertIn(key, seen, "the openssl sign call did not name the key's path")
        self.assertNotIn(key_body, out.getvalue(), "the PEM key's body was printed")
        self.assertNotIn("ghs_throwaway_mint", out.getvalue(), "the token was printed")

        def refused(request, *a, **k):
            raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, io.BytesIO(b"{}"))

        def timed_out(request, *a, **k):
            raise urllib.error.URLError(TimeoutError("timed out"))
        with unittest.mock.patch("urllib.request.urlopen", refused), unittest.mock.patch("time.time", lambda: fixed):
            with self.assertRaises(urllib.error.HTTPError, msg="a POST the App refused did not raise: the mint returned as if it had a token") as got:
                merge.mint_app_token(4242, 77, key)
            got.exception.close()  # the refused reply is a file-like object: close it, so no ResourceWarning
        with unittest.mock.patch("urllib.request.urlopen", timed_out), unittest.mock.patch("time.time", lambda: fixed):
            with self.assertRaises(urllib.error.URLError, msg="a POST that timed out did not raise: the mint returned as if it had a token"):
                merge.mint_app_token(4242, 77, key)


RUNS_CREATED = "2026-10-01T23:00:00Z"  # the createdAt of every run these cases read: the fake gh's default, which RunsViaApp.setUp also sets
# copy-of: merge/merge_host.py: a test pins the row shape on its own, so a change of the shape in Host.runs shows red here (RunsViaApp)
OLD_RUN_FIELDS = ("status", "conclusion", "name", "workflowDatabaseId", "databaseId", "createdAt", "event")  # what `gh run list --json` asked for: the row shape Host.runs keeps


def rest_runs_page(rows):
    """-> the JSON of one page of `GET repos/{repo}/actions/runs`. Each row is (name, status, conclusion, run id, workflow id). A run that has not
    concluded gives a conclusion of None, as REST does."""
    return json.dumps({"total_count": len(rows), "workflow_runs": [
        {"id": rid, "workflow_id": wf, "name": n, "status": st, "conclusion": c, "event": "pull_request", "created_at": RUNS_CREATED,
         "head_sha": sha_of(7), "head_branch": "feat"} for n, st, c, rid, wf in rows]})


def old_run_rows(rows):
    """-> the row dicts Host.runs must return for the same rows, as `gh run list` gave them: REST's names mapped to the old fields."""
    # copy-of: merge/merge_host.py: a test pins the row shape on its own, so a change of the shape in Host.runs shows red here (RunsViaApp)
    return [{"status": st, "conclusion": c, "name": n, "workflowDatabaseId": wf, "databaseId": rid, "createdAt": RUNS_CREATED, "event": "pull_request"}
            for n, st, c, rid, wf in rows]


class RunsViaApp(tm.Env):
    """Host.runs reads a head's workflow runs with `GET repos/{repo}/actions/runs` (head_sha, per_page 100) through Host.api, so the App's token carries
    the read when the App folder lists the repo (decision gh-api-budget), and `gh run list` is not called. The rows keep the old shape, an ignored name is
    dropped, and a head is read once. A refused App read is sent again as the owner, and a failed owner read is a Stop. The App's reply is a runs page
    (AppFixture.pages); the owner's is the fake gh's runs, which answer the REST route as well as `gh run list`."""
    set, calls, gh_host, gh_state = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.gh_state
    gh_api_argv = GhApiBudget.gh_api_argv

    def setUp(self):
        super().setUp()
        gh_case_setup(self)
        self.set(runs_created=RUNS_CREATED)  # the createdAt of the fake gh's REST rows and of its run list

    def app(self, repos=(APP_REPO,)):
        app = AppFixture(self, repos)
        app.write()
        app.start()
        return app

    def new_host(self, ignore=None):
        return self.gh_host(repo=APP_REPO, ignore=ignore)

    def runs_reads(self, sent):
        return [a for a in sent if route_rel(a) == "actions/runs"]

    def test_the_runs_read_is_a_rest_read_sent_with_the_app_token_and_no_run_list(self):
        app = self.app()
        app.pages["actions/runs"] = [rest_runs_page([("build", "completed", "success", 101, 5)])]
        sent = self.gh_api_argv(app=app)
        sha = sha_of(7)
        h = self.new_host()
        h.api("pulls/7/files")  # scope: the App is on, so an allowlisted read carries its token
        self.assertTrue(is_app_token(sent[-1].token), "scope: the App read of pulls/7/files was sent with " + repr(sent[-1].token))
        h.runs(sha)
        reads = self.runs_reads(sent)
        self.assertEqual(len(reads), 1, f"the head's runs were read {len(reads)} times through the REST route, want once")
        read = reads[0]
        self.assertTrue(is_app_token(read.token), "the runs read was sent with " + repr(read.token) + ", not the App token")
        self.assertIn(f"head_sha={sha}", read, "the runs read does not ask for the head: " + " ".join(read))
        self.assertIn("per_page=100", read, "the runs read does not ask for a page of 100: " + " ".join(read))
        self.assertIn("-X", read, "the runs read names no method: " + " ".join(read))
        self.assertEqual(read[read.index("-X") + 1], "GET", "the runs read is not a GET: " + " ".join(read))
        self.assertNotIn("run list", self.calls(), "the head's runs were read through gh run list: " + self.calls())

    def test_the_rows_keep_the_old_shape_an_ignored_name_is_dropped_and_a_head_is_read_once(self):
        app = self.app()
        page = [("build", "completed", "success", 101, 5), ("lint", "completed", "failure", 102, 6), ("docs", "completed", "success", 103, 7)]
        app.pages["actions/runs"] = [rest_runs_page(page)]
        sent = self.gh_api_argv(app=app)
        h = self.new_host(ignore={"docs": "a docs-only run that no required check reads"})
        sha = sha_of(7)
        rows = h.runs(sha)
        again = h.runs(sha)
        reads = self.runs_reads(sent)
        self.assertEqual(len(reads), 1, f"the head's runs were read {len(reads)} times, want once: the second call is the memo's")
        self.assertTrue(is_app_token(reads[0].token), "the runs read was sent with " + repr(reads[0].token) + ", not the App token")
        self.assertEqual(len(rows), 2, "the ignored run was not dropped, or a row went missing: " + repr(rows))
        self.assertEqual(set(rows[0]), set(OLD_RUN_FIELDS), "the rows do not have the old fields: " + repr(sorted(rows[0])))
        self.assertEqual(rows, old_run_rows(page[:2]), "the rows are not the old shape of the REST runs: " + repr(rows))
        self.assertEqual(again, rows, "the second call returned other rows than the first")

    def test_an_empty_page_and_a_page_of_a_hundred_come_back_whole(self):
        app = self.app()
        sent = self.gh_api_argv(app=app)
        sha = sha_of(7)
        full = [(f"job-{k}", "completed", "success", 1000 + k, 50) for k in range(100)]
        for label, page in (("empty", []), ("a hundred", full)):
            with self.subTest(page=label):
                app.pages["actions/runs"] = [rest_runs_page(page)]
                before = len(sent)
                rows = self.new_host().runs(sha)
                reads = self.runs_reads(sent[before:])
                self.assertEqual(len(reads), 1, f"the {label} page was read {len(reads)} times through REST, want once")
                self.assertTrue(is_app_token(reads[0].token), "the runs read was sent with " + repr(reads[0].token) + ", not the App token")
                self.assertEqual(len(rows), len(page), f"the {label} page returned {len(rows)} rows, want {len(page)}")
                self.assertEqual(rows, old_run_rows(page), f"the {label} page is not the old shape")

    def test_an_app_401_403_or_429_on_the_runs_read_is_sent_again_as_the_owner(self):
        app = self.app()
        sha = sha_of(7)
        self.set(sha_runs={sha: [("owner-build", "completed", "success", 201, 9)]})  # the owner's runs for this head, as the fake gh answers them
        sent = self.gh_api_argv(app=app)
        owner_rows = old_run_rows([("owner-build", "completed", "success", 201, 9)])
        for code in (401, 403, 429):
            with self.subTest(status=code):
                app.status = {"actions/runs": code}
                before, waits, buf = len(sent), len(self.paused), io.StringIO()
                try:
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                        rows = self.new_host().runs(sha)
                except Exception as e:  # the App's refusal must not stop the read: a failed case, with its cause
                    self.fail(f"the App's {code} stopped the runs read instead of sending it to the owner: {type(e).__name__}: {' '.join(str(e).split())[:160]}")
                reads = self.runs_reads(sent[before:])
                self.assertEqual([is_app_token(a.token) for a in reads], [True, False],
                                 f"an App {code} on the runs read was not sent again once, with no token: {[a.token for a in reads]}")
                self.assertEqual(rows, owner_rows, f"the owner's re-sent read after an App {code} did not return the owner's runs: {rows!r}")
                lines = printed_lines(buf)
                self.assertEqual(len(lines), 1, f"an App {code} on the runs read printed {len(lines)} lines, want one: {lines}")
                self.assertIn("actions/runs", lines[0], f"the line does not name the route: {lines[0]}")
                if code == 429:
                    self.assertEqual(self.paused[waits:], [], f"an App 429 waited before the owner's read went out: {self.paused[waits:]}")
        app.status = {}

    def test_a_failed_owner_read_of_the_runs_raises_stop_and_is_the_rest_read(self):
        self.set(runs_fail=NOT_FOUND)  # the fake gh fails each runs read with this reply, the REST route and `gh run list` alike
        sha = sha_of(7)
        sent = self.gh_api_argv(app=None)
        h = self.new_host()
        with self.assertRaises(merge.Stop):
            h.runs(sha)
        reads = self.runs_reads(sent)
        self.assertEqual(len(reads), 1, f"the failed runs read was not the REST read: {len(reads)} REST reads, and gh run list: {self.calls()!r}")
        self.assertIn(f"head_sha={sha}", reads[0], "the failed REST read does not ask for the head: " + " ".join(reads[0]))
        self.assertNotIn("run list", self.calls(), "the failed runs read went through gh run list: " + self.calls())


if __name__ == "__main__":
    unittest.main()
