#!/usr/bin/env python3
"""Guard for the PR-close cancel: .github/workflows/cancel-on-close.yml and .github/scripts/cancel_closed_pr_runs.py.

WorkflowShape reads the workflow by line, as lint/test_windows_split.py does, with the step parser of lint/workflow_steps.py.
ScriptSelects proves select_runs cancels only an unfinished pull_request run of this PR's head branch, at any head SHA, from
this repo, whose pull_requests list is empty or names this PR. ScriptSharedHead proves other_open_pr_shares_head finds
another open PR in this repo on the same head branch. ScriptPrClosed proves pr_is_closed reads only "closed".
ScriptGhCalls and ScriptMain prove every list call is a GET, main cancels nothing when another open PR shares the head,
main counts the runs it skips for naming only another PR, main reads the PR before it cancels, main excludes the run
named by GITHUB_RUN_ID, and main cancels nothing when GITHUB_RUN_ID is not numeric. ParserControl and ScannerTraps test
the readers in this file on text that exists on main, so a red WorkflowShape case points at the workflow, not at the
reader. ScriptMain also proves an open ready PR cancels nothing, and an open draft PR cancels no lane-touched-tests run
and no run on another PR's head, and reports unknown when its run list cannot be read. On the draft path, main cancels
the checks runs created before the newest converted_to_draft event, keeps the ones created at or after it, reads the
events once, and reports unknown when the events read fails or holds no converted_to_draft event. WorkflowShape proves
the workflow fires on converted_to_draft as well as closed, and on delete, and never on merge_group. Its job's if:
starts a runner for a queue branch's delete and a pull_request, and for no other delete. QueueSelects proves
cancel_deleted_queue_runs cancels the unfinished checks run of a deleted queue group and no other run: never a run the base
already holds, never another pull request's, never a run of another event or workflow, never the run at a rebuilt live
branch's head, never a run of a tag or of a branch outside the queue. QueueCancel proves the delete path reads with GET,
cancels nothing when a read fails, never cancels a run on another live branch, and that main passes the delete event's ref
to it. QueueRedRuns proves the one kept run: the queue dropped it for its own red, so its group's base is on the base branch
(it was the front entry) and a job of it failed, by the jobs read. It finishes, to list every other failure (owner, 01:28 CST Dec 24, 2026: "oh wait this is perfect i didnt even know this is possible yes do this").
QueueFrontLater runs the script as the delete step does, with a fake gh on PATH, and proves the post for an entry that was
red while another was ahead of it: one failed required check on its group head, and none for any other state.

Run with:  python3 lint/test_cancel_on_close.py -v
"""
import base64
import contextlib
import importlib.util
import inspect
import io
import json
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
from workflow_steps import drop_comment, job_block, step_blocks, step_key, step_with  # noqa: E402  the one home of the step parser
from workflow_steps import job_names as job_labels  # noqa: E402  {job id: the name its check row and the jobs read carry}
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(REPO, "hooks"))
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the required check's name

WORKFLOW = os.path.join(REPO, ".github", "workflows", "cancel-on-close.yml")
SCRIPT = os.path.join(REPO, ".github", "scripts", "cancel_closed_pr_runs.py")
CONTROL_WORKFLOW = os.path.join(REPO, ".github", "workflows", "lane-touched-tests.yml")
SCRIPT_CALL = ".github/scripts/cancel_closed_pr_runs.py"
PR = 7
OTHER_PR = 8
REPO_FULL = "owner/repo"
OWNER = "owner"
DEFAULT = "main"
HEAD_REF = "feature"
HEAD_SHA = "3f1c0a9d2b7e4c6f8a0b1d2e3f4a5b6c7d8e9f01"
OLD_SHA = "9b8a7f6e5d4c3b2a1f0e9d8c7b6a5f4e3d2c1b0a"
ACTIVE = ("queued", "in_progress", "waiting", "pending", "requested")
# Fixed UTC times in GitHub's created_at form. The cut-off is DRAFT_AT, the newest converted_to_draft event.
FIRST_DRAFT_AT = "2026-11-25T12:00:00Z"
READY_AT = "2026-11-25T12:30:00Z"
BETWEEN_DRAFTS = "2026-11-25T13:00:00Z"
BEFORE_DRAFT = "2026-11-25T14:00:00Z"
DRAFT_AT = "2026-11-25T15:00:00Z"
AFTER_DRAFT = "2026-11-25T16:00:00Z"
# A merge queue names its pull request in the group's branch: gh-readonly-queue/<base>/pr-<n>-<sha>. pr-47 is a prefix of pr-478.
QUEUE_PR = 47
OTHER_QUEUE_PR = 478
OLD_QUEUE_RUN = 101
NEW_QUEUE_RUN = 202
OTHER_QUEUE_RUN = 104  # a run of pr-478 at the deleted group's sha
THIRD_SHA = "1234567890abcdef1234567890abcdef12345678"
CHECKS_NAME = "checks"
CANCEL_NAME = "cancel-on-close"
# The live group branches a merge queue lists, GET repos/R/git/matching-refs/heads/gh-readonly-queue/.
REFS_ROUTE = f"repos/{REPO_FULL}/git/matching-refs/heads/gh-readonly-queue/"
# GET repos/R/compare/<base>...<sha>: status behind or identical means the base already holds the sha.
COMPARE_PREFIX = f"repos/{REPO_FULL}/compare/"
# The reviewer's probe: group 101 at head bbbb is still live, and the cancel job at head aaaa has a newer run id.
PROBE_LIVE_RUN = 101
PROBE_NEW_RUN = 105
PROBE_LIVE_SHA = "bbbb" * 10
PROBE_OWN_SHA = "aaaa" * 10


def read_text(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def is_blank_or_comment(line):
    return not line.strip() or line.lstrip().startswith("#")


def scalar(raw):
    """A scalar without its surrounding space and quotes."""
    s = raw.strip()
    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"" else s


def key_entry(lines, key, indent):
    """(inline value, child lines) of `key:` at exactly `indent` spaces, or None when absent. The value loses its comment.
    The child lines are those under it that sit deeper than `indent`; blank and comment lines do not end them."""
    for i, line in enumerate(lines):
        if re.match(rf"^ {{{indent}}}{re.escape(key)}:", line):
            value = drop_comment(line[indent + len(key) + 1:].strip())
            kids = []
            for nxt in lines[i + 1:]:
                if not is_blank_or_comment(nxt) and indent_of(nxt) <= indent:
                    break
                kids.append(nxt)
            return value, kids
    return None


def map_at(lines, indent):
    """{key: inline value} for the `key:` lines at exactly `indent` spaces. A key with no inline value maps to ""."""
    out = {}
    for line in lines:
        m = re.match(r"^ {%d}([\w-]+):(.*)$" % indent, line)
        if m and not is_blank_or_comment(line):
            out[m.group(1)] = drop_comment(m.group(2).strip())
    return out


def flow_list(raw):
    """The items of a flow list `[a, b]`. A bare scalar is a list of one."""
    s = raw.strip()
    if s.startswith("[") and s.endswith("]"):
        return [scalar(item) for item in s[1:-1].split(",") if item.strip()]
    return [scalar(s)]


def flow_map(raw):
    """{name: value} from a flow map `{a: b, c: d}`."""
    body = raw.strip()[1:-1]
    return {scalar(part.split(":", 1)[0]): scalar(part.split(":", 1)[1]) for part in body.split(",") if ":" in part}


def mapping_at(lines, key, indent):
    """{name: value} of the mapping under `key:` at `indent`, in flow form or block form. None when the key is absent."""
    entry = key_entry(lines, key, indent)
    if entry is None:
        return None
    value, kids = entry
    if value.startswith("{"):
        return flow_map(value)
    if value:
        return {}
    return map_at(kids, indent + 2)


def types_of(trigger_lines):
    """The `types:` of one trigger, as a flow list or a block list. None when it names none."""
    entry = key_entry(trigger_lines, "types", 4)
    if entry is None:
        return None
    value, items = entry
    if value:
        return flow_list(value)
    return [scalar(drop_comment(ln.strip()[2:])) for ln in items if ln.strip().startswith("- ")]


def triggers(text):
    """{event: types or None} for each trigger under the top-level `on:`. None when `on:` is absent."""
    entry = key_entry(text.split("\n"), "on", 0)
    if entry is None:
        return None
    value, kids = entry
    if value:
        return {name: None for name in flow_list(value)}
    return {name: types_of(key_entry(kids, name, 2)[1]) for name in map_at(kids, 2)}


def job_names(text):
    entry = key_entry(text.split("\n"), "jobs", 0)
    return [] if entry is None else list(map_at(entry[1], 2))


def job_value(job, key):
    entry = key_entry(job.split("\n"), key, 4)
    return None if entry is None else entry[0]


def checkout_steps(job):
    return [st for st in step_blocks(job) if drop_comment(step_key(st, "uses") or "").startswith("actions/checkout@")]


def shell_code(line):
    """A shell line without its comment. A `#` that starts a word opens a comment, unless a quote opened before it. A quote
    opens only at the start of a word, so the lone quote in `don't` is text and hides no comment."""
    quote, word_start = "", True
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote, word_start = "", False
            continue
        if ch == "#" and word_start:
            return line[:i]
        if ch in "\"'" and word_start:
            quote, word_start = ch, False
            continue
        word_start = ch in " \t;&|()"
    return line


def run_shell_lines(step):
    """The shell lines a step runs, comments dropped. A one-line `run:` loses its YAML comment first; a block body keeps
    its lines until a line indented less than the body's 10 spaces."""
    lines = step.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^(?:      - |        )run:[ \t]*(.*?)[ \t]*$", line)
        if not m:
            continue
        head = drop_comment(m.group(1))
        if head[:1] not in ("|", ">"):
            return [shell_code(head)]
        body = []
        for nxt in lines[i + 1:]:
            if nxt.strip() and indent_of(nxt) < 10:
                break
            body.append(nxt.strip())
        return [shell_code(ln) for ln in body if ln]
    return []


def calls_script(step):
    return any(SCRIPT_CALL in ln for ln in run_shell_lines(step))


def concurrency_of(text, job):
    """The one `concurrency:` mapping: the top-level block, else the job's. None when neither has one. Two blocks raise,
    whether one is top-level and one is in the job or both are top-level: each is a group of its own, and a reader that
    took the first would leave the other unchecked."""
    lines, job_lines = text.split("\n"), job.split("\n")
    top_count = sum(1 for ln in lines if re.match(r"concurrency:", ln))
    job_count = sum(1 for ln in job_lines if re.match(r" {4}concurrency:", ln))
    if top_count + job_count > 1:
        raise AssertionError("the workflow has %d concurrency blocks, want one" % (top_count + job_count))
    if top_count:
        return mapping_at(lines, "concurrency", 0)
    return mapping_at(job_lines, "concurrency", 4)


IF_TOKEN = re.compile(r"\s*('(?:[^']|'')*'|==|!=|&&|\|\||[!(),]|[A-Za-z_][\w.]*)")


def if_tokens(expr):
    """The tokens of a job's if: expression. A character this reader does not know raises, so a new operator fails the case
    rather than passing it."""
    tokens, pos, expr = [], 0, expr.strip()
    while pos < len(expr):
        m = IF_TOKEN.match(expr, pos)
        if not m:
            raise AssertionError("the job's if: holds text this test does not read: %r" % expr[pos:])
        tokens.append(m.group(1))
        pos = m.end()
    return tokens


def _text(value):
    if value is None:
        return ""
    return ("true" if value else "false") if isinstance(value, bool) else value


def _truthy(value):
    if value is None:
        return False
    return value if isinstance(value, bool) else value != ""


class IfReader:
    """Evaluates the part of GitHub's expression syntax that the job's if: uses, for one event context. Strings compare
    without case, as GitHub's do. A missing property reads as null, which compares as the empty string."""

    def __init__(self, tokens, context):
        self.tokens, self.pos, self.context = tokens, 0, context

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self, expected=None):
        tok = self.peek()
        if tok is None or (expected is not None and tok != expected):
            raise AssertionError("the job's if: does not read as written: wanted %r, got %r" % (expected, tok))
        self.pos += 1
        return tok

    def run(self):
        value = self.or_expr()
        if self.peek() is not None:
            raise AssertionError("the job's if: has text after its expression: %r" % self.tokens[self.pos:])
        return _truthy(value)

    def or_expr(self):
        value = self.and_expr()
        while self.peek() == "||":
            self.take()
            right = self.and_expr()  # parsed before the test, so a short-circuit never leaves tokens unread
            value = _truthy(value) or _truthy(right)
        return value

    def and_expr(self):
        value = self.eq_expr()
        while self.peek() == "&&":
            self.take()
            right = self.eq_expr()
            value = _truthy(value) and _truthy(right)
        return value

    def eq_expr(self):
        left = self.unary()
        if self.peek() not in ("==", "!="):
            return left
        op = self.take()
        same = _text(left).lower() == _text(self.unary()).lower()
        return same if op == "==" else not same

    def unary(self):
        if self.peek() == "!":
            self.take()
            return not _truthy(self.unary())
        return self.primary()

    def primary(self):
        tok = self.take()
        if tok == "(":
            value = self.or_expr()
            self.take(")")
            return value
        if tok.startswith("'"):
            return tok[1:-1].replace("''", "'")
        if tok in ("true", "false"):
            return tok == "true"
        if self.peek() == "(":
            return self.call(tok)
        if tok.startswith("github."):
            node = {"github": self.context}
            for part in tok.split("."):
                node = node.get(part) if isinstance(node, dict) else None
            return node
        raise AssertionError("the job's if: reads %r, which this test does not know" % tok)

    def call(self, name):
        self.take("(")
        args = [self.or_expr()]
        while self.peek() == ",":
            self.take()
            args.append(self.or_expr())
        self.take(")")
        if name == "startsWith" and len(args) == 2:
            return _text(args[0]).lower().startswith(_text(args[1]).lower())
        raise AssertionError("the job's if: calls %s, which this test does not know" % name)


