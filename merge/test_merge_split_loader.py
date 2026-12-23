#!/usr/bin/env python3
"""Suite for the merge tool's family split (decision merge-split-by-family).

Run: python3 merge/test_merge_split_loader.py

A family moves from merge/merge.py into a flat sibling merge/merge_<family>.py. merge.py loads the sibling with load_family, binds
each name the family defines (`name = <handle>.name`), and the family reads merge.py's names through a view. Each case reads the
files with ast: merge.py's load_family calls name the family files and its rebinds, and the rest is derived from those files, never
a list kept here, except the move sets: the audit set (case i), and the lost-work, queue, ready-pass, review log, review read, host, PR ledger and lock sets (cases h, m, n, o, p, q, r, s) stay here on
purpose, since reading them from their family file would check that file against itself. The cases pin that:
  (a) each family file exists, and each name merge.py rebinds from it is defined in it (identity);
  (b) two copies of merge.py loaded by path each keep their own family module, and that module reads its own copy's names;
  (c) no family file imports merge;
  (d) a family binds no name merge.py keeps itself, so a split name cannot reach one binding only;
  (e) no test patch reaches nothing: a patch on merge names no name a family file reads itself (side one); a patch through a family
      handle, merge.<handle>, names no name merge.py's own code reads and no name a sibling family reads as _m.<name>, and a patch
      through merge.<x> names a name merge.py binds (side two);
  (f) the scan reads each way a name is set on merge or on a part of it: a patch, patch.multiple, setattr, an assignment, and a
      patch string, with a literal name read through the module's string constants, and a patch whose owner one tuple conditional
      binds (each arm pairs its own owner and name);
  (g) merge.py loads each later family the decision names: the prose judge family and the audit family.
  (h) merge.py loads the lost-work family as _lw, rebinds each of its 19 names from _lw, and binds none of them any other way.
  (i) the audit family's handle `_ap` names its file; its file defines the 19 names of the audit move set, and merge.py rebinds each
      of them from the handle and binds none of them any other way.
  (j) merge.py binds the main-run family, merge/merge_main_run.py, to the handle `_mr`, which the re-pointed patches read through;
  (k) every name a family file binds, other than its view `_m`, is rebound on merge as `name = <handle>.name`, so merge.<name> exists;
  (l) merge.py binds each name it rebinds from the main-run handle `_mr` only that way, so no main-run name has a second bind.
  (m) merge.py loads the queue family through its handle `_q`, and binds each queue name only from `_q`.
  (n) merge.py loads the ready pass family, merge/merge_ready_pass.py, as `_rp`; that file defines each of its 60 names; merge.py rebinds
      exactly those 60 from `_rp` and binds none of them any other way.
  (o) merge.py loads the review log parser family as `_rl`, rebinds exactly its 18 names from it, and binds none of them any other way.
  (p) merge.py loads the review log reader family, merge/merge_review_read.py, as `_rr`, rebinds exactly its 34 names from it, and binds none
      of them any other way.
  (q) merge.py loads the host family, merge/merge_host.py, as `_ho`, rebinds exactly `Host` from it, and binds `Host` no other way.
  (r) merge.py loads the PR ledger family, merge/merge_pr_ledger.py (the PR list and release readers), as `_pl`, rebinds exactly its 15
      names from it, and binds none of them any other way.
  (s) merge.py loads the lock family, merge/merge_lock.py, as `_lk`, rebinds exactly its 17 names from it, and binds none of them any other way.
A family's class is tied to its file through a method's code object: load_family registers no module, so inspect.getfile cannot.
Cost: one subprocess (the by-path loader, run with -I); no temp files beyond the run folder; copies of merge.py load in this process.
"""
import ast
import contextlib
import glob
import importlib.util
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import uuid

import merge  # noqa: E402  merge/merge.py; this file's folder is on sys.path when the file runs
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lint"))  # append: no lint module shadows one this suite imports
import _test_temp  # noqa: E402  the run folder for the sibling text the scan reads (lint/_test_temp.py)
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "testing"))  # append: no testing module shadows one this suite imports
import merge_tool_copy  # noqa: E402  the family files merge.py loads, read from its load_family calls (testing/merge_tool_copy.py)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
MERGE_PY = os.path.join(HERE, "merge.py")
TEST_FILES = os.path.join(HERE, "test_*.py")
NO_TREE = os.path.join(HERE, "no-such-tree")  # a path git cannot enter: a probe whose sh is not patched stops at once, with no read of a repo
SHA = "a" * 40
PROSE_JUDGE_FAMILY = "merge/merge_prose_judge.py"  # the second family the decision names: merge.py loads it with load_family
LOST_WORK_FAMILY = "merge/merge_lost_work.py"  # the lost-work family: merge.py loads it as LOST_WORK_HANDLE
LOST_WORK_HANDLE = "_lw"
LOST_WORK_NAMES = (  # the 19 names the lost-work cut moves (decision merge-split-by-family): footer_session and the lost-work code's 18 names
    "footer_session", "review_tally", "reviewed_lines", "reviewed_json", "LOST_WORK_OWNER", "LOST_WORK_UNKNOWN_OWNER",
    "LOST_WORK_DONE_HOURS", "LOST_WORK_IDLE_HOURS", "lost_work_branches", "lost_work_rows", "VERDICT_COLUMNS", "LEDGER_VERDICTS",
    "LEDGER_UNKNOWN", "LEDGER_FIELDS", "read_verdicts", "read_subsumed", "LOST_WORK_UNKNOWN_LINE", "reviewed_ledger", "reviewed_block",
)
AUDIT_FAMILY = "merge/merge_audit_prs.py"  # the fourth family the decision names: the audit and status-label code, which merge.py loads as _ap
AUDIT_HANDLE = "_ap"
# The 19 names the audit family moves (decision merge-split-by-family). No file derives them, so case (i) pins them: the file
# defines each one, and merge.py rebinds each one from the handle. Reading them from the family file would check it against itself.
AUDIT_MOVE_SET = (
    "TYPE_LABELS", "TYPE_DOCS", "TYPE_SCREENS", "TYPE_PLUMBING", "pr_types", "apply_label_diff", "sync_type_labels",
    "REPLACED_SINCE", "STATUS_SINCE", "STATUS_LABEL_CITE", "STATUS_WRITE_OPEN", "STATUS_WRITE_HELD", "audit_pulls",
    "audit_type_labels", "STATUS_WHY", "pr_status", "status_of", "audit_status_labels", "audit_prs",
)
MAIN_RUN_FAMILY = "merge/merge_main_run.py"  # the fifth family: the main-run verdict readers (decision merge-split-by-family)
MAIN_RUN_HANDLE = "_mr"  # the handle merge.py binds that family to: `_mr = load_family("merge_main_run.py")`
QUEUE_FAMILY = "merge/merge_queue.py"  # the queue and enqueue family (decision merge-split-by-family)
QUEUE_MOVED = ("queue_hint", "take_out_refusal", "take_out", "queue_section_clash", "queue_clash", "enqueue_step", "queue_merged",
               "QUEUED_LINE", "AUTO_MERGE_LINE", "AUTO_MERGE_CALL")  # the names that family takes from merge.py: the move set is the claim kept here
