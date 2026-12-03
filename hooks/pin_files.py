"""The one home of the files the ste-lint pin hashes (decision action-pins-follow-sessions).

bin/ste-changed names two tuples: LINT_ENTRIES, where the linter's import walk starts, and LINT_HAND, the files no import reaches
(the step's action files, the data files the linter reads, the modules stale_cites imports, the file it loads by path).
The pinned files are LINT_HAND plus each lint/ and hooks/ file the walk reaches from LINT_ENTRIES, at any depth, so a module
the linter starts to import joins the pin with no edit.

pin_files() builds the list from the two tuples. from_source() reads the tuples from the source of bin/ste-changed, which
runs its own start-up on import: bin/ci-job and merge/merge.py call it. Reads and parses files; starts no process. Standard
library only.
"""
import ast
import os

WALK_DIRS = ("lint", "hooks")  # the folders the linter's sys.path reaches: only a module found there is a repo file


def imports(root, rel):
    """The lint/ and hooks/ files that the module at `rel` (under `root`) imports, as repo-relative paths, in any statement at any depth.
    A file that is absent imports nothing. A SyntaxError is the caller's."""
    try:
        with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except OSError:
        return []
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {n.module.split(".")[0] for n in ast.walk(tree)
             if isinstance(n, ast.ImportFrom) and n.module and not n.level}
    return sorted("%s/%s.py" % (d, m) for m in mods for d in WALK_DIRS
                  if os.path.exists(os.path.join(root, d, m + ".py")))


def import_closure(root, entries):
    """The set of repo-relative files that `entries` reach through imports, at any depth, with the entries."""
    seen, todo = set(), list(entries)
    while todo:
        rel = todo.pop()
        if rel not in seen:
            seen.add(rel)
            todo.extend(imports(root, rel))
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


def from_source(source_path, root):
    """-> pin_files(root, LINT_ENTRIES, LINT_HAND), with the two tuples read from the source of `source_path` (bin/ste-changed), never imported.
    OSError when the source cannot be read; SyntaxError or ValueError when it does not parse or lacks either tuple."""
    with open(source_path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    return pin_files(root, named_tuple(tree, "LINT_ENTRIES"), named_tuple(tree, "LINT_HAND"))
