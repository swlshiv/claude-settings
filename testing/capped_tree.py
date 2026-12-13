"""One home for a fixture tree whose stdout cap is the fixture's, never the live hooks/limits.json.

A tree holds sibling copies of the repo's hooks/ and lint/ folders (testing/tracked_tree.py lists them, so no fixture
names a file), and a hooks/limits.json written from the rows the caller passes. install() makes `import limits` and
`import hook_text` find the tree's copies for the rest of the test, so a field_cap call reads the fixture file, as
hooks/test_hook_text.py reads its own.

    tree = capped_tree.make_tree(RUN_FOLDER, [capped_tree.stdout_row(1500)], self.addCleanup)
    capped_tree.install(tree, self.addCleanup)
    own = capped_tree.load(tree, "hooks/own_session.py", "own_session_capped")

Standard library and testing/tracked_tree.py only. The temp folders come from the caller's run folder.
"""
import importlib.util
import json
import os
import sys
import tempfile
from unittest import mock

import tracked_tree  # noqa: E402  copies what git lists, so no fixture lists files (testing/tracked_tree.py)

SHARED = ("limits", "hook_text")  # the modules that read the stdout cap when they import


def stdout_row(value):
    """A limits row that caps the stdout field at `value` characters, enforced and verified as the live hook-text row is."""
    return {"id": "fixture-stdout-chars", "value": value, "unit": "chars", "imposer": "Claude Code hooks",
            "source": 'https://example.invalid/stdout, "a hook\'s stdout is capped at %s characters"' % format(value, ","),
            "date": "2026-12-02", "source_kind": "outside-doc", "fields": ["stdout"],
            "enforced": True, "verified": True}


def make_tree(parent, rows, add_cleanup):
    """A folder under `parent` holding sibling copies of hooks/ and lint/, with hooks/limits.json set to `rows`."""
    tree = tempfile.mkdtemp(prefix="capped_tree_", dir=parent)
    add_cleanup(tracked_tree.rm_tree, tree)
    tracked_tree.copy_tracked(tree, "hooks", "lint")
    with open(os.path.join(tree, "hooks", "limits.json"), "w", encoding="utf-8") as handle:
        json.dump({"rows": rows}, handle)
    return tree


def install(tree, add_cleanup):
    """Until the test ends, `import limits` and `import hook_text` resolve to the tree's copies, and no cached copy of
    the live modules survives. sys.modules is restored at cleanup."""
    patch = mock.patch.dict(sys.modules)
    patch.start()
    add_cleanup(patch.stop)
    for name in SHARED:
        sys.modules.pop(name, None)
    hooks = os.path.join(tree, "hooks")
    sys.path.insert(0, hooks)
    add_cleanup(sys.path.remove, hooks)


def load(tree, rel, name):
    """The module at `rel` inside `tree`, loaded fresh under `name` and registered in sys.modules, as a dataclass reads it."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(tree, *rel.split("/")))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
