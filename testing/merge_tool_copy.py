"""Copy the merge tool into a scratch tree the way a loader finds it: merge/merge.py and each family file it loads.

Why: merge.py loads each family file beside itself, by path, when it loads (`load_family`, decision merge-split-by-family).
A copy with merge.py alone fails to load there, and the guard then reads the tool as missing. The family list is read from
merge.py's own load_family calls, so this file holds no list of its own (decision copied-lists-fail).

    import merge_tool_copy
    merge_tool_copy.copy_merge_tool(REPO, folder)     # folder/merge/merge.py and folder/merge/merge_lane_lint.py
"""
import ast
import glob
import os
import shutil

MERGE_TOOL_REL = os.path.join("merge", "merge.py")


def family_files(repo):
    """The family files merge.py loads, as repository-relative paths (merge/<name>), sorted. A load_family call whose first argument
    is not a string literal raises ValueError: this reader cannot name that file, so it fails loud rather than copy a short list."""
    path = os.path.join(repo, MERGE_TOOL_REL)
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), path)
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "load_family":
            first = node.args[0] if node.args else None
            if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
                raise ValueError("%s line %d: load_family takes no string literal, so the family files cannot be read" % (path, node.lineno))
            names.append(os.path.join("merge", first.value))
    return sorted(set(names))


def source_files(repo):
    """The merge tool's source files, as repository-relative paths with `/`: merge/merge.py, then each merge/merge_*.py, sorted. A glob and no
    typed list, so a family file a split adds is read by every source scan at once (decision merge-split-by-family). This is the one home of
    that list: a source scan calls it and names no family file itself."""
    names = sorted(os.path.basename(path) for path in glob.glob(os.path.join(repo, "merge", "merge_*.py")))
    return ["merge/merge.py"] + ["merge/" + name for name in names]


def source_texts(repo):
    """(path, text) of each source_files path, read from the checkout `repo`. A file the checkout lacks raises."""
    texts = []
    for rel in source_files(repo):
        with open(os.path.join(repo, *rel.split("/")), encoding="utf-8") as handle:
            texts.append((rel, handle.read()))
    return texts


def copy_merge_tool(repo, folder):
    """Copy merge/merge.py and each family file from the checkout `repo` into `folder`, at the same relative paths. The folder
    is made when absent. A file the checkout lacks raises, so a copy never loads short."""
    for rel in [MERGE_TOOL_REL] + family_files(repo):
        target = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy(os.path.join(repo, rel), target)
