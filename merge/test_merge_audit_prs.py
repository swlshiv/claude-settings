#!/usr/bin/env python3
"""Audit and status-label cases of the merge tool (decision merge-split-by-family): the classes that run `merge --audit-prs`, the PR type
labels and the status sweep, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_audit_prs.py
One class: python3 merge/test_merge_audit_prs.py AuditPrs

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. The two STATUS_WRITE_OPEN patches name
merge._ap, the audit family's module, where the sweep reads the gate. setUpModule stands in what test_merge's own setUpModule
stands in, so a case here cannot start `claude -p`.
Cost: the same process as test_merge.py, with its import-time setup.
"""
import calendar
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest
import unittest.mock
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_merge.py patches
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    REVIEW_PASS, RESET_CST, RESET_EPOCH, TYPE_DOCS, TYPE_PLUMBING, TYPE_SCREENS, cpu_wait, disk_floor, fix_verifier_line,
    gh_case_setup, install_model_guard, printed, put, record_text, review_comment, sh, sha_of,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


def route_count_line(text, route, count):
    """The line, among the last few output lines, that names `route` with its call count `count`. None when there is none."""
    tail = [l for l in text.splitlines() if l.strip()][-6:]
    return next((l for l in tail if route in l and re.search(rf"(?<!\d){count}(?!\d)", l)), None)

def tree_of(root):
    """-> {relative path: size} of every file under root, git's folder left out. A case compares the tree before and after a run."""
    found = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for f in filenames:
            p = os.path.join(dirpath, f)
            found[os.path.relpath(p, root)] = os.path.getsize(p)
    return found

class AuditPrs(tm.Env):
    """`merge --audit-prs`: one line per open pull request from the bulk open-PR list and one repo-wide comment read, then the calls of each route
    printed at the end. Runs through the fake gh, not PullsHost: PullsHost answers gh itself, bypassing Host.gh where the call count is taken, and its
    list reply has no Link header, so a 300-PR list would read as its first 100."""
    set, calls, gh_host = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def open_prs(self, n):
        return [(f"feat{k}", sha_of(k), "main", k) for k in range(1, n + 1)]

    def call_routes(self):
        """The route of each gh call the run made, in order: the second word of each call's line in the fake's log."""
        return [l.split()[1] for l in self.calls().splitlines() if l.strip()]

    def audit(self):
        """-> (exit code, output, routes, temp files made, checkout tree before, after) of one `merge --audit-prs`."""
        before = tree_of(self.co)
        with unittest.mock.patch.object(tempfile, "mkstemp", wraps=tempfile.mkstemp) as made:
            rc, out, err = self.run_args("--audit-prs", host=self.gh_host())
        return rc, out + err, self.call_routes(), made.call_count, before, tree_of(self.co)

    def test_three_hundred_open_prs_print_one_line_each_for_four_calls_or_fewer(self):
        self.set(open_prs=self.open_prs(300), issue_comments=[])
        rc, text, routes, _made, _before, _after = self.audit()
        lines = text.splitlines()
        printed = [k for k in range(1, 301) if len([l for l in lines if sha_of(k)[:9] in l]) == 1]
        self.assertEqual(len(printed), 300, f"the audit printed one line for {len(printed)} of 300 open pull requests (exit {rc}): {text[:200]}")
        self.assertLessEqual(len(routes), 4, f"the audit made {len(routes)} gh calls for 300 open pull requests, want 4 or fewer: {routes}")
        self.assertTrue(set(routes) <= {"pulls", "issues/comments"}, f"the audit read a route other than the open-PR list and the comments, a per-PR call: {routes}")
        self.assertEqual(routes.count("pulls"), 3, "the open-PR list of 300 is three pages of 100, one call each")
        self.assertEqual(routes.count("issues/comments"), 1, "the repo-wide comment read is one call")

    def test_the_audit_ends_with_the_calls_of_each_route(self):
        self.set(open_prs=self.open_prs(300), issue_comments=[])
        rc, text, routes, _made, _before, _after = self.audit()
        self.assertTrue(any(sha_of(k)[:9] in text for k in (1, 300)), f"the audit printed no PR line, so no count to print (exit {rc})")  # scope first
        self.assertIsNotNone(route_count_line(text, "pulls", routes.count("pulls")),
                             f"the last lines name no call count of {routes.count('pulls')} for the open-PR list: {text[-200:]}")
        self.assertIsNotNone(route_count_line(text, "issues/comments", routes.count("issues/comments")),
                             f"the last lines name no call count of {routes.count('issues/comments')} for the comment read: {text[-200:]}")

    def test_the_audit_writes_no_file_and_takes_no_temp_file(self):
        self.set(open_prs=self.open_prs(300), issue_comments=[])
        rc, text, _routes, made, before, after = self.audit()
        self.assertTrue(any(sha_of(k)[:9] in text for k in (1, 300)), f"the audit printed no PR line, so it did not run (exit {rc})")  # scope first
        self.assertEqual(made, 0, "the audit took a temp file (mkstemp), a write the cost case forbids")
        self.assertEqual(after, before, "the audit wrote into the checkout: " + str(sorted(set(after.items()) ^ set(before.items()))[:5]))

    def test_a_bulk_read_below_the_floor_stops_the_audit_and_names_the_count_and_reset(self):
        self.set(open_prs=self.open_prs(300), issue_comments=[], ratelimit={"remaining": 499, "limit": 5000, "reset": RESET_EPOCH})
        rc, text, routes, _made, _before, _after = self.audit()
        self.assertIn("499", text, f"the audit's refusal does not name the remaining count 499 (exit {rc}): {text[-200:]}")
        self.assertIn(RESET_CST, text, f"the audit's refusal does not name the reset time {RESET_CST}: {text[-200:]}")
        self.assertEqual(len(routes), 1, f"the audit read a page after the replies said the budget was under the floor: {routes}")

    def test_zero_open_prs_read_the_list_and_the_comments_only_and_print_their_counts(self):
        self.set(open_prs=[], issue_comments=[])
        rc, text, routes, _made, _before, _after = self.audit()
        self.assertIsNotNone(route_count_line(text, "pulls", 1), f"the empty audit names no call count of 1 for the open-PR list (exit {rc}): {text[-200:]}")
        self.assertIsNotNone(route_count_line(text, "issues/comments", 1), f"the empty audit names no call count of 1 for the comment read: {text[-200:]}")
        self.assertEqual(rc, 0, f"the empty audit did not run: {text[-200:]}")
        self.assertEqual(sorted(routes), ["issues/comments", "pulls"], f"the empty audit made other calls: {routes}")

    def test_a_newest_record_with_a_fix_verifier_and_no_round_lines_is_listed_and_does_not_crash(self):
        """A record whose only line before Net value is a Fix check parses with no rounds. The audit's round summary then read the last round of
        that empty list (merge.py audit_prs), and IndexError ended the run before it printed its line."""
        head = sha_of(1)
        body = record_text(n=1, head=head, rounds=(), fix=(fix_verifier_line("PASS", head=sha_of(9)),))
        parsed = merge.parse_review(body)
        self.assertIsNotNone(parsed, "fixture: parse_review refuses the record, so the audit never reaches its round summary")  # scope first
        self.assertEqual(parsed["rounds"], [], "fixture: the record holds round lines")
        self.set(open_prs=self.open_prs(1), issue_comments=[review_comment(1, 1, body)])
        try:
            rc, text, _routes, _made, _before, _after = self.audit()
        except Exception as err:
            self.fail(f"the audit raised {type(err).__name__} on a record with a Fix check and no round lines: {err}")
        self.assertEqual(rc, 0, f"the audit exited {rc} on a record with a Fix check and no round lines: {text[-200:]}")
        self.assertEqual(len([l for l in text.splitlines() if l.startswith("#1 ")]), 1, f"the audit printed no line for #1: {text[-200:]}")

    def test_a_newest_record_with_a_round_is_listed_with_its_round_and_verdict(self):
        """The control for the case above: a normal record with one passing round, on the head, is listed with that round and verdict."""
        head = sha_of(1)
        self.set(open_prs=self.open_prs(1), issue_comments=[review_comment(1, 1, record_text(n=1, head=head, rounds=REVIEW_PASS))])
        rc, text, _routes, _made, _before, _after = self.audit()
        line = printed(text, f"#1 feat1 {head[:9]}")
        self.assertTrue(line, f"the audit printed no line for #1 at its head (exit {rc}): {text[-200:]}")  # scope first
        self.assertIn("review: round 1 PASS (reviewer)", line, "the line does not name the newest record's round and verdict: " + line)

    def test_under_none_with_ready_checks_the_audit_reads_a_pass_that_does_not_say_they_ran_as_none(self):
        tm.put_base_config(self, json.dumps(dict(tm.CONFIG, merge=dict(tm.CONFIG["merge"], requiredChecks="none", readyChecks=["Unit tests"]))), takes_head=False)
        head = sha_of(1)
        for ran, word in ((False, "none"), (True, "pass")):
            with self.subTest(ran=ran):
                self.set(open_prs=self.open_prs(1), issue_comments=[tm.lint_comment(2, head, n=1, ready=ran)])
                rc, text, _routes, _made, _before, _after = self.audit()
                line = printed(text, f"#1 feat1 {head[:9]}")
                self.assertTrue(line, f"the audit printed no line for #1 (exit {rc}): {text[-200:]}")  # scope first
                self.assertIn(f"lint: {word}", line, line)
        with self.subTest(draft=True):  # a draft's PASS without the line: its ready rows run at --ready
            self.set(open_prs=self.open_prs(1), pr_extra={"1": {"draft": True}}, issue_comments=[tm.lint_comment(2, head, n=1)])
            rc, text, _routes, _made, _before, _after = self.audit()
            line = printed(text, f"#1 feat1 {head[:9]}")
            self.assertIn(" draft ", line, "premise: the fake did not list #1 as a draft: " + text[-200:])
            self.assertIn("lint: ready rows owed", line, line)