def evaluate_if(expr, context):
    """Whether the job's if: expression starts the job for one event context: {"event_name": ..., "event": {...}}."""
    return IfReader(if_tokens(expr), context).run()


class WorkflowShape(unittest.TestCase):
    """The contract of .github/workflows/cancel-on-close.yml."""

    def text(self):
        self.assertTrue(os.path.isfile(WORKFLOW), "the workflow .github/workflows/cancel-on-close.yml is absent")
        return read_text(WORKFLOW)

    def job(self):
        # Scope first: the job-level cases read the one job, so the count is asserted before its fields.
        text = self.text()
        names = job_names(text)
        self.assertEqual(len(names), 1, f"the workflow has {len(names)} jobs, want exactly one: {names}")
        return job_block(text, names[0])

    def test_workflow_file_exists(self):
        self.assertTrue(os.path.isfile(WORKFLOW), "the workflow .github/workflows/cancel-on-close.yml is absent")

    def test_trigger_names_delete_and_pull_request(self):
        # The merge queue deletes a group's branch when the group merges or is replaced. The delete event reports that; no
        # merge_group type does.
        self.assertEqual(sorted(triggers(self.text()) or {}), ["delete", "pull_request"],
                         "the workflow's events are not delete and pull_request")

    def test_trigger_has_no_pull_request_target(self):
        self.assertNotIn("pull_request_target", triggers(self.text()) or {},
                         "the workflow triggers on pull_request_target")

    def test_pull_request_is_triggered_on_closed_and_converted_to_draft(self):
        self.assertEqual((triggers(self.text()) or {}).get("pull_request"), ["closed", "converted_to_draft"],
                         "the pull_request types are not [closed, converted_to_draft]")

    def test_pull_request_still_fires_on_closed(self):
        self.assertIn("closed", (triggers(self.text()) or {}).get("pull_request") or [],
                      "the pull_request types no longer include closed")

    def test_top_level_permissions_are_contents_read(self):
        perms = mapping_at(self.text().split("\n"), "permissions", 0)
        self.assertIsNotNone(perms, "the workflow has no top-level permissions block")
        self.assertEqual(perms, {"contents": "read"}, "the top-level permissions are not contents: read")

    def test_exactly_one_job(self):
        names = job_names(self.text())
        self.assertEqual(len(names), 1, f"the workflow has {len(names)} jobs, want exactly one: {names}")

    def test_job_runs_on_ubuntu_latest(self):
        self.assertEqual(job_value(self.job(), "runs-on"), "ubuntu-latest", "the job does not run on ubuntu-latest")


    def test_job_permissions_are_actions_and_checks_write_contents_and_pull_requests_read(self):
        perms = mapping_at(self.job().split("\n"), "permissions", 4)
        self.assertIsNotNone(perms, "the job has no permissions block")
        self.assertEqual(perms, {"actions": "write", "checks": "write", "contents": "read", "pull-requests": "read"},
                         "the job's permissions are not actions: write, checks: write, contents: read, pull-requests: read")

    def test_checkout_never_takes_the_pr_head(self):
        # A checkout with no ref takes the PR merge commit, so each one must name a base ref.
        for st in checkout_steps(self.job()):
            ref = step_with(st).get("ref")
            self.assertIsNotNone(ref, "a checkout names no ref, so it takes the PR merge commit")
            bad = [word for word in ("head", "merge", "refs/pull") if word in ref]
            self.assertEqual(bad, [], f"a checkout takes PR code: ref {ref}")

    def test_checkout_keeps_no_credentials(self):
        for st in checkout_steps(self.job()):
            self.assertEqual(step_with(st).get("persist-credentials"), "false",
                             "a checkout keeps its token: persist-credentials is not false")

    def test_job_checks_out_the_base_for_the_script(self):
        job = self.job()
        self.assertTrue(any(calls_script(st) for st in step_blocks(job)), "no run step calls the script")
        self.assertTrue(checkout_steps(job), "the job calls the script but checks out nothing, so the file is not on the runner")

    def test_concurrency_group_is_the_workflow_name_and_pr_number(self):
        # The exact group the workflow emits: one group per workflow and PR, or per run id when a queue event has no PR
        # number. A shared group for queue events, a rename or an extra key fails it.
        conc = concurrency_of(self.text(), self.job())
        self.assertIsNotNone(conc, "the workflow has no concurrency block")
        self.assertEqual(conc.get("group"), "${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}",
                         "the concurrency group is not the workflow name and the PR number or run id")
        self.assertEqual(sorted(conc), ["cancel-in-progress", "group"],
                         "the concurrency block has a key beyond group and cancel-in-progress, or lacks one")

    def test_concurrency_never_cancels_in_progress(self):
        conc = concurrency_of(self.text(), self.job())
        self.assertIsNotNone(conc, "the workflow has no concurrency block")
        self.assertEqual(conc.get("cancel-in-progress"), "false", "the concurrency group cancels in-progress runs")

    def test_a_run_step_calls_the_cancel_script(self):
        self.assertTrue(any(calls_script(st) for st in step_blocks(self.job())),
                        "no run step calls .github/scripts/cancel_closed_pr_runs.py")

    def test_the_script_step_passes_the_pr_number_and_repo(self):
        steps = [st for st in step_blocks(self.job()) if calls_script(st) and "--deleted-queue" not in st]
        self.assertTrue(steps, "no run step calls the script")
        self.assertIn("github.event.pull_request.number", steps[0], "the script step does not pass the PR number")
        self.assertIn("github.repository", steps[0], "the script step does not pass the repo")

    def test_the_delete_step_passes_the_deleted_ref_and_type(self):
        # Through env, never spliced into run:, so the event's text reaches the shell only as a variable.
        steps = [st for st in step_blocks(self.job()) if calls_script(st) and "--deleted-queue" in st]
        self.assertTrue(steps, "no run step calls the script with --deleted-queue")
        self.assertRegex(steps[0], r"DELETED_REF:\s*\$\{\{\s*github\.event\.ref\s*\}\}",
                         "the delete step does not pass the deleted ref in env")
        self.assertRegex(steps[0], r"DELETED_REF_TYPE:\s*\$\{\{\s*github\.event\.ref_type\s*\}\}",
                         "the delete step does not pass the ref type in env")

    def test_the_job_starts_only_for_a_queue_branch_delete_and_a_pull_request(self):
        # A job-level if: is what keeps a runner from starting. A step's if: skips the step after the runner has started.
        expr = job_value(self.job(), "if")
        self.assertIsNotNone(expr, "the job has no if:, so every delete starts a runner")
        queue = f"gh-readonly-queue/{DEFAULT}/pr-{QUEUE_PR}-{group_base(OLD_SHA)}"

        def delete(ref, ref_type):
            return {"event_name": "delete", "event": {"ref": ref, "ref_type": ref_type}}

        def pull_request(action):
            return {"event_name": "pull_request", "event": {"action": action}}

        cases = [
            ("a delete of a tag", delete("v1.0", "tag"), False),
            ("a delete of a branch outside the queue", delete(HEAD_REF, "branch"), False),
            ("a delete of a tag named like a queue group", delete(queue, "tag"), False),
            ("a delete of a queue group branch", delete(queue, "branch"), True),
            ("a delete of a queue group branch under refs/heads/", delete(f"refs/heads/{queue}", "branch"), True),
            ("a pull_request closed", pull_request("closed"), True),
            ("a pull_request converted to draft", pull_request("converted_to_draft"), True),
        ]
        for label, event, want in cases:
            with self.subTest(label=label):
                got = evaluate_if(expr, event)
                self.assertEqual(got, want, f"the job's if: gives {got} for {label}, want {want}")


def failures_of_workflow_case(case, text):
    """The messages of the failures and errors one WorkflowShape case gives when the workflow is `text`. The case runs as
    written, so a defect injected into `text` meets the same check the real workflow meets."""
    with mock.patch.object(WorkflowShape, "text", lambda self: text):
        result = unittest.TestResult()
        WorkflowShape(case).run(result)
    return [tb for _, tb in result.failures + result.errors]


def inject(text, anchor, insert):
    """`text` with `insert` placed before `anchor`. The anchor must occur once, so the defect lands where it is meant."""
    assert text.count(anchor) == 1, "the defect's anchor is not unique: %r" % anchor
    return text.replace(anchor, insert + anchor, 1)


class ConcurrencyBlockDefects(unittest.TestCase):
    """Each defect is injected into the real workflow text, and the concurrency case of WorkflowShape must fail it."""
    CASE = "test_concurrency_group_is_the_workflow_name_and_pr_number"

    def test_a_job_level_concurrency_beside_the_top_one_fails_the_check(self):
        # Why: a job's own group runs beside the workflow's, so a cancel in it is one the top-level read never sees.
        text = inject(read_text(WORKFLOW), "    runs-on: ubuntu-latest\n",
                      "    concurrency:\n      group: other-group\n      cancel-in-progress: true\n")
        failures = failures_of_workflow_case(self.CASE, text)
        self.assertTrue(any("concurrency blocks" in f for f in failures),
                        "a job-level concurrency beside the top one passed the check: %s" % failures)

    def test_a_second_top_level_concurrency_block_fails_the_check(self):
        # Why: two top-level keys of one name read as one block to a reader that takes the first, so the second must fail.
        text = inject(read_text(WORKFLOW), "\njobs:\n",
                      "\nconcurrency:\n  group: other-group\n  cancel-in-progress: true\n")
        failures = failures_of_workflow_case(self.CASE, text)
        self.assertTrue(any("concurrency blocks" in f for f in failures),
                        "a second top-level concurrency block passed the check: %s" % failures)

    def test_an_extra_key_under_concurrency_fails_the_check(self):
        # Why: the group case says an extra key fails it; a key the workflow does not emit changes the group's behaviour.
        text = inject(read_text(WORKFLOW), "  cancel-in-progress: false\n", "  queue: max\n")
        failures = failures_of_workflow_case(self.CASE, text)
        self.assertTrue(any("beyond group and cancel-in-progress" in f for f in failures),
                        "an extra key under concurrency passed the check: %s" % failures)


