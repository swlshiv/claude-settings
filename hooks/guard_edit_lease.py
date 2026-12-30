"""The record of edited files on a step lease, and the notice the next editor gets (decision lease, "Edited files", card
1414 pick g). It refuses nothing and asks nothing: its only output is additionalContext.

guard_handoff.audit_flag_clear_after_allow calls `after_allow(payload)` once judge() has let a call through, so a refused
call is never recorded. What it does, by call:
  Edit, Write, MultiEdit, NotebookEdit  in a claude-settings checkout, the first edit of a file on a branch adds its path to
      the session's step lease, then tells of each other holder whose step lease lists it, once per holder. A session with
      no step lease is only told. An ignored file and a file outside a checkout are skipped.
  git commit  the same for the files of `git diff --name-only HEAD` (shell edits), except while a merge is under way. It
      also tries the network again after a failure.
  an agent's notice is owed to its parent, which gets it at its next edit, agent spawn, commit or push.
  a lane create_session  gets the live step leases, in every repo.

A file is listed anew after the session takes a lease, and after a merge run in this clone drops files (lease.drop_mark_path).

Cost: the module's state is one file per session, state/edit-lease/<session>.json, with a lock file beside it. A repeat edit
reads it and the clone's drop mark, and starts no git. A first edit of a file starts at most 18 git processes, one of them a
push. In a checkout whose origin cannot be read, each edit starts one git to ask again. No timer and no process left
running. A read or push that fails allows the call, says "unknown" once, and no edit tries the network again
before the next commit; a hung read ends by the hook read's silence window (hooks/lease.py `_read_git`).
"""
# INSTALL_ID = "uninstalled"

import calendar
import json
import os
import re
import time

import cut_list  # the one home of a cut list's total line
import file_lock
import guard_core
import guard_inject  # its no-process readers of a checkout (lint/search_claims.py _repo_of and _git_dir)
import shared_names
from git_reads import _git, checkout_repo, github_repo
from guard_checkout import session_home_agent_tree, session_home_place, write_targets
from guard_merge import LANE_MERGE_REPO
from guard_rule9 import SPAWN_TOOLS

FOLDER = "edit-lease"   # under the config folder's state/
REMOTE = "origin"
NEXT_ACTS = "stack on it, hand over, or go after it"
FILES_SHOWN = 5   # files one notice names; its list ends with the total
TAKES_LEASE = re.compile(r"""\blease(?:\.py)?["']?\s+(?:take|run)\b""")


def _lease():
    import lease  # lazy: only a call that reaches a lease needs it
    return lease


def _say(line):
    guard_core.CALL_CONTEXT.append(line)


# ------------------------------------------------------------------ the session's state

def _state_path(session):
    return os.path.join(shared_names.config_dir(), shared_names.STATE_DIR_NAME, FOLDER,
                        re.sub(r"[^A-Za-z0-9._-]+", "_", session) + ".json")


def _load(path):
    """The session's state: the step lease it records on ("" for none), the files seen, the holders told, the lines owed
    to the parent, the repos judged, and whether the network is off until the next commit."""
    state = {"lease": "", "seen": [], "told": [], "owed": [], "repos": {}, "down": False, "said": False}
    try:
        with open(path, encoding="utf-8") as handle:
            saved = json.load(handle)
        state.update({key: saved[key] for key in state if isinstance(saved.get(key), type(state[key]))})
    except (OSError, ValueError, AttributeError):
        pass
    return state


def _update(path, change):
    """`change(state)` on the state read under the lock, then written whole; -> what `change` returns. The lock is never
    held across a network call: a parallel agent of the session runs this hook too."""
    fd = file_lock.wait_lock(path + ".lock")
    try:
        state = _load(path)
        result = change(state)
        temp = "%s.%d.tmp" % (path, os.getpid())
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(state, handle)
        file_lock.replace_file(temp, path)
        return result
    finally:
        os.close(fd)


# ------------------------------------------------------------------ the checkout, read with no process

def _checkout(folder):
    """(root, own git folder) of the checkout that holds `folder`, or None."""
    claims = guard_inject._search_claims()
    root = claims._repo_of(os.path.realpath(folder))
    git = claims._git_dir(root, own=True)
    return (root, git) if git else None


def _branch(git):
    """The branch checked out, or "" for a detached HEAD or a HEAD that cannot be read."""
    try:
        with open(os.path.join(git, "HEAD"), encoding="utf-8") as handle:
            head = handle.read().strip()
    except OSError:
        return ""
    prefix = "ref: refs/heads/"
    return head[len(prefix):] if head.startswith(prefix) else ""