# ---- PR type labels. A type label comes from the changed paths: type:docs (a path merge.py's is_doc reads as a doc), type:screens (a path with a
# SCREEN_SUFFIXES suffix), type:plumbing (any other path). The label sync runs at `merge --ready` and `merge --confirm`; `--audit-prs --labels` prints them.
# Each case names the tool's output, never the code that builds it.

REPLACED_FLOOR = "2026-11-14T04:01:58Z"  # the commit date of REPLACED_MARKER's first appearance: a pointer read's `since` starts no earlier than this
ISSUE_URL = "https://api.github.com/repos/o/r/issues/%d"

class PrTypeRule(unittest.TestCase):
    """pr_types(paths): the type labels of one diff's paths. A rename's old path is not passed: the caller reads only its new path."""
    def types_of(self, paths):
        fn = getattr(merge, "pr_types", None)
        self.assertIsNotNone(fn, "merge.pr_types is not defined, so the type rule gives no types")
        return set(fn(paths))

    def test_docs_only_gives_type_docs(self):
        self.assertEqual(self.types_of(["docs/guide.md", "README.md"]), {TYPE_DOCS})

    def test_screens_only_gives_type_screens(self):
        self.assertEqual(self.types_of(["web/index.html", "app/Main.tsx"]), {TYPE_SCREENS})

    def test_docs_plus_html_gives_both_types(self):
        self.assertEqual(self.types_of(["docs/guide.md", "web/index.html"]), {TYPE_DOCS, TYPE_SCREENS})

    def test_test_only_and_code_paths_give_plumbing(self):
        self.assertEqual(self.types_of(["merge/test_merge.py", "merge/merge.py"]), {TYPE_PLUMBING})

    def test_an_empty_diff_gives_no_type(self):
        self.assertEqual(self.types_of([]), set())

def local_checkout_env(test):
    """The case runs as a local checkout: CLAUDE_CODE_REMOTE is stripped for the case (a cloud session answers the ready mark and the draft route
    with a refusal, and the label cases read the local route). The patch is undone at cleanup, so no other case sees the strip."""
    patch = unittest.mock.patch.dict(os.environ)
    patch.start()
    test.addCleanup(patch.stop)
    os.environ.pop("CLAUDE_CODE_REMOTE", None)

DOCS_AND_HTML_FILES = [{"filename": "docs/guide.md", "status": "added", "additions": 3}, {"filename": "web/index.html", "status": "added", "additions": 1}]
DOCS_ONLY_FILES = [{"filename": "docs/guide.md", "status": "added", "additions": 3}]