class ScriptCase(unittest.TestCase):
    def module(self):
        self.assertTrue(os.path.isfile(SCRIPT), "the script .github/scripts/cancel_closed_pr_runs.py is absent")
        spec = importlib.util.spec_from_file_location("cancel_closed_pr_runs", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except Exception as e:  # a script that does not import is a named red, not a crash
            self.fail(f"the script does not import: {type(e).__name__}: {e}")
        return mod


def pr_dict(number=PR, state="closed", ref=HEAD_REF, sha=HEAD_SHA, head_repo=REPO_FULL):
    """The PR as GET repos/R/pulls/N returns it, cut to the keys the script reads."""
    return {"number": number, "state": state,
            "head": {"ref": ref, "sha": sha, "repo": {"full_name": head_repo}},
            "base": {"ref": DEFAULT, "repo": {"full_name": REPO_FULL, "default_branch": DEFAULT}}}


def pr_with_draft(draft, state="open"):
    """pr_dict with the draft flag GET repos/R/pulls/N carries."""
    return dict(pr_dict(state=state), draft=draft)


def open_pr(number=OTHER_PR, ref=HEAD_REF, head_repo=REPO_FULL):
    """An entry of GET repos/R/pulls?state=open&head=OWNER:BRANCH. A null head_repo is a deleted fork, as the API gives it."""
    repo = None if head_repo is None else {"full_name": head_repo}
    return {"number": number, "state": "open", "head": {"ref": ref, "sha": HEAD_SHA, "repo": repo}}


def run_of(**changes):
    """An unfinished run of this PR's head. GitHub lists no PR for a run of a closed PR, so pull_requests is empty by default."""
    run = {"id": 101, "event": "pull_request", "status": "queued", "head_branch": HEAD_REF, "head_sha": HEAD_SHA,
           "head_repository": {"full_name": REPO_FULL}, "pull_requests": [], "name": "checks"}
    run.update(changes)
    return run


def without(run, key):
    return {k: v for k, v in run.items() if k != key}


PULLS_ROUTE = f"repos/{REPO_FULL}/pulls/{PR}"
PULLS_LIST_ROUTE = f"repos/{REPO_FULL}/pulls"
EVENTS_ROUTE = f"repos/{REPO_FULL}/issues/{PR}/events"
REPO_ROUTE = f"repos/{REPO_FULL}"
RUNS_ROUTE = f"repos/{REPO_FULL}/actions/runs"
WORKFLOW_FILE_ROUTE = f"repos/{REPO_FULL}/contents/.github/workflows/checks.yml"
CANCEL_RE = re.compile(rf"repos/{re.escape(REPO_FULL)}/actions/runs/(\d+)/cancel")
JOBS_RE = re.compile(rf"repos/{re.escape(REPO_FULL)}/actions/runs/(\d+)/jobs")
CHECK_POST_ROUTE = f"repos/{REPO_FULL}/check-runs"
CHECK_LIST_RE = re.compile(rf"repos/{re.escape(REPO_FULL)}/commits/([0-9a-f]+)/check-runs")
QUERY_KEYS = ("state", "head", "status", "per_page", "page", "filter", "check_name", "ref")


def done(argv, code, out, err=""):
    return subprocess.CompletedProcess(argv, code, stdout=out, stderr=err)


def split_argv(argv):
    """(endpoint path, query params, jq filter) of a gh api argv. The query may sit on the endpoint or come as -f pairs."""
    path, params, jq = None, {}, None
    for i, tok in enumerate(argv):
        if tok == "--jq" and i + 1 < len(argv):
            jq = argv[i + 1]
        elif tok.startswith("repos/"):
            base, _, query = tok.partition("?")
            path = base
            params.update(dict(part.split("=", 1) for part in query.split("&") if "=" in part))
        elif "=" in tok and tok.split("=", 1)[0] in QUERY_KEYS:
            key, value = tok.split("=", 1)
            params[key] = value
    return path, params, jq


def jq_apply(body, expr):
    """What gh prints for a jq filter of the form ., .a.b, .a[] or .[]. Any other filter is refused."""
    each = expr.endswith("[]")
    core = expr[:-2] if each else expr
    if not re.fullmatch(r"\.(?:[\w-]+(?:\.[\w-]+)*)?", core):
        raise ValueError(f"the fixture serves no filter {expr!r}")
    for key in [k for k in core.split(".") if k]:
        body = body[key]
    if each:
        return "".join(json.dumps(item) + "\n" for item in body)
    if isinstance(body, str):
        return body + "\n"
    return json.dumps(body) + "\n"


def served(argv, body, jq):
    """The stdout gh gives for a body, with the --jq filter applied when one is given."""
    if jq is None:
        return done(argv, 0, json.dumps(body) + "\n")
    try:
        return done(argv, 0, jq_apply(body, jq))
    except (KeyError, TypeError, ValueError) as e:
        return done(argv, 1, "", f"fake gh: the --jq filter does not fit the fixture: {e}")


def served_pages(argv, jobs, params, jq):
    """The jobs read as gh gives it: one page of per_page (GitHub's default 30), or with --paginate every page. Page objects
    are filtered one by one, and with no filter they are joined as gh joins them, which is no one JSON value."""
    size = int(params.get("per_page", 30))
    pages = [jobs[i:i + size] for i in range(0, len(jobs), size)] or [[]]
    if "--paginate" not in argv:
        page = int(params.get("page", 1))
        pages = [pages[page - 1] if page <= len(pages) else []]
    out = [served(argv, {"total_count": len(jobs), "jobs": page}, jq) for page in pages]
    bad = next((r for r in out if r.returncode), None)
    if bad:
        return bad
    if "--slurp" in argv:
        return done(argv, 0, "[%s]" % ",".join(r.stdout for r in out))
    return done(argv, 0, "".join(r.stdout for r in out))


class FakeGh:
    """Stands in for subprocess.run under the script's gh calls. It records each argv and answers by the endpoint path, the
    part before any query. It applies a --jq filter the way gh does, so a read may take the whole JSON or one field. An
    endpoint no case names returns rc 1, so a broken fixture reads as a failure. It does not enforce GET: a POST list
    would then cancel nothing, and a case would fail for a cause other than its own."""

    def __init__(self, runs=(), states=("closed",), pr=None, open_prs=(), pr_read_fails=False, open_read_fails=False,
                 runs_read_fails=False, events=(), events_read_fails=False, refs=None, refs_read_fails=False,
                 compare=None, jobs=None, jobs_read_fails=(), old_jobs=None, check_runs=(), check_read_fails=False,
                 post_fails=False, group_workflows=None, workflow_read_fails=False):
        # group_workflows: {head sha: checks.yml text of that head}; a sha no case gives carries this checkout's file.
        self.group_workflows, self.workflow_read_fails = group_workflows or {}, workflow_read_fails
        self.jobs, self.jobs_read_fails = jobs or {}, set(jobs_read_fails)
        # old_jobs: rows of earlier attempts, which the jobs read gives only with filter=all.
        self.old_jobs = old_jobs or {}
        self.check_runs, self.check_read_fails, self.post_fails = list(check_runs), check_read_fails, post_fails
        self.posted = []  # the fields of each check-run post
        self.runs, self.states = list(runs), list(states)
        self.refs, self.refs_read_fails = refs, refs_read_fails
        self.compare = compare
        self.pr = pr_dict() if pr is None else pr
        self.open_prs = list(open_prs)
        self.pr_read_fails, self.open_read_fails = pr_read_fails, open_read_fails
        self.runs_read_fails = runs_read_fails
        self.events, self.events_read_fails = list(events), events_read_fails
        self.reads, self.calls = 0, []

    def __call__(self, argv, *args, **kwargs):
        self.calls.append(list(argv))
        path, params, jq = split_argv(argv)
        if path == PULLS_ROUTE:
            if self.pr_read_fails:
                return done(argv, 1, "", "fake gh: the PR read failed")
            state = self.states[min(self.reads, len(self.states) - 1)]
            self.reads += 1
            return served(argv, dict(self.pr, state=state), jq)
        if path == PULLS_LIST_ROUTE:
            if self.open_read_fails:
                return done(argv, 1, "", "fake gh: the open PR list failed")
            return served(argv, self.open_prs, jq)
        if path == REPO_ROUTE:
            return served(argv, {"default_branch": DEFAULT}, jq)
        if path == RUNS_ROUTE:
            status = params.get("status")
            listed = served(argv, {"workflow_runs": [run for run in self.runs if status is None or run.get("status") == status]}, jq)
            if self.runs_read_fails:
                # The page still comes out, with exit 1: a reader that ignores the exit code would act on it.
                return done(argv, 1, listed.stdout, "fake gh: the run list failed")
            return listed
        if path == EVENTS_ROUTE:
            if self.events_read_fails:
                return done(argv, 1, "", "fake gh: the events read failed")
            return served(argv, self.events, jq)
        if path == REFS_ROUTE:
            if self.refs_read_fails:
                return done(argv, 1, "", "fake gh: the live ref list failed")
            if self.refs is None:
                return done(argv, 1, "", "fake gh: no case gives live refs")
            return served(argv, [{"ref": f"refs/heads/{name}", "object": {"sha": sha, "type": "commit"}}
                                 for name, sha in self.refs.items()], jq)
        if path and path.startswith(COMPARE_PREFIX):
            # A sha no case gives is a failed read: the endpoint answers an error for it.
            sha = path[len(COMPARE_PREFIX):].partition("...")[2]
            status = None if self.compare is None else self.compare.get(sha)
            if status is None:
                return done(argv, 1, "", "fake gh: no case gives this compare: " + path)
            return served(argv, {"status": status}, jq)
        if path and JOBS_RE.fullmatch(path):
            run_id = int(JOBS_RE.fullmatch(path).group(1))
            if run_id in self.jobs_read_fails:
                return done(argv, 1, "", "fake gh: the jobs read failed")
            rows = self.jobs.get(run_id, [])
            if params.get("filter") == "all":
                rows = self.old_jobs.get(run_id, []) + rows
            return served_pages(argv, rows, params, jq)
        if path == CHECK_POST_ROUTE:
            fields = dict(argv[i + 1].split("=", 1) for i, tok in enumerate(argv) if tok in ("-f", "-F"))
            self.posted.append(fields)
            if self.post_fails:
                return done(argv, 1, "", "HTTP 403: Resource not accessible by integration")
            self.check_runs.append(dict(fields, app={"id": 15368}))
            return served(argv, {"id": 1}, jq)
        if path and CHECK_LIST_RE.fullmatch(path):
            if self.check_read_fails:
                return done(argv, 1, "", "fake gh: the check-run read failed")
            sha = CHECK_LIST_RE.fullmatch(path).group(1)
            name = params.get("check_name")
            rows = [row for row in self.check_runs if row.get("head_sha") == sha and name in (None, row.get("name"))]
            if params.get("filter") != "all":
                # GitHub's default filter gives the newest row of each name; a later row here is newer.
                rows = list({row.get("name"): row for row in rows}.values())
            return served(argv, {"total_count": len(rows), "check_runs": rows}, jq)
        if path == WORKFLOW_FILE_ROUTE:
            if self.workflow_read_fails:
                return done(argv, 1, "", "fake gh: the checks.yml read failed")
            text = self.group_workflows.get(params.get("ref"))
            if text is None:
                text = read_text(os.path.join(REPO, ".github", "workflows", "checks.yml"))
            if any("application/vnd.github.raw" in tok for tok in argv):
                return done(argv, 0, text)
            return served(argv, {"encoding": "base64", "content": base64.b64encode(text.encode("utf-8")).decode("ascii")}, jq)
        if path and CANCEL_RE.fullmatch(path):
            return done(argv, 0, "")
        return done(argv, 1, "", "fake gh: no case names this endpoint: " + " ".join(argv))


def path_of(argv):
    return split_argv(argv)[0]


def list_calls(calls):
    return [argv for argv in calls if path_of(argv) == RUNS_ROUTE]


def open_list_calls(calls):
    return [argv for argv in calls if path_of(argv) == PULLS_LIST_ROUTE]


def cancelled_ids(calls):
    return [int(CANCEL_RE.fullmatch(tok).group(1)) for argv in calls for tok in argv if CANCEL_RE.fullmatch(tok)]


def has_get(argv):
    return any(argv[i:i + 2] == ["-X", "GET"] for i in range(len(argv)))


def events_calls(calls):
    return [argv for argv in calls if path_of(argv) == EVENTS_ROUTE]


def event_of(name, created_at):
    """An entry of GET repos/R/issues/N/events, cut to the keys the script reads."""
    return {"event": name, "created_at": created_at}


class ScriptSelects(ScriptCase):
    """select_runs(runs, pr, repo, default_branch, own_run_id) -> the run ids to cancel. pr is the dict GET repos/R/pulls/N returns."""

    def select(self, runs, pr=None, repo=REPO_FULL, default=DEFAULT, own_run_id=None):
        fn = getattr(self.module(), "select_runs", None)
        self.assertTrue(callable(fn), "select_runs is not defined in .github/scripts/cancel_closed_pr_runs.py")
        pr = pr_dict() if pr is None else pr
        args = (runs, pr, repo, default) if own_run_id is None else (runs, pr, repo, default, own_run_id)
        try:
            return fn(*args)
        except Exception as e:
            self.fail(f"select_runs raised {type(e).__name__}: {e}")

    def test_takes_the_pr_dict_as_its_second_argument(self):
        fn = getattr(self.module(), "select_runs", None)
        self.assertTrue(callable(fn), "select_runs is not defined in .github/scripts/cancel_closed_pr_runs.py")
        self.assertEqual(list(inspect.signature(fn).parameters), ["runs", "pr", "repo", "default_branch", "own_run_id"],
                         "select_runs does not take (runs, pr, repo, default_branch, own_run_id) with pr as the PR dict")

    def test_cancels_a_queued_run_of_this_pr(self):
        self.assertEqual(self.select([run_of(status="queued")]), [101])

    def test_cancels_an_in_progress_run_of_this_pr(self):
        self.assertEqual(self.select([run_of(status="in_progress")]), [101])

    def test_cancels_a_waiting_run_of_this_pr(self):
        self.assertEqual(self.select([run_of(status="waiting")]), [101])

    def test_cancels_a_pending_run_of_this_pr(self):
        self.assertEqual(self.select([run_of(status="pending")]), [101])

    def test_cancels_a_requested_run_of_this_pr(self):
        self.assertEqual(self.select([run_of(status="requested")]), [101],
                         "a requested run of this PR was not selected")

    def test_cancels_each_active_status_of_a_run_listing_this_pr(self):
        for status in ACTIVE:
            with self.subTest(status=status):
                self.assertEqual(self.select([run_of(status=status, pull_requests=[{"number": PR}])]), [101],
                                 f"a {status} run listing this PR was not selected")

    def test_cancels_a_run_whose_pull_list_is_empty(self):
        # GitHub lists no PR for a run of a closed PR, so an empty list is the usual shape of the run to cancel.
        self.assertEqual(self.select([run_of(pull_requests=[])]), [101],
                         "a run with an empty PR list was not selected")

    def test_cancels_a_run_listing_this_pr_among_others(self):
        # main stops the cancel when another open PR shares the head, so select_runs takes any list that names this PR.
        for prs in ([{"number": 5}, {"number": PR}], [{"number": PR}, {"number": OTHER_PR}]):
            with self.subTest(pull_requests=prs):
                self.assertEqual(self.select([run_of(pull_requests=prs)]), [101],
                                 "a run listing this PR among others was not selected")

    def test_never_cancels_a_push_run_on_main(self):
        got = self.select([run_of(id=101), run_of(id=102, event="push", head_branch=DEFAULT)])
        self.assertIn(101, got, "scope: this PR's run was not selected")
        self.assertNotIn(102, got, "a push run on main was selected")

    def test_never_cancels_a_push_run_on_this_prs_branch(self):
        got = self.select([run_of(id=101), run_of(id=102, event="push")])
        self.assertIn(101, got, "scope: this PR's run was not selected")
        self.assertNotIn(102, got, "a push run on this PR's branch was selected")

    def test_never_cancels_a_completed_run(self):
        got = self.select([run_of(id=101), run_of(id=102, status="completed")])
        self.assertIn(101, got, "scope: this PR's run was not selected")
        self.assertNotIn(102, got, "a completed run was selected")

    def test_never_cancels_a_run_of_another_pr(self):
        for prs in ([{"number": OTHER_PR}], [{"number": 5}, {"number": OTHER_PR}]):
            with self.subTest(pull_requests=prs):
                got = self.select([run_of(id=101), run_of(id=102, pull_requests=prs)])
                self.assertIn(101, got, "scope: this PR's run was not selected")
                self.assertNotIn(102, got, "a run naming only other PRs was selected")

    def test_never_cancels_a_run_on_the_default_branch(self):
        pr = pr_dict(ref=DEFAULT)
        runs = [run_of(id=101, head_branch=DEFAULT)]
        self.assertEqual(self.select(runs, pr=pr, default="trunk"), [101],
                         "scope: a run on main is not the default branch when the default is trunk")
        self.assertEqual(self.select(runs, pr=pr, default=DEFAULT), [],
                         "a run on the default branch was selected")

    def test_default_branch_is_the_argument_not_a_constant(self):
        runs = [run_of(id=101, head_branch="main"), run_of(id=102, head_branch="trunk")]
        self.assertEqual(self.select(runs, pr=pr_dict(ref="main"), default="trunk"), [101])

    def test_never_cancels_a_fork_run(self):
        got = self.select([run_of(id=101), run_of(id=102, head_repository={"full_name": "someone/fork"})])
        self.assertIn(101, got, "scope: this PR's run was not selected")
        self.assertNotIn(102, got, "a run from a fork was selected")

    def test_never_cancels_any_run_when_the_pr_head_is_a_fork(self):
        self.assertEqual(self.select([run_of(id=101)]), [101], "scope: this PR's run is not selected with a same-repo head")
        self.assertEqual(self.select([run_of(id=101)], pr=pr_dict(head_repo="someone/fork")), [],
                         "a run was selected for a PR whose head is a fork")

    def test_cancels_a_run_of_another_head_sha_of_this_branch(self):
        # A close cancels the branch's unfinished runs at any SHA, so an older push's queued run is not left behind.
        got = self.select([run_of(id=101), run_of(id=102, head_sha=OLD_SHA)])
        self.assertIn(101, got, "scope: this PR's run was not selected")
        self.assertIn(102, got, "a run at another head SHA of this branch was not selected")

    def test_never_cancels_a_run_of_another_branch(self):
        got = self.select([run_of(id=101), run_of(id=102, head_branch="other")])
        self.assertIn(101, got, "scope: this PR's run was not selected")
        self.assertNotIn(102, got, "a run of another branch was selected")

    def test_skips_a_run_missing_a_key(self):
        for key in ("id", "event", "status", "head_branch", "pull_requests", "head_repository"):
            with self.subTest(missing=key):
                got = self.select([without(run_of(id=102), key), run_of(id=101)])
                self.assertIn(101, got, "scope: this PR's run was not selected")
                self.assertEqual([i for i in got if i != 101], [], f"a run missing {key} was selected")
        with self.subTest(missing="head_repository.full_name"):
            got = self.select([run_of(id=102, head_repository={}), run_of(id=101)])
            self.assertIn(101, got, "scope: this PR's run was not selected")
            self.assertNotIn(102, got, "a run with no head_repository.full_name was selected")

    def test_skips_malformed_runs_and_keeps_the_valid_one(self):
        runs = [None, "run", 5, run_of(id=103, pull_requests=None), run_of(id=104, pull_requests=[None]),
                run_of(id=105, pull_requests=[{}]), run_of(id=106, head_repository=None), run_of(id=101)]
        self.assertEqual(self.select(runs), [101])

    def test_empty_run_list_selects_nothing(self):
        self.assertEqual(self.select([]), [])

    def test_full_size_list_selects_only_the_matching_runs(self):
        # 300 runs, past one page of the runs API. Every seventh run matches; each other run fails one rule.
        other_rules = [dict(status="completed"), dict(event="push", head_branch="main", pull_requests=[]),
                       dict(pull_requests=[{"number": OTHER_PR}]), dict(event="schedule"), dict(head_branch="other"),
                       dict(head_repository={"full_name": "someone/fork"}), dict(head_branch=DEFAULT)]
        runs, want = [], []
        for i in range(300):
            run = run_of(id=1000 + i)
            if i % 7 == 0:
                want.append(1000 + i)
            else:
                run.update(other_rules[i % len(other_rules)])
            runs.append(run)
        self.assertEqual(sorted(self.select(runs)), sorted(want), "the full-size list selected the wrong runs")

    def test_excludes_the_own_run_and_selects_the_others(self):
        # Scope first: select_runs must take own_run_id, or the call below fails as a TypeError and not as a finding.
        fn = getattr(self.module(), "select_runs", None)
        self.assertTrue(callable(fn), "select_runs is not defined in .github/scripts/cancel_closed_pr_runs.py")
        self.assertIn("own_run_id", inspect.signature(fn).parameters,
                      "select_runs takes no own_run_id, so the cancel job's own run cannot be left out")
        got = self.select([run_of(id=101), run_of(id=102)], own_run_id=101)
        self.assertIn(102, got, "the other run 102 was not selected")
        self.assertNotIn(101, got, "the own run 101 was selected, so the cancel job would cancel itself")


class ScriptPrClosed(ScriptCase):
    """pr_is_closed(state) is true only for the state "closed"."""

    def closed(self, state):
        fn = getattr(self.module(), "pr_is_closed", None)
        self.assertTrue(callable(fn), "pr_is_closed is not defined in .github/scripts/cancel_closed_pr_runs.py")
        return fn(state)

    def test_closed_state_is_closed(self):
        self.assertIs(self.closed("closed"), True)

    def test_open_state_is_not_closed(self):
        self.assertIs(self.closed("open"), False, "an open PR reads as closed, so the script would cancel for a PR still open")

    def test_empty_state_is_not_closed(self):
        self.assertIs(self.closed(""), False, "a failed read reads as closed")


class ScriptSharedHead(ScriptCase):
    """other_open_pr_shares_head(open_prs, pr) is True only for another open PR in this repo on the PR's head branch."""

    def shares(self, open_prs, pr=None):
        fn = getattr(self.module(), "other_open_pr_shares_head", None)
        self.assertTrue(callable(fn), "other_open_pr_shares_head is not defined in .github/scripts/cancel_closed_pr_runs.py")
        try:
            return fn(open_prs, pr_dict() if pr is None else pr)
        except Exception as e:
            self.fail(f"other_open_pr_shares_head raised {type(e).__name__}: {e}")

    def test_empty_list_shares_nothing(self):
        self.assertIs(self.shares([]), False)

    def test_this_pr_alone_shares_nothing(self):
        self.assertIs(self.shares([pr_dict(state="open")]), False, "this PR was counted as another PR on its head")

    def test_another_open_pr_on_the_same_branch_shares_the_head(self):
        self.assertIs(self.shares([open_pr(number=OTHER_PR)]), True,
                      "another open PR on the same head branch was not found")

    def test_an_open_pr_on_another_branch_shares_nothing(self):
        self.assertIs(self.shares([open_pr(number=OTHER_PR)]), True, "scope: the same-branch PR was not found")
        self.assertIs(self.shares([open_pr(ref="other")]), False, "a PR on another branch was counted as sharing the head")

    def test_a_fork_pr_with_the_same_branch_name_shares_nothing(self):
        self.assertIs(self.shares([open_pr(number=OTHER_PR)]), True, "scope: the same-branch PR was not found")
        self.assertIs(self.shares([open_pr(number=OTHER_PR, head_repo="someone/fork")]), False,
                      "a fork PR with the same branch name was counted as sharing the head")

    def test_a_full_size_list_finds_its_one_match_at_the_end(self):
        others = [open_pr(number=100 + i, ref=f"branch-{i}") for i in range(250)]
        self.assertIs(self.shares(others), False, "scope: a list with no same-branch PR shared the head")
        self.assertIs(self.shares(others + [open_pr(number=OTHER_PR)]), True,
                      "the same-branch PR at the end of the list was not found")

    def test_malformed_entries_do_not_hide_a_valid_match(self):
        self.assertIs(self.shares([{"number": 9}, open_pr()]), True, "a valid same-branch PR was hidden by a malformed entry")

    def test_a_null_head_repo_does_not_raise(self):
        # shares() fails the test on a raise, so this case only needs a bool back, not a value to pin.
        self.assertIsInstance(self.shares([open_pr(head_repo=None)]), bool, "a null head repo gave no bool")


class ScriptGhCalls(ScriptCase):
    """list_active_runs makes each run list call a GET."""

    def test_every_run_list_call_is_a_get(self):
        mod = self.module()
        fake = FakeGh()
        with mock.patch.object(mod.subprocess, "run", fake):
            mod.list_active_runs(REPO_FULL)
        lists = list_calls(fake.calls)
        self.assertTrue(lists, "list_active_runs made no run list call, so there is no argv to check")
        posts = [argv for argv in lists if not has_get(argv)]
        self.assertEqual(posts, [], "a run list call has no -X GET, so gh sends a POST and the list fails")


class ScriptMain(ScriptCase):
    """main(argv) reads the PR, cancels what select_runs picks, cancels nothing when another open PR shares the head, and
    reports the runs it skips for naming only another PR."""

    def run_main(self, runs, states=("closed",), github_run_id=None, open_prs=(), pr=None, pr_read_fails=False,
                 open_read_fails=False, runs_read_fails=False, events=(), events_read_fails=False, event_action=None,
                 event_bytes=None):
        # The env is set per case, so a GITHUB_RUN_ID or GITHUB_EVENT_PATH from the CI runner never reaches a case that does not
        # name one. event_action writes the event file GITHUB_EVENT_PATH names; event_bytes writes that file as given.
        if event_action is not None:
            event_bytes = json.dumps({"action": event_action}).encode("utf-8")
        mod = self.module()
        fake = FakeGh(runs, states, pr=pr, open_prs=open_prs, pr_read_fails=pr_read_fails, open_read_fails=open_read_fails,
                      runs_read_fails=runs_read_fails, events=events, events_read_fails=events_read_fails)
        err, out = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ), mock.patch.object(mod.subprocess, "run", fake), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop("GITHUB_RUN_ID", None)
            os.environ.pop("GITHUB_EVENT_PATH", None)
            if event_bytes is not None:
                folder = os.path.join(_test_temp.run_folder(), "event folder")
                os.makedirs(folder, exist_ok=True)
                os.environ["GITHUB_EVENT_PATH"] = os.path.join(folder, "event.json")
                with open(os.environ["GITHUB_EVENT_PATH"], "wb") as f:
                    f.write(event_bytes)
            if github_run_id is not None:
                os.environ["GITHUB_RUN_ID"] = github_run_id
            try:
                rc = mod.main(["cancel_closed_pr_runs.py", str(PR), REPO_FULL])
            except Exception as e:
                self.fail(f"main raised {type(e).__name__}: {e}")
        self.out = out.getvalue()
        return err.getvalue(), fake, rc

    def test_prints_the_count_of_runs_skipped_for_naming_another_pr(self):
        skipped = [run_of(id=201, pull_requests=[{"number": OTHER_PR}]), run_of(id=202, pull_requests=[{"number": OTHER_PR}]),
                   run_of(id=203, pull_requests=[{"number": OTHER_PR}])]
        not_counted = [run_of(id=204, event="push", pull_requests=[{"number": OTHER_PR}]),
                       run_of(id=205, head_branch="other", pull_requests=[{"number": OTHER_PR}])]
        err, fake, _ = self.run_main(skipped + not_counted + [run_of(id=101), run_of(id=102)])
        self.assertEqual(sorted(cancelled_ids(fake.calls)), [101, 102], "scope: the runs with an empty PR list were not cancelled")
        m = re.search(r"(\d+) run\(s\) skipped", err)
        self.assertIsNotNone(m, "main printed no 'run(s) skipped' count")
        self.assertEqual(int(m.group(1)), 3, "the skipped count is not the 3 runs of this branch that name only another PR")

    def test_cancels_nothing_when_the_pr_is_open_at_the_reread(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}])], states=("closed", "open"))
        self.assertTrue(list_calls(fake.calls), "scope: main never listed the runs")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled run 101 after the PR read as open")

    def test_cancels_the_run_when_the_pr_stays_closed_at_the_reread(self):
        err, fake, _ = self.run_main([run_of(id=101)], states=("closed", "closed"))
        self.assertEqual(cancelled_ids(fake.calls), [101], "a closed PR's run with an empty PR list was not cancelled")

    def test_cancels_a_run_listing_this_pr_among_others_when_no_open_pr_shares_the_head(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": 5}, {"number": PR}])])
        self.assertEqual(cancelled_ids(fake.calls), [101], "a run listing this PR among others was not cancelled")

    def test_cancels_nothing_when_an_open_pr_on_the_head_lists_the_run(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": 5}, {"number": PR}])], open_prs=[open_pr(number=5)])
        self.assertTrue(open_list_calls(fake.calls), "scope: main never listed the open PRs for the head")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled a run while another open PR shares the head")

    def test_cancels_nothing_when_another_open_pr_shares_the_head(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}]), run_of(id=102)], open_prs=[open_pr()])
        self.assertTrue(open_list_calls(fake.calls), "scope: main never listed the open PRs for the head")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled runs while another open PR shares the head")

    def test_exits_zero_with_a_message_when_another_open_pr_shares_the_head(self):
        err, fake, rc = self.run_main([run_of(id=101)], open_prs=[open_pr()])
        self.assertTrue(open_list_calls(fake.calls), "scope: main never listed the open PRs for the head")
        self.assertEqual(rc, 0, f"main returned {rc} when another open PR shares the head, want 0")
        self.assertTrue(err.strip(), "main printed no message for the cancel it skipped")

    def test_an_open_pr_on_another_branch_does_not_block_the_cancel(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}])], open_prs=[open_pr(ref="other")])
        self.assertTrue(open_list_calls(fake.calls), "scope: main never listed the open PRs for the head")
        self.assertEqual(cancelled_ids(fake.calls), [101], "an open PR on another branch blocked the cancel")

    def test_an_open_pr_from_a_fork_with_the_same_branch_name_does_not_block_the_cancel(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}])],
                                     open_prs=[open_pr(head_repo="someone/fork")])
        self.assertTrue(open_list_calls(fake.calls), "scope: main never listed the open PRs for the head")
        self.assertEqual(cancelled_ids(fake.calls), [101], "a fork PR with the same branch name blocked the cancel")

    def test_cancels_nothing_when_the_open_pr_list_cannot_be_read(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}]), run_of(id=102, pull_requests=[{"number": PR}])],
                                     open_read_fails=True)
        self.assertTrue(open_list_calls(fake.calls), "scope: main never asked for the open PRs")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled runs although the open PR list could not be read")

    def test_exits_one_when_the_open_pr_list_cannot_be_read(self):
        err, fake, rc = self.run_main([run_of(id=101)], open_read_fails=True)
        self.assertTrue(open_list_calls(fake.calls), "scope: main never asked for the open PRs")
        self.assertEqual(rc, 1, f"main returned {rc} when the open PR list could not be read, want 1")

    def test_fails_safe_when_the_pr_cannot_be_read(self):
        err, fake, rc = self.run_main([run_of(id=101, pull_requests=[{"number": PR}])], pr_read_fails=True)
        self.assertEqual(rc, 1, f"main returned {rc} when the PR could not be read, want 1")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled runs although the PR could not be read")

    def test_cancels_a_run_of_an_older_head_sha_of_this_branch(self):
        err, fake, _ = self.run_main([run_of(id=101, head_sha=OLD_SHA, pull_requests=[{"number": PR}]),
                                      run_of(id=102, pull_requests=[{"number": PR}])])
        self.assertIn(102, cancelled_ids(fake.calls), "scope: the run at the PR's head SHA was not cancelled")
        self.assertIn(101, cancelled_ids(fake.calls), "a run at an older head SHA of this branch was not cancelled")

    def test_a_run_of_another_branch_is_not_cancelled(self):
        err, fake, _ = self.run_main([run_of(id=101, head_branch="other", pull_requests=[{"number": PR}]),
                                      run_of(id=102, pull_requests=[{"number": PR}])])
        self.assertIn(102, cancelled_ids(fake.calls), "scope: the run on the PR's branch was not cancelled")
        self.assertNotIn(101, cancelled_ids(fake.calls), "a run of another branch was cancelled")

    def test_cancels_nothing_when_the_pr_head_is_a_fork(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}])], pr=pr_dict(head_repo="someone/fork"))
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled a run for a PR whose head is a fork")

    def test_no_active_runs_cancels_nothing_and_exits_zero(self):
        err, fake, rc = self.run_main([])
        self.assertTrue(list_calls(fake.calls), "scope: main never listed the runs")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled runs when there were none to cancel")
        self.assertEqual(rc, 0, f"main returned {rc} with no active runs, want 0")

    def test_the_run_named_by_github_run_id_is_not_cancelled(self):
        err, fake, _ = self.run_main([run_of(id=101), run_of(id=102)], github_run_id="101")
        self.assertIn(102, cancelled_ids(fake.calls), "the other run 102 (empty PR list) was not cancelled")
        self.assertNotIn(101, cancelled_ids(fake.calls), "the own run 101 named by GITHUB_RUN_ID was cancelled")

    def test_a_non_numeric_github_run_id_cancels_nothing(self):
        err, fake, _ = self.run_main([run_of(id=101), run_of(id=102)], github_run_id="abc")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled runs although GITHUB_RUN_ID is not numeric")

    def test_a_non_numeric_github_run_id_exits_one_before_any_gh_call(self):
        err, fake, rc = self.run_main([run_of(id=101)], github_run_id="abc")
        self.assertEqual(rc, 1, f"main returned {rc} for a GITHUB_RUN_ID that is not numeric, want 1")
        self.assertEqual(fake.calls, [], "main called gh before it refused the GITHUB_RUN_ID")

    def test_every_list_call_is_a_get_including_the_open_pr_list(self):
        err, fake, _ = self.run_main([run_of(id=101)], open_prs=[open_pr()])
        self.assertTrue(open_list_calls(fake.calls), "scope: main never listed the open PRs for the head")
        posts = [argv for argv in list_calls(fake.calls) + open_list_calls(fake.calls) if not has_get(argv)]
        self.assertEqual(posts, [], "a list call has no -X GET, so gh sends a POST and the list fails")

    def test_the_open_pr_list_asks_for_open_prs_on_the_owner_and_head_branch(self):
        err, fake, _ = self.run_main([run_of(id=101)])
        calls = open_list_calls(fake.calls)
        self.assertTrue(calls, "scope: main never listed the open PRs for the head")
        params = split_argv(calls[0])[1]
        self.assertEqual(params.get("state"), "open", "the open PR list does not ask for state=open")
        self.assertEqual(params.get("head"), f"{OWNER}:{HEAD_REF}", "the open PR list does not ask for head=OWNER:BRANCH")

    def test_an_open_ready_pr_cancels_nothing(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}])], states=("open",),
                                     pr=pr_with_draft(False))
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled run 101 on an open ready PR")

    def test_a_closed_draft_pr_still_cancels_its_run(self):
        err, fake, _ = self.run_main([run_of(id=101)], states=("closed",), pr=pr_with_draft(True, state="closed"))
        self.assertEqual(cancelled_ids(fake.calls), [101], "a closed draft PR's run with an empty PR list was not cancelled")

    def test_a_draft_pr_does_not_cancel_a_lane_touched_tests_run(self):
        err, fake, _ = self.run_main([run_of(id=103, name="lane-touched-tests", pull_requests=[{"number": PR}])],
                                     states=("open",), pr=pr_with_draft(True))
        self.assertNotIn(103, cancelled_ids(fake.calls), "a lane-touched-tests run on an open draft PR was cancelled")

    def test_a_draft_pr_does_not_cancel_a_run_on_another_prs_head(self):
        err, fake, _ = self.run_main([run_of(id=104, head_branch="other", pull_requests=[{"number": OTHER_PR}])],
                                     states=("open",), pr=pr_with_draft(True))
        self.assertNotIn(104, cancelled_ids(fake.calls), "a run on another PR's head was cancelled for an open draft PR")

    def test_a_close_or_a_draft_never_cancels_a_merge_queue_run(self):
        # A session closes or drafts a dropped pull request soon after. The queue run's cancel belongs to the delete path alone.
        queued = run_of(id=102, event="merge_group", status="in_progress", head_branch=queue_branch(PR, OLD_SHA))
        for name, changes in (("closed", {}), ("draft", {"states": ("open",), "pr": pr_with_draft(True),
                                                        "events": [event_of("converted_to_draft", DRAFT_AT)]})):
            with self.subTest(name):
                _, fake, _ = self.run_main([run_of(created_at=BEFORE_DRAFT), queued], **changes)
                self.assertEqual(cancelled_ids(fake.calls), [101], "the %s path did not cancel the pull request run alone" % name)

    def test_a_draft_pr_reports_unknown_when_the_run_list_cannot_be_read(self):
        err, fake, _ = self.run_main([run_of(id=101, pull_requests=[{"number": PR}])], states=("open",),
                                     pr=pr_with_draft(True), runs_read_fails=True)
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled a run although the run list could not be read")
        self.assertIn("unknown", err + self.out, "main printed no 'unknown' for a run list it could not read")

    def test_an_open_draft_pr_cancels_its_checks_run_created_before_the_draft_time(self):
        err, fake, _ = self.run_main([run_of(id=101, created_at=BEFORE_DRAFT, pull_requests=[{"number": PR}])],
                                     states=("open",), pr=pr_with_draft(True),
                                     events=[event_of("converted_to_draft", DRAFT_AT)])
        self.assertTrue(list_calls(fake.calls), "scope: main never listed the runs for an open draft PR")
        self.assertEqual(cancelled_ids(fake.calls), [101],
                         "main did not cancel the checks run created before the PR went to draft")

    def test_the_newest_converted_to_draft_time_is_the_cut_off(self):
        events = [event_of("converted_to_draft", FIRST_DRAFT_AT), event_of("ready_for_review", READY_AT),
                  event_of("converted_to_draft", DRAFT_AT)]
        err, fake, _ = self.run_main([run_of(id=101, created_at=BETWEEN_DRAFTS, pull_requests=[{"number": PR}])],
                                     states=("open",), pr=pr_with_draft(True), events=events)
        self.assertTrue(list_calls(fake.calls), "scope: main never listed the runs for an open draft PR")
        self.assertEqual(cancelled_ids(fake.calls), [101],
                         "main did not cut off at the newest converted_to_draft time")

    def test_the_events_api_name_convert_to_draft_is_the_cut_off(self):
        # The row "closed": a close run that finds the PR back in draft, with a return to draft, still cancels by that time.
        for action in (None, "closed"):
            with self.subTest(event_action=action):
                err, fake, _ = self.run_main([run_of(id=101, created_at=BEFORE_DRAFT, pull_requests=[{"number": PR}])],
                                             states=("open",), pr=pr_with_draft(True),
                                             events=[event_of("convert_to_draft", DRAFT_AT)], event_action=action)
                self.assertEqual(cancelled_ids(fake.calls), [101],
                                 "main did not read the issue events API's name for a return to draft")

    def test_a_checks_run_created_at_or_after_the_draft_time_is_kept(self):
        runs = [run_of(id=102, created_at=DRAFT_AT, pull_requests=[{"number": PR}]),
                run_of(id=103, created_at=AFTER_DRAFT, pull_requests=[{"number": PR}])]
        err, fake, _ = self.run_main(runs, states=("open",), pr=pr_with_draft(True),
                                     events=[event_of("converted_to_draft", DRAFT_AT)])
        self.assertNotIn(102, cancelled_ids(fake.calls), "a checks run created at the draft time was cancelled")
        self.assertNotIn(103, cancelled_ids(fake.calls), "a checks run created after the draft time was cancelled")

    def test_a_draft_pr_whose_events_read_fails_cancels_nothing_and_reports_unknown(self):
        for action in (None, "closed"):
            with self.subTest(event_action=action):
                err, fake, rc = self.run_main([run_of(id=101, created_at=BEFORE_DRAFT, pull_requests=[{"number": PR}])],
                                              states=("open",), pr=pr_with_draft(True), events_read_fails=True,
                                              event_action=action)
                self.assertEqual(rc, 1, f"main returned {rc} for events it could not read, want 1")
                self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled a run although the events could not be read")
                self.assertIn("unknown", err + self.out, "main printed no 'unknown' for events it could not read")

    def test_a_draft_pr_with_no_converted_to_draft_event_cancels_nothing_and_reports_unknown(self):
        # A reopened draft takes an event file that says "closed" and a "reopened" event. The row "closed, no reopened event"
        # is a stale PR read right after a real close.
        for name, event in (("no event file", {}), ("converted to draft", {"event_action": "converted_to_draft"}),
                            ("empty file", {"event_bytes": b""}), ("not UTF-8", {"event_bytes": b'{"action": "closed\xff"}'}),
                            ("a JSON list", {"event_bytes": b'["closed"]'}),
                            ("closed, no reopened event", {"event_action": "closed"})):
            with self.subTest(name):
                err, fake, rc = self.run_main([run_of(id=101, created_at=BEFORE_DRAFT, pull_requests=[{"number": PR}])],
                                              states=("open",), pr=pr_with_draft(True),
                                              events=[event_of("ready_for_review", READY_AT)], **event)
                self.assertEqual(rc, 1, f"main returned {rc} for a PR with no converted_to_draft event, want 1")
                self.assertEqual(cancelled_ids(fake.calls), [],
                                 "main cancelled a run although the PR has no converted_to_draft event")
                self.assertIn("unknown", err + self.out, "main printed no 'unknown' for a PR with no converted_to_draft event")

    def test_a_closed_draft_that_was_opened_again_cancels_nothing_and_exits_zero(self):
        err, fake, rc = self.run_main([run_of(id=101, created_at=BEFORE_DRAFT, pull_requests=[{"number": PR}])],
                                      states=("open",), pr=pr_with_draft(True),
                                      events=[event_of("closed", FIRST_DRAFT_AT), event_of("reopened", READY_AT)],
                                      event_action="closed")
        self.assertEqual(len(events_calls(fake.calls)), 1, "scope: main did not read the PR's events once")
        self.assertEqual(rc, 0, f"main returned {rc} for a draft that was closed and opened again, want 0:\n{err}")
        self.assertEqual(cancelled_ids(fake.calls), [], "main cancelled a run of a draft that was opened again")
        self.assertIn(f"PR {PR} is an open draft that was closed and opened again, with no return to draft: nothing cancelled",
                      self.out, "main did not say why it cancelled nothing")
        self.assertNotIn("unknown", err + self.out, "main reported a reopened draft as an unknown read")

    def test_the_draft_path_reads_the_events_once(self):
        err, fake, _ = self.run_main([run_of(id=101, created_at=BEFORE_DRAFT, pull_requests=[{"number": PR}])],
                                     states=("open",), pr=pr_with_draft(True),
                                     events=[event_of("converted_to_draft", DRAFT_AT)])
        reads = events_calls(fake.calls)
        self.assertEqual(len(reads), 1, f"the draft path read the PR's events {len(reads)} times, want 1")

    def test_the_closed_path_reads_no_events(self):
        err, fake, _ = self.run_main([run_of(id=101)], states=("closed",),
                                     events=[event_of("converted_to_draft", DRAFT_AT)])
        self.assertEqual(events_calls(fake.calls), [], "the closed path read the PR's events")


