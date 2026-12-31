#!/usr/bin/env python3
"""CLI tests for the scope detector (.github/scripts/ci-scope.sh) and the mod test runner (.github/scripts/mod-tests.sh).

Each scope case builds a scratch git repo, commits a base, commits the changed paths, runs the script
with EVENT and BASE_SHA set, and reads the name=value lines it wrote to $GITHUB_OUTPUT.
CI_SCOPE overrides the script path (for a successor). Needs bash on PATH. The mod runner cases build a
scratch tree with a copy of mod-tests.sh and run it there; they need node on PATH.

Output names pinned (the `scope` job re-exports them as job outputs):
  JOB_FLAGS  one per check job except the lint job `checks`: checks_windows, checks_windows_merge,
             checks_windows_rest, checks_macos, shell_macos, pointer_windows
  STEP_FLAGS code, guard, sweep, mods, shoot (the suite flags; shoot turns on the checks-shoot and checks-waiting-page jobs)
  LINT_FLAGS lint_red_run, lint_plan_refuter, lint_ruling_kind, lint_comment_narration (the four pull-request lint steps of
             the `checks` job; LintStepScope and LintStepWorkflow pin them)
  records_only_skip  true exactly when the records-only shortcut forced the 13 flags off (RecordsOnlyPush pins it)
  records_only_short_run  true exactly when no test flag is on (RecordsOnlyShortRun pins it; the heavy jobs skip on it)
  DOC_FLAGS  doc_decisions, doc_rules, doc_skills, doc_agents, doc_glossary, doc_map, doc_other, doc_any (DocGroups pins them)
  pr_full    false on a draft pull_request (env DRAFT=true) and on a pull_request whose base has a merge_queue rule; true on any
             other event, whatever QUEUE_PROVEN is (owner, 01:18 CST Dec 14), and on a failed rules read
             (FastPrFlag pins the draft and queue rules, QueueProvenFlag that QUEUE_PROVEN changes no flag; the stub gh answers the rules read)
  draft_unqueued  true only on a draft pull_request whose base is not known to have a merge_queue rule, a failed read included
             (the rules read runs on every pull_request run, a draft's too; the draft cases of FastPrFlag read it)
  install_pr true on a ready pull_request whose run sets the code flag, or whose diff is empty or unreadable; false on a draft and on
             every other run (InstallPrFlag pins it, with a queue rule set and without)

Run with:  python3 lint/test_ci_scope.py -v
"""
import ast
import fnmatch
import json
import os
import re
from collections import defaultdict
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
sys.path.append(os.path.join(HERE, "..", "hooks"))  # append: no hook module shadows one this suite imports
import tracked_tree  # noqa: E402  copies the script under test into a scratch tree; rm_tree removes the run folder
import test_nowindow  # noqa: E402  the one home of the whole-repo walk's skip list (SKIP_DIRS)
import mutate_guard  # noqa: E402  the one home of the path-call names the selector reads (_PATH_NAMES, hooks/mutate_guard.py)
from pin_files import import_closure, imported_names, repo_module  # noqa: E402,F401  the one import walk (hooks/pin_files.py); test_guard_inputs imports it from here
import merge_tool_copy  # noqa: E402  the merge tool's source files: merge.py and each merge/merge_*.py (testing/merge_tool_copy.py)
import workflow_steps  # noqa: E402  the module whose touched_step_flags a case below reads
from workflow_steps import (  # noqa: E402  the one home of the step parser and of the if: reader
    SUITE_CMD, if_env, job_block, job_if, job_runs, job_workflow, starting_flags, step_blocks, step_commands, step_key,
    step_runs, suite_paths, picked_flags, _IfParser)
from workflow_steps import _IF_FUNCTIONS, _IF_TOKEN, _as_text, _truthy  # noqa: E402,F401  private helpers of the if: reader, kept importable here
import test_green_head as green_reader  # noqa: E402  the one home of a checks run as the runs read lists it (checks_run)
import test_windows_split as split  # noqa: E402  the one home of the checks.yml reader and the `if:` evaluator (eval_with)
SCRIPT = os.environ.get("CI_SCOPE") or os.path.join(HERE, "..", ".github", "scripts", "ci-scope.sh")
JOB_FLAGS = ["checks_windows", "checks_windows_merge", "checks_windows_rest", "checks_macos", "shell_macos", "pointer_windows"]
STEP_FLAGS = ["code", "guard", "sweep", "mods", "shoot"]
# Flags derived from others, kept out of JOB_FLAGS so the exact-set cases below stay about the base flags:
# checks_windows_sweep is set with checks_windows_rest, except for the waiting-page files that only a rest suite reads (the
# script header names them). checks_guard is set when both `code` and `guard` are set, or directly by the arm for
# actions/playwright-setup and .github/shoot (the paths checks-guard installs from).
DERIVED_FLAGS = ["checks_windows_sweep", "checks_guard"]
ALL = JOB_FLAGS + STEP_FLAGS
# install_pr is not in ALL: a draft, a push and a merge group set it false, so the exact-set cases derive it with with_install_pr.
INSTALL_PR = "install_pr"


def with_install_pr(want, event="pull_request", draft=False):
    """-> the sorted flag names in `want`, with install_pr added where ci-scope.sh sets it: on a ready pull_request whose `code` flag is in
    `want`. Derived from `code`, so no exact-set case lists install_pr by hand; each case compares against it, so a wrong value still fails."""
    names = set(want)
    if event == "pull_request" and not draft and "code" in names:
        names.add(INSTALL_PR)
    return sorted(names)


BASH = shutil.which("bash")
# This module's run folder (test-temp-standard). run() makes its scratch repos under it; the module teardown removes it.
RUN_DIR = None


def setUpModule():
    global RUN_DIR
    RUN_DIR = _test_temp.run_folder()


def tearDownModule():
    tracked_tree.rm_tree(RUN_DIR)


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


GUARD_INPUTS_REL = ".github/guard-inputs.txt"  # the one list of guard inputs (ci-scope.sh's windows_guard reads it)
REAL_GUARD_INPUTS = "real"  # run()'s guard_inputs default: the repo's own list is copied into the base when the repo has one
GUARD_SET_REL = "hooks/guard-set.txt"  # the one list of the guard set's files (ci-scope.sh's guard arm reads it)


# hooks/mutate_guard.py names the files the guard suite reads beside its hooks folder (GUARD_READ_FILES). The case that checks
# them reads that list from the module with ast, never a copy: importing the module loads the guard family.
MUTATE_GUARD = os.path.join(HERE, "..", "hooks", "mutate_guard.py")


GUARD_READS = "GUARD_READ_FILES"
GUARD_FOLDERS = "GUARD_READ_FOLDERS"
# The list methods that change a list, and the dunder names that do the same when called by name. A call to any other method
# (.index, .count) reads the list and changes nothing.
GUARD_MUTATORS = frozenset(("append", "extend", "insert", "remove", "pop", "clear", "sort", "reverse",
                            "__setitem__", "__delitem__", "__iadd__"))


def _is_guard_name(node, name=GUARD_READS):
    return isinstance(node, ast.Name) and node.id == name


def _guard_reads_binds(stmt, name=GUARD_READS):
    """True when the top-level statement `stmt` is the one plain assignment of `name`."""
    return isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and _is_guard_name(stmt.targets[0], name)


def _guard_reads_change(stmt, name=GUARD_READS):
    """-> how the top-level statement `stmt` rebinds or mutates `name`, or '' when it does neither. A def or class
    body counts too: a later call can rebind the name through it."""
    for node in ast.walk(stmt):
        if isinstance(node, ast.AugAssign) and _is_guard_name(node.target, name):
            return "changed by +="
        if isinstance(node, ast.AnnAssign) and _is_guard_name(node.target, name):
            return "annotated"
        if _is_guard_name(node, name) and not isinstance(node.ctx, ast.Load):
            return "rebound"
        if isinstance(node, ast.Subscript) and not isinstance(node.ctx, ast.Load) and _is_guard_name(node.value, name):
            return "changed by an item store"
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and _is_guard_name(node.func.value, name)
                and node.func.attr in GUARD_MUTATORS):
            return "mutated by .%s()" % node.func.attr
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
            return "rebound by a def or class"
        if isinstance(node, ast.alias) and (node.asname or node.name).split(".")[0] == name:
            return "rebound by an import"
    return ""


def _guard_binding(name):
    """-> the one plain assignment of `name` in hooks/mutate_guard.py, read whole: a non-empty tuple or list literal, and no other
    top-level statement that rebinds or mutates the name. Each failure names its line."""
    with open(MUTATE_GUARD, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=MUTATE_GUARD)
    bound = None
    for stmt in tree.body:
        if _guard_reads_binds(stmt, name):
            if bound is not None:
                raise AssertionError(f"{MUTATE_GUARD} line {stmt.lineno}: {name} is assigned a second time, "
                                     "so the reader cannot read it whole")
            bound = stmt
            continue
        how = _guard_reads_change(stmt, name)
        if how:
            raise AssertionError(f"{MUTATE_GUARD} line {stmt.lineno}: {name} is {how}, "
                                 "so the reader cannot read it whole")
    if bound is None:
        raise AssertionError(f"{MUTATE_GUARD}: no plain assignment of {name}")
    if not isinstance(bound.value, (ast.Tuple, ast.List)) or not bound.value.elts:
        raise AssertionError(f"{MUTATE_GUARD} line {bound.lineno}: {name} is not a non-empty tuple or list literal")
    return bound


def guard_read_files():
    """-> the paths GUARD_READ_FILES names in hooks/mutate_guard.py, as git names them ('/' between parts). The reader reads the
    name whole or fails, and each failure names its line: one plain assignment of a non-empty tuple or list of os.path.join
    calls on string literals, and no other top-level statement that rebinds or mutates the name."""
    paths = []
    for elt in _guard_binding(GUARD_READS).value.elts:
        parts = [a.value for a in getattr(elt, "args", []) if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        if not (isinstance(elt, ast.Call) and parts and len(parts) == len(elt.args)):
            raise AssertionError(f"{MUTATE_GUARD} line {elt.lineno}: GUARD_READ_FILES entry is not os.path.join of string "
                                 f"literals: {ast.unparse(elt)}")
        paths.append("/".join(parts))
    return paths


def guard_read_folders():
    """-> the folders GUARD_READ_FOLDERS names in hooks/mutate_guard.py: a non-empty tuple or list of string literals, read whole
    as guard_read_files reads its list."""
    folders = []
    for elt in _guard_binding(GUARD_FOLDERS).value.elts:
        if not (isinstance(elt, ast.Constant) and isinstance(elt.value, str)):
            raise AssertionError(f"{MUTATE_GUARD} line {elt.lineno}: GUARD_READ_FOLDERS entry is not a string literal: "
                                 f"{ast.unparse(elt)}")
        folders.append(elt.value)
    return folders


# The fast-PR flag (plan D of the queue builds): the scope job writes PR_FULL false on a draft pull_request (DRAFT=true: the draft run keeps the
# lint family on GitHub) and on a pull_request whose base has a merge_queue rule. The script reads the base's rules once, through `gh api repos/$REPO/rules/branches/main`; run() answers that read with a stub gh
# on PATH, whose rules are the `rules` argument of run(): one of the three texts below, or None for a failed read.
PR_FULL = "pr_full"
PLAIN_RULES = '[{"type":"required_status_checks","parameters":{"required_status_checks":[]}}]'  # a base with no queue rule
QUEUE_RULES = ('[{"type":"required_status_checks","parameters":{"required_status_checks":[]}},'
               '{"type":"merge_queue","parameters":{"merge_method":"MERGE","max_entries_to_build":5}}]')
NO_RULES = "[]"  # a base with no rules at all
GH_STUB = """#!/usr/bin/env bash
# Test stub for gh. The scope job's reads answer from fixture files: the base's rules from $GH_STUB_RULES, the checks workflow's runs
# from $GH_STUB_RUNS, and a run's jobs from $GH_STUB_JOBS/<run id>.json (draft_proven's read). A missing file is a failed read.
case "$*" in
  *rules/branches/main*) exec cat "$GH_STUB_RULES" ;;
  *actions/workflows/*/runs*) exec cat "$GH_STUB_RUNS" ;;
  *actions/runs/*/jobs*) all="$*"; id=${all#*actions/runs/}; id=${id%%/*}; exec cat "$GH_STUB_JOBS/$id.json" ;;
esac
echo "gh stub: unexpected call: $*" >&2
exit 1
"""


def run(paths, event="pull_request", base="auto", existing=(), landed=None, head_ref="", green=None,
        green_sibling=False, green_head=None, contents=None, green_contents=None, facts=None, merged=None, moves=None,
        guard_inputs=REAL_GUARD_INPUTS, scope_files=None, proven=False, modes=(), guard_set=None, rules=PLAIN_RULES, draft=False,
        queue_proven=None, pr_action=None, runs=None, jobs=None, base_texts=None, script=None, selector_limit=None, hang_seconds=None,
        timeout=None, unread=()):
    """-> {name: 'true'|'false'} the script wrote. `pr_action` is PR_ACTION (a ready run's `ready_for_review`) and sets PR_HEAD to HEAD. `runs`
    is the checks workflow's run list for the reads of draft_proven (a run whose head_sha is `HEAD` gets this case's head), and `jobs` maps a
    run id to {job: conclusion}; the run that asks is GITHUB_RUN_ID 9, and PR is 7. Without `runs` that read fails. `paths` are committed on top of one base commit. `scope_files` (a list of paths), when
    given, is SCOPE_FILES: the script reads those paths in place of the diff, with the same BASE_SHA range as the other cases. `head_ref` is HEAD_REF,
    empty when not given, so no HEAD_REF of the caller's environment reaches the script. `base` is BASE_SHA: "auto" is the base
    commit (the pull request's base), and "head" (HEAD itself), "green" (the `green` commit) and "sibling" (a commit off the base
    that HEAD does not descend from) name those commits; "pre" is the base commit itself, the commit `merged` branches off, which is the
    proven base of a push whose merge commit brings that branch in; any other value is BASE_SHA as given. A push gets no BASE_SHA under "auto"
    unless `proven` is set: that is the push base a proven run hands over, and with none a push runs every flag (decision
    push-skip-on-proven-tree). `moves` maps an old path to its new one, or to None for a delete: the old path is in the base, and a
    move keeps the content, so git sees a rename. `unread` (a list of paths) removes each one's base blob before the script runs,
    so its base text cannot be read while the names-only diff still lists it.
    `modes` (a list of paths) sets each one's executable bit in the head commit, so a mode-only change keeps the text.
    `guard_inputs` is the text of .github/guard-inputs.txt in the base: the repo's own list by default (none when the repo has
    no list yet), a text in its place, or None for no list at all (the gate's unreadable case).
    `guard_set` is the guard-set manifest (hooks/guard-set.txt) in the base: None is the repo's own file (none when the repo has
    none yet), a list is those entries, one per line, in its place (an empty list is an empty file), and False is no file (the unreadable case).
    `green` (a list of paths) is the pull request's earlier head, committed before the head commit, so the whole diff against
    the base holds it too. `green_sibling` puts that earlier head on a branch off the base instead: a commit HEAD does not
    descend from. GREEN_HEAD is the earlier head's sha (empty when there is none) unless `green_head` gives another value.
    `contents` maps a path to its text, in place of "changed". `green_contents` maps a path to its text in the earlier head, in
    place of its `contents` text, so a delta can change one file between the two heads. `merged` (a list of paths) is a base change the pull request did
    not make: a commit off the base that adds them, merged into the head with --no-ff, so HEAD is a merge commit as in CI.
    BASE_SHA is then that base commit, and PR_HEAD is the head commit's sha. Without `merged`, PR_HEAD is unset, whatever the
    caller's environment holds. `facts`, a dict, is filled with the earlier head's `green` sha, the `delta` and `delta_head`
    (git diff --name-only --no-renames GREEN_HEAD HEAD), `delta_pr_head` (the same to the head commit) and `ancestor`
    (GREEN_HEAD is an ancestor of HEAD). `rules` is the base's rules JSON the stub gh answers the scope job's read with (PLAIN_RULES
    by default, so the other cases see no queue rule); None makes that read fail. GH_TOKEN and REPO are set as the workflow sets them,
    and a caller's GH_REPO never reaches the script. `queue_proven` is QUEUE_PROVEN (nightly-skip's queue_proven output), None when not
    given; a caller's QUEUE_PROVEN never reaches the script.
    `base_texts` maps a path in `existing` to its base text, in place of "old\\n". `script` is the ci-scope.sh to run (a successor tree's
    copy, with its own hooks/mutate_guard.py stub: successor_tree). `selector_limit` sets CI_SCOPE_SELECTOR_LIMIT, the seconds the
    selector may run; `hang_seconds` sets VERDICT_HANG_SECONDS, the seconds of silence the hang stop allows (a caller's value never
    reaches the script). `timeout` is the test's own hang guard on the run, not a setting of the script."""
    contents = contents or {}
    green_texts = {**contents, **(green_contents or {})}  # the earlier head's text: its own, else the head's
    moves = moves or {}
    with tempfile.TemporaryDirectory(dir=RUN_DIR) as d:
        git(d, "init", "-q")
        git(d, "config", "user.email", "t@t")
        git(d, "config", "user.name", "t")
        git(d, "config", "commit.gpgsign", "false")
        # No background gc or maintenance after a commit: it can write into .git while the temp dir is removed.
        git(d, "config", "gc.auto", "0")
        git(d, "config", "maintenance.auto", "false")
        open(os.path.join(d, "seed.txt"), "w").write("seed\n")
        # The base holds landed-dirs.txt: the repo's own, or `landed` (a list of dir names) in its place.
        with open(os.path.join(HERE, "..", "landed-dirs.txt")) as f:
            real = f.read()
        open(os.path.join(d, "landed-dirs.txt"), "w").write(real if landed is None else chr(10).join(landed) + chr(10))
        # The base holds the guard inputs list the same way: the repo's own, `guard_inputs` in its place, or none.
        if guard_inputs == REAL_GUARD_INPUTS:
            guard_inputs = open(os.path.join(HERE, "..", GUARD_INPUTS_REL)).read() if os.path.isfile(
                os.path.join(HERE, "..", GUARD_INPUTS_REL)) else None
        if guard_inputs is not None:
            os.makedirs(os.path.join(d, ".github"), exist_ok=True)
            open(os.path.join(d, GUARD_INPUTS_REL), "w").write(guard_inputs)
        # The base holds the guard-set manifest the same way.
        real_set = os.path.join(HERE, "..", GUARD_SET_REL)
        if guard_set is None:
            set_text = open(real_set).read() if os.path.isfile(real_set) else None
        else:
            set_text = None if guard_set is False else "".join(f"{name}\n" for name in guard_set)
        if set_text is not None:
            os.makedirs(os.path.join(d, "hooks"), exist_ok=True)
            open(os.path.join(d, GUARD_SET_REL), "w").write(set_text)
        for p in list(existing) + list(moves):  # in the base commit, so the head commit modifies, moves or deletes them
            os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True)
            open(os.path.join(d, p), "w").write((base_texts or {}).get(p, "old\n"))
        git(d, "add", "-A")
        git(d, "commit", "-qm", "base")
        sha = git(d, "rev-parse", "HEAD")
        side_sha = ""
        if base == "sibling":  # a commit off the base line that HEAD does not descend from
            git(d, "checkout", "-q", "-b", "side-base")
            open(os.path.join(d, "side.txt"), "w").write("side\n")
            git(d, "add", "-A")
            git(d, "commit", "-qm", "side base")
            side_sha = git(d, "rev-parse", "HEAD")
            git(d, "checkout", "-q", "-")
        for old, new in moves.items():
            os.remove(os.path.join(d, old))
            if new is not None:
                os.makedirs(os.path.dirname(os.path.join(d, new)), exist_ok=True)
                open(os.path.join(d, new), "w").write((base_texts or {}).get(old, "old\n"))
        def write(names, texts=contents):
            for p in names:
                full = os.path.join(d, p)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                open(full, "w", encoding="utf-8").write(texts.get(p, "changed\n"))  # the BOM rows need the exact bytes, whatever the locale
        green_sha = ""
        if green is not None and green_sibling:
            git(d, "checkout", "-q", "-b", "side")
            write(green, green_texts)
            git(d, "add", "-A")
            git(d, "commit", "-qm", "earlier head")
            green_sha = git(d, "rev-parse", "HEAD")
            git(d, "checkout", "-q", "-")
            # HEAD's line gets the same paths in a commit of its own, so the two trees differ by `paths` alone.
            write(green, green_texts)
            git(d, "add", "-A")
            git(d, "commit", "-qm", "pr code")
        elif green is not None:
            write(green, green_texts)
            git(d, "add", "-A")
            git(d, "commit", "-qm", "earlier head", "--allow-empty")
            green_sha = git(d, "rev-parse", "HEAD")
        write(paths)
        git(d, "add", "-A")
        for m in modes:  # `modes`: the paths whose executable bit the head commit sets (a mode-only change, with the text unchanged)
            git(d, "update-index", "--chmod=+x", m)
        git(d, "commit", "-qm", "head", "--allow-empty")
        head_sha = git(d, "rev-parse", "HEAD")
        base_sha = sha if base == "auto" else {"head": head_sha, "sibling": side_sha, "green": green_sha, "pre": sha}.get(base, base)
        if merged is not None:
            git(d, "checkout", "-q", "-b", "base-moved", sha)
            write(merged)
            git(d, "add", "-A")
            git(d, "commit", "-qm", "base change", "--allow-empty")
            if base == "auto":
                base_sha = git(d, "rev-parse", "HEAD")
            git(d, "checkout", "-q", "-")
            git(d, "merge", "-q", "--no-ff", "--no-edit", "base-moved")
        if event == "push" and base == "auto" and not proven:
            base_sha = ""  # no proven base for this push: the ruling runs every flag, as before the proven base existed
        out = os.path.join(d, "..", f"out-{os.getpid()}.txt")
        env = dict(os.environ, EVENT=event, GITHUB_OUTPUT=out, HEAD_REF=head_ref,
                   BASE_SHA=base_sha, GREEN_HEAD=green_sha if green_head is None else green_head)
        env.pop("DRAFT", None)  # a caller's value never reaches the script; only `draft` sets it (the draft run, ci-scope.sh's pr_full)
        if draft:
            env["DRAFT"] = "true"
        env.pop("PR_HEAD", None)  # a caller's value never reaches the script; only `merged` or `pr_action` sets it
        if merged is not None or pr_action is not None:
            env["PR_HEAD"] = head_sha
        env.pop("PR_ACTION", None)  # a caller's value never reaches the script; only `pr_action` sets it
        if pr_action is not None:
            env["PR_ACTION"] = pr_action
        env["PR"], env["GITHUB_RUN_ID"] = "7", "9"  # the pull request and the run that asks, which green-head.sh reads for draft_proven
        env.pop("QUEUE_PROVEN", None)  # a caller's value never reaches the script; only `queue_proven` sets it
        if queue_proven is not None:
            env["QUEUE_PROVEN"] = queue_proven
        env.pop("SCOPE_FILES", None)  # a caller's value never reaches the script; only `scope_files` sets it
        if scope_files is not None:
            env["SCOPE_FILES"] = "\n".join(scope_files)
        env.pop("CI_SCOPE_SELECTOR_LIMIT", None)  # a caller's value never reaches the script; only `selector_limit` sets it
        if selector_limit is not None:
            env["CI_SCOPE_SELECTOR_LIMIT"] = str(selector_limit)
        env.pop("VERDICT_HANG_SECONDS", None)  # a caller's value never reaches the script; only `hang_seconds` sets it
        if hang_seconds is not None:
            env["VERDICT_HANG_SECONDS"] = str(hang_seconds)
        # The scope job's rules read: a stub gh first on PATH answers it from a fixture file, and the workflow's REPO and GH_TOKEN are set.
        # The stub folder sits beside the scratch repo, under the run folder, and is removed after the script runs.
        stub_dir = os.path.join(d, "..", f"gh-stub-{os.getpid()}")
        shutil.rmtree(stub_dir, ignore_errors=True)
        os.makedirs(stub_dir)
        with open(os.path.join(stub_dir, "gh"), "w", encoding="utf-8") as f:
            f.write(GH_STUB)
        os.chmod(os.path.join(stub_dir, "gh"), 0o755)
        rules_file = os.path.join(stub_dir, "rules.json")
        if rules is not None:
            with open(rules_file, "w", encoding="utf-8") as f:
                f.write(rules)
        runs_file = os.path.join(stub_dir, "runs.json")  # missing when `runs` is None: the runs read fails, as a gh error does
        if runs is not None:
            with open(runs_file, "w", encoding="utf-8") as f:
                f.write(json.dumps({"workflow_runs": [dict(r, head_sha=head_sha) if r["head_sha"] == "HEAD" else r for r in runs]}))
        jobs_dir = os.path.join(stub_dir, "jobs")
        os.makedirs(jobs_dir)
        for run_id, results in (jobs or {}).items():
            with open(os.path.join(jobs_dir, f"{run_id}.json"), "w", encoding="utf-8") as f:
                f.write(json.dumps({"jobs": [{"name": n, "status": "completed", "conclusion": c} for n, c in results.items()]}))
        env["PATH"] = stub_dir + os.pathsep + env.get("PATH", "")
        env["GH_STUB_RULES"] = rules_file if rules is not None else os.path.join(stub_dir, "unread.json")  # missing: the read fails
        env["GH_STUB_RUNS"] = runs_file
        env["GH_STUB_JOBS"] = jobs_dir
        env["GH_TOKEN"] = "test-token"
        env["REPO"] = "owner/repo"
        env.pop("GH_REPO", None)
        if facts is not None and green_sha:
            delta_head = git(d, "diff", "--name-only", "--no-renames", green_sha, "HEAD").split()
            facts.update(green=green_sha, delta=delta_head, delta_head=delta_head,
                         delta_pr_head=git(d, "diff", "--name-only", "--no-renames", green_sha, head_sha).split(),
                         ancestor=subprocess.run(["git", "merge-base", "--is-ancestor", green_sha, "HEAD"],
                                                 cwd=d).returncode == 0)
        for p in unread:
            blob = git(d, "rev-parse", f"{sha}:{p}")
            loose = os.path.join(d, ".git", "objects", blob[:2], blob[2:])
            os.chmod(loose, 0o644)  # git writes it read-only, which Windows will not remove
            os.remove(loose)
            assert subprocess.run(["git", "show", f"{sha}:{p}"], cwd=d, capture_output=True).returncode != 0, f"scope: {p} still reads"
            assert p in git(d, "diff", "--name-only", "--no-renames", sha, "HEAD").split(), f"scope: the diff lost {p}"
        r = subprocess.run([BASH, os.path.abspath(script or SCRIPT)], cwd=d, env=env, capture_output=True, text=True, timeout=timeout)
        shutil.rmtree(stub_dir, ignore_errors=True)
        assert r.returncode == 0, r.stdout + r.stderr
        # A line keeps its spaces: the suites value is a padded list (" a b "), and a split on spaces would lose the padding.
        with open(out, encoding="utf-8") as f:
            lines = f.read().splitlines()
        os.remove(out)
        return dict(l.split("=", 1) for l in lines if "=" in l)


@unittest.skipUnless(BASH, "bash not on PATH")
class DerivedFlags(unittest.TestCase):
    PATHS = [["hooks/guard.py"], ["hooks/test_guard.py"], ["janitor/sweep.py"], ["hooks/test_config_watch.py"], ["merge/merge.py"],
             ["README.md"], ["skills/ci-hygiene/SKILL.md"], ["bin/ios-ship"], ["lint/layout.json"], ["actions/stamp/stamp.mjs"],
             ["install.ps1"], ["unlisted/new-file.txt"], ["bin/verdict"], ["settings.json"], ["bin/shoot"]]

    def check(self, got):
        for n in DERIVED_FLAGS:
            self.assertIn(n, got, f"output {n} missing: {got}")
        self.assertEqual(got["checks_windows_sweep"], got["checks_windows_rest"], got)
        # PATHS touch neither direct arm, so the both-flags rule is the whole rule for them.
        both = got["code"] == "true" and got["guard"] == "true"
        self.assertEqual(got["checks_guard"], "true" if both else "false", got)

    def test_sweep_flag_follows_rest_and_guard_flag_needs_code_and_guard(self):
        seen = set()
        for paths in self.PATHS:
            for event in ("pull_request", "push"):
                with self.subTest(paths=paths, event=event):
                    got = run(paths, event=event)
                    self.check(got)
                    seen.add((got["checks_windows_rest"], got["checks_guard"]))
        # The sample reaches both ends: everything on, and a docs-only change with everything off.
        self.assertTrue({("true", "true"), ("false", "false")} <= seen, seen)

    def test_unreadable_diff_turns_the_derived_flags_on(self):
        self.check(run(["hooks/guard.py"], base="0" * 40))
        self.assertEqual(run(["hooks/guard.py"], base="0" * 40)["checks_guard"], "true")


# The export suite (skills/waiting-page/test_export_page.py) runs in checks-shoot, in a step that runs only on `shoot`. The walk below
# lists the repo files the suite reaches. Each of them must set `shoot` alone.
EXPORT_SUITE = "skills/waiting-page/test_export_page.py"
# The four folders the suite's modules put on sys.path. A bare module name resolves to a file in one of them, and any other
# name (a stdlib module, a function) resolves to nothing, so the walk counts repo files only. The sim-test closure (SIM_SUITE_ROOTS)
# puts the same folders on sys.path, so its walk reads this list too.
EXPORT_SUITE_DIRS = ("skills/waiting-page", "lint", "hooks", "janitor")
# Run or read by the suite, never imported, so the walk cannot reach them. lint/layout.json is read at run time by
# lint/layout.py artifacts(), which the export calls.
EXPORT_SUITE_FILES = ("skills/waiting-page/check_designs.mjs", "skills/waiting-page/page.html", "lint/layout.json")
# The sim-test suite (lint/test_sim_test.sh) runs bin/sim-test beside the real bin/sim-lease, copies hooks/_nowindow.py (copy_tool),
# runs hooks/sim_boot_record.py by path (bin/sim-test) and loads hooks/guard_load_brake.py through sim-lease. The walk starts from these.
# bin/compile-queue is a root too: bin/sim-test calls it when it is present, and it imports hooks/compile_queue.py.
SIM_SUITE_ROOTS = ("bin/sim-lease", "hooks/_nowindow.py", "hooks/sim_boot_record.py", "hooks/guard_load_brake.py", "bin/compile-queue")
# Run or read by the sim-test suite and never imported, so the walk cannot reach them: the suite and its script, the noise list (copy_tool
# copies it), and the limits JSON that hooks/limits.py reads.
SIM_SUITE_FILES = ("bin/sim-test", "lint/test_sim_test.sh", "bin/sim-noise-services", "hooks/limits.json")
# Other shell-macos suites read these hooks/ modules, and the walk does not reach them. hooks/test_install_src.sh runs config_watch.py by
# path (`python3 -B "$cfg/hooks/config_watch.py"`), and install.sh stamps launch_guard.py (LAUNCHER_NAME). Each one's edit must set shell_macos.
SHELL_MACOS_SUITE_FILES = ("hooks/config_watch.py", "hooks/launch_guard.py")


REPO = os.path.realpath(os.path.join(HERE, ".."))


def export_suite_files():
    """-> the repo files the export suite reaches, sorted: its import closure from its own file, plus EXPORT_SUITE_FILES."""
    return sorted(import_closure(REPO, [EXPORT_SUITE], EXPORT_SUITE_DIRS) | set(EXPORT_SUITE_FILES))


def hook_modules():
    """-> the hooks/*.py modules that are not test modules, as hooks/<name>.py, sorted. A test module is test_*.py, the arm's hooks/test_*
    exclusion in ci-scope.sh. guard's is_test_rel would also drop case_runner_test.py and tool_lists_test.py, which the arm flags."""
    names = sorted(os.listdir(os.path.join(REPO, "hooks")))
    return ["hooks/" + n for n in names if n.endswith(".py") and not n.startswith("test_")]


def data_file_names():
    """-> the data files in hooks/ that a module can open by name: *.json, *.md, *.txt, sorted."""
    return sorted(n for n in os.listdir(os.path.join(REPO, "hooks")) if n.endswith((".json", ".md", ".txt")))


def path_literals(tree, paths):
    """-> {Constant node: [path, ...]}: each string literal of `tree` that names a path in `paths`. A literal names a path when it is
    the path itself, the bare basename (os.path.join(d, "nightly-skip.py")), or a path that ends in /<path>. A path inside a longer
    literal (a message that says "the installed precompact_handoff_prompt.md") names none. A docstring is skipped: it names a file,
    and the module need not open it. Found by ast, so a name in a comment is never seen."""
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body \
                and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
            docs.add(node.body[0].value)
    found = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)) or node in docs:
            continue
        for path in paths:
            if node.value in (path, path.rsplit("/", 1)[-1]) or node.value.endswith("/" + path):
                found.setdefault(node, []).append(path)
    return found


def _parsed(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return ast.parse(f.read())


def literal_reads(root, rels, paths):
    """-> {path: [module, ...]}: each repo path in `paths` that a .py module in `rels` names in a string literal (path_literals).
    It serves the data files (literal_data_reads). The by-path loaders take loaded_reads."""
    found = {}
    for rel in sorted(rels):
        if rel.endswith(".py"):
            for names in path_literals(_parsed(root, rel), paths).values():
                for path in names:
                    found.setdefault(path, []).append(rel)
    return {k: sorted(set(v)) for k, v in found.items()}


# A literal whose path reaches one of LOAD_CALLS is opened or imported by its module. PATH_CALLS build a path from their arguments,
# so a literal inside one reaches a load through it. A copy list that joins a path and hands it to shutil.copy reaches none.
LOAD_CALLS = ("open", "Path", "spec_from_file_location")
PATH_CALLS = mutate_guard._PATH_NAMES


def _callee(call):
    """-> the last name of a call's function: `open`, `join` for os.path.join, `Path` for pathlib.Path, else ''."""
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def _scoped(tree):
    """-> (scope, node) for each node of `tree`: the scope is the def that runs the node, None at module level."""
    stack = [(tree, None)]
    while stack:
        node, scope = stack.pop()
        yield scope, node
        inner = node if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) else scope
        stack.extend((child, inner) for child in ast.iter_child_nodes(node))


def _carried(expr, scope, names, seeds):
    """-> the literals of `seeds` that `expr` carries as a path: the literal itself, a name bound to one (in `scope`, else at module
    level), a tuple, list, starred or subscript holding one, a PATH_CALLS call over one, or a method call on one (`TOUCHED.split("/")`)."""
    if isinstance(expr, ast.Constant):
        return {expr} if expr in seeds else set()
    if isinstance(expr, ast.Name):
        return names.get((scope, expr.id)) or names.get((None, expr.id)) or set()
    if isinstance(expr, (ast.Tuple, ast.List, ast.Set)):
        return set().union(*(_carried(e, scope, names, seeds) for e in expr.elts))
    if isinstance(expr, (ast.Starred, ast.Subscript)):
        return _carried(expr.value, scope, names, seeds)
    if isinstance(expr, ast.BinOp):
        return _carried(expr.left, scope, names, seeds) | _carried(expr.right, scope, names, seeds)
    if isinstance(expr, ast.Call):
        if _callee(expr) in PATH_CALLS:
            return set().union(*(_carried(a, scope, names, seeds) for a in expr.args))
        if isinstance(expr.func, ast.Attribute):
            return _carried(expr.func.value, scope, names, seeds)
    return set()


def _loaded_literals(tree, seeds):
    """-> the literals of `seeds` whose value reaches a LOAD_CALLS call in `tree`. A name carries what its assignments and loop
    iterations carry, found to a fixed point, in its own def and at module level."""
    names, binds, calls = {}, [], []
    for scope, node in _scoped(tree):
        if isinstance(node, ast.Assign):
            binds += [(scope, t.id, node.value) for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and node.value is not None and isinstance(node.target, ast.Name):
            binds.append((scope, node.target.id, node.value))
        elif isinstance(node, ast.For) and isinstance(node.target, ast.Name):
            binds.append((scope, node.target.id, node.iter))
        elif isinstance(node, ast.Call) and _callee(node) in LOAD_CALLS:
            calls.append((scope, node))
    grew = True
    while grew:
        grew = False
        for scope, name, value in binds:
            got = _carried(value, scope, names, seeds) - names.get((scope, name), set())
            if got:
                names[(scope, name)] = names.get((scope, name), set()) | got
                grew = True
    reached = set()
    for scope, call in calls:
        for arg in call.args + [k.value for k in call.keywords]:
            reached |= _carried(arg, scope, names, seeds)
    return reached


def loaded_reads(root, rels, paths):
    """-> {path: [module, ...]}: each repo path in `paths` that a .py module in `rels` loads by its path. A literal that names the path
    (path_literals) counts when its value reaches a LOAD_CALLS call in that module: as an argument, through a PATH_CALLS call
    (`os.path.join(root, *TAIL)`), a method on it, a tuple, a starred argument, or a name bound to one of these. Not followed: a
    literal passed to a helper function, a call's return value, a module imported by name. So a message, a copy list (a join
    handed to shutil.copy) and an unused constant name no load. Found by ast, as literal_reads is."""
    found = {}
    for rel in sorted(rels):
        if rel.endswith(".py"):
            tree = _parsed(root, rel)
            seeds = path_literals(tree, paths)
            for node in _loaded_literals(tree, seeds):
                for path in seeds[node]:
                    found.setdefault(path, []).append(rel)
    return {k: sorted(set(v)) for k, v in found.items()}


def literal_data_reads(root, rels, names):
    """-> {hooks/<name>: [module, ...]}: the data files in `names` that a .py module in `rels` names in a string literal ("hooks/<name>"
    as literal_reads counts it: the bare name, the hooks/ path, or a path that ends in hooks/<name>)."""
    return literal_reads(root, rels, ["hooks/" + name for name in names])


class FlagAsserts:
    """assertFlags: the one home of the job and suite flag check. A case mixes it in beside unittest.TestCase."""

    def assertFlags(self, got, want_true=(), want_false=()):
        for n in ALL:
            self.assertIn(n, got, f"output {n} missing: {got}")
        for n in want_true:
            self.assertEqual(got[n], "true", f"{n}: {got}")
        for n in want_false:
            self.assertEqual(got[n], "false", f"{n}: {got}")

    def assertSuitesAll(self, got):
        """The suites output is `all`: every suite step runs (the scope script's fail-safe for this run)."""
        self.assertEqual(got.get("suites"), "all", f"suites must be all on this run, got {got.get('suites')!r}: {got}")


# The hot-path rows: paths that the case table names with an arm of their own, which before that arm fell to `*)` (every flag). Each
# string holds the flags the path's readers need; checks_guard is on where code and guard are both on. Each row is an edit
# (existing), so a landed-dir rule never sets a flag for it. Named failure: a row sets a flag no reader of its path needs, or leaves
# one off that a reader needs. The comment on each row names the reader that sets the flag.
HOT_PATH_ROWS = (
    (".github/scripts/suite-seconds.json", "code guard checks_guard"),  # GUARD_READ_FILES lists it
    (".github/workflows/lane-touched-tests.yml", "checks_windows_merge code guard checks_guard"),  # tests/guard/s43885 reads it
    (".github/guard-inputs.txt", "checks_windows_merge code guard checks_guard"),  # merge/test_merge.py reads it
    (".github/workflows/cancel-on-close.yml", "code"),  # lint/test_cancel_on_close.py reads it
    (".github/scripts/cancel_closed_pr_runs.py", "checks_windows_merge checks_windows_rest checks_windows_sweep code guard checks_guard"),  # hooks/test_nowindow.py names it; a whole-tree suite reads every non-test .py file (DerivedRows check 1)
    ("tests/lift_line.py", "checks_windows checks_windows_rest checks_windows_sweep checks_macos code guard checks_guard"),  # hooks suites and tests/guard import it
    ("skills/project-ops/scripts/scaffold.py", "checks_windows_merge checks_windows_rest code guard checks_guard"),  # skills/project-ops/tests/test_scaffold.py runs it; a whole-tree suite reads every non-test .py file (DerivedRows check 1)
    ("skills/waiting-page/stale_pages.py", "checks_windows_merge checks_windows_rest checks_windows_sweep sweep code shoot guard checks_guard shell_macos"),  # export_page.py loads it lazily (its parse_utc import), and janitor/sweep.py loads export_page.py (sweep, checks_windows_sweep); hooks/test_session_start.py loads it, and hooks/test_question_form.py reaches it through question_form.py: both in checks-windows-rest steps; tests/guard/s25539 copies it; a whole-tree suite reads every non-test .py file (DerivedRows check 1)
    ("skills/waiting-page/splice.py", "checks_windows_merge checks_windows_rest checks_windows_sweep sweep code shoot guard checks_guard shell_macos"),  # stale_pages.py imports it (the two rest suites above), and export_page.py imports it: janitor/test_sweep.py (sweep, checks_windows_sweep) and test_export_page.py (shoot); tests/guard/s25539 copies it; a whole-tree suite reads every non-test .py file (DerivedRows check 1)
    ("skills/waiting-page/page.html", "checks_windows_rest code shoot guard checks_guard"),  # hooks/test_question_form.py reads it (checks-windows-rest); tests/guard/s25539 copies it; skills/waiting-page/tests/page.test.mjs (shoot)
    ("skills/waiting-page/tests/placement_cases.json", "checks_windows_rest code shoot guard checks_guard"),  # hooks/test_question_form.py reads it (checks-windows-rest); skills/waiting-page/tests/page.test.mjs reads it (shoot)
    ("skills/waiting-page/export_page.py", "checks_windows_merge checks_windows_rest checks_windows_sweep sweep code shoot guard checks_guard shell_macos"),  # janitor/sweep.py loads it for SECRET_SHAPES (sweep, checks_windows_sweep, checks_windows_rest); test_export_page.py (shoot); a whole-tree suite reads every non-test .py file (DerivedRows check 1)
    ("skills/waiting-page/session_lists.py", "checks_windows_merge checks_windows_rest checks_windows_sweep sweep code shoot guard checks_guard shell_macos"),  # export_page.py loads it, so every reader of export_page.py reads it (the row above)
    ("skills/waiting-page/page_check.py", "checks_windows_merge checks_windows_rest checks_windows_sweep sweep code shoot guard checks_guard shell_macos"),  # export_page.py imports it, so every reader of export_page.py reads it: janitor/sweep.py loads export_page.py (sweep, checks_windows_sweep, checks_windows_rest); hooks/test_waiting_export.py runs export_page.py by path (checks_windows_rest); test_export_page.py (shoot); the sim-test suite (shell_macos); a whole-tree suite reads every non-test .py file (DerivedRows check 1)
    ("skills/waiting-page/check_designs.mjs", "code shoot guard checks_guard"),  # the arm's sample: test_export_page.py runs it (shoot, EXPORT_SUITE_FILES); hooks/guard_pages.py runs it (guard)
    ("bin/ste-changed", "code"),  # actions/ste-lint/test_action.py runs it
    ("bin/ste-changed.cmd", "code"),  # hooks/test_wrappers.py reads its text; it launches bin/ste-changed, which actions/ste-lint/test_action.py runs
)


@unittest.skipUnless(BASH, "bash not on PATH")
class Scope(FlagAsserts, unittest.TestCase):
    def test_docs_only_pr_turns_every_job_off(self):
        got = run(["README.md", "decisions/some-record.md"])
        self.assertFlags(got, want_false=ALL)
        self.assertSuitesAll(got)  # a pull request runs every suite, docs or not

    def test_merge_change_turns_the_merge_job_on(self):
        got = run(["merge/merge.py"])
        self.assertFlags(got, want_true=["checks_windows_merge", "code"])

    def test_guard_change_turns_the_guard_suites_on(self):
        got = run(["hooks/guard.py"])
        self.assertFlags(got, want_true=["checks_windows", "checks_macos", "guard", "sweep", "code"])
        # The selector's test
        # and mutation test also turn `guard` on. Named failure: the guard suite runs in no job.
        for p in ("hooks/test_guard.py", "hooks/mutate_guard.py"):
            with self.subTest(path=p):
                self.assertFlags(run([p]), want_true=["guard"])

    # Every file the guard suite reads beside its hooks folder (GUARD_READ_FILES, hooks/mutate_guard.py) turns `guard` on, so an
    # edit to it runs the guard suite. Each path is an edit (`existing`): a new file under a landed dir sets `guard` through
    # the landed-dirs rule, which would pass for the wrong reason. Named failure: a listed path sets no `guard`, so the suite
    # that reads it skips the change.
    def test_every_guard_read_file_turns_on_the_guard_suite(self):
        paths = guard_read_files()
        self.assertTrue(paths, "GUARD_READ_FILES: no path read from hooks/mutate_guard.py")
        for p in paths:
            self.assertTrue(os.path.isfile(os.path.join(HERE, "..", p)), f"GUARD_READ_FILES names {p}, which is not a file")
        for p in paths:
            with self.subTest(path=p):
                self.assertFlags(run([p], existing=[p]), want_true=["guard"])

    # merge.py loads each family file beside itself with load_family("<name>") (decision merge-split-by-family). A copied guard tree
    # holds merge.py and the files GUARD_READ_FILES names, so a family file the list leaves out is missing there, and the load fails.
    # Named failure: merge.py loads a family file that GUARD_READ_FILES does not name.
    def test_every_merge_family_file_merge_loads_is_a_guard_read_file(self):
        loaded = []  # (file, family name) of each load_family call in a merge tool source
        for rel, text in merge_tool_copy.source_texts(os.path.join(HERE, "..")):
            tree = ast.parse(text, rel)
            loaded += [(rel, node.args[0].value) for node in ast.walk(tree)
                       if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "load_family"
                       and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)]
        self.assertTrue(loaded, "no merge tool source loads a family file with load_family, so the scope is unknown")
        listed = set(guard_read_files())
        for rel, name in loaded:
            with self.subTest(file=rel, name=name):
                self.assertIn("merge/" + name, listed,
                              f"{rel} loads {name} with load_family, but GUARD_READ_FILES does not name merge/{name}: "
                              "a copied guard tree has no such file, so the load fails")

    # hooks/guard.py role_agent_keys reads every top-level agents/*.md of the checkout, and ci-scope.sh's arm names only today's ten. So an
    # edit to an agents file the arm does not name sets `guard` and `checks_guard` too. agents/scout.md is a fixture name: no such file is
    # tracked. It is an edit (`existing`): a new file under agents/ (a landed dir) sets `guard` through the landed-dirs rule.
    # Named failure: an edit to an agents file the arm does not name sets no `guard`, so the guard suite skips a file it reads.
    def test_an_edit_to_an_agents_file_outside_the_list_turns_on_guard(self):
        p = "agents/scout.md"
        got = run([p], existing=[p])
        self.assertFlags(got, want_true=["guard"])
        self.assertEqual(got["checks_guard"], "true", f"checks_guard for {p}, which the guard suite reads: {got}")

    # The control: a nested file under agents/ is never listed (role_agent_keys reads the top level only), so `guard` stays off. In a bash
    # case, `*` matches `/`, so the agents/*.md arm of the guard-read block must sit behind an agents/*/*.md arm that takes the nested file.
    # Named failure: `guard` turns on for a nested agents file the guard never reads.
    def test_an_edit_to_a_nested_agents_file_leaves_guard_off(self):
        p = "agents/x/y.md"
        got = run([p], existing=[p])
        self.assertFlags(got, want_false=["guard"])
        self.assertEqual(got["checks_guard"], "false", f"checks_guard for {p}, which the guard suite does not read: {got}")

    # actions/ci-alarm/events.json and clear_rule.py: the Windows merge slice (checks-windows-merge, flag checks_windows_merge) runs
    # merge/test_merge.py on windows-latest. That suite reads events.json (test_base_events_are_the_keys_of_the_events_file) and runs
    # clear_rule through merge/merge_main_run.py (load_clear_rule). So an edit to either sets checks_windows_merge. Named failure: the Windows slice
    # skips an edit to a file it tests. The Linux runs of the same files (the `checks` job and checks-merge-git) carry `code` already.
    def test_a_ci_alarm_file_edit_turns_on_the_windows_merge_slice(self):
        for p in ("actions/ci-alarm/events.json", "actions/ci-alarm/clear_rule.py"):
            with self.subTest(path=p):
                got = run([p], existing=[p])
                self.assertEqual(got["checks_windows_merge"], "true", f"{p} sets checks_windows_merge {got['checks_windows_merge']}")

    # .github/workflows/full-run-alarm.yml: the alarm's own workflow. The checks job runs actions/ci-alarm/test_action.sh under `code`,
    # so the file sets `code` through the alarm's arm in ci-scope.sh, beside events.json. Named failure: the file falls to the
    # fail-safe arm, which sets every flag, so an edit to the alarm's wiring reruns every suite and not the one it needs.
    def test_a_full_run_alarm_workflow_edit_turns_on_the_alarm_suite_not_every_suite(self):
        p = ".github/workflows/full-run-alarm.yml"
        got = run([p], existing=[p])
        self.assertFlags(got, want_true=["code"], want_false=["checks_windows", "shoot", "sweep"])

    def test_a_merge_change_leaves_a_job_that_never_runs_merge_suites_off(self):
        got = run(["merge/merge.py"])
        self.assertFlags(got, want_false=["pointer_windows", "shell_macos"])

    def test_workflow_or_scope_script_change_runs_everything(self):
        # A ready pull request keeps every flag for both files. On a queue run with a proven base, green-head.sh, .gitattributes and a
        # workflow text the reader cannot read ("changed" is no workflow) keep every flag too. ci-scope.sh alone does not (owner,
        # "APPROVED", decision push-skip-on-proven-tree: path-scope the scope script): its own suites run, with no guard shard.
        cases = [("pull_request", ".github/workflows/checks.yml"), ("pull_request", ".github/scripts/ci-scope.sh"),
                 ("merge_group", ".github/workflows/checks.yml"), ("merge_group", ".github/scripts/green-head.sh"),
                 ("merge_group", ".gitattributes"),
                 ("merge_group", "actions/queue-scope/queue-scope.sh")]  # its answer turns heavy jobs off
        for event, p in cases:
            with self.subTest(event=event, path=p):
                got = run([p], event=event)
                self.assertFlags(got, want_true=ALL)
                self.assertSuitesAll(got)  # fail-safe: every suite runs
        for event, kw in (("merge_group", {}), ("push", {"proven": True})):
            with self.subTest(event=event, path=".github/scripts/ci-scope.sh"):
                got = run([".github/scripts/ci-scope.sh"], event=event, existing=[".github/scripts/ci-scope.sh"], **kw)
                self.assertFlags(got, want_true=["code"], want_false=["guard", "checks_guard"])
                self.assertEqual(got.get("windows_guard"), "false", f"the scope script alone starts the Windows guard shards: {got}")
                self.assertSuitesAll(got)  # the flags narrow, the suite list does not

    def test_a_test_run_signing_helper_change_runs_everything(self):
        # Every suite loads the helper, so a change to any of its three twins runs every job.
        for p in ("lint/_test_git.py", "lint/_test_git.sh", "lint/_test_git.mjs"):
            with self.subTest(path=p):
                self.assertFlags(run([p]), want_true=ALL + DERIVED_FLAGS)

    # The unmapped path, and two siblings that no hot-path row names, so each must still fall to `*)`: .github/scripts/zz-new.py sits
    # beside the rows' files, and skills/roadmap/build.py is the one `skills/*/*.py` would catch (its shoot flag would drop). Each path
    # runs alone: one run unions the flags of its paths, so one path's drop would hide behind another's full set.
    def test_unmapped_path_runs_everything(self):
        for event in ("pull_request", "merge_group"):
            for path in ("zz-unmapped/blob.bin", ".github/scripts/zz-new.py", "skills/roadmap/build.py"):
                with self.subTest(event=event, path=path):
                    # A suite beside the path covers it, so no uncovered path turns the flags on: only the table's `*)` row does.
                    beside = f"{os.path.dirname(path)}/test_{os.path.basename(path).rsplit('.', 1)[0]}.py"
                    got = run([path], event=event, existing=[beside])
                    self.assertFlags(got, want_true=ALL)
                    self.assertSuitesAll(got)  # fail-safe: a path no table row names runs every suite

    def test_each_hot_path_row_sets_its_readers_flags(self):
        names = ALL + DERIVED_FLAGS
        for path, flags in HOT_PATH_ROWS:
            want = set(flags.split())
            with self.subTest(path=path):
                got = run([path], existing=[path])
                self.assertEqual([n for n in names if n not in got], [], f"{path}: the script writes no output for these flags")
                true = {n for n in names if got[n] == "true"}
                self.assertEqual(true - want, set(), f"{path}: sets flags that none of its readers needs")
                self.assertEqual(want - true, set(), f"{path}: leaves off a flag that one of its readers needs")

    # .github/guard-inputs.txt lists the files the guard suite reads, one glob per line. A hot-path row whose path a glob matches must
    # carry `guard`. The list is read from the checkout, not copied. Named failure: the list gains a glob for a row that has no guard.
    def test_each_hot_path_row_a_guard_input_matches_carries_guard(self):
        with open(os.path.join(HERE, "..", GUARD_INPUTS_REL), encoding="utf-8") as f:
            globs = [s for s in (line.split("#", 1)[0].strip() for line in f) if s]
        self.assertTrue(globs, f"{GUARD_INPUTS_REL} holds no glob, so the rows cannot be checked against it")
        matched = [(p, flags) for p, flags in HOT_PATH_ROWS if any(fnmatch.fnmatchcase(p, g) for g in globs)]
        self.assertTrue(matched, f"no hot-path row matches a glob of {GUARD_INPUTS_REL}, so the check would pass with nothing to check")
        for path, flags in matched:
            with self.subTest(path=path):
                self.assertIn("guard", flags.split(), f"{path} matches a glob of {GUARD_INPUTS_REL}, so its row must carry guard: {flags}")

    def test_unreadable_diff_runs_everything(self):
        bogus = "f" * 40
        got = run(["README.md"], base=bogus)
        self.assertFlags(got, want_true=ALL)
        self.assertSuitesAll(got)
        got = run(["README.md"], base="")
        self.assertFlags(got, want_true=ALL)
        self.assertSuitesAll(got)

    def test_push_schedule_dispatch_and_merge_group_run_everything_even_for_docs(self):
        # Decision push-skip-on-proven-tree: a push with no proven base runs every flag, even for a docs-only diff. A schedule or
        # a dispatch never scopes, even when CI hands it a base commit. A merge_group with no base (BASE_SHA empty) runs every flag too,
        # since nothing scopes it. Named failure: a merge queue run with no base scopes to a docs-only diff (owner, 01:18 CST Dec 14).
        for ev, base in (("push", ""), ("merge_group", ""), ("schedule", "auto"), ("workflow_dispatch", "auto")):
            with self.subTest(event=ev):
                got = run(["README.md"], event=ev, base=base)
                self.assertFlags(got, want_true=ALL)
                self.assertSuitesAll(got)  # a push, schedule, dispatch or base-less queue run never scopes the suites

    # Map gaps found in review: each path is read by a suite in another job.
    def test_merge_tool_change_turns_on_the_suites_that_load_it(self):
        # merge.py loads each family file beside it (decision merge-split-by-family), so each family file sets merge.py's flags, new file and
        # edit alike. The arm matches merge/merge_*.py, so a family file the arm left out would fall to the catch-all and lose these flags.
        want = run(["merge/merge.py"])
        self.assertFlags(want, want_true=["checks_windows", "checks_macos", "guard", "checks_windows_merge"])
        family = [rel for rel in merge_tool_copy.source_files(os.path.join(HERE, "..")) if rel != "merge/merge.py"]
        self.assertTrue(family, "source_files lists no family file beside merge.py, so the loop below checks none")
        for path in family:
            with self.subTest(path=path, existing=False):
                self.assertEqual(run([path]), want)
            with self.subTest(path=path, existing=True):
                self.assertEqual(run([path], existing=[path]), run(["merge/merge.py"], existing=["merge/merge.py"]))

    def test_layout_change_turns_on_the_guard_and_merge_suites(self):
        for path in ("lint/layout.json", "lint/layout.py"):
            self.assertFlags(run([path]), want_true=["checks_windows", "checks_macos", "guard", "code", "checks_windows_merge"])

    def test_janitor_launcher_change_turns_on_the_install_suite(self):
        # `guard` too: the janitor launcher turns the guard suite on.
        self.assertFlags(run(["bin/claude-janitor"]), want_true=["checks_windows", "shell_macos", "guard"])

    def test_windows_install_test_change_turns_on_the_windows_install_job(self):
        # The file is in the base, so an edit to it is no new file in a landed dir; the job that runs it must start.
        self.assertFlags(run(["hooks/test_install_windows.sh"], existing=["hooks/test_install_windows.sh"]),
                         want_true=["checks_windows", "code"])

    def test_silent_undo_checker_change_turns_on_the_merge_job(self):
        self.assertFlags(run(["lint/check_silent_undo.py"]), want_true=["checks_windows_merge"])

    def test_session_start_change_turns_on_the_unknown_read_contract_job(self):
        self.assertFlags(run(["hooks/session_start.sh"]), want_true=["checks_windows_rest"])

    def test_a_new_file_in_a_landed_dir_turns_on_the_install_suite(self):
        for p in ("agents/new.md", "skills/new/SKILL.md", "output-styles/new.md", "lint/new.py"):
            self.assertFlags(run([p]), want_true=["checks_windows", "shell_macos"])
        # Named failure: review
        # finding on #305. The guard suite reads this path; if `guard` stays off, cut F runs it in no job.
        self.assertFlags(run(["lint/zz_new.py"]), want_true=["guard"])

    def test_a_modified_md_under_skills_turns_on_nothing(self):
        self.assertFlags(run(["skills/old/SKILL.md"], existing=["skills/old/SKILL.md"]), want_false=ALL)

    def test_scope_files_mode_gives_the_ci_flags_for_a_file_added_under_a_landed_dir(self):
        # bin/ci-job's carry reads a delta's flags with SCOPE_FILES; CI reads the same added file in range mode. Every flag but
        # windows_guard must agree, because the carry reads the guard flag from the SCOPE_FILES run.
        names = ALL + DERIVED_FLAGS + list(LINT_FLAGS) + DOC_FLAGS
        for p in ("agents/newagent.md", "skills/newx/SKILL.md"):
            with self.subTest(added=p):
                ci = run([p])
                scoped = run([p], scope_files=[p])
                diff = {n: (ci.get(n), scoped.get(n)) for n in names if ci.get(n) != scoped.get(n)}
                self.assertEqual(diff, {}, "SCOPE_FILES mode gives other flags than CI's range read for %s, a file added under a landed dir: "
                                 "name -> (CI, SCOPE_FILES)" % p)
                # bin/ci-job reads this run's suites output as `all`, so its lint runs what it runs today: no suite picks of its own.
                self.assertEqual(scoped.get("suites"), "all", f"SCOPE_FILES mode must write suites all for {p}: {scoped}")

    def test_a_new_file_in_hooks_or_janitor_turns_on_the_install_suite(self):
        for p in ("hooks/new.py", "janitor/new.py"):
            self.assertFlags(run([p]), want_true=["checks_windows", "shell_macos"])

    def test_the_landed_dirs_come_from_landed_dirs_txt(self):
        # A made-up dir in the scratch repo's landed-dirs.txt: the script reads the file, it does not copy the list.
        self.assertFlags(run(["zz-made-up/new.md"], landed=["zz-made-up"]), want_true=["checks_windows", "shell_macos"])

    def test_an_empty_or_comment_only_landed_list_turns_everything_on(self):
        for landed in ([], ["# only a comment", ""]):
            self.assertFlags(run(["docs/new.md"], landed=landed), want_true=ALL)

    def test_a_trailing_slash_in_landed_dirs_is_read_as_the_dir(self):
        self.assertFlags(run(["zz-made-up/new.md"], landed=["zz-made-up/"]), want_true=["checks_windows", "shell_macos"])

    # Cut F: checks-windows-guard and checks-mutate-guard skip on the `guard` flag. The slice selector
    # (GUARD_TESTS) is read from hooks/test_guard.py, so an edit to that file must turn `guard` on,
    # or a pull request that changes the slice would run no guard job at all.
    # Control: a docs-only path must keep `guard` off, or the new rules over-trigger (false red).
    def test_a_docs_only_path_keeps_the_guard_flag_off(self):
        for p in ("README.md", "decisions/some-record.md"):
            self.assertFlags(run([p]), want_false=["guard"])

    # lint/guard_log_report.py imports hooks/guard_core.py at load, and decision_watch
    # reads guard.log through it at run time. So a change to it must select the same jobs as
    # lint/_transcript.py, the other module the decision watch loads (the rules at its line 36, 51).
    def test_guard_log_reader_change_selects_the_jobs_of_the_transcript_reader(self):
        reader = self.true_set(run(["lint/guard_log_report.py"]))
        self.assertEqual(reader, self.true_set(run(["lint/_transcript.py"])))
        self.assertTrue({"checks_windows_rest", "checks_macos", "code", "guard"} <= reader, reader)

    # lint/_clause.py: report_guard.py imports it, and test_clause.py is its suite. It sits in the hooks/* arm of ci-scope.sh,
    # so an edit turns on that arm's jobs and no merge job (only the transcript reader and guard_log_report.py reach that one).
    # The sim-test suite reads _clause.py too, so an edit also sets shell_macos (ci-scope.sh's sim-test list).
    # An edit, not a new file: a new file under lint/ also turns on the landed-dir jobs, which is another arm's rule.
    def test_clause_parser_change_selects_the_jobs_the_arm_names(self):
        self.assertEqual(self.true_set(run(["lint/_clause.py"], existing=["lint/_clause.py"])),
                         {"checks_windows_rest", "checks_macos", "shell_macos", "code", "guard", "shoot"},
                         "lint/_clause.py must select the hooks/* arm's jobs, shell_macos for the sim-test suite, and no merge job")

    # Guard family: hooks/guard_<anything>.py is split out of hooks/guard.py. Each sibling must set
    # exactly the flags guard.py sets, as a new file and as an edit. Today the generic hooks/* rule
    # gives a new sibling no sweep flag, and an edited one no Windows or shell job.
    GUARD_SIBLINGS = ["hooks/guard_core.py", "hooks/guard_merge.py", "hooks/guard_rules.py"]

    def true_set(self, got):
        return {n for n in ALL if got[n] == "true"}

    def test_guard_sibling_new_file_sets_the_same_flags_as_guard_py(self):
        want = run(["hooks/guard.py"])
        self.assertFlags(want, want_true=["checks_windows", "checks_windows_rest", "checks_macos", "code", "guard", "sweep"],
                         want_false=["checks_windows_merge", "pointer_windows"])
        for p in self.GUARD_SIBLINGS:
            with self.subTest(path=p):
                self.assertEqual(run([p]), want)

    def test_guard_sibling_edit_sets_the_same_flags_as_guard_py(self):
        # guard.py is in the sim-test suite's import closure (bin/sim-lease loads the brake, which imports the guard family),
        # so an edit to it also sets shell_macos: the PR step that runs that suite starts.
        want = run(["hooks/guard.py"], existing=["hooks/guard.py"])
        self.assertFlags(want, want_true=["checks_windows", "checks_windows_rest", "checks_macos", "shell_macos", "code", "guard", "sweep"],
                         want_false=["checks_windows_merge", "pointer_windows"])
        for p in self.GUARD_SIBLINGS:
            with self.subTest(path=p):
                self.assertEqual(run([p], existing=[p]), want)

    def test_shared_names_change_sets_the_same_flags_as_guard_py(self):
        # guard_core.py and config_watch.py import it, so the guard mutation tests must run on it.
        want = run(["hooks/guard.py"])
        self.assertEqual(run(["hooks/shared_names.py"]), want)
        self.assertEqual(run(["hooks/shared_names.py"], existing=["hooks/shared_names.py"]),
                         run(["hooks/guard.py"], existing=["hooks/guard.py"]))

    def test_git_reads_change_sets_the_same_flags_as_guard_py(self):
        # guard_core.py and the janitor's sweep.py and session_end_sweep.py import it, so the guard
        # and sweep mutation tests must run on it.
        want = run(["hooks/guard.py"])
        self.assertEqual(run(["hooks/git_reads.py"]), want)
        self.assertEqual(run(["hooks/git_reads.py"], existing=["hooks/git_reads.py"]),
                         run(["hooks/guard.py"], existing=["hooks/guard.py"]))

    # hooks/override.py, hooks/_nowindow.py, hooks/proc_env.py and hooks/reread_check.py load in the guard set (the guard
    # arm of ci-scope.sh lists all four), so a change to any runs the Windows job and the sweep job, as a change to
    # guard.py does. Each path is a new file and an edit.
    def test_guard_set_module_change_turns_on_the_windows_and_sweep_jobs(self):
        for p in ("hooks/override.py", "hooks/_nowindow.py", "hooks/proc_env.py", "hooks/reread_check.py"):
            for existing in ([], [p]):
                with self.subTest(path=p, edit=bool(existing)):
                    self.assertFlags(run([p], existing=existing),
                                     want_true=["checks_windows", "checks_windows_sweep"])

    # Control: the guard test file keeps today's flags. A family rule must not catch it.
    def test_guard_test_file_keeps_its_current_flags(self):
        p = "hooks/guard_test_x.py"
        self.assertEqual(self.true_set(run([p])),
                         {"checks_windows", "checks_windows_rest", "checks_macos", "shell_macos", "code", "guard"})
        self.assertEqual(self.true_set(run([p], existing=[p])), {"checks_windows_rest", "checks_macos", "code", "guard"})

    # Control: the guard selector test keeps today's flags.
    def test_test_guard_keeps_its_current_flags(self):
        p = "hooks/test_guard.py"
        self.assertEqual(self.true_set(run([p])), {"checks_windows", "checks_macos", "shell_macos", "code", "guard"})
        self.assertEqual(self.true_set(run([p], existing=[p])), {"checks_windows", "checks_macos", "code", "guard"})

    # A section file of the guard suite is a part of hooks/test_guard.py, so it sets that suite's flags. It is not
    # under hooks/, so the new-file rule that adds shell_macos for hooks/ does not reach it.
    SECTION_FILE = "tests/guard/s00442-misc.py"

    def test_guard_section_file_sets_the_flags_of_test_guard_not_shell_macos(self):
        want = self.true_set(run(["hooks/test_guard.py"], existing=["hooks/test_guard.py"]))
        self.assertEqual(want, {"checks_windows", "checks_macos", "code", "guard"})
        self.assertEqual(self.true_set(run([self.SECTION_FILE])), want,
                         "a new section file sets flags other than hooks/test_guard.py's")
        self.assertEqual(self.true_set(run([self.SECTION_FILE], existing=[self.SECTION_FILE])), want,
                         "an edited section file sets flags other than hooks/test_guard.py's")

    # Mod and map-skill tests run as a step of the checks-rest, checks-windows and checks-macos jobs, run only on the
    # `mods` flag. On a pull request the checks-windows step runs only on the checks_windows flag, so a path that turns on
    # `mods` must turn on checks_windows too. checks-macos starts on no pull request; its flag is pinned beside it.
    # `mods` is in ALL, so every fail-safe case in the Scope class carries the mods check.
    MOD_JOBS = ["checks_windows", "checks_macos"]
    def test_a_mods_path_sets_the_mods_flag(self):
        for p in ("mods/plain-diff/check.mjs", "mods/session-board/session-board.test.mjs"):
            with self.subTest(path=p):
                self.assertEqual(run([p]).get("mods"), "true")
        self.assertEqual(run(["README.md", "mods/plain-diff/check.mjs"]).get("mods"), "true")

    def test_the_alert_home_sets_the_mods_flag(self):  # mods/git-mail keeps a tested copy of its alert text
        self.assertEqual(run(["hooks/decision_watch.py"]).get("mods"), "true")

    # A non-.md path under mods/ also sets `code`: the whole-tree readers (retired names, retired repo, glossary, hook catalog) run on
    # `code` or a doc flag, so a mods-only pull request must start them. A .md path under mods/ keeps `code` off.
    def test_a_mods_only_diff_sets_the_mod_jobs_code_and_no_other_flag(self):
        got = run(["mods/plain-diff/check.mjs"])
        self.assertFlags(got, want_true=["mods", "code"] + self.MOD_JOBS,
                         want_false=[n for n in ALL if n not in ["mods", "code"] + self.MOD_JOBS])

    def test_a_non_md_mods_path_sets_code(self):
        for p in ("mods/x/y/z.mjs", "mods/x/data.json", "mods/x/y/check.test.mjs"):
            with self.subTest(path=p):
                self.assertEqual(run([p])["code"], "true", f"{p} does not set code, so the whole-tree readers skip it")

    def test_a_md_path_under_mods_keeps_code_off(self):
        for p in ("mods/x/README.md", "mods/x/y/notes.md"):
            with self.subTest(path=p):
                self.assertEqual(run([p])["code"], "false", f"{p} sets code")

    def test_a_docs_only_diff_leaves_the_mods_flag_off(self):
        self.assertEqual(run(["README.md", "decisions/some-record.md"]).get("mods"), "false")

    # The scanner-trap lint file has its own arm: lint/test_hook_platform_exit.py, which the selector picks for it,
    # runs in checks-macos. The lint/* rule alone sets `code` only.
    def test_a_scanner_trap_lint_change_sets_the_mods_flag(self):
        self.assertFlags(run(["lint/test_scanner_traps.mjs"]), want_true=["mods", "code"] + self.MOD_JOBS)

    # Each arm that turns `mods` on starts both mod jobs, as a new file and as an edit. An edit leaves every
    # other job flag off, so the set is exact. A new file under lint/ or skills/ is in a landed dir, which adds
    # shell_macos and guard by its own rule, so a new file is checked for the jobs it must not start.
    # `.gitignore` is an arm too: skills/plain-english-map/tests/typescript-home.test.mjs reads it, so a .gitignore-only
    # pull request must run the CI step. It keeps `code`, which its lint suites read.
    MOD_ARMS = ["mods/zz-new/a.mjs", "lint/test_scanner_traps.mjs", "skills/plain-english-map/README.md", ".gitignore"]

    def test_each_mods_arm_starts_the_windows_and_macos_jobs(self):
        for p in self.MOD_ARMS:
            with self.subTest(path=p, edit=True):
                code_arm = p.startswith("lint/") or (p.startswith("mods/") and not p.endswith(".md")) or p == ".gitignore"
                want = {"mods", "checks_windows", "checks_macos"} | ({"code"} if code_arm else set())
                self.assertEqual(self.true_set(run([p], existing=[p])), want,
                                 msg=f"{p}: the mods arm must start the CI step and both mod jobs, and keep code")
            with self.subTest(path=p, edit=False):
                self.assertFlags(run([p]), want_true=["mods"] + self.MOD_JOBS,
                                 want_false=["checks_windows_merge", "checks_windows_rest", "pointer_windows"])

    # Any path under the map skill turns `mods` on, .md files included, as a new file or an edit.
    # The checks job runs the skill's tests only when `mods` is on. Those tests read SKILL.md and
    # .md fixtures, so a .md path with no flag would skip them. The skill and its tests live in
    # this repo (ruling `map-skill-lives-here`: the tests run in the checks workflow).
    MAP_SKILL = "skills/plain-english-map/"

    def test_a_map_skill_md_change_turns_on_mods(self):
        for p in (self.MAP_SKILL + "SKILL.md", self.MAP_SKILL + "tests/fixture/docs/map/core.md",
                  self.MAP_SKILL + "tests/fixture/docs/map/traces/home.md"):
            for existing in ((), (p,)):
                with self.subTest(path=p, edit=bool(existing)):
                    got = run([p], existing=existing)
                    self.assertFlags(got, want_true=["mods"] + self.MOD_JOBS)

    # Control: the fix must not narrow the skill's non-.md paths. They stay on the fail-safe arm.
    def test_a_map_skill_script_change_still_turns_everything_on(self):
        p = self.MAP_SKILL + "scripts/map-check.mjs"
        for existing in ((), (p,)):
            with self.subTest(edit=bool(existing)):
                self.assertFlags(run([p], existing=existing), want_true=ALL)

    # Control: another skill's .md keeps today's flags. The new rule must name the map skill only.
    def test_another_skills_md_keeps_its_current_flags(self):
        p = "skills/ci-hygiene/SKILL.md"
        self.assertFlags(run([p], existing=[p]), want_false=ALL)
        self.assertEqual(self.true_set(run([p])), {"checks_windows", "shell_macos", "code", "guard"})

    # The rm shim suite also runs in checks-macos: BSD rm and the /var symlink change what the shim reads,
    # and a Linux pass proves neither. ci-scope.sh maps bin/rm and the suite to that job ahead of
    # the lint/* rule, which sets `code` only, so a diff that names the suite alone still reaches it.
    def test_an_rm_shim_suite_change_turns_on_the_macos_job(self):
        self.assertFlags(run(["lint/test_rm_shim.py"], existing=["lint/test_rm_shim.py"]), want_true=["checks_macos", "code"])

    # bin/ios-ship and its suite run in the shell-macos job only (macOS /bin/bash 3.2). An edit to either turns on that
    # job and `code`, and no other flag. Without the arm, an unmapped path turns every flag on, so this goes red.
    # Only the edit is exact: a new file under bin/ also sets the install-suite flags (the landed-dirs rule).
    # lint/_test_forked.sh is the harness this suite and lint/test_sim_test.sh source, so its edit sets the same two flags.
    # Without its arm it falls to the lint/* arm, which sets `code` only, and neither suite runs.
    def test_ios_ship_edit_turns_on_only_the_macos_shell_job(self):
        for p in ("bin/ios-ship", "lint/test_ios_ship.sh", "lint/_test_forked.sh"):
            with self.subTest(path=p):
                self.assertEqual(self.true_set(run([p], existing=[p])), {"shell_macos", "code"})

    # bin/sim-test is in TRACED_READS (lint/test_guard_inputs.py), the files the guard suite opens, so the guard suite reads it and an edit
    # also sets `guard`. Named failure: without the guard arm the set lacks `guard`, and the guard suite skips a change to the script it reads.
    def test_sim_test_edit_turns_on_the_macos_shell_job_and_guard(self):
        self.assertEqual(self.true_set(run(["bin/sim-test"], existing=["bin/sim-test"])), {"shell_macos", "code", "guard"})

    # The suite runs in the shell-macos job only, like bin/ios-ship. It is not a guard input, so its edit sets no `guard`.
    # It runs the real bin/sim-lease beside the script, so an edit to bin/sim-lease turns the same job on.
    def test_sim_test_suite_edit_turns_on_only_the_macos_shell_job(self):
        self.assertEqual(self.true_set(run(["lint/test_sim_test.sh"], existing=["lint/test_sim_test.sh"])), {"shell_macos", "code"})

    # bin/sim-lease is in GUARD_READ_FILES, so the guard suite reads it and an edit also sets `guard`. Otherwise the flags
    # of bin/sim-test above. Named failure: without the guard arm the set lacks `guard`, and the guard suite skips a change
    # to the lease it reads.
    # The suite's other reads: every file its run imports (SIM_SUITE_ROOTS, walked by import_closure over EXPORT_SUITE_DIRS, the folders
    # the closure puts on sys.path: sim-lease adds hooks/, hooks/guard_core.py adds lint/ and janitor/, hooks/guard.py adds
    # skills/waiting-page/), the files of SIM_SUITE_FILES, SHELL_MACOS_SUITE_FILES, and the data files a reached module opens by name.
    # Each one's own edit must set shell_macos.
    # Named failure: a hooks/ arm sets no shell_macos, so a change to that file skips the job that runs the suite that imports it.
    # A walk over hooks/ alone misses the lint/ and janitor/ files the closure imports, and their edits set no shell_macos.
    # The second half: a non-test hooks/ module outside all of them sets no shell_macos. Named failure: the hooks/* arm of ci-scope.sh
    # sets shell_macos for every hook module, so an edit to one no shell-macos suite reads starts that job for nothing.
    # Cost: one scope run per file: about 93 for the reached set, 19 more for the hook modules outside it, and one per data file read.
    def test_sim_lease_edit_turns_on_the_macos_shell_job_and_guard(self):
        self.assertEqual(self.true_set(run(["bin/sim-lease"], existing=["bin/sim-lease"])), {"shell_macos", "code", "guard"})
        closure = import_closure(REPO, SIM_SUITE_ROOTS, EXPORT_SUITE_DIRS)
        reached = closure | set(SIM_SUITE_FILES) | set(SHELL_MACOS_SUITE_FILES)
        self.assertIn("hooks/guard_load_brake.py", reached, "the walk from sim-lease does not reach the brake")
        self.assertIn("hooks/_nowindow.py", reached, "the walk does not reach the module copy_tool copies")
        self.assertIn("lint/_transcript.py", reached, "the walk does not follow lint/, which the closure puts on sys.path")
        self.assertIn("janitor/sweep.py", reached, "the walk does not follow janitor/, which hooks/guard_core.py puts on sys.path")
        # Over-reach guard on the import walk only (SIM_SUITE_FILES names suite files on purpose): hooks/test_* sets no
        # shell_macos, so a test file the closure imports would read as a miss below.
        self.assertEqual([p for p in closure if os.path.basename(p).startswith("test_")], [],
                         "the walk reaches a test file, which the test-file arms do not flag, so it would read as a miss")
        misses = sorted(p for p in reached if "shell_macos" not in self.true_set(run([p], existing=[p])))
        self.assertEqual(misses, [], "the sim-test suite reads these files, and an edit to each sets no shell_macos")
        # The data files the reached modules open by name (literal_data_reads, ast over their string literals). Scope first: the scan
        # must find the four the ci-scope list names, or it proves nothing. Then each file's own edit must set shell_macos, so a new
        # data file a reached module opens needs its own entry in that list. One subTest per file, so each failure names one file.
        reads = literal_data_reads(REPO, reached, data_file_names())
        for name in ("hooks/ci_wait_cap.json", "hooks/limits.json", "hooks/precompact_handoff_prompt.md", "hooks/route_rows.json"):
            self.assertIn(name, reads, "the scan finds no reached module that opens %s, so it reads no data files" % name)
        for name in sorted(reads):
            with self.subTest(path=name):
                self.assertIn("shell_macos", self.true_set(run([name], existing=[name])),
                              "%s is opened by name by %s, and its edit sets no shell_macos" % (name, ", ".join(reads[name])))
        # The second half, after the misses check. Scope first: the outside set holds a known module the walk does not reach, and it
        # holds no module the walk reaches (hooks/compile_queue.py, which bin/compile-queue imports). copy_tool's `cp -R hooks` copies
        # every module, but the suite runs only the imported ones, so a copy is no read.
        outside = [p for p in hook_modules() if p not in reached]
        self.assertIn("hooks/daily_note.py", outside, "the walk reaches hooks/daily_note.py, or hook_modules() does not list it")
        self.assertNotIn("hooks/compile_queue.py", outside, "the walk misses hooks/compile_queue.py, which bin/compile-queue imports")
        over = [p for p in outside if "shell_macos" in self.true_set(run([p], existing=[p]))]
        self.assertEqual(over, [], "hooks/ modules no shell-macos suite reads set shell_macos (the hooks/* arm of ci-scope.sh): "
                         + ", ".join(over))

    # shell-macos and shell-macos-2 skip a pull request (their job-level `if:` in checks.yml), so without an ubuntu job a change to the
    # sim-test suite's closure runs no test before merge. An ubuntu job must run the suite on a pull request when shell_macos is set.
    # Only shell_macos is set true; the records-only and skip-comment flags stay unset (false), so each condition reads its usual value.
    # Named failure: no ubuntu job runs the suite, or its step does not run under shell_macos alone.
    def test_sim_test_suite_runs_on_a_pull_request_in_an_ubuntu_job_when_shell_macos_is_set(self):
        with open(os.path.join(REPO, ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
            jobs = split.all_jobs(f.read())
        hits = [(name, job, st) for name, job in jobs.items() if job["os"] == "ubuntu-latest"
                for st in job["steps"] if st.get("run") == "bash lint/test_sim_test.sh"]
        self.assertTrue(hits, "no ubuntu job runs `bash lint/test_sim_test.sh`, so the suite runs on no pull request")
        for name, job, st in hits:
            step = st.get("name")
            with self.subTest(job=name, step=step):
                self.assertTrue(split.runs_with_values(job, st, "pull_request", {"shell_macos": "true"}),
                                f"{name}: step {step!r} does not run on a pull request when shell_macos is set")
                self.assertFalse(split.runs_with_values(job, st, "pull_request", {"shell_macos": "false"}),
                                 f"{name}: step {step!r} runs on a pull request with shell_macos unset")

    # bin/duo-fold and its suite run in the shell-macos and shell-macos-2 jobs only (bash 3.2 on macOS). Unlike bin/sim-test, checks-rest
    # runs no duo-fold suite on a pull request.
    # Named failure: without the arm, bin/duo-fold turns every flag on, and the suite turns on `code` alone.
    def test_duo_fold_edit_turns_on_only_the_macos_shell_job(self):
        for p in ("bin/duo-fold", "lint/test_duo_fold.sh"):
            with self.subTest(path=p):
                self.assertEqual(self.true_set(run([p], existing=[p])), {"shell_macos", "code"})

    # bin/compile-queue is the Mac-wide queue's launcher. hooks/test_lease.py runs it under `code` (checks-hooks), and the queue is
    # macOS only, so the shell-macos job runs too. Named failure: without the arm the path falls to the catch-all and turns every flag on.
    def test_compile_queue_launcher_edit_turns_on_only_the_macos_shell_job_and_code(self):
        self.assertEqual(self.true_set(run(["bin/compile-queue"], existing=["bin/compile-queue"])), {"shell_macos", "code"})

    # hooks/compile_queue.py keeps the hooks arm's flags (rest, macOS, code, guard; sweep is a derived flag, outside ALL) and adds the
    # shell-macos job: the queue's no-op check reads uname, so its Mac job runs too. It adds `shoot`: the page export suite reaches
    # this module through the guard. Named failure: without the shell-macos add, that job skips a queue change.
    def test_compile_queue_module_edit_also_turns_on_the_macos_shell_job(self):
        self.assertEqual(self.true_set(run(["hooks/compile_queue.py"], existing=["hooks/compile_queue.py"])),
                         {"checks_windows_rest", "checks_macos", "code", "guard", "shell_macos", "shoot"})

    # testing/shards.py picks which cases of a sharded suite run. janitor/test_sweep.py, the merge/ shard suites, lint/test_report_guard.py
    # and hooks/test_guard.py import it. Named failure: an edit that drops cases sets `code` alone, so no Windows, macOS, sweep or guard job
    # that shards by it runs.
    def test_a_shard_switch_edit_turns_on_every_job_that_shards_by_it(self):
        got = run(["testing/shards.py"], existing=["testing/shards.py"])
        for reader, flags in (("janitor/test_sweep.py", ["sweep", "checks_windows_sweep", "checks_macos"]),
                              ("merge/test_merge.py", ["checks_windows_merge"]), ("lint/test_report_guard.py", ["code", "checks_windows_rest"]),
                              ("hooks/test_guard.py", ["guard", "checks_guard"])):
            with self.subTest(reader=reader):
                self.assertFlags(got, want_true=flags)

    # bin/shoot's suite installs a browser, so its own paths and the browser installers turn `shoot` on. An edit sets
    # `code` and `shoot` and no other flag in true_set (checks_guard is outside ALL; the cases below pin it).
    # An unrelated code change leaves `shoot` off.
    def test_shoot_edit_turns_on_only_the_shoot_suite(self):
        for p in ("bin/shoot", "lint/test_shoot.mjs", "testing/skip-locally-fail-in-ci.mjs", "testing/shards.mjs", "testing/page_session_role_sort.test.mjs", ".github/shoot/package-lock.json",
                  "actions/playwright-setup/action.yml"):
            with self.subTest(path=p):
                self.assertEqual(self.true_set(run([p], existing=[p])), {"code", "shoot"})
        self.assertFlags(run(["lint/test_verdict.py"], existing=["lint/test_verdict.py"]), want_false=["shoot"])

    # The export suite (skills/waiting-page/test_export_page.py) runs in checks-shoot, in a step that runs only on `shoot`.
    # It reads these paths: hooks/question_form.py and hooks/_nowindow.py (through page_check.py), lint/_test_temp.py
    # (its run folder), and the steps it reads, in SKILL.md and in reference/copies-and-accounts.md and reference/repo-pages.md.
    # Every reference/*.md is read by the page suite (skills/waiting-page/tests/page.test.mjs), whose job is conditioned on `shoot` too.
    # Named failure: a PR that changes only one of them leaves `shoot` off, so the suite is skipped.
    def test_waiting_page_export_suite_paths_turn_on_shoot(self):
        for p in ("hooks/question_form.py", "hooks/_nowindow.py", "lint/_test_temp.py", "skills/waiting-page/SKILL.md",
                  "skills/waiting-page/reference/copies-and-accounts.md", "skills/waiting-page/reference/repo-pages.md",
                  "skills/waiting-page/reference/designs.md", "skills/waiting-page/reference/republish.md",
                  "skills/waiting-page/reference/routing-and-sessions.md"):
            with self.subTest(path=p):
                self.assertFlags(run([p], existing=[p]), want_true=["shoot"])

    # Control: the same paths keep the flags they set today, and a sibling in the same arm keeps `shoot` off.
    # Named failure: a fix that moves a path into a new arm, or widens an arm, drops a flag or turns `shoot` on for a sibling.
    def test_waiting_page_export_paths_keep_their_flags_and_their_siblings_keep_shoot_off(self):
        for p, flags in (("hooks/question_form.py", ["code", "guard"]), ("hooks/_nowindow.py", ["code", "guard"]),
                         ("lint/_test_temp.py", ["code"])):
            with self.subTest(path=p):
                self.assertFlags(run([p], existing=[p]), want_true=flags)
        for p in ("hooks/mutate_shared.py", "hooks/config_watch.py"):
            with self.subTest(path=p):
                self.assertFlags(run([p], existing=[p]), want_false=["shoot"])
        # hooks/mutate_shared.py keeps every flag origin/main gives it, less shell_macos: checks_windows and sweep, because
        # janitor/mutate_sweep.py imports it and sweep gates the Janitor sweep mutation test (checks.yml, the sweep fixture steps).
        # No shell-macos suite reads it, so shell_macos stays off. Named failure: the hooks/* arm drops checks_windows and sweep.
        # pr_full is the fast-PR flag: true on a base with no merge queue (run()'s default rules), so it is in the set too.
        # install_pr is on too: the diff sets code on a ready pull_request, and with_install_pr derives it from code.
        got = run(["hooks/mutate_shared.py"], existing=["hooks/mutate_shared.py"])
        want = {"checks_guard", "checks_macos", "checks_windows", "checks_windows_rest", "checks_windows_rest_2",
                "checks_windows_sweep", "code", "guard", "lint_comment_narration", "lint_red_run", "pr_full", "sweep", "windows_guard"}
        self.assertEqual({k for k in got if got[k] == "true"}, set(with_install_pr(want)),
                         "hooks/mutate_shared.py flags are not origin/main's less shell_macos")

    # Named failure: a file the suite reaches sets `shoot` off, so a pull request that changes only that file skips the suite.
    # The scope asserts come first. Named failure: a walk that reaches too little passes every file below and proves nothing.
    def test_every_file_the_export_suite_reaches_sets_shoot_alone(self):
        reached = export_suite_files()
        for want in ("skills/waiting-page/export_page.py", "skills/waiting-page/page_check.py", "lint/_test_temp.py",
                     "hooks/_nowindow.py", "janitor/sweep.py") + EXPORT_SUITE_FILES:
            self.assertIn(want, reached, "the export suite's walk does not reach %s" % want)
        # The sibling control above pins these two with `shoot` off, so the walk must not reach them.
        for not_want in ("hooks/mutate_shared.py", "hooks/config_watch.py"):
            self.assertNotIn(not_want, reached,
                             "the export suite's walk reaches %s, which the sibling control pins off" % not_want)
        missing = [p for p in reached if run([p], existing=[p]).get("shoot") != "true"]
        if missing:
            self.fail("shoot stays off when a pull request changes only one of these export suite files, "
                      "so the suite is skipped:\n  " + "\n  ".join(missing))

    # janitor/sweep.py loads export_page.py by path (_secret_shapes), so the sweep suite reads what export_page.py imports. The walk
    # roots at export_page.py and stays in its folder: each waiting-page file it reaches must set the sweep flags. A module outside
    # export_page.py loads stale_pages.py lazily (its parse_utc import), and the walk counts that load, so stale_pages.py sets the sweep
    # flags too. hooks/guard_merge.py also loads stale_pages.py, but it sits outside the folder the walk stays in.
    # Named failure: a waiting-page file export_page.py reaches sets no sweep flag, so an edit to it skips janitor/test_sweep.py.
    def test_every_page_file_export_page_reaches_sets_the_sweep_flags(self):
        reached = sorted(import_closure(REPO, ["skills/waiting-page/export_page.py"], ["skills/waiting-page"]))
        self.assertIn("skills/waiting-page/page_check.py", reached, "the walk from export_page.py does not reach page_check.py")
        misses = [p for p in reached if not all(run([p], existing=[p])[n] == "true" for n in ("sweep", "checks_windows_sweep"))]
        self.assertEqual(misses, [], "janitor/sweep.py loads export_page.py, which reads these, and an edit to each sets no sweep flag")
        # The same walk from every non-test .py row (scope_rows), in the row's own folder: a module the closure reaches must set each
        # flag the row sets, since the suites that read the row read it through that module. Named failure: a row's closure reaches a
        # module that lacks one of the row's flags, so an edit to that module skips a suite that reads the row.
        closure_misses = []
        for row in test_nowindow.repo_python_paths(scope_rows()):
            want = [n for n in TEST_FLAGS if row_flags(row).get(n) == "true"]
            for mod in sorted(import_closure(REPO, [row], [os.path.dirname(row) or "."]) - {row}):
                off = [n for n in want if row_flags(mod).get(n) != "true"]
                if off:
                    closure_misses.append(f"{mod} (reached from {row}) sets no {' '.join(off)}")
        self.assertEqual(closure_misses, [], "a module the closure of a row's folder reaches sets no flag the row sets:\n  "
                         + "\n  ".join(closure_misses))

    # actions/playwright-setup is called (checks.yml) by the guard shard jobs and checks-fixtureless, on checks_guard alone, by the
    # two page suite jobs, on shoot alone, and by checks-shoot, on either. An edit to the action must set checks_guard directly,
    # with `shoot` for the shoot suites.
    # Named failure: the action arm sets code and shoot only, so checks-guard skips its install and guard suite.
    def test_playwright_action_edit_turns_on_the_checks_guard_job(self):
        p = "actions/playwright-setup/action.yml"
        got = run([p], existing=[p])
        self.assertFlags(got, want_true=["code", "shoot"])
        self.assertIn("checks_guard", got, got)
        self.assertEqual(got["checks_guard"], "true", f"checks_guard: {got}")

    # Control: a bin/shoot edit keeps checks_guard off, so the action's arm must not widen to bin/shoot.
    def test_shoot_edit_keeps_checks_guard_off(self):
        p = "bin/shoot"
        got = run([p], existing=[p])
        self.assertFlags(got, want_true=["code", "shoot"])
        self.assertIn("checks_guard", got, got)
        self.assertEqual(got["checks_guard"], "false", f"checks_guard: {got}")

    # checks-guard installs the Playwright that .github/shoot pins, so a change to that pin must start the job.
    # Named failure: the pin path sets code and shoot only, and checks-guard installs the old browser.
    def test_shoot_package_lock_edit_turns_on_the_checks_guard_job(self):
        p = ".github/shoot/package-lock.json"
        got = run([p], existing=[p])
        self.assertFlags(got, want_true=["code", "shoot"])
        self.assertIn("checks_guard", got, got)
        self.assertEqual(got["checks_guard"], "true", f"checks_guard: {got}")

    # pin.sh is the install script checks-guard runs from actions/playwright-setup. Named failure: an edit that
    # starts the shoot jobs and no checks-guard job leaves the checks-guard install on the old script.
    def test_playwright_pin_script_edit_turns_on_the_checks_guard_job(self):
        p = "actions/playwright-setup/pin.sh"
        got = run([p], existing=[p])
        self.assertFlags(got, want_true=["code", "shoot"])
        self.assertIn("checks_guard", got, got)
        self.assertEqual(got["checks_guard"], "true", f"checks_guard: {got}")

    # A .md edit under the action is docs, so no caller starts. Named failure: without the *.md carve-out, the
    # action arm starts the two shoot jobs and the two checks-guard jobs for a README edit.
    def test_playwright_readme_edit_turns_on_no_job(self):
        p = "actions/playwright-setup/README.md"
        got = run([p], existing=[p])
        self.assertFlags(got, want_false=["code", "shoot"])
        self.assertIn("checks_guard", got, got)
        self.assertEqual(got["checks_guard"], "false", f"checks_guard: {got}")


# The derived check (fix-5086). A scope row is a repo file that an arm after `*.md` takes off the `*)` fallback: the first arm that
# matches the file lies between them. The rows are read from ci-scope.sh, never typed (decision copied-lists-fail), so a row added
# or moved in the script is checked without an edit here. Three checks then read each non-test .py row from the repo.
ARM_HEADER = re.compile(r"^      ([^\s#][^)\n]*)\)", re.M)  # an arm's header: six spaces, its patterns, `)`; a nested case sits deeper


def repo_files():
    """-> every file of the repository, repo-relative with forward slashes, sorted. A filesystem walk, not git ls-files: a red run's
    copy has no .git. The folders test_nowindow.SKIP_DIRS names are left out."""
    found = []
    for folder, dirs, files in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in test_nowindow.SKIP_DIRS]
        found.extend(os.path.relpath(os.path.join(folder, f), REPO).replace(os.sep, "/") for f in files)
    return sorted(rel for rel in found if rel != ".git")


def script_arms():
    """-> the arms of ci-scope.sh's first `case "$gk"` block in file order, each one a list of its glob patterns."""
    with open(SCRIPT, encoding="utf-8") as f:
        text = f.read()
    start = text.index('case "$gk" in')
    end = text.index("\n    esac", start)
    return [m.group(1).split("|") for m in ARM_HEADER.finditer(text, start, end)]


def first_arm(rel, arms):
    """-> the index of the first arm with a pattern that matches `rel`, or None (bash `case` order, fnmatch globs)."""
    for i, pats in enumerate(arms):
        if any(fnmatch.fnmatchcase(rel, p) for p in pats):
            return i
    return None


def scope_rows():
    """-> the repo files the arms after `*.md` take off `*)`, sorted: the first arm that matches the file lies after `*.md` and before
    `*`. Every file of the repository is tested, so a file no arm names is never a row."""
    arms = script_arms()
    lo, hi = arms.index(["*.md"]), arms.index(["*"])
    rows = []
    for rel in repo_files():
        i = first_arm(rel, arms)
        if i is not None and lo < i < hi:
            rows.append(rel)
    return rows


_ROW_FLAGS = {}


def row_flags(rel):
    """-> run()'s flags for the repo file `rel` as an edit (existing), memoized: each file runs once per test process."""
    if rel not in _ROW_FLAGS:
        _ROW_FLAGS[rel] = run([rel], existing=[rel])
    return _ROW_FLAGS[rel]


def whole_tree_steps(text):
    """-> (job, step name, step if:, job if:, suite) for each checks.yml step that runs a WHOLE_TREE_SUITES suite, in file order. Such a
    step reads every non-test .py file of the checkout, so each row must start it."""
    whole = set(whole_tree_suites())
    return [(job, step_key(step, "name"), step_key(step, "if"), job_if(text, job), suite)
            for job in job_names(text) for step in step_blocks(job_block(text, job)) for suite in suite_paths(step) if suite in whole]


def step_misses(rel, flags, steps):
    """-> one line for `rel` naming each whole-tree step that a flag would start on a pull request but that does not start on `flags`,
    with the flags that start it (`a+b` when both are needed). [] when no such step is missed."""
    missed = []
    for job, name, step_if, job_expr, suite in steps:
        if job_runs(job_expr, flags, "pull_request") and step_runs(step_if, flags, "pull_request"):
            continue
        reads = set(re.findall(r"needs\.scope\.outputs\.(\w+)", f"{step_if or ''} {job_expr or ''}"))
        combo = starting_flags(job_expr, step_if, flags, reads)
        if combo is not None:
            missed.append(f"{suite} ({job}) needs {'+'.join(combo)}")
    return [f"{rel}: whole-tree steps that do not start: {'; '.join(missed)}"] if missed else []


# The selector, as lint_suites_main calls it (union and chain), for each path. One process for all paths: the selector scans from its
# working folder, so the child runs in the repo, and `tracked` is the walk, not git ls-files (a red run's copy has no .git).
SELECTOR_CODE = (
    "import json, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import mutate_guard as m\n"
    "req = json.load(sys.stdin)\n"
    "cache = {}\n"
    "print(json.dumps({p: sorted(m.suites_for_paths([p], req['tracked'], union=True, chain=True, cache=cache)) for p in req['paths']}))\n"
)


def selector_picks(paths):
    """-> {path: [suite, ...]}: the suites the CI selector picks for each path."""
    done = subprocess.run([sys.executable, "-c", SELECTOR_CODE, os.path.join(REPO, "hooks")], cwd=REPO,
                          input=json.dumps({"tracked": repo_files(), "paths": sorted(paths)}), capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.splitlines()[-1])


@unittest.skipUnless(BASH, "bash not on PATH")
class DerivedRows(unittest.TestCase):
    """The three checks over the derived rows. The control case proves the derivation reads the table: a row it misses fails the check."""

    def test_derived_rows_are_the_files_the_table_arms_take(self):
        rows = scope_rows()
        self.assertIn(".github/scripts/cancel_closed_pr_runs.py", rows, "the derivation finds no row of a literal arm after *.md")
        self.assertTrue(any(r.startswith("skills/waiting-page/") for r in rows), "the derivation finds no waiting-page row")
        self.assertNotIn("README.md", rows, "a *.md file is no row: the *.md arm takes it before the arms that follow")

    # Check 1: a whole-tree suite reads every non-test .py file, so each row must start each step that runs one. The misses name the
    # flag the step's if reads. Named failure: test_nowindow.py's Windows step does not start for touched-tests.py (checks_windows_rest_2 off).
    def test_each_python_row_starts_every_whole_tree_step(self):
        with open(os.path.join(REPO, ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
            steps = whole_tree_steps(f.read())
        self.assertTrue(steps, "no checks.yml step runs a WHOLE_TREE_SUITES suite, so the check would pass with nothing to check")
        misses = []
        for rel in test_nowindow.repo_python_paths(scope_rows()):
            misses += step_misses(rel, row_flags(rel), steps)
        self.assertEqual(misses, [], "a whole-tree step reads every non-test .py file, so each row must start it:\n  " + "\n  ".join(misses))

    # Check 2: a non-test .py file that loads a row by its path (loaded_reads: the literal reaches an open, a Path or a spec in that
    # module) loads it, so the loader's suites must be picked for the row too. A miss means the row goes back to `*)`. Named failure:
    # actions/push-skip/push-skip.py loads nightly-skip.py, and lint/test_push_skip.py is picked for the loader but not for the row.
    def test_each_python_row_a_loader_names_gets_the_loaders_suites(self):
        loaders = loaded_reads(REPO, test_nowindow.repo_python_files(REPO), test_nowindow.repo_python_paths(scope_rows()))
        self.assertTrue(loaders, "no non-test .py file names a row by path, so the check would pass with nothing to check")
        mods = {m for ms in loaders.values() for m in ms}
        picks = selector_picks(set(loaders) | mods)
        whole = set(whole_tree_suites())
        misses = []
        for row in sorted(loaders):
            for mod in loaders[row]:
                lack = sorted((set(picks[mod]) - whole) - set(picks[row]))
                if lack:
                    misses.append(f"{row}: loaded by {mod}, whose suites {' '.join(lack)} are not picked for it; return {row} to *)")
        self.assertEqual(misses, [], "a row a loader names by path must get the loader's suites, or go back to *):\n  " + "\n  ".join(misses))


# The guard arm of ci-scope.sh takes the guard set's files from hooks/guard-set.txt at run time, the one list the installers read too.
# It holds no list of its own, so a lane that adds a module edits one file. A missing or empty manifest turns every flag on, as an
# empty landed-dirs.txt does. Each case runs the real script in a scratch repo whose base holds the manifest the case names (run's
# guard_set). The probe module is modified, not added: an added file under hooks/ also sets the landed-dir flags and would hide the arm.
@unittest.skipUnless(BASH, "bash not on PATH")
class GuardSetManifest(FlagAsserts, unittest.TestCase):
    PROBE = "hooks/zz_manifest_probe.py"
    ARM_FLAGS = ["checks_windows", "checks_windows_rest", "checks_macos", "code", "guard", "sweep"]  # what an edit to guard.py sets

    @staticmethod
    def arm(got):
        """The job and suite flags the guard arm sets. `shoot` is left out: the export suite's own arm names guard.py and the
        shared modules it imports, and it can name no module that only the manifest names."""
        return {n: got[n] for n in ALL if n != "shoot"}

    def guard_py_edit(self, guard_set):
        """The arm's flags for an edit to hooks/guard.py in a base with this manifest. The scope of every case: the arm's own flags."""
        want = run(["hooks/guard.py"], existing=["hooks/guard.py"], guard_set=guard_set)
        self.assertFlags(want, want_true=self.ARM_FLAGS)
        return self.arm(want)

    def test_a_module_named_only_in_the_manifest_sets_the_flags_guard_py_sets(self):
        want = self.guard_py_edit(["zz_manifest_probe.py"])
        got = run([self.PROBE], existing=[self.PROBE], guard_set=["zz_manifest_probe.py"])
        self.assertEqual(self.arm(got), want, f"{self.PROBE} is named in the manifest and sets other flags than guard.py: {got}")

    def test_a_module_the_manifest_does_not_name_sets_no_guard_arm_flags(self):
        self.guard_py_edit(["zz_manifest_probe.py"])
        got = run(["hooks/git_reads.py"], existing=["hooks/git_reads.py"], guard_set=["zz_manifest_probe.py"])
        self.assertFlags(got, want_false=["sweep", "checks_windows"])  # the old arm's own copy named git_reads.py

    def test_a_module_the_manifest_names_sets_the_flags_guard_py_sets(self):  # control: the arm names it in the old code too
        want = self.guard_py_edit(["git_reads.py"])
        got = run(["hooks/git_reads.py"], existing=["hooks/git_reads.py"], guard_set=["git_reads.py"])
        self.assertEqual(self.arm(got), want, f"hooks/git_reads.py is named in the manifest and sets other flags than guard.py: {got}")

    def test_an_edit_to_the_manifest_sets_the_flags_guard_py_sets(self):
        want = self.guard_py_edit(["git_reads.py"])
        got = run([GUARD_SET_REL], existing=[GUARD_SET_REL], contents={GUARD_SET_REL: "git_reads.py\n"})
        self.assertEqual(self.arm(got), want, f"an edit to {GUARD_SET_REL} sets other flags than guard.py: {got}")

    def test_an_empty_manifest_turns_every_flag_on(self):
        self.guard_py_edit(["git_reads.py"])  # scope: the same edit scopes down with a manifest that has entries
        got = run(["hooks/git_reads.py"], existing=["hooks/git_reads.py"], guard_set=[])
        for n in ALL:
            self.assertEqual(got[n], "true", f"{n} is off with an empty manifest, so the fail-safe did not set it: {got}")

    def test_a_missing_manifest_turns_every_flag_on(self):
        self.guard_py_edit(["git_reads.py"])
        got = run(["hooks/git_reads.py"], existing=["hooks/git_reads.py"], guard_set=False)
        for n in ALL:
            self.assertEqual(got[n], "true", f"{n} is off with no manifest, so the fail-safe did not set it: {got}")


# guard_read_files reads GUARD_READ_FILES whole or fails. Each source is written to the run folder and read through
# MUTATE_GUARD, the path the reader opens by default. A source passed as an argument would be a TypeError on a reader
# that takes none: a crash, not the assert these cases name.
class GuardReadsReader(unittest.TestCase):
    OK = [
        ("tuple", 'GUARD_READ_FILES = (os.path.join("bin", "sim-lease"),)\n', ["bin/sim-lease"]),
        ("list", 'GUARD_READ_FILES = [os.path.join("merge", "merge.py")]\n', ["merge/merge.py"]),
        ("four entries", "GUARD_READ_FILES = (\n"
         '    os.path.join("bin", "sim-lease"),\n'
         '    os.path.join("merge", "merge.py"),\n'
         '    os.path.join("actions", "ci-alarm", "events.json"),\n'
         '    os.path.join("actions", "ci-alarm", "clear_rule.py"),\n)\n',
         ["bin/sim-lease", "merge/merge.py", "actions/ci-alarm/events.json", "actions/ci-alarm/clear_rule.py"]),
    ]
    # (form, source, the line the failure names or None). The reader cannot read each of these whole, so it must raise.
    FAIL = [
        ("augmented assignment", 'GUARD_READ_FILES = (os.path.join("bin", "sim-lease"),)\n'
         'GUARD_READ_FILES += (os.path.join("janitor", "sweep.py"),)\n', 2),
        ("second assignment", 'GUARD_READ_FILES = (os.path.join("bin", "sim-lease"),)\n'
         'GUARD_READ_FILES = (os.path.join("janitor", "sweep.py"),)\n', 2),
        ("annotated assignment", 'GUARD_READ_FILES: tuple = (os.path.join("bin", "sim-lease"),)\n', 1),
        ("append call", 'GUARD_READ_FILES = [os.path.join("bin", "sim-lease")]\n'
         'GUARD_READ_FILES.append(os.path.join("janitor", "sweep.py"))\n', 2),
        ("extend call", 'GUARD_READ_FILES = [os.path.join("bin", "sim-lease")]\n'
         'GUARD_READ_FILES.extend([os.path.join("janitor", "sweep.py")])\n', 2),
        ("extend in a def body", 'GUARD_READ_FILES = [os.path.join("bin", "sim-lease")]\n'
         'def add_sweep():\n    GUARD_READ_FILES.extend([os.path.join("janitor", "sweep.py")])\n', 2),
        ("rebind in an if", 'GUARD_READ_FILES = (os.path.join("bin", "sim-lease"),)\n'
         'if True:\n    GUARD_READ_FILES = (os.path.join("janitor", "sweep.py"),)\n', 2),
        ("item store", 'GUARD_READ_FILES = [os.path.join("bin", "sim-lease")]\n'
         'GUARD_READ_FILES[0] = os.path.join("janitor", "sweep.py")\n', 2),
        ("empty tuple", "GUARD_READ_FILES = ()\n", 1),
        ("empty list", "GUARD_READ_FILES = []\n", 1),
        ("no assignment", "OTHER = 1\n", None),
    ]

    def reads_of(self, form, text, reader=guard_read_files):
        """-> reader() on `text`, which is written to the run folder and read through MUTATE_GUARD. The reader is guard_read_files
        (GUARD_READ_FILES) or guard_read_folders (GUARD_READ_FOLDERS): one home for both reads."""
        path = os.path.join(RUN_DIR, form.replace(" ", "-") + ".py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        with mock.patch.object(sys.modules[__name__], "MUTATE_GUARD", path):
            return reader()

    def test_a_tuple_or_list_reads_whole(self):
        for form, text, want in self.OK:
            with self.subTest(form=form):
                self.assertEqual(self.reads_of(form, text), want)

    def test_every_other_form_fails_and_names_its_line(self):
        for form, text, line in self.FAIL:
            with self.subTest(form=form):
                try:
                    got = self.reads_of(form, text)
                except AssertionError as e:
                    if line is not None:
                        self.assertIn(" line %d: " % line, str(e))
                else:
                    self.fail("%s: the reader read %s and did not fail" % (form, got))

    def test_a_read_only_call_reads_whole_and_a_mutating_call_fails(self):
        # .index and .count read the list and change nothing, so the reader reads it whole. .append changes it, so it fails.
        for name in ("index", "count"):
            with self.subTest(call=name):
                text = ('GUARD_READ_FILES = [os.path.join("bin", "sim-lease")]\n'
                        'GUARD_READ_FILES.%s(os.path.join("bin", "sim-lease"))\n' % name)
                self.assertEqual(self.reads_of("read only " + name, text), ["bin/sim-lease"])
        with self.assertRaises(AssertionError) as cm:
            self.reads_of("append call", 'GUARD_READ_FILES = [os.path.join("bin", "sim-lease")]\n'
                          'GUARD_READ_FILES.append(os.path.join("janitor", "sweep.py"))\n')
        self.assertIn(" line 2: ", str(cm.exception))

    # GUARD_MUTATORS (above) names each call that changes a list. The reader fails each one called on GUARD_READ_FILES. The fixture
    # is a bare call: the reader parses it and never runs it. Named failure: the reader reads a call with a listed name as a read,
    # so a change by that method passes unseen.
    def test_every_guard_mutator_called_on_the_read_list_fails_the_reader(self):
        for name in sorted(GUARD_MUTATORS):
            with self.subTest(method=name):
                text = 'GUARD_READ_FILES = [os.path.join("bin", "sim-lease")]\nGUARD_READ_FILES.%s()\n' % name
                with self.assertRaises(AssertionError, msg="GUARD_READ_FILES.%s() reads whole, so the change passes unseen" % name):
                    self.reads_of("mutator " + name, text)

    # GUARD_READ_FOLDERS names the folders the guard copies whole. guard_read_folders reads it as guard_read_files reads its list: a tuple
    # or list of string literals, read whole, or the reader fails and names its line.
    FOLDER_OK = [
        ("folders tuple", 'GUARD_READ_FOLDERS = ("lint", "janitor")\n', ["lint", "janitor"]),
        ("folders list", 'GUARD_READ_FOLDERS = ["lint"]\n', ["lint"]),
    ]
    FOLDER_FAIL = [
        ("folder name entry", 'GUARD_READ_FOLDERS = ("lint", FOLDER)\n', 1),
        ("empty folders", "GUARD_READ_FOLDERS = ()\n", 1),
        ("second folders assignment", 'GUARD_READ_FOLDERS = ("lint",)\nGUARD_READ_FOLDERS = ("janitor",)\n', 2),
    ]

    def test_guard_read_folders_reads_whole_or_fails_naming_its_line(self):
        for form, text, want in self.FOLDER_OK:
            with self.subTest(form=form):
                self.assertEqual(self.reads_of(form, text, guard_read_folders), want)
        for form, text, line in self.FOLDER_FAIL:
            with self.subTest(form=form):
                with self.assertRaises(AssertionError) as cm:
                    self.reads_of(form, text, guard_read_folders)
                self.assertIn(" line %d: " % line, str(cm.exception))

    # The real module: GUARD_READ_FOLDERS names at least one folder, and each one is a folder of the checkout. Named failure: a folder the
    # guard copies whole is renamed or dropped in the module, and no case notices.
    def test_guard_read_folders_names_folders_of_the_checkout(self):
        folders = guard_read_folders()
        self.assertTrue(folders, "GUARD_READ_FOLDERS names no folder")
        for folder in folders:
            with self.subTest(folder=folder):
                self.assertTrue(os.path.isdir(os.path.join(HERE, "..", folder)),
                                f"GUARD_READ_FOLDERS names {folder}, which is not a folder of the checkout")


# A records-only push after a fully green head. GREEN_HEAD names the
# pull request's newest earlier head whose `checks` run was fully green. When the delta from it to HEAD changes only comments, the 13 job and suite flags below are false, and so is mutation_report: the shortcut skips every job of the push.
# The four lint flags keep their whole-PR values. Every other case runs as before: the flags follow the whole PR diff
# against BASE_SHA.
def differing(got, want, names=None):
    """-> the sorted names whose value in `got` is not `want`'s. Default: every name either one holds."""
    names = set(got) | set(want) if names is None else names
    return sorted(n for n in names if got.get(n) != want.get(n))


@unittest.skipUnless(BASH, "bash not on PATH")
class RecordsOnlyPush(unittest.TestCase):
    CODE = ["hooks/guard.py"]  # the whole PR diff holds a code file, so the whole-PR result turns the jobs on
    DELTA = "lib/delta.py"  # the delta after the green head: a comment change to a code file the earlier head holds
    OLD, NEW = "X = 1  # old\n", "X = 1  # new\n"
    OFF = JOB_FLAGS + STEP_FLAGS + DERIVED_FLAGS  # the 13 flags a records-only push after a green head turns off
    ABSENT_SHA = "0123456789abcdef0123456789abcdef01234567"  # a sha no scratch repo holds
    BASE_CHANGE = "janitor/sweep.py"  # a base change the merge commit brings in, never in the pull request's own diff

    def after_green(self, paths=None, green=None, **kw):
        """A run whose earlier head holds the code and DELTA's old text, and whose head commit writes `paths` (DELTA's comment change by default)."""
        return run(paths if paths is not None else [self.DELTA], green=(green if green is not None else self.CODE) + [self.DELTA],
                   contents={self.DELTA: self.NEW}, green_contents={self.DELTA: self.OLD}, **kw)

    def whole_pr(self, paths, contents=None, landed=None):
        """The whole PR diff: `paths` in one head commit, with GREEN_HEAD empty. `landed` is run()'s landed-dirs list."""
        return run(paths, contents={self.DELTA: self.NEW, **(contents or {})}, landed=landed)

    def assertSkipFlag(self, got, skipped):
        """records_only_skip is 'true' when the shortcut forced the 13 flags off, and 'false' in every other case."""
        self.assertIn("records_only_skip", got, f"ci-scope.sh writes no records_only_skip line: {got}")
        want = "true" if skipped else "false"
        self.assertEqual(got["records_only_skip"], want, f"records_only_skip is {got['records_only_skip']}, want {want}: {got}")

    # A sibling GREEN_HEAD is not an earlier head of HEAD. Its tree differs from HEAD's by the comment change alone, so the
    # delta lists exactly that path, and only the ancestry check tells it apart from a real earlier head. The flags must
    # follow the whole PR diff, never the shortcut.
    def test_records_only_green_head_not_an_ancestor_of_head_runs_everything(self):
        whole = self.whole_pr(self.CODE + [self.DELTA])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = self.after_green(green_sibling=True, facts=facts)
        self.assertEqual(facts.get("delta"), [self.DELTA],
                         f"scope: the delta from GREEN_HEAD to HEAD is not the comment change alone: {facts}")
        self.assertIs(facts.get("ancestor"), False, f"scope: GREEN_HEAD is an ancestor of HEAD: {facts}")
        self.assertEqual(differing(got, whole), [], f"a sibling GREEN_HEAD moved a flag off the whole PR diff: {got}")
        self.assertSkipFlag(got, False)

    def test_records_only_delta_after_green_head_sets_all_13_flags_off(self):
        whole = self.whole_pr(self.CODE + [self.DELTA])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = self.after_green(facts=facts)
        self.assertEqual(facts.get("delta"), [self.DELTA],
                         f"scope: the delta from GREEN_HEAD to HEAD is not the comment change alone: {facts}")
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        for n in self.OFF:
            self.assertEqual(got.get(n), "false", f"{n} stays on after a records-only push past a green head: {got}")
        keep = list(LINT_FLAGS)
        self.assertEqual(differing(got, whole, keep), [], f"a lint flag moved off the whole PR diff: {got}")

    # The skip flag is 'true' exactly when the shortcut forced the 13 flags off. In CI HEAD is the merge commit, so the merged
    # shape is checked too. The facts are read before the flags and the flag (P7).
    def test_records_only_skip_flag_is_true_when_the_shortcut_forces_the_flags_off(self):
        for merged in (None, [self.BASE_CHANGE]):
            with self.subTest(merged=merged):
                facts = {}
                got = self.after_green(merged=merged, facts=facts)
                self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                self.assertEqual(facts.get("delta_pr_head"), [self.DELTA],
                                 f"scope: the delta to PR_HEAD is not the comment change alone: {facts}")
                for n in self.OFF:
                    self.assertEqual(got.get(n), "false", f"{n} stays on after a records-only push past a green head: {got}")
                self.assertSkipFlag(got, True)

    # GREEN_HEAD empty: the earlier head is unknown or its run was red. The whole PR diff decides, as before.
    def test_records_only_green_head_empty_runs_as_before(self):
        whole = self.whole_pr(self.CODE + [self.DELTA])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = self.after_green(green_head="", facts=facts)
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
        self.assertEqual(differing(got, whole), [], f"an empty GREEN_HEAD moved a flag off the whole PR diff: {got}")
        self.assertSkipFlag(got, False)

    # GREEN_HEAD names a sha the repo lacks: git cannot read the delta from it, so the whole PR diff decides. Never green.
    def test_records_only_green_head_absent_from_repo_runs_as_before(self):
        whole = self.whole_pr(self.CODE + [self.DELTA])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = self.after_green(green_head=self.ABSENT_SHA, facts=facts)
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the real earlier head's delta is not records only: {facts}")
        self.assertEqual(differing(got, whole), [], f"an absent GREEN_HEAD moved a flag off the whole PR diff: {got}")
        self.assertSkipFlag(got, False)

    # An empty landed-dirs.txt is the fail-safe: every flag is on. The shortcut's inputs all hold here (GREEN_HEAD is an earlier
    # head and the delta is the comment change alone), so only the fail-safe keeps the flags on. The whole PR diff is read with
    # the same empty list.
    def test_records_only_empty_landed_dirs_list_runs_everything(self):
        whole = self.whole_pr(self.CODE + [self.DELTA], landed=[])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = self.after_green(landed=[], facts=facts)
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        self.assertEqual(facts.get("delta"), [self.DELTA],
                         f"scope: the delta from GREEN_HEAD to HEAD is not the comment change alone: {facts}")
        self.assertSkipFlag(got, False)
        for n in self.OFF:
            self.assertEqual(got.get(n), "true", f"{n} is off with an empty landed-dirs list, so the fail-safe did not set it: {got}")
        self.assertEqual(differing(got, whole), [], f"an empty landed-dirs list moved a flag off the whole PR diff: {got}")

    # Only a comment change skips. A second path, of any kind, , so a second path, of any kind, runs the whole PR diff.
    def test_records_only_delta_with_one_other_path_runs_as_before(self):
        for other in ("README.md", "hooks/extra.py"):
            with self.subTest(other=other):
                whole = self.whole_pr(self.CODE + [self.DELTA, other])
                self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
                facts = {}
                got = self.after_green([self.DELTA, other], facts=facts)
                self.assertEqual(facts.get("delta"), sorted([self.DELTA, other]), f"scope: the delta is not the two paths: {facts}")
                self.assertEqual(differing(got, whole), [], f"a second delta path moved a flag off the whole PR diff: {got}")
                self.assertSkipFlag(got, False)

    # A push past a fully green head skips the same 13 flags as a pull request. Ruling 830 c (every job on a records-only
    # push after a green head), widened by item 857 pick b (19:48 CST Nov 15). Named failure: a records-only push keeps a job
    # flag on, so its job still runs.
    # The delta is asserted before the flags (P7).
    def test_records_only_push_after_green_head_turns_the_jobs_off(self):
        facts = {}
        got = self.after_green(event="push", facts=facts)
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
        for n in self.OFF:
            self.assertEqual(got.get(n), "false", f"{n} stays on after a records-only push past a green head: {got}")
        self.assertSkipFlag(got, True)

    # An empty delta (no commit past GREEN_HEAD) is not records-only, so the whole PR diff decides.
    def test_records_only_empty_delta_runs_as_before(self):
        whole = self.whole_pr(self.CODE)
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = run([], green=self.CODE, facts=facts)
        self.assertEqual(facts.get("delta"), [], f"scope: the delta from GREEN_HEAD to HEAD is not empty: {facts}")
        self.assertEqual(differing(got, whole), [], f"an empty delta moved a flag off the whole PR diff: {got}")
        self.assertSkipFlag(got, False)

    # A docs page alone after a green head is no comment change, so it runs the whole PR diff. docs/records.md is such a page: it
    # skips nothing (the page is CI's, not tracked).
    def test_records_only_other_docs_page_alone_runs_as_before(self):
        for other in ("docs/notes.md", "docs/records.md"):
            with self.subTest(other=other):
                whole = self.whole_pr(self.CODE + [other])
                self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
                facts = {}
                got = run([other], green=self.CODE, facts=facts)
                self.assertEqual(facts.get("delta"), [other], f"scope: the delta is not the one docs page: {facts}")
                self.assertEqual(differing(got, whole), [], f"a docs page delta moved a flag: {got}")
                self.assertSkipFlag(got, False)

    # In CI HEAD is the merge commit, which also holds a base change the pull request did not make. The delta must run to
    # PR_HEAD, the pull request's own head, or that base change keeps the jobs on. The delta is asserted before the flags.
    def test_records_only_uses_pr_head_not_the_merge_commit_skips_the_jobs(self):
        whole = self.whole_pr(self.CODE + [self.DELTA])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = self.after_green(merged=[self.BASE_CHANGE], facts=facts)
        self.assertNotEqual(facts.get("delta_head"), [self.DELTA],
                            f"scope: the delta to the merge commit is records only, so the base change is not in it: {facts}")
        self.assertEqual(facts.get("delta_pr_head"), [self.DELTA],
                         f"scope: the delta to PR_HEAD is not the comment change alone: {facts}")
        for n in self.OFF:
            self.assertEqual(got.get(n), "false", f"{n} stays on: the delta ran to the merge commit, not PR_HEAD: {got}")
        keep = list(LINT_FLAGS)
        self.assertEqual(differing(got, whole, keep), [], f"a lint flag moved off the whole PR diff: {got}")

    # The control beside the case above: a second delta path runs the whole PR diff, with the base change in the merge commit too.
    def test_records_only_uses_pr_head_not_the_merge_commit_second_path_runs_as_before(self):
        other = "hooks/extra.py"
        whole = self.whole_pr(self.CODE + [self.DELTA, other])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        facts = {}
        got = self.after_green([self.DELTA, other], merged=[self.BASE_CHANGE], facts=facts)
        self.assertEqual(facts.get("delta_pr_head"), sorted([self.DELTA, other]), f"scope: the delta to PR_HEAD is not the two paths: {facts}")
        self.assertEqual(differing(got, whole), [], f"a second delta path moved a flag off the whole PR diff: {got}")
        self.assertSkipFlag(got, False)

    # The shortcut turns off every job of a records-only push, the mutation-report job included, whatever the head ref.
    # The scope is asserted before the flag (P7): the shortcut applies, then mutation_report is read.
    def test_records_only_mutation_report_skip_applies_integration_branch_is_false(self):
        facts = {}
        got = self.after_green(head_ref="batch-x", facts=facts)
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
        self.assertSkipFlag(got, True)
        self.assertEqual(got.get("mutation_report"), "false", f"a records-only push on a batch pull request turns mutation_report on: {got}")

    # The same shortcut on a pull request from another branch: mutation_report is false, as it was before the shortcut.
    def test_records_only_mutation_report_skip_applies_lane_branch_is_false(self):
        facts = {}
        got = self.after_green(head_ref="lane-x", facts=facts)
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
        self.assertSkipFlag(got, True)
        self.assertEqual(got.get("mutation_report"), "false", f"a records-only push on a lane pull request turns mutation_report on: {got}")

    # The control beside the two cases above: GREEN_HEAD empty, so the shortcut does not apply and a batch pull request keeps
    # mutation_report on. The skip is asserted before the flag (P7).
    def test_records_only_mutation_report_skip_does_not_apply_integration_branch_is_true(self):
        facts = {}
        got = self.after_green(green_head="", head_ref="batch-x", facts=facts)
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
        self.assertSkipFlag(got, False)
        self.assertEqual(got.get("mutation_report"), "true", f"a batch pull request with no green head turns mutation_report off: {got}")

    # Ruling 830 c, widened by item 857 pick b (19:48 CST Nov 15): a records-only push past a green head turns
    # mutation_report off too. Named failure: the
    # mutation-report job starts on a records-only push. The scope is asserted before the flag (P7).
    def test_records_only_push_after_green_head_turns_mutation_report_off(self):
        facts = {}
        got = self.after_green(event="push", facts=facts)
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
        self.assertSkipFlag(got, True)
        self.assertEqual(got.get("mutation_report"), "false", f"a records-only push past a green head turns mutation_report on: {got}")

    # Controls for the wider skip: a push with no earlier green head, or with a second delta path, runs every
    # flag as before. Named failure: the skip reads a GREEN_HEAD or a delta it must not.
    def test_records_only_push_with_no_earlier_green_head_runs_everything(self):
        facts = {}
        got = self.after_green(green_head="", event="push", facts=facts)
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
        self.assertSkipFlag(got, False)
        for n in JOB_FLAGS + DERIVED_FLAGS + STEP_FLAGS:
            self.assertEqual(got.get(n), "true", f"a push with no green head runs {n} as before: {got}")
        self.assertEqual(got.get("mutation_report"), "true", f"a push with no green head turns mutation_report off: {got}")

    def test_records_only_push_with_a_second_path_runs_everything(self):
        other = "hooks/extra.py"
        facts = {}
        got = self.after_green([self.DELTA, other], event="push", facts=facts)
        self.assertEqual(facts.get("delta"), sorted([self.DELTA, other]), f"scope: the delta is not the two paths: {facts}")
        self.assertSkipFlag(got, False)
        for n in JOB_FLAGS + DERIVED_FLAGS + STEP_FLAGS:
            self.assertEqual(got.get(n), "true", f"a push with a second delta path runs {n} as before: {got}")

    # A schedule and a dispatch never take the shortcut, whatever the delta and GREEN_HEAD: the nightly run and a manual run keep
    # every job on. Named failure: the wider skip reaches a run that is neither a push nor a pull request.
    def test_records_only_schedule_and_dispatch_run_everything(self):
        for event in ("schedule", "workflow_dispatch"):
            with self.subTest(event=event):
                facts = {}
                got = self.after_green(event=event, facts=facts)
                self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
                self.assertSkipFlag(got, False)
                for n in JOB_FLAGS + DERIVED_FLAGS + STEP_FLAGS:
                    self.assertEqual(got.get(n), "true", f"a {event} run turns {n} off: {got}")

    # The records-only skip drops the 13 job and suite flags and keeps the doc_* flags: the Hook catalog, Glossary and Retired repo
    # steps read them on a records-only push. The facts and the skip are read before the doc flags (P7).
    def test_records_only_skip_keeps_the_doc_flags(self):
        whole = self.whole_pr(self.CODE + [self.DELTA])
        self.assertEqual(whole.get("code"), "true", f"scope: the whole PR diff must turn code on: {whole}")
        self.assertEqual(whole.get("doc_any"), "true", f"scope: the whole PR diff must set doc_any: {whole}")
        facts = {}
        got = self.after_green(facts=facts)
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta from GREEN_HEAD to HEAD is not the comment change alone: {facts}")
        self.assertSkipFlag(got, True)
        self.assertEqual(differing(got, whole, DOC_FLAGS), [], f"the records-only skip moved a doc flag off the whole PR diff: {got}")


# A delta from a fully green head that changes only comments in a .py or .sh file skips the code suites, as a records-only
# delta does. A docstring is code: the suites read its text, so a change to it keeps them on. The lint flags keep their
# values: the narration lint and the red-run lint read the changed text.
PY_PATH = "lib/tidy.py"
SH_PATH = "lib/tidy.sh"
SECTION_PATH = "tests/guard/s43882-tidy.py"  # a guard section file: its line 1 `# section <n>` is the header lint/_guard_sections.py reads
COMMENT_EDIT = ("def tidy(x):\n    return x + 1  # old note\n", "def tidy(x):\n    return x + 1  # new note\n")  # (green, head)
# The flags a comment-only delta turns off: the 14 the records-only skip turns off, and mutation_report.
SKIP_FLAGS = JOB_FLAGS + STEP_FLAGS + DERIVED_FLAGS + ["windows_guard", "mutation_report"]


def edit_run(green, head, event, facts, path=PY_PATH):
    """-> the flags of a run whose earlier head holds `path` as the text `green` and whose HEAD holds it as `head`. Fills `facts`."""
    return run([path], green=[path], green_contents={path: green}, contents={path: head}, event=event, facts=facts)


def mode_run(green, head, event, facts, path=SH_PATH):
    """-> the flags of a run whose HEAD sets `path`'s executable bit and holds it as `head`, its earlier head as `green`. Fills `facts`."""
    return run([path], green=[path], green_contents={path: green}, contents={path: head}, event=event, facts=facts, modes=[path])


@unittest.skipUnless(BASH, "bash not on PATH")
class CommentOnlyDelta(unittest.TestCase):
    """A delta that changes only comments skips the code suites. A docstring change, a token change, a shebang change, a
    continuation-line change, a file that does not parse, or a code file beside the change keeps them on, and so does a change
    to a file the judge reads. The red cases name a skip; the rest are controls."""
    EVENTS = ("push", "pull_request")

    def assertSuitesOff(self, got, label):
        for n in SKIP_FLAGS:
            self.assertEqual(got.get(n), "false", f"{n} stays on after {label}: {got}")

    def assertLintsOn(self, got, label):
        for n in ("lint_red_run", "lint_comment_narration"):
            self.assertEqual(got.get(n), "true", f"{n} is off after {label}, so the lint that reads the text does not run: {got}")

    def assertCodeOn(self, got, label):
        self.assertEqual(got.get("code"), "true", f"code is off after {label}, so the code suites do not run: {got}")

    # Named failure: a comment-only .py delta runs the code suites. The second case is a file that holds only comments. The last
    # three are controls: a later comment changes under an unchanged section header, a line-1 comment that is not a header changes,
    # and a header-looking comment off line 1 of an ordinary file changes.
    def test_python_comment_only_delta_sets_no_code_flag(self):
        cases = [
            ("a comment changed and one added", PY_PATH, "def tidy(x):\n    return x + 1  # old note\n",
             "# Added above the function.\ndef tidy(x):\n    return x + 1  # new note\n"),
            ("a file of comments only", PY_PATH, "# old note\n", "# new note\n"),
            ("a later comment changed under a section header", SECTION_PATH,
             "# section 43882\nX = 1  # old note\n", "# section 43882\nX = 1  # new note\n"),
            ("a line-1 comment that is not a header changed", PY_PATH, "# helpers\nX = 1\n", "# helper utils\nX = 1\n"),
            ("a header-looking comment off line 1 changed", PY_PATH, "X = 1\nY = 2\n# section 5\n", "X = 1\nY = 2\n# section 6\n"),
        ]
        for label, path, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(case=label, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                    self.assertSuitesOff(got, f"a comment-only {path} delta ({label}) on a {event} run")
                    self.assertLintsOn(got, f"a comment-only {path} delta ({label}) on a {event} run")

    # Named failure: a comment-only .sh delta runs the code suites.
    def test_shell_comment_only_delta_sets_no_code_flag(self):
        green = "#!/usr/bin/env bash\n# Old note.\necho hi  # old\n"
        head = "#!/usr/bin/env bash\n# New note, with a second line.\necho hi  # new\n"
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(green, head, event, facts, path=SH_PATH)
                self.assertEqual(facts.get("delta"), [SH_PATH], f"scope: the delta from GREEN_HEAD is not the one .sh file: {facts}")
                self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                self.assertSuitesOff(got, f"a comment-only .sh delta on a {event} run")
                self.assertLintsOn(got, f"a comment-only .sh delta on a {event} run")

    # Named failure: a mode-only change to a .sh file reads as comment-only, since its text is the same in both heads, so the code
    # suites go off. The executable bit is code: the suites stay on. The second case also changes a comment, and stays on too.
    def test_a_mode_change_to_a_shell_file_keeps_the_code_suites_on(self):
        body = "#!/usr/bin/env bash\necho hi  # same\n"
        cases = [
            ("the mode alone", body, body),
            ("a comment and the mode", "#!/usr/bin/env bash\necho hi  # old\n", "#!/usr/bin/env bash\necho hi  # new\n"),
        ]
        for label, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(case=label, event=event):
                    facts = {}
                    got = mode_run(green, head, event, facts)
                    self.assertEqual(facts.get("delta"), [SH_PATH], f"scope: the delta from GREEN_HEAD is not the one .sh file: {facts}")
                    self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                    self.assertCodeOn(got, f"a .sh delta with {label} on a {event} run")

    # Named failure: a '#' inside a string is read as a comment start, so the comment change beside it runs the suites.
    def test_a_hash_inside_a_string_does_not_hide_a_comment_only_change(self):
        cases = [
            (PY_PATH, 'TAG = "#one"  # old note\n', 'TAG = "#one"  # new note\n'),
            (SH_PATH, 'echo "#one"  # old note\n', 'echo "#one"  # new note\n'),
        ]
        for path, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertSuitesOff(got, f"a comment-only {path} delta that holds a '#' in a string, on a {event} run")

    # Named failure: a lone quote in a comment reads as an open string, so the comment change beside it runs the suites.
    def test_a_lone_quote_in_a_comment_does_not_hide_a_comment_only_change(self):
        cases = [
            (PY_PATH, "X = 1  # old\n", "X = 1  # don't keep this\n"),
            (SH_PATH, "echo hi  # old\n", "echo hi  # it's new\n"),
        ]
        for path, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertSuitesOff(got, f"a comment-only {path} delta with a lone quote, on a {event} run")

    # Named failure: a docstring change skips the code suites. A docstring is code, since the suites read its text (the hook
    # catalog, the reinstall and session-role suites), so a change to a module, class or function docstring keeps them on.
    def test_a_docstring_change_keeps_the_code_suites_on(self):
        cases = [
            ('def tidy(x):\n    """Old summary."""\n    return x + 1\n',
             'def tidy(x):\n    """New summary.\n\n    Longer text here.\n    """\n    return x + 1\n'),
            ('"""Old module."""\nX = 1\n', '"""New module."""\nX = 1\n'),
            ('class Tidy:\n    """Old class."""\n    X = 1\n', 'class Tidy:\n    """New class."""\n    X = 1\n'),
        ]
        for green, head in cases:
            for event in self.EVENTS:
                with self.subTest(green=green, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts)
                    self.assertEqual(facts.get("delta"), [PY_PATH], f"scope: the delta from GREEN_HEAD is not the one .py file: {facts}")
                    self.assertCodeOn(got, f"a docstring change in a .py file on a {event} run")

    # Named failure: a string on a docstring's closing row is read as docstring text, so its change skips the code suites.
    # The string is code: `; v = "old"` follows the docstring on the same row.
    def test_a_string_on_a_docstring_closing_row_keeps_the_code_suites_on(self):
        green = 'def tidy(x):\n    """Doc\n    """; v = "old"\n    return v\n'
        head = 'def tidy(x):\n    """Doc\n    """; v = "new"\n    return v\n'
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(green, head, event, facts)
                self.assertEqual(facts.get("delta"), [PY_PATH], f"scope: the delta from GREEN_HEAD is not the one .py file: {facts}")
                self.assertCodeOn(got, f"a string on a docstring's closing row changed on a {event} run")

    # Named failure: a comment line added or removed after a `\` continuation skips the code suites. The comment ends the
    # command, so the line after it runs as a new command: `echo one \` then `# note` then `two` runs `echo one`, then `two`.
    def test_a_shell_comment_after_a_continuation_keeps_the_code_suites_on(self):
        cases = [
            ("a comment line added", "echo one \\\n  two\n", "echo one \\\n# note\n  two\n"),
            ("a comment line removed", "echo one \\\n# note\n  two\n", "echo one \\\n  two\n"),
        ]
        for label, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(case=label, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=SH_PATH)
                    self.assertEqual(facts.get("delta"), [SH_PATH], f"scope: the delta from GREEN_HEAD is not the one .sh file: {facts}")
                    self.assertCodeOn(got, f"{label} after a continuation in a .sh file on a {event} run")

    # Named failure: a comment line after a plain line, with no `\` continuation before it, is comment-only, so its change skips the code suites.
    def test_a_shell_comment_after_a_plain_line_stays_comment_only(self):
        green, head = "echo one\necho two\n", "echo one\n# note\necho two\n"
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(green, head, event, facts, path=SH_PATH)
                self.assertEqual(facts.get("delta"), [SH_PATH], f"scope: the delta from GREEN_HEAD is not the one .sh file: {facts}")
                self.assertSuitesOff(got, f"a comment line added after a plain line in a .sh file on a {event} run")

    # Named failure: a change to a file the judge reads (lint/comment_only.py, lint/check_comment_narration.py, hooks/_nowindow.py)
    # is never comment-only, so a comment change to one keeps the code suites on. The judge would otherwise vouch for its own change.
    def test_a_comment_change_to_a_file_the_judge_reads_keeps_the_code_suites_on(self):
        for path in ("lint/comment_only.py", "lint/check_comment_narration.py", "hooks/_nowindow.py"):
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = edit_run("X = 1  # old\n", "X = 1  # new\n", event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertCodeOn(got, f"a comment change to {path}, which the judge reads, on a {event} run")
        # The queue rule read is never comment-only either: its answer turns heavy jobs off.
        path = "actions/queue-scope/queue-scope.sh"
        for event in self.EVENTS:
            with self.subTest(path=path, event=event):
                facts = {}
                got = edit_run("x=1  # old\n", "x=1  # new\n", event, facts, path=path)
                self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                self.assertCodeOn(got, f"a comment change to {path}, on a {event} run")

    # Named failure: a line-1 comment that is code keeps the code suites on. A shebang is a COMMENT token to the tokenizer, but it
    # picks the interpreter. A guard section header (`# section <n>`) on line 1 is read by the guard, so a renumber or an added
    # header is code. A UTF-8 BOM added to or removed from a section header is code too: the tokenizer drops it, but the guard
    # reads the file as UTF-8 without the BOM signature, so a BOM in front of the header hides the header from it.
    def test_a_line_one_comment_that_is_code_keeps_the_code_suites_on(self):
        cases = [
            ("a shebang changed", PY_PATH, "#!/usr/bin/env python3\nX = 1\n", "#!/usr/bin/env python3.12\nX = 1\n"),
            ("a shebang changed", SH_PATH, "#!/usr/bin/env bash\necho hi\n", "#!/bin/sh\necho hi\n"),
            ("a section header renumbered", SECTION_PATH, "# section 43882\nX = 1\n", "# section 43883\nX = 1\n"),
            ("a section header added to a file with none", SECTION_PATH, "X = 1\n", "# section 5\nX = 1\n"),
            ("a BOM added before a section header", SECTION_PATH, "# section 5\nX = 1\n", "﻿# section 5\nX = 1\n"),
            ("a BOM removed from a section header", SECTION_PATH, "﻿# section 5\nX = 1\n", "# section 5\nX = 1\n"),
        ]
        for label, path, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(case=label, path=path, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertCodeOn(got, f"{label} in {path} on a {event} run")

    # Control: a code token change beside a comment change keeps the code suites on.
    def test_a_code_change_beside_a_comment_change_keeps_the_code_suites_on(self):
        cases = [
            (PY_PATH, "def tidy(x):\n    return x + 1  # old\n", "def tidy(x):\n    return x + 2  # new\n"),
            (SH_PATH, "echo hi  # old\n", "echo ho  # new\n"),
        ]
        for path, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertCodeOn(got, f"a code change beside a comment change in {path} on a {event} run")

    # Control: a '#' that is code, inside a string or a parameter expansion, is not a comment, so its change keeps the suites on.
    def test_a_hash_that_is_code_keeps_the_code_suites_on(self):
        cases = [
            (PY_PATH, 'NAME = "a#b"  # note\n', 'NAME = "a#c"  # note\n'),
            (SH_PATH, 'echo "${#arr[@]}"  # note\n', 'echo "${#arr[*]}"  # note\n'),
        ]
        for path, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertCodeOn(got, f"a change to code that holds a '#' in {path} on a {event} run")

    # Control: a line that starts with '#' inside a multi-line string or a heredoc is data, so its change keeps the suites on.
    def test_a_hash_line_inside_a_multi_line_string_keeps_the_code_suites_on(self):
        cases = [
            (PY_PATH, 'TEXT = """\n# one\n"""\n', 'TEXT = """\n# two\n"""\n'),
            (SH_PATH, "cat <<EOF\n# one\nEOF\n", "cat <<EOF\n# two\nEOF\n"),
        ]
        for path, green, head in cases:
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = edit_run(green, head, event, facts, path=path)
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one file: {facts}")
                    self.assertCodeOn(got, f"a change to a multi-line string in {path} on a {event} run")

    # Control: a .py file that does not parse cannot be shown comment-only, so its change keeps the suites on.
    def test_a_python_file_that_does_not_parse_keeps_the_code_suites_on(self):
        green, head = "def tidy(:\n    # old\n", "def tidy(:\n    # new\n"
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(green, head, event, facts)
                self.assertEqual(facts.get("delta"), [PY_PATH], f"scope: the delta from GREEN_HEAD is not the one .py file: {facts}")
                self.assertCodeOn(got, f"a .py file that does not parse, changed in a comment, on a {event} run")

    # Control: a comment-only file beside a code file is not a comment-only delta, so the code suites stay on.
    def test_a_comment_only_file_beside_a_code_file_keeps_the_code_suites_on(self):
        other = "lib/other.py"
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = run([PY_PATH, other], green=[PY_PATH], green_contents={PY_PATH: COMMENT_EDIT[0]},
                          contents={PY_PATH: COMMENT_EDIT[1], other: "VALUE = 2\n"}, event=event, facts=facts)
                self.assertEqual(facts.get("delta"), sorted([PY_PATH, other]), f"scope: the delta is not the two files: {facts}")
                self.assertCodeOn(got, f"a comment-only .py file beside a code file, on a {event} run")

    # Control: a code change in a test file runs the code suites.
    def test_a_test_file_code_change_keeps_the_code_suites_on(self):
        path = "hooks/test_tidy.py"
        green = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        self.assertEqual(1, 1)\n'
        head = green.replace("assertEqual(1, 1)", "assertEqual(1, 2)")
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(green, head, event, facts, path=path)
                self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the test file: {facts}")
                self.assertCodeOn(got, f"a code change in the test file {path} on a {event} run")

    # Named failure: a SCOPE_FILES run reads no earlier head (scope_files gives the paths, bin/ci-job's carry), so a comment-only file in it
    # keeps the code suites on even when GREEN_HEAD is set. The delta skip is for the range read only.
    def test_a_scope_files_run_with_a_green_head_keeps_the_code_suites_on(self):
        green, head = "# old note\n", "# new note\n"
        for event in self.EVENTS:
            with self.subTest(event=event):
                got = run([PY_PATH], green=[PY_PATH], green_contents={PY_PATH: green}, contents={PY_PATH: head}, event=event,
                          scope_files=[PY_PATH])
                self.assertCodeOn(got, f"a comment-only .py file in a SCOPE_FILES run with a green head on a {event} run")


@unittest.skipUnless(BASH, "bash not on PATH")
class RecordsFolderDelta(unittest.TestCase):
    """A delta of record files in a record folder (docs/decisions, docs/notes, docs/debts) keeps the code suites on, as a delta of
    any other .md file does. Only the records file alone skips (ruling own-830-c), and no ruling widens that skip to the folders. A
    decision file is read by code: the session-start suite reads the session-tiers decision."""
    CODE = ["hooks/guard.py"]  # the earlier head holds a code file, so the whole PR diff turns the jobs on
    FOLDERS = ("docs/decisions/x.md", "docs/notes/x.md", "docs/debts/x.md")
    EVENTS = ("push", "pull_request")

    # Named failure: a record-folder delta after a green head skips the code suites. The mixed case also holds docs/records.md, and
    # a second path of any kind keeps the suites on. The reference is the same paths with no earlier head.
    def test_a_records_folder_delta_after_green_head_keeps_the_suites_on(self):
        cases = [[folder] for folder in self.FOLDERS] + [["docs/records.md", self.FOLDERS[0]]]
        for paths in cases:
            for event in self.EVENTS:
                with self.subTest(paths=paths, event=event):
                    facts = {}
                    got = run(paths, green=self.CODE, event=event, facts=facts)
                    self.assertEqual(facts.get("delta"), sorted(paths), f"scope: the delta from GREEN_HEAD is not {sorted(paths)}: {facts}")
                    self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                    self.assertEqual(got.get("records_only_skip"), "false",
                                     f"records_only_skip is on for the {event} delta {paths}, so the code suites are skipped: {got}")
                    whole = run(self.CODE + paths, event=event)
                    self.assertEqual(differing(got, whole), [], f"a flag moved off the whole PR diff for the {event} delta {paths}: {got}")

    # Named failure: a record-folder file beside a comment-only .py edit skips the code suites, because the record arm and the comment
    # arm each read their own part of the delta. The delta is asserted before the flags.
    def test_a_records_folder_file_beside_a_comment_only_edit_keeps_the_suites_on(self):
        for folder in self.FOLDERS:
            for event in self.EVENTS:
                with self.subTest(folder=folder, event=event):
                    facts = {}
                    got = run([folder, PY_PATH], green=[*self.CODE, PY_PATH], green_contents={PY_PATH: "# old note\n"},
                              contents={PY_PATH: "# new note\n"}, event=event, facts=facts)
                    self.assertEqual(facts.get("delta"), sorted([folder, PY_PATH]), f"scope: the delta from GREEN_HEAD is not the two paths: {facts}")
                    self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                    self.assertEqual(got.get("records_only_skip"), "false",
                                     f"records_only_skip is on for the {event} delta {folder} beside a comment edit: {got}")
                    whole = run(self.CODE + [folder, PY_PATH], event=event, contents={PY_PATH: "# new note\n"})
                    self.assertEqual(differing(got, whole), [], f"a flag moved off the whole PR diff for {folder} beside a comment edit: {got}")

    # Control: a record-folder file beside a path that is not a record runs the whole PR diff, as before.
    def test_a_records_folder_delta_beside_another_path_runs_as_before(self):
        for other in ("README.md", "hooks/extra.py"):
            for folder in self.FOLDERS:
                with self.subTest(folder=folder, other=other):
                    paths = [folder, other]
                    whole = run(self.CODE + paths)
                    facts = {}
                    got = run(paths, green=self.CODE, facts=facts)
                    self.assertEqual(facts.get("delta"), sorted(paths), f"scope: the delta is not the two paths: {facts}")
                    self.assertEqual(got.get("records_only_skip"), "false", f"a record file beside {other} reads as records-only: {got}")
                    self.assertEqual(differing(got, whole), [], f"a record file beside {other} moved a flag off the whole PR diff: {got}")


def job_names(text):
    """The job keys of checks.yml, in file order: the lines under `jobs:` that open a job."""
    return re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", text.split("\njobs:\n", 1)[-1], re.M)


def running_jobs(text, outs, event):
    """The jobs of checks.yml that start on this run, sorted."""
    return sorted(job for job in job_names(text) if job_runs(job_if(text, job), outs, event))


def rollup_needs(text):
    """The jobs all-jobs-passed lists under needs:, in file order."""
    m = re.search(r"^    needs:\n((?:      - [\w-]+\n)+)", job_block(text, "all-jobs-passed") or "", re.M)
    return re.findall(r"^      - ([\w-]+)$", m.group(1), re.M) if m else []


def runs_suite(step):
    """True when a step runs a test suite: one of its command lines matches SUITE_CMD, so a suite named in a multi-line run still
    counts."""
    return any(SUITE_CMD.search(line) for line in step_commands(step))


SELECTOR = os.path.join("hooks", "mutate_guard.py")


def whole_tree_suites(constant="WHOLE_TREE_SUITES"):
    """The names in WHOLE_TREE_SUITES, or in `constant`, read by AST from the selector (hooks/mutate_guard.py), never imported: the
    selector's module code would run. [] when the selector has no such constant."""
    with open(os.path.join(REPO, SELECTOR), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == constant for t in node.targets):
            return list(ast.literal_eval(node.value))
    return []


# The census of whole-tree suites. A suite lists the repository's own files when it calls os.walk, rglob, a recursive glob or
# `git ls-files` on a root that reaches the repository (CENSUS_ANCHORS, or a name bound from __file__), or when it calls a function
# that does, with the repository root passed in (one hop through a parameter, or an import). AST only: a listing in a string or a
# comment is no call. Each hit is a suite the selector cannot see, so WHOLE_TREE_SUITES must name it.
CENSUS_ANCHORS = frozenset(("REPO", "ROOT", "SKILL", "HERE"))
CENSUS_RUNNERS = frozenset(("run", "check_output", "check_call", "call", "Popen"))
CENSUS_ANCHORED = "anchored"  # a reader that lists the repository whatever it is given


def census_mentions(expr, names):
    return any((isinstance(n, ast.Name) and n.id in names) or (isinstance(n, ast.Attribute) and n.attr in names) for n in ast.walk(expr))


def census_anchors(tree):
    """The names that reach the repository: each module-level name whose value mentions one of them or __file__, and each CENSUS_ANCHORS
    name the module does not assign at module level. A module that binds ROOT to a run folder (`ROOT = run_folder()`) has no repository
    ROOT, so its ROOT is no anchor."""
    values = {}  # module-level name -> the values assigned to it
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            values.setdefault(node.targets[0].id, []).append(node.value)
    anchors = set(CENSUS_ANCHORS) - set(values)
    grew = True
    while grew:
        grew = False
        for name, vals in values.items():
            if name not in anchors and any(census_mentions(v, anchors | {"__file__"}) for v in vals):
                anchors.add(name)
                grew = True
    return anchors


def census_call_locals(tree, anchors):
    """id(call) -> the names a def binds to a value that reaches the repository, for each call inside that def: a helper's
    `root = os.path.dirname(HERE)` reaches it as HERE does, and only inside that def. The innermost def's names win; a call in no def maps
    to nothing."""
    owner, assigns = {}, {}  # id(call) -> id of its innermost def; id(def) -> its single-name assignments
    stack = [(tree, None)]
    while stack:  # one pass over the tree, carrying the innermost def
        node, fn = stack.pop()
        if isinstance(node, ast.Call) and fn is not None:
            owner[id(node)] = id(fn)
        elif isinstance(node, ast.Assign) and fn is not None and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            assigns.setdefault(id(fn), []).append(node)
        inner = node if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
        stack.extend((child, inner) for child in ast.iter_child_nodes(node))
    names = {}
    for key, nodes in assigns.items():
        found, grew = set(), True
        while grew:
            grew = False
            for node in nodes:
                if node.targets[0].id not in found | anchors and census_mentions(node.value, anchors | found | {"__file__"}):
                    found.add(node.targets[0].id)
                    grew = True
        names[key] = frozenset(found)
    return {call: names.get(fn, frozenset()) for call, fn in owner.items()}


def import_time_nodes(stmts):
    """The nodes that run when a module with body `stmts` is imported: each statement outside a def, the class bodies, and what those hold.
    A def's body and a lambda's body run later, so neither is yielded."""
    for st in stmts:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if isinstance(st, ast.ClassDef):
            yield from import_time_nodes(st.body)
            continue
        stack = [st]
        while stack:
            node = stack.pop()
            yield node
            stack.extend(child for child in ast.iter_child_nodes(node)
                         if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))


def import_time_closure(root, roots, folders):
    """-> the repo files the roots import when they load, the roots included: the sibling of import_closure. Each module counts its
    import-time imports (import_time_nodes, with imported_names on each import and call). The selector counts every import at any depth,
    because its own lazy imports run in its functions. A module name counts only when it resolves under `folders`, as in import_closure."""
    found, todo = set(roots), list(roots)
    while todo:
        rel = todo.pop()
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        nodes = ast.walk(tree) if rel == SELECTOR else import_time_nodes(tree.body)
        for node in nodes:
            if not isinstance(node, (ast.Import, ast.ImportFrom, ast.Call)):
                continue
            for name in imported_names(node):
                hit = repo_module(root, name, folders)
                if hit and hit not in found:
                    found.add(hit)
                    todo.append(hit)
    return found


def census_import_targets(node, stems):
    """The tracked files a module-level import statement names, by stem (an import of a name the repository does not hold names none)."""
    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
        names = [node.module] + [node.module + "." + alias.name for alias in node.names]
    else:
        return set()
    return {rel for name in names for rel in stems.get(name.split(".")[-1], [])}


def census_import_listers(trees, anchors, stems):
    """The files that list the repository when imported: a module-level call that lists it (its root anchored), or a module-level import
    of one that does, to the end of the import chain. A test file in this set reads the tree whenever it runs."""
    lists, imports = set(), {}
    for rel, tree in trees.items():
        nodes = list(import_time_nodes(tree.body))
        imports[rel] = {target for node in nodes for target in census_import_targets(node, stems)}
        if any(isinstance(node, ast.Call) and census_anchored_listing(node, anchors[rel]) for node in nodes):
            lists.add(rel)
    grew = True
    while grew:
        grew = False
        for rel in trees:
            if rel not in lists and imports[rel] & lists:
                lists.add(rel)
                grew = True
    return lists


def census_anchored_listing(call, anchors):
    """True when `call` lists a tree whose root reaches the repository (census_listing, census_anchored)."""
    is_listing, root = census_listing(call)
    return is_listing and census_anchored(root, anchors)


def census_anchored(expr, anchors, local=frozenset()):
    """True when an expression reaches the repository: an anchor name, a name `local` (bound in the def the expression sits in), `os.curdir`,
    or the relative root '.'. An attribute reaches it by its attribute name, as a module's anchors do, never by a local name."""
    if expr is None:
        return False
    for n in ast.walk(expr):
        if isinstance(n, ast.Constant) and n.value == ".":
            return True
        if isinstance(n, ast.Name) and n.id in anchors | local | {"__file__"}:
            return True
        if isinstance(n, ast.Attribute) and (n.attr in anchors or (isinstance(n.value, ast.Name) and n.value.id == "os" and n.attr == "curdir")):
            return True
    return False


def census_default(fn, name):
    """The default expression of parameter `name` of `fn`, or None when it has none."""
    positional = fn.args.posonlyargs + fn.args.args
    for arg, default in zip(positional[len(positional) - len(fn.args.defaults):], fn.args.defaults):
        if arg.arg == name:
            return default
    for arg, default in zip(fn.args.kwonlyargs, fn.args.kw_defaults):
        if arg.arg == name:
            return default
    return None


def census_listing(call):
    """(True, root expression) for a call that lists a tree (the root None when it names none), else (False, None)."""
    func = call.func
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
    if name in ("walk", "listdir", "scandir") and isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "os" \
            and call.args:
        return True, call.args[0]
    if name == "rglob" and isinstance(func, ast.Attribute):
        return True, func.value
    if name in ("glob", "iglob") and call.args and any(
            isinstance(n, ast.Constant) and isinstance(n.value, str) and "**" in n.value for n in ast.walk(call)):
        return True, call.args[0]
    if name in CENSUS_RUNNERS and call.args and isinstance(call.args[0], (ast.List, ast.Tuple)):
        items = call.args[0].elts
        if any(isinstance(i, ast.Constant) and i.value == "ls-files" for i in items):
            for kw in call.keywords:
                if kw.arg == "cwd":
                    return True, kw.value
            for index, item in enumerate(items[:-1]):
                if isinstance(item, ast.Constant) and item.value == "-C":
                    return True, items[index + 1]
            return True, None
    return False, None


def census_hits(files):
    """`files` maps each tracked .py path to its text. -> the set of test_*.py paths that list the repository's own files."""
    trees = {}
    for rel, text in files.items():
        try:
            trees[rel] = ast.parse(text)
        except SyntaxError:
            continue
    anchors = {rel: census_anchors(tree) for rel, tree in trees.items()}
    local_of = {rel: census_call_locals(tree, anchors[rel]) for rel, tree in trees.items()}  # a listing's root may be bound in its def
    stems = {}
    for rel in trees:
        stems.setdefault(os.path.splitext(os.path.basename(rel))[0], []).append(rel)
    defs = {rel: {f.name: f for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))} for rel, tree in trees.items()}
    table = {}  # rel -> local name -> ("func", [(file, function)]) or ("module", [files])
    for rel, tree in trees.items():
        names = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and not node.level:
                for alias in node.names:
                    local = alias.asname or alias.name
                    if alias.name in stems and node.module.split(".")[-1] != alias.name:
                        names[local] = ("module", stems[alias.name])
                    for source in stems.get(node.module.split(".")[-1], []):
                        names.setdefault(local, ("func", []))[1].append((source, alias.name))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    stem = alias.name.split(".")[-1]
                    names[alias.asname or stem] = ("module", stems.get(stem, []))
        table[rel] = names

    def targets(call, rel):
        func = call.func
        if isinstance(func, ast.Name):
            if func.id in defs[rel]:
                return [(rel, func.id)]
            kind = table[rel].get(func.id)
            return kind[1] if kind and kind[0] == "func" else []
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            kind = table[rel].get(func.value.id)
            if kind and kind[0] == "module":
                return [(source, func.attr) for source in kind[1]]
        return []

    def entries(rel, calls, params):
        """The calls that list a tree or call a function that might: (call, True, anchored, root parameters) for a listing,
        (call, False, targets, params) for any other call."""
        out = []
        for call in calls:
            is_listing, root = census_listing(call)
            if is_listing:
                names = {n.id for n in ast.walk(root) if isinstance(n, ast.Name)} if root is not None else set()
                out.append((call, True, census_anchored(root, anchors[rel], local_of[rel].get(id(call), frozenset())),
                            [p for p in params if p in names]))
                continue
            keys = targets(call, rel)
            if keys:
                out.append((call, False, keys, params))
        return out

    def reads(entry, rel, readers):
        """CENSUS_ANCHORED when the call lists the repository, else the name of a parameter of its function its root comes from, else False."""
        call, is_listing, data, params = entry
        if is_listing:
            return CENSUS_ANCHORED if data else next(iter(params), False)
        for source, function in data:
            reader = readers.get((source, function))
            if reader is None:
                continue
            if reader == CENSUS_ANCHORED:
                return CENSUS_ANCHORED
            fn = defs[source][function]
            for name in sorted(reader):
                arg = next((kw.value for kw in call.keywords if kw.arg == name), None)
                if arg is None:
                    order = [a.arg for a in fn.args.posonlyargs + fn.args.args]
                    if name in order and order.index(name) < len(call.args):
                        arg = call.args[order.index(name)]
                if arg is None:  # omitted: the parameter's default names the root
                    default = census_default(fn, name)
                    if default is not None and census_anchored(default, anchors[source]):
                        return CENSUS_ANCHORED
                    continue
                if census_anchored(arg, anchors[rel]):
                    return CENSUS_ANCHORED
                if isinstance(arg, ast.Name) and arg.id in params:
                    return arg.id
        return False

    index = {}  # (file, function) -> its entries, indexed once
    for rel in trees:
        for function, fn in defs[rel].items():
            params = [a.arg for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs]
            index[(rel, function)] = entries(rel, [n for n in ast.walk(fn) if isinstance(n, ast.Call)], params)
    # Each reader only grows: CENSUS_ANCHORED, or the set of parameters its root comes from. A reader that flipped between two
    # parameters on each pass would never settle.
    readers = {}
    grew = True
    while grew:
        grew = False
        for key, ents in index.items():
            for entry in ents:
                found = reads(entry, key[0], readers)
                current = readers.get(key, set())
                if not found or current == CENSUS_ANCHORED:
                    continue
                if found == CENSUS_ANCHORED:
                    readers[key] = CENSUS_ANCHORED
                    grew = True
                elif found not in current:
                    readers[key] = current | {found}
                    grew = True
    listers = census_import_listers(trees, anchors, stems)  # a module whose import lists the repository, or imports one that does
    hits = set()
    for rel, tree in trees.items():
        if not os.path.basename(rel).startswith("test_"):
            continue
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        if rel in listers or any(reads(entry, rel, readers) == CENSUS_ANCHORED for entry in entries(rel, calls, [])):
            hits.add(rel)
    return hits


def census_files(root=REPO):
    """-> {repo-relative path: text} for each .py file under root. A filesystem walk, not git ls-files: a red run's copy has no .git."""
    files = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in test_nowindow.SKIP_DIRS]
        for name in names:
            if name.endswith(".py"):
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8", errors="replace") as handle:
                    files[os.path.relpath(path, root).replace(os.sep, "/")] = handle.read()
    return files


# The entries of WHOLE_TREE_SUITES that census_hits does not find. The census stays static: it sees no call into another module's top
# level, and no listing reached through a load_family alias (`_m.os.walk`). Each name here still lists the repository, or is kept on
# the conservative side, so the queue runs it. Ratchet: a named suite that the census starts to find must leave this set.
# copy-of: hooks/mutate_guard.py: the seven list entries the static census cannot see, a subset of WHOLE_TREE_SUITES; no pointer can name them
CENSUS_BLIND_SUITES = frozenset((
    "lint/test_report_guard_review.py",  # install_layout lists lint/ and hooks/ via a for-loop root (test:308); no census rule binds it
    "merge/test_review_tally.py",  # imports test_merge, whose top level calls audit.cite_homes() (test_merge.py:48): lists output-styles/
    "merge/test_lost_work.py",  # the same import-time listing, through test_merge.py:48
    "merge/test_lane_lint.py",  # lane_lint, tool_key and tool_files walk the tool tree (merge_lane_lint.py, `_m.os.walk`) via load_family
    "merge/test_merge_lane_mutate.py",  # the same walk: its cases left merge/test_lane_lint.py
    "merge/test_merge_lane_pass.py",  # the same walk: its cases left merge/test_lane_lint.py
    "merge/test_merge_lane_ready_checks.py",  # the same walk: its cases left merge/test_lane_lint.py
    "merge/test_merge_lane_resume.py",  # the same walk: its cases left merge/test_lane_lint.py
    "merge/test_merge_lane_touched.py",  # the same walk: its cases left merge/test_lane_lint.py
    "merge/test_merge_lane_tree.py",  # the same walk: its cases left merge/test_lane_lint.py
    "merge/test_ledger_out.py",  # kept: no in-process listing in a full run; child processes are not traced
    "merge/test_merge_beat.py",  # kept: no in-process listing in a full run; its child job is not traced
    "merge/test_combine_train.py",  # kept: no in-process listing in a full run (109 tests); its child merge runs are not traced
))


class WholeTreeCensus(unittest.TestCase):
    """WHOLE_TREE_SUITES lists the suites that census_hits finds in the tracked tree, plus exactly CENSUS_BLIND_SUITES: a suite that lists
    the repository's own files goes red on a file no Python import reaches (hooks/test_nowindow.py on a bare `gh` start in
    merge/merge.py), so the queue always runs it. A listing inside a string is no read (merge/test_merge.py holds one, in a fixture)."""

    def test_whole_tree_suites_are_the_suites_the_census_finds(self):
        found = census_hits(census_files())
        listed = set(whole_tree_suites())
        self.assertEqual(sorted(found - listed), [],
                         "WHOLE_TREE_SUITES must name each suite that lists the repository's own files; "
                         "the census finds these and the list lacks them")
        self.assertEqual(sorted(listed - found), sorted(CENSUS_BLIND_SUITES),
                         "WHOLE_TREE_SUITES minus the census's finds must be CENSUS_BLIND_SUITES exactly "
                         "(a named suite the census finds leaves the set)")
        self.assertEqual(census_hits({"hooks/test_x.py": "S = '''os.walk(REPO)'''\n# os.walk(REPO)\n"}), set(),
                         "a listing inside a string or a comment is no read")

    # Named failure: hooks/test_checks_never_raise_reach.py lists hooks/ through the module it imports, whose top level lists HERE when
    # it is imported. The census saw no read through that import.
    def test_a_read_through_an_import_is_a_hit(self):
        listing = {"hooks/mod_listing.py": "import os\nHERE = os.path.dirname(__file__)\nNAMES = os.listdir(HERE)\n"}
        self.assertEqual(census_hits({**listing, "hooks/test_a.py": "import mod_listing\n"}), {"hooks/test_a.py"},
                         "a test that imports a module whose top level lists the repository reads it")

    # Controls: a listing in a def that nothing calls at import is no read at import, and a root that lists nothing is no read.
    def test_a_listing_no_import_reaches_is_no_hit(self):
        self.assertEqual(census_hits({"hooks/mod_def.py": "import os\nHERE = os.path.dirname(__file__)\n\n\ndef names():\n    return os.listdir(HERE)\n",
                                      "hooks/test_b.py": "import mod_def\n"}), set(),
                         "a listing in a def that no import-time code calls is no read at import")
        unlisted = "import os\n\n\ndef test_root():\n    root = os.path.dirname(__file__)\n    return root\n"
        self.assertEqual(census_hits({"hooks/test_d.py": unlisted}), set(), "a root that no listing reads is no read")

    # Named failure: four suites list the repository through a root bound inside a def, and the census saw none of them. A root bound in
    # a def reaches the repository as its value does.
    def test_a_root_bound_in_a_def_from_the_file_lists_the_repository(self):
        walk = "import os\n\n\ndef test_walks():\n    root = os.path.dirname(__file__)\n    return list(os.walk(root))\n"
        self.assertEqual(census_hits({"hooks/test_c.py": walk}), {"hooks/test_c.py"},
                         "a listing of a root bound in the def from __file__ reads the repository")
        helper = ("import os\nHERE = os.path.dirname(__file__)\n\n\ndef tree(folder):\n    repo = os.path.dirname(HERE)\n"
                  "    return os.listdir(os.path.join(repo, folder))\n\n\ndef test_names():\n    return tree('hooks')\n")
        self.assertEqual(census_hits({"lint/test_e.py": helper}), {"lint/test_e.py"},
                         "a listing of a root bound in the def from a module anchor (HERE) reads the repository")

    # Control: a root named ROOT that a run folder binds is no repository root, so a listing under it reads no repository file.
    def test_a_root_named_root_from_a_run_folder_is_no_hit(self):
        run = "import os\nROOT = make_run_folder()\n\n\ndef test_lists():\n    base = os.path.join(ROOT, 'x')\n    return os.listdir(base)\n"
        self.assertEqual(census_hits({"hooks/test_f.py": run}), set(),
                         "a listing under a root named ROOT that a run folder binds reads no repository file")

    def test_the_record_free_suites_are_whole_tree_suites_that_no_record_is_known_to_reach(self):
        # Named failure: RECORD_FREE_SUITES names a suite that a record can turn red, so a records-only queue run leaves it out.
        free = set(whole_tree_suites("RECORD_FREE_SUITES"))
        self.assertTrue(free, f"{SELECTOR} must name the suites no record can turn red (RECORD_FREE_SUITES), and it names none")
        self.assertEqual(sorted(free - set(whole_tree_suites())), [], "RECORD_FREE_SUITES must be a subset of WHOLE_TREE_SUITES")
        on_records = {"lint/test_guard_inputs.py", "lint/test_checks_step_scope.py", "lint/test_report_guard_cannot.py",
                      "lint/test_hook_catalog.py", "lint/test_compliance_probes.py"}
        self.assertEqual(sorted(free & on_records), [], "these suites depend on a record, so they cannot be record-free")


def successor_tree(name, selector_text=None, deriver_text=None):
    """A scratch tree with the scope script as the successor of this one, and a selector stub: the script finds its selector by its own
    location (`$(dirname ...)/../../hooks/mutate_guard.py`), so the stub sits at that path in the tree. Returns the script's path there.
    `selector_text` is the stub's source; None runs the real selector. lint/layout.json is copied too, as the script reads it. The
    selector runs under the hang stop, so hooks/_nowindow.py and bin/verdict are copied too (_nowindow loads bin/verdict beside its folder),
    each with the modules it imports.
    The deriver is lint/workflow_steps.py and reads the tree's checks.yml, so both are copied; `deriver_text` is a stub in place of the
    deriver, to make it fail or hang."""
    tree = os.path.join(RUN_DIR, name)
    tracked_tree.copy_tracked(tree, ".github/scripts")
    # The tools and each module they import are copied by the import walk (copy_closure), so a module a tool gains is copied with no edit here.
    # layout.json and checks.yml are read, never imported: the two files this fixture names.
    tracked_tree.copy_closure(tree, ["bin/verdict", "hooks/_nowindow.py", "lint/workflow_steps.py"],
                              data=["lint/layout.json", ".github/workflows/checks.yml"])
    if selector_text is not None:
        with open(os.path.join(tree, SELECTOR), "w", encoding="utf-8") as f:
            f.write(selector_text)
    if deriver_text is not None:
        with open(os.path.join(tree, "lint", "workflow_steps.py"), "w", encoding="utf-8") as f:
            f.write(deriver_text)
    return os.path.join(tree, ".github", "scripts", "ci-scope.sh")


def readme_pick_run(stubs, scope_files=None):
    """A queue run with a proven base whose diff is README.md alone, beside the test stubs `stubs` ({path: source}; a stub that names
    README.md is picked for it). The real checks.yml is in the base, so the step that runs each suite is there for the script to read.
    `scope_files` is SCOPE_FILES."""
    with open(os.path.join(REPO, ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
        workflow = f.read()
    return run(["README.md"], event="merge_group", base="auto", existing=["README.md", *stubs, ".github/workflows/checks.yml"],
               base_texts={**stubs, ".github/workflows/checks.yml": workflow}, scope_files=scope_files)


# The five records ci-scope.sh's `unmapped` arm names: a suite reads each under a name it builds at run time.
UNMAPPED_RECORDS = ("docs/decisions/agent-model-cap.md", "docs/decisions/session-tiers.md", "docs/decisions/standing-merge-grant.md",
                    "docs/decisions/auto-mode-owner-acts.md", "docs/debts/windows-merge-dead-pid-trees.md")
# The stub selector's two lists, so a case shows what the script does with any two lists.
STUB_KEPT, STUB_FREE_A, STUB_FREE_B = "hooks/test_kept.py", "lint/test_free_a.py", "lint/test_free_b.py"
STUB_WHOLE = (STUB_KEPT, STUB_FREE_A, STUB_FREE_B)


def lists_stub(free=repr((STUB_FREE_A, STUB_FREE_B)), picks=""):
    """A selector stub's source: WHOLE_TREE_SUITES is STUB_WHOLE, RECORD_FREE_SUITES is the source text `free` (None: not assigned),
    and it prints `picks`."""
    second = "" if free is None else f"RECORD_FREE_SUITES = {free}\n"
    return f"WHOLE_TREE_SUITES = {STUB_WHOLE!r}\n{second}print({picks!r})\n"


def record_folders():
    """The four record folders, from their one home (lint/layout.json)."""
    with open(os.path.join(REPO, "lint", "layout.json"), encoding="utf-8") as f:
        kinds = json.load(f)["kinds"]
    return [kinds[k]["path"] for k in ("decisions", "debts", "notes", "plans")]


def one_record_per_folder():
    """A record in each of the four folders, the last one nested. The stem is built here, so no suite holds a whole basename the
    real selector could pick it by."""
    stem = "-".join(("zz", "probe", "entry")) + ".md"
    paths = [f"{folder}/{stem}" for folder in record_folders()]
    paths[-1] = paths[-1].replace(stem, f"deeper/{stem}")
    return paths


def records_diffs():
    """(label, run() arguments) for the same four records modified, added and deleted."""
    paths = one_record_per_folder()
    return (("modified", {"paths": paths, "existing": paths}), ("added", {"paths": paths}),
            ("deleted", {"paths": [], "moves": {p: None for p in paths}}))


@unittest.skipUnless(BASH, "bash not on PATH")
class SuitesOutput(FlagAsserts, unittest.TestCase):
    """The `suites` output: the space-padded list of the test suites this run runs, or `all` (every suite step runs). Each case names one
    cause. A merge queue run with a proven base picks the suites its diff reaches, plus the whole-tree set. A run with no proven base, a
    pull request, a schedule or a dispatch gets `all` (the fail-safe cases in class Scope)."""

    def suites_of(self, got):
        """The suites output as the script wrote it: a missing key reads as empty, so an absent output fails the assert that uses it."""
        return got.get("suites", "")

    def test_a_notes_only_queue_or_draft_run_with_a_proven_base_gives_the_whole_tree_set(self):
        # Named failure: a queue run on a notes change picks nothing, and the selector's whole-tree suites are left out, so a suite that
        # reads every path never runs on the queue. The set is WHOLE_TREE_SUITES, read by AST from the selector. A draft pull request
        # (DRAFT=true) picks from its own diff the same way (decision push-skip-on-proven-tree): the draft's notes change gives the set too.
        whole = whole_tree_suites()
        self.assertTrue(whole, f"{SELECTOR} must name the suites every path reads (WHOLE_TREE_SUITES), and it names none")
        for event, mode in (("merge_group", {}), ("pull_request", {"draft": True})):
            for label, kw in (("a modified note", {"existing": ["decisions/some-record.md"]}), ("an added note", {})):
                with self.subTest(event=event, note=label):
                    got = run(["decisions/some-record.md"], event=event, base="auto", **mode, **kw)
                    self.assertEqual(got.get("code"), "false", f"{label} on {event}: the flags must read a notes change first, got {got.get('code')!r}")
                    suites = self.suites_of(got)
                    self.assertNotEqual(suites, "all", f"{label} on {event} with a proven base gives the whole-tree set, not all")
                    self.assertEqual(sorted(suites.split()), sorted(whole), f"{label} on {event}: suites must be the whole-tree set: {suites!r}")
                    for name in whole:
                        self.assertIn(f" {name} ", suites, f"{label} on {event}: each suite is written padded, with a space each side: {suites!r}")

    # Named failure: a queue run or a draft pull request runs every suite for a .py change beside a docs note, so the suite that imports
    # the changed module is run with the rest. The docs note is exempt from the "any non-.py path means all" rule (ci-scope.sh's case
    # table), so both runs pick. Control: the ready run (the same diff, not a draft) keeps `all`, which shows the draft pick narrows it.
    # The record arm (a record file beside the same change gives `all`) is pinned by the records loop of the case above.
    def test_a_docs_note_beside_a_code_change_picks_its_suites_on_a_queue_or_draft_run(self):
        changed = ["hooks/limits.py", "docs/decisions/some-record.md"]
        existing = ["hooks/limits.py", "hooks/test_limits.py", "docs/decisions/some-record.md"]
        texts = {"hooks/test_limits.py": "import limits\n"}
        for event, mode in (("merge_group", {}), ("pull_request", {"draft": True})):
            with self.subTest(event=event):
                got = run(changed, event=event, base="auto", existing=existing, base_texts=texts, **mode)
                self.assertEqual(got.get("code"), "true", f"precondition: the .py change sets code, so a docs note beside it is judged as a code run: {got.get('code')!r}")
                suites = self.suites_of(got)
                self.assertNotEqual(suites, "all", f"a {event} run picks its suites for a .py change beside a docs note, not all: {suites!r}")
                self.assertIn(" hooks/test_limits.py ", suites, f"the {event} pick names the suite that imports the changed module: {suites!r}")
                # A record beside a .py file is no records-only diff, so no record-free suite is left out.
                self.assertEqual(sorted(set(whole_tree_suites()) - set(suites.split())), [],
                                 f"a {event} run on a .py change beside a record keeps every whole-tree suite")
        self.assertSuitesAll(run(changed, draft=False, existing=existing, base_texts=texts))  # control: the same diff on a ready pull request

    def test_a_folder_read_picks_only_its_readers(self):
        # Named failure: a records-only queue run adds every whole-tree suite, the ones that no record can turn red included.
        script = successor_tree("free_lists", lists_stub())
        for event, mode in (("push", {"proven": True}), ("merge_group", {})):
            for state, kw in records_diffs():
                with self.subTest(event=event, records=state):
                    got = run(event=event, base="auto", script=script, **mode, **kw)
                    self.assertEqual(self.suites_of(got).split(), [STUB_KEPT],
                                     f"{state} records on {event}: the list is the whole set minus the record-free one")
        # The real selector and its own two lists give the same difference.
        free = set(whole_tree_suites("RECORD_FREE_SUITES"))
        self.assertTrue(free, f"{SELECTOR} names no record-free suite (RECORD_FREE_SUITES)")
        got = run(event="merge_group", base="auto", **records_diffs()[0][1])
        self.assertEqual(sorted(self.suites_of(got).split()), sorted(set(whole_tree_suites()) - free),
                         "the real selector's list on a records-only diff is the whole set minus the record-free one")

    def test_a_draft_run_on_a_records_only_diff_keeps_the_whole_set(self):
        # Named failure: the records-only rule reaches a draft pull request, which only the owner can change.
        script = successor_tree("free_draft", lists_stub())
        for state, kw in records_diffs():
            with self.subTest(records=state):
                got = run(event="pull_request", draft=True, base="auto", script=script, **kw)
                self.assertEqual(sorted(self.suites_of(got).split()), sorted(STUB_WHOLE), f"{state} records on a draft keep the whole set")

    def test_a_diff_that_is_not_records_only_keeps_the_whole_set(self):
        # Named failure: a diff that a record-free suite can depend on is read as records-only, so that suite is left out.
        script = successor_tree("free_other", lists_stub())
        first, last = "docs/decisions/a-first.md", "docs/notes/z-last.md"
        diffs = [(record, [record]) for record in UNMAPPED_RECORDS]
        diffs.append(("docs/map/x.md", [first, "docs/map/x.md", last]))
        for label, paths in diffs:
            with self.subTest(changed=label):
                got = run(paths, event="merge_group", base="auto", existing=paths, script=script)
                self.assertEqual(sorted(self.suites_of(got).split()), sorted(STUB_WHOLE), f"a diff with {label} keeps the whole set")

    def test_a_record_free_suite_that_the_selector_picks_stays_in_the_list(self):
        # Named failure: the list is (picks | whole) - free, so a suite the selector picked for the diff is dropped.
        script = successor_tree("free_picked", lists_stub(picks=STUB_FREE_A))
        got = run(event="merge_group", base="auto", script=script, **records_diffs()[0][1])
        self.assertEqual(sorted(self.suites_of(got).split()), sorted((STUB_KEPT, STUB_FREE_A)),
                         "the picked record-free suite stays, and the one that is not picked is left out")

    def test_a_selector_with_no_plain_record_free_tuple_keeps_the_whole_set(self):
        # Named failure: a selector without the list, or with a value that is no plain tuple of strings, drops suites or gives `all`.
        shapes = (("absent", None), ("string", repr(STUB_FREE_A)), ("list", repr([STUB_FREE_A])),
                  ("number", repr((STUB_FREE_A, 3))), ("computed", f"tuple([{STUB_FREE_A!r}])"))
        for label, free in shapes:
            with self.subTest(free=label):
                script = successor_tree(f"free_shape_{label}", lists_stub(free=free))
                got = run(event="merge_group", base="auto", script=script, **records_diffs()[0][1])
                self.assertEqual(sorted(self.suites_of(got).split()), sorted(STUB_WHOLE),
                                 f"RECORD_FREE_SUITES {label}: the list is what it was without one")

    def test_the_queue_pick_on_this_repository_follows_bin_wait_until_to_its_suite(self):
        # Named failure: a queue run on hooks/wait_common.py leaves out lint/test_wait_until.py, which runs bin/wait-until, and that
        # tool imports the module. The file list is the walk, not git ls-files: a red run's copy has no .git.
        module, tool, suite = "hooks/wait_common.py", "bin/wait-until", "lint/test_wait_until.py"
        files = repo_files()
        with open(os.path.join(REPO, tool), encoding="utf-8") as f:
            self.assertIn("wait_common", mutate_guard._load_profile(f.read())[0], f"the scope: {tool} imports {module}")
        with open(os.path.join(REPO, suite), encoding="utf-8") as f:
            self.assertIn("wait-until", mutate_guard._load_profile(f.read())[2], f"the scope: {suite} names {tool}")
        with mock.patch.object(mutate_guard, "_tracked_files", return_value=(files, None)):
            picked = mutate_guard.queue_pick([("M", module)], REPO)
        self.assertIn(suite, picked, f"the queue pick for {module} lacks {suite}")

    def test_the_suite_of_a_tool_is_picked_on_push_and_merge_group_and_not_on_a_pull_request(self):
        # Named failure: the queue leaves out the suite that runs a tool which imports the changed module, or a draft or ready run
        # of the same diff picks more than it did.
        module, tool, suite = "hooks/zz_leaf.py", "bin/zz-tool", "lint/test_zz_tool.py"
        texts = {module: "V = 1\n", tool: "#!/usr/bin/env python3\nimport zz_leaf\n",
                 suite: 'import os\n\nTOOL = os.path.join("..", "bin", "zz-tool")\nopen(TOOL)\n'}
        got = {name: run([module], existing=list(texts), base_texts=texts, base="auto", **mode) for name, mode in (
            ("push", {"event": "push", "proven": True}), ("merge_group", {"event": "merge_group"}),
            ("draft", {"draft": True}), ("ready", {}))}
        for name in ("push", "merge_group"):
            with self.subTest(event=name):
                self.assertNotEqual(self.suites_of(got[name]), "all", f"the scope: a {name} run of this diff picks its suites")
                self.assertIn(f" {suite} ", self.suites_of(got[name]), f"a {name} run leaves out the suite that runs {tool}")
        self.assertEqual(sorted(self.suites_of(got["draft"]).split()),
                         sorted(set(self.suites_of(got["merge_group"]).split()) - {suite}), "a draft run keeps its pick")
        self.assertSuitesAll(got["ready"])

    def test_a_python_path_that_no_suite_covers_runs_every_suite_on_the_queue(self):
        # Named failure: a queue run narrows although no suite covers one of its changed .py paths, so nothing tests that path there.
        # The guard's own section files have no suite by name and are left out of the rule. The changed paths are edits, and the
        # covered one beside them shows that one uncovered path is enough.
        covered, suite = "hooks/limits.py", "hooks/test_limits.py"
        orphan, section = "lint/zz_orphan.py", "tests/guard/s99999-zz-probe.py"
        texts = {suite: "import limits\n"}

        def picked(other, event="merge_group", **mode):
            paths = [covered, other]
            return self.suites_of(run(paths, event=event, base="auto", existing=paths + [suite], base_texts=texts, **mode))

        # A suite that only globs a folder is picked for its files and covers none of them: it need not test each one.
        lists, module, tool = "lint/test_zz_lists.py", "hooks/zz_new_module.py", "bin/zz-tool"
        texts[lists] = ('import glob\nimport os\n\nHERE = os.path.dirname(os.path.abspath(__file__))\n\n\ndef listing():\n'
                        '    return [open(p) for folder in ("hooks", "bin") for p in glob.glob(os.path.join(HERE, "..", folder, "*"))]\n')
        texts[tool] = "#!/usr/bin/env python3\nimport zz_behind_tool\n"

        def listed(other, **mode):
            return self.suites_of(run([other], event=mode.pop("event", "merge_group"), base="auto", base_texts=texts,
                                      existing=[other, covered, suite, lists, tool], **mode))

        self.assertIn(f" {lists} ", listed(covered), "the scope: the glob suite is picked for a module that another suite covers")
        draft = listed(module, event="pull_request", draft=True)
        self.assertNotEqual(draft, "all", "a draft run keeps its pick beside a glob suite")
        self.assertIn(f" {lists} ", draft, "a draft run still picks the glob suite")
        self.assertNotEqual(listed(lists), "all", "a changed suite covers itself")
        for changed in (module, "hooks/zz_behind_tool.py"):
            with self.subTest(glob_only=changed):
                self.assertEqual(listed(changed), "all", f"only a glob reaches {changed}, so the queue run must run every suite")
        self.assertNotEqual(picked(section), "all", "a guard section file is left out of the rule")
        self.assertNotEqual(picked(orphan, event="pull_request", draft=True), "all", "a draft run keeps its pick")
        self.assertEqual(picked(orphan), "all", f"{orphan} has no suite, so the queue run must run every suite")

    def test_a_change_to_a_mapped_test_helper_picks_the_suite_that_reads_it(self):
        # Named failure: a queue run on hooks/limits.py picks no suite, so hooks/test_limits.py, which imports it, never runs there.
        # The padding pin: the first and the last suite are each written with a space either side.
        got = run(["hooks/limits.py"], event="merge_group", base="auto", existing=["hooks/limits.py", "hooks/test_limits.py"],
                  base_texts={"hooks/test_limits.py": "import limits\n"})
        suites = self.suites_of(got)
        self.assertNotEqual(suites, "all", f"a mapped change on a proven base picks its suites, not all: {suites!r}")
        self.assertIn(" hooks/test_limits.py ", suites, f"the suite that imports the changed module is picked: {suites!r}")
        self.assertTrue(suites.startswith(" ") and suites.endswith(" "), f"the list is padded at both ends: {suites!r}")

    def test_the_same_change_with_no_test_reading_it_picks_no_suite_by_name(self):
        # Green control beside the case above: the change is the same, but no test imports it, so no suite of that name is picked.
        got = run(["hooks/limits.py"], event="merge_group", base="auto", existing=["hooks/limits.py", "hooks/test_limits_beside.py"])
        self.assertIn(" hooks/test_limits_beside.py ", self.suites_of(got), "precondition: a suite beside the path covers it")
        self.assertNotIn(" hooks/test_limits.py ", self.suites_of(got), "a suite is named only when a test reads the changed path")

    def test_an_unreadable_selector_exit_gives_all(self):
        # Named failure: the selector exits 2 (its git diff or tracked-file read failed), and the script writes no picks: the run must
        # then run every suite and turn every flag on, on a queue run and on a draft pull request alike, so no step is skipped for the
        # lost picks. The control stub exits 0 with no picks, so the run is not `all` for that reason alone.
        script = successor_tree("exit2", "import sys\nsys.exit(2)\n")
        quiet = successor_tree("exit0", "import sys\nsys.exit(0)\n")
        for event, mode in (("merge_group", {}), ("pull_request", {"draft": True})):
            with self.subTest(event=event):
                got = run(["decisions/some-record.md"], event=event, base="auto", script=script, **mode)
                self.assertSuitesAll(got)
                self.assertFlags(got, want_true=TEST_FLAGS)
                got = run(["decisions/some-record.md"], event=event, base="auto", script=quiet, **mode)
                self.assertNotEqual(self.suites_of(got), "all", "control: a selector that exits 0 with no picks gives no `all` by itself")

    def test_a_silent_selector_stopped_as_a_hang_gives_all(self):
        # Named failure: a selector that hangs (no output, no CPU) is stopped by the hang stop at VERDICT_HANG_SECONDS, never by a time
        # cap (decision hang-stop), and a stopped selector gives every suite. The stub is silent for 20 s, then prints a pick: the hang
        # stop ends it at 2 s and the run is `all`. A script that lets the selector run on reads the pick instead. `timeout=120` is this
        # test's hang guard, well above the run. The control is a selector that prints its pick at once: that pick is used.
        quiet = successor_tree("quiet", "print('hooks/test_late.py')\n")
        got = run(["decisions/some-record.md"], event="merge_group", base="auto", script=quiet, hang_seconds=2, timeout=120)
        self.assertIn(" hooks/test_late.py ", self.suites_of(got), "control: a selector that prints its pick at once gives that pick")
        silent = successor_tree("silent", "import time\ntime.sleep(20)\nprint('hooks/test_late.py')\n")
        got = run(["decisions/some-record.md"], event="merge_group", base="auto", script=silent, hang_seconds=2, timeout=120)
        self.assertEqual(self.suites_of(got), "all", "a silent selector must be stopped by the hang stop at 2 s and give all; this one ran "
                         "its 20 s to the end and its pick was used, so no hang stop ended it")
        self.assertFlags(got, want_true=TEST_FLAGS)  # a stopped selector loses its picks, so every flag is on as well

    def test_a_selector_past_the_old_one_second_limit_keeps_its_pick(self):
        # Named failure: a time cap on the selector gives every suite once the selector runs past it. CI_SCOPE_SELECTOR_LIMIT is the cap
        # the script read before. It is set to 1 here and must do nothing: the stub is silent for 3 s, far under the default hang seconds,
        # so no hang stop ends it, and its pick is used. The control is the same run with a selector that prints its pick at once.
        quick = successor_tree("quick", "print('hooks/test_late.py')\n")
        got = run(["decisions/some-record.md"], event="merge_group", base="auto", script=quick, selector_limit=1, timeout=120)
        self.assertIn(" hooks/test_late.py ", self.suites_of(got), "control: a selector that answers at once gives its pick")
        slow = successor_tree("slow", "import time\ntime.sleep(3)\nprint('hooks/test_late.py')\n")
        got = run(["decisions/some-record.md"], event="merge_group", base="auto", script=slow, selector_limit=1, timeout=120)
        self.assertIn(" hooks/test_late.py ", self.suites_of(got), "a selector past the old 1 s limit must keep its pick, not give all "
                      "(no time cap)")

    def test_a_change_to_the_selector_or_any_file_it_imports_gives_all(self):
        # Named failure: an edit to the selector, or to a module it loads, changes what the selector picks, so the run can no longer
        # trust the picks, and every suite runs. The closure is import_time_closure: each module's import-time imports, and every import
        # at any depth in the selector itself. Not walked: a lazy import in any other module of the closure. hooks/_nowindow.py loads
        # limits, guard_load_brake and guard_stream inside functions, and those run only when the disk watch is on, which CI never does.
        # The CI selector run loads 5 repo modules, none of them those (measured with CI=true). ci-scope.sh's arm also lists
        # hooks/cut_list.py and hooks/git_bash.py, which only a lazy import reaches: this walk does not check them, so they stay as extras.
        closure = import_time_closure(REPO, [SELECTOR], ["hooks", "lint", "testing"])
        self.assertIn(SELECTOR, closure)
        self.assertGreater(len(closure), 1, "the selector imports at least one module of its own")
        for p in sorted(closure):
            with self.subTest(changed=p):
                # A suite beside the path covers it, so no uncovered path gives the `all`: only the closure arm does.
                beside = f"{os.path.dirname(p)}/test_{os.path.basename(p)}"
                got = run([p], event="merge_group", base="auto", existing=[p, beside])
                self.assertSuitesAll(got)
        # Green control: hooks/limits.py is outside the closure, so its change does not force `all`.
        got = run(["hooks/limits.py"], event="merge_group", base="auto", existing=["hooks/limits.py", "hooks/test_limits.py"],
                  base_texts={"hooks/test_limits.py": "import limits\n"})
        self.assertNotEqual(self.suites_of(got), "all", "control: a hooks module outside the selector's imports is not `all`")

    def test_a_data_or_doc_change_beside_a_code_change_gives_all(self):
        # Named failure: a code run whose diff also changes a data file or doc that product code may read and no suite names (a JSON
        # data file, or a .md under agents/ or skills/) narrows to the picks of the .py change, so a product read of that file goes
        # untested. Each data path is a modification of a file the base holds, paired with a .py change the selector maps. Green control:
        # the .py change alone narrows the run. A draft pull request is a code run too: its pick is the queue's, and it gives `all` for
        # the same paths. The README and the five records of ci-scope.sh's unmapped arm are paths no suite reads by name.
        paths = ("lint/layout.json", "hooks/limits.json", "agents/builder.md", "skills/project-ops/templates/brief.md", "README.md",
                 *UNMAPPED_RECORDS)
        suite = "hooks/test_limits.py"
        texts = {suite: "import limits\n"}
        for event, mode in (("merge_group", {}), ("pull_request", {"draft": True})):
            for data in paths:
                with self.subTest(event=event, data=data):
                    got = run(["hooks/limits.py", data], event=event, base="auto", existing=["hooks/limits.py", data, suite],
                              base_texts=texts, **mode)
                    self.assertEqual(self.suites_of(got), "all", f"a changed path that product code may read and no suite names makes a code run run every suite on {event}: {self.suites_of(got)!r}")
            got = run(["hooks/limits.py"], event=event, base="auto", existing=["hooks/limits.py", suite], base_texts=texts, **mode)
            self.assertNotEqual(self.suites_of(got), "all", f"control on {event}: a .py change alone narrows the run, so the `all` above is the data path's doing")

    def test_a_picked_suite_whose_step_is_gated_on_code_turns_code_on(self):
        # Named failure: a queue run on a README.md change picks lint/test_all_jobs_passed.py, because the suite reads README.md. Its step
        # in checks-3 runs when the suite is picked and `code` is on, and the README row leaves `code` off, so the picked suite is skipped.
        # Control: the same run with a suite that reads no path picks no suite by name, and `code` stays off.
        got = readme_pick_run({"lint/test_all_jobs_passed.py": 'open("README.md")\n'})
        self.assertIn(" lint/test_all_jobs_passed.py ", self.suites_of(got), f"precondition: the suite that reads README.md is picked: {got}")
        self.assertEqual(got.get("code"), "true", f"a picked suite whose step is gated on code turns code on for its run: {got}")
        self.assertFlags(got, want_false=["shell_macos", "pointer_windows"])  # no suite step is gated on either flag, so a pick never sets them
        got = readme_pick_run({"lint/test_all_jobs_passed.py": "import os\n"})
        self.assertEqual(got.get("code"), "false", f"control: no suite is picked by name, so the README row's code stays off: {got}")

    def test_a_picked_suite_whose_step_is_gated_on_shoot_alone_turns_shoot_on(self):
        # Named failure: a queue run on a README.md change picks skills/waiting-page/test_export_page.py, whose checks-shoot step is gated on
        # `shoot` alone, with no suite term in its `if:`. The README row leaves `shoot` off, so the picked suite is skipped. A deriver that
        # reads only the suite terms of the `if:` lines turns on the flag of the step above and misses this one. A deriver that turns on
        # `code` for every pick passes the case above and fails this one. Control: no suite is picked by name, and `shoot` stays off.
        got = readme_pick_run({"skills/waiting-page/test_export_page.py": 'open("README.md")\n'})
        self.assertIn(" skills/waiting-page/test_export_page.py ", self.suites_of(got), f"precondition: the suite that reads README.md is picked: {got}")
        self.assertEqual(got.get("shoot"), "true", f"a picked suite whose step is gated on shoot turns shoot on for its run: {got}")
        self.assertFlags(got, want_false=["shell_macos", "pointer_windows"])  # no suite step is gated on either flag, so a pick never sets them
        got = readme_pick_run({"skills/waiting-page/test_export_page.py": "import os\n"})
        self.assertEqual(got.get("shoot"), "false", f"control: no suite is picked by name, so the README row's shoot stays off: {got}")

    def test_scope_files_mode_keeps_the_hand_row_flags_for_the_path_a_pick_reads(self):
        # Named failure: SCOPE_FILES mode (bin/ci-job, lint/test_scope_differential.py) makes no picks, so a suite a path would pick must not
        # turn its step's flag on there. The README.md path, with both picked suites of the two cases above beside it, gives `all`, and
        # every test flag stays as the README row sets it, off. A deriver that runs in SCOPE_FILES mode turns a pick's flag on and fails.
        got = readme_pick_run({"lint/test_all_jobs_passed.py": 'open("README.md")\n',
                               "skills/waiting-page/test_export_page.py": 'open("README.md")\n'}, scope_files=["README.md"])
        self.assertSuitesAll(got)
        self.assertFlags(got, want_false=TEST_FLAGS)

    def test_a_picked_suite_that_a_step_already_runs_adds_no_flag(self):
        # Named failure: a picked suite that a step already runs on the run's own flags still gets the flags of another step that runs it,
        # so a flag is on that no step needs. merge/merge.py sets code, which starts the Linux step of hooks/test_lease.py. The Windows step
        # of that suite needs checks_windows_rest, which merge/merge.py leaves off. The flags must equal those of the same run with no pick.
        none = successor_tree("pick_none", "print('')\n")
        pick = successor_tree("pick_lease", "print('hooks/test_lease.py')\n")
        base = run(["merge/merge.py"], event="merge_group", base="auto", existing=["merge/merge.py"], script=none)
        got = run(["merge/merge.py"], event="merge_group", base="auto", existing=["merge/merge.py"], script=pick)
        self.assertIn(" hooks/test_lease.py ", self.suites_of(got), f"precondition: the stub picks the suite: {got}")
        self.assertEqual(got.get("code"), "true", f"precondition: code is on from the run's own row, so the Linux step starts: {got}")
        added = differing(got, base, ALL)
        self.assertEqual(added, [], f"a picked suite that a step already runs adds these flags: {added}")

    def test_a_picked_suite_takes_its_linux_step_over_its_windows_one(self):
        # Named failure: a picked suite gets the flag of its Windows step where its Linux step would start it. README.md sets neither flag.
        # The Linux step of hooks/test_lease.py needs code and its Windows step needs checks_windows_rest, so the Linux step is the one chosen.
        script = successor_tree("pick_lease_readme", "print('hooks/test_lease.py')\n")
        got = run(["README.md"], event="merge_group", base="auto", existing=["README.md"], script=script)
        self.assertIn(" hooks/test_lease.py ", self.suites_of(got), f"precondition: the stub picks the suite: {got}")
        self.assertEqual(got.get("code"), "true", f"the Linux step is chosen over the Windows one, so code is on: {got}")
        self.assertEqual(got.get("checks_windows_rest"), "false", f"the Windows step's flag is not added once the Linux step is chosen: {got}")

    def test_a_draft_pick_derives_no_flag_because_no_job_runs_the_suite_on_a_draft(self):
        # Named failure: the deriver reads `pr_full` as a flag it can turn on. The script writes pr_full false on a draft, and every job
        # that holds hooks/test_agent_brief.py skips a draft (checks-hooks and checks-windows-rest need pr_full, the macOS job never runs
        # on a pull request), so no flag starts that suite there. The deriver answered `code pr_full`: the wrapper added code, which starts
        # no step, and pr_full, which the script never reads as a flag. Control: the same pick on a merge queue run, whose job runs, derives code.
        script = successor_tree("pick_brief_draft", "print('hooks/test_agent_brief.py')\n")
        draft = run(["README.md"], event="pull_request", draft=True, existing=["README.md"], script=script)
        self.assertIn(" hooks/test_agent_brief.py ", self.suites_of(draft), f"precondition: the stub picks the suite on a draft: {draft}")
        self.assertEqual(draft.get("code"), "false", f"a draft pick adds no code: no step of the suite runs on a draft: {draft}")
        with open(os.path.join(REPO, ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
            workflow = f.read()
        off = {name: "false" for name in ALL + DERIVED_FLAGS + list(LINT_FLAGS) + list(DOC_FLAGS) + ["windows_guard"]}
        found = picked_flags(workflow, {"hooks/test_agent_brief.py"}, off, "pull_request")
        self.assertEqual(found, set(), f"the deriver adds no flag for a draft pick, pr_full included: {sorted(found)}")
        queue = run(["README.md"], event="merge_group", base="auto", existing=["README.md"], script=script)
        self.assertIn(" hooks/test_agent_brief.py ", self.suites_of(queue), f"precondition: the stub picks the suite on a merge queue run: {queue}")
        self.assertEqual(queue.get("code"), "true", f"control: the same pick on a merge queue run derives code, the flag of its Linux step: {queue}")

    def test_an_unreadable_deriver_exit_turns_every_flag_on(self):
        # Named failure: a deriver that exits non-zero leaves the picked suite's flags unset, so the step that needs one is skipped. The run
        # turns every flag on and keeps its picks. Controls: the same failing deriver on a docs/ path, where no deriver runs, so no flag is
        # on; and a deriver that exits 0 and prints one flag, which adds that flag alone.
        failing = successor_tree("deriver_exit", "print('hooks/test_lease.py')\n", deriver_text="import sys\nsys.exit(1)\n")
        got = run(["hooks/limits.py"], event="merge_group", base="auto", existing=["hooks/limits.py"], script=failing)
        self.assertIn(" hooks/test_lease.py ", self.suites_of(got), f"precondition: the stub picks the suite: {got}")
        self.assertFlags(got, want_true=ALL)
        docs = run(["docs/decisions/x.md"], event="merge_group", base="auto", script=failing)
        self.assertFlags(docs, want_false=ALL)  # control: a docs/ diff runs no deriver, so its failure adds nothing
        ok = successor_tree("deriver_ok", "print('hooks/test_lease.py')\n", deriver_text="print('mods')\n")
        got = run(["hooks/limits.py"], event="merge_group", base="auto", existing=["hooks/limits.py"], script=ok)
        self.assertEqual(got.get("mods"), "true", f"control: a deriver that exits 0 adds the flag it prints: {got}")
        self.assertEqual(got.get("checks_windows_merge"), "false", f"control: a deriver that exits 0 adds its own flag alone: {got}")

    def test_a_silent_deriver_stopped_as_a_hang_turns_every_flag_on(self):
        # Named failure: a deriver that the hang stop ends gives its picks no flags, so the step that needs one is skipped. The stub sleeps
        # 20 s with no output, so the hang stop (2 s) ends it before its `mods` line, and the run must turn every flag on. Control: a deriver
        # that prints its flag at once adds that flag alone. `timeout=120` is this case's hang guard, well above the run.
        silent = successor_tree("deriver_hang", "print('hooks/test_lease.py')\n", deriver_text="import time\ntime.sleep(20)\nprint('mods')\n")
        got = run(["hooks/limits.py"], event="merge_group", base="auto", existing=["hooks/limits.py"], script=silent, hang_seconds=2, timeout=120)
        self.assertFlags(got, want_true=ALL)
        quick = successor_tree("deriver_quick", "print('hooks/test_lease.py')\n", deriver_text="print('mods')\n")
        got = run(["hooks/limits.py"], event="merge_group", base="auto", existing=["hooks/limits.py"], script=quick, hang_seconds=2, timeout=120)
        self.assertEqual(got.get("mods"), "true", f"control: a deriver that prints its flag at once adds it: {got}")
        self.assertEqual(got.get("checks_windows_merge"), "false", f"control: a deriver that prints its flag adds that flag alone: {got}")


# Stub suites for RecordFreeCheck. Each finds the fixture's root from its own path. A record path written out in one of these is a
# path the check sees a tracked file name, so each stub names only what its own cause needs.
STUB_TOP = "import os, subprocess, sys\ntop = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n"
READS_TEXT = STUB_TOP + ("text = open(os.path.join(top, 'docs/decisions/some-choice.md'), encoding='utf-8').read()\n"
                         "assert text == 'alpha\\n', 'READSTEXT saw another text'\n")
# The record it needs is named in two parts, so no file holds the name whole and no junk stands in for it.
NEEDS_A_RECORD = STUB_TOP + "assert os.path.exists(os.path.join(top, 'docs', 'plans', 'q' + '4.md')), 'the plan is gone'\n"
# Green with the record gone, red on a junk text at its name: only a copy that junks an existing record's name sees it.
READS_WHEN_THERE = STUB_TOP + ("path = os.path.join(top, 'docs/decisions/some-choice.md')\n"
                               "if os.path.exists(path):\n"
                               "    assert open(path, encoding='utf-8').read() == 'alpha\\n', 'WHENTHERE saw another text'\n")
# The record's name comes from a .md file outside the record folders, so no code file holds it. Green with the record gone.
LISTED_RECORD = "docs/decisions/listed-entry.md"
READS_A_LISTED_RECORD = STUB_TOP + ("path = os.path.join(top, open(os.path.join(top, 'index.md'), encoding='utf-8').read().strip())\n"
                                    "if os.path.exists(path):\n"
                                    "    assert open(path, encoding='utf-8').read() == 'alpha\\n', 'LISTED saw another text'\n")
# Red on a record name with a space, which no record of the fixture holds.
REDS_ON_A_SPACE = STUB_TOP + ("folder = os.path.join(top, 'docs', 'notes')\n"
                              "names = os.listdir(folder) if os.path.isdir(folder) else []\n"
                              "assert not [n for n in names if ' ' in n], 'a name with a space'\n")
COMPARES_LS_FILES = STUB_TOP + ("names = subprocess.check_output(['git', 'ls-files', 'docs'], cwd=top, text=True).split()\n"
                                "assert 'docs/notes/absent.md' not in names, 'a retired note is back'\n")
LOOKS_FOR_A_WORD = STUB_TOP + ("word = 'retired-idea'\n"
                               "assert not os.path.exists(os.path.join(top, 'docs', 'decisions', word + '.md')), 'the word is a record'\n")
RED_ALWAYS = "import sys\nsys.exit('REDALWAYS has its own fault')\n"
# A record-free suite: it reads code, and the five records of the `unmapped` arm, which the check leaves as they are.
FREE_SUITE = STUB_TOP + (f"assert open(os.path.join(top, 'code.py'), encoding='utf-8').read() == 'X = 1\\n'\n"
                         f"for record in {UNMAPPED_RECORDS!r}:\n"
                         "    assert open(os.path.join(top, record), encoding='utf-8').read() == 'kept\\n', record\n")
FAIL_TAIL = ": a record can turn it red: take it out of RECORD_FREE_SUITES"
UNKNOWN_TAIL = ": red without the scrub too"


class RecordFreeCheck(unittest.TestCase):
    """testing/record_free.py runs each suite of RECORD_FREE_SUITES in a copy of the checkout whose records are scrubbed, so a suite
    that a record can turn red is found. Each case runs it on a fixture checkout of stub suites."""

    def fixture(self, suites, free="()"):
        """A committed checkout with the real ci-scope.sh (its `unmapped` arm names the five records), a selector whose
        RECORD_FREE_SUITES is the source text `free`, some records, and the stub suites {path: source}."""
        top = tempfile.mkdtemp(dir=RUN_DIR)
        with open(os.path.join(REPO, SCOPE_REL), encoding="utf-8") as f:
            scope = f.read()
        files = {SCOPE_REL: scope, "hooks/mutate_guard.py": f"WHOLE_TREE_SUITES = {free}\nRECORD_FREE_SUITES = {free}\n",
                 "code.py": "X = 1\n", "docs/decisions/some-choice.md": "alpha\n", "docs/plans/q4.md": "a plan\n",
                 **{record: "kept\n" for record in UNMAPPED_RECORDS}, **suites}
        for name, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(top, name)), exist_ok=True)
            with open(os.path.join(top, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        git(top, "init", "-q")
        for key, value in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false"), ("gc.auto", "0"),
                           ("maintenance.auto", "false")):
            git(top, "config", key, value)
        git(top, "add", "-A")
        git(top, "commit", "-qm", "base")
        return top

    def check(self, top, *suites):
        """-> (exit code, stdout lines, all output) of the check on the checkout `top`. The timeout is this test's hang guard."""
        env = dict(os.environ, TMPDIR=tempfile.mkdtemp(dir=RUN_DIR))
        env.pop("VERDICT_HANG_SECONDS", None)
        r = subprocess.run([sys.executable, os.path.join(REPO, "testing", "record_free.py"), "--root", top, *suites],
                           cwd=RUN_DIR, env=env, capture_output=True, text=True, timeout=600)
        return r.returncode, r.stdout.splitlines(), r.stdout + r.stderr

    def state(self, top):
        """The checkout's files and git state."""
        files = {}
        for folder, dirs, names in os.walk(top):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in names:
                with open(os.path.join(folder, name), "rb") as f:
                    files[os.path.relpath(os.path.join(folder, name), top)] = f.read()
        return files, git(top, "rev-parse", "HEAD"), git(top, "for-each-ref"), git(top, "status", "--porcelain"), git(top, "worktree", "list")

    def test_each_way_a_record_turns_a_suite_red_fails_it(self):
        # Named failure: the scrub misses one way a record reaches a suite, or it writes in the checkout it reads.
        red = {"lint/test_reads_text.py": READS_TEXT, "lint/test_needs_a_record.py": NEEDS_A_RECORD,
               "lint/test_compares_ls_files.py": COMPARES_LS_FILES, "lint/test_looks_for_a_word.py": LOOKS_FOR_A_WORD,
               "lint/test_reads_a_listed_record.py": READS_A_LISTED_RECORD}
        top = self.fixture({**red, "lint/test_free.py": FREE_SUITE, "index.md": LISTED_RECORD + "\n", LISTED_RECORD: "alpha\n"})
        with open(os.path.join(top, "untracked.txt"), "w", encoding="utf-8") as f:
            f.write("mine\n")
        before = self.state(top)
        code, lines, output = self.check(top, *red, "lint/test_free.py")
        for name in red:
            with self.subTest(suite=name):
                self.assertIn(f"FAIL {name}{FAIL_TAIL}", lines, f"a record can turn {name} red: {output}")
        self.assertIn("ok lint/test_free.py", lines, f"a suite that no record reaches is ok, the five records kept: {output}")
        self.assertEqual(code, 1, f"a FAIL gives exit 1: {output}")
        self.assertIn("the plan is gone", output, "a red suite prints the last lines of its output")
        self.assertEqual(self.state(top), before, "the check must not write in the checkout it reads")

    def test_a_suite_red_on_junk_at_a_record_it_reads_only_when_there_fails(self):
        # Named failure: the check only removes records, so a suite that reads a named record when it is there passes.
        top = self.fixture({"lint/test_reads_when_there.py": READS_WHEN_THERE})
        code, lines, output = self.check(top, "lint/test_reads_when_there.py")
        self.assertIn(f"FAIL lint/test_reads_when_there.py{FAIL_TAIL}", lines, f"junk at an existing record's name turns it red: {output}")
        self.assertEqual(code, 1, output)

    def test_a_suite_red_on_a_record_name_with_a_space_fails(self):
        # Named failure: the copies hold no oddly named record, so a suite that a new record's name turns red passes.
        top = self.fixture({"lint/test_reds_on_a_space.py": REDS_ON_A_SPACE})
        code, lines, output = self.check(top, "lint/test_reds_on_a_space.py")
        self.assertIn(f"FAIL lint/test_reds_on_a_space.py{FAIL_TAIL}", lines, f"a record name with a space turns it red: {output}")
        self.assertEqual(code, 1, output)

    def test_a_suite_red_once_and_green_on_a_second_run_is_ok(self):
        # Named failure: a flake is reported as a suite that a record can turn red. The marker file sits outside every copy, so only the
        # first run of the stub is red, whichever copy it runs in.
        marker = os.path.join(tempfile.mkdtemp(dir=RUN_DIR), "ran")
        flaky = f"import os, sys\nif not os.path.exists({marker!r}):\n    open({marker!r}, 'x').close()\n    sys.exit('first run')\n"
        top = self.fixture({"lint/test_flaky.py": flaky})
        code, lines, output = self.check(top, "lint/test_flaky.py")
        self.assertIn("ok lint/test_flaky.py (red once, green on a second run)", lines, f"a flake is ok, and said so: {output}")
        self.assertEqual(code, 0, output)

    def test_the_daily_workflow_runs_the_check_once(self):
        # Named failure: the workflow costs more than its record states (more runs a day, jobs or run steps), or never runs the check.
        path = os.path.join(REPO, ".github", "workflows", "record-free.yml")
        self.assertTrue(os.path.isfile(path), f"no daily run of the check: {path} is not there")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        crons = re.findall(r"^\s*-\s*cron:\s*['\"]([^'\"]+)['\"]", text, re.M)
        self.assertEqual(len(crons), 1, f"one schedule entry: {crons}")
        self.assertRegex(crons[0], r"^\d+ \d+ \* \* \*$", "one run a day: a fixed minute and hour")
        jobs = job_names(text)
        self.assertEqual(len(jobs), 1, f"one job: {jobs}")
        runs = [c for c in (step_commands(step) for step in step_blocks(job_block(text, jobs[0]))) if c]
        self.assertEqual(len(runs), 1, f"one run step: {runs}")
        self.assertTrue(any("testing/record_free.py" in line for line in runs[0]), f"the run step calls the check: {runs[0]}")

    def test_record_free_suites_alone_exit_zero_and_are_the_default_list(self):
        # Named failure: a free list that holds no record reader is not green, or a run with no SUITE does not read the list.
        top = self.fixture({"lint/test_free.py": FREE_SUITE}, free=repr(("lint/test_free.py",)))
        code, lines, output = self.check(top)
        self.assertIn("ok lint/test_free.py", lines, f"the run with no SUITE runs RECORD_FREE_SUITES: {output}")
        self.assertEqual(code, 0, f"all ok gives exit 0: {output}")

    def test_a_suite_red_without_the_scrub_is_unknown(self):
        # Named failure: a suite with its own fault is read as a record reader, or as ok.
        top = self.fixture({"lint/test_red_always.py": RED_ALWAYS, "lint/test_reads_text.py": READS_TEXT})
        code, lines, output = self.check(top, "lint/test_red_always.py")
        self.assertIn(f"UNKNOWN lint/test_red_always.py{UNKNOWN_TAIL}", lines, f"red on the unscrubbed copy too: {output}")
        self.assertIn("REDALWAYS has its own fault", output, "a red suite prints the last lines of its output")
        self.assertEqual(code, 2, f"UNKNOWN with no FAIL gives exit 2: {output}")
        code, lines, output = self.check(top, "lint/test_red_always.py", "lint/test_reads_text.py")
        self.assertIn(f"FAIL lint/test_reads_text.py{FAIL_TAIL}", lines, output)
        self.assertEqual(code, 1, f"a FAIL beside an UNKNOWN gives exit 1: {output}")

    def test_an_empty_or_unreadable_list_is_not_a_pass(self):
        # Named failure: a list that is empty or cannot be read runs nothing and exits 0.
        control = self.fixture({"lint/test_free.py": FREE_SUITE}, free=repr(("lint/test_free.py",)))
        self.assertEqual(self.check(control)[0], 0, "control: a list with one free suite passes")
        for label, free in (("empty", "()"), ("unreadable", "tuple(names)")):
            with self.subTest(free=label):
                code, _, output = self.check(self.fixture({"lint/test_free.py": FREE_SUITE}, free=free))
                self.assertEqual(code, 2, f"an {label} list gives exit 2: {output}")


def suite_steps(text, job):
    """(name, if) of each step of `job` that runs a test suite (runs_suite), in file order."""
    return [(step_key(step, "name"), step_key(step, "if")) for step in step_blocks(job_block(text, job)) if runs_suite(step)]


def suites_term(suite):
    """The if: term every suite CI step carries (decision scope-queue-steps): the run takes the step when the suites output is `all`, or
    lists the step's own suite, padded, so `lint/test_a.py` never matches `lint/test_ab.py`."""
    return f"(needs.scope.outputs.suites == 'all' || contains(needs.scope.outputs.suites, ' {suite} '))"


WORKFLOW_REL = ".github/workflows/checks.yml"
SCOPE_REL = ".github/scripts/ci-scope.sh"
# A step of the `checks` job that runs on every run that starts the job. An added step goes in before it.
ADD_BEFORE = "      - name: Code-check action suite\n"


def real_workflow():
    with open(os.path.join(REPO, ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
        return f.read()


def swapped(text, old, new):
    """`text` with its first `old` replaced. Fails when `old` is absent, so no case runs on an unchanged workflow by mistake."""
    if old not in text:
        raise AssertionError(f"the workflow holds no {old!r}, so the case would test an unchanged text")
    return text.replace(old, new, 1)


def plain_step(extra="", command="python3 lint/test_added.py"):
    """One step's text: its name, the `extra` key lines, and a one-line run."""
    return f"      - name: Added suite\n{extra}        run: {command}\n\n"


def shoot_step():
    """A step gated on `shoot` alone, with a block run and no `shell:`. The real shoot steps each carry a `shell:`."""
    return ("      - name: Added shoot suite\n        if: ${{ needs.scope.outputs.shoot == 'true' }}\n"
            "        run: |\n          node --test lint/test_added.mjs\n\n")


def workflow_run(base, head, event="merge_group", more=(), beside=(), **kw):
    """run() on a diff that turns the workflow text `base` into `head`, beside the paths of `more` that change too. The paths of
    `beside` are in the base and do not change."""
    return run([WORKFLOW_REL, *more], event=event, existing=[WORKFLOW_REL, *more, *beside], base_texts={WORKFLOW_REL: base},
               contents={WORKFLOW_REL: head}, **kw)


@unittest.skipUnless(BASH, "bash not on PATH")
class NarrowedScopeArms(FlagAsserts, unittest.TestCase):
    """The checks.yml and ci-scope.sh arms on a queue or push run with a proven base (owner, 21:10 CST Dec 16 2026: "yes absolutely",
    and "APPROVED"; decision push-skip-on-proven-tree). A diff of the workflow turns on the flags of the steps it touches. Anything
    the reader cannot call a plain test step change keeps every flag on. A narrowed workflow diff keeps the Linux guard group on: the
    guard suite reads the real checks.yml (tests/guard), which the selector does not see."""

    def assertNarrow(self, got, on=(), off=("shoot", "checks_windows_merge")):
        """A narrowed workflow diff: code and the Linux guard group, the flags of `on`, and no Windows guard shard."""
        self.assertFlags(got, want_true=("code", "guard", "checks_guard", *on), want_false=off)
        self.assertEqual(got.get("windows_guard"), "false", f"the narrowed diff starts the Windows guard shards: {got}")
        self.assertSuitesAll(got)

    def assertEveryFlag(self, got):
        self.assertFlags(got, want_true=ALL)
        self.assertEqual(got.get("windows_guard"), "true", f"windows_guard must stay on: {got}")
        self.assertSuitesAll(got)

    def test_a_comment_only_workflow_edit_turns_no_heavy_flag_on(self):
        base = real_workflow()
        head = swapped(base, "\njobs:\n", "\njobs:\n  # A new comment line.\n")
        for event, kw in (("merge_group", {}), ("push", {"proven": True})):
            with self.subTest(event=event):
                self.assertNarrow(workflow_run(base, head, event=event, **kw))

    def test_an_added_linux_suite_step_leaves_the_windows_flags_off(self):
        # The step has no if:, so it starts already and needs no flag. starting_flags alone would name one here (checks_guard).
        base = real_workflow()
        # A step that holds `background: true` is as plain: else a draft run picks more tests for it.
        for name, extra in (("in the row", ""), ("in the background", "        background: true\n")):
            with self.subTest(step=name):
                self.assertNarrow(workflow_run(base, swapped(base, ADD_BEFORE, plain_step(extra) + ADD_BEFORE)))

    def test_an_edited_shoot_step_turns_on_shoot_and_no_guard(self):
        base = swapped(real_workflow(), ADD_BEFORE, shoot_step() + ADD_BEFORE)
        head = swapped(base, "Added shoot suite", "Renamed shoot suite")
        self.assertNarrow(workflow_run(base, head), on=("shoot",), off=("checks_windows_merge",))

    def test_a_comment_line_inside_a_run_body_touches_its_step(self):
        # A `#` line in a run body is content (a heredoc can hold one), so the step is touched. Only a comment outside run bodies is dropped.
        base = swapped(real_workflow(), ADD_BEFORE, shoot_step() + ADD_BEFORE)
        head = swapped(base, "          node --test lint/test_added.mjs\n",
                       "          # a line of the body\n          node --test lint/test_added.mjs\n")
        self.assertNarrow(workflow_run(base, head), on=("shoot",), off=("checks_windows_merge",))

    def test_a_narrowed_run_keeps_the_flags_its_picked_suites_need(self):
        # The stub selector picks a suite that only a `shoot` step runs. Only the scope script changes: no guard suite reads it, so
        # the guard flags stay off. lint/workflow_steps.py would turn them on, since hooks/ci_wake.py imports it.
        script = successor_tree("narrow_pick_shoot", "print('lint/test_shoot.mjs')\n")
        got = run([SCOPE_REL], event="merge_group", existing=[SCOPE_REL], script=script)
        self.assertFlags(got, want_true=["code", "shoot"], want_false=["guard", "checks_guard"])
        self.assertEqual(got.get("windows_guard"), "false", f"the narrowed diff starts the Windows guard shards: {got}")
        self.assertSuitesAll(got)
        # The reader beside the scope script alone: its own row adds the guard flags and the run stays narrow, since only a changed
        # workflow makes a changed reader turn every flag on.
        both = [SCOPE_REL, "lint/workflow_steps.py"]
        got = run(both, event="merge_group", existing=both, script=successor_tree("narrow_pick_none", "print('')\n"))
        on = ["code", "guard", "checks_guard", "shoot", "shell_macos"]  # shoot and shell_macos: the reader's rows in the later tables
        self.assertFlags(got, want_true=on, want_false=[n for n in ALL + DERIVED_FLAGS if n not in on])

    def test_every_other_workflow_change_keeps_every_flag(self):
        real = real_workflow()
        wake = "uses: $/actions/ci-done-comment\n        with:\n          job: scope\n"

        def edited(extra="", command="python3 lint/test_added.py"):
            """A base that holds one added step with `extra` keys, and the head that renames that step."""
            base = swapped(real, ADD_BEFORE, plain_step(extra, command) + ADD_BEFORE)
            return base, swapped(base, "name: Added suite\n", "name: Renamed suite\n")

        cases = {
            "a trigger": (real, swapped(real, "  merge_group:\n", "  merge_group:\n  release:\n")),
            "a top-level key": (real, swapped(real, '  GIT_CONFIG_COUNT: "2"\n', '  GIT_CONFIG_COUNT: "3"\n')),
            "a job-level key": (real, swapped(real, 'name: "Linux: lint checks"', 'name: "Linux: lints"')),
            "a needs": (real, swapped(real, "    needs: [scope]\n", "    needs: [scope, push-skip]\n")),
            "an added job": (real, real.rstrip("\n") + "\n\n  added-job:\n    runs-on: ubuntu-latest\n    steps:\n" + plain_step()),
            "a step with uses": edited(extra="        uses: actions/checkout@v5\n"),
            "a step with an id": edited(extra="        id: added\n"),
            "a step with a shell": edited(extra="        shell: bash\n"),
            "a step with a with": edited(extra="        with:\n          a: b\n"),
            "a step that runs no test file": edited(command="echo hello"),
            "a red-job wake step": (real, swapped(real, wake, wake.replace("job: scope", "job: other"))),
        }
        for name, (base, head) in cases.items():
            with self.subTest(change=name):
                self.assertEveryFlag(workflow_run(base, head))

    def test_a_workflow_change_beside_the_reader_or_under_a_failed_reader_keeps_every_flag(self):
        base = real_workflow()
        head = swapped(base, "\njobs:\n", "\njobs:\n  # A new comment line.\n")
        with self.subTest(case="the diff also changes lint/workflow_steps.py"):
            # A suite beside the reader covers it, so no uncovered path turns the flags on: only the reader's arm does.
            self.assertEveryFlag(workflow_run(base, head, more=["lint/workflow_steps.py"], beside=["lint/test_workflow_steps.py"]))
        with self.subTest(case="the reader exits 1"):
            script = successor_tree("narrow_failed_reader", "print('')\n", "import sys\nsys.exit(1)\n")
            self.assertEveryFlag(workflow_run(base, head, script=script))

    def test_a_changed_selector_import_beside_the_scope_script_keeps_every_flag(self):
        paths = [SCOPE_REL, "lint/rule_audit.py"]
        # A suite beside the import covers it, so no uncovered path turns the flags on: only the closure arm does.
        self.assertEveryFlag(run(paths, event="merge_group", existing=paths + ["lint/test_rule_audit.py"]))

    def test_an_edit_the_reader_cannot_follow_keeps_every_flag(self):
        real = real_workflow()

        def with_steps(steps):
            return swapped(real, ADD_BEFORE, steps + ADD_BEFORE)

        def with_env(value):
            return swapped(real, '  GIT_CONFIG_COUNT: "2"\n', f'  GIT_CONFIG_COUNT: "2"\n  ADDED: {value}\n')

        def renamed(steps):
            base = with_steps(steps)
            return base, swapped(base, "name: Added suite\n", "name: Renamed suite\n")

        anchored = (plain_step(extra="        env: &shared\n          ADDED: one\n")
                    + "      - name: Added gated suite\n        if: ${{ needs.scope.outputs.shoot == 'true' }}\n"
                      "        env: *shared\n        run: python3 lint/test_added.py\n\n")
        block = "      - name: Added suite\n        run: &body |\n          # one\n          python3 lint/test_added.py\n\n"
        cases = {
            "an env anchor a gated step uses": (with_steps(anchored), with_steps(anchored.replace("ADDED: one", "ADDED: two"))),
            "a comment line in an anchored run body": (with_steps(block), with_steps(block.replace("# one", "# two"))),
            "a quoted value over several lines": (with_env('"a\n  # one\n  b"'), with_env('"a\n  # two\n  b"')),
            "an escaped quote over several lines": (with_env('"a \\"\n  # one\n  b"'), with_env('"a \\"\n  # two\n  b"')),
            "an if: with != on a name the reader has no value for": renamed(
                plain_step(extra="        if: ${{ needs.scope.outputs.added_name != 'true' }}\n")),
            # pr_full is a declared scope output, so reads_only takes it. `== 'false'` stays unstartable even if pr_full gets its
            # queue value, true.
            "a touched step that no flag can start": renamed(plain_step(
                extra="        if: ${{ needs.scope.outputs.pr_full == 'false' && needs.scope.outputs.shoot == 'true' }}\n")),
            # install_pr is a declared scope output with no value in QUEUE_VALUES. Read as empty, `!= 'true'` would start the step.
            "an if: that reads a declared output outside QUEUE_VALUES": renamed(
                plain_step(extra="        if: ${{ needs.scope.outputs.install_pr != 'true' }}\n")),
        }
        for name, (base, head) in cases.items():
            with self.subTest(change=name):
                self.assertEveryFlag(workflow_run(base, head))

    def test_a_declared_output_with_no_value_does_not_read_as_empty(self):
        # On a queue run pr_full is true, so this step needs shoot. Read as empty, `!= 'true'` starts it with no flag.
        cond = "needs.scope.outputs.pr_full != 'true' || needs.scope.outputs.shoot == 'true'"
        base = swapped(real_workflow(), ADD_BEFORE, plain_step(extra=f"        if: ${{{{ {cond} }}}}\n") + ADD_BEFORE)
        got = workflow_run(base, swapped(base, "name: Added suite\n", "name: Renamed suite\n"))
        self.assertFlags(got, want_true=("code", "shoot"))

    def test_the_readers_queue_values_are_what_the_script_writes(self):
        # QUEUE_VALUES (lint/workflow_steps.py) is a copy of ci-scope.sh's outputs, so the script is run on a narrowed diff and read.
        values = workflow_steps.QUEUE_VALUES
        self.assertTrue(values, "QUEUE_VALUES is empty, so the check would pass with nothing to check")
        for event, kw in (("merge_group", {}), ("push", {"proven": True})):
            with self.subTest(event=event):
                got = run([SCOPE_REL], event=event, existing=[SCOPE_REL], **kw)
                self.assertEqual({name: got.get(name) for name in values}, values,
                                 "the reader's queue values differ from the script's outputs")

    def test_a_removed_step_and_the_old_form_of_a_changed_if_count(self):
        base = swapped(real_workflow(), ADD_BEFORE, shoot_step() + ADD_BEFORE)
        cases = {
            "a removed step": swapped(base, shoot_step(), ""),
            "an if: that left shoot": swapped(base, shoot_step(), swapped(shoot_step(), "outputs.shoot", "outputs.code")),
        }
        for name, head in cases.items():
            with self.subTest(change=name):
                self.assertNarrow(workflow_run(base, head), on=("shoot",), off=("checks_windows_merge",))

    def test_a_renamed_real_suite_step_stays_narrow(self):
        # The control of the refusals above: a real step's if: reads records_only_skip, a name with no value here, and stays narrow.
        real = real_workflow()
        head = swapped(real, "      - name: Action metadata suite\n", "      - name: Action metadata cases\n")
        self.assertNarrow(workflow_run(real, head))

    def test_a_hung_reader_keeps_every_flag(self):
        base = real_workflow()
        head = swapped(base, "\njobs:\n", "\njobs:\n  # A new comment line.\n")
        script = successor_tree("narrow_hung_reader", "print('')\n", "import time\ntime.sleep(600)\n")
        self.assertEveryFlag(workflow_run(base, head, script=script, hang_seconds=2, timeout=120))

    def test_a_pull_request_or_scope_files_run_of_either_file_keeps_every_flag(self):
        base = real_workflow()
        head = swapped(base, "\njobs:\n", "\njobs:\n  # A new comment line.\n")
        for name, kw in (("ready", {}), ("draft", {"draft": True})):
            with self.subTest(run=name, path=SCOPE_REL):
                self.assertEveryFlag(run([SCOPE_REL], existing=[SCOPE_REL], **kw))
            with self.subTest(run=name, path=WORKFLOW_REL):
                self.assertEveryFlag(workflow_run(base, head, event="pull_request", **kw))
        # SCOPE_FILES mode has no guard-inputs pass, so it writes windows_guard off on any path: the case reads the other flags.
        with self.subTest(run="scope files", path=SCOPE_REL):
            self.assertFlags(run([SCOPE_REL], event="merge_group", existing=[SCOPE_REL], scope_files=[SCOPE_REL]), want_true=ALL)
        with self.subTest(run="scope files", path=WORKFLOW_REL):
            self.assertFlags(workflow_run(base, head, scope_files=[WORKFLOW_REL]), want_true=ALL)

    def test_every_real_step_that_is_touched_still_starts(self):
        # Every named step of the real workflow, renamed one at a time: a step that starts with every flag on also starts on the flags
        # the reader adds to none.
        touched = getattr(workflow_steps, "touched_step_flags", None)
        self.assertIsNotNone(touched, "lint/workflow_steps.py has no touched_step_flags")
        text = real_workflow()
        flags = {name: "false" for name in ALL + DERIVED_FLAGS + ["windows_guard"]}
        every = dict({name: "true" for name in flags}, suites="all")
        missed, checked = [], 0
        for job in job_names(text):
            job_expr, block = job_if(text, job), job_block(text, job)
            for step in step_blocks(block):
                head = re.match(r"      - name: (.*)\n", step)
                step_if = step_key(step, "if")
                if head is None or not (job_runs(job_expr, every, "merge_group") and step_runs(step_if, every, "merge_group")):
                    continue
                # Swapped inside the job's own block, so two jobs with the same step text are each edited in their own place.
                edited = swapped(step, head.group(0), f"      - name: {head.group(1)} renamed\n")
                new = swapped(text, block, swapped(block, step, edited))
                outs = dict(flags, suites="all", **{name: "true" for name in touched(text, new, dict(flags), "merge_group")})
                outs["checks_windows_rest_2"] = outs["checks_windows_rest"]
                checked += 1
                if not (job_runs(job_expr, outs, "merge_group") and step_runs(step_if, outs, "merge_group")):
                    missed.append((job, head.group(1)))
        self.assertGreater(checked, 100, "the loop found too few steps to prove anything")
        self.assertEqual(missed, [], "a touched step does not start on the flags the reader gives it")


class SuitesTermEvaluator(unittest.TestCase):
    """The suites term, evaluated by this module's if: reader: the one home of the term's reading, which the step-pin cases in
    test_checks_step_scope.py and test_windows_split.py reuse. Fixture strings only, no repo file."""

    def taken(self, suites, suite="lint/test_a.py"):
        return _IfParser(suites_term(suite), if_env({"suites": suites}, "merge_group")).parse()

    def test_the_term_is_true_for_its_own_suite_padded_and_for_all(self):
        self.assertTrue(self.taken(" lint/test_a.py "), "the step's own suite, listed and padded, takes the step")
        self.assertTrue(self.taken(" lint/test_b.py lint/test_a.py lint/test_c.py "), "the step's suite in the middle of the list takes it")
        self.assertTrue(self.taken("all"), "suites all takes every step")

    def test_the_term_is_false_for_another_suite_and_for_a_name_that_only_starts_the_same(self):
        self.assertFalse(self.taken(" lint/test_b.py "), "another suite does not take the step")
        self.assertFalse(self.taken(" lint/test_ab.py "), "a longer name that starts the same does not take the step (the padding)")
        self.assertFalse(self.taken(" lint/test_a.py.bak "), "a name with a suffix does not take the step (the padding)")
        self.assertFalse(self.taken(""), "an empty output takes no step by name")


@unittest.skipUnless(BASH, "bash not on PATH")
class RecordsOnlyEveryJob(unittest.TestCase):
    """The wider skip, ruling 830 c widened by item 857 pick b (19:48 CST Nov 15): a records-only run starts no job
    except the decision jobs, which decide or read the skip, and the rollup on a pull request. A step-level skip still starts
    a runner, so each job's job-level if is read on the outputs ci-scope.sh wrote for a real records-only run."""
    DELTA, OLD, NEW = RecordsOnlyPush.DELTA, RecordsOnlyPush.OLD, RecordsOnlyPush.NEW
    CODE = RecordsOnlyPush.CODE
    after_green = RecordsOnlyPush.after_green
    EARLIER = ["README.md"]  # an earlier head's change that no job reads: a markdown file, not records
    EVENTS = ("pull_request", "push")
    # Decide the skip (scope), or read it on every run (the two skip jobs). The rollup joins them on a pull request only.
    DECISION_JOBS = ("scope", "nightly-skip", "push-skip")
    # The rollups. Their own ifs read the skip and the event, and no suite result, so the suite-off cases leave them out.
    ROLLUP_JOBS = ("all-jobs-passed", "ci-done")
    # A records change beside one of these must start every job the file alone starts.
    CONTROL_EXTRAS = (
        ("a code file", "hooks/extra.py"),
        ("a test file", "lint/test_ci_scope.py"),
        ("a guard file", "hooks/guard.py"),
        ("a workflow file", ".github/workflows/checks.yml"),
        ("the scope script", ".github/scripts/ci-scope.sh"),
    )

    def workflow(self):
        path, why = job_workflow(os.path.join(HERE, ".."), "checks")
        if why:
            self.fail(why)
        with open(path, encoding="utf-8") as f:
            return f.read()

    # Control: the decision jobs and, on a pull request, the rollup start on a records-only run.
    def test_the_decision_jobs_and_the_rollup_start_on_a_records_only_run(self):
        text = self.workflow()
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = self.after_green(event=event, facts=facts)
                self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                self.assertEqual(facts.get("delta"), [self.DELTA], f"scope: the delta is not the comment change alone: {facts}")
                jobs = list(self.DECISION_JOBS) + (["all-jobs-passed"] if event == "pull_request" else [])
                for job in jobs:
                    with self.subTest(job=job):
                        expr = job_if(text, job)
                        self.assertTrue(job_runs(expr, got, event),
                                        f"{job} does not start on a records-only {event} run; its job-level if is {expr}")

    # Control: checks starts on a code run, and its own if: turns it off for a records-only run and for a failed scope. So the
    # records-only test above reads checks off for the skip, not because the scope result reads as empty.
    def test_checks_starts_on_a_code_run_and_stays_off_on_a_records_only_run_or_a_failed_scope(self):
        expr = job_if(self.workflow(), "checks")
        self.assertIsNotNone(expr, "checks has no job-level if")
        cases = (
            ("a records-only run", {"records_only_skip": "true"}, {"scope": "success"}, False),
            ("a code run", {"records_only_skip": "false"}, {"scope": "success"}, True),
            ("a failed scope", {"records_only_skip": "false"}, {"scope": "failure"}, False),
        )
        for label, outs, results, want in cases:
            with self.subTest(run=label):
                got = job_runs(expr, outs, "pull_request", results)
                self.assertEqual(got, want, f"checks {'starts' if got else 'stays off'} on {label}; its job-level if is {expr}")

    # Control: the reader reads the wider skip's form as off when records_only_skip is 'true' and on when it is
    # 'false', and refuses a form it does not know rather than reading it as true.
    def test_the_if_reader_reads_the_records_only_skip_and_refuses_an_unknown_form(self):
        expr = "needs.scope.outputs.records_only_skip != 'true'"
        self.assertFalse(_IfParser(expr, {"needs.scope.outputs.records_only_skip": "true"}).parse(),
                         "the reader reads a records-only skip as on")
        self.assertTrue(_IfParser(expr, {"needs.scope.outputs.records_only_skip": "false"}).parse(),
                        "the reader reads a run with no records-only skip as off")
        with self.assertRaises(ValueError, msg="the reader accepts a form it does not know"):
            _IfParser("github.event_name == 'push' ? 'a' : 'b'", {}).parse()

    # Controls: a records change beside another file starts the jobs that file starts alone, and a workflow
    # change beside records starts every job the rollup needs. The delta is asserted before the jobs (P7).
    def test_a_records_change_beside_another_file_starts_the_jobs_that_file_starts_alone(self):
        text = self.workflow()
        for label, extra in self.CONTROL_EXTRAS:
            with self.subTest(extra=label):
                facts = {}
                got = self.after_green([self.DELTA, extra], green=self.EARLIER, facts=facts)
                self.assertEqual(facts.get("delta"), sorted([self.DELTA, extra]),
                                 f"scope: the delta is not the records file and {extra}: {facts}")
                self.assertEqual(got.get("records_only_skip"), "false", f"scope: a records change beside {extra} reads as records-only: {got}")
                alone = running_jobs(text, run(self.EARLIER + [self.DELTA, extra]), "pull_request")
                together = running_jobs(text, got, "pull_request")
                self.assertIn("checks", together, f"the lint job does not start for a records change beside {extra}: {together}")
                self.assertEqual(together, alone, f"a records change beside {extra} starts other jobs than {extra} alone: {together}")
                if extra == ".github/workflows/checks.yml":
                    missing = sorted(set(rollup_needs(text)) - set(together))
                    self.assertEqual(missing, [], f"a workflow change beside records leaves rollup jobs off: {missing}")

    # The jobs whose steps read one of the scope outputs `flags`, other than the decision jobs. A step reads its flag in its own
    # if:, so a job that holds such a step must start on a run that sets the flag, or the step never runs.
    def readers_of(self, text, flags):
        return sorted(job for job in job_names(text) if job not in self.DECISION_JOBS and
                      any(f"outputs.{flag}" in (job_block(text, job) or "") for flag in flags))

    # Named failure: a suite job starts on a comment-only run. The jobs that read the two lints that read changed text are
    # left out here, and the case below checks that they start. The Debt retire job keeps checks' own if (its run on a comment
    # delta is the one checks has), so it starts beside checks; the control below checks a real suite job stays off.
    def test_a_comment_only_run_starts_no_suite_job(self):
        text = self.workflow()
        readers = self.readers_of(text, ("lint_comment_narration", "lint_red_run"))
        skip = {*self.DECISION_JOBS, *self.ROLLUP_JOBS, *readers, split.CHECKS_DEBT_JOB}
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(*COMMENT_EDIT, event, facts)
                self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                self.assertEqual(facts.get("delta"), [PY_PATH], f"scope: the delta from GREEN_HEAD is not the one .py file: {facts}")
                for job in job_names(text):
                    if job in skip:
                        continue
                    with self.subTest(job=job):
                        expr = job_if(text, job)
                        self.assertFalse(job_runs(expr, got, event),
                                         f"{job} starts on a comment-only {event} run; its job-level if is {expr or 'absent'}")

    # Control: a real suite job stays off on a comment-only run. The skip above names checks and the Debt retire job, so a suite
    # job left in the skip set would pass unseen; this case reads the suite jobs it does not skip, and each must stay off.
    def test_a_comment_only_run_keeps_a_real_suite_job_off(self):
        text = self.workflow()
        readers = self.readers_of(text, ("lint_comment_narration", "lint_red_run"))
        skip = {*self.DECISION_JOBS, *self.ROLLUP_JOBS, *readers, split.CHECKS_DEBT_JOB}
        suites = [job for job in split.CHECKS_SUITE_JOBS if job not in skip and job in job_names(text)]
        self.assertTrue(suites, f"scope: no suite job is outside the skip set, so this control reads none: {sorted(skip)}")
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(*COMMENT_EDIT, event, facts)
                self.assertEqual(facts.get("delta"), [PY_PATH], f"scope: the delta from GREEN_HEAD is not the one .py file: {facts}")
                for job in suites:
                    with self.subTest(job=job):
                        expr = job_if(text, job)
                        self.assertFalse(job_runs(expr, got, event),
                                         f"{job} starts on a comment-only {event} run; its job-level if is {expr or 'absent'}")

    # Control: the jobs that read the comment lints start on a comment-only run. The lint steps live in checks, so a skip that
    # reuses the records-only output would stop them.
    def test_a_comment_only_run_starts_the_jobs_that_read_the_comment_lints(self):
        text = self.workflow()
        readers = self.readers_of(text, ("lint_comment_narration", "lint_red_run"))
        self.assertIn("checks", readers, f"the comment lints are read by no checks job: {readers}")
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = edit_run(*COMMENT_EDIT, event, facts)
                self.assertEqual(facts.get("delta"), [PY_PATH], f"scope: the delta from GREEN_HEAD is not the one .py file: {facts}")
                for job in readers:
                    with self.subTest(job=job):
                        expr = job_if(text, job)
                        self.assertTrue(job_runs(expr, got, event),
                                        f"{job} does not start on a comment-only {event} run, so its lint steps do not run; its job-level if is {expr}")

    # `checks`, `checks-9`, each hook job, `checks-rest` and `checks-rest-3`. A comment-only run starts `checks` (its lint steps read the text); the cases below
    # check every suite step in each of these jobs.
    SUITE_JOBS = ("checks", "checks-9", *workflow_steps.LINUX_HOOK_JOBS, "checks-rest", "checks-rest-3")

    # One suite file per runner form the lint jobs run. The case reads each form's command lines from checks.yml, so a form that
    # leaves the workflow fails it, and the case holds no copy of those command lines.
    SUITE_FILES = ("janitor/test_sweep.py", "actions/stamp/test_stamp.mjs", "lint/test_scanner_traps.mjs",
                   "actions/stamp/test_action.sh", "lint/test_ios_ship.sh", "testing/skip-locally-fail-in-ci.test.mjs")

    def command_lines(self):
        """Every command line of every run step of checks.yml, in job order."""
        text = self.workflow()
        return [line for job in job_names(text) for step in step_blocks(job_block(text, job)) for line in step_commands(step)]

    # Control: the pattern reads each runner form the lint jobs run, and no lint, mod or mutation step.
    def test_the_suite_pattern_reads_each_runner_form_and_no_lint_mod_or_mutation_step(self):
        commands = self.command_lines()
        for path in self.SUITE_FILES:
            with self.subTest(path=path):
                forms = [line for line in commands if path in line]
                self.assertTrue(forms, f"checks.yml runs no command on {path}, so the pattern is not read on its runner form")
                for form in forms:
                    self.assertIsNotNone(SUITE_CMD.search(form), f"the pattern misses a suite command of checks.yml: {form}")
        for line in ("python3 lint/check_red_run.py", "bash .github/scripts/map-check.sh", "bash .github/scripts/mod-tests.sh",
                     "python3 janitor/mutate_sweep.py", "npm ci --ignore-scripts --no-audit --no-fund"):
            with self.subTest(line=line):
                self.assertIsNone(SUITE_CMD.search(line), f"the pattern reads a non-suite command as a suite: {line}")

    # Named failure: a suite step runs on a comment-only run. The check is per step, because `checks` starts on this run
    # and its lint steps must still run. Scope first: the delta is asserted before any step is judged. lib/tidy.py matches no
    # case arm of ci-scope.sh, so the fail-safe arm sets every doc flag on it; hooks/tidy.py sets none. Both are checked, since
    # the rule covers any comment-only delta.
    def test_a_comment_only_run_runs_no_suite_step_in_the_lint_jobs(self):
        text = self.workflow()
        for path in ("hooks/tidy.py", PY_PATH):
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = edit_run(*COMMENT_EDIT, event, facts, path=path)
                    self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not the one .py file: {facts}")
                    for job in self.SUITE_JOBS:
                        with self.subTest(job=job):
                            steps = suite_steps(text, job)
                            self.assertTrue(steps, f"the fixture: {job} holds no suite step")
                            expr = job_if(text, job)
                            for name, cond in steps:
                                with self.subTest(step=name):
                                    runs = job_runs(expr, got, event) and step_runs(cond, got, event)
                                    self.assertFalse(runs, f"{job} / {name} runs a suite on a comment-only {event} run of {path}; "
                                                           f"its job if is {expr or 'absent'}, its step if is {cond or 'absent'}")

    # Named failure: a decision-only delta after a green head skips the suite that reads the decision. hooks/test_session_start.py
    # reads docs/decisions/session-tiers.md, and its step runs on a decisions-only run through doc_decisions (a hook job). The
    # earlier head is empty (green=[]), so the PR diff is the one file, and the reference is that same PR with no earlier head.
    def test_a_decisions_only_delta_keeps_each_suite_step_its_pr_diff_runs(self):
        text = self.workflow()
        for path in ("docs/decisions/session-tiers.md", "docs/notes/x.md", "docs/debts/x.md"):
            for event in self.EVENTS:
                with self.subTest(path=path, event=event):
                    facts = {}
                    got = run([path], green=[], event=event, facts=facts)
                    self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                    self.assertEqual(facts.get("delta"), [path], f"scope: the delta from GREEN_HEAD is not {path} alone: {facts}")
                    self.assertEqual(got.get("records_only_skip"), "false",
                                     f"records_only_skip is on for the {event} delta {path}, so its suite steps do not run: {got}")
                    ref = run([path], event=event)
                    if path == "docs/decisions/session-tiers.md":
                        found = [cond for job in workflow_steps.LINUX_HOOK_JOBS for name, cond in suite_steps(text, job)
                                 if name == "Session start notice suite"]
                        self.assertEqual(len(found), 1, f"scope: {len(found)} hook job steps run the session start suite, want one")
                        cond = found[0]
                        self.assertTrue(step_runs(cond, ref, event), f"the reference PR diff does not run the session start suite: {cond}")
                    for job in self.SUITE_JOBS:
                        with self.subTest(job=job):
                            expr = job_if(text, job)
                            self.assertEqual(job_runs(expr, got, event), job_runs(expr, ref, event),
                                             f"{job} starts differently on the {event} delta of {path} than on its PR diff; "
                                             f"its job if is {expr or 'absent'}")
                            steps = suite_steps(text, job)
                            self.assertTrue(steps, f"the fixture: {job} holds no suite step")
                            for name, cond in steps:
                                with self.subTest(step=name):
                                    self.assertEqual(step_runs(cond, got, event), step_runs(cond, ref, event),
                                                     f"{job} / {name} runs differently on the {event} delta of {path} than on its PR diff; "
                                                     f"its step if is {cond or 'absent'}")

    # Named failure: a decision-only delta after a green head starts a different set of jobs from the same PR with no earlier head.
    # Every job is judged, the decision jobs and the rollup included, so the set is the whole workflow's.
    def test_a_decisions_only_delta_starts_the_jobs_its_pr_diff_starts(self):
        text = self.workflow()
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = run(["docs/decisions/x.md"], green=[], event=event, facts=facts)
                self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
                self.assertEqual(facts.get("delta"), ["docs/decisions/x.md"], f"scope: the delta is not the one decision file: {facts}")
                ref = run(["docs/decisions/x.md"], event=event)
                for job in job_names(text):
                    with self.subTest(job=job):
                        expr = job_if(text, job)
                        self.assertEqual(job_runs(expr, got, event), job_runs(expr, ref, event),
                                         f"{job} starts differently on a decisions-only {event} delta than on its PR diff; "
                                         f"its job-level if is {expr or 'absent'}")

    # Control: the jobs that read the decision steps and the Ruling kind lint start on a docs/decisions-only run.
    def test_a_decisions_only_run_starts_the_jobs_that_read_the_decision_steps(self):
        text = self.workflow()
        readers = self.readers_of(text, ("doc_decisions", "lint_ruling_kind"))
        self.assertIn("checks", readers, f"the Ruling kind lint is read by no checks job: {readers}")
        for event in self.EVENTS:
            with self.subTest(event=event):
                facts = {}
                got = run(["docs/decisions/x.md"], green=self.CODE, event=event, facts=facts)
                self.assertEqual(facts.get("delta"), ["docs/decisions/x.md"], f"scope: the delta is not the one decision file: {facts}")
                for job in readers:
                    with self.subTest(job=job):
                        expr = job_if(text, job)
                        self.assertTrue(job_runs(expr, got, event),
                                        f"{job} does not start on a docs/decisions-only {event} run, so its decision steps do not run; its job-level if is {expr}")




# The mod phase must run each mods check script (mods/**/check.mjs), not only *.test.mjs. The script cds to its own
# root, so each case runs a copy of it inside a scratch tree under the run folder.
@unittest.skipUnless(BASH, "bash not on PATH")
class ModTestsRunsEveryCheck(unittest.TestCase):
    SENTINEL = "zz-mod-check-ran"
    # Candidate names for the passing test file. find lists by the filesystem's directory order, which depends on
    # the names, so a case tries these until one lists check.mjs where it needs it.
    TEST_NAMES = ["plain-diff.test.mjs"] + [f"{c}.test.mjs" for c in "abcdefghijklmnop"]

    @classmethod
    def setUpClass(cls):
        cls.run_dir = RUN_DIR

    def setUp(self):
        # In CI a missing node is a red run, never a skip: the mod phase cannot run without it.
        if shutil.which("node") is None:
            if os.environ.get("CI"):
                self.fail("node is not on PATH in CI, so the mod phase cannot run")
            self.skipTest("node not on PATH")

    @staticmethod
    def node_script(exit_code, say=None):
        """A node file that prints `say` to stderr, then exits with `exit_code`."""
        printed = f"console.error({say!r});\n" if say else ""
        return printed + f"process.exit({exit_code});\n"

    def make_tree(self, name, test=None, check=None, test_name="plain-diff.test.mjs"):
        """A scratch tree: mod-tests.sh, one mod test file (passing by default), and mods/plain-diff/check.mjs if `check` is given."""
        tree = os.path.join(self.run_dir, name)
        tracked_tree.copy_tracked(tree, ".github/scripts")
        plain = os.path.join(tree, "mods", "plain-diff")
        os.makedirs(plain)
        with open(os.path.join(plain, test_name), "w") as f:
            f.write(test or self.node_script(0))
        if check is not None:
            with open(os.path.join(plain, "check.mjs"), "w") as f:
                f.write(check)
        return tree

    def run_phase(self, tree):
        """The mods phase of the copied script, run from `tree`, which holds every file the phase can see."""
        return subprocess.run([BASH, os.path.join(tree, ".github", "scripts", "mod-tests.sh"), "mods"],
                              cwd=tree, capture_output=True, text=True)

    def listing(self, tree):
        """The .mjs files under mods/ in the order find lists them. The mod phase lists a subset of these in the same order."""
        # Through bash, as mod-tests.sh runs find: on Windows a bare `find` is System32's find.exe, which exits 2.
        r = subprocess.run([BASH, "-c", 'find mods -type f -name "*.mjs"'], cwd=tree, capture_output=True, text=True, check=True)
        return r.stdout.split()

    def tree_listing_check(self, name, check_last):
        """A scratch tree with one passing test file and the red check, listed last (check_last) or first."""
        for i, test_name in enumerate(self.TEST_NAMES):
            tree = self.make_tree(f"{name}-{i}", check=self.node_script(1, self.SENTINEL), test_name=test_name)
            listed = self.listing(tree)
            if len(listed) == 2 and listed[-1].endswith("check.mjs") == check_last:
                return tree
        self.fail(f"no candidate test name lists check.mjs {'last' if check_last else 'first'} on this filesystem")

    # Scope first: the phase ran at all. The asserts after it say what the phase did with the check file. Both orders run,
    # because a phase that takes only the last file's exit code hides a red check listed before a passing file.
    def test_a_red_check_script_fails_the_mod_phase_in_either_order(self):
        for check_last in (True, False):
            with self.subTest(check_last=check_last):
                r = self.run_phase(self.tree_listing_check(f"red-check-{check_last}", check_last))
                self.assertIn("mod tests:", r.stdout, "the mod phase printed no count line, so it did not run")
                # Named failure: check.mjs never runs, because the phase globs *.test.mjs only.
                self.assertIn(self.SENTINEL, r.stdout + r.stderr, "mods/plain-diff/check.mjs did not run: the mod phase skips it")
                self.assertNotEqual(r.returncode, 0, "mods/plain-diff/check.mjs failed, and the mod phase still exited 0")

    # Green control: a passing check file leaves the phase green, so the fix cannot turn it red.
    def test_a_green_check_script_leaves_the_mod_phase_green(self):
        r = self.run_phase(self.make_tree("green-check", check=self.node_script(0, self.SENTINEL)))
        self.assertIn("mod tests:", r.stdout, "the mod phase printed no count line, so it did not run")
        self.assertEqual(r.returncode, 0, f"a passing mods/plain-diff/check.mjs turned the mod phase red:\n{r.stdout}{r.stderr}")

    # Green control: a red *.test.mjs already fails the phase.
    def test_a_red_test_file_fails_the_mod_phase(self):
        r = self.run_phase(self.make_tree("red-test", test=self.node_script(1)))
        self.assertIn("mod tests:", r.stdout, "the mod phase printed no count line, so it did not run")
        self.assertNotEqual(r.returncode, 0, "a red *.test.mjs passed the mod phase")


# The four pull-request lint steps of the `checks` job. Each runs on a pull request only when ci-scope.sh sets its flag, so a
# lint runs only when a file it reads changed. The flags stay out of ALL, as DERIVED_FLAGS does, so the exact-set cases
# above stay about the base flags.
LINT_FLAGS = ("lint_red_run", "lint_plan_refuter", "lint_ruling_kind", "lint_comment_narration")
LINT_STEPS = {  # flag -> the `name:` of each step it controls in checks.yml
    "lint_red_run": ("Red-run trailer", "Kept growth suite"),
    "lint_plan_refuter": ("Plan refuter line",),
    "lint_ruling_kind": ("Ruling kind check",),
    "lint_comment_narration": ("Comment narration check", "Copied lists check", "Time-pinned new-finding check"),
}
LINT_EXTRA = {  # step -> the condition it adds to its flag and pull request: a suite also skips a records-only change
    "Kept growth suite": {"needs.scope.outputs.records_only_skip != 'true'"},
}


@unittest.skipUnless(BASH, "bash not on PATH")
class LintStepScope(unittest.TestCase):
    """Each lint flag is set by the paths its lint reads. A docs-only change sets none of the four. Fail-safe: a push, a
    schedule, a dispatch, an unreadable or empty diff, an unmapped path, and a change to the scope script or the workflow
    set all four on."""

    def lint_on(self, got, why):
        """-> the set of lint flags that are true. A flag that ci-scope.sh writes no line for fails here, by name."""
        for n in LINT_FLAGS:
            self.assertIn(n, got, f"{why}: ci-scope.sh writes no {n} line: {got}")
        return {n for n in LINT_FLAGS if got[n] == "true"}

    def test_docs_only_change_sets_all_four_lint_flags_off(self):
        for p in ("docs/notes.md", "README.md"):
            with self.subTest(path=p):
                self.assertEqual(self.lint_on(run([p]), p), set())

    def test_decision_record_sets_only_the_ruling_kind_lint(self):
        self.assertEqual(self.lint_on(run(["docs/decisions/x.md"]), "docs/decisions/x.md"), {"lint_ruling_kind"})

    def test_plan_record_sets_only_the_plan_refuter_lint(self):
        for p in ("docs/plans/x.md", "docs/plans/sub/x.md"):
            with self.subTest(path=p):
                self.assertEqual(self.lint_on(run([p]), p), {"lint_plan_refuter"})

    def test_each_lint_script_sets_its_own_flag(self):
        # A non-.md path sets lint_red_run and lint_comment_narration, since the red-run check and the narration check read
        # every non-.md file. Each script also sets the flag of its own lint.
        rows = (
            ("lint/check_red_run.py", {"lint_red_run", "lint_comment_narration"}),
            ("lint/check_plan_refuter.py", {"lint_red_run", "lint_comment_narration", "lint_plan_refuter"}),
            ("lint/check_ruling_kind.py", {"lint_red_run", "lint_comment_narration", "lint_ruling_kind"}),
            ("lint/check_comment_narration.py", {"lint_red_run", "lint_comment_narration"}),
        )
        for path, want in rows:
            with self.subTest(path=path):
                self.assertEqual(self.lint_on(run([path]), path), want)

    def test_hooks_change_sets_comment_narration_and_red_run_only(self):
        self.assertEqual(self.lint_on(run(["hooks/foo.py"]), "hooks/foo.py"), {"lint_red_run", "lint_comment_narration"})

    def test_lint_input_paths_set_the_flags_of_the_lints_that_read_them(self):
        rows = (
            ("CLAUDE.md", {"lint_ruling_kind"}),
            ("output-styles/shiv-stylisms.md", {"lint_ruling_kind"}),
            ("hooks/guard_core.py", {"lint_red_run", "lint_comment_narration", "lint_plan_refuter"}),
            ("lint/test_check_red_run.py", {"lint_red_run", "lint_comment_narration"}),
            ("lint/comment_scan.mjs", {"lint_red_run", "lint_comment_narration"}),
            ("lint/code_check_standard.json", {"lint_red_run", "lint_comment_narration"}),
            ("lint/layout.py", {"lint_red_run", "lint_comment_narration", "lint_plan_refuter", "lint_ruling_kind"}),
            ("lint/layout.json", {"lint_red_run", "lint_comment_narration", "lint_plan_refuter", "lint_ruling_kind"}),
        )
        for path, want in rows:
            with self.subTest(path=path):
                self.assertEqual(self.lint_on(run([path]), path), want)

    def test_md_under_a_test_folder_sets_red_run_only(self):
        for p in ("tests/notes.md", "test/notes.md", "__tests__/notes.md", "Tests/notes.md", "skills/x/tests/fixture.md"):
            with self.subTest(path=p):
                self.assertEqual(self.lint_on(run([p]), p), {"lint_red_run"})
        # Control: a file whose name starts with `tests` sits in no test folder, so it is docs.
        self.assertEqual(self.lint_on(run(["docs/tests-notes.md"]), "docs/tests-notes.md"), set())

    def test_full_size_docs_diff_sets_the_union_of_its_paths(self):
        paths = [f"docs/notes/{i}.md" for i in range(60)] + ["docs/decisions/x.md", "docs/plans/y.md", "tests/z.md"]
        self.assertEqual(self.lint_on(run(paths), "a 63-file docs diff"),
                         {"lint_red_run", "lint_plan_refuter", "lint_ruling_kind"})

    def test_unreadable_diff_sets_all_four_on(self):
        for base in ("0" * 40, ""):
            with self.subTest(base=base):
                self.assertEqual(self.lint_on(run(["docs/notes.md"], base=base), f"base {base!r}"), set(LINT_FLAGS))

    def test_empty_diff_sets_all_four_on(self):
        self.assertEqual(self.lint_on(run([]), "an empty diff"), set(LINT_FLAGS))

    def test_push_schedule_and_dispatch_set_all_four_on(self):
        for ev in ("push", "schedule", "workflow_dispatch"):
            with self.subTest(event=ev):
                self.assertEqual(self.lint_on(run(["docs/notes.md"], event=ev), ev), set(LINT_FLAGS))

    def test_unmapped_path_sets_all_four_on(self):
        self.assertEqual(self.lint_on(run(["zz-unmapped/blob.bin"]), "zz-unmapped/blob.bin"), set(LINT_FLAGS))

    def test_scope_script_or_workflow_change_sets_all_four_on(self):
        for p in (".github/scripts/ci-scope.sh", ".github/workflows/checks.yml"):
            with self.subTest(path=p):
                self.assertEqual(self.lint_on(run([p]), p), set(LINT_FLAGS))


def conjuncts(value):
    """The `&&` parts of one `${{ ... }}` expression, each stripped of its grouping parentheses, as a set. None when the value is no such expression."""
    m = re.fullmatch(r"\$\{\{(.*)\}\}", value or "")
    return None if m is None else {part.strip().strip("()").strip() for part in m.group(1).split("&&")}


def if_without_suites_term(value):
    """The `${{ ... }}` value with the suites term a suite step ends in taken off (split.drop_suites_term, the one home of that read).
    The term is a suite's own scope, which test_checks_step_scope.py checks, so the flag and pull-request conjuncts compare without it.
    A value with no term comes back as it is. A value that is only the term comes back as it is too, so its flag is missing and the
    comparison fails."""
    m = re.fullmatch(r"\$\{\{(.*)\}\}", value or "")
    if m is None:
        return value
    expr = split.drop_suites_term(m.group(1).strip())
    return value if expr is None else f"${{{{ {expr} }}}}"


class LintStepWorkflow(unittest.TestCase):
    """checks.yml: each pull-request lint step names its scope flag with the pull-request condition, the scope job declares
    each flag, and the Silent undo check, which reads every merge, keeps the pull-request condition alone."""

    def setUp(self):
        path, why = job_workflow(os.path.join(HERE, ".."), "checks")
        if why:
            self.fail(why)
        with open(path, encoding="utf-8") as f:
            self.text = f.read()
        self.checks = job_block(self.text, "checks")
        self.scope = job_block(self.text, "scope")

    def step_if(self, name):
        """The `if:` of the lint family's step named `name` (merge.lintJobs: checks and the jobs it names), without its keep-running
        guard (split.keep_running_off). A missing step, or a step with no if:, fails by name."""
        self.assertIsNotNone(self.checks, "checks.yml has no checks job")
        for job in split.LINT_FAMILY:
            for s in step_blocks(job_block(self.text, job) or ""):
                if step_key(s, "name") == name:
                    raw = step_key(s, "if")
                    self.assertIsNotNone(raw, f"the step {name!r} has no if:")
                    return split.keep_running_off(raw)
        self.fail(f"no job of the lint family {list(split.LINT_FAMILY)} has a step named {name!r}")

    def test_each_lint_step_names_its_flag_and_the_pull_request_condition(self):
        for flag, names in LINT_STEPS.items():
            for name in names:
                with self.subTest(step=name):
                    raw = self.step_if(name)
                    want = {f"needs.scope.outputs.{flag} == 'true'", "github.event_name == 'pull_request'"} | LINT_EXTRA.get(name, set())
                    self.assertEqual(conjuncts(if_without_suites_term(raw)), want,
                                     f"{name} must run on {flag} and on a pull request; its if: is {raw!r}")

    def test_the_scope_job_declares_each_lint_flag(self):
        self.assertIsNotNone(self.scope, "checks.yml has no scope job")
        declared = dict(re.findall(r"^      (\w+): \$\{\{ steps\.scope\.outputs\.(\w+) \}\}[ \t]*$", self.scope, re.M))
        for flag in LINT_FLAGS:
            with self.subTest(flag=flag):
                self.assertEqual(declared.get(flag), flag, f"the scope job does not declare {flag} from steps.scope.outputs")

    def test_the_pending_red_run_step_follows_the_red_run_trailer_step(self):
        """The CI proof of a `Red-run: ci-pending` line (decision red-run-trailer-on-test-commits): the step sits right after
        "Red-run trailer" in job checks, with its `if:` and its BASE_REF, runs the script, and takes no token."""
        self.assertIsNotNone(self.checks, "checks.yml has no checks job")
        steps = step_blocks(self.checks)
        names = [step_key(s, "name") for s in steps]
        self.assertIn("Pending red run check", names, "job checks has no step that runs the pending red runs")
        at = names.index("Pending red run check")
        self.assertEqual(names[at - 1], "Red-run trailer", "the step does not sit right after Red-run trailer")
        step, before = steps[at], steps[at - 1]
        self.assertEqual(step_key(step, "if"), step_key(before, "if"), "the step's if: differs from Red-run trailer's")
        self.assertIn("BASE_REF: ${{ github.base_ref }}", step, "the step sets no BASE_REF")
        self.assertEqual(step_key(step, "run"), 'python3 .github/scripts/pending-red-runs.py --base "origin/$BASE_REF"')
        self.assertNotRegex(step, r"(?i)token|secrets\.", "the step runs the lane's test files, so it takes no token")

    def test_a_change_to_the_pending_red_run_script_picks_its_suite(self):
        script, suite = ".github/scripts/pending-red-runs.py", "lint/test_check_red_run.py"
        got = run([script], event="pull_request", draft=True, existing=[script, suite], base_texts={suite: 'SCRIPT = "%s"\n' % script})
        self.assertNotEqual(got.get("suites"), "all", "the script has no row in ci-scope.sh, so its change runs every suite")
        self.assertIn(" %s " % suite, got.get("suites", ""), f"a change to the script does not pick its suite: {got}")
        self.assertEqual(got.get("lint_red_run"), "true", f"the suite's step needs lint_red_run: {got}")

    def test_the_silent_undo_check_stays_on_the_pull_request_condition_only(self):
        raw = self.step_if("Silent undo check")
        self.assertEqual(conjuncts(raw), {"github.event_name == 'pull_request'"}, f"the Silent undo check's if: is {raw!r}")


# The doc groups. ci-scope.sh sets one doc_<group> flag per group, and a docs-only step's scope condition reads the flags of the
# groups it reads (lint/test_checks_step_scope.py DOC_STEPS). The flags are not job flags: no doc flag turns a job on.
DOC_GROUPS = ("decisions", "rules", "skills", "agents", "glossary", "map", "other", "any")
DOC_FLAGS = ["doc_" + g for g in DOC_GROUPS]
# Each docs-only path with the groups it sets. Explicit, so the script is checked against this table, not against doc_groups.
DOC_CASES = [
    ("docs/decisions/x.md", {"decisions", "any"}),
    ("docs/decisions/sub/x.md", {"decisions", "any"}),  # a nested path: bash's `*` matches `/`, so the arm still holds
    ("skills/foo/SKILL.md", {"skills", "any"}),
    ("skills/a/b/c.md", {"skills", "any"}),
    ("agents/x.md", {"agents", "any"}),
    ("agents/x/y.md", {"any"}),  # the empty agents/*/*.md arm: deleted, it falls to agents/*.md and sets doc_agents
    ("CLAUDE.md", {"rules", "any"}),
    (".claude/CLAUDE.md", {"rules", "any"}),
    (".claude/rules/x.md", {"any"}),  # no group arm names it: `any` only
    ("AGENTS.md", {"any"}),  # no group arm names it: `any` only
    ("output-styles/shiv-stylisms.md", {"rules", "any"}),
    ("GLOSSARY.md", {"glossary", "any"}),
    ("README.md", {"glossary", "any"}),
    ("docs/map/x.md", {"map", "any"}),
    ("docs/debts/x.md", {"other", "any"}),
    ("docs/notes.md", {"other", "any"}),
    ("mods/x/README.md", {"other", "any"}),
    ("mods/x/y/README.md", {"any"}),  # the empty mods/*/*/*.md arm: deleted, it falls to mods/*/README.md and sets doc_other
    ("unlisted/x.md", {"any"}),
]


def doc_groups(path):
    """The doc groups a path sets, by the rules of ci-scope.sh: every .md is in `any`, and a path in no other group sets `any` only.
    Read by lint/test_checks_step_scope.py to check the names a step's entry reads against the flags its `if:` reads."""
    if not path.endswith(".md"):
        return set()
    g = {"any"}
    if path.startswith("docs/decisions/"):
        g.add("decisions")
    elif path in ("CLAUDE.md", ".claude/CLAUDE.md") or path.startswith("output-styles/"):
        g.add("rules")
    elif path.startswith("skills/"):
        g.add("skills")
    elif path.startswith("agents/") and "/" not in path[len("agents/"):]:
        g.add("agents")
    elif path in ("GLOSSARY.md", "README.md"):
        g.add("glossary")
    elif path.startswith("docs/map/"):
        g.add("map")
    elif path.startswith("docs/") or (path.startswith("mods/") and path.count("/") == 2 and path.endswith("/README.md")):
        g.add("other")
    return g


@unittest.skipUnless(BASH, "bash not on PATH")
class DocGroups(unittest.TestCase):
    """The doc_* flags: each exists, is true for its paths and false for the others, and leaves `code` and every job flag alone.
    Each case is an edit to a tracked file (existing), so a new file under a landed dir (agents/, skills/) sets code by its own rule."""

    def assertDocFlags(self, got, want, path):
        for f in DOC_FLAGS:
            self.assertIn(f, got, f"output {f} missing for {path}: {got}")
        for g in DOC_GROUPS:
            self.assertEqual(got["doc_" + g], "true" if g in want else "false", f"doc_{g} for {path}: {got}")

    def assertJobFlagsOff(self, got, path, ignore=()):
        for n in ALL:
            self.assertIn(n, got, f"output {n} missing for {path}: {got}")
            if n not in ignore:
                self.assertEqual(got[n], "false", f"{n} set by {path}: {got}")

    def assertDocFlagsOn(self, got, what):
        for f in DOC_FLAGS:
            self.assertIn(f, got, f"output {f} missing for {what}: {got}")
            self.assertEqual(got[f], "true", f"{f} for {what}: {got}")

    def test_each_doc_flag_is_true_for_its_paths_and_false_for_the_rest(self):
        for path, want in DOC_CASES:
            with self.subTest(path=path):
                self.assertDocFlags(run([path], existing=[path]), want, path)

    def test_a_decision_doc_sets_doc_decisions_and_doc_any_only(self):
        got = run(["docs/decisions/x.md"], existing=["docs/decisions/x.md"])
        self.assertDocFlags(got, {"decisions", "any"}, "docs/decisions/x.md")

    def test_a_docs_notes_change_sets_doc_other_and_doc_any_only(self):
        got = run(["docs/notes.md"], existing=["docs/notes.md"])
        self.assertDocFlags(got, {"other", "any"}, "docs/notes.md")

    # A move keeps the content, so git reads it as a rename. --no-renames lists the old path, which sets doc_decisions; the new
    # path sets only doc_any. Named failure: a diff that shows only the new name of a move sets no doc_decisions.
    def test_a_move_out_of_docs_decisions_sets_doc_decisions_through_the_old_path(self):
        path = "docs/decisions/x.md"
        got = run([], moves={path: "unlisted/moved.md"})  # no `paths`: the moved file keeps its content
        self.assertDocFlags(got, {"decisions", "any"}, f"{path} moved to unlisted/moved.md")
        self.assertJobFlagsOff(got, f"{path} moved to unlisted/moved.md")

    # Named failure: a diff that drops deleted files (--diff-filter) sets no doc flag for a decision doc that is removed.
    def test_a_delete_of_a_decision_doc_sets_doc_decisions(self):
        path = "docs/decisions/x.md"
        got = run([], moves={path: None})
        self.assertDocFlags(got, {"decisions", "any"}, f"deleted {path}")
        self.assertJobFlagsOff(got, f"deleted {path}")

    # Control, the fail-safe: the doc arms match a lower-case .md only. An upper-case .MD name falls to the catch-all arm, so every
    # flag is on. That is a false alarm, never a skipped step. It is not a DOC_CASES row: that loop expects a docs-only change.
    def test_an_upper_case_md_name_takes_the_fail_safe_arm(self):
        path = "docs/decisions/x.MD"
        got = run([path], existing=[path])
        self.assertDocFlags(got, set(DOC_GROUPS), path)
        for n in ALL:
            self.assertEqual(got.get(n), "true", f"{n} is off for {path}, so the catch-all arm no longer covers it: {got}")

    def test_a_new_decision_doc_sets_its_flags_and_no_job_flag(self):
        # docs/decisions is in no landed dir, so a new file there sets nothing but its doc flags.
        got = run(["docs/decisions/new.md"])
        self.assertDocFlags(got, {"decisions", "any"}, "docs/decisions/new.md")
        self.assertJobFlagsOff(got, "docs/decisions/new.md")

    def test_every_doc_flag_is_true_on_push_schedule_and_dispatch(self):
        for ev in ("push", "schedule", "workflow_dispatch"):
            with self.subTest(event=ev):
                self.assertDocFlagsOn(run(["docs/decisions/x.md"], event=ev), f"event {ev}")

    def test_every_doc_flag_is_true_on_an_unreadable_diff(self):
        for base in ("0" * 40, ""):
            with self.subTest(base=base):
                self.assertDocFlagsOn(run(["docs/decisions/x.md"], base=base), "an unreadable diff")

    def test_every_doc_flag_is_true_when_the_scope_script_or_the_workflow_changes(self):
        for p in (".github/scripts/ci-scope.sh", ".github/workflows/checks.yml"):
            with self.subTest(path=p):
                self.assertDocFlagsOn(run([p]), p)

    def test_a_docs_only_change_leaves_code_false_whatever_its_doc_flags(self):
        for path, _ in DOC_CASES:
            with self.subTest(path=path):
                got = run([path], existing=[path])
                self.assertIn("code", got, got)
                self.assertEqual(got["code"], "false", f"{path} set code: {got}")
        # Control: a code change still sets code, so the check above can fail.
        self.assertEqual(run(["hooks/guard.py"])["code"], "true")

    def test_a_docs_only_change_turns_no_job_or_suite_flag_on(self):
        for path in ("docs/decisions/x.md", "docs/notes.md"):
            with self.subTest(path=path):
                self.assertJobFlagsOff(run([path], existing=[path]), path)
        # Named failure: an added docs/ path on a queue run or a draft pull request. The selector picks a suite for an added file (the real
        # selector picks every suite that reads ci-scope.sh, and the deriver derives nothing for that set), so a stub picks hooks/test_lease.py,
        # whose step the deriver turns `code` on for. ci-scope.sh runs no deriver for a docs/ diff, so `code` stays off.
        lease = successor_tree("docs_pick_lease", "print('hooks/test_lease.py')\n")
        for event, mode in (("merge_group", {}), ("pull_request", {"draft": True})):
            with self.subTest(event=event, added=True):
                got = run(["docs/decisions/x.md"], event=event, base="auto", script=lease, **mode)
                self.assertIn(" hooks/test_lease.py ", got.get("suites", ""), f"precondition: the stub picks the suite for an added file: {got}")
                self.assertJobFlagsOff(got, "an added docs/ path")

    # Empty state: a diff with no paths reads as unreadable, so every doc flag is on (the fail-safe).
    def test_an_empty_diff_sets_every_doc_flag(self):
        self.assertDocFlagsOn(run([]), "an empty diff")

    # Full size: a diff of many docs files sets the union of their groups and no job flag. The three rule and agent files are
    # edits (existing), since a new file under agents/ sets code by its own rule.
    def test_a_full_size_docs_diff_sets_the_union_of_its_groups(self):
        existing = ["agents/x.md", "CLAUDE.md", "docs/decisions/x.md"]
        paths = [f"docs/notes/{i}.md" for i in range(60)] + existing
        got = run(paths, existing=existing)
        self.assertDocFlags(got, {"other", "decisions", "rules", "agents", "any"}, "a 63-file docs diff")
        # agents/x.md is a top-level agents file the guard suite reads, so `guard` is on; no other job flag is.
        self.assertEqual(got["guard"], "true", f"guard for a 63-file docs diff with agents/x.md: {got}")
        self.assertJobFlagsOff(got, "a 63-file docs diff", ignore=("guard",))


@unittest.skipUnless(BASH, "bash not on PATH")
class MutationReport(unittest.TestCase):
    """The mutation_report output: on a pull request only from a `batch-` branch, on a push, a schedule and a merge queue run."""

    # Named failure: the mutation-report job starts on every pull request, or on none, not only the batch ones, or its steps stay off
    # in the merge queue, so no run replays the known defects before a merge.
    def test_only_a_batch_pull_request_turns_it_on_and_a_push_always_does(self):
        feature = run(["README.md"], head_ref="feature-x")
        self.assertIn("mutation_report", feature, feature)
        self.assertEqual(feature["mutation_report"], "false", f"a pull request from feature-x: {feature}")
        batch = run(["README.md"], head_ref="batch-11")
        self.assertEqual(batch["mutation_report"], "true", f"a pull request from batch-11: {batch}")
        push = run(["README.md"], event="push")
        self.assertEqual(push["mutation_report"], "true", f"a push: {push}")
        merge = run(["README.md"], event="merge_group", base="")
        self.assertEqual(merge["mutation_report"], "true", f"a merge queue run replays no known defect: {merge}")
        draft = run(["README.md"], head_ref="feature-x", draft=True)
        self.assertEqual(draft["mutation_report"], "false", f"a draft from feature-x: {draft}")
        queued = run(["README.md"], head_ref="feature-x", rules=QUEUE_RULES)
        self.assertEqual(queued["pr_full"], "false", f"the fixture: the base has no queue rule: {queued}")
        self.assertEqual(queued["mutation_report"], "false", f"a ready pull request on a queued base: {queued}")


# The guard-inputs gate. The daily runs the Windows guard shards (checks-windows-guard and its -2 to -n copies) when a diff touches a guard
# input, and a ready pull_request runs the guard Windows slice instead (owner, 21:19 CST Nov 24 2026). The gate is windows_guard in ci-scope.sh, read from .github/guard-inputs.txt. The gate is read from checks.yml's own step condition, so each
# case states what the workflow does with the scope outputs, not the value of one output. Cost: parses checks.yml once per call.
GUARD_SHARDS = split.WINDOWS_GUARD_JOBS  # the family's count, one home: SHARD_COUNTS in lint/test_windows_split.py
# Flags the old script sets true for SNAPSHOT_DIFFS, each run() with its default arguments. windows_guard is left out of the
# comparison: it is the one output the gate adds. Recorded on the script before the gate existed. The SKILL.md row also holds `guard` and
# `checks_guard`, which the guard-read rules added later (decision guard-reads-turn-guard-on).
SNAPSHOT_DIFFS = [
    (["docs/x.md"], {}, ["doc_any", "doc_other"]),
    (["README.md"], {}, ["doc_any", "doc_glossary"]),
    (["lib/delta.py"], {"green": ["hooks/guard.py", "lib/delta.py"], "contents": {"lib/delta.py": "X = 1  # new\n"}, "green_contents": {"lib/delta.py": "X = 1  # old\n"}},
     ["doc_agents", "doc_any", "doc_decisions", "doc_glossary", "doc_map", "doc_other", "doc_rules", "doc_skills",  # the whole PR diff holds a guard file
      "lint_comment_narration", "lint_plan_refuter", "lint_red_run", "lint_ruling_kind", "records_only_skip", "skip_comment_delta"]),
    (["hooks/guard.py"], {}, ["checks_guard", "checks_macos", "checks_windows", "checks_windows_rest", "checks_windows_rest_2",
                              "checks_windows_sweep", "code", "guard", "lint_comment_narration", "lint_plan_refuter",
                              "lint_red_run", "shell_macos", "shoot", "sweep"]),
    (["lint/test_x.py"], {}, ["checks_guard", "checks_windows", "code", "guard", "lint_comment_narration", "lint_red_run",
                              "shell_macos"]),
    (["install.ps1"], {}, ["code", "lint_comment_narration", "lint_red_run", "pointer_windows"]),
    (["settings.json"], {}, ["checks_guard", "checks_macos", "checks_windows", "checks_windows_merge", "checks_windows_rest",
                             "checks_windows_rest_2", "checks_windows_sweep", "code", "guard", "lint_comment_narration",
                             "lint_red_run", "sweep"]),
    (["merge/merge.py"], {}, ["checks_guard", "checks_macos", "checks_windows", "checks_windows_merge", "code", "guard",
                              "lint_comment_narration", "lint_red_run"]),
    # agents/*.md: the guard suite reads every top-level agents file (hooks/guard.py role_agent_keys lists the folder), so an edit sets
    # `guard` and `checks_guard` too. agents/x/y.md is nested, which the guard never lists, so it sets no guard. The rows hold the flags
    # the guard-read rule sets (decision guard-reads-turn-guard-on), as the SKILL.md row does.
    (["agents/x.md"], {"existing": ["agents/x.md"]}, ["checks_guard", "doc_agents", "doc_any", "guard"]),
    (["agents/x/y.md"], {"existing": ["agents/x/y.md"]}, ["doc_any"]),
    (["agents/builder.md"], {"existing": ["agents/builder.md"]}, ["checks_guard", "doc_agents", "doc_any", "guard"]),
    # a decision record the guard suite does not read.
    (["docs/decisions/session-tiers.md"], {"existing": ["docs/decisions/session-tiers.md"]},
     ["doc_any", "doc_decisions", "lint_ruling_kind"]),
    # guard, checks_guard: the guard suite reads this file (decision guard-reads-turn-guard-on). A prose edit sets no code, and the fixture
    # shards need code and guard, so this file sets checks_guard itself.
    (["skills/impeccable/SKILL.md"], {"existing": ["skills/impeccable/SKILL.md"]},
     ["doc_any", "doc_skills", "guard", "checks_guard"]),
]


def guard_shards_run(got, event="pull_request"):
    """-> {job: bool}: whether each Windows guard shard's full-suite step runs for the outputs `got` (run()'s dict) on `event`.
    Only the step's own `if:` is read. The job-level if keys on the event alone, so it does not carry the gate. Each shard must
    hold exactly one full guard step: a renamed job or step fails here, and never reads as a shard that is off."""
    jobs = split.windows_jobs(open(split.CHECKS, encoding="utf-8").read())
    out = {}
    for name in GUARD_SHARDS:
        steps = [st for st in jobs.get(name, {"steps": []})["steps"] if split.key(st) == split.GUARD_CMD]
        assert len(steps) == 1, f"{name} holds {len(steps)} full guard steps, want 1"
        out[name] = steps[0].get("if") is None or split.eval_with(steps[0]["if"], event, got)
    return out


def guard_job_starts(name, got, event):
    """-> bool: whether job `name`'s own job-level if: lets it start for `event`, with run()'s dict `got`. A job with no if: starts."""
    with open(split.CHECKS, encoding="utf-8") as f:
        job = split.windows_jobs(f.read())[name]
    return job["if"] is None or split.eval_with(job["if"], event, got)


def guard_full_starts(got, event):
    """-> {job: bool}: whether each Windows guard shard's full step starts for `event`, its job-level if and its step's own if both read.
    guard_shards_run reads only the step. The Nov 24 cut (owner, 21:19 CST Nov 24 2026) gates the shards at the job level on a ready pull_request."""
    steps = guard_shards_run(got, event)
    return {name: steps[name] and guard_job_starts(name, got, event) for name in GUARD_SHARDS}


def guard_slice_runs(got):
    """-> bool: whether checks-windows-guard's Windows slice step (split.GUARD_SLICE) runs on a ready pull_request for `got`. The slice is
    the one guard step a ready pull_request runs, and windows_guard gates it. Exactly one slice step must exist, or the case fails by name."""
    with open(split.CHECKS, encoding="utf-8") as f:
        jobs = split.windows_jobs(f.read())
    steps = [st for st in jobs[split.GUARD_JOB]["steps"] if split.key(st) == split.GUARD_SLICE]
    assert len(steps) == 1, f"{split.GUARD_JOB} holds {len(steps)} Windows slice steps, want 1"
    return steps[0].get("if") is None or split.eval_with(steps[0]["if"], "pull_request", got)


@unittest.skipUnless(BASH, "bash not on PATH")
class WindowsGuardShards(unittest.TestCase):
    """The guard-inputs gate. The daily (a schedule) runs every guard shard when a diff touches a guard input. A ready pull_request starts
    none of the shards and runs the guard Windows slice in their place, gated the same way (owner, 21:19 CST Nov 24 2026)."""

    def assert_daily_and_ready_pull_request(self, paths, **kw):
        """The daily runs every guard full step for the diff `paths`, and a ready pull_request starts none of them. The guard slice runs on
        that ready pull_request. Named failure: a guard shard or a full guard step starts on a ready pull_request, or the daily leaves one off."""
        daily = run(paths, event="schedule", **kw)
        self.assertEqual(set(guard_full_starts(daily, "schedule").values()), {True},
                         f"the daily run leaves a guard shard off for {paths}: {daily}")
        ready = run(paths, **kw)
        started = guard_full_starts(ready, "pull_request")
        self.assertEqual(set(started.values()), {False}, f"a ready pull_request starts a guard full step for {paths}: {started}")
        self.assertTrue(guard_slice_runs(ready), f"the guard Windows slice is off on a ready pull_request for {paths}: {ready}")

    # Named failure (Nov 24 cut): a guard input leaves a guard shard off on the daily, or starts one on a ready pull_request. The two
    # .md cases are modified files: a new file under a landed dir turns code on whatever its type.
    def test_each_guard_input_runs_the_guard_shards_on_the_daily_and_not_on_a_ready_pull_request(self):
        cases = [
            (["hooks/guard.py"], {}),
            (["hooks/probe_new.py"], {}),
            (["agents/builder.md"], {"existing": ["agents/builder.md"]}),
            (["docs/decisions/agent-model-cap.md"], {"existing": ["docs/decisions/agent-model-cap.md"]}),
            (["skills/impeccable/SKILL.md"], {"existing": ["skills/impeccable/SKILL.md"]}),
            (["settings.json"], {}),
            (["tests/guard/s00442-misc.py"], {}),
            ([".github/guard-inputs.txt"], {}),
            ([".github/scripts/ci-scope.sh"], {}),
            ([".github/workflows/checks.yml"], {}),
        ]
        for paths, kw in cases:
            with self.subTest(paths=paths, kw=kw):
                self.assert_daily_and_ready_pull_request(paths, **kw)

    # Named failure: a diff with no guard input runs the guard shards anyway, so every code change pays for the guard suite.
    def test_a_diff_with_no_guard_input_keeps_the_guard_shards_off(self):
        for paths in (["actions/stamp/stamp.mjs"], ["githooks/main-ref/hook.sh"], ["install.ps1"], ["unlisted/new-file.txt"]):
            with self.subTest(paths=paths):
                shards = guard_shards_run(run(paths))
                self.assertEqual(set(shards.values()), {False}, f"a guard shard runs for {paths}, which names no guard input: {shards}")

    def test_a_docs_only_diff_keeps_the_guard_shards_off(self):
        for paths in (["docs/x.md"], ["README.md"], ["docs/plans/p.md"]):
            with self.subTest(paths=paths):
                shards = guard_shards_run(run(paths))
                self.assertEqual(set(shards.values()), {False}, f"a guard shard runs for the docs-only diff {paths}: {shards}")

    # The case table's fail-safe arm names these two all-on, but the windows_guard pass reads only the three gate paths it
    # names itself. Named failure: a change to the attributes file or the green-head reader leaves the guard shards off.
    def test_a_gitattributes_or_green_head_change_turns_the_guard_shards_on(self):
        for paths in ([".gitattributes"], [".github/scripts/green-head.sh"], ["actions/queue-scope/queue-scope.sh"]):
            with self.subTest(paths=paths):
                self.assert_daily_and_ready_pull_request(paths)

    # git quotes a name with non-ASCII bytes unless -z is given, so `"hooks/caf\303\251.py"` must still match hooks/*.
    # Named failure: a path with a non-ASCII name matches no glob, so the guard shards stay off for a guard input.
    def test_a_non_ascii_guard_input_name_turns_the_guard_shards_on(self):
        self.assert_daily_and_ready_pull_request(["hooks/café.py"])

    # An added file under a landed dir turns the shards on. The landed-dir pass reads the added names newline-separated, so git's
    # quoted non-ASCII name matches no landed dir. The ASCII file is the control; the two runs must differ on windows_guard alone.
    # Named failure: a non-ASCII file added under bin/ leaves the guard shards off.
    def test_an_added_non_ascii_file_under_a_landed_dir_turns_the_guard_shards_on(self):
        plain = run(["bin/plain.sh"])
        cafe = run(["bin/café.sh"])
        with self.subTest("control: the ASCII name"):
            self.assert_daily_and_ready_pull_request(["bin/plain.sh"])
        with self.subTest("windows_guard for the non-ASCII name"):
            self.assertEqual(cafe.get("windows_guard"), "true", f"windows_guard is off for the added bin/café.sh: {cafe}")
        with self.subTest("the other flags, against the ASCII name"):
            def without_windows_guard(got):
                return {n: v for n, v in got.items() if n != "windows_guard"}
            self.assertEqual(without_windows_guard(cafe), without_windows_guard(plain),
                             "bin/café.sh and bin/plain.sh differ on a flag other than windows_guard")

    # The gate reads the flags on push, schedule and dispatch too: those events run everything, so the shards run.
    def test_push_schedule_and_dispatch_turn_the_guard_shards_on_for_a_docs_only_diff(self):
        for event in ("push", "schedule", "workflow_dispatch"):
            with self.subTest(event=event):
                shards = guard_shards_run(run(["docs/x.md"], event=event), event=event)
                self.assertEqual(set(shards.values()), {True}, f"a guard shard is off on {event}: {shards}")

    def test_an_unreadable_diff_turns_the_guard_shards_on(self):
        self.assert_daily_and_ready_pull_request(["docs/x.md"], base="0" * 40)

    def test_an_empty_diff_turns_the_guard_shards_on(self):
        self.assert_daily_and_ready_pull_request([])

    # No list in the base: the list is unreadable. The gate fails safe, and the shards run for a docs-only diff.
    def test_an_unreadable_guard_list_turns_the_guard_shards_on(self):
        self.assert_daily_and_ready_pull_request(["docs/x.md"], guard_inputs=None)

    # A list with no glob in it (comments only) reads as empty, and the gate fails safe the same way.
    def test_an_empty_guard_list_turns_the_guard_shards_on(self):
        self.assert_daily_and_ready_pull_request(["docs/x.md"], guard_inputs="# comments only\n\n")

    # A records-only push after a green head turns every flag off, the shards with them.
    def test_a_records_only_push_turns_the_guard_shards_off(self):
        got = run([RecordsOnlyPush.DELTA], green=["hooks/guard.py", RecordsOnlyPush.DELTA], contents={RecordsOnlyPush.DELTA: RecordsOnlyPush.NEW},
                  green_contents={RecordsOnlyPush.DELTA: RecordsOnlyPush.OLD})
        self.assertEqual(got.get("records_only_skip"), "true", f"the records-only shortcut did not apply: {got}")
        shards = guard_shards_run(got)
        self.assertEqual(set(shards.values()), {False}, f"a guard shard runs after a records-only push: {shards}")

    # The gate adds outputs and changes no other: each sample diff keeps the flags the pre-gate script set. The records-only short run
    # (RecordsOnlyShortRun) and the fast-PR flag are those outputs, so neither is a test flag and both stay out of the set. The fast-PR
    # flag is asserted on its own: these samples run on a base with no merge queue (run()'s default rules), so it reads "true".
    # install_pr is the other flag this PR adds: with_install_pr derives it from `code`, the ready pull_request rule the script runs.
    def test_every_other_flag_keeps_its_value_for_the_sample_diffs(self):
        for paths, kw, want in SNAPSHOT_DIFFS:
            with self.subTest(paths=paths, kw=kw):
                got = run(paths, **kw)
                self.assertEqual(got.get(PR_FULL), "true", f"the fast-PR flag is not true off a queue base for {paths}: {got}")
                have = sorted(n for n, v in got.items() if v == "true" and n not in ("windows_guard", split.SHORT_RUN_OUTPUT, PR_FULL))
                self.assertEqual(have, with_install_pr(want), f"a flag changed for {paths}: {got}")


# The merge and rest shards read the flags below. Each named path sets the merge or the rest flag, the one whose shard runs the suite
# that path loads, and a docs-only diff sets neither. Controls: green on the old script.
class WindowsMergeAndRestFlags(unittest.TestCase):
    NAMED_PATHS = ("merge/merge.py", "hooks/guard.py", "bin/merge", ".github/workflows/checks.yml", ".github/scripts/ci-scope.sh")

    def test_a_docs_only_diff_sets_neither_the_merge_nor_the_rest_flag(self):
        for paths in (["docs/notes/n.md"], ["README.md", "docs/map/x.md"]):
            with self.subTest(paths=paths):
                got = run(paths)
                for flag in ("checks_windows_merge", "checks_windows_rest"):
                    self.assertEqual(got[flag], "false", f"{flag} is {got[flag]} for {paths}: {got}")

    def test_each_named_path_sets_the_merge_or_the_rest_flag(self):
        for path in self.NAMED_PATHS:
            with self.subTest(path=path):
                got = run([path])
                self.assertTrue("true" in (got["checks_windows_merge"], got["checks_windows_rest"]), f"{path} sets neither flag: {got}")


ROOT = os.path.normpath(os.path.join(HERE, ".."))
SHARD_FLAGS = ("checks_windows_merge", "checks_windows_rest", "checks_windows_rest_2")
_SHARD_FLAGS = {}  # path -> run()'s output for a diff that touches that path alone, so each path runs once


def shard_flags_of(path):
    """run()'s output for a diff that touches `path` alone, cached: a named case and the closure share the one run."""
    if path not in _SHARD_FLAGS:
        _SHARD_FLAGS[path] = run([path])
    return _SHARD_FLAGS[path]


@unittest.skipUnless(BASH, "bash not on PATH")
class WindowsShardFailSafe(unittest.TestCase):
    """The narrow rule's fail-safe: a path no arm names sets every shard flag, so a file the table misses still runs the shards."""

    def test_a_path_no_arm_names_sets_every_shard_flag(self):
        # Control: the default arm of ci-scope.sh sets every flag for a path no arm names.
        got = shard_flags_of("zz-unnamed/never-a-real-path.xyz")
        self.assertEqual([f for f in SHARD_FLAGS if got[f] != "true"], [], f"a path no arm names leaves a shard flag off: {got}")


# The net under the narrow pull-request rule. A scheduled run (the daily, checks.yml's cron) and a manual dispatch set every Windows
# flag whatever the diff, so a Windows break that a narrowed pull request left out still runs there.
WINDOWS_FLAGS = ("checks_windows", "checks_windows_merge", "checks_windows_rest", "checks_windows_rest_2", "checks_windows_sweep",
                 "pointer_windows", "windows_guard")


@unittest.skipUnless(BASH, "bash not on PATH")
class WindowsFlagsOnScheduleAndDispatch(unittest.TestCase):
    """Each case runs with a real base sha and with an empty one: CI gives a scheduled run no pull-request base, so BASE_SHA is empty."""

    def assert_pull_request_is_narrow(self, paths):
        # Scope first: the same diff on a pull request leaves the merge and rest shards off, so the flags checked below are the net.
        narrow = run(paths)
        for flag in ("checks_windows_merge", "checks_windows_rest"):
            self.assertEqual(narrow[flag], "false", f"a pull request of {paths} sets {flag}, so it is not the narrow case: {narrow}")

    def assert_every_windows_flag_on(self, event, paths):
        for base in ("auto", ""):
            with self.subTest(event=event, base=base):
                got = run(paths, event=event, base=base)
                absent = [f for f in WINDOWS_FLAGS if f not in got]
                self.assertEqual(absent, [], f"a {event} run of {paths} writes no output for {absent}, so no shard reads it: {got}")
                off = [f for f in WINDOWS_FLAGS if got[f] != "true"]
                self.assertEqual(off, [], f"a {event} run of {paths} leaves a Windows flag off, so that shard is skipped: {got}")

    def test_a_scheduled_or_dispatched_run_sets_every_windows_flag_for_an_empty_diff(self):
        for event in ("schedule", "workflow_dispatch"):
            self.assert_every_windows_flag_on(event, [])

    def test_a_scheduled_run_sets_every_windows_flag_for_a_docs_only_diff(self):
        self.assert_pull_request_is_narrow(["docs/notes/n.md"])
        self.assert_every_windows_flag_on("schedule", ["docs/notes/n.md"])

    def test_a_dispatched_run_sets_every_windows_flag_for_a_docs_only_diff(self):
        self.assert_pull_request_is_narrow(["docs/notes/n.md"])
        self.assert_every_windows_flag_on("workflow_dispatch", ["docs/notes/n.md"])


@unittest.skipUnless(BASH, "bash not on PATH")
class PushDiffFromProvenBase(FlagAsserts, unittest.TestCase):
    """A push with a proven base (push-skip's base output: the head of the newest green push run of main whose suites ran), and a merge
    group run with its queue base, scopes its flags from base..HEAD. A base that is not a full sha, not an ancestor of HEAD, or HEAD itself turns every flag on, and so does no
    base. The base is never the records-only green head, so it never sets records_only_skip. A pull request's diff is unchanged.
    Named failure: a push scopes from the whole history, or from a base that push-skip did not prove."""

    DOCS = ["docs/notes/a-note.md"]  # a docs path: no job flag, no code, the doc_other and doc_any flags
    CODE = ["merge/merge.py"]  # a merge path: checks_windows, checks_windows_merge, checks_macos, code, guard, no other suite flag
    RECORDS = ["docs/records.md"]
    # A suite that imports CODE's module covers it, so the queue pick stays narrow. With no suite, every flag is on.
    COVERED = {"existing": ["merge/test_merge.py"], "base_texts": {"merge/test_merge.py": "import merge\n"}}

    def test_a_docs_only_diff_from_a_proven_base_turns_code_off_and_the_doc_flags_on(self):
        for event in ("push", "merge_group"):
            with self.subTest(event=event):
                got = run(self.DOCS, event=event, proven=True)
                self.assertFlags(got, want_false=ALL)
                self.assertEqual(got.get("doc_other"), "true", f"a docs/ path sets doc_other: {got}")
                self.assertEqual(got.get("doc_any"), "true", f"a .md path sets doc_any: {got}")

    def test_a_code_diff_from_a_proven_base_turns_its_mapped_suites_on_and_the_rest_off(self):
        for event in ("push", "merge_group"):
            with self.subTest(event=event):
                got = run(self.CODE, event=event, proven=True, **self.COVERED)
                self.assertFlags(got, want_true=["checks_windows", "checks_windows_merge", "checks_macos", "code", "guard"],
                                 want_false=["checks_windows_rest", "pointer_windows", "shell_macos", "sweep", "mods", "shoot"])

    def test_the_diff_runs_from_the_proven_base_so_a_code_change_below_it_does_not_count(self):
        for event in ("push", "merge_group"):
            with self.subTest(event=event):
                got = run(self.DOCS, green=self.CODE, green_head="", event=event, base="green", proven=True)
                self.assertFlags(got, want_false=ALL)
                self.assertEqual(got.get("doc_other"), "true", f"the docs path above the base sets doc_other: {got}")

    def test_a_base_that_is_not_an_ancestor_of_head_turns_every_flag_on(self):
        for event in ("push", "merge_group"):
            with self.subTest(event=event):
                self.assertFlags(run(self.DOCS, event=event, base="sibling"), want_true=ALL)

    def test_a_base_that_is_not_a_full_sha_turns_every_flag_on(self):
        for event in ("push", "merge_group"):
            for base in ("HEAD~1", "1234567", "g" * 40):
                with self.subTest(event=event, base=base):
                    self.assertFlags(run(self.DOCS, event=event, base=base), want_true=ALL)

    def test_an_empty_base_turns_every_flag_on(self):
        self.assertFlags(run(self.DOCS, event="push", base=""), want_true=ALL)

    def test_a_base_equal_to_head_turns_every_flag_on(self):
        self.assertFlags(run(self.DOCS, event="push", base="head"), want_true=ALL)

    def test_a_proven_base_never_sets_the_records_only_skip(self):
        got = run(self.RECORDS, event="push", proven=True)
        self.assertEqual(got.get("records_only_skip"), "false", f"a push base was taken for the green head of a records-only skip: {got}")

    def test_a_records_only_push_from_a_proven_base_turns_every_flag_off_but_the_doc_flags(self):
        got = run(self.RECORDS, event="push", proven=True)
        self.assertFlags(got, want_false=ALL)
        self.assertEqual(got.get("doc_other"), "true", f"a docs/ path sets doc_other: {got}")

    def test_a_merge_commit_whose_side_branch_changed_a_code_file_flags_that_files_suites_from_a_proven_base(self):
        # HEAD is a merge commit: the side branch changed merge/merge.py and the head changed docs only. The proven base is the commit
        # the side branch leaves from, so base..HEAD holds the side's code file. Without the side's change the same push is docs-only.
        got = run(self.RECORDS, merged=self.CODE, base="pre", event="push", **self.COVERED)
        self.assertFlags(got, want_true=["checks_windows", "checks_windows_merge", "checks_macos", "code", "guard"],
                         want_false=["checks_windows_rest", "pointer_windows", "shell_macos", "sweep", "mods", "shoot"])
        twin = run(self.RECORDS, base="pre", event="push")
        self.assertFlags(twin, want_false=ALL)

    def test_a_pull_request_diff_is_unchanged_by_a_proven_base(self):
        self.assertFlags(run(self.DOCS, event="pull_request", proven=True), want_false=ALL)
        self.assertFlags(run(self.CODE, event="pull_request", proven=True), want_true=["checks_windows_merge", "code"])


# ---- The records-only short run (ruling MQa, owner, 19:08 CST Dec 3, 2026; the folders pick RS, owner, 20:43 CST Dec 3, 2026).
# records_only_short_run is true exactly when, on a pull request, no test flag is on and every changed file is under docs/debts/ or
# docs/notes/. Nothing else qualifies: not CLAUDE.md, docs/map/, skills/, docs/decisions/, or any other .md. Its heavy jobs skip on it,
# and the four lint jobs still run on it.
# Test flags are the job and suite flags, checks_guard and checks_windows_sweep (DERIVED_FLAGS), checks_windows_rest_2 (it repeats
# checks_windows_rest) and windows_guard, the Windows guard shards' flag.
TEST_FLAGS = ALL + DERIVED_FLAGS + ["checks_windows_rest_2", "windows_guard"]


def flags_on(got):
    """-> the test flags the run wrote as true, in TEST_FLAGS order."""
    return [n for n in TEST_FLAGS if got.get(n) == "true"]


@unittest.skipUnless(BASH, "bash not on PATH")
class RecordsOnlyShortRun(unittest.TestCase):
    DEBT = "docs/debts/x.md"
    NOTE = "docs/notes/y.md"

    def test_a_records_only_pr_gets_the_short_run_and_starts_no_test_flag(self):
        got = run([self.DEBT, self.NOTE])
        # Scope before subject (P7): the diff starts no test flag, then the output is read.
        self.assertEqual(flags_on(got), [], f"scope: a records-only PR turns a test flag on: {got}")
        out = split.SHORT_RUN_OUTPUT
        self.assertEqual(got.get(out), "true", f"{out} is {got.get(out)!r} for a records-only PR, want 'true': {got}")

    def test_the_short_run_skips_each_heavy_job_and_keeps_the_four_lint_jobs(self):
        text = open(split.CHECKS, encoding="utf-8").read()
        heavy = split.short_run_heavy_jobs(text)
        self.assertTrue(heavy, "scope: the rollup names no heavy job, so the case has none to check")
        lint = [*split.LINT_FAMILY, split.CHECKS_DEBT_JOB]
        jobs = split.all_jobs(text)
        values = {"records_only_skip": "false", split.SHORT_RUN_OUTPUT: "true"}
        running = [n for n in heavy if split.eval_value(jobs[n]["if"], "pull_request", "false", values=values, action="synchronize")]
        self.assertEqual(running, [], f"heavy jobs still run on a short run: {running}")
        stopped = [n for n in lint if not split.eval_value(jobs[n]["if"], "pull_request", "false",
                                                           results={"scope": "success"}, values=values, action="synchronize")]
        self.assertEqual(stopped, [], f"lint jobs skip on a short run: {stopped}")

    def test_a_decision_that_turns_on_the_guard_is_no_short_run(self):
        got = run(["docs/decisions/agent-model-cap.md"])
        # Scope before subject: the guard flags are on, which is why the output must stay off.
        self.assertEqual(got.get("guard"), "true", f"scope: agent-model-cap.md no longer turns the guard on: {got}")
        self.assertEqual(got.get("checks_guard"), "true", f"scope: agent-model-cap.md no longer turns checks_guard on: {got}")
        out = split.SHORT_RUN_OUTPUT
        self.assertEqual(got.get(out, "false"), "false", f"a guard-flag PR gets the short run: {out} is {got.get(out)!r}: {got}")

    def test_a_code_path_or_an_empty_diff_is_no_short_run(self):
        cases = (
            ("a lint script", ["lint/new_check.py"]),
            ("a hook", ["hooks/new_hook.py"]),
            ("a merge module", ["merge/new_module.py"]),
            ("a janitor script", ["janitor/new_sweep.py"]),
            ("a path the scope table does not name", ["bin/new-tool"]),
            ("a workflow", [".github/workflows/new.yml"]),
            ("a guard input", ["agents/new-agent.md"]),
            ("a mod", ["mods/new-mod/notes.md"]),
            ("a records page beside a code file", [self.NOTE, "lint/new_check.py"]),
            ("a debt beside a guard file", [self.DEBT, "janitor/new_sweep.py"]),
            ("an empty diff", []),
        )
        for label, paths in cases:
            with self.subTest(label=label):
                got = run(paths)
                self.assertTrue(flags_on(got), f"scope: {label} turns no test flag on, so the case proves nothing: {got}")
                out = split.SHORT_RUN_OUTPUT
                self.assertEqual(got.get(out, "false"), "false", f"{label} gets the short run: {out} is {got.get(out)!r}: {got}")

    def test_a_schedule_run_is_no_short_run(self):
        # Control: a scheduled run turns every flag on whatever the diff holds, so its heavy jobs must run.
        got = run([self.DEBT, self.NOTE], event="schedule")
        self.assertTrue(flags_on(got), f"scope: a schedule run turns no test flag on: {got}")
        out = split.SHORT_RUN_OUTPUT
        self.assertEqual(got.get(out, "false"), "false", f"a schedule run gets the short run: {out} is {got.get(out)!r}: {got}")

    # Controls, green on the old code: the records folders (docs/debts/, docs/notes/) on a pull request get the short run, with no test
    # flag on. Owner pick RS (20:43 CST Dec 3, 2026): records-only means every changed file is under those two folders.
    def test_a_debts_or_notes_only_pr_gets_the_short_run(self):
        cases = (("debts only", [self.DEBT]), ("notes only", [self.NOTE]), ("debts and notes", [self.DEBT, self.NOTE]))
        for label, paths in cases:
            with self.subTest(label=label):
                got = run(paths)
                # Scope before subject (P7): no test flag is on, then the output is read.
                self.assertEqual(flags_on(got), [], f"scope: {label} turns a test flag on: {got}")
                out = split.SHORT_RUN_OUTPUT
                self.assertEqual(got.get(out), "true", f"{label} gets no short run: {out} is {got.get(out)!r}, want 'true': {got}")

    # Named failure: the short run read no test flag alone, so a PR with no records file got it. CLAUDE.md, a map page, a decision and any
    # other .md skipped checks-hooks, the Map check, Blind brief, SendMessage state and Session start. Each path turns no test flag on
    # (the scope assert), so the old rule reads each as a short run. docs/notes.md is a prefix trap: it is a file beside the folder, not
    # under it.
    def test_a_non_records_file_alone_gets_no_short_run(self):
        for path in ("CLAUDE.md", "docs/map/x.md", "docs/decisions/x.md", "docs/records.md", "docs/notes.md"):
            with self.subTest(path=path):
                got = run([path])
                self.assertEqual(flags_on(got), [], f"scope: {path} turns a test flag on, so the old rule reads it as a short run too: {got}")
                out = split.SHORT_RUN_OUTPUT
                self.assertEqual(got.get(out), "false", f"{path} gets the short run: {out} is {got.get(out)!r}, want 'false': {got}")

    # Control, green on the old code: a skill file turns the guard flags on through the guard inputs, so it gets no short run. Scope
    # first: the guard flag is on, so the skill is no case the test-flag rule alone decides.
    def test_a_skill_file_gets_no_short_run_through_its_guard_flags(self):
        got = run(["skills/x/SKILL.md"])
        self.assertEqual(got.get("guard"), "true", f"scope: skills/x/SKILL.md no longer turns the guard on: {got}")
        out = split.SHORT_RUN_OUTPUT
        self.assertEqual(got.get(out), "false", f"skills/x/SKILL.md gets the short run: {out} is {got.get(out)!r}, want 'false': {got}")

    # Named failure: a debts or notes file beside a file outside the two folders gets no short run. The other file alone decides it.
    def test_a_records_file_beside_a_non_records_file_gets_no_short_run(self):
        for paths in ([self.DEBT, "CLAUDE.md"], [self.NOTE, "docs/decisions/x.md"]):
            with self.subTest(paths=paths):
                got = run(paths)
                self.assertEqual(flags_on(got), [], f"scope: {paths} turns a test flag on, so the old rule reads it as a short run too: {got}")
                out = split.SHORT_RUN_OUTPUT
                self.assertEqual(got.get(out), "false", f"{paths} gets the short run: {out} is {got.get(out)!r}, want 'false': {got}")

    # Control, green on the old code: the short run is a pull request's only. A push of records files runs every flag, so no short run.
    def test_a_push_of_records_files_gets_no_short_run(self):
        got = run([self.DEBT, self.NOTE], event="push")
        self.assertTrue(flags_on(got), f"scope: a push of records files turns no test flag on: {got}")
        out = split.SHORT_RUN_OUTPUT
        self.assertEqual(got.get(out), "false", f"a push of records files gets the short run: {out} is {got.get(out)!r}: {got}")


class DataFileReads(unittest.TestCase):
    """literal_data_reads: a data file counts as read only when a whole string literal names it. A name in a comment, a docstring,
    a longer message or a multi-line string is no read (the sim-suite walk case reads the repo's own modules through it)."""

    def test_only_a_whole_literal_naming_the_data_file_counts(self):
        m = ('"""Docstring: hooks/route_rows.json, which this module never opens."""\n'
             "import os\n"
             "# limits.json is named in a comment only\n"
             'MSG = "the installed precompact_handoff_prompt.md says to keep every ruling"\n'
             'TEXT = """\n'
             'a block that holds ci_wait_cap.json inside a longer string\n'
             '"""\n'
             "BARE = os.path.join('x', 'limits.json')\n"
             "ROUTE = os.path.join('x', 'hooks', 'route_rows.json')\n"
             "PROMPT = os.path.join('x', 'precompact_handoff_prompt.md')\n")
        with tempfile.TemporaryDirectory(dir=RUN_DIR) as d:
            os.makedirs(os.path.join(d, "hooks"))
            with open(os.path.join(d, "hooks", "m.py"), "w", encoding="utf-8") as f:
                f.write(m)
            with open(os.path.join(d, "hooks", "doc_only.py"), "w", encoding="utf-8") as f:
                f.write('"""ci_wait_cap.json"""\n')
            reads = literal_data_reads(d, ["hooks/m.py", "hooks/doc_only.py"],
                                       ["limits.json", "route_rows.json", "ci_wait_cap.json", "precompact_handoff_prompt.md"])
        self.assertEqual(reads, {"hooks/limits.json": ["hooks/m.py"], "hooks/route_rows.json": ["hooks/m.py"],
                                 "hooks/precompact_handoff_prompt.md": ["hooks/m.py"]},
                         "a name in a comment, a docstring, a longer message or a multi-line string counted as a read")


class LoaderReads(unittest.TestCase):
    """loaded_reads: a module loads a row by its path when the literal reaches an open, a Path or a spec in that module. A literal in
    a message, a copy list, an unused name or another def's name is no load. The shapes are the repo's own: push-skip's join named
    then handed to a spec, guard_stream's starred tuple, merge_lane_lint's split string, sweep's direct join, and mutate_guard's copy list."""

    NIGHTLY, TOUCHED = ".github/scripts/nightly-skip.py", ".github/scripts/touched-tests.py"

    def loaded(self, files, paths):
        with tempfile.TemporaryDirectory(dir=RUN_DIR) as d:
            for rel, text in files.items():
                os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
                with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
                    f.write(text)
            return loaded_reads(d, list(files), paths)

    def test_a_literal_that_reaches_an_open_or_a_spec_counts_as_loaded(self):
        files = {
            "actions/push-skip/push-skip.py": ('import importlib.util\n'
                                               'NIGHTLY_SKIP = os.path.join(ROOT, ".github", "scripts", "nightly-skip.py")\n'
                                               'spec = importlib.util.spec_from_file_location("nightly_skip", NIGHTLY_SKIP)\n'),
            "hooks/guard_stream.py": ('TAIL = (".github", "scripts", "touched-tests.py")\n'
                                      'def heavy(root):\n'
                                      '    path = os.path.join(root, *TAIL)\n'
                                      '    if os.path.isfile(path):\n'
                                      '        with open(path, encoding="utf-8") as f:\n'
                                      '            return f.read()\n'),
            "merge/merge_lane_lint.py": ('SELECTOR = ".github/scripts/touched-tests.py"\n'
                                         'def load(wt):\n'
                                         '    return spec_from_file_location("sel", os.path.join(wt, *SELECTOR.split("/")))\n'),
            "janitor/sweep.py": ('spec = spec_from_file_location("t", os.path.join(root, ".github", "scripts", "touched-tests.py"))\n'),
        }
        got = self.loaded(files, [self.NIGHTLY, self.TOUCHED])
        self.assertEqual(got, {self.NIGHTLY: ["actions/push-skip/push-skip.py"],
                               self.TOUCHED: ["hooks/guard_stream.py", "janitor/sweep.py", "merge/merge_lane_lint.py"]},
                         "a path that reaches an open or a spec in its own module was not counted as loaded")

    def test_a_message_a_copy_list_an_unused_name_and_another_defs_name_are_no_load(self):
        files = {
            "hooks/message.py": ('EXPECTED = "touched-tests.py"\n'
                                 'def explain():\n'
                                 '    print("run touched-tests.py again")\n'
                                 '    return "the selector is " + EXPECTED\n'),
            "hooks/copy_list.py": ('COPY = (os.path.join(".github", "scripts", "touched-tests.py"),)\n'
                                   'def lay_out(root, checkout):\n'
                                   '    for rel in COPY:\n'
                                   '        shutil.copy(os.path.join(checkout, rel), os.path.join(root, os.path.dirname(rel)))\n'),
            "hooks/scoped.py": ('def named():\n'
                                '    name = "touched-tests.py"\n'
                                '    return name\n'
                                'def read(name):\n'
                                '    with open(name) as f:\n'
                                '        return f.read()\n'),
        }
        self.assertEqual(self.loaded(files, [self.TOUCHED]), {},
                         "a message, a copy list, an unused name or another def's name was counted as a load")


@unittest.skipUnless(BASH, "bash not on PATH")
class FastPrFlag(unittest.TestCase):
    """The fast-PR flag pr_full (plan D of the queue builds). It is false on a draft pull_request (whatever the rules read says) and on a pull_request
    whose base has a merge_queue rule, read once from the base (the stub gh answers that read). A merge queue run, a base with no queue
    rule and a failed read each keep it true, so a skip the rollup passes is only ever a skip on a draft or a queued pull request."""

    # Named failure: a queued pull request keeps every heavy job, so the fast form saves nothing on the queue's own inputs.
    def test_a_pull_request_on_a_base_with_a_merge_queue_rule_sets_pr_full_false(self):
        got = run(["README.md"], rules=QUEUE_RULES)
        self.assertEqual(got.get(PR_FULL), "false", f"a pull request on a base with a merge_queue rule: {PR_FULL} is {got.get(PR_FULL)!r}")

    # Named failure: a merge queue run skips a heavy job on the flag, so the queue's group run would not be the full run.
    def test_a_merge_queue_run_keeps_pr_full_true(self):
        got = run(["README.md"], event="merge_group", base="", rules=QUEUE_RULES)
        self.assertEqual(got.get(PR_FULL), "true", f"a merge queue run: {PR_FULL} is {got.get(PR_FULL)!r}")

    # Named failure: a pull request on a base with no queue rule skips a heavy job that nothing else runs.
    def test_a_pull_request_with_no_merge_queue_rule_keeps_pr_full_true(self):
        for label, rules in (("a plain rule set", PLAIN_RULES), ("no rules", NO_RULES)):
            with self.subTest(base=label):
                got = run(["README.md"], rules=rules)
                self.assertEqual(got.get(PR_FULL), "true", f"{label}: {PR_FULL} is {got.get(PR_FULL)!r}")

    # Named failure: a failed rules read turns a heavy job off without knowing a queue runs it. The read fails closed, to true.
    def test_a_failed_rules_read_keeps_pr_full_true(self):
        got = run(["README.md"], rules=None)
        self.assertEqual(got.get(PR_FULL), "true", f"a failed rules read: {PR_FULL} is {got.get(PR_FULL)!r}")

    # Named failure: a draft pull request keeps every heavy job, so its run is no fast-PR form. The draft is read from DRAFT, so a failed
    # rules read leaves it false too.
    def test_a_draft_pull_request_sets_pr_full_false_whatever_the_rules_read(self):
        for label, rules in (("a plain rule set", PLAIN_RULES), ("a failed rules read", None)):
            with self.subTest(rules=label):
                got = run(["lint/check_glossary.py"], draft=True, rules=rules)
                self.assertEqual(got.get(PR_FULL), "false", f"a draft pull request ({label}): {PR_FULL} is {got.get(PR_FULL)!r}")

    def job_if(self, name):
        with open(split.CHECKS, encoding="utf-8") as f:
            expr = split.all_jobs(f.read()).get(name, {}).get("if")
        self.assertIsNotNone(expr, f"checks.yml: {name} has no job-level if")
        return expr

    # Named failure: a draft on a base with no merge queue passes the rollup, so an unqueued draft counts as proven. The flags are the ones
    # the script wrote for that draft, so the case holds whatever flag a draft carries.
    def test_a_draft_on_a_base_with_no_merge_queue_gets_no_rollup_pass(self):
        flags = run(["README.md"], draft=True, rules=PLAIN_RULES)
        expr = self.job_if("all-jobs-passed")
        self.assertFalse(split.eval_with(expr, "pull_request", flags, default="false", draft=True),
                         f"a draft on a base with no merge queue passes the rollup: if {expr}, flags {flags}")

    # Named failure: a queue-scoped draft run skips ci-done, so a red draft run posts no wake comment.
    def test_a_queue_scoped_draft_run_runs_ci_done(self):
        flags = run(["README.md"], draft=True, rules=QUEUE_RULES)
        expr = self.job_if("ci-done")
        self.assertTrue(split.eval_with(expr, "pull_request", flags, default="false", draft=True),
                        f"ci-done skips a queue-scoped draft run: if {expr}, flags {flags}")

    # Control, green on the old script: the queue rule changes pr_full and no other flag.
    def test_the_queue_rule_changes_no_flag_but_pr_full(self):
        for paths in (["README.md"], ["hooks/guard.py"], ["install.sh"]):
            with self.subTest(paths=paths):
                queued = run(paths, rules=QUEUE_RULES)
                plain = run(paths, rules=PLAIN_RULES)
                queued.pop(PR_FULL, None)
                plain.pop(PR_FULL, None)
                self.assertEqual(queued, plain, f"a queue rule changes a flag other than {PR_FULL}: {queued} against {plain}")


class QueueProvenFlag(unittest.TestCase):
    """QUEUE_PROVEN (nightly-skip's queue_proven, passed to scope by checks.yml) changes no flag on any event or value (owner, 01:18 CST
    Dec 14): the daily runs its heavy jobs whatever a queue run of its commit ran. No flag reads it."""

    # Named failure: a schedule reads a QUEUE_PROVEN value as a proof, so a daily skips heavy jobs no queue run proved.
    def test_a_schedule_with_any_other_queue_proven_value_keeps_pr_full_true(self):
        for value in ("false", "", "TRUE", "yes", "1", " true"):
            with self.subTest(queue_proven=value):
                got = run(["README.md"], event="schedule", base="", queue_proven=value)
                self.assertEqual(got.get(PR_FULL), "true", f"a schedule with QUEUE_PROVEN={value!r}: {PR_FULL} is {got.get(PR_FULL)!r}")

    # Named failure: a queue proof turns a heavy job off on the daily, so the daily's green covers a job no run of it ran.
    def test_any_other_event_with_queue_proven_true_keeps_pr_full_true(self):
        for event, base in (("schedule", ""), ("push", ""), ("merge_group", ""), ("workflow_dispatch", ""), ("pull_request", "auto")):
            with self.subTest(event=event):
                got = run(["README.md"], event=event, base=base, queue_proven="true")
                self.assertEqual(got.get(PR_FULL), "true", f"{event} with QUEUE_PROVEN=true: {PR_FULL} is {got.get(PR_FULL)!r}")

    # Named failure: a queue proof changes a flag, so the daily skips a job that no run of its commit ran.
    def test_the_queue_proof_changes_no_flag(self):
        for paths in (["README.md"], ["hooks/guard.py"], ["install.sh"]):
            with self.subTest(paths=paths):
                proven = run(paths, event="schedule", base="", queue_proven="true")
                unproven = run(paths, event="schedule", base="", queue_proven="false")
                self.assertEqual(proven, unproven, f"QUEUE_PROVEN changes a flag: {proven} against {unproven}")


@unittest.skipUnless(BASH, "bash not on PATH")
class ReadyRunOnTheQueue(unittest.TestCase):
    """The ready run: a pull_request run with action ready_for_review, once a draft is marked ready. While the base has a merge queue,
    the draft run before the queue counts only once it is proven (draft_proven, owner 18:49 CST Dec 13 2026). A proven draft leaves the
    ready run no lint step. An unproven one leaves the lint steps to the ready run, which starts the steps a synchronize run starts. On a base
    with no queue the ready run starts the lint steps a synchronize run starts, as main does. Flags come from the real scope script."""

    def setUp(self):
        with open(split.CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.jobs = split.all_jobs(self.text)

    def starts(self, flags, action):
        """{(lint job, step number): True when that step starts on a pull_request run with this action and these scope flags}."""
        out = {}
        for job in [*split.LINT_FAMILY, split.CHECKS_DEBT_JOB]:  # the debt retire job carries the same ready clause (checks.yml:1147)
            job_if = self.jobs[job]["if"]
            for n, step in enumerate(step_blocks(job_block(self.text, job) or "")):
                out[(job, n)] = self.runs(job_if, flags, action) and self.runs(step_key(step, "if"), flags, action)
        return out

    def runs(self, expr, flags, action):
        """True when an if: holds on this run. Every needed job reads success, and no if: means the step starts."""
        if expr is None:
            return True
        return bool(split.eval_value(expr, "pull_request", "false", draft=False, values=flags, action=action,
                                     results=defaultdict(lambda: "success")))

    # On a queued base, the ready run starts its lint steps unless the draft run is proven (draft_proven "true"). A proven draft leaves the
    # ready run no lint step. Each other row starts the lint steps a synchronize run starts on the same queued base. The some-step check
    # keeps the control from passing on no steps.
    def test_a_ready_run_on_a_merge_queue_base_starts_its_lint_steps_only_when_the_draft_run_is_not_proven(self):
        synced = self.starts(run(["README.md"], rules=QUEUE_RULES), "synchronize")
        self.assertIn(True, synced.values(), "no lint step starts on a synchronize run on a queued base, so the control checks nothing")
        green = {"8": {"scope": "success", "all-jobs-passed": "success"}}
        cases = {
            "the draft run passed": (True, [self.run_of(9, "HEAD", None, "in_progress"), self.run_of(8, "HEAD")], green),
            "the draft run is still running": (False, [self.run_of(9, "HEAD", None, "in_progress"),
                                                       self.run_of(8, "HEAD", None, "in_progress")], {}),
            "the draft run failed": (False, [self.run_of(9, "HEAD", None, "in_progress"), self.run_of(8, "HEAD", "failure")], green),
            "no earlier run could be read": (False, None, None),
        }
        for label, (proven, runs, jobs) in cases.items():
            with self.subTest(draft=label):
                flags = run(["README.md"], pr_action="ready_for_review", rules=QUEUE_RULES, runs=runs, jobs=jobs)
                self.assertEqual(flags.get("queued_ready"), "true", f"{label}: queued_ready is {flags.get('queued_ready')!r}")
                self.assertEqual(flags.get("draft_proven") == "true", proven, f"{label}: draft_proven is {flags.get('draft_proven')!r}")
                got = self.starts(flags, "ready_for_review")
                started = sorted(k for k, on in got.items() if on)
                if proven:
                    self.assertEqual(started, [], f"{label}: the ready run starts lint steps though the draft run is proven: {started}")
                else:
                    self.assertEqual(got, synced, f"{label}: the ready run starts other lint steps than a synchronize run on the same base: {started}")

    # Green control, as main does: with no merge queue the ready run starts the lint steps a synchronize run starts. The some-step check
    # keeps the control from passing on a family with no step at all.
    def test_a_ready_run_on_a_base_with_no_merge_queue_starts_the_lint_steps_a_push_starts(self):
        flags = run(["README.md"], rules=PLAIN_RULES)
        ready = self.starts(flags, "ready_for_review")
        self.assertIn(True, ready.values(), "no lint step starts on the ready run, so the control checks nothing")
        self.assertEqual(ready, self.starts(flags, "synchronize"), "the ready run on a base with no queue starts other lint steps than a push")

    # The ready run's outputs. This run is GITHUB_RUN_ID 9 and its earlier run of this head is 8; `HEAD` in a runs fixture is this case's head.
    @staticmethod
    def run_of(run_id, head, conclusion="success", status="completed"):
        """One pull request run of the checks workflow, as the runs read lists it. The fixture's one home is test_green_head.py."""
        return green_reader.checks_run(run_id, head, conclusion, status, created=f"2026-12-13T10:00:{run_id:02d}Z")

    # Named failure: a ready run on a queued base writes no queued_ready, so ci-done and the rollup cannot tell it from any other run.
    def test_a_ready_run_on_a_merge_queue_base_writes_queued_ready_true(self):
        flags = run(["README.md"], pr_action="ready_for_review", rules=QUEUE_RULES)
        self.assertEqual(flags.get("queued_ready"), "true", f"a ready run on a base with a merge queue: queued_ready is {flags.get('queued_ready')!r}")

    # Green control: queued_ready is true on that run only. A ready run on a base with no queue, a synchronize run, a draft and a push do not write it.
    def test_queued_ready_is_not_true_on_any_other_run(self):
        for label, kw in (("a ready run on a base with no queue", dict(pr_action="ready_for_review", rules=PLAIN_RULES)),
                          ("a synchronize run on a queued base", dict(pr_action="synchronize", rules=QUEUE_RULES)),
                          ("a draft run on a queued base", dict(pr_action="synchronize", draft=True, rules=QUEUE_RULES)),
                          ("a push to a queued base", dict(event="push", rules=QUEUE_RULES))):
            with self.subTest(run=label):
                flags = run(["README.md"], **kw)
                self.assertNotEqual(flags.get("queued_ready"), "true", f"{label}: queued_ready is {flags.get('queued_ready')!r}")

    # Named failure: the ready run on a queued base passes its skipped lint jobs with no proof that this head passed before.
    def test_a_ready_run_on_a_merge_queue_base_writes_draft_proven_true_when_the_head_passed_earlier(self):
        runs = [self.run_of(9, "HEAD", None, "in_progress"), self.run_of(8, "HEAD")]
        jobs = {"8": {"scope": "success", "all-jobs-passed": "success"}}
        flags = run(["README.md"], pr_action="ready_for_review", rules=QUEUE_RULES, runs=runs, jobs=jobs)
        self.assertEqual(flags.get("draft_proven"), "true", f"the earlier run of this head passed: draft_proven is {flags.get('draft_proven')!r}")

    # Green control: draft_proven is not true unless the newest earlier run of this head is green with its required jobs passed. An unreadable,
    # failed, running or foreign earlier run, and one whose all-jobs-passed failed, each leave it unset.
    def test_draft_proven_is_not_true_unless_the_earlier_run_of_this_head_passed(self):
        green_jobs = {"8": {"scope": "success", "all-jobs-passed": "success"}}
        cases = {
            "no earlier run could be read": (None, None),
            "the earlier run of this head failed": ([self.run_of(9, "HEAD", None, "in_progress"), self.run_of(8, "HEAD", "failure")], green_jobs),
            "the earlier run of this head is still running": ([self.run_of(9, "HEAD", None, "in_progress"),
                                                               self.run_of(8, "HEAD", None, "in_progress")], {}),
            "the earlier run's all-jobs-passed failed": ([self.run_of(9, "HEAD", None, "in_progress"), self.run_of(8, "HEAD")],
                                                        {"8": {"scope": "success", "all-jobs-passed": "failure"}}),
            "the only earlier green run is of another head": ([self.run_of(9, "HEAD", None, "in_progress"), self.run_of(8, "a" * 40)], green_jobs),
        }
        for label, (runs, jobs) in cases.items():
            with self.subTest(earlier=label):
                flags = run(["README.md"], pr_action="ready_for_review", rules=QUEUE_RULES, runs=runs, jobs=jobs)
                self.assertNotEqual(flags.get("draft_proven"), "true", f"{label}: draft_proven is {flags.get('draft_proven')!r}")

    # Named failure: ci-done skips the ready run on a queued base, so that run posts no wake comment.
    def test_a_ready_run_on_a_merge_queue_base_runs_ci_done(self):
        flags = run(["README.md"], pr_action="ready_for_review", rules=QUEUE_RULES)
        expr = self.jobs["ci-done"]["if"]
        self.assertTrue(split.eval_with(expr, "pull_request", flags, default="false", draft=False, action="ready_for_review"),
                        f"ci-done skips the ready run on a queued base: if {expr}, flags {flags}")


@unittest.skipUnless(BASH, "bash not on PATH")
class InstallPrFlag(unittest.TestCase):
    """install_pr (ci-scope.sh): true on a ready pull_request whose run sets the code flag, and on one whose diff is empty or unreadable.
    False on a draft pull_request and on every other event. It reads no path list and no queue rule, so the same run gives the same value on
    a base with a merge queue (checks.yml's checks-install-checkout, -2, -3 and -4 read it beside pr_full)."""

    # Named failure: a ready run that changes a code file outside any list leaves the four install-checkout jobs to the queue, so the suite
    # first runs on the merge group. The first assert proves the run sets `code`, so the case tests the code flag, not a path. Both rule sets:
    # a base with a queue is the case the flag exists for.
    def test_a_ready_pull_request_changing_code_outside_any_list_sets_install_pr_true(self):
        for label, rules in (("a base with a merge queue", QUEUE_RULES), ("a base with no queue", PLAIN_RULES)):
            with self.subTest(rules=label):
                got = run(["settings.json"], rules=rules)
                self.assertEqual(got.get("code"), "true",
                                 f"a ready pull request that changes settings.json on {label}: code is {got.get('code')!r}")
                self.assertEqual(got.get(INSTALL_PR), "true",
                                 f"a ready pull request that changes settings.json on {label}: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")

    # Named failure: a ready run whose diff is unreadable or empty leaves the suite off, although this script could not read what the pull
    # request changed. A heavy job is never skipped on a diff the script could not read.
    def test_an_unreadable_or_empty_diff_on_a_ready_pull_request_sets_install_pr_true(self):
        for label, kw in (("an unreadable diff", dict(paths=["README.md"], base="")), ("an empty diff", dict(paths=[]))):
            with self.subTest(diff=label):
                got = run(**kw)
                self.assertEqual(got.get(INSTALL_PR), "true", f"a ready pull request with {label}: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")

    # Named failure: a draft run sets the flag on, so a draft that changes code runs the suite before its review. The first assert proves
    # the run sets `code`, so the draft is the only reason the flag is false.
    def test_install_pr_is_false_on_a_draft_pull_request(self):
        for label, rules in (("a base with a merge queue", QUEUE_RULES), ("a base with no queue", PLAIN_RULES)):
            with self.subTest(rules=label):
                got = run(["install.sh"], draft=True, rules=rules)
                self.assertEqual(got.get("code"), "true", f"a draft that changes install.sh on {label}: code is {got.get('code')!r}")
                self.assertEqual(got.get(INSTALL_PR), "false",
                                 f"a draft that changes install.sh on {label}: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")

    # Named failure: a ready run that changes only docs sets the flag on, so the suite runs on every docs pull request. The first assert
    # proves the run sets no `code`. docs/guide.md is a docs file outside every records folder, so it is not a records-only run either.
    def test_install_pr_is_false_on_a_ready_docs_only_pull_request(self):
        for label, rules in (("a base with a merge queue", QUEUE_RULES), ("a base with no queue", PLAIN_RULES)):
            with self.subTest(rules=label):
                got = run(["docs/guide.md"], rules=rules)
                self.assertEqual(got.get("code"), "false", f"a ready docs-only pull request on {label}: code is {got.get('code')!r}")
                self.assertEqual(got.get(INSTALL_PR), "false",
                                 f"a ready docs-only pull request on {label}: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")

    @staticmethod
    def landed_dirs():
        """The landed dirs, read from landed-dirs.txt (the one list), never copied here."""
        with open(os.path.join(HERE, "..", "landed-dirs.txt")) as f:
            return [ln.split("#")[0].strip().rstrip("/") for ln in f if ln.split("#")[0].strip()]

    # Named failure: a ready run that deletes a .md under a landed dir sets no `code` (ci-scope.sh skips *.md, and the landed-dir rule reads
    # added files only), so install_pr stays false and the install suite first runs in the merge queue, though test_install_src's
    # file-presence case flips on a delete. An added file already sets `code` (test_a_new_file_in_a_landed_dir_turns_on_the_install_suite).
    # Every landed dir, on a queued base (install_pr reads no queue rule, per the class doc).
    def test_a_ready_pull_request_deleting_a_md_in_a_landed_dir_sets_install_pr_true(self):
        dirs = self.landed_dirs()
        self.assertTrue(dirs, "landed-dirs.txt lists no dir, so no landed dir was tried")
        for d in dirs:
            with self.subTest(dir=d):
                got = run([], moves={f"{d}/x/OLD.md": None}, rules=QUEUE_RULES)
                self.assertEqual(got.get(INSTALL_PR), "true",
                                 f"a ready pull request that deletes a .md under {d}/: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")

    # Named failure: SCOPE_FILES mode (bin/ci-job's carry) reads the same range as CI, so a deleted .md under a landed dir must set
    # install_pr there too; a carry that misses it disagrees with CI's range read.
    def test_scope_files_mode_deleting_a_md_in_a_landed_dir_sets_install_pr_true(self):
        for d in self.landed_dirs():
            with self.subTest(dir=d):
                p = f"{d}/x/OLD.md"
                got = run([], moves={p: None}, scope_files=[p], rules=QUEUE_RULES)
                self.assertEqual(got.get(INSTALL_PR), "true",
                                 f"SCOPE_FILES mode, a ready pull request that deletes {p}: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")

    @classmethod
    def guard_split(cls):
        """(uncovered, covered): the landed dirs whose sample deleted .md path matches no glob of guard-inputs.txt, and those that match one.
        Both read from the two lists (fnmatch, `*` matches `/` as in ci-scope.sh), never a hand list."""
        import fnmatch
        with open(os.path.join(HERE, "..", GUARD_INPUTS_REL)) as f:
            globs = [ln.split("#")[0].strip() for ln in f if ln.split("#")[0].strip()]
        uncovered, covered = [], []
        for d in cls.landed_dirs():
            hit = any(fnmatch.fnmatchcase(f"{d}/x/OLD.md", g) for g in globs)
            (covered if hit else uncovered).append(d)
        return uncovered, covered

    # Control, named failure: a deleted .md under a landed dir that a guard-inputs glob covers (the guard suites read those files) must
    # turn windows_guard on, or a guard suite that reads the file does not run for its delete. Range mode only.
    def test_a_deleted_md_in_a_landed_dir_a_guard_input_covers_turns_windows_guard_on(self):
        _, covered = self.guard_split()
        self.assertTrue(covered, "no landed dir is covered by a guard-inputs glob, so no covered dir was tried")
        for d in covered:
            # Range mode only: the SCOPE_FILES carry read skips the guard-inputs pass (as on main), so windows_guard is never set there.
            with self.subTest(dir=d):
                p = f"{d}/x/OLD.md"
                got = run([], moves={p: None}, rules=QUEUE_RULES)
                self.assertEqual(got.get("windows_guard"), "true", f"a deleted {p}: windows_guard is {got.get('windows_guard')!r}")

    # Named failure: a deleted .md under a landed dir that no guard input covers turns on windows_guard, so the checks-windows-guard shards
    # run for a delete that no guard input reads (hooks/test_install_windows.sh builds its own fixture). Range mode and SCOPE_FILES mode.
    def test_a_deleted_md_in_a_landed_dir_no_guard_input_covers_leaves_windows_guard_off(self):
        uncovered, _ = self.guard_split()
        self.assertTrue(uncovered, "every landed dir is covered by a guard-inputs glob, so no uncovered dir was tried")
        for d in uncovered:
            for mode in ("range", "scope_files"):
                with self.subTest(dir=d, mode=mode):
                    p = f"{d}/x/OLD.md"
                    kw = dict(scope_files=[p]) if mode == "scope_files" else {}
                    got = run([], moves={p: None}, rules=QUEUE_RULES, **kw)
                    self.assertEqual(got.get(INSTALL_PR), "true", f"{mode}: a deleted {p}: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")
                    self.assertEqual(got.get("windows_guard"), "false", f"{mode}: a deleted {p}: windows_guard is {got.get('windows_guard')!r}")

    # Named failure: a deleted .md under a landed dir turns on the Windows and macOS shell suites and the guard suites (checks_windows,
    # shell_macos, guard, code, which the add path sets), though none reads a tracked file under a landed dir. One subtest per flag.
    def test_a_deleted_md_in_a_landed_dir_leaves_the_shell_and_guard_suites_off(self):
        d = "skills"
        self.assertIn(d, self.landed_dirs(), f"{d} is no landed dir in landed-dirs.txt")
        for mode in ("range", "scope_files"):
            p = f"{d}/x/OLD.md"
            kw = dict(scope_files=[p]) if mode == "scope_files" else {}
            got = run([], moves={p: None}, rules=QUEUE_RULES, **kw)
            self.assertEqual(got.get(INSTALL_PR), "true", f"{mode}: a deleted {p}: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")
            for flag in ("checks_windows", "shell_macos", "guard", "code"):
                with self.subTest(mode=mode, flag=flag):
                    self.assertEqual(got.get(flag), "false", f"{mode}: a deleted {p}: {flag} is {got.get(flag)!r}")

    # Control: an edit to a .md under a landed dir cannot change file presence, so it leaves the suite off. The file is in the base
    # (`existing`), so the run is an edit, not an add. skills/ is the dir where a .md edit sets no other code rule (lint/, hooks/ and
    # janitor/ set `code` for any .md). Named failure: the fix keys on the path alone and runs the suite on every edit.
    def test_install_pr_is_false_on_a_ready_pull_request_editing_a_md_in_a_landed_dir(self):
        d = "skills"
        self.assertIn(d, self.landed_dirs(), f"{d} is no landed dir in landed-dirs.txt, so the control is not under a landed dir")
        got = run([f"{d}/x/SKILL.md"], existing=[f"{d}/x/SKILL.md"], rules=QUEUE_RULES)
        self.assertEqual(got.get("code"), "false", f"a ready edit to a .md under {d}/: code is {got.get('code')!r}")
        self.assertEqual(got.get(INSTALL_PR), "false", f"a ready edit to a .md under {d}/: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")

    # Named failure: a push or a merge group writes the flag on, so install_pr reads as a ready pull request's flag on every run, though the
    # script writes it for a ready pull request only.
    def test_install_pr_is_false_on_a_push_and_on_a_merge_group(self):
        for event, kw in (("push", dict(proven=True)), ("merge_group", {})):
            with self.subTest(event=event):
                got = run(["install.sh"], event=event, **kw)
                self.assertEqual(got.get(INSTALL_PR), "false", f"a {event} that touches install.sh: {INSTALL_PR} is {got.get(INSTALL_PR)!r}")


@unittest.skipUnless(BASH, "bash not on PATH")
class DebtCloseStartsShards(unittest.TestCase):
    """A change that closes a debt whose Retire names the whole guard suite starts the guard shards, so the Debt retire check takes
    their proof and does not run the suite itself (decision debt-close-runs-retire). The shards read checks_guard and both records_only
    outputs."""
    DEBT = "docs/debts/x.md"
    OUT = "docs/notes/x.md"
    WHOLE = "hooks/test_guard.py"
    OTHER = "hooks/test_config_watch.py"
    SUITES = [WHOLE, OTHER]  # in the base and unchanged: a Retire span counts only for a tracked file

    @staticmethod
    def debt(retire, what="A thing.", after=""):
        return f"# A debt\n\n- **What.** {what}\n- **Retire.** {retire}\n{after}"

    def closing(self, text, event, rename=False, **kw):
        return run([], event=event, existing=self.SUITES, moves={self.DEBT: self.OUT if rename else None},
                   base_texts={self.DEBT: text}, **kw)

    def assertShardsRun(self, got, why):
        want = {"checks_guard": "true", "records_only_skip": "false", split.SHORT_RUN_OUTPUT: "false"}
        self.assertEqual({k: got.get(k) for k in want}, want, f"{why}: the guard shards do not run")

    def test_a_close_that_names_the_whole_guard_suite_starts_the_shards(self):
        texts = (("one line", self.debt(f"The case in `{self.WHOLE}` passes.")),
                 ("a later line of the paragraph", self.debt(f"Add a case that refuses it.\nThe suite `{self.WHOLE}` then passes.")),
                 ("beside one of its cases", self.debt(f"`{self.WHOLE}::Name` and `./{self.WHOLE}` pass.")))
        for label, text in texts:
            for event in ("merge_group", "pull_request"):
                for rename in (False, True):
                    with self.subTest(retire=label, event=event, rename=rename):
                        self.assertShardsRun(self.closing(text, event, rename), "a debt close that names the whole guard suite")

    def test_a_docs_only_close_that_names_the_probe_suite_runs_its_shards_on_the_queue(self):
        probe = split.PROBE_PATH
        got = run([], event="merge_group", existing=[probe], moves={self.DEBT: None}, base_texts={self.DEBT: self.debt(f"`{probe}` passes.")})
        self.assertEqual(got.get("code"), "false", f"scope: the change is not docs-only: {got}")
        with open(os.path.join(HERE, "..", ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
            text = f.read()
        steps = split.probe_suite_steps(text)
        self.assertEqual(len(steps), 4, f"scope: {split.PROBE_JOB} has {len(steps)} probe suite steps")
        job_if = split.job_if_of(text, split.PROBE_JOB)
        self.assertTrue(split.eval_value(job_if, "merge_group", "false", values=got, needs=("scope",), results={"scope": "success"}, action="checks_requested"),
                        f"{split.PROBE_JOB} is skipped on the queue run of this close: {got}")
        self.assertEqual([split.step_runs(st, got) for st in steps], [True] * 4,
                         f"a probe suite shard is skipped on the queue run of this close: {got}")

    def test_a_comment_only_push_after_a_green_head_that_closes_the_debt_keeps_the_shards(self):
        facts = {}
        got = run([PY_PATH], existing=self.SUITES, moves={self.DEBT: None}, base_texts={self.DEBT: self.debt(f"`{self.WHOLE}` passes.")},
                  green=[PY_PATH], green_contents={PY_PATH: "# old note\n"}, contents={PY_PATH: "# new note\n"}, facts=facts)
        self.assertEqual(facts.get("delta"), [PY_PATH], f"scope: the delta from GREEN_HEAD is not the comment change alone: {facts}")
        self.assertIs(facts.get("ancestor"), True, f"scope: GREEN_HEAD is not an earlier head of HEAD: {facts}")
        self.assertShardsRun(got, "a comment-only push on a change that closes the debt")

    def test_a_close_whose_base_text_cannot_be_read_starts_the_shards(self):
        text = self.debt(f"`{self.OTHER}` passes.")  # names another suite, so only the failed read can turn the flag on
        for event in ("merge_group", "pull_request"):
            with self.subTest(event=event):
                self.assertShardsRun(self.closing(text, event, unread=[self.DEBT]), "a debt close with an unreadable base text")

    def assertNoShards(self, got, event):
        self.assertEqual(got.get("checks_guard"), "false", f"the guard shards start for no whole-suite close: {got}")
        self.assertEqual(got.get("records_only_skip"), "false", f"records_only_skip moved: {got}")
        short = "true" if event == "pull_request" else "false"
        self.assertEqual(got.get(split.SHORT_RUN_OUTPUT), short, f"{split.SHORT_RUN_OUTPUT} moved off {short}: {got}")

    # Controls: no whole-suite close, so no shard has a proof to give.
    def test_a_change_that_closes_no_whole_guard_suite_debt_keeps_the_shards_off(self):
        whole = f"`{self.WHOLE}` passes."
        closed = (("another suite", self.debt(f"`{self.OTHER}` passes.")),
                  ("one case of the guard suite", self.debt(f"`{self.WHOLE}::Name` passes.")),
                  ("the suite named outside Retire", self.debt("The thing is gone.", what=f"See `{self.WHOLE}`.",
                                                               after=f"\nThe history is in `{self.WHOLE}`.\n")))
        for event in ("merge_group", "pull_request"):
            for label, text in closed:
                with self.subTest(closed=label, event=event):
                    self.assertNoShards(self.closing(text, event), event)
            with self.subTest("an edited debt", event=event):
                self.assertNoShards(run([self.DEBT], event=event, existing=[*self.SUITES, self.DEBT],
                                        base_texts={self.DEBT: self.debt(whole)}), event)
            with self.subTest("an added debt", event=event):
                self.assertNoShards(run([self.DEBT], event=event, existing=self.SUITES, contents={self.DEBT: self.debt(whole)}), event)

    # Control: the comment-only shortcut still skips the suites when the closed debt names another suite.
    def test_a_comment_only_push_that_closes_another_suites_debt_still_skips(self):
        got = run([PY_PATH], existing=self.SUITES, moves={self.DEBT: None}, base_texts={self.DEBT: self.debt(f"`{self.OTHER}` passes.")},
                  green=[PY_PATH], green_contents={PY_PATH: "# old note\n"}, contents={PY_PATH: "# new note\n"})
        self.assertEqual((got.get("records_only_skip"), got.get("checks_guard")), ("true", "false"), f"the shortcut moved: {got}")


if __name__ == "__main__":
    unittest.main()
