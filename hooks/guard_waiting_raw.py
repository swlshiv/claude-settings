"""The guard's waiting-raw-commit family: a hand-made change to the record branch's waiting store.

guard.py is the only entry point, and it calls these checks in its fixed order. Other files reach
these names through `guard`.

Rule index:

  waiting-raw-commit
      deny. In a checkout whose tree holds a `waiting/` folder, a Write or Edit whose path is under that
      folder, a Bash `git add`, `git rm`, `git mv` or `git commit` that names a path under it, and a shell write to a path
      under it by any other verb (a remove, a move, `sed -i`, a redirect, a `git checkout` or `git restore` of the path).
      A `git commit -a` that names no store path is refused only when one `git status --porcelain --untracked-files=no`
      (over the commit's pathspec, else over `waiting/`) lists a tracked change under the store, since `-a` would commit it.
      The store writers' runs (skills/waiting-page/export_page.py and store_write.py), a read, a path outside the folder, a string or comment
      that holds a git line, and a checkout with no `waiting/` folder pass. An owner override lifts it. The reason names no path; its remedy
      names store_write.py in a repo whose page is hosted and export_page.py in any other.
      Letter case: whether a checkout holds the folder is one `os.path.isdir` on the exact name `waiting`, so that test follows the
      disk. A path is matched under the folder by lowering the relative path the code reads, so `Waiting/x` matches whenever the
      checkout counts. On a case-folding disk (the macOS default) `Waiting/` is that same folder. On a case-sensitive disk a
      checkout with only `Waiting/` does not count, and in one that holds `waiting/` a separate `Waiting/` folder is refused too.
"""
# INSTALL_ID = "uninstalled"

import os
import re
import sys

from guard_checkout import write_targets
from guard_frozen import _shell_write_hit
from guard_core import (
    WRITE_TOOLS, _absolute, _checkout_root_by_stat, _git, _resolved, _segment_git_c_target, dirs_before_segments,
    redirect_width, segment_tokens, split_segments,
)
import guard_core  # attribute call keeps `refuse` readable by rule_audit
from guard_merge import _add_shape, _commit_shape, git_call_of

# A hand-made change to the record branch's waiting store (rule waiting-raw-commit).
# Mistake: a session hand-edits or hand-commits the store (for example a `git rm` of one item), which skips the hit list
# and leaves the generated view stale (decision waiting-raw-commit).
# Harm: the store's copy and its view disagree, and the owner reads a stale page.
# A commit that names a store path is refused with or without -a: it commits the same hand-made change.
# UNGUARDED GAPS (pass), each a call that reaches the store without a path the check reads (decision waiting-raw-commit):
#   `git add .` or `-A`; a magic pathspec (`:(...)`), which is not read;
#   a glob read only up to its first glob character, so `git add w*` names nothing it reads;
#   `git commit` with no `-a` and a pathspec such as `.`, since git commits the working tree of the pathspec, store included
#   (note commit-pathspec-reaches-store: judged rare in normal work);
#   `git add` or `git commit` on a store path inside a `bash -c` script that is itself inside another `bash -c` script.
# Cost: one path match per Write, Edit or Bash call (a substring test first, a stat walk only for a path that holds the word),
# and one `git status` only for a `git commit -a` that names no store path. A refusal adds one read of the page mark
# (one `git show` at most). A failed status passes. No log, timer or process.
STORE = "waiting"
STORE_VERBS = ("add", "rm", "mv", "commit")
GLOB_MARK = re.compile(r"[*?\[]")
WAITING_RAW_REASON = (
    "Rule (waiting store): the store's writer makes the record branch's copy, and a hand-made change skips the hit "
    "list and leaves the generated view stale. "
    "Remedy: %s "
    "(decision waiting-raw-commit, a hand-made change to the waiting store is refused)"
)
EXPORT_REMEDY = "run the store writer, export_page.py; it writes the copy, its view and its commit together."
HOSTED_REMEDY = ("run the store writer, store_write.py, on the record branch; this repo's page is hosted, so git is its "
                 "store.")


def reason(top: str) -> str:
    """The refusal text for checkout `top`: a repo whose page is hosted (layout.hosted_page) writes its store with
    store_write.py, any other with export_page.py. An unread mark names export_page.py."""
    try:
        lint = guard_core.lint_dir()
        if lint not in sys.path:
            sys.path.append(lint)
        import layout
        hosted = layout.hosted_page(top)
    except Exception:
        hosted = None
    return WAITING_RAW_REASON % (HOSTED_REMEDY if hosted else EXPORT_REMEDY)


def store_top(folder: str) -> str:
    """The checkout root at or above `folder` when its tree holds a `waiting/` folder, else ''. Stat only."""
    top = _checkout_root_by_stat(folder) if folder else ""
    return top if top and os.path.isdir(os.path.join(top, STORE)) else ""


def under_store(full: str, top: str) -> bool:
    """True when the resolved path `full` is the store folder or sits under it, read from checkout root `top`. The folder
    name is read in any letter case: a case-folding disk holds the same folder under `Waiting/`."""
    rel = os.path.relpath(full, os.path.normcase(top)).lower()
    return rel == STORE or rel.startswith(STORE + os.sep)