def group_base(head_sha):
    """The base commit a merge queue group names in its branch. It is not the group's own head, so a build that reads the
    sha from the name compares a commit no case serves."""
    return "ba5e" + head_sha[4:]


def queue_branch(number, head_sha):
    """The branch a merge queue gives a group: gh-readonly-queue/<base>/pr-<n>-<base sha>, the base named by group_base."""
    return f"gh-readonly-queue/{DEFAULT}/pr-{number}-{group_base(head_sha)}"


def queue_run(run_id, number, sha, **changes):
    """An unfinished merge_group checks run of pull request `number` at the group head `sha`. GitHub lists no PR for it."""
    run = run_of(id=run_id, event="merge_group", status="in_progress", name=CHECKS_NAME,
                 head_branch=queue_branch(number, sha), head_sha=sha)
    run.update(changes)
    return run


DELETED_REF = queue_branch(QUEUE_PR, OLD_SHA)  # the group the merge queue deleted: its branch is gone, its run may be unfinished


def queue_page():
    """Two queue groups of one pull request: the deleted group at OLD_SHA, and the group that replaced it at HEAD_SHA."""
    return [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA), queue_run(NEW_QUEUE_RUN, QUEUE_PR, HEAD_SHA)]


def queue_refs():
    """The live group branches: only the new group's. The deleted group's branch is gone, so its name is not live."""
    return {queue_branch(QUEUE_PR, HEAD_SHA): HEAD_SHA}