def _records_here(path, root):
    """True when `root` is a claude-settings checkout, the one repo whose edits are recorded. Judged once per root per
    session. An origin read that failed is no verdict: it is not kept."""
    known = _load(path)["repos"].get(root)
    if known is None:
        failed = []
        known = (github_repo(root, failed=failed) or "").casefold() == LANE_MERGE_REPO.casefold()
        if failed:
            return False
        _update(path, lambda state: state["repos"].update({root: known}))
    return known


# ------------------------------------------------------------------ record and tell

def _key(name, root, branch, rel, mark):
    return "|".join((name, root, branch, rel, mark))


def _drop_mark(root):
    """What the last merge run that dropped files left in this clone, "" for none."""
    try:
        with open(_lease().drop_mark_path(root), encoding="utf-8") as handle:
            return handle.read()
    except (OSError, TypeError):
        return ""


def _own(records, holder, branch):
    """The step lease `holder` records on: the one whose lane branch is checked out, else the first by name. "" for none."""
    mine = sorted(name for name, record in records.items() if record.fields.get("holder") == holder)
    at_branch = [name for name in mine
                 if branch in (records[name].fields.get("branch"), "lane/" + name[len(shared_names.step_lease_name("")):])]
    return (at_branch or mine or [""])[0]


def _notices(records, holder, rels, told):
    """[(other holder, line)] for each holder not in `told` whose step lease lists one of `rels`."""
    lease, found, now = _lease(), [], time.time()
    import mail  # lazy: the one home of an age's text
    for name, record in sorted(records.items()):
        fields = record.fields
        who = fields.get("holder")
        if not who or who == holder or who in told or who in (seen for seen, _ in found):
            continue
        try:
            held = json.loads(fields.get("files", "[]"))
        except ValueError:
            continue
        shared = [rel for rel in rels if isinstance(held, list) and rel in held]
        if not shared:
            continue
        try:
            touched = calendar.timegm(time.strptime(fields.get("touched") or fields.get("taken", ""), "%Y-%m-%dT%H:%M:%SZ"))
        except ValueError:
            touched = None
        found.append((who, "Same file (a notice, nothing is held): session %s, step %s, branch %s, last edit %s%s, "
                      "files: %s. Pick one: %s." % (
                          lease._line(who), name[len(shared_names.step_lease_name("")):],
                          lease._line(fields.get("branch", "not named")), mail.age(touched, now),
                          "" if touched is None else " ago", lease._line(cut_list.joined(shared, FILES_SHOWN)), NEXT_ACTS)))
    return found


def _touch(payload, path, holder, root, git, rels, check_ignored):
    """Record the new ones of `rels` on the session's step lease, then tell of the other holders. Of two sessions that
    edit one file at once, at least one reads the other's record, since each writes before it reads."""
    state = _load(path)
    if state["down"]:
        return
    branch = _branch(git)
    name = state["lease"]
    seen = set(state["seen"])
    mark = _drop_mark(root)
    new = [rel for rel in rels if _key(name, root, branch, rel, mark) not in seen]
    if not new or not _records_here(path, root):
        return
    if check_ignored:
        kept = []
        for rel in new:
            done = _git(root, "check-ignore", "-q", "--", rel)
            if done is None or done.returncode != 0:
                kept.append(rel)
        new = kept
        if not new:
            return
    lease = _lease()
    prefix = shared_names.step_lease_name("")
    tree = session_home_place(root)[1]
    lane_branch = "" if tree and session_home_agent_tree(tree) else branch   # "" keeps the record's branch: line
    try:
        if name and not lease.add_files(root, REMOTE, name, holder, new, lane_branch):
            name = ""   # given back, or taken by another
        records = None
        if not name:
            records = lease.tips(root, REMOTE, prefix)
            name = _own(records, holder, branch)
            if name:
                if not lease.add_files(root, REMOTE, name, holder, new, lane_branch):
                    name = ""
                records = None
        if records is None:
            records = lease.tips(root, REMOTE, prefix)
    except Exception as err:   # never a reason to stop an edit
        why = lease._line(err)

        def failed(state):
            said, state["down"], state["said"] = state["said"], True, True
            return said
        if not _update(path, failed):
            _say("Same-file check: unknown, a step lease could not be read or written (%s). The call goes on. No edit "
                 "tries again before the next git commit." % why)
        return
    agent = bool(payload.get("agent_id"))

    def done(state):
        state["lease"], state["down"], state["said"] = name, False, False
        state["seen"] += [key for key in (_key(name, root, branch, rel, mark) for rel in new) if key not in state["seen"]]
        lines = []
        for who, line in _notices(records, holder, new, state["told"]):
            state["told"].append(who)
            lines.append(line)
        if agent:
            state["owed"] += lines
        return lines
    for line in _update(path, done):
        _say(line)