READY_PASS_FAMILY = "merge/merge_ready_pass.py"  # the seventh family: the ready pass, `merge N --ready` and the code only it calls (decision merge-split-by-family)
READY_PASS_HANDLE = "_rp"  # the handle merge.py binds that family to: `_rp = load_family("merge_ready_pass.py")`
READY_PASS_MOVE_SET = (  # the 60 names of the ready pass family: the 58 its cut moved out of merge.py (decision merge-split-by-family) and 2 added in the family file, in merge.py's rebind order
    "DRAFT_CITE", "PRE_READY_CLASH_SCOPE", "PRE_READY_REPORT_LINES", "READY_CHECKS_CITE", "READY_PASS_FMT",
    "READY_PASS_SKIPPED_FMT", "READY_NO_CHECKS_LINE", "READY_DRY_FMT", "READY_UNCHECKED_FMT", "READY_RECORDS_CURRENT_FMT",
    "READY_RECORDS_PUSHED_FMT", "READY_PAGE_FIRST_FMT", "READY_MERGED_FMT", "READY_CLAIM_STOP_FMT", "READY_LINE_FIELDS",
    "ready_line_pattern", "RECORDS_STEP", "READY_JOB_PREFIX", "ACTION_NOT_RUN_DETAIL", "SCOPE_SKIP_DETAIL", "READY_CHEAP_FLAGS",
    "READY_CHEAPER_FAILED_DETAIL", "READY_HELD_DETAIL", "CHEAP_UNSTARTED_LINE", "step_skip", "STEP_LINE", "step_verdicts",
    "debt_verdict", "CLASH_ROW_NAME", "clash_verdict", "ready_job_groups", "ready_diff_rows", "ready_list_at_head",
    "base_read_phrases", "pre_ready_rows", "run_ready_checks", "close_replaced", "open_merge_worktree", "fast_checks",
    "draft_run_verdict", "DRAFT_READY_NOT_READ", "bare_row", "ReadyLoad", "ready_load_word", "ready_busy_text",
    "records_body_covered", "draft_ready_read", "draft_ready_covered", "head_has_draft_workflow", "closes_a_debt",
    "queue_judges_close", "READY_CLOSE_QUEUED_LINE",
    "READY_WAITING_REMEDY", "READY_WAITING_PASS_FMT", "READY_BUSY_WAITING_FMT", "READY_BUSY_UNFINISHED_FMT",
    "ready_checks_while_waiting", "draft_step", "READY_PAGE_CLEANUP_SECONDS", "ready_page_state",
)


class Reached(Exception):
    """Raised by a spy in place of sh or refuse_full_disk: the probe has reached the copy's own name."""


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def parse(path):
    return ast.parse(read(path), path)


def sibling_text_file(text):
    """A file in this run's folder that holds `text` as a family file's source: the scan reads a family file by its text."""
    folder = tempfile.mkdtemp(dir=_test_temp.run_folder())
    path = os.path.join(folder, "merge_lane_lint.py")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def defined_file(obj):
    """-> the file that defines `obj`. A class of a family file has no file for inspect.getfile, since its module is not in sys.modules,
    so a class is read from its first function's code. A decorator such as contextlib.contextmanager is unwrapped first."""
    import inspect  # inside: the by-path probe embeds this function's source
    if inspect.isclass(obj):
        for value in vars(obj).values():
            if inspect.isfunction(value):
                return inspect.unwrap(value).__code__.co_filename
    return inspect.getfile(inspect.unwrap(obj))