def ahead_of(runs):
    """GET compare answers 'ahead' for each head sha of runs: the base does not hold those groups, so their runs are unmerged."""
    return {run["head_sha"]: "ahead" for run in runs}


def deleted_fake(runs, refs=None, compare=None, **changes):
    """The fake for a delete of DELETED_REF with these queue runs listed. Unless a case says otherwise, no branch is live and
    every run's group is unmerged. Each group's base commit is on the base branch, so it was the front entry, unless compare
    says otherwise for that commit (None: the read fails). No run has a failed job unless `jobs` gives it one."""
    runs = list(runs)
    bases = {run["head_branch"].rsplit("-", 1)[1]: "behind" for run in runs if run["head_branch"].startswith("gh-readonly-queue/")}
    return FakeGh(runs=runs, refs={} if refs is None else refs,
                  compare={**bases, **(ahead_of(runs) if compare is None else compare)}, **changes)


class DeletePath(ScriptCase):
    """The delete path, shared by the cases below. cancel_deleted_queue_runs(repo, ref, ref_type) reads with GET, and for a
    branch under gh-readonly-queue/ cancels each unfinished merge_group checks run whose head_branch is that ref. It keeps a
    run whose head sha the base holds (compare behind or identical), and a run at the head sha of a live branch of the same
    name. It cancels nothing when a read fails."""

    def cancel(self, fake, ref=DELETED_REF, ref_type="branch"):
        mod = self.module()
        fn = getattr(mod, "cancel_deleted_queue_runs", None)
        if fn is None:
            # The script has no delete path yet, so it calls no gh and cancels nothing. The stand-in gives that answer, so a
            # case fails on the missing cancel, not on a missing name.
            return
        err, out = io.StringIO(), io.StringIO()
        with mock.patch.object(mod.subprocess, "run", fake), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            try:
                fn(REPO_FULL, ref, ref_type)
            except Exception as e:
                self.fail(f"cancel_deleted_queue_runs raised {type(e).__name__}: {e}")

    def cancelled(self, runs, ref=DELETED_REF, ref_type="branch", refs=None, compare=None):
        """The sorted ids that a delete of ref cancels, for these runs."""
        fake = deleted_fake(runs, refs=refs, compare=compare)
        self.cancel(fake, ref=ref, ref_type=ref_type)
        return sorted(cancelled_ids(fake.calls))


