#!/usr/bin/env python3
"""Suite for the merge tool's family split (decision merge-split-by-family), its first family: lane_lint.

Run: python3 merge/test_merge_split_loader.py

The family moves from merge/merge.py into merge/merge_lane_lint.py. merge.py keeps its names and loads the sibling by path, once per
copy of merge.py; the sibling reaches merge.py's names through a view. These cases pin that:
  (a) `import merge` and the guard's by-path loader (hooks/guard_merge.py, merge_module) both give lane_lint from the sibling;
  (b) two copies of merge.py loaded by path each keep their own sibling, and a patch on one copy reaches that copy's moved code only;
  (c) no test patches, through merge, a name the sibling binds at its top level;
  (d) the sibling never imports merge, and binds none of the three names merge.py keeps (KEPT), so a patch through merge reaches
      the one binding;
  (e) the patch scan reads each set of a name on merge: a patch, an assignment `merge.x = ...`, and setattr(merge, x, ...).
Until the family moves, (a), (b) first case, (c) and (d) fail at their first assert, which names the cause: lane_lint is still defined
in merge.py. (b) second case passes on today's code; its mutant (merge.py's git calls sh bound at import) is its red run.
Cost: one subprocess (the by-path loader, run with -I); no temp files; copies of merge.py load in this process.
"""
import ast
import contextlib
import glob
import importlib.util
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

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
MERGE_PY = os.path.join(HERE, "merge.py")
SIBLING = os.path.join(HERE, "merge_lane_lint.py")
TEST_FILES = os.path.join(HERE, "test_*.py")
KEPT = frozenset(("add_lane_lint_worktree", "MUTATE_HEARTBEAT_SECONDS", "mutate_load_per_cpu"))  # names merge.py keeps; a test may patch them through merge
NO_TREE = os.path.join(HERE, "no-such-tree")  # a path git cannot enter: a probe whose sh is not patched stops at once, with no read of a repo
SHA = "a" * 40


class Reached(Exception):
    """Raised by a spy in place of sh or refuse_full_disk: the probe has reached the copy's own name."""


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def sibling_text_file(text):
    """A file in this run's folder that holds `text` as the sibling's source: the scan reads a sibling by path."""
    folder = tempfile.mkdtemp(dir=_test_temp.run_folder())
    path = os.path.join(folder, "merge_lane_lint.py")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def in_sibling(fn):
    return os.path.realpath(fn.__code__.co_filename) == os.path.realpath(SIBLING)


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