def load_copy(tag):
    """merge.py loaded by its path under a unique module name, as hooks/guard_merge.py merge_module loads it. sys.path is put back, since
    merge.py puts its own hooks folder first on it. -> the module."""
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location("merge_copy_%s_%s" % (tag, uuid.uuid4().hex), MERGE_PY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = saved
    return module


def module_scope(tree):
    """-> the statements that run at module scope: the body, and the bodies of its if, try, with, for and while statements (merge.py binds
    _nowindow in a try), never a def's or a class's own body."""
    out, stack = [], list(tree.body)
    while stack:
        node = stack.pop(0)
        out.append(node)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for field in ("body", "orelse", "finalbody", "handlers"):
            for child in getattr(node, field, None) or []:
                stack.extend(child.body if isinstance(child, ast.ExceptHandler) else [child])
    return out


def family_handles(merge_tree):
    """-> {handle: merge/<file>} for each `<handle> = load_family("<file>")` at merge.py's top level (ast)."""
    handles = {}
    for node in module_scope(merge_tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "load_family" \
                and node.value.args and isinstance(node.value.args[0], ast.Constant):
            handles[node.targets[0].id] = "merge/" + node.value.args[0].value
    return handles


def family_map(merge_tree):
    """-> {handle: (merge/<file>, that file's ast)} for each family handle merge.py binds."""
    return {handle: (rel, parse(os.path.join(REPO, rel))) for handle, rel in family_handles(merge_tree).items()}


def is_rebind(node, handle):
    """-> the name a statement binds from a family handle when it is `name = <handle>.name`, else None."""
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
            and isinstance(node.value, ast.Attribute) and isinstance(node.value.value, ast.Name) \
            and node.value.value.id == handle and node.value.attr == node.targets[0].id:
        return node.targets[0].id
    return None


def rebound(merge_tree, handle):
    """-> the names merge.py binds from a family handle: `name = <handle>.name` at its top level."""
    return [name for node in module_scope(merge_tree) for name in [is_rebind(node, handle)] if name]


def binds_other_than(merge_tree, names, handle):
    """-> the names of `names` that merge.py binds at its top level some way other than `name = <handle>.name`, sorted. A second bind
    splits the name: which one a patch reaches depends on their order."""
    return sorted({name for name, node in top_binding_nodes(merge_tree) if name in names and is_rebind(node, handle) != name})


def top_binding_nodes(tree):
    """-> (name, statement) for each name a module binds at its top level, one pair per bind: defs, classes, assignments and imports, all
    of them. An import counts: a family's own `import time` would leave a patch of merge.time reaching nothing."""
    pairs = []
    for node in module_scope(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            pairs.append((node.name, node))
        elif isinstance(node, ast.Assign):
            pairs += [(n.id, node) for target in node.targets for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            pairs.append((node.target.id, node))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            pairs += [((a.asname or a.name).split(".")[0], node) for a in node.names if a.name != "*"]
    return pairs


def top_defines(tree):
    """-> the names a module defines at its top level with a def, a class or an assignment (not its imports)."""
    names = set()
    for node in module_scope(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                names.update(n.id for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def top_binds(tree):
    """-> the names a module binds at its top level (top_binding_nodes, without the statements)."""
    return {name for name, _ in top_binding_nodes(tree)}


def family_names(tree):
    """-> the names a family file gives merge.py to rebind: its top-level defines, less `_m`, the view the family reads merge's names through."""
    return top_defines(tree) - {"_m"}


def top_defs(tree):
    """-> the names of the functions and classes a module defines at its top level."""
    return {node.name for node in module_scope(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def merge_keeps(merge_tree, families):
    """-> the names merge.py binds itself: its top-level binds that no family handle rebinds (a name merge.py keeps)."""
    rebinds = {name for handle in families for name in rebound(merge_tree, handle)}
    return top_binds(merge_tree) - rebinds


def served_by_getattr(merge_tree):
    """-> the names merge.py's module __getattr__ answers: the strings it tests `name` against, and the keys of each top-level dict it tests
    `name` in (LOCK_LIMIT_ROWS). A family may read one of these through its view, as it reads a name merge.py binds."""
    getter = next((n for n in module_scope(merge_tree) if isinstance(n, ast.FunctionDef) and n.name == "__getattr__"), None)
    if getter is None:
        return set()
    dicts = {}
    for stmt in module_scope(merge_tree):
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name) and isinstance(stmt.value, ast.Dict):
            dicts[stmt.targets[0].id] = [k.value for k in stmt.value.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    served = set()
    for node in ast.walk(getter):
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) and node.left.id == "name":
            for op, comp in zip(node.ops, node.comparators):
                if isinstance(op, ast.Eq) and isinstance(comp, ast.Constant) and isinstance(comp.value, str):
                    served.add(comp.value)
                elif isinstance(op, ast.In) and isinstance(comp, ast.Name):
                    served.update(dicts.get(comp.id, []))
    return served


def family_reads(tree):
    """-> the names a module binds at its own top level and reads (a Name Load anywhere in it): what it reads through its own global."""
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)} & top_binds(tree)


def merge_reads(merge_tree):
    """-> every name merge.py's own code reads through its global (a Name Load anywhere in merge.py)."""
    return {n.id for n in ast.walk(merge_tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def view_reads(tree):
    """-> the names a family file reads through its view of merge.py, as `_m.<name>`."""
    return {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "_m"}


def is_patch(node):
    return (isinstance(node, ast.Name) and node.id == "patch") or (isinstance(node, ast.Attribute) and node.attr == "patch")


def merge_aliases(tree):
    return {"merge"} | {a.asname for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names if a.name == "merge" and a.asname}


def holder_of(node, aliases):
    """-> 'merge' when `node` is merge (or an `import merge as x` name of it), 'merge.<attr>' for an attribute of that module, a deeper
    dotted holder for a further attribute, else None."""
    if isinstance(node, ast.Name) and node.id in aliases:
        return "merge"
    if isinstance(node, ast.Attribute):
        inner = holder_of(node.value, aliases)
        return inner + "." + node.attr if inner else None
    return None


def literal_values(node, call, tree):
    """-> the strings `node` can be where `call` is, or None when the scan cannot read them. A string literal is its own value. A name is
    the string each literal loop around the call gives it, or else a module-level string constant."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if not isinstance(node, ast.Name):
        return None
    values = []
    for loop in (n for n in ast.walk(tree) if isinstance(n, ast.For)):
        if not any(c is call for stmt in loop.body for c in ast.walk(stmt)):
            continue
        if isinstance(loop.target, ast.Name) and loop.target.id == node.id:
            index = None
        elif isinstance(loop.target, ast.Tuple) and any(isinstance(t, ast.Name) and t.id == node.id for t in loop.target.elts):
            index = [t.id if isinstance(t, ast.Name) else None for t in loop.target.elts].index(node.id)
        else:
            continue
        if not isinstance(loop.iter, (ast.Tuple, ast.List)):
            return None
        for elt in loop.iter.elts:
            pick = elt if index is None else (elt.elts[index] if isinstance(elt, ast.Tuple) and len(elt.elts) > index else None)
            if not (isinstance(pick, ast.Constant) and isinstance(pick.value, str)):
                return None
            values.append(pick.value)
    if values:
        return values
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == node.id:
            if isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                return [stmt.value.value]
    return None


def scope_of(tree, node):
    """-> the innermost function that holds `node`, else the module."""
    holders = [f for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.lineno <= node.lineno <= f.end_lineno]
    return max(holders, key=lambda f: f.lineno, default=tree)


def branch_list(value):
    """-> the values one assignment can give: each arm of a conditional expression, nested arms included."""
    if isinstance(value, ast.IfExp):
        return branch_list(value.body) + branch_list(value.orelse)
    return [value]


def tuple_bound_pairs(tree, call, owner, name):
    """-> (owner_expr, name_expr) pairs that one tuple assignment in the scope of `call` gives: `owner, name = (a, b)`, or with a conditional
    value, `owner, name = (a, b) if c else (d, e)`. Each arm pairs its own two elements, so no arm mixes with another."""
    pairs = []
    for stmt in ast.walk(scope_of(tree, call)):
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Tuple):
            continue
        slots = [t.id if isinstance(t, ast.Name) else None for t in stmt.targets[0].elts]
        if owner not in slots or name not in slots:
            continue
        i, j = slots.index(owner), slots.index(name)
        for arm in branch_list(stmt.value):
            if isinstance(arm, ast.Tuple) and len(arm.elts) == len(slots):
                pairs.append((arm.elts[i], arm.elts[j]))
    return pairs


def merge_patch_targets(tree, path):
    """-> (targets, gaps). targets: (where, holder, name) for each set of a name on merge or on a part of it: a patch.object(<holder>, name),
    patch.multiple(<holder>, name=...), patch("merge.<...>.name"), an assignment `<holder>.name = ...` (also `+=` and annotated),
    or setattr(<holder>, name, ...). <holder> is 'merge', 'merge.<attr>' or deeper, the dotted part of merge the set reaches.
    gaps: each such set whose name literal_values cannot read, and each patch.multiple ** dict."""
    aliases = merge_aliases(tree)
    targets, gaps = [], []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            where = "%s:%d" % (path, node.lineno)
            for top in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                if isinstance(top, ast.Attribute):
                    holder = holder_of(top.value, aliases)
                    if holder:
                        targets.append((where, holder, top.attr))
            continue
        if not isinstance(node, ast.Call) or not node.args:
            continue
        where = "%s:%d" % (path, node.lineno)
        func, first = node.func, node.args[0]
        holder = holder_of(first, aliases)
        if isinstance(func, ast.Attribute) and func.attr == "object" and is_patch(func.value) and holder and len(node.args) > 1:
            values = literal_values(node.args[1], node, tree)
            if values is None:
                gaps.append(where + " patches a name this scan cannot read")
            else:
                targets.extend((where, holder, v) for v in values)
        elif isinstance(func, ast.Attribute) and func.attr == "object" and is_patch(func.value) and isinstance(first, ast.Name) \
                and len(node.args) > 1 and isinstance(node.args[1], ast.Name):
            for owner_arm, name_arm in tuple_bound_pairs(tree, node, first.id, node.args[1].id):
                arm_holder = holder_of(owner_arm, aliases)
                if arm_holder:
                    values = literal_values(name_arm, node, tree)
                    if values is None:
                        gaps.append(where + " patches a name this scan cannot read")
                    else:
                        targets.extend((where, arm_holder, v) for v in values)
        elif is_patch(func) and isinstance(first, ast.Constant) and isinstance(first.value, str):
            parts = first.value.split(".")
            if parts[0] in aliases and len(parts) >= 2:
                targets.append((where, ".".join(["merge"] + parts[1:-1]), parts[-1]))
        elif isinstance(func, ast.Attribute) and func.attr == "multiple" and is_patch(func.value) and holder:
            for kw in node.keywords:
                if kw.arg is None:
                    gaps.append(where + " patches names through a ** dict this scan cannot read")
                else:
                    targets.append((where, holder, kw.arg))
        elif isinstance(func, ast.Name) and func.id == "setattr" and holder and len(node.args) > 1:
            values = literal_values(node.args[1], node, tree)
            if values is None:
                gaps.append(where + " sets a name this scan cannot read")
            else:
                targets.extend((where, holder, v) for v in values)
    return targets, gaps


def patch_targets_of_tests():
    """-> (targets, gaps) over every test file in merge/, the set the patch scan reads."""
    targets, gaps = [], []
    for path in sorted(glob.glob(TEST_FILES)):
        found, unread = merge_patch_targets(ast.parse(read(path), path), path)
        targets.extend(found)
        gaps.extend(unread)
    return targets, gaps


def merge_side_findings(targets, families):
    """Side one: a patch on merge names a name a family file reads itself, so it reaches nothing in that file. -> one line per finding."""
    own_reads = set()
    for _, tree in families.values():
        own_reads |= family_reads(tree)
    return ["%s patches merge.%s, which a family file reads itself: the patch reaches nothing there" % (where, name)
            for where, holder, name in targets if holder == "merge" and name in own_reads]


def handle_side_findings(targets, merge_tree, families):
    """Side two: a patch through a family handle, merge.<handle>, names a name merge.py's own code or a sibling family's `_m.<name>` reads, so
    those readers never see it;
    a patch through merge.<x> with x that merge.py does not bind reaches nothing at all. -> one line per finding."""
    bound = top_binds(merge_tree)
    loaded = merge_reads(merge_tree)
    viewed = {handle: view_reads(tree) for handle, (_, tree) in families.items()}
    found = []
    for where, holder, name in targets:
        if holder == "merge":
            continue
        attr = holder.split(".")[1]
        if attr in families:
            if name in loaded or any(name in reads for handle, reads in viewed.items() if handle != attr):
                found.append("%s patches %s.%s, which merge.py's own code or a sibling family reads: the patch reaches nothing there"
                             % (where, holder, name))
        elif attr not in bound:
            found.append("%s patches %s.%s, and merge.py binds no %s: the patch reaches nothing" % (where, holder, name, attr))
    return found


class FamilyFiles(unittest.TestCase):
    def test_merge_py_has_one_handle_for_each_family_file(self):
        handles = sorted(set(family_handles(parse(MERGE_PY)).values()))
        self.assertEqual(handles, merge_tool_copy.family_files(REPO), "merge.py's load_family handles and its family files differ")

    def test_each_family_file_exists(self):
        for rel in merge_tool_copy.family_files(REPO):
            with self.subTest(file=rel):
                self.assertTrue(os.path.isfile(os.path.join(REPO, rel)), "merge.py loads %s, which is not a file" % rel)

    def test_merge_py_loads_each_later_family(self):
        loaded = merge_tool_copy.family_files(REPO)
        for rel in (PROSE_JUDGE_FAMILY, AUDIT_FAMILY, QUEUE_FAMILY):
            with self.subTest(file=rel):
                self.assertIn(rel, loaded, "merge.py loads no %s with load_family, so that family has not moved out of merge/merge.py" % rel)


class QueueFamilyMoveSet(unittest.TestCase):
    def test_merge_py_keeps_none_of_the_queue_names(self):
        # merge_keeps: the names merge.py binds itself, that no family handle rebinds. A moved name merge.py still defines is a split name.
        merge_tree = parse(MERGE_PY)
        kept = sorted(set(QUEUE_MOVED) & merge_keeps(merge_tree, family_map(merge_tree)))
        self.assertEqual(kept, [], "merge.py still defines %s, so the queue family has not moved them out of merge/merge.py" % ", ".join(kept))

    def test_queue_family_defines_each_moved_name(self):
        # A moved name must be defined by the family, so a rename or a dropped name in the family is named here, not found by a caller later.
        self.assertEqual(family_handles(parse(MERGE_PY)).get("_q"), QUEUE_FAMILY,
                         "merge.py loads no queue family through _q, so no family defines the moved names")
        missing = [name for name in QUEUE_MOVED if name not in top_defines(parse(os.path.join(REPO, QUEUE_FAMILY)))]
        self.assertEqual(missing, [], "%s does not define %s" % (QUEUE_FAMILY, ", ".join(missing)))

    def test_merge_py_binds_each_queue_name_only_from_the_queue_handle(self):
        # Named failure: merge.py binds a queue name itself as well as from _q, so the name has two binds and a patch reaches only one.
        own = binds_other_than(parse(MERGE_PY), QUEUE_MOVED, "_q")
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from _q" % ", ".join(own))


class AuditFamilyMoveSet(unittest.TestCase):
    def test_audit_family_file_defines_the_move_set(self):
        path = os.path.join(REPO, AUDIT_FAMILY)
        self.assertTrue(os.path.isfile(path), "%s is not a file: the audit and status-label names have not moved out of merge/merge.py" % AUDIT_FAMILY)
        missing = [name for name in AUDIT_MOVE_SET if name not in top_binds(parse(path))]
        self.assertEqual(missing, [], "%s does not define these moved names" % AUDIT_FAMILY)

    def test_merge_py_binds_the_audit_handle_to_its_family_file(self):
        handles = family_handles(parse(MERGE_PY))
        self.assertEqual(handles.get(AUDIT_HANDLE), AUDIT_FAMILY, "merge.py does not bind %s to %s with load_family" % (AUDIT_HANDLE, AUDIT_FAMILY))

    def test_merge_py_rebinds_each_moved_name_from_the_audit_handle(self):
        rebinds = set(rebound(parse(MERGE_PY), AUDIT_HANDLE))
        missing = [name for name in AUDIT_MOVE_SET if name not in rebinds]
        self.assertEqual(missing, [], "merge.py does not rebind these moved names from %s" % AUDIT_HANDLE)

    def test_merge_py_binds_each_moved_name_only_from_the_audit_handle(self):
        own = binds_other_than(parse(MERGE_PY), AUDIT_MOVE_SET, AUDIT_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), AUDIT_HANDLE))

    def test_merge_py_binds_the_main_run_family_to_the_mr_handle(self):
        # The handle is the name the re-pointed patches read the family through (`merge._mr.<name>`), so the name is part of the claim.
        bound = family_handles(parse(MERGE_PY)).get(MAIN_RUN_HANDLE)
        self.assertEqual(bound, MAIN_RUN_FAMILY,
                         "merge.py binds %s to %r, not to %s: the main-run verdict family has not moved out of merge/merge.py"
                         % (MAIN_RUN_HANDLE, bound, MAIN_RUN_FAMILY))


class MainRunFamilyBinds(unittest.TestCase):
    def test_merge_py_binds_each_main_run_name_only_from_the_mr_handle(self):
        # Named failure: merge.py binds a main-run name itself as well as from _mr, so the name has two binds and a patch reaches only one.
        # The names are the ones merge.py rebinds from the handle; case (k) already checks that the family file defines each of them.
        names = rebound(parse(MERGE_PY), MAIN_RUN_HANDLE)
        self.assertTrue(names, "merge.py rebinds no name from %s, so the main-run family has no names to check" % MAIN_RUN_HANDLE)
        own = binds_other_than(parse(MERGE_PY), names, MAIN_RUN_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), MAIN_RUN_HANDLE))


class ReadyPassFamilyMoveSet(unittest.TestCase):
    # The 60 names are pinned here, not derived: the family file and merge.py cannot say which names belong to it.
    def test_merge_py_loads_the_ready_pass_family_as_rp(self):
        bound = family_handles(parse(MERGE_PY)).get(READY_PASS_HANDLE)
        self.assertEqual(bound, READY_PASS_FAMILY,
                         "merge.py does not load %s as %s with load_family, so the ready pass has not moved out of merge/merge.py"
                         % (READY_PASS_FAMILY, READY_PASS_HANDLE))

    def test_ready_pass_family_file_defines_each_moved_name(self):
        path = os.path.join(REPO, READY_PASS_FAMILY)
        self.assertTrue(os.path.isfile(path), "%s is not a file: the ready pass names have not moved out of merge/merge.py" % READY_PASS_FAMILY)
        missing = [name for name in READY_PASS_MOVE_SET if name not in top_binds(parse(path))]
        self.assertEqual(missing, [], "%s does not define these moved names" % READY_PASS_FAMILY)

    def test_merge_py_rebinds_exactly_the_moved_names_from_rp(self):
        # Exact equality, not a subset: a name merge.py rebinds that the cut did not move, or a moved name it drops, both fail here.
        self.assertEqual(len(READY_PASS_MOVE_SET), 60, "the pinned set holds %d names, not the 60 of the ready pass family" % len(READY_PASS_MOVE_SET))
        self.assertEqual(sorted(rebound(parse(MERGE_PY), READY_PASS_HANDLE)), sorted(READY_PASS_MOVE_SET),
                         "merge.py does not rebind exactly the 60 ready pass names from %s" % READY_PASS_HANDLE)

    def test_merge_py_binds_each_moved_name_only_from_rp(self):
        # Named failure: merge.py binds a ready pass name itself as well as from _rp, so the name has two binds and a patch reaches only one.
        own = binds_other_than(parse(MERGE_PY), READY_PASS_MOVE_SET, READY_PASS_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), READY_PASS_HANDLE))


REVIEW_LOG_FAMILY = "merge/merge_review_log.py"  # the eighth family: the review log parser (decision merge-split-by-family)
REVIEW_LOG_HANDLE = "_rl"
REVIEW_LOG_MOVE_SET = (  # the 18 names the review log parser cut moves out of merge.py: 10 functions, then 8 constants
    "time_real", "grant_valid", "grant_pr", "review_body", "header_end", "parse_review", "unparsed_cause", "unparsed_note",
    "last_design_line", "review_next_round", "REVIEW_CI_LINE", "REVIEW_KIND_READ", "REVIEW_NETS", "REVIEW_MODEL",
    "REVIEW_ROUND_LINE", "REVIEW_GRANT", "REVIEW_GRANT_RULING", "REVIEW_FIX_VERDICTS",
)


class ReviewLogFamilyMoveSet(unittest.TestCase):
    # The 18 names are pinned here, not derived: the family file and merge.py cannot say which names the cut moves.
    def test_merge_py_loads_the_review_log_family_as_rl(self):
        bound = family_handles(parse(MERGE_PY)).get(REVIEW_LOG_HANDLE)
        self.assertEqual(bound, REVIEW_LOG_FAMILY,
                         "merge.py does not load %s as %s with load_family, so the review log parser has not moved out of merge/merge.py"
                         % (REVIEW_LOG_FAMILY, REVIEW_LOG_HANDLE))

    def test_merge_py_rebinds_exactly_the_moved_names_from_rl(self):
        self.assertEqual(len(REVIEW_LOG_MOVE_SET), 18, "the pinned move set holds %d names, not the 18 the cut moves" % len(REVIEW_LOG_MOVE_SET))
        self.assertEqual(sorted(rebound(parse(MERGE_PY), REVIEW_LOG_HANDLE)), sorted(REVIEW_LOG_MOVE_SET),
                         "merge.py does not rebind exactly the 18 review log parser names from %s" % REVIEW_LOG_HANDLE)

    def test_merge_py_binds_each_moved_name_only_from_rl(self):
        # Named failure: merge.py binds a moved name itself as well as from _rl, so the name has two binds and a patch reaches only one.
        own = binds_other_than(parse(MERGE_PY), REVIEW_LOG_MOVE_SET, REVIEW_LOG_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), REVIEW_LOG_HANDLE))


REVIEW_READ_FAMILY = "merge/merge_review_read.py"  # the ninth family: the review log readers (decision merge-split-by-family)
REVIEW_READ_HANDLE = "_rr"
REVIEW_READ_MOVE_SET = (  # the 33 names the review log reader cut moves out of merge.py: lint comment, review state, carry, lint verdict
    "lint_body", "lint_state", "lint_heads", "lint_passed", "LINT_NOT_READY",
    "review_round_model", "review_policy", "review_state", "older_start_record", "pr_had_head",
    "restart_remedies", "ruling_cite_unproven", "REVIEW_SURVIVAL_UNKNOWN", "live_review_state", "own_records",
    "REVIEW_MERGE_WALK", "merge_state", "clean_merges_after", "REPLACES_LINE", "replaces_source",
    "tree_of", "same_tree", "CARRY_BY_TREE", "CARRY_BY_MERGE", "fetch_main_once", "carries_by_tree", "carry_source",
    "lint_carried", "lint_carrying_head", "source_lint_passed", "lint_check", "lint_verdict", "lint_proves_head",
)


class ReviewReadFamilyMoveSet(unittest.TestCase):
    # The 33 names are pinned here, not derived: the family file and merge.py cannot say which names the cut moves.
    def test_merge_py_loads_the_review_read_family_as_rr(self):
        bound = family_handles(parse(MERGE_PY)).get(REVIEW_READ_HANDLE)
        self.assertEqual(bound, REVIEW_READ_FAMILY,
                         "merge.py does not load %s as %s with load_family, so the review log readers have not moved out of merge/merge.py"
                         % (REVIEW_READ_FAMILY, REVIEW_READ_HANDLE))

    def test_merge_py_rebinds_exactly_the_moved_names_from_rr(self):
        self.assertEqual(len(REVIEW_READ_MOVE_SET), 33, "the pinned move set holds %d names, not the 33 the cut leaves" % len(REVIEW_READ_MOVE_SET))
        self.assertEqual(sorted(rebound(parse(MERGE_PY), REVIEW_READ_HANDLE)), sorted(REVIEW_READ_MOVE_SET),
                         "merge.py does not rebind exactly the 33 review log reader names from %s" % REVIEW_READ_HANDLE)

    def test_merge_py_binds_each_moved_name_only_from_rr(self):
        # Named failure: merge.py binds a moved name itself as well as from _rr, so the name has two binds and a patch reaches only one.
        own = binds_other_than(parse(MERGE_PY), REVIEW_READ_MOVE_SET, REVIEW_READ_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), REVIEW_READ_HANDLE))


HOST_FAMILY = "merge/merge_host.py"  # the tenth family: the class Host, the GitHub half of the merge tool (decision merge-split-by-family)
HOST_HANDLE = "_ho"
HOST_MOVE_SET = ("Host",)  # the one name the host cut moves out of merge.py


class HostFamilyMoveSet(unittest.TestCase):
    # The name is pinned here, not derived: the family file and merge.py cannot say which names the cut moves.
    def test_merge_py_loads_the_host_family_as_ho(self):
        bound = family_handles(parse(MERGE_PY)).get(HOST_HANDLE)
        self.assertEqual(bound, HOST_FAMILY, "merge.py does not load %s as %s with load_family, so the class Host has not moved out of merge/merge.py"
                         % (HOST_FAMILY, HOST_HANDLE))

    def test_merge_py_rebinds_exactly_host_from_ho(self):
        self.assertEqual(sorted(rebound(parse(MERGE_PY), HOST_HANDLE)), sorted(HOST_MOVE_SET),
                         "merge.py does not rebind exactly Host from %s" % HOST_HANDLE)

    def test_merge_py_binds_host_only_from_ho(self):
        # Named failure: merge.py keeps its own class Host as well as the rebind, so a patch reaches only one of the two.
        own = binds_other_than(parse(MERGE_PY), HOST_MOVE_SET, HOST_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), HOST_HANDLE))


PR_LEDGER_FAMILY = "merge/merge_pr_ledger.py"  # the eleventh family: the PR list and release readers (decision merge-split-by-family)
PR_LEDGER_HANDLE = "_pl"
# The 15 names the PR ledger cut moves out of merge.py. rollup_green stays in merge.py.
PR_LEDGER_MOVE_SET = (
    "PR_STATE_AGE_HOURS", "PR_HOLD_LABELS", "PR_BATCH_LABEL", "PR_RECORD_STATES", "PR_WAITS_LINE", "gh_epoch", "pr_waits_item",
    "pr_next_round", "pr_event_label", "pr_next_act", "reviewed_read", "RELEASE_LINT_OK", "RELEASE_LINT_UNKNOWN_NOTE",
    "RELEASE_READ_ERRORS", "release_check",
)


class PrLedgerFamilyMoveSet(unittest.TestCase):
    # The 15 names are pinned here, not derived: the family file and merge.py cannot say which names the cut moves.
    def test_merge_py_loads_the_pr_ledger_family_as_pl(self):
        bound = family_handles(parse(MERGE_PY)).get(PR_LEDGER_HANDLE)
        self.assertEqual(bound, PR_LEDGER_FAMILY,
                         "merge.py does not load %s as %s with load_family, so the PR list and release readers have not moved out of merge/merge.py"
                         % (PR_LEDGER_FAMILY, PR_LEDGER_HANDLE))

    def test_merge_py_rebinds_exactly_the_moved_names_from_pl(self):
        self.assertEqual(len(PR_LEDGER_MOVE_SET), 15, "the pinned move set holds %d names, not the 15 the cut moves" % len(PR_LEDGER_MOVE_SET))
        self.assertEqual(sorted(rebound(parse(MERGE_PY), PR_LEDGER_HANDLE)), sorted(PR_LEDGER_MOVE_SET),
                         "merge.py does not rebind exactly the 15 PR ledger names from %s" % PR_LEDGER_HANDLE)

    def test_merge_py_binds_each_moved_name_only_from_pl(self):
        # Named failure: merge.py binds a moved name itself as well as from _pl, so the name has two binds and a patch reaches only one.
        own = binds_other_than(parse(MERGE_PY), PR_LEDGER_MOVE_SET, PR_LEDGER_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), PR_LEDGER_HANDLE))


LOCK_FAMILY = "merge/merge_lock.py"  # the twelfth family: the merge lock (decision merge-split-by-family)
LOCK_HANDLE = "_lk"
# The 17 names the lock cut moves out of merge.py. pid_alive and take_merge_lock stay in merge.py.
LOCK_MOVE_SET = (
    "SESSION_MAX", "LOCK_MARGIN", "LOCK_MAX_HOLD", "lock_ref", "old_lock_ref", "refuse_old_lock", "boot_stamp", "same_boot",
    "lock_message", "expiry_of", "holder_text", "holder_state", "refuse_or_take_over", "release_on_signals", "Lock", "GitLock", "GhLock",
)


class LockFamilyMoveSet(unittest.TestCase):
    # The 17 names are pinned here, not derived: the family file and merge.py cannot say which names the cut moves.
    def test_merge_py_loads_the_lock_family_as_lk(self):
        bound = family_handles(parse(MERGE_PY)).get(LOCK_HANDLE)
        self.assertEqual(bound, LOCK_FAMILY, "merge.py does not load %s as %s with load_family, so the merge lock has not moved out of merge/merge.py"
                         % (LOCK_FAMILY, LOCK_HANDLE))

    def test_merge_py_rebinds_exactly_the_moved_names_from_lk(self):
        self.assertEqual(len(LOCK_MOVE_SET), 17, "the pinned move set holds %d names, not the 17 the cut moves" % len(LOCK_MOVE_SET))
        self.assertEqual(sorted(rebound(parse(MERGE_PY), LOCK_HANDLE)), sorted(LOCK_MOVE_SET),
                         "merge.py does not rebind exactly the 17 lock names from %s" % LOCK_HANDLE)

    def test_merge_py_binds_each_moved_name_only_from_lk(self):
        # Named failure: merge.py binds a moved name itself as well as from _lk, so the name has two binds and a patch reaches only one.
        own = binds_other_than(parse(MERGE_PY), LOCK_MOVE_SET, LOCK_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), LOCK_HANDLE))


# The later families, one row each (decision merge-split-by-family): handle -> (family file, the names its cut moves out of merge.py).
LATER_MOVE_SETS = {
    "_al": ("merge/merge_after_land.py", (
        "holder", "ff_main", "_keep_words", "remove_held_tree", "cut_branch", "cut_local", "after_merge", "finish_after_merge",
        "after_merge_lock", "after_landed", "JUDGE_FLAGS_MARKER", "save_judge_flags", "after_lock",
    )),
    "_nt": ("merge/merge_net.py", (
        "GH_API_TAIL", "NOT_FOUND", "AUTH_REJECTED", "is_net", "_HEAD_BLOCK", "split_headers", "_ROUTE_REPO", "_ROUTE_SHA",
        "_ROUTE_NUM", "route_template", "HOSTS_MADE", "route_cost_line", "has_next_link", "_seconds", "rate_wait", "retry_net",
        "APP_CITE", "APP_ROUTES", "APP_REFUSED", "_APP_TOKENS", "_APP_LOCK", "reset_app_state", "mint_app_token", "app_token",
        "drop_app_token",
    )),
    "_hl": ("merge/merge_heal.py", (
        "merge_read", "holds_base", "off_main_pages", "page_conflict_only", "page_repair", "push_branch", "origin_head",
        "revert_claim", "stale_page_remedy", "base_merge_message", "merge_base_in", "base_merge_commit", "heals_stale_page",
        "proven_head", "relayed_head_holds", "merged_page_stale", "take_base_page", "drop_pages", "REPAIR_UNCHANGED", "heal_page",
        "HEAL_BLOCKED", "HEAL_BLOCKED_LIST", "wait_healed_head",
    )),
    "_tr": ("merge/merge_trees.py", (
        "LANE_LINT_LOCK_MARK", "MERGE_LOCK", "RUN_FOLDER", "_descends_from", "RUN_COPY", "folder_owner", "PF_KTHREAD",
        "kernel_thread", "held_by_live_process", "WINDOWS_DEAD_PID_DEBT", "sweep_dead_folders", "sweep_dead_trees",
        "add_worktree", "add_lane_lint_worktree", "other_lane_lint_pids", "drop_worktree",
    )),
    "_rc": ("merge/merge_records.py", (
        "node_stamp", "stamp_stop", "base_stamp", "base_stamp_config", "head_claim", "claim_only", "PAGE_SUBJECT",
        "GENERATOR_REL", "_GENERATOR", "_CLAIM_COMMAND", "VERIFIED_CLAIM", "VERIFIED_PAGE", "_CATALOG_GENERATOR",
        "VERIFIED_PAGES", "VERIFIED_BASE_PAGE", "beyond_records", "page_only", "PAGE_CLEANUP_SECONDS", "committed_page",
        "pages_generated", "concepts_generated", "page_is_generated", "head_under_claims", "claim_under_head", "own_claim",
        "do_claim", "identity", "commit_claim", "rebuild_records", "tracked_pages", "pages_dropped_by_base", "head_generator",
        "rebuild_pages", "run_records", "conflicted", "records_proof",
    )),
    "_cf": ("merge/merge_config.py", (
        "MERGE_DEFAULTS", "MERGE_FIELDS", "GIT_FOLDERS", "stamp_git", "head_none_stamp", "load_config", "base_config",
        "parse_config", "head_config_refusal", "workflow_dir", "workflow_name", "ignore_clashes", "JobCaps", "expression_name",
        "job_caps", "base_workflows", "base_job_caps",
    )),
    "_fz": ("merge/merge_freeze.py", (
        "BATCH_PREFIX", "integration_branch", "is_integration_pr", "freeze_markers", "parse_freeze", "freeze_lines",
        "NAMED_REPLACED_LINE", "replaced_names", "BATCH_BEGIN", "BATCH_END",
    )),
    "_ro": ("merge/merge_role.py", (
        "LANE_ROLE", "STANDING_ROLE", "MERGE_ROLES", "LANE_MERGE_REPO", "LOCAL_LEASE_REMOTE", "role_path", "read_merge_record",
        "lane_role_record", "read_merge_role", "own_lane_head", "lane_on_another_head", "lane_own_pr_refusal", "write_merge_role",
        "standing_draft_refusal", "draft_records_refusal", "standing_refusal",
    )),
    "_ag": ("merge/merge_args.py", (
        "RELEASE_LINT_VERDICTS", "iso_time", "iso_arg", "since_arg", "pr_arg", "lint_arg", "main_run_arg", "head_arg", "round_arg",
        "grant_arg", "fix_verifier_arg", "build_parser",
    )),
    "_cn": ("merge/merge_confirm.py", (
        "preview", "CLAIM_STEP_CITE", "stale_merge_text", "FIRST_PROOF_REMEDY", "QUEUE_PROOF_REMEDY", "confirm", "confirm_merged",
    )),
}


class LaterFamilyMoveSets(unittest.TestCase):
    # The names are pinned here, not derived: a family file and merge.py cannot say which names the cut moves.
    def test_merge_py_loads_each_later_family_under_its_handle(self):
        handles = family_handles(parse(MERGE_PY))
        for handle, (rel, _) in LATER_MOVE_SETS.items():
            with self.subTest(file=rel):
                self.assertEqual(handles.get(handle), rel, "merge.py does not load %s as %s with load_family, so that family has not moved out of "
                                                           "merge/merge.py" % (rel, handle))

    def test_merge_py_rebinds_exactly_the_moved_names_of_each_later_family(self):
        tree = parse(MERGE_PY)
        for handle, (rel, names) in LATER_MOVE_SETS.items():
            with self.subTest(file=rel):
                self.assertEqual(sorted(rebound(tree, handle)), sorted(names),
                                 "merge.py does not rebind exactly the %d moved names of %s from %s" % (len(names), rel, handle))

    def test_merge_py_binds_each_moved_name_of_a_later_family_only_from_its_handle(self):
        # Named failure: merge.py binds a moved name itself as well as from its handle, so the name has two binds and a patch reaches only one.
        tree = parse(MERGE_PY)
        for handle, (rel, names) in LATER_MOVE_SETS.items():
            with self.subTest(file=rel):
                own = binds_other_than(tree, names, handle)
                self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), handle))


class FamilyLoadsFromSibling(unittest.TestCase):
    def test_import_merge_gives_each_family_name_from_its_file(self):
        # Each name a family gives is rebound on merge, and merge's binding is the family's object. A name merge.py forgets to rebind is named
        # here, not left to a caller's AttributeError. A def also has its file checked.
        merge_tree = parse(MERGE_PY)
        for handle, (rel, tree) in family_map(merge_tree).items():
            for name in sorted(family_names(tree)):
                with self.subTest(file=rel, name=name):
                    self.assertIn(name, rebound(merge_tree, handle),
                                  "merge.py does not rebind %s from %s, so merge.%s is missing" % (name, handle, name))
                    obj = getattr(merge, name)
                    self.assertIs(obj, getattr(getattr(merge, handle), name), "merge.%s is not the %s binding" % (name, handle))
                    if name in top_defs(tree):
                        self.assertTrue(os.path.realpath(defined_file(obj)) == os.path.realpath(os.path.join(REPO, rel)),
                                        "merge.%s is defined in %s, not in %s, so that family has not moved" % (name, defined_file(obj), rel))

    def test_by_path_load_with_merge_folder_off_sys_path_gives_each_family_function_from_its_file(self):
        # The guard loads merge.py by path, in a process where merge/ is not on sys.path. -I keeps the script's folder and the cwd off
        # sys.path, and nothing is imported before the load, so the by-path load is the only load.
        merge_tree = parse(MERGE_PY)
        expected = {}
        for handle, (rel, tree) in family_map(merge_tree).items():
            for name in set(rebound(merge_tree, handle)) & top_defs(tree):
                expected[name] = os.path.join(REPO, rel)
        code = (
            "import importlib.util, json, os, sys\n"
            "if any(os.path.realpath(p or '.') == os.path.realpath(sys.argv[2]) for p in sys.path):\n"
            "    raise SystemExit('merge/ is on sys.path')\n"
            "spec = importlib.util.spec_from_file_location('merge_tool', sys.argv[1])\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
            + inspect.getsource(defined_file) +
            "print(json.dumps({n: defined_file(getattr(module, n)) for n in json.loads(sys.argv[3])}))\n"
        )
        done = subprocess.run([sys.executable, "-I", "-c", code, MERGE_PY, HERE, json.dumps(sorted(expected))], cwd=REPO,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, "the by-path load stopped: " + done.stderr[-600:])
        got = json.loads(done.stdout)
        for name, rel in sorted(expected.items()):
            with self.subTest(name=name):
                self.assertTrue(os.path.realpath(got.get(name, "")) == os.path.realpath(rel),
                                "by-path merge_tool: %s is defined in %s, not in %s" % (name, got.get(name), rel))

    def test_a_class_of_an_unregistered_module_is_read_from_its_own_file(self):
        # A family class: its module is not in sys.modules, and its first method is wrapped by a decorator from another file.
        path = sibling_text_file("import contextlib\nclass Host:\n    @contextlib.contextmanager\n    def read(self):\n        yield\n")
        spec = importlib.util.spec_from_file_location("unregistered_%s" % uuid.uuid4().hex, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(os.path.realpath(defined_file(module.Host)), os.path.realpath(path),
                         "a class of a module that sys.modules does not hold is not read as defined in its own file")

    def test_every_name_a_family_file_binds_is_rebound_on_merge(self):
        # The reverse of the identity case above: a name a family file binds that merge.py does not rebind is missing on merge, so a
        # caller's merge.<name> raises AttributeError. `_m` is the family's view of merge.py, bound by the file itself, so it is no name.
        merge_tree = parse(MERGE_PY)
        for handle, (rel, tree) in family_map(merge_tree).items():
            with self.subTest(file=rel):
                missing = sorted(top_binds(tree) - {"_m"} - set(rebound(merge_tree, handle)))
                self.assertEqual(missing, [], "%s binds %s, which merge.py does not rebind as `name = %s.name`, so merge.<name> is missing"
                                 % (rel, ", ".join(missing), handle))


class CopiesReachTheirOwnSibling(unittest.TestCase):
    def test_each_copy_has_its_own_family_module_reading_its_own_names(self):
        first, second = load_copy("a"), load_copy("b")
        for handle in family_handles(parse(MERGE_PY)):
            with self.subTest(handle=handle):
                mine, theirs = getattr(first, handle), getattr(second, handle)
                self.assertIsNot(mine, theirs, "copies A and B share one %s module, so a patch on one reaches the other" % handle)
                self.assertIs(mine._m.__dict__, first.__dict__, "copy A's %s does not read copy A's names" % handle)
                self.assertIs(theirs._m.__dict__, second.__dict__, "copy B's %s does not read copy B's names" % handle)

    def test_patch_on_one_copy_reaches_that_copy_only(self):
        # The probes enter lane_head_and_base at its first git call (merge.py's git, then sh) and lane_lint at its first statement
        # (refuse_full_disk, which runs before the CPU wait). Each spy raises, so no probe runs a real command.
        first, second = load_copy("a"), load_copy("b")
        seen = []

        def spy(tag):
            def fake(*args, **kwargs):
                seen.append(tag)
                raise Reached(tag)
            return fake

        def reached(call):
            """-> the spies the call hit, in order. A stop before a spy is named in the result, never read as no hit."""
            del seen[:]
            try:
                call()
            except Reached:
                pass
            except Exception as e:  # a stop before the spy; the result names it
                return ["stopped before the spy: %s: %s" % (type(e).__name__, e)]
            return list(seen)

        with contextlib.ExitStack() as stack:
            stack.enter_context(unittest.mock.patch.object(first, "sh", spy("A sh")))
            stack.enter_context(unittest.mock.patch.object(first, "refuse_full_disk", spy("A refuse_full_disk")))
            stack.enter_context(unittest.mock.patch.object(second, "sh", spy("B sh")))
            stack.enter_context(unittest.mock.patch.object(second, "refuse_full_disk", spy("B refuse_full_disk")))
            self.assertEqual(reached(lambda: first.lane_head_and_base(NO_TREE, SHA, "")), ["A sh"], "copy A's lane_head_and_base did not reach copy A's sh")
            self.assertEqual(reached(lambda: first.lane_lint(NO_TREE, SHA, None)), ["A refuse_full_disk"], "copy A's lane_lint did not reach copy A's refuse_full_disk")
            self.assertEqual(reached(lambda: second.lane_head_and_base(NO_TREE, SHA, "")), ["B sh"], "copy B's lane_head_and_base did not reach copy B's sh")
            self.assertEqual(reached(lambda: second.lane_lint(NO_TREE, SHA, None)), ["B refuse_full_disk"], "copy B's lane_lint did not reach copy B's refuse_full_disk")


class FamilyNeverImportsMerge(unittest.TestCase):
    def test_no_family_file_imports_merge(self):
        for rel in merge_tool_copy.family_files(REPO):
            with self.subTest(file=rel):
                found = []
                for node in ast.walk(parse(os.path.join(REPO, rel))):
                    if isinstance(node, ast.Import) and any(a.name == "merge" or a.name.startswith("merge.") for a in node.names):
                        found.append("line %d" % node.lineno)
                    elif isinstance(node, ast.ImportFrom) and ((node.module or "").split(".")[0] == "merge"
                                                               or (node.module is None and any(a.name == "merge" for a in node.names))):
                        found.append("line %d" % node.lineno)
                    elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        name = node.args[0].value
                        if (name == "merge" or name.startswith("merge.")) and (getattr(node.func, "attr", "") == "import_module" or getattr(node.func, "id", "") == "__import__"):
                            found.append("line %d" % node.lineno)
                self.assertFalse(found, "%s imports merge (at %s): a second copy of merge.py then loads under the name merge" % (rel, ", ".join(found)))


class FamilyBindsNoKeptName(unittest.TestCase):
    def test_no_family_binds_a_name_merge_py_keeps(self):
        merge_tree = parse(MERGE_PY)
        families = family_map(merge_tree)
        keeps = merge_keeps(merge_tree, families)
        for rel, tree in families.values():
            with self.subTest(file=rel):
                bound = sorted(top_binds(tree) & keeps)
                self.assertEqual(bound, [], "%s binds a name merge.py keeps (%s): a patch through merge reaches merge's binding, and the family's "
                                            "own calls read its own" % (rel, ", ".join(bound)))

    def test_a_family_bind_of_a_kept_name_is_reported(self):
        # merge.py keeps open_worktree. A family file that binds it too splits the name in two; the derivation must name that bind.
        path = sibling_text_file("def open_worktree(root, head):\n    return root\n")
        keeps = merge_keeps(parse(MERGE_PY), family_map(parse(MERGE_PY)))
        self.assertIn("open_worktree", top_binds(parse(path)) & keeps,
                      "the scan does not name a family bind of a name merge.py keeps")

    def test_a_family_bind_of_a_moved_name_is_not_a_kept_name(self):
        # The control: a name the family moves is not one merge.py keeps.
        path = sibling_text_file("def lane_head_and_base(root, head, base):\n    return root\n")
        keeps = merge_keeps(parse(MERGE_PY), family_map(parse(MERGE_PY)))
        self.assertNotIn("lane_head_and_base", top_binds(parse(path)) & keeps, "a name the family moves is read as one merge.py keeps")


class LostWorkFamily(unittest.TestCase):
    # The names are pinned, not derived: the cases above read only the names a family binds, so a name the cut leaves out would pass them.
    def test_merge_py_loads_the_lost_work_family_as_lw(self):
        self.assertEqual(family_handles(parse(MERGE_PY)).get(LOST_WORK_HANDLE), LOST_WORK_FAMILY,
                         "merge.py does not load %s as %s with load_family, so the lost-work family has not moved out of merge/merge.py"
                         % (LOST_WORK_FAMILY, LOST_WORK_HANDLE))

    def test_merge_py_rebinds_each_lost_work_name_from_lw(self):
        self.assertEqual(sorted(rebound(parse(MERGE_PY), LOST_WORK_HANDLE)), sorted(LOST_WORK_NAMES),
                         "merge.py does not rebind exactly the 19 lost-work names from %s (decision merge-split-by-family)" % LOST_WORK_HANDLE)

    def test_merge_py_binds_each_lost_work_name_only_from_lw(self):
        own = binds_other_than(parse(MERGE_PY), LOST_WORK_NAMES, LOST_WORK_HANDLE)
        self.assertEqual(own, [], "merge.py also binds %s itself, not only as a rebind from %s" % (", ".join(own), LOST_WORK_HANDLE))


class FamilyViewReads(unittest.TestCase):
    def test_each_view_read_a_family_makes_names_a_name_merge_py_gives(self):
        # A family reads merge's names as _m.<name>. An attribute read fails only on the line that runs, so the read is checked here, on each
        # family file, against the names merge.py binds or its module __getattr__ serves.
        merge_tree = parse(MERGE_PY)
        gives = top_binds(merge_tree) | served_by_getattr(merge_tree)
        for rel, tree in family_map(merge_tree).values():
            with self.subTest(file=rel):
                reads = view_reads(tree)
                self.assertTrue(reads, "%s reads no _m.<name>, so the scan reached no view read" % rel)
                unbound = sorted(reads - gives)
                self.assertEqual(unbound, [], "%s reads _m.<name> that merge.py neither binds nor serves: %s" % (rel, ", ".join(unbound)))


class NoTestPatchReachesNothing(unittest.TestCase):
    def test_no_patch_on_merge_names_a_name_a_family_file_reads_itself(self):
        merge_tree = parse(MERGE_PY)
        targets, gaps = patch_targets_of_tests()
        found = merge_side_findings(targets, family_map(merge_tree))
        self.assertFalse(found, "a patch on merge reaches nothing (decision merge-split-by-family): " + "; ".join(found))
        self.assertFalse(gaps, "a patch names a value this scan cannot read: " + "; ".join(gaps))

    def test_no_patch_through_a_family_handle_names_a_name_merge_py_reads(self):
        merge_tree = parse(MERGE_PY)
        targets, gaps = patch_targets_of_tests()
        found = handle_side_findings(targets, merge_tree, family_map(merge_tree))
        self.assertFalse(found, "a patch reaches nothing (decision merge-split-by-family): " + "; ".join(found))


class PatchTargets(unittest.TestCase):
    def targets(self, text):
        return merge_patch_targets(ast.parse(text, "t.py"), "t.py")

    def test_an_assignment_on_merge_is_a_target(self):
        targets, gaps = self.targets("import merge\nmerge.lane_lint = fake\n")
        self.assertIn(("t.py:2", "merge", "lane_lint"), targets,
                      "merge.lane_lint = ... is not read as a patch, so a family name set that way passes the scan: %r %r" % (targets, gaps))

    def test_an_assignment_through_an_alias_of_merge_is_a_target(self):
        targets, gaps = self.targets("import merge as m\nm.lane_lint = fake\n")
        self.assertIn(("t.py:2", "merge", "lane_lint"), targets,
                      "m.lane_lint = ..., with m the alias of merge, is not read as a patch: %r %r" % (targets, gaps))

    def test_setattr_on_merge_is_a_target(self):
        targets, gaps = self.targets("import merge\nsetattr(merge, 'lane_lint', fake)\n")
        self.assertIn(("t.py:2", "merge", "lane_lint"), targets,
                      "setattr(merge, 'lane_lint', ...) is not read as a patch: %r %r" % (targets, gaps))

    def test_setattr_on_merge_with_a_name_the_scan_cannot_read_is_a_gap(self):
        targets, gaps = self.targets("import merge\nsetattr(merge, pick(), fake)\n")
        self.assertTrue(gaps, "setattr(merge, <a name this scan cannot read>, ...) is not reported as a gap: %r %r" % (targets, gaps))

    def test_patch_multiple_on_merge_names_each_keyword_as_a_target(self):
        targets, gaps = self.targets("import merge\nfrom unittest import mock\nwith mock.patch.multiple(merge, lane_lint=fake):\n    pass\n")
        self.assertIn(("t.py:3", "merge", "lane_lint"), targets,
                      "patch.multiple(merge, lane_lint=...) is not read as a patch, so a family name patched that way passes the scan: %r %r" % (targets, gaps))

    def test_patch_multiple_on_merge_with_a_dict_of_names_is_a_gap(self):
        targets, gaps = self.targets("import merge\nfrom unittest import mock\nwith mock.patch.multiple(merge, **names):\n    pass\n")
        self.assertTrue(gaps, "patch.multiple(merge, **names) is not reported as a gap, so a ** dict of patched names is silent: %r %r" % (targets, gaps))

    def test_a_patch_through_a_family_handle_is_a_target(self):
        # The re-pointed patch sites: a name patched on the family module merge.py binds as _pj.
        targets, gaps = self.targets("import merge\nfrom unittest import mock\nmock.patch.object(merge._pj, 'X', 1).start()\n")
        self.assertIn(("t.py:3", "merge._pj", "X"), targets, "patch.object(merge._pj, 'X') is not read as a target: %r %r" % (targets, gaps))

    def test_a_patch_string_through_a_family_handle_is_a_target(self):
        targets, gaps = self.targets("from unittest import mock\nmock.patch('merge._pj.X', 1).start()\n")
        self.assertIn(("t.py:2", "merge._pj", "X"), targets, "patch('merge._pj.X') is not read as a target: %r %r" % (targets, gaps))

    def test_a_patch_owner_that_a_tuple_conditional_binds_is_a_target(self):
        # test_merge.py binds its owner and name in one tuple: `owner, name = (decision_watch, "x") if c else (merge, "y")`. Each arm
        # pairs its own two elements, so the decision_watch arm never pairs with merge's name.
        text = ("import merge\nfrom unittest import mock\n"
                "owner, name = (merge, 'prose_judge_lines') if where else (decision_watch, 'invoke_model')\n"
                "with mock.patch.object(owner, name, fake):\n    pass\n")
        targets, gaps = self.targets(text)
        self.assertEqual(targets, [("t.py:4", "merge", "prose_judge_lines")],
                         "a patch whose owner and name one tuple conditional binds is not read as a patch on merge: %r %r" % (targets, gaps))

    def test_a_read_of_merge_is_no_target(self):
        # The control: a read of a name on merge patches nothing.
        self.assertEqual(self.targets("import merge\nx = merge.lane_lint\n"), ([], []))

    def test_a_family_read_patched_on_merge_is_a_finding(self):
        # Side one on a synthetic family: K is read by the family, so a patch on merge of K reaches nothing; f is the entry, read by merge.
        family = ast.parse("K = 1\ndef f():\n    return K\n")
        targets = [("t.py:2", "merge", "K")]
        self.assertEqual(len(merge_side_findings(targets, {"_pj": ("merge/merge_x.py", family)})), 1,
                         "a patch on merge of a name the family reads is not a finding")

    def test_an_entry_patched_on_merge_is_no_finding(self):
        # The control: f is bound by the family and not read inside it, so a patch on merge of f reaches merge's callers.
        family = ast.parse("K = 1\ndef f():\n    return K\n")
        targets = [("t.py:2", "merge", "f")]
        self.assertEqual(merge_side_findings(targets, {"_pj": ("merge/merge_x.py", family)}), [],
                         "a patch on merge of a family entry is read as a finding")

    def test_a_merge_read_patched_through_a_handle_is_a_finding(self):
        merge_tree = ast.parse("def run():\n    return g()\ndef g():\n    return 1\n")
        targets = [("t.py:2", "merge._pj", "g")]
        self.assertEqual(len(handle_side_findings(targets, merge_tree, {"_pj": ("merge/merge_x.py", ast.parse("def g():\n    return 2\n"))})), 1,
                         "a patch through the handle of a name merge.py reads is not a finding")

    def test_a_patch_through_an_unbound_merge_attribute_is_a_finding(self):
        # A patch through merge._pj reaches nothing when no load_family binds _pj, so the patch is a finding.
        merge_tree = ast.parse("def run():\n    return 1\n")
        targets = [("t.py:2", "merge._pj", "X")]
        self.assertEqual(len(handle_side_findings(targets, merge_tree, {})), 1,
                         "a patch through merge.<x> with x unbound by merge.py is not a finding")

    def test_a_sibling_family_read_patched_through_a_handle_is_a_finding(self):
        # merge.py reads neither name. The sibling family reads base_runs through its view, which is merge's binding, so the patch through
        # _mr never reaches that read. unread_name is the control: no one else reads it.
        merge_tree = ast.parse("def run():\n    return 1\n")
        families = {"_mr": ("merge/merge_x.py", ast.parse("def base_runs():\n    return 1\ndef unread_name():\n    return 2\n")),
                    "_ho": ("merge/merge_y.py", ast.parse("class Host:\n    def read(self):\n        return _m.base_runs()\n"))}
        targets = [("t.py:2", "merge._mr", "base_runs"), ("t.py:3", "merge._mr", "unread_name")]
        found = handle_side_findings(targets, merge_tree, families)
        self.assertEqual([line.split(",")[0] for line in found], ["t.py:2 patches merge._mr.base_runs"],
                         "a patch through a family handle of a name a sibling family reads through _m is not a finding")


if __name__ == "__main__":
    unittest.main()