class QueueSelects(DeletePath):
    """Which runs a delete cancels, by the deleted branch's name. A run of another pull request, event or workflow is never
    cancelled. Neither is a run the base already holds, a run at the head of a live branch of the same name, or a run of a
    tag or of a branch outside the queue."""

    def test_the_older_queue_run_of_this_pr_at_another_head_is_picked(self):
        got = self.cancelled(queue_page(), refs=queue_refs())
        self.assertEqual(got, [OLD_QUEUE_RUN], "the deleted group's unmerged run is not cancelled alone")

    def test_a_single_queue_run_picks_nothing(self):
        for status in ("behind", "identical"):
            with self.subTest(status=status):
                got = self.cancelled([queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA)], compare={OLD_SHA: status})
                self.assertEqual(got, [], f"a run whose sha the base holds ({status}) is cancelled")

    def test_a_queue_run_of_another_pr_is_never_picked(self):
        # pr-478 carries the deleted group's sha: a match on the sha alone would cancel it too.
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA), queue_run(OTHER_QUEUE_RUN, OTHER_QUEUE_PR, OLD_SHA)]
        got = self.cancelled(runs)
        self.assertIn(OLD_QUEUE_RUN, got, "the pr-47 run of the deleted branch was not cancelled")
        self.assertNotIn(OTHER_QUEUE_RUN, got, "the pr-478 run at the same sha was cancelled")

    def test_a_pull_request_or_push_run_is_never_picked(self):
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA, event="pull_request"),
                queue_run(103, QUEUE_PR, OLD_SHA, event="push")]
        self.assertEqual(self.cancelled(runs), [], "a pull_request or push run on the deleted branch is cancelled")

    def test_a_run_of_another_workflow_is_never_picked(self):
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA, name=CANCEL_NAME)]
        self.assertEqual(self.cancelled(runs), [], "a merge_group run of another workflow on the deleted branch is cancelled")

    def test_a_run_at_the_groups_own_head_is_never_picked(self):
        # The deleted branch is live again at HEAD_SHA, rebuilt on the same base: the run at HEAD_SHA is kept, the older is not.
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA), queue_run(NEW_QUEUE_RUN, QUEUE_PR, OLD_SHA, head_sha=HEAD_SHA)]
        got = self.cancelled(runs, refs={DELETED_REF: HEAD_SHA})
        self.assertNotIn(NEW_QUEUE_RUN, got, "the run at the live branch's head was cancelled")
        self.assertIn(OLD_QUEUE_RUN, got, "the older run of the deleted branch was not cancelled")

    def test_a_tag_or_non_queue_delete_cancels_nothing(self):
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA),
                run_of(id=OTHER_QUEUE_RUN, event="merge_group", status="in_progress", name=CHECKS_NAME,
                       head_branch=HEAD_REF, head_sha=HEAD_SHA)]
        for ref, ref_type in ((DELETED_REF, "tag"), (HEAD_REF, "branch")):
            with self.subTest(ref=ref, ref_type=ref_type):
                got = self.cancelled(runs, ref=ref, ref_type=ref_type)
                self.assertEqual(got, [], f"a delete of a {ref_type} named {ref} cancelled a run")