def _deliver(payload, path):
    """Give the parent the notices its agents got, once."""
    if payload.get("agent_id") or not _load(path)["owed"]:
        return

    def take(state):
        owed, state["owed"] = state["owed"], []
        return owed
    for line in _update(path, take):
        _say("Your agent's edit: " + line)


# ------------------------------------------------------------------ one call of each kind

def _edit(payload, path, holder, tool_input, cwd):
    _deliver(payload, path)
    for target in write_targets(tool_input):
        full = os.path.realpath(os.path.join(cwd, os.path.expanduser(target)))
        found = _checkout(os.path.dirname(full))
        if not found:
            continue
        root, git = found
        rel = os.path.relpath(full, root).replace(os.sep, "/")
        if rel == ".." or rel.startswith(("../", ".git/")):
            continue
        _touch(payload, path, holder, root, git, [rel], check_ignored=True)


def _shell(payload, path, holder, command, cwd):
    calls = {sub for segment in guard_core.split_segments(guard_core.strip_heredoc_bodies(command))
             for sub, _ in guard_core.git_calls(segment)}
    if not calls & {"commit", "push"}:
        return
    _deliver(payload, path)
    if "commit" not in calls:
        return
    if _load(path)["down"]:
        _update(path, lambda state: state.update(down=False))
    found = _checkout(guard_core.command_root(command, cwd) or cwd)
    if not found:
        return
    root, git = found
    if os.path.exists(os.path.join(git, "MERGE_HEAD")) or not _records_here(path, root):
        return   # a merge commit would list what the other side brought
    done = _git(root, "diff", "--name-only", "--no-renames", "-z", "HEAD")   # no merge-base: never a parent's files
    if done is None or done.returncode != 0:
        return
    _touch(payload, path, holder, root, git, [rel for rel in done.stdout.split("\0") if rel.strip()],
           check_ignored=False)


def _took_lease(path):
    """Forget the files seen with no step lease, so the next edit or commit records them on the one now taken."""
    if any(key.startswith("|") for key in _load(path)["seen"]):
        _update(path, lambda state: state.update(seen=[key for key in state["seen"] if not key.startswith("|")]))


def _lane_start(tool_input, cwd):
    """The live step leases as context for a lane start, read from the checkout the call is made in."""
    found = _checkout(cwd)
    repo = found and checkout_repo(found[0])
    named = shared_names.lane_source_repo(tool_input)
    if not repo or repo.casefold() != named.casefold():
        _say("Live step leases of %s: unknown, this call is not made from a checkout of it." % (named or "the lane's repo"))
        return
    for line in _lease().step_list(found[0], REMOTE):
        _say(line)


def after_allow(payload) -> None:
    """Record, tell or list for a call no rule refused (see the module docstring)."""
    tool, tool_input, cwd = payload.get("tool_name"), payload.get("tool_input"), payload.get("cwd")
    if not isinstance(tool_input, dict) or not isinstance(cwd, str) or not cwd:
        return
    if shared_names.is_lane_create_session(tool, tool_input):
        _lane_start(tool_input, cwd)
        return
    if tool not in guard_core.WRITE_TOOLS + shared_names.SHELL_TOOLS + SPAWN_TOOLS:
        return
    session = payload.get("session_id")
    if not isinstance(session, str) or not session:
        return
    command = tool_input.get("command")
    takes = False
    if tool in shared_names.SHELL_TOOLS:
        if not isinstance(command, str):
            return
        takes = bool(TAKES_LEASE.search(command))
        if not takes and "git" not in command:
            return
    holder = _lease().holder_id(os.environ, session)
    if not holder:
        return
    path = _state_path(session)
    if tool in guard_core.WRITE_TOOLS:
        _edit(payload, path, holder, tool_input, cwd)
    elif tool in SPAWN_TOOLS:
        _deliver(payload, path)
    else:
        _shell(payload, path, holder, command, cwd)
        if takes:   # last: a commit in the same call runs before the lease is held
            _took_lease(path)