class TypeLabelSync(tm.Env):
    """The label sync of `merge --ready` and `merge --confirm`, through the fake gh: pull #7 and the files its diff holds (the case's pull_files). The
    tool sends one POST of the type labels the diff adds, one DELETE per stale type label, and never a hold or batch label."""
    set, calls, gh_host = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host

    def setUp(self):
        super().setUp()
        gh_case_setup(self)
        local_checkout_env(self)
        o = self.other  # the feat branch holds the same two files the seeded diff names, so a read of git and a read of the REST files agree
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        for path in ("docs/guide.md", "web/index.html"):
            os.makedirs(os.path.join(o, os.path.dirname(path)), exist_ok=True)
            put(os.path.join(o, path), "x\n")
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-qm", "docs and a screen")
        sh(o, "git", "push", "-q", "origin", "feat")
        sh(self.co, "git", "pull", "-q", "--ff-only")

    def labels_on(self, n=7):
        return sorted(json.loads(pathlib.Path(self.state, "state.json").read_text()).get("labels", {}).get(str(n), []))

    def label_calls(self, verb):
        return [l for l in self.calls().splitlines() if l.split(" ", 1)[0] == verb and "/labels" in l]

    def ready(self):
        self.set(pr_number=7, draft=True)  # --ready marks the draft through the fake's `gh pr ready` (FAKE_GH_PR), and the cases read the label sync alone
        return self.run_merge("7", "--ready", host=self.gh_host())

    def go(self):
        return self.run_merge("7", "--confirm", host=self.gh_host())

    def drop_the_html_on_feat(self):
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "rm", "-q", "web/index.html")
        sh(o, "git", "commit", "-qm", "drop the screen")
        sh(o, "git", "push", "-q", "origin", "feat")
        sh(self.co, "git", "pull", "-q", "--ff-only")

    def test_ready_adds_both_type_labels_in_one_post(self):
        self.set(pull_files=DOCS_AND_HTML_FILES)
        rc, out = self.ready()
        posts = self.label_calls("POST")
        self.assertEqual(len(posts), 1, f"the --ready sync sent {len(posts)} label POSTs, want one (exit {rc}): {out[-200:]}")  # scope first
        self.assertEqual(self.labels_on(), [TYPE_DOCS, TYPE_SCREENS], "--ready left other labels on #7 than the two types of a docs-plus-html diff")

    def test_confirm_after_the_html_is_dropped_removes_type_screens_with_one_delete(self):
        self.set(pull_files=DOCS_AND_HTML_FILES, labels={"7": [TYPE_DOCS, TYPE_SCREENS]})
        self.drop_the_html_on_feat()
        self.set(pull_files=DOCS_ONLY_FILES)
        rc, out = self.go()
        self.assertIn("PUT pulls/7/merge", self.calls(), f"the --confirm did not reach the merge (exit {rc}): {out[-200:]}")  # scope first
        deletes = self.label_calls("DELETE")
        self.assertEqual(len(deletes), 1, f"the --confirm sync sent {len(deletes)} label DELETEs, want one, for {TYPE_SCREENS}: {deletes}")
        self.assertTrue(urllib.parse.unquote(deletes[0]).endswith(TYPE_SCREENS), f"the one DELETE names no {TYPE_SCREENS}: {deletes[0]}")
        self.assertEqual(self.labels_on(), [TYPE_DOCS], "--confirm did not leave the docs type on #7 alone")

    def test_a_second_run_with_no_change_writes_no_label(self):
        self.set(pull_files=DOCS_AND_HTML_FILES)
        self.ready()
        self.assertEqual(len(self.label_calls("POST")), 1, "the first --ready wrote no label POST, so the second run's silence proves nothing")  # scope first
        pathlib.Path(self.state, "calls.log").unlink()
        self.ready()
        self.assertEqual(self.label_calls("POST") + self.label_calls("DELETE"), [], "a second run with no change wrote a label: " + self.calls())

    def test_a_refused_label_write_prints_one_unknown_line_and_the_merge_still_proceeds(self):
        self.set(pull_files=DOCS_AND_HTML_FILES, labels_fail="HTTP 422: Validation Failed: the label is not valid")
        rc, out = self.go()
        self.assertIn("PUT pulls/7/merge", self.calls(), f"the merge stopped at the refused label write (exit {rc}): {out[-200:]}")  # scope first
        unknown = [l for l in out.splitlines() if "UNKNOWN" in l and "label" in l.lower()]
        self.assertEqual(len(unknown), 1, f"want one UNKNOWN line that names the refused label write, got {len(unknown)}: {out[-300:]}")

    def test_the_sync_never_adds_or_removes_a_hold_or_batch_label(self):
        held = [*merge.PR_HOLD_LABELS, merge.PR_BATCH_LABEL]
        self.set(pull_files=DOCS_ONLY_FILES, labels={"7": [*held, TYPE_SCREENS]})  # type:screens is stale on a docs-only diff, so the sync must remove it
        rc, out = self.go()
        deletes = [urllib.parse.unquote(l) for l in self.label_calls("DELETE")]
        self.assertTrue(any(l.endswith(TYPE_SCREENS) for l in deletes), f"the sync removed no stale type label (exit {rc}): {deletes}")  # scope first
        touched = [l for l in self.calls().splitlines() if "/labels" in l and any(name in urllib.parse.unquote(l) for name in held)]
        self.assertEqual(touched, [], "the sync wrote a hold or batch label: " + "; ".join(touched))
        self.assertTrue(set(held) <= set(self.labels_on()), f"a hold or batch label was lost from #7: {self.labels_on()}")

    def test_a_renamed_doc_counts_only_its_new_path(self):
        self.set(pull_files=[{"filename": "lib/new.py", "status": "renamed", "previous_filename": "docs/old.md", "additions": 0}])
        self.ready()
        self.assertEqual(len(self.label_calls("POST")), 1, "the rename's sync sent no label POST, so its labels are unread")  # scope first
        self.assertEqual(self.labels_on(), [TYPE_PLUMBING], "a rename counted its old path, or its new path got no plumbing type")

    def test_an_empty_diff_writes_no_label(self):
        self.set(pull_files=[])
        rc, out = self.ready()
        self.assertEqual(rc, 0, f"the --ready on an empty diff failed: {out[-200:]}")  # scope first
        self.assertEqual(self.label_calls("POST") + self.label_calls("DELETE"), [], "an empty diff wrote a label: " + self.calls())

