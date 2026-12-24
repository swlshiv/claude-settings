"""The one home of the files the ste-lint pin hashes (decision action-pins-follow-sessions).

bin/ste-changed names two tuples: LINT_ENTRIES, where the linter's import walk starts, and LINT_HAND, the files no walk root reaches
(the step's action files, the data files the linter reads, the modules stale_cites imports, the file it loads by path).
The pinned files are LINT_HAND plus each lint/ and hooks/ file the walk reaches from LINT_ENTRIES, at any depth, so a module
the linter starts to import joins the pin with no edit.

pin_files() builds the list from the two tuples. The tuples are read from the source of bin/ste-changed, which runs its own
start-up on import. from_source() walks the imports (import_closure, the one import walk of the repo: the scope tests and the fixture copy in testing/tracked_tree.py use it too). bin/ci-job and the lane lint (merge/merge_lane_lint.py) call hand_files(),
which reads LINT_HAND alone and walks nothing: their keys hash the lint/ and hooks/ folders whole. Reads and parses files; starts
no process. Standard library only.
"""
import ast
import os

WALK_DIRS = ("lint", "hooks")  # the folders the linter's sys.path reaches: only a module found there is a repo file


def imported_names(tree):
    """Each module name the tree imports, at any depth: `import a.b` (`a` and `a.b`); `from a import b` (`a`, and `a.b` in case `b` is a
    module); a string literal given to importlib.import_module or __import__. A relative import (`from . import x`) names nothing."""
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module] + [node.module + "." + alias.name for alias in node.names]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            fn = node.func
            if (isinstance(fn, ast.Name) and fn.id == "__import__") or \
                    (isinstance(fn, ast.Attribute) and fn.attr == "import_module"
                     and isinstance(fn.value, ast.Name) and fn.value.id == "importlib"):
                names = [node.args[0].value]
        for name in names:
            parts = name.split(".")
            for end in range(1, len(parts) + 1):  # python loads each package on the way to `a.b`
                yield ".".join(parts[:end])


def repo_module(root, name, folders):
    """The repo file a module name stands for in `folders`, or None: a/b.py, or a/b/__init__.py for a package."""
    rel = name.replace(".", "/")
    for folder in folders:
        for cand in ("%s/%s.py" % (folder, rel), "%s/%s/__init__.py" % (folder, rel)):
            if os.path.isfile(os.path.join(root, cand)):
                return cand
    return None


def imports(root, rel, folders=WALK_DIRS):
    """The files in `folders` that the module at `rel` (under `root`) imports, as repo-relative paths, in any statement at any depth.
    An OSError (an absent or unreadable file) and a SyntaxError are the caller's."""
    with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    return sorted({hit for hit in (repo_module(root, name, folders) for name in imported_names(tree)) if hit})


def import_closure(root, entries, folders=WALK_DIRS):
    """The set of repo-relative files that `entries` reach through imports, at any depth, with the entries. A name counts only when it
    resolves under `folders`, the folders the caller's sys.path reaches; any other name (a stdlib module, a function) counts nothing.
    The one import walk of the repo: the pin, the scope tests, and testing/tracked_tree.py copy_closure all call it."""
    seen, todo = set(), list(entries)
    while todo:
        rel = todo.pop()
        if rel not in seen:
            seen.add(rel)
            todo.extend(imports(root, rel, folders))
    return seen


def pin_files(root, entries, hand):
    """-> tuple of repo-relative paths: `hand`, then each file of the import closure of `entries` that `hand` does not name, sorted."""
    return tuple(hand) + tuple(sorted(import_closure(root, entries) - set(hand)))


def named_tuple(tree, name):
    """The strings of the module-level tuple `name` in a parsed source. ValueError when it is absent or is not a tuple of strings."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            names = ast.literal_eval(node.value)
            if isinstance(names, (tuple, list)) and all(isinstance(n, str) for n in names):
                return tuple(names)
    raise ValueError("%s is not a module-level tuple of strings" % name)


def parsed(source_path):
    """The syntax tree of the source at `source_path`. OSError when it cannot be read, SyntaxError or ValueError when it does not parse."""
    with open(source_path, encoding="utf-8") as f:
        return ast.parse(f.read())


def hand_files(source_path):
    """-> LINT_HAND, read from the source of `source_path` (bin/ste-changed), with no import walk. () when the source parses and assigns
    no LINT_HAND anywhere. Else it raises as from_source does: an assigned LINT_HAND that is not a module-level literal is no empty list."""
    tree = parsed(source_path)
    if not any(isinstance(n, ast.Name) and n.id == "LINT_HAND" and isinstance(n.ctx, ast.Store) for n in ast.walk(tree)):
        return ()
    return named_tuple(tree, "LINT_HAND")


def from_source(source_path, root):
    """-> pin_files(root, LINT_ENTRIES, LINT_HAND), with the two tuples read from the source of `source_path` (bin/ste-changed), never imported.
    OSError when the source cannot be read; SyntaxError or ValueError when it does not parse or lacks either tuple."""
    tree = parsed(source_path)
    return pin_files(root, named_tuple(tree, "LINT_ENTRIES"), named_tuple(tree, "LINT_HAND"))