def sibling_names(path):
    """The names merge/merge_lane_lint.py binds at its top level: defs, classes, assignments and imports, all of them. A name merge.py
    keeps is no exception: a sibling that binds it too splits it (KEPT is checked on its own). An import counts: a sibling's own
    `import time` would leave a patch of merge.time reaching nothing."""
    names = set()
    for node in ast.parse(read(path), path).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                names.update(n.id for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((a.asname or a.name).split(".")[0] for a in node.names if a.name != "*")
    return names


def is_patch(node):
    return (isinstance(node, ast.Name) and node.id == "patch") or (isinstance(node, ast.Attribute) and node.attr == "patch")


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


def merge_patch_targets(tree, path):
    """-> (targets, gaps). targets: (where, name) for each set of a name on the merge module: a patch.object(<merge>, name), patch.multiple(<merge>, name=...), patch("merge.name"),
    an assignment `<merge>.name = ...` (also `+=` and annotated), or setattr(<merge>, name, ...), where <merge> is `merge` or an
    `import merge as x` name. gaps: each such set whose name literal_values cannot read, and each patch.multiple ** dict."""
    aliases = {"merge"} | {a.asname for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names if a.name == "merge" and a.asname}
    targets, gaps = [], []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            where = "%s:%d" % (path, node.lineno)
            for top in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                for attr in (n for n in ast.walk(top) if isinstance(n, ast.Attribute)):
                    if isinstance(attr.value, ast.Name) and attr.value.id in aliases:
                        targets.append((where, attr.attr))
            continue
        if not isinstance(node, ast.Call) or not node.args:
            continue
        where = "%s:%d" % (path, node.lineno)
        func, first = node.func, node.args[0]
        if isinstance(func, ast.Attribute) and func.attr == "object" and is_patch(func.value) and isinstance(first, ast.Name) and first.id in aliases and len(node.args) > 1:
            values = literal_values(node.args[1], node, tree)
            if values is None:
                gaps.append(where + " patches a name this scan cannot read")
            else:
                targets.extend((where, v) for v in values)
        elif is_patch(func) and isinstance(first, ast.Constant) and isinstance(first.value, str):
            head, _, rest = first.value.partition(".")
            if head in aliases and rest:
                targets.append((where, rest.split(".")[0]))
        elif isinstance(func, ast.Attribute) and func.attr == "multiple" and is_patch(func.value) and isinstance(first, ast.Name) and first.id in aliases:
            for kw in node.keywords:
                if kw.arg is None:
                    gaps.append(where + " patches names through a ** dict this scan cannot read")
                else:
                    targets.append((where, kw.arg))
        elif isinstance(func, ast.Name) and func.id == "setattr" and isinstance(first, ast.Name) and first.id in aliases and len(node.args) > 1:
            values = literal_values(node.args[1], node, tree)
            if values is None:
                gaps.append(where + " sets a name this scan cannot read")
            else:
                targets.extend((where, v) for v in values)
    return targets, gaps


def is_merge_module(name):
    return name == "merge" or name.startswith("merge.")


class SiblingCase(unittest.TestCase):
    def assert_lane_lint_in_sibling(self, module, label):
        """The first assert of each case that reads the sibling: lane_lint is the function defined in merge/merge_lane_lint.py. Until the
        family moves, it is still merge.py's, and this assert names that."""
        where = module.lane_lint.__code__.co_filename
        self.assertTrue(in_sibling(module.lane_lint), "%s: lane_lint is defined in %s, not in merge/merge_lane_lint.py, so the lane lint family has not moved" % (label, where))


class FamilyLoadsFromSibling(SiblingCase):
    def test_import_merge_gives_lane_lint_from_the_sibling(self):
        self.assert_lane_lint_in_sibling(merge, "import merge")

    def test_by_path_load_with_merge_folder_off_sys_path_gives_lane_lint_from_the_sibling(self):
        # The guard loads merge.py by path, in a process where merge/ is not on sys.path. -I keeps the script's folder and the cwd off
        # sys.path, and nothing is imported before the load, so the by-path load is the only load.
        code = (
            "import importlib.util, os, sys\n"
            "if any(os.path.realpath(p or '.') == os.path.realpath(sys.argv[2]) for p in sys.path):\n"
            "    raise SystemExit('merge/ is on sys.path')\n"
            "spec = importlib.util.spec_from_file_location('merge_tool', sys.argv[1])\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
            "print(module.lane_lint.__code__.co_filename)\n"
        )
        done = subprocess.run([sys.executable, "-I", "-c", code, MERGE_PY, HERE], cwd=REPO, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, "the by-path load stopped: " + done.stderr[-600:])
        where = done.stdout.strip()
        self.assertTrue(os.path.realpath(where) == os.path.realpath(SIBLING), "by-path merge_tool: lane_lint is defined in %s, not in merge/merge_lane_lint.py, so the lane lint family has not moved" % where)


class CopiesReachTheirOwnSibling(SiblingCase):
    def test_each_copy_has_its_own_sibling_module(self):
        first, second = load_copy("a"), load_copy("b")
        self.assert_lane_lint_in_sibling(first, "copy A")
        self.assert_lane_lint_in_sibling(second, "copy B")
        self.assertIsNot(first.lane_lint.__globals__, second.lane_lint.__globals__, "copies A and B share one sibling module, so a patch on one reaches the other")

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


class NoTestPatchesAMovedName(SiblingCase):
    def test_no_patch_through_merge_names_a_name_the_sibling_binds(self):
        self.assert_lane_lint_in_sibling(merge, "the scan")
        moved = sibling_names(SIBLING)
        patched, gaps = [], []
        for path in sorted(glob.glob(TEST_FILES)):
            targets, unread = merge_patch_targets(ast.parse(read(path), path), path)
            patched.extend("%s patches merge.%s" % (where, name) for where, name in targets if name in moved)
            gaps.extend(unread)
        self.assertFalse(patched, "a patch through merge names a sibling name, so it reaches nothing: %s" % "; ".join(patched))
        self.assertFalse(gaps, "a patch through merge names a value this scan cannot read: %s" % "; ".join(gaps))


class SiblingNeverImportsMerge(SiblingCase):
    def test_sibling_never_imports_merge(self):
        self.assert_lane_lint_in_sibling(merge, "the scan")
        found = []
        for node in ast.walk(ast.parse(read(SIBLING), SIBLING)):
            if isinstance(node, ast.Import) and any(is_merge_module(a.name) for a in node.names):
                found.append("line %d" % node.lineno)
            elif isinstance(node, ast.ImportFrom) and (is_merge_module(node.module or "") or (node.module is None and any(a.name == "merge" for a in node.names))):
                found.append("line %d" % node.lineno)
            elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                if is_merge_module(node.args[0].value) and (getattr(node.func, "attr", "") == "import_module" or getattr(node.func, "id", "") == "__import__"):
                    found.append("line %d" % node.lineno)
        self.assertFalse(found, "merge/merge_lane_lint.py imports merge (at %s): a second copy of merge.py then loads under the name merge" % ", ".join(found))


class KeptNamesStayOutOfTheSibling(unittest.TestCase):
    def test_a_sibling_bind_of_a_kept_name_is_reported(self):
        # merge.py keeps add_lane_lint_worktree. A sibling that binds it too splits the name in two: the sibling's own calls read its
        # binding, and a patch through merge reaches merge's. The scan must name that bind.
        path = sibling_text_file("def add_lane_lint_worktree(root, head):\n    return root\n")
        self.assertIn("add_lane_lint_worktree", sibling_names(path),
                      "sibling_names drops a name merge.py keeps, so a sibling that binds it too passes the scan")

    def test_a_sibling_bind_of_a_moved_name_is_reported(self):
        # The control: a name the family moves is reported as before.
        path = sibling_text_file("def lane_head_and_base(root, head, base):\n    return root\n")
        self.assertIn("lane_head_and_base", sibling_names(path), "sibling_names misses a name the sibling binds")

    def test_the_real_sibling_binds_no_kept_name(self):
        bound = sorted(set(KEPT) & sibling_names(SIBLING))
        self.assertEqual(bound, [], "merge/merge_lane_lint.py binds a name merge.py keeps (%s): a patch through merge reaches merge's, "
                                    "and the sibling's own calls read its own" % ", ".join(bound))


class PatchTargets(unittest.TestCase):
    def targets(self, text):
        return merge_patch_targets(ast.parse(text, "t.py"), "t.py")

    def test_an_assignment_on_merge_is_a_target(self):
        targets, gaps = self.targets("import merge\nmerge.lane_lint = fake\n")
        self.assertIn(("t.py:2", "lane_lint"), targets,
                      "merge.lane_lint = ... is not read as a patch, so a sibling name set that way passes the scan: %r %r" % (targets, gaps))

    def test_an_assignment_through_an_alias_of_merge_is_a_target(self):
        targets, gaps = self.targets("import merge as m\nm.lane_lint = fake\n")
        self.assertIn(("t.py:2", "lane_lint"), targets,
                      "m.lane_lint = ..., with m the alias of merge, is not read as a patch: %r %r" % (targets, gaps))

    def test_setattr_on_merge_is_a_target(self):
        targets, gaps = self.targets("import merge\nsetattr(merge, 'lane_lint', fake)\n")
        self.assertIn(("t.py:2", "lane_lint"), targets,
                      "setattr(merge, 'lane_lint', ...) is not read as a patch: %r %r" % (targets, gaps))

    def test_setattr_on_merge_with_a_name_the_scan_cannot_read_is_a_gap(self):
        targets, gaps = self.targets("import merge\nsetattr(merge, pick(), fake)\n")
        self.assertTrue(gaps, "setattr(merge, <a name this scan cannot read>, ...) is not reported as a gap: %r %r" % (targets, gaps))

    def test_patch_multiple_on_merge_names_each_keyword_as_a_target(self):
        targets, gaps = self.targets("import merge\nfrom unittest import mock\nwith mock.patch.multiple(merge, lane_lint=fake):\n    pass\n")
        self.assertIn(("t.py:3", "lane_lint"), targets,
                      "patch.multiple(merge, lane_lint=...) is not read as a patch, so a sibling name patched that way passes the scan: %r %r" % (targets, gaps))

    def test_patch_multiple_on_merge_with_a_dict_of_names_is_a_gap(self):
        targets, gaps = self.targets("import merge\nfrom unittest import mock\nwith mock.patch.multiple(merge, **names):\n    pass\n")
        self.assertTrue(gaps, "patch.multiple(merge, **names) is not reported as a gap, so a ** dict of patched names is silent: %r %r" % (targets, gaps))

    def test_a_read_of_merge_is_no_target(self):
        # The control: a read of a name on merge patches nothing.
        self.assertEqual(self.targets("import merge\nx = merge.lane_lint\n"), ([], []))


if __name__ == "__main__":
    unittest.main()