class QueueCancel(DeletePath):
    """The reads and the entry point of the delete path. Every read is a GET, a failed read cancels nothing, a run on another
    live branch is never cancelled, and main passes the delete event's ref to the cancel."""

    def test_a_failed_run_list_read_cancels_nothing(self):
        fake = deleted_fake(queue_page(), refs=queue_refs(), runs_read_fails=True)
        self.cancel(fake)
        self.assertEqual(cancelled_ids(fake.calls), [], "a failed run list read still cancelled a run")

    def test_a_failed_compare_read_cancels_nothing(self):
        # Two unfinished runs of the deleted branch. The compare for OLD_SHA is not served, so its read fails, and the run at
        # THIRD_SHA, whose read works, must not be cancelled either.
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA), queue_run(103, QUEUE_PR, OLD_SHA, head_sha=THIRD_SHA)]
        fake = deleted_fake(runs, compare={THIRD_SHA: "ahead"})
        self.cancel(fake)
        self.assertEqual(cancelled_ids(fake.calls), [], "a failed compare read still cancelled a run")

    def test_every_queue_path_read_is_a_get(self):
        fake = deleted_fake(queue_page(), refs=queue_refs())
        self.cancel(fake)
        reads = [argv for argv in fake.calls if not CANCEL_RE.fullmatch(path_of(argv) or "")]
        self.assertTrue(reads, "the delete path made no read")
        self.assertTrue(all(has_get(argv) for argv in reads), "a delete path read does not say -X GET")

    def test_a_live_queue_run_is_never_cancelled_even_below_the_newest_id(self):
        # The probe: the deleted group is aaaa, and group bbbb is live with a lower run id. Its run is never cancelled.
        live = queue_run(PROBE_LIVE_RUN, QUEUE_PR, PROBE_LIVE_SHA)
        deleted = queue_run(PROBE_NEW_RUN, QUEUE_PR, PROBE_OWN_SHA)
        fake = deleted_fake([live, deleted], refs={queue_branch(QUEUE_PR, PROBE_LIVE_SHA): PROBE_LIVE_SHA})
        self.cancel(fake, ref=queue_branch(QUEUE_PR, PROBE_OWN_SHA))
        self.assertNotIn(PROBE_LIVE_RUN, cancelled_ids(fake.calls), "a queue run on a live group branch was cancelled")

    def test_a_failed_live_ref_read_cancels_nothing(self):
        fake = deleted_fake(queue_page(), refs=queue_refs(), refs_read_fails=True)
        self.cancel(fake)
        self.assertEqual(cancelled_ids(fake.calls), [], "a failed live ref read still cancelled a run")

    def test_the_containment_read_compares_with_the_groups_base(self):
        ref = f"gh-readonly-queue/release/pr-{QUEUE_PR}-{group_base(OLD_SHA)}"
        fake = deleted_fake([queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA, head_branch=ref)])
        self.cancel(fake, ref=ref)
        self.assertIn(f"repos/{REPO_FULL}/compare/release...{OLD_SHA}", [path_of(argv) for argv in fake.calls],
                      "the containment read does not compare the run's sha with the group's base branch")

    def test_main_cancels_the_unmerged_group_run_from_the_delete_event(self):
        mod = self.module()
        fake = deleted_fake(queue_page(), refs=queue_refs())
        err, out = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ), mock.patch.object(mod.subprocess, "run", fake), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop("GITHUB_RUN_ID", None)
            os.environ["DELETED_REF"] = DELETED_REF
            os.environ["DELETED_REF_TYPE"] = "branch"
            try:
                mod.main(["cancel_closed_pr_runs.py", "--deleted-queue", REPO_FULL])
            except Exception as e:
                self.fail(f"main raised {type(e).__name__}: {e}")
        self.assertEqual(cancelled_ids(fake.calls), [OLD_QUEUE_RUN],
                         "main did not cancel the unmerged deleted group's run alone")


def job_row(conclusion="success", status="completed", steps=()):
    """One job of GET actions/runs/{id}/jobs, cut to the keys a reader of failures needs."""
    return {"name": "a job", "status": status, "conclusion": conclusion,
            "steps": [{"name": "a step", "status": "completed", "conclusion": c} for c in steps]}


KEPT_RUN, PLAIN_RUN = 301, 302


class QueueRedRuns(DeletePath):
    """The run of a pull request the queue dropped for its own red finishes. Every other unmerged run of a deleted branch is
    cancelled as before. No case posts a check run, so the run is judged by its jobs alone, and a failed post changes nothing."""

    def two_runs(self):
        """Two unmerged runs of the deleted branch, whose base was the front of the queue."""
        return [queue_run(KEPT_RUN, QUEUE_PR, OLD_SHA), queue_run(PLAIN_RUN, QUEUE_PR, OLD_SHA, head_sha=THIRD_SHA)]

    def cancelled_with(self, jobs, **changes):
        runs = self.two_runs()
        fake = deleted_fake(runs, jobs=jobs, **changes)
        self.cancel(fake)
        return sorted(cancelled_ids(fake.calls))

    def test_the_front_run_with_a_failed_job_is_not_cancelled(self):
        got = self.cancelled_with({KEPT_RUN: [job_row(), job_row("failure"), job_row(None, "in_progress")],
                                   PLAIN_RUN: [job_row(), job_row("cancelled"), job_row("skipped"), job_row(None, "in_progress")]})
        self.assertIn(PLAIN_RUN, got, "control: a replaced run with no failed job was not cancelled")
        self.assertNotIn(KEPT_RUN, got, "the front entry's run with a failed job was cancelled, so its list of failures is lost")

    def test_a_job_still_running_with_a_failed_step_counts_as_failed(self):
        # The early post is a step of the failing job, so the queue can drop the entry before that job has a conclusion.
        got = self.cancelled_with({KEPT_RUN: [job_row(None, "in_progress", ("success", "failure", None))],
                                   PLAIN_RUN: [job_row(None, "in_progress", ("success", None))]})
        self.assertIn(PLAIN_RUN, got, "control: a run whose running job has no failed step was not cancelled")
        self.assertNotIn(KEPT_RUN, got, "a front run whose failing job had not ended yet was cancelled")

    def test_a_failed_job_past_the_first_page_is_seen(self):
        got = self.cancelled_with({KEPT_RUN: [job_row() for _ in range(100)] + [job_row("failure")]})
        self.assertIn(PLAIN_RUN, got, "control: a replaced run with no job listed was not cancelled")
        self.assertNotIn(KEPT_RUN, got, "a failed job on the second page of jobs was not read")

    def test_a_run_built_on_a_red_entry_is_cancelled(self):
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA)]
        fake = deleted_fake(runs, compare={OLD_SHA: "ahead", group_base(OLD_SHA): "ahead"},
                            jobs={OLD_QUEUE_RUN: [job_row("failure")]})
        self.cancel(fake)
        self.assertEqual(cancelled_ids(fake.calls), [OLD_QUEUE_RUN],
                         "a run whose base commit is not on the base branch was kept: it was not the front entry")

    def test_a_failed_jobs_read_cancels_nothing(self):
        got = self.cancelled_with({}, jobs_read_fails=[KEPT_RUN])
        self.assertEqual(got, [], "a failed jobs read still cancelled a run")

    def test_a_failed_front_read_cancels_nothing(self):
        got = self.cancelled_with({KEPT_RUN: [job_row("failure")]},
                                  compare={OLD_SHA: "ahead", THIRD_SHA: "ahead", group_base(OLD_SHA): None})
        self.assertEqual(got, [], "a failed read of whether the group's base is on the base branch still cancelled a run")


# The gh that QueueFrontLater puts on PATH: FakeGh over a state file, so the script and any process it starts reach one fake.
FAKE_GH_SHIM = """#!%(python)s
import json, sys
sys.path.insert(0, %(here)r)
from test_cancel_on_close import FakeGh
with open(%(state)r, encoding="utf-8") as handle:
    state = json.load(handle)
options = state["options"]
for key in ("jobs", "old_jobs"):
    options[key] = {int(run_id): rows for run_id, rows in options.get(key, {}).items()}
fake = FakeGh(**options)
done = fake(["gh"] + sys.argv[1:])
state["calls"] += fake.calls
state["posted"] += fake.posted
options["check_runs"] = fake.check_runs
with open(%(state)r, "w", encoding="utf-8") as handle:
    json.dump(state, handle)
sys.stdout.write(done.stdout)
sys.stderr.write(done.stderr)
sys.exit(done.returncode)
"""

FRONT_RUN, BEHIND_RUN, STALE_RUN = 303, 304, 305
FRONT_SHA = "f0f0" * 10
BEHIND_SHA = "beef" * 10
NEEDED_JOB, OTHER_NEEDED_JOB = "checks", "checks-mutate-guard"
OUTSIDE_JOB = "checks-windows-guard-2"  # a job of checks.yml that the required check does not need
_RUN_FOLDER = []


def run_url(run_id):
    return f"https://github.com/{REPO_FULL}/actions/runs/{run_id}"


def front_run(run_id=FRONT_RUN, number=OTHER_QUEUE_PR, sha=FRONT_SHA, **changes):
    return queue_run(run_id, number, sha, **dict({"html_url": run_url(run_id)}, **changes))


def front_branch():
    return queue_branch(OTHER_QUEUE_PR, FRONT_SHA)