class AuditTypeLabels(tm.Env):
    """`merge --audit-prs --labels`, a dry run: each open and closed pull request's type labels, diffed from its own base.sha...head.sha. For a closed pull
    request that is not merged, the state line reads `replaced` only when a REPLACED_MARKER pointer comment names it, else `no ruling`. Every gh call is a
    GET, the comment read starts no earlier than the marker's commit, and the checkout's work tree stays clean."""
    set, calls, gh_host = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host

    def setUp(self):
        super().setUp()
        gh_case_setup(self)
        local_checkout_env(self)

    def seed(self):
        """Five pull requests on five lane branches of origin, all from one main commit: #8 a doc, #9 a screen, #10 closed by a reply that lacks the
        marker, #11 closed with the marker, #12 merged (its head is a real commit, so base...head is not empty). -> {number: head sha}."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        base = sh(o, "git", "rev-parse", "origin/main")
        heads = {}
        for n, path in ((8, "docs/guide.md"), (9, "web/index.html"), (10, "lib/plain.py"), (11, "lib/marked.py"), (12, "docs/done.md")):
            branch = f"lane-{n}"
            sh(o, "git", "checkout", "-q", "-B", branch, base)
            os.makedirs(os.path.join(o, os.path.dirname(path)), exist_ok=True)
            put(os.path.join(o, path), "x\n")
            sh(o, "git", "add", "-A")
            sh(o, "git", "commit", "-qm", f"lane {n}")
            heads[n] = sh(o, "git", "rev-parse", "HEAD")
            sh(o, "git", "push", "-q", "origin", branch)
        rows = [[f"lane-{n}", heads[n], "main", n] for n in heads]
        extra = {str(n): {"base_sha": base} for n in heads}
        extra["10"].update(state="closed")
        extra["11"].update(state="closed")
        extra["12"].update(state="closed", merged=True)
        comments = [
            {"body": "Replaced by #9, which carries this work.", "issue_url": ISSUE_URL % 10, "created_at": "2026-11-14T04:00:00Z"},
            {"body": merge.REPLACED_MARKER + "\nReplaced by #9, which carries this work.", "issue_url": ISSUE_URL % 11, "created_at": "2026-11-14T04:02:00Z"},
        ]
        self.set(open_prs=rows, pr_extra=extra, issue_comments=comments, list_all_states=True, comments_since_filter=True)
        return heads

    def audit(self):
        """-> (exit code, output, the checkout's git status before, after)."""
        before = sh(self.co, "git", "status", "--porcelain")
        rc, out, err = self.run_args("--audit-prs", "--labels", host=self.gh_host())
        return rc, out + err, before, sh(self.co, "git", "status", "--porcelain")

    def test_each_pull_request_prints_the_type_labels_of_its_own_diff(self):
        heads = self.seed()
        rc, text, _before, _after = self.audit()
        for n, want in ((8, {TYPE_DOCS}), (9, {TYPE_SCREENS}), (10, {TYPE_PLUMBING}), (11, {TYPE_PLUMBING}), (12, {TYPE_DOCS})):
            lines = [l for l in text.splitlines() if heads[n][:9] in l]
            self.assertEqual(len(lines), 1, f"#{n} printed {len(lines)} lines, want one (exit {rc}): {text[-200:]}")  # scope first
            for label in (TYPE_DOCS, TYPE_SCREENS, TYPE_PLUMBING):
                self.assertEqual(label in lines[0], label in want, f"#{n} line has the wrong type labels for {label}: {lines[0]}")

    def test_only_a_closed_pull_request_with_a_marker_reply_reads_replaced(self):
        heads = self.seed()
        rc, text, _before, _after = self.audit()
        lines = {n: [l for l in text.splitlines() if heads[n][:9] in l] for n in heads}
        self.assertTrue(all(len(v) == 1 for v in lines.values()), f"the audit did not print one line per pull request (exit {rc}): {text[-300:]}")  # scope first
        self.assertIn("no ruling", lines[10][0], f"#10 is closed by a reply without the marker, and its line names no ruling: {lines[10][0]}")
        self.assertIn("replaced", lines[11][0], f"#11 is closed with the marker, and its line does not read replaced: {lines[11][0]}")
        self.assertNotIn("no ruling", lines[11][0], f"#11 carries the marker and its line still reads no ruling: {lines[11][0]}")
        for n in (8, 9, 12):
            self.assertNotIn("no ruling", lines[n][0], f"#{n} is not a closed unmerged pull request, yet its line reads no ruling: {lines[n][0]}")
        self.assertNotIn("replaced", lines[12][0], f"#12 is merged, yet its line reads replaced: {lines[12][0]}")

    def test_every_call_is_a_get_and_the_comment_read_starts_no_earlier_than_the_marker_commit(self):
        self.seed()
        self.audit()
        lines = self.calls().splitlines()
        self.assertTrue(lines, "the audit made no gh call: --labels is refused, or the audit reads nothing")  # scope first
        writes = [l for l in lines if l.split(" ", 1)[0] in ("POST", "PUT", "PATCH", "DELETE")]
        self.assertEqual(writes, [], "the audit sent a write call: " + "; ".join(writes))
        reads = [l for l in lines if l.startswith("GET issues/comments")]
        self.assertTrue(reads, "the audit read no comment, so no pointer can name a pull request: " + self.calls())
        since = re.search(r"since=(\S+)", reads[0])
        self.assertIsNotNone(since, "the comment read carries no since bound: " + reads[0])
        self.assertGreaterEqual(since.group(1), REPLACED_FLOOR, "the comment read starts before the commit that added REPLACED_MARKER: " + reads[0])

    def test_the_audit_leaves_the_checkout_clean(self):
        heads = self.seed()
        rc, text, before, after = self.audit()
        self.assertTrue(any(heads[8][:9] in l for l in text.splitlines()), f"the audit printed no line for #8 (exit {rc}): {text[-200:]}")  # scope first
        self.assertEqual(before, "", "the checkout is not clean before the audit")
        self.assertEqual(after, "", f"the audit left the checkout dirty: {after}")

    def test_zero_pull_requests_print_no_type_label(self):
        self.set(open_prs=[], issue_comments=[], list_all_states=True, comments_since_filter=True)
        rc, text, _before, _after = self.audit()
        self.assertEqual(rc, 0, f"the audit of no pull requests failed: {text[-200:]}")  # scope first
        self.assertNotIn("type:", text, "the audit of no pull requests printed a type label")

    def test_a_renamed_doc_into_code_lists_plumbing_and_no_doc_type(self):
        # The sync counts a rename's new path only (decision `pr-ledger`). The dry run must count the same, so the old doc path adds no type:docs.
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        base = sh(o, "git", "rev-parse", "origin/main")
        sh(o, "git", "checkout", "-q", "-B", "lane-13", base)
        os.makedirs(os.path.join(o, "docs"), exist_ok=True)
        put(os.path.join(o, "docs/a.md"), "x\n")
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-qm", "a doc the next commit moves")
        base_sha = sh(o, "git", "rev-parse", "HEAD")  # the doc is in the base, so the next commit's move is a rename, not an add
        os.makedirs(os.path.join(o, "lib"), exist_ok=True)
        sh(o, "git", "mv", "docs/a.md", "lib/a.py")
        sh(o, "git", "commit", "-qm", "rename the doc to code")
        head = sh(o, "git", "rev-parse", "HEAD")
        sh(o, "git", "push", "-q", "origin", "lane-13")
        self.set(open_prs=[["lane-13", head, "main", 13]], pr_extra={"13": {"base_sha": base_sha}}, list_all_states=True, comments_since_filter=True)
        rc, text, _before, _after = self.audit()
        lines = [l for l in text.splitlines() if head[:9] in l]
        self.assertEqual(len(lines), 1, f"#13 printed {len(lines)} lines, want one (exit {rc}): {text[-200:]}")  # scope first
        self.assertEqual(lines[0].split("; types: ", 1)[-1], TYPE_PLUMBING, f"the dry run counted the rename's old doc path, want plumbing only: {lines[0]}")

STATUS_NOW = calendar.timegm((2026, 12, 2, 0, 0, 0))  # the status cases' clock: a fixed epoch, so no case reads the real date or zone (P5)
STATUS_DAY = 86400
SPEC_STATUS_LABELS = ("status:wrapped", "status:superseded", "status:dead-end", "status:unknown")  # decision pr-ledger, `### Status labels`

def label_names(x):
    """-> the set of label names in `x`: None, one name, or a list or tuple of names (the add and the remove of a pure rule)."""
    if x is None:
        return set()
    return {x} if isinstance(x, str) else set(x)

class PrStatusRule(unittest.TestCase):
    """pr_status(state, merged, pointer, waits, labels) -> (add, remove, why, judge): the one rule of the status labels (decision pr-ledger,
    `### Status labels`). state is draft, open or closed; merged is a bool. The sweep reads the pointers (the AuditStatusLabels cases), so these
    cases pass pointer None: a closed pull request with no pointer reads status:unknown. The rule takes no head age."""
    def rule(self, state, merged=False, waits=None, labels=()):
        fn = getattr(merge, "pr_status", None)
        self.assertIsNotNone(fn, "merge.pr_status is not defined, so the status rule decides no label for any pull request")
        out = fn(state, merged, None, waits, list(labels))
        self.assertEqual(len(out), 4, f"pr_status gives {len(out)} values, want (add, remove, why, judge): {out!r}")
        add, remove, _why, judge = out
        return label_names(add), label_names(remove), judge

    def test_a_merged_pull_request_gets_no_status_label(self):
        add, _remove, _judge = self.rule("closed", merged=True)
        self.assertEqual(add, set(), "a merged pull request was given a status label")

    def test_a_closed_pull_request_with_no_pointer_gets_status_unknown(self):
        add, _remove, _judge = self.rule("closed")
        self.assertEqual(add, {"status:unknown"}, "a closed, unmerged pull request with no pointer did not read status:unknown")

    def test_an_open_ready_pull_request_wants_no_status_label(self):
        add, remove, _judge = self.rule("open")
        self.assertEqual((add, remove), (set(), set()), "an open ready pull request with no status label was given a change")

    def test_an_open_ready_pull_request_loses_its_status_label(self):
        add, remove, _judge = self.rule("open", labels=["status:unknown"])
        self.assertEqual(remove, {"status:unknown"}, "an open pull request kept its status label")
        self.assertEqual(add, set(), "an open ready pull request was given a status label")

    def test_an_open_draft_with_a_waits_line_is_left_alone(self):
        add, remove, _judge = self.rule("draft", waits="debt:merge-flake")
        self.assertEqual((add, remove), (set(), set()), "a draft with a Waits on: line was given a change")

    def test_a_draft_with_no_waits_line_gets_no_label_and_no_judge(self):
        add, remove, judge = self.rule("draft")
        self.assertEqual((add, remove), (set(), set()), "a draft with no Waits on: line was given a label change")
        self.assertFalse(judge, "a draft with no Waits on: line is judged, so a person is asked to read it")

    def test_a_hand_set_parked_draft_is_never_given_a_change(self):
        add, remove, _judge = self.rule("draft", labels=["parked"])
        self.assertEqual((add, remove), (set(), set()), "a hand-set parked draft was given a label change")

    def test_a_closed_pull_request_with_a_hold_label_is_judged_and_keeps_the_label(self):
        for label in ("held", "parked", "replaced"):
            with self.subTest(label=label):
                _add, remove, judge = self.rule("closed", labels=[label])
                self.assertTrue(judge, f"a closed pull request carrying {label} is not flagged for a person to read")
                self.assertNotIn(label, remove, f"a closed pull request lost its {label} label")

    def test_an_open_pull_request_never_loses_a_hold_label(self):
        for label in ("held", "replaced"):
            with self.subTest(label=label):
                _add, remove, _judge = self.rule("open", labels=[label, "status:unknown"])
                self.assertNotIn(label, remove, f"an open pull request lost its {label} label")
                self.assertEqual(remove, {"status:unknown"}, f"with {label} on it, the open pull request's status label was not the only removal")

    def test_the_rule_names_only_status_labels(self):
        import itertools
        allowed = set(SPEC_STATUS_LABELS)
        cases = itertools.product(("draft", "open", "closed"), (False, True), (None, "debt:merge-flake"),
                                  ((), ("held",), ("parked",), ("replaced",), ("status:unknown",), ("type:docs",)))
        for state, merged, waits, labels in cases:
            if merged and state != "closed":
                continue
            with self.subTest(state=state, merged=merged, waits=waits, labels=labels):
                add, remove, _judge = self.rule(state, merged, waits, labels)
                extra = (add | remove) - allowed
                self.assertEqual(extra, set(), f"the rule names {sorted(extra)} for {state}, merged={merged}, waits={waits}, labels={labels}")

    def test_the_four_status_labels_are_the_spec_names_and_hold_nothing(self):
        got = getattr(merge, "STATUS_LABELS", None)
        self.assertIsNotNone(got, "merge.STATUS_LABELS is not defined")
        self.assertEqual(tuple(got), SPEC_STATUS_LABELS, "merge.STATUS_LABELS is not the spec's four names, in the spec's order")
        self.assertEqual(set(got) & set(merge.PR_HOLD_LABELS), set(), "a status label is a hold label")

    def test_control_the_hold_labels_are_held_parked_and_replaced(self):  # a control: the status cases stand beside it, and the hold set must not grow
        self.assertEqual(tuple(merge.PR_HOLD_LABELS), ("held", "parked", "replaced"), "the hold labels changed, so the status rule's holds are no longer the ones the ledger reads")

    def test_stale_days_is_gone_from_merge(self):
        self.assertFalse(hasattr(merge, "STALE_DAYS"), "merge.STALE_DAYS is still defined, so the rule still has an idle age to park a draft by")

    def test_control_the_status_floor_is_the_spec_value(self):  # control: the sweep's floor is the same with no head age in the rule
        since = getattr(merge, "STATUS_SINCE", None)
        self.assertIsNotNone(since, "merge.STATUS_SINCE is not defined")
        self.assertTrue(str(since).startswith("2026-11-14"), f"merge.STATUS_SINCE is {since!r}, want the sweep's default floor, 2026-11-14")

STATUS_ROW = re.compile(r"; status: (?P<status>\S+) \((?P<why>[^;]*)\); waits: (?P<waits>[^;\s]+)")  # the status and waits of a sweep row, read as fragments
STATUS_INSIDE, STATUS_OUTSIDE = "2026-11-20T00:00:00Z", "2026-10-05T00:00:00Z"  # a pull request's created and updated times inside the default floor, and before it
FRESH_UPDATED = "2026-12-01T12:00:00Z"  # updated after the --since day: the --since case reads comments only when a pull request was updated after that day
PRE_FLOOR = "2026-11-05T04:00:00Z"  # a comment before the default floor (STATUS_SINCE), so the comment read of the default sweep does not return it

def pointer_comment(n, body, created):
    """A comment on pull request n, as issues/comments lists it (issue_url names the pull request)."""
    return {"body": body, "issue_url": ISSUE_URL % n, "created_at": created}

class StatusEnv(tm.Env):
    """The fake gh of the status sweep: a pinned clock, and the pull requests of seed_status, each on its own lane branch and refs/pull/N/head of origin.
    No test lives here. A commit's dates are whole days before STATUS_NOW."""
    set, calls, gh_host = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host

    def setUp(self):
        super().setUp()
        gh_case_setup(self)
        local_checkout_env(self)
        self.now = STATUS_NOW  # the sweep's Host.now: a fixed epoch, never the real clock (P5)

    def lane(self, n, days_ago, base):
        """Commit lane N on origin: one commit on `base` whose author and committer dates are `days_ago` days before STATUS_NOW, pushed as lane-N and as
        refs/pull/N/head. -> its sha."""
        o = self.other
        when = f"@{STATUS_NOW - days_ago * STATUS_DAY} +0000"
        sh(o, "git", "checkout", "-q", "-B", f"lane-{n}", base)
        put(os.path.join(o, "lane", f"{n}.txt"), "x\n")
        sh(o, "git", "add", "-A")
        with unittest.mock.patch.dict(os.environ, {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}):
            sh(o, "git", "commit", "-qm", f"lane {n}")
        head = sh(o, "git", "rev-parse", "HEAD")
        sh(o, "git", "push", "-q", "origin", f"lane-{n}", f"{head}:refs/pull/{n}/head")
        return head

    def seed_status(self, labels=None):
        """The status fixture, one case per number (its head's age in days in brackets):
        #8 closed, a `Replaced by #9` reply with no marker (5); #9 closed, `Merged in #7 as` (the close_members_after_merge text) (5); #10 closed, `Dead end:` (5);
        #11 closed, the marker form of `Replaced by #9` (5); #12 merged (5); #13 draft, no Waits on: line, its head 20 days old, updated after the --since day;
        #14 draft, a `Waits on: debt:merge-flake` line (2); #15 ready (2); #16 closed, a `Replaced by #9` then a later `Dead end:` (5); #17 closed, a `Replaced by #9`
        reply (5), held by default; #18 closed, every time before the default floor (58); #19 closed, a `Dead end:` with no reason, so no pointer (5); #20 draft, no Waits on: line (2).
        Every pull request but #18 is created and updated inside the default floor. -> {number: head sha}. `labels` replaces the default label seed."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        base = sh(o, "git", "rev-parse", "origin/main")
        ages = {8: 5, 9: 5, 10: 5, 11: 5, 12: 5, 13: 20, 14: 2, 15: 2, 16: 5, 17: 5, 18: 58, 19: 5, 20: 2}
        heads = {n: self.lane(n, days, base) for n, days in ages.items()}
        rows = [[f"lane-{n}", heads[n], "main", n] for n in ages]
        extra = {str(n): {"base_sha": base, "created_at": STATUS_INSIDE, "updated_at": STATUS_INSIDE} for n in ages}
        for n in (8, 9, 10, 11, 16, 17, 18, 19):
            extra[str(n)]["state"] = "closed"
        extra["12"].update(state="closed", merged=True)
        for n in (13, 14, 20):
            extra[str(n)]["draft"] = True
        extra["13"]["updated_at"] = FRESH_UPDATED
        extra["18"].update(created_at=STATUS_OUTSIDE, updated_at=STATUS_OUTSIDE)
        comments = [
            pointer_comment(8, "Replaced by #9, which carries this work. This PR is closed and its branch stays.", "2026-11-20T04:00:00Z"),
            pointer_comment(9, "Merged in #7 as 1a2b3c4d5. This PR's work is on the base through #7. Its branch stays.", "2026-11-21T04:00:00Z"),
            pointer_comment(10, "Dead end: the batch rejected this design.", "2026-11-22T04:00:00Z"),
            pointer_comment(11, merge.REPLACED_MARKER + "\nReplaced by #9, which carries this work.", "2026-11-22T05:00:00Z"),
            pointer_comment(14, "Waits on: debt:merge-flake", "2026-11-28T04:00:00Z"),
            pointer_comment(16, "Replaced by #9, which carries this work.", "2026-11-23T04:00:00Z"),
            pointer_comment(16, "Dead end: the second try was dropped.", "2026-11-24T04:00:00Z"),
            pointer_comment(17, "Replaced by #9, which carries this work.", "2026-11-25T04:00:00Z"),
            pointer_comment(19, "Dead end:   ", "2026-11-25T05:00:00Z"),
        ]
        self.set(open_prs=rows, pr_extra=extra, issue_comments=comments, list_all_states=True, comments_since_filter=True,
                 labels=labels if labels is not None else {"17": ["held"]})
        return heads

    def add_status_pr(self, n, days_ago, draft=False, closed=False, created=STATUS_INSIDE, labels=(), comments=()):
        """Add pull request n to the fixture after seed_status: its lane `days_ago` days before STATUS_NOW, created at `created` and updated inside the default floor,
        a draft or closed as asked (a closed one closes inside the floor), with `labels` on it and `comments` ((body, created) pairs) on it. The fake's state is read
        and written back, so the pull requests seed_status set stay as they are. -> its head sha."""
        base = sh(self.other, "git", "rev-parse", "origin/main")
        head = self.lane(n, days_ago, base)
        s = json.loads(pathlib.Path(self.state, "state.json").read_text())
        extra = {"base_sha": base, "created_at": created, "updated_at": STATUS_INSIDE}
        if draft:
            extra["draft"] = True
        if closed:
            extra.update(state="closed", closed_at=STATUS_INSIDE)
        s["open_prs"].append([f"lane-{n}", head, "main", n])
        s["pr_extra"][str(n)] = extra
        s["labels"][str(n)] = list(labels)
        s["issue_comments"] = s["issue_comments"] + [pointer_comment(n, body, when) for body, when in comments]
        self.set(open_prs=s["open_prs"], pr_extra=s["pr_extra"], labels=s["labels"], issue_comments=s["issue_comments"])
        return head

    def sweep(self, *flags):
        """-> (exit code, output, the git calls the sweep made, each as its argument tuple): `merge --audit-prs --labels --status` with `flags`."""
        made = []
        real = merge.git
        def counting(cwd, *a, **k):
            made.append(a)
            return real(cwd, *a, **k)
        with unittest.mock.patch.object(merge, "git", counting):
            rc, out, err = self.run_args("--audit-prs", "--labels", "--status", *flags, host=self.gh_host())
        return rc, out + err, made

    def sweep_text(self, *flags):
        """-> (output, git calls) of a sweep that exits 0. On a main without the flag argparse exits 2, which this case reads as the failure."""
        rc, text, made = self.sweep(*flags)
        self.assertEqual(rc, 0, f"`merge --audit-prs --labels --status {' '.join(flags)}` exits {rc}, want 0 (exit 2 is argparse refusing a flag this main does not know): {text[-300:]}")
        return text, made

    def row_of(self, text, n):
        """-> the one line of pull request n. Scope first: a pull request with no row cannot be read."""
        lines = [l for l in text.splitlines() if l.startswith(f"#{n} ")]
        self.assertEqual(len(lines), 1, f"#{n} printed {len(lines)} lines, want one: {text[-300:]}")
        return lines[0]

    def fields_of(self, text, n):
        """-> (status, waits) of the row of #n, read by STATUS_ROW."""
        line = self.row_of(text, n)
        m = STATUS_ROW.search(line)
        self.assertIsNotNone(m, f"#{n}'s row has no `; status: ...; waits: ...` part: {line}")
        return m.group("status"), m.group("waits")

    def writes(self):
        """-> the write calls gh made since the case started (POST, PUT, PATCH, DELETE), each as its call-log line."""
        return [l for l in self.calls().splitlines() if l.split(" ", 1)[0] in ("POST", "PUT", "PATCH", "DELETE")]

    def comment_reads(self):
        return [l for l in self.calls().splitlines() if l.startswith("GET issues/comments")]

class AuditStatusLabels(StatusEnv):
    """`merge --audit-prs --labels --status`, the dry run of the status labels (decision pr-ledger, `### Status labels`): one row per pull request inside the
    date floor, `#n ...; status: <label|none> (why); waits: <item|none>`, with `; JUDGE: <reason>` where a person must read it. It sends no write, runs no
    per-pull-request git diff, no for-each-ref and no pull-head fetch, and reads the comments since the floor (STATUS_SINCE; --since sets it).
    A row is read by its fragments (STATUS_ROW), so the text before `; status:` is not pinned."""

    def test_control_the_plain_labels_dry_run_still_prints_a_line_per_pull_request(self):  # a control: the baseline the status rows stand beside
        self.seed_status()
        rc, out, err = self.run_args("--audit-prs", "--labels", host=self.gh_host())
        self.assertEqual(rc, 0, f"the plain --labels dry run exits {rc}: {out + err}")  # scope first
        for n in (8, 9, 12, 13, 18):
            self.assertEqual(len([l for l in out.splitlines() if l.startswith(f"#{n} ")]), 1, f"the plain dry run prints no one line for #{n}: {out[-300:]}")

    def test_a_closed_pull_request_reads_the_status_its_pointer_names(self):
        text, _made = self.sweep_text_after_seed()
        for n, want in ((8, "status:superseded"), (9, "status:wrapped"), (10, "status:dead-end"), (11, "status:superseded"), (19, "status:unknown")):
            with self.subTest(n=n):
                status, _waits = self.fields_of(text, n)
                self.assertEqual(status, want, f"#{n} reads {status}, want {want}")

    def test_the_newest_pointer_wins(self):
        text, _made = self.sweep_text_after_seed()
        status, _waits = self.fields_of(text, 16)
        self.assertEqual(status, "status:dead-end", f"#16 has a Replaced by pointer, then a later Dead end pointer, and reads {status}, not the newest")

    def test_a_merged_pull_request_reads_no_status(self):
        text, _made = self.sweep_text_after_seed()
        self.assertEqual(self.fields_of(text, 12)[0], "none", "a merged pull request reads a status label")

    def test_a_draft_with_no_waits_line_reads_no_status_no_judge_and_says_why(self):
        text, _made = self.sweep_text_after_seed()
        for n in (13, 20):
            with self.subTest(n=n):
                self.assertEqual(self.fields_of(text, n), ("none", "none"), f"#{n} is a draft with no Waits on: line, and its row reads a status or an item: {self.row_of(text, n)}")
                self.assertIn("no Waits on: line", self.row_of(text, n), f"#{n} is a draft with no Waits on: line, and its row does not give that as the reason: {self.row_of(text, n)}")
                self.assertNotIn("; JUDGE: ", self.row_of(text, n), f"#{n} has no status to set, and its row is flagged for a person to read: {self.row_of(text, n)}")

    def test_a_draft_with_a_waits_line_names_its_item_and_is_not_judged(self):
        text, _made = self.sweep_text_after_seed()
        self.assertEqual(self.fields_of(text, 14), ("none", "debt:merge-flake"), f"#14 waits on debt:merge-flake, and its row says otherwise: {self.row_of(text, 14)}")
        self.assertNotIn("; JUDGE: ", self.row_of(text, 14), f"#14 waits on an item, so its row is flagged: {self.row_of(text, 14)}")

    def test_an_open_ready_pull_request_reads_no_status_and_no_judge(self):
        text, _made = self.sweep_text_after_seed()
        self.assertEqual(self.fields_of(text, 15), ("none", "none"), f"#15 is ready with no status label, and its row says otherwise: {self.row_of(text, 15)}")
        self.assertNotIn("; JUDGE: ", self.row_of(text, 15), f"#15 is ready, and its row is flagged: {self.row_of(text, 15)}")

    def test_a_closed_pull_request_with_a_hold_label_is_judged(self):
        text, _made = self.sweep_text_after_seed()
        self.assertEqual(self.fields_of(text, 17)[0], "status:superseded", f"#17 is closed with a Replaced by pointer: {self.row_of(text, 17)}")
        self.assertIn("; JUDGE: ", self.row_of(text, 17), f"#17 is closed and carries held, and its row is not flagged: {self.row_of(text, 17)}")

    def test_each_row_carries_its_status_and_waits_and_no_head_age(self):
        text, _made = self.sweep_text_after_seed()
        self.assertEqual(self.fields_of(text, 8), ("status:superseded", "none"), f"#8's row does not read status and waits in that form: {self.row_of(text, 8)}")
        self.assertIsNone(re.search(r"; head (\d+d|unread)", self.row_of(text, 8)), f"#8's row still carries a head age: {self.row_of(text, 8)}")

    def test_a_pull_request_with_every_time_before_the_floor_gets_no_row(self):
        text, _made = self.sweep_text_after_seed()
        self.row_of(text, 8)  # scope first: a pull request inside the floor has its row
        self.assertEqual([l for l in text.splitlines() if l.startswith("#18 ")], [], "#18 is closed with every time before the default floor, yet it has a row")

    def test_the_comment_read_starts_at_the_status_floor(self):
        self.sweep_text_after_seed()
        reads = self.comment_reads()
        self.assertTrue(reads, "the sweep read no comment, so no pointer can name a pull request: " + self.calls())  # scope first
        since = re.search(r"since=(\S+)", reads[0])
        self.assertIsNotNone(since, "the comment read carries no since bound: " + reads[0])
        self.assertGreaterEqual(since.group(1), "2026-11-14", "the comment read starts before the default floor: " + reads[0])

    def test_since_moves_the_comment_read_floor(self):
        self.sweep_text_after_seed("--since", "2026-12-01")
        reads = self.comment_reads()
        self.assertTrue(reads, "the sweep read no comment with --since: " + self.calls())  # scope first
        since = re.search(r"since=(\S+)", reads[0])
        self.assertIsNotNone(since, "the comment read carries no since bound: " + reads[0])
        self.assertTrue(since.group(1).startswith("2026-12-01"), f"--since 2026-12-01 left the comment read at {since.group(1)}")

    def test_a_dry_run_sends_no_write(self):
        self.sweep_text_after_seed()
        self.assertTrue(self.calls(), "the dry run made no gh call, so no write can be read")  # scope first
        self.assertEqual(self.writes(), [], "the dry run sent a write call: " + "; ".join(self.writes()))

    def test_a_dry_run_runs_no_per_pull_request_diff_no_for_each_ref_and_no_pull_head_fetch(self):
        text, made = self.sweep_text_after_seed()
        self.row_of(text, 8)  # scope first: the sweep printed #8's row
        with self.subTest(call="diff"):
            self.assertEqual([a for a in made if a[:1] == ("diff",)], [], "the status sweep runs a git diff for a pull request")
        with self.subTest(call="for-each-ref"):
            self.assertEqual([a for a in made if a[:1] == ("for-each-ref",)], [], "the dry run runs a git for-each-ref, which reads every head's date")
        with self.subTest(call="fetch"):
            self.assertEqual([a for a in made if a[:1] == ("fetch",) and any("refs/pull/" in x for x in a)], [], "the dry run fetches the pull heads")

    def test_a_hundred_and_one_pull_requests_print_a_row_each_in_two_list_pages(self):  # P8: the full page and one more
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        base = sh(o, "git", "rev-parse", "origin/main")
        numbers = list(range(1001, 1102))
        sh(o, "git", "push", "-q", "origin", *[f"{base}:refs/pull/{n}/head" for n in numbers])
        rows = [[f"lane-{n}", base, "main", n] for n in numbers]
        extra = {str(n): {"base_sha": base, "created_at": STATUS_INSIDE, "updated_at": STATUS_INSIDE} for n in numbers}
        self.set(open_prs=rows, pr_extra=extra, issue_comments=[], list_all_states=True, comments_since_filter=True, labels={})
        text, _made = self.sweep_text()
        self.assertEqual(len([l for l in text.splitlines() if re.match(r"#\d+ ", l)]), 101, f"101 open pull requests did not print 101 rows: {text[-300:]}")
        pages = [l for l in self.calls().splitlines() if re.match(r"GET pulls( |$)", l)]
        self.assertEqual(len(pages), 2, f"the list of 101 pull requests took {len(pages)} calls, want two, one per 100: {pages}")

    def test_zero_pull_requests_print_no_status(self):
        self.set(open_prs=[], issue_comments=[], list_all_states=True, comments_since_filter=True)
        text, _made = self.sweep_text()
        self.assertIn("no pull requests.", text, f"the sweep of no pull requests printed other text: {text[-200:]}")
        self.assertNotIn("status:", text, "the sweep of no pull requests printed a status")

    def test_control_a_closed_pointer_before_the_floor_is_read_only_when_since_reaches_it(self):  # a control: green on the old code
        self.seed_status()
        self.add_status_pr(23, 5, closed=True, created=STATUS_OUTSIDE, comments=[("Replaced by #9, which carries this work.", PRE_FLOOR)])
        self.assertLess(PRE_FLOOR, merge.STATUS_SINCE, "scope first: the pointer is dated before the default floor")
        text, _made = self.sweep_text()
        self.assertEqual(self.fields_of(text, 23)[0], "status:unknown", f"#23's only pointer predates the floor, so it reads status:unknown: {self.row_of(text, 23)}")
        text, _made = self.sweep_text("--since", "2026-11-01")
        self.assertEqual(self.fields_of(text, 23)[0], "status:superseded", f"--since 2026-11-01 reaches the pointer, and #23 still reads status:unknown: {self.row_of(text, 23)}")

    def test_control_status_since_still_takes_a_bare_day(self):
        self.seed_status()
        text, _made = self.sweep_text("--since", "2026-11-14")
        self.assertEqual(self.fields_of(text, 8)[0], "status:superseded", f"--status --since with a bare day changed #8's row: {self.row_of(text, 8)}")

    def sweep_text_after_seed(self, *flags):
        self.seed_status()
        return self.sweep_text(*flags)

class StatusLabelSync(StatusEnv):
    """`merge --audit-prs --labels --status --write`: the sweep that applies pr_status to each pull request inside the floor (decision pr-ledger, `### Status
    labels`). It changes only what differs: one POST per pull request that gains a label, one DELETE per label it loses, and no write when nothing differs.
    It writes status labels only: no type, hold or parked label, and it never removes held or replaced from a closed pull request."""

    def setUp(self):
        super().setUp()
        held_write = unittest.mock.patch.object(merge._ap, "STATUS_WRITE_OPEN", True)  # these cases test what the write does; StatusWriteHeld tests the refusal
        held_write.start()
        self.addCleanup(held_write.stop)

    def seed_writes(self, labels=None):
        """seed_status with the labels the sync cases read: a draft with no Waits on: line and a type label (#13), a ready pull request with a status label (#15),
        a closed pull request held (#17), and a draft a person set parked (#20). `labels` replaces that seed."""
        self.seed_status(labels=labels if labels is not None else {"13": ["type:docs"], "15": ["status:unknown"], "17": ["held"], "20": ["parked"]})

    def labels_on(self, n):
        return sorted(json.loads(pathlib.Path(self.state, "state.json").read_text()).get("labels", {}).get(str(n), []))

    def test_a_write_adds_one_status_label_per_changed_pull_request_then_nothing_on_a_second_run(self):
        self.seed_writes()
        self.sweep_text("--write")
        posts = [l for l in self.writes() if l.startswith("POST ")]
        self.assertTrue(posts, "the --write sent no label POST, so its labels are unread: " + self.calls())  # scope first
        self.assertEqual(len([l for l in posts if "issues/8/labels" in l]), 1, f"#8 got {len([l for l in posts if 'issues/8/labels' in l])} label POSTs, want one: {posts}")
        self.assertEqual(self.labels_on(8), ["status:superseded"], "the --write did not add status:superseded to #8, a closed pull request with a Replaced by pointer")
        self.assertEqual(self.labels_on(16), ["status:dead-end"], "the --write did not add the newest pointer's status to #16")
        pathlib.Path(self.state, "calls.log").unlink()
        self.sweep_text("--write")
        self.assertEqual(self.writes(), [], "a second --write with no change wrote a label: " + "; ".join(self.writes()))

    def test_a_write_gives_a_draft_with_no_waits_line_no_label_and_keeps_its_type_label(self):
        self.seed_writes()
        self.sweep_text("--write")
        self.assertEqual(self.labels_on(8), ["status:superseded"], "scope first: the --write labelled #8, so the write ran")
        self.assertEqual(self.labels_on(13), ["type:docs"], "the --write gave #13, a draft with no Waits on: line, a label, or dropped its type label")
        self.assertEqual(self.labels_on(14), [], "the --write gave a label to #14, a draft with a Waits on: line")

    def test_a_hand_set_parked_is_never_removed_by_the_sweep(self):
        self.seed_writes()
        self.add_status_pr(22, 2, draft=True, created=STATUS_OUTSIDE, labels=["parked"], comments=[("Waits on: debt:pre-floor-probe", PRE_FLOOR)])
        self.assertLess(PRE_FLOOR, merge.STATUS_SINCE, "scope first: the Waits on: line is dated before the default floor")
        self.sweep_text("--write")
        self.assertEqual(self.labels_on(8), ["status:superseded"], "scope first: the --write labelled #8, so the write ran")
        self.assertEqual(self.labels_on(20), ["parked"], "the --write took parked off #20, a draft a person set parked")
        self.assertEqual(self.labels_on(22), ["parked"], "the --write took parked off #22, a draft a person set parked, whose Waits on: line predates the floor")
        removed = [w for w in self.writes() if w.startswith("DELETE ") and "parked" in urllib.parse.unquote(w)]
        self.assertEqual(removed, [], f"the --write sent a DELETE for parked: {removed}")

    def test_a_write_removes_a_status_label_from_an_open_pull_request(self):
        self.seed_writes()
        self.sweep_text("--write")
        self.assertEqual(self.labels_on(15), [], "the --write left status:unknown on #15, an open ready pull request")

    def test_a_write_never_removes_a_hold_label_from_a_closed_pull_request(self):
        self.seed_writes()
        self.sweep_text("--write")
        self.assertIn("status:superseded", self.labels_on(17), "the --write gave #17, a closed pull request with a Replaced by pointer, no status label")  # scope first
        removed = [w for w in self.writes() if w.startswith("DELETE ") and "held" in urllib.parse.unquote(w)]
        self.assertEqual(removed, [], f"the --write removed held from #17: {removed}")
        self.assertIn("held", self.labels_on(17), "held is gone from #17, a closed pull request")

    def test_a_write_touches_only_status_labels(self):
        self.seed_writes()
        self.sweep_text("--write")
        self.assertTrue(self.writes(), "the --write sent no write call, so no label name is read")  # scope first
        touched = [w for w in self.writes() if any(x in urllib.parse.unquote(w) for x in ("type:", "held", "replaced", "batch", "parked"))]
        self.assertEqual(touched, [], "the --write sent a type, hold, batch or parked label: " + "; ".join(touched))

    def test_a_draft_whose_only_waits_line_predates_the_floor_shows_that_item_on_its_row(self):
        self.seed_writes()
        self.add_status_pr(21, 20, draft=True, created=STATUS_OUTSIDE, comments=[("Waits on: debt:pre-floor-probe", PRE_FLOOR)])  # the head's age: the sweep reads no head date
        self.assertLess(PRE_FLOOR, merge.STATUS_SINCE, "scope first: the Waits on: line is dated before the default floor")
        text, _made = self.sweep_text()
        waits = self.fields_of(text, 21)[1]  # scope first: #21 has a row
        self.assertEqual(waits, "debt:pre-floor-probe", f"#21's only Waits on: line predates the floor, so its row reads waits {waits}, not its item: {self.row_of(text, 21)}")

    def test_a_refused_label_write_marks_its_row_unknown_and_the_sweep_goes_on_and_exits_one(self):
        self.seed_writes()
        self.set(labels_fail={"8": "HTTP 422: Validation Failed: the label is not valid"})
        rc, text, _made = self.sweep("--write")
        self.assertIn("UNKNOWN: the labels were not written", self.row_of(text, 8), f"#8's label write was refused, and its row does not say so: {self.row_of(text, 8)}")
        self.assertEqual(self.labels_on(16), ["status:dead-end"], "the sweep did not go on past the refused write: #16 got no label after #8")
        self.assertEqual(self.labels_on(8), [], "#8 got its label although its label write was refused")
        self.assertEqual(rc, 1, f"a sweep with a refused label write exits {rc}, want 1: {text[-300:]}")


class StatusWriteHeld(StatusEnv):
    """`merge --audit-prs --labels --status --write` refuses in code while STATUS_WRITE_OPEN is False.
    Owner question 37 (the closed-pull-request floor) was answered at 08:52 CST Dec 2, and that answer keeps the gate closed.
    The gate is read at call time. This case forces it False."""

    def test_the_write_is_refused_in_code_and_names_question_37_only_without_a_target(self):
        with unittest.mock.patch.object(merge._ap, "STATUS_WRITE_OPEN", False):
            self.seed_status()
            text, _made = self.sweep_text()
            self.assertEqual(self.fields_of(text, 8)[0], "status:superseded", f"scope first: the dry run gives #8 its status: {self.row_of(text, 8)}")
            labels = json.loads(pathlib.Path(self.state, "state.json").read_text()).get("labels", {})
            self.assertNotIn("status:superseded", labels.get("8", []), "scope first: #8 carries no status label, so a write would add one")
            rc, text, _made = self.sweep("--write")
            self.assertNotEqual(rc, 0, f"--write exits {rc}, want non-zero: the gate refused nothing: {text[-300:]}")
            self.assertEqual(self.writes(), [], "--write sent a label write past the gate: " + "; ".join(self.writes()))
            refusal = [l for l in text.splitlines() if "question" in l.lower()]
            self.assertTrue(refusal, f"the refusal names no open question: {text[-300:]}")
            joined = " ".join(refusal)
            with self.subTest(check="names 37"):
                self.assertIsNotNone(re.search(r"\b37\b", joined), f"the refusal does not name question 37: {joined}")
            with self.subTest(check="no 36"):
                self.assertIsNone(re.search(r"\b36\b", joined), f"the refusal names question 36, which the owner has answered: {joined}")
            with self.subTest(check="no line 90"):
                self.assertNotIn("line 90", text, f"the refusal names a line of the sheet, line 90: {text[-300:]}")
            with self.subTest(check="answered"):
                self.assertIn("answered", joined, f"the refusal does not say question 37 is answered: {joined}")
            with self.subTest(check="answered 08:52 CST Dec 2"):
                self.assertIn("08:52 CST Dec 2", joined, f"the refusal does not give the answer's time, 08:52 CST Dec 2: {joined}")
            with self.subTest(check="no waits on question 37"):
                self.assertIsNone(re.search(r"waits on owner question 37", joined, re.I), f"the refusal says it waits on question 37, which the owner has answered: {joined}")
            with self.subTest(check="cites the label rule"):
                self.assertIn(merge.STATUS_LABEL_CITE, joined, f"the refusal does not carry the label rule's cite: {joined}")
            for line in refusal:
                self.assertIsNone(re.search(r"#\d|lane-|origin/|refs/", line), f"the refusal names a target, a pull request or a branch: {line}")


if __name__ == "__main__":
    unittest.main()