def path_in_store(path: str, where: str) -> bool:
    """True when `path`, read from folder `where`, sits in the store of the checkout that holds it. A checkout with no
    `waiting/` folder is False."""
    try:
        full = _resolved(path, where)
        top = store_top(os.path.dirname(full))
        return bool(top) and under_store(full, top)
    except Exception:
        return False


def names_store(specs, where: str, top: str) -> bool:
    """True when a pathspec, read from folder `where`, names the store folder or a path under it. A glob is read up to its
    first glob character. A magic pathspec (`:(...)`) is not read."""
    for spec in specs:
        if not spec or spec.startswith(":"):
            continue
        cut = GLOB_MARK.search(spec)
        literal = spec[:cut.start()] if cut else spec
        if under_store(_resolved(literal or ".", where), top):
            return True
    return False


def plain_specs(args):
    """The non-flag words of a `git rm` or `git mv` call (every word after `--` too), without shell redirections."""
    specs, index, only_paths = [], 0, False
    while index < len(args):
        skipped = redirect_width(args, index)
        if skipped:
            index += skipped
            continue
        arg = args[index]
        index += 1
        if only_paths or not arg.startswith("-"):
            specs.append(arg)
        elif arg == "--":
            only_paths = True
    return specs


def status_path(line: str) -> str:
    """The checkout-relative path a `git status --porcelain` line names (a rename's new name), unquoted."""
    name = line[3:].split(" -> ")[-1].strip()
    return name[1:-1] if len(name) > 1 and name[0] == name[-1] == '"' else name


def commit_all_changes_store(where: str, top: str, specs) -> bool:
    """True when the one `git status` over the commit's pathspec (else over the store) lists a tracked change under the
    store, which `git commit -a` would take. A named pathspec is read from `where`, the folder git resolves it from; the
    default store read runs from the checkout top `top`, since `waiting` read from a folder inside the store is not the store.
    A failed read is False, so the commit passes."""
    try:
        done = _git(where if specs else top, "status", "--porcelain", "--untracked-files=no", "--", *(specs or [STORE]))
    except Exception:
        return False
    if done is None or done.returncode != 0:
        return False
    lines = [line for line in done.stdout.splitlines() if len(line) > 3]
    return any((status_path(line).lower() + "/").startswith(STORE + "/") for line in lines)


def segment_hit(segment: str, here: str):
    """(matched text, checkout root) when one shell segment hand-changes the store, else None. `here` is the folder the
    shell is in."""
    call = git_call_of(segment) if segment.strip() else None
    if call is None or call[0] not in STORE_VERBS:
        return None
    verb, args = call
    target = _segment_git_c_target(segment_tokens(segment) or [])
    where = _absolute(target, here) if target is not None else here
    top = store_top(os.path.realpath(where)) if where and os.path.isdir(where) else ""
    if not top:
        return None
    if verb == "add":
        specs = _add_shape(args)[1]
    elif verb == "commit":
        all_flag, specs = _commit_shape(args)
        if all_flag and not names_store(specs, where, top) and commit_all_changes_store(where, top, specs):
            return "git commit -a with a change in the store", top
    else:
        specs = plain_specs(args)
    return ("git %s of a store path" % verb, top) if names_store(specs, where, top) else None


def shell_write_in_store(stripped: str, cwd: str) -> str:
    """The checkout root whose store a shell command writes to by any verb, else ''. The write forms are the protected-path rule's
    (`protected=True`): a remove, a move, `sed -i`, a redirect, `git restore` and `git checkout` of a path. A command that
    holds no `waiting` word, run from a folder whose path holds none, reads nothing."""
    if STORE not in (stripped + " " + cwd).lower():
        return ""
    tops = []

    def judged(path: str, where: str) -> bool:
        found = path_in_store(path, where)
        if found:
            tops.append(store_top(os.path.dirname(_resolved(path, where))))
        return found

    try:
        hit_found = _shell_write_hit(stripped, cwd, judged, follow_cd=True, command_position=True, protected=True)
    except Exception:
        return ""
    return tops[-1] if hit_found and tops else ""


def shell_hit(call):
    """Refuse a Bash or PowerShell call that hand-changes the store: a git call read segment by segment from the folder the
    shell is in when it runs, and a shell write by any other verb."""
    stripped = getattr(call, "stripped", None)
    if not stripped:
        return
    if "git" in stripped:
        ends = []
        segments = split_segments(stripped, ends)
        folders = dirs_before_segments(segments, call.cwd, ends)
        for segment, (folder, _maybe) in zip(segments, folders):
            found = segment_hit(segment, folder or call.cwd)
            if found:
                matched, top = found
                guard_core.refuse(call.tool, "deny", "waiting-raw-commit", reason(top), matched)
    top = shell_write_in_store(stripped, call.cwd)
    if top:
        guard_core.refuse(call.tool, "deny", "waiting-raw-commit", reason(top), "shell write to a store path")


def hit(call):
    """Refuse a Write or Edit whose path is under the store folder of the checkout it sits in."""
    if call.tool not in WRITE_TOOLS or not isinstance(call.tool_input, dict) or not call.cwd:
        return
    for path in write_targets(call.tool_input):
        if STORE in path.lower() and path_in_store(path, call.cwd):
            top = store_top(os.path.dirname(_resolved(path, call.cwd)))
            guard_core.refuse(call.tool, "deny", "waiting-raw-commit", reason(top), "write to a store path")