class QueueFrontLater(unittest.TestCase):
    """A group that turns red while others are ahead of it. The merge ahead deletes a queue branch, and that run of the
    script posts the required check as failed on the new front's head, through actions/ci-done-comment/early_red.py. Each case that
    expects no post first runs the same state without its one defect, and that control posts once."""

    def labels(self):
        """{job id: job name} of checks.yml, with the jobs these cases use asserted to be where they are claimed to be."""
        from all_jobs_passed_rules import needs_of
        text = read_text(os.path.join(REPO, ".github", "workflows", "checks.yml"))
        needed = needs_of(job_block(text, "all-jobs-passed")) or []
        labels = job_labels(text)
        self.assertLessEqual({NEEDED_JOB, OTHER_NEEDED_JOB}, set(needed), "scope: a job used as needed is not needed")
        self.assertNotIn(OUTSIDE_JOB, needed, "scope: the job used as not needed is needed")
        self.assertIn(OUTSIDE_JOB, labels, "scope: the job used as not needed is not in checks.yml")
        return labels

    def row(self, job_id, conclusion="success", status="completed", steps=()):
        return dict(job_row(conclusion, status, steps), name=self.labels()[job_id])

    def red(self, job_id=NEEDED_JOB):
        return [self.row(OTHER_NEEDED_JOB, None, "in_progress"), self.row(job_id, "failure")]

    def state(self, **changes):
        """The fake's options: a replaced group's branch was deleted, the red front is live and running, and one group waits
        behind it. changes replace whole options."""
        runs = [queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA), front_run(),
                front_run(BEHIND_RUN, QUEUE_PR, BEHIND_SHA)]
        options = {"runs": runs, "refs": {front_branch(): FRONT_SHA, queue_branch(QUEUE_PR, BEHIND_SHA): BEHIND_SHA},
                   "compare": {OLD_SHA: "ahead", group_base(OLD_SHA): "behind", group_base(FRONT_SHA): "behind",
                               group_base(BEHIND_SHA): "ahead", FRONT_SHA: "ahead", BEHIND_SHA: "ahead"},
                   "jobs": {FRONT_RUN: self.red()}}
        options.update(changes)
        return options

    def start(self, options):
        """A case folder with the fake gh in bin/ and its state. -> the folder."""
        if not _RUN_FOLDER:
            _RUN_FOLDER.append(_test_temp.run_folder())
        folder = os.path.join(_RUN_FOLDER[0], "front-%d" % len(os.listdir(_RUN_FOLDER[0])))
        os.makedirs(os.path.join(folder, "bin"))
        state = os.path.join(folder, "state.json")
        with open(state, "w", encoding="utf-8") as handle:
            json.dump({"options": options, "calls": [], "posted": []}, handle)
        gh = os.path.join(folder, "bin", "gh")
        with open(gh, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(FAKE_GH_SHIM % {"python": sys.executable, "here": HERE, "state": state})
        os.chmod(gh, 0o755)
        if os.name == "nt":
            with open(gh + ".cmd", "w", encoding="utf-8") as handle:
                handle.write('@"%s" "%%~dp0gh" %%*\n' % sys.executable)
        return folder

    def delete(self, folder, ref=DELETED_REF):
        """Runs the script as the workflow's delete step does. -> (exit code, output, the state with every call so far)."""
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "GH_", "DELETED_"))
               and k not in ("REPO", "GROUP_SHA", "RUN_URL", "CLAUDE_CODE_REMOTE")}
        env.update(PATH=os.path.join(folder, "bin") + os.pathsep + env.get("PATH", ""), GH_TOKEN="t", REPO=REPO_FULL,
                   DELETED_REF=ref, DELETED_REF_TYPE="branch", GITHUB_REPOSITORY=REPO_FULL,
                   GITHUB_SERVER_URL="https://github.com", GITHUB_WORKSPACE=os.path.abspath(REPO))
        got = subprocess.run([sys.executable, SCRIPT, "--deleted-queue", REPO_FULL], env=env, capture_output=True,
                             text=True, errors="replace")
        with open(os.path.join(folder, "state.json"), encoding="utf-8") as handle:
            state = json.load(handle)
        return got.returncode, got.stdout + got.stderr, state

    def run_once(self, **changes):
        return self.delete(self.start(self.state(**changes)))

    def assert_cancel_part_unchanged(self, rc, out, state):
        self.assertEqual(cancelled_ids(state["calls"]), [OLD_QUEUE_RUN],
                         "the cancel part did not cancel the replaced group's run alone: " + out)
        self.assertEqual(rc, 0, "the front check changed the exit code: " + out)

    def assert_control_posts(self):
        rc, out, state = self.run_once()
        self.assertEqual(len(state["posted"]), 1, "control: the red, running front got %d posts, want 1: %s"
                         % (len(state["posted"]), out))

    def assert_no_post(self, **changes):
        self.assert_control_posts()
        rc, out, state = self.run_once(**changes)
        self.assertEqual(state["posted"], [], "a required check was posted: " + out)
        self.assert_cancel_part_unchanged(rc, out, state)

    def test_a_red_running_front_gets_one_failed_required_check(self):
        already = [{"name": self.labels()[NEEDED_JOB], "head_sha": FRONT_SHA, "status": "completed",
                    "conclusion": "failure"}]  # the failed job's own row is no required check
        rc, out, state = self.run_once(check_runs=already)
        self.assertEqual(len(state["posted"]), 1, "the red, running front got %d posts, want 1: %s"
                         % (len(state["posted"]), out))
        got = state["posted"][0]
        url = run_url(FRONT_RUN)
        # copy-of: actions/ci-done-comment/early_red.py: a pin that must not read its subject; this case fails when the two differ
        self.assertEqual(got, {"name": REQUIRED_CHECK, "head_sha": FRONT_SHA, "status": "completed",
                               "conclusion": "failure", "details_url": url,
                               "output[title]": "CI job %s failed" % self.labels()[NEEDED_JOB],
                               "output[summary]": url}, "the post is not early_red.py's post for the front's head")
        self.assert_cancel_part_unchanged(rc, out, state)
        # The cost: no second run list or branch read, and no jobs read for a group behind the front.
        calls = state["calls"]
        self.assertEqual(len(list_calls(calls)), len(ACTIVE), "the run list was read again")
        self.assertEqual(sum(1 for c in calls if path_of(c) == REFS_ROUTE), 1, "the queue branches were read again")
        self.assertEqual([c for c in calls if f"/actions/runs/{BEHIND_RUN}/jobs" in (path_of(c) or "")], [],
                         "the jobs of a group behind the front were read")
        writes = [c for c in calls if CANCEL_RE.fullmatch(path_of(c) or "") or path_of(c) == CHECK_POST_ROUTE]
        self.assertEqual([c for c in calls if c not in writes and not has_get(c)], [], "a read does not say -X GET")

    def test_the_delete_of_a_merged_groups_branch_posts_for_the_new_front(self):
        # The merged group's head is on the base branch, so the cancel part has nothing to cancel.
        rc, out, state = self.run_once(compare={**self.state()["compare"], OLD_SHA: "behind"})
        self.assertEqual(cancelled_ids(state["calls"]), [], "scope: the merged group's run was cancelled: " + out)
        self.assertEqual([p.get("head_sha") for p in state["posted"]], [FRONT_SHA],
                         "the delete of a merged group's branch posted nothing for the new front: " + out)
        self.assertEqual(rc, 0, "the delete ended red: " + out)

    def test_a_running_job_with_a_failed_step_gets_the_post(self):
        rows = [self.row(NEEDED_JOB, None, "in_progress", ("success", "failure", None))]
        rc, out, state = self.run_once(jobs={FRONT_RUN: rows})
        self.assertEqual([p.get("head_sha") for p in state["posted"]], [FRONT_SHA],
                         "a needed job with a failed step got no post: " + out)

    def test_many_deletes_post_once_for_one_group_head(self):
        folder = self.start(self.state())
        first_rc, first_out, state = self.delete(folder)
        self.assertEqual(len(state["posted"]), 1, "control: the first delete made %d posts, want 1: %s"
                         % (len(state["posted"]), first_out))
        # The run's own required check then queues: a newer pending row of the same name.
        path = os.path.join(folder, "state.json")
        with open(path, encoding="utf-8") as handle:
            saved = json.load(handle)
        saved["options"]["check_runs"].append({"name": REQUIRED_CHECK, "head_sha": FRONT_SHA, "status": "queued",
                                               "conclusion": None})
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(saved, handle)
        rc, out, state = self.delete(folder, ref=queue_branch(OTHER_PR, OLD_SHA))
        self.assertEqual(len(state["posted"]), 1, "a second delete posted again for one group head: " + out)
        self.assertEqual(rc, 0, "the second delete ended red: " + out)

    def test_a_front_with_no_failed_job_gets_no_post(self):
        self.assert_no_post(jobs={FRONT_RUN: [self.row(NEEDED_JOB), self.row(OTHER_NEEDED_JOB, None, "in_progress",
                                                                              ("success", None))]})

    def test_a_completed_front_run_gets_no_post(self):
        self.assert_no_post(runs=[queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA), front_run(status="completed")])

    def test_a_red_entry_that_is_not_the_front_gets_no_post(self):
        self.assert_no_post(jobs={FRONT_RUN: [self.row(NEEDED_JOB)], BEHIND_RUN: self.red()})

    def test_a_red_run_at_an_older_head_of_the_front_branch_gets_no_post(self):
        self.assert_no_post(runs=[queue_run(OLD_QUEUE_RUN, QUEUE_PR, OLD_SHA), front_run(),
                                  front_run(STALE_RUN, sha=FRONT_SHA, head_sha=THIRD_SHA)],
                            jobs={FRONT_RUN: [self.row(NEEDED_JOB)], STALE_RUN: self.red()})

    def test_a_failed_job_the_required_check_does_not_need_gets_no_post(self):
        self.assert_no_post(jobs={FRONT_RUN: self.red(OUTSIDE_JOB)})

    def test_a_failed_job_the_groups_own_required_check_does_not_need_gets_no_post(self):
        # The front group's change takes the failing job out of `needs`, so its own all-jobs-passed would pass.
        text = read_text(os.path.join(REPO, ".github", "workflows", "checks.yml"))
        block = job_block(text, "all-jobs-passed")
        dropped, count = re.subn(rf"(?m)^ *- {re.escape(NEEDED_JOB)}\n", "", block, count=1)
        from all_jobs_passed_rules import needs_of
        self.assertEqual((count, set(needs_of(block)) - set(needs_of(dropped))), (1, {NEEDED_JOB}),
                         "scope: the fixture did not drop exactly the one job from needs")
        self.assert_no_post(group_workflows={FRONT_SHA: text.replace(block, dropped)})

    def test_a_cancelled_or_skipped_job_gets_no_post(self):
        self.assert_no_post(jobs={FRONT_RUN: [self.row(NEEDED_JOB, "cancelled"), self.row(OTHER_NEEDED_JOB, "skipped")]})

    def test_a_red_first_attempt_with_a_clean_second_attempt_gets_no_post(self):
        self.assert_no_post(jobs={FRONT_RUN: [self.row(NEEDED_JOB, None, "in_progress")]},
                            old_jobs={FRONT_RUN: self.red()})

    def test_a_failed_read_of_the_front_gets_no_post(self):
        compare = self.state()["compare"]
        broken = {"the front's base": {"compare": {**compare, group_base(FRONT_SHA): None}},
                  "the front run's jobs": {"jobs_read_fails": [FRONT_RUN]},
                  # The read of what the head already carries, which keeps many deletes at one post.
                  "the front head's check runs": {"check_read_fails": True},
                  # The group's own `needs`: the default branch's alone can name a job the group dropped.
                  "the front head's checks.yml": {"workflow_read_fails": True}}
        for label, changes in broken.items():
            with self.subTest(read=label):
                self.assert_no_post(**changes)

    def test_a_failed_post_leaves_the_cancel_and_the_exit_code(self):
        rc, out, state = self.run_once(post_fails=True)
        self.assertEqual(len(state["posted"]), 1, "control: the post was tried %d times, want 1: %s"
                         % (len(state["posted"]), out))
        self.assert_cancel_part_unchanged(rc, out, state)


class ParserControl(unittest.TestCase):
    """Checks the readers WorkflowShape uses, on lane-touched-tests.yml. So a red WorkflowShape case points at
    cancel-on-close.yml, never at a reader."""

    def test_reads_the_triggers_of_lane_touched_tests(self):
        self.assertEqual(triggers(read_text(CONTROL_WORKFLOW)),
                         {"pull_request": ["opened", "synchronize", "reopened", "converted_to_draft"]})

    def test_reads_the_top_permissions_of_lane_touched_tests(self):
        self.assertEqual(mapping_at(read_text(CONTROL_WORKFLOW).split("\n"), "permissions", 0), {"contents": "read"})

    def test_reads_the_job_names_of_lane_touched_tests(self):
        self.assertEqual(job_names(read_text(CONTROL_WORKFLOW)), ["touched", "run"])

    def test_reads_the_checkout_persist_flag_of_lane_touched_tests(self):
        job = job_block(read_text(CONTROL_WORKFLOW), "touched")
        self.assertTrue(checkout_steps(job), "no checkout step read in the touched job")
        for st in checkout_steps(job):
            self.assertEqual(step_with(st).get("persist-credentials"), "false")

    def test_a_block_list_of_types_is_read(self):
        self.assertEqual(triggers("on:\n  pull_request:\n    types:\n      - closed\n"), {"pull_request": ["closed"]})

    def test_a_flow_permissions_map_with_a_comment_is_read(self):
        text = "# permissions: write-all\npermissions: {contents: read}  # read only\n"
        self.assertEqual(mapping_at(text.split("\n"), "permissions", 0), {"contents": "read"})

    def test_a_trailing_comment_on_types_is_dropped(self):
        self.assertEqual(triggers("on:\n  pull_request:\n    types: [closed]  # pull_request_target\n"),
                         {"pull_request": ["closed"]})


class ScannerTraps(unittest.TestCase):
    """The shell and trigger readers must tell a comment from text. An opener inside quotes is text, a real comment is
    dropped, and a lone quote hides nothing. WorkflowShape relies on each of these."""

    def test_a_comment_opener_inside_double_quotes_is_text(self):
        self.assertIn(SCRIPT_CALL, shell_code('echo "# x" && python3 ' + SCRIPT_CALL))

    def test_a_lone_quote_in_a_word_does_not_hide_a_comment(self):
        self.assertNotIn(SCRIPT_CALL, shell_code("echo don't # python3 " + SCRIPT_CALL))

    def test_a_lone_quote_does_not_hide_a_call(self):
        self.assertIn(SCRIPT_CALL, shell_code("echo don't && python3 " + SCRIPT_CALL))

    def test_a_trailing_shell_comment_is_dropped(self):
        self.assertNotIn(SCRIPT_CALL, shell_code("echo ok  # python3 " + SCRIPT_CALL))

    def test_a_one_line_run_comment_with_a_space_before_it_hides_the_call(self):
        step = "      - name: Cancel\n        run: echo ok # python3 " + SCRIPT_CALL + "\n"
        self.assertFalse(calls_script(step))

    def test_a_one_line_run_opener_with_no_space_before_it_is_text(self):
        step = '      - name: Cancel\n        run: echo "#x" && python3 ' + SCRIPT_CALL + "\n"
        self.assertTrue(calls_script(step))

    def test_a_block_run_with_an_opener_in_quotes_is_a_call(self):
        step = '      - name: Cancel\n        run: |\n          echo "# x" && python3 ' + SCRIPT_CALL + "\n"
        self.assertTrue(calls_script(step))

    def test_a_comment_line_in_a_block_is_no_call(self):
        step = "      - name: Cancel\n        run: |\n          # python3 " + SCRIPT_CALL + "\n          echo ok\n"
        self.assertFalse(calls_script(step))

    def test_a_block_goes_on_past_a_comment_line(self):
        step = "      - name: Cancel\n        run: |\n          # note\n          python3 " + SCRIPT_CALL + "\n"
        self.assertTrue(calls_script(step))

    def test_a_block_ends_at_the_next_step_key(self):
        step = "      - name: Cancel\n        run: |\n          echo start\n        name: python3 " + SCRIPT_CALL + "\n"
        self.assertFalse(calls_script(step))

    def test_a_lone_quote_in_a_step_name_is_no_run(self):
        step = "      - name: Don't run python3 " + SCRIPT_CALL + "\n        shell: bash\n"
        self.assertFalse(calls_script(step))

    def test_a_comment_line_in_the_trigger_block_is_no_trigger(self):
        text = "on:\n  # pull_request_target: not a trigger\n  pull_request:\n    types: [closed]\n"
        self.assertEqual(triggers(text), {"pull_request": ["closed"]})

    def test_a_lone_quote_in_a_trigger_comment_is_no_trigger(self):
        text = "on:\n  # don't use pull_request_target\n  pull_request:\n    types: [closed]\n"
        self.assertEqual(triggers(text), {"pull_request": ["closed"]})


if __name__ == "__main__":
    unittest.main()
