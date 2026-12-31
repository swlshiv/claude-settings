"""The record of edited files on a step lease, the notice the next editor gets, and the step lease that code takes (decision
lease, "Edited files" and "Code takes a step lease", card 1414 pick g). It refuses nothing and asks nothing: its only output
is additionalContext.

guard_handoff.audit_flag_clear_after_allow calls `after_allow(payload)` once judge() has let a call through, so a refused
call is never recorded. What it does, by call:
  Edit, Write, MultiEdit, NotebookEdit  in a claude-settings checkout, the first edit of a file on a branch adds its path to
      the session's step lease, then tells of each other holder whose step lease lists it, once per holder. An ignored file
      and a file outside a checkout are not listed.
  git commit  the same for the files of `git diff --name-only HEAD` (shell edits). While a merge is under way it lists no
      file. It also tries the network again after a failure.
  a session's first edit, agent spawn or git commit, with no step lease and no role hat, takes its step lease (`by: code`).
      The step is the one of the opening prompt's lane brief, else of the branch `lane/<step>`. With no step known it is
      told the take command. An agent's call takes none. A step lease the session has held, by code or by a typed take, is
      never taken again by code. A lease taken off a `lane/` branch records its branch at a later call on one.
  an agent's notice is owed to its parent, which gets it at its next edit, agent spawn, commit or push.
  a lane create_session  gets the live step leases, in every repo.

A file is listed anew after the session takes a lease, and after a merge run in this clone drops files (lease.drop_mark_path).

Cost: the module's state is one file per session, state/edit-lease/<session>.json, with a lock file beside it. A repeat edit
reads it and the clone's drop mark, and starts no git. Whether a checkout is claude-settings is read from git's config file,
with no git, so a call in another repo starts none. A first edit of a file on a held lease starts at most 17 git processes,
one of them a push. The take by code adds the git of decision lease's cost line, once. No timer and no process left running. A read or push that fails allows the call, says "unknown" once, and no edit tries the network again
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
from git_reads import _git, checkout_repo, origin_slug
from guard_checkout import _clone_origin, _git_common_dir, session_home_agent_tree, session_home_place, write_targets
from guard_merge import LANE_MERGE_REPO
from guard_rule9 import SPAWN_TOOLS

FOLDER = "edit-lease"   # under the config folder's state/
REMOTE = "origin"
NEXT_ACTS = "stack on it, hand over, or go after it"
FILES_SHOWN = 5   # files one notice names; its list ends with the total
BRANCH_STEP = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")   # the <step> of a `lane/<step>` branch
TAKES_LEASE = re.compile(r"""\blease(?:\.py)?["']?\s+(?:take|run)\b""")
STEP_NAME = re.compile(r"(?<![\w./-])" + re.escape(shared_names.step_lease_name("")) + r"[A-Za-z0-9._-]+")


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
    to the parent, the checkouts and branches where the take by code was tried, the step leases it has held (a give back,
    a lift or a merge ends one, and code never takes it again), the lease taken by code that still has no lane branch, and
    whether the network is off until the next commit."""
    state = {"lease": "", "seen": [], "told": [], "owed": [], "tried": [], "held": [], "nobranch": "", "down": False,
             "said": False}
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


def _records_here(root):
    """True when `root` is a claude-settings checkout, the one repo whose edits are recorded. The origin is read from git's
    config file at each ask, with no git, and no answer is kept: a read that failed is asked again at the next edit."""
    slug = origin_slug(_clone_origin(_git_common_dir(root))) or ""
    return slug.casefold() == LANE_MERGE_REPO.casefold()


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


def _brief(payload):
    """(step, topic) that the opening prompt's lane brief names, ("", "") for none."""
    transcript = payload.get("transcript_path")
    if not isinstance(transcript, str) or not transcript:
        return "", ""
    import guard_handoff  # lazy: it imports this module. The one reader of a transcript's opening prompt
    text = guard_handoff._first_user_text(transcript)
    if text is None:
        _say("Step lease: the opening prompt is unknown (the transcript could not be read), so the branch names the step.")
        return "", ""
    found = shared_names.LANE_BRIEF_LINE.match(shared_names.lane_brief_first_line({"prompt": text}))
    return (found.group("step").lower(), found.group("topic") or "") if found else ("", "")


def _take(root, holder, branch, lane_branch, step, topic, held):
    """Take the step lease of a session that holds none, by code -> its name, "" when it takes none."""
    lease = _lease()
    hats = lease.records(root, REMOTE, lease.HATS)
    if any(lease.live(record, hat) and record.fields.get("holder") == holder for hat, record in hats.items()):
        return ""   # a coordinator, triage or consultant works on no one step
    prefix = shared_names.lane_head_refs("")[1]
    tail = branch[len(prefix):] if branch.startswith(prefix) else ""
    step = step or (tail if BRANCH_STEP.fullmatch(tail) else "")
    if not step:
        _say("No step lease: no lane brief and no `lane/<step>` branch names your step. Take it: "
             "`~/.claude/bin/lease take %s`." % shared_names.step_lease_name("<step>"))
        return ""
    name = shared_names.step_lease_name(step)
    if name in held:
        return ""   # the session ended that hold, or its owner or a merge did: not taken again
    got = lease.take(root, REMOTE, name, holder, topic=topic, by_code=lane_branch)
    if got.status != "taken":
        return ""   # another session holds it
    _say("Step lease %s: taken by code. A merge of this branch gives it back." % name)
    return name


def _touch(payload, path, holder, root, git, rels, check_ignored):
    """Record the new ones of `rels` on the session's step lease, taking one first when it holds none, then tell of the other
    holders. Of two sessions that edit one file at once, at least one reads the other's record, since each writes before it
    reads."""
    state = _load(path)
    if state["down"]:
        return
    branch = _branch(git)
    name = state["lease"]
    seen = set(state["seen"])
    mark = _drop_mark(root)
    agent = bool(payload.get("agent_id"))
    here = "|".join((root, branch, mark))
    wants = not agent and not name and here not in state["tried"]
    new = [rel for rel in rels if _key(name, root, branch, rel, mark) not in seen]
    prefix_lane = shared_names.lane_head_refs("")[1]
    owes = not agent and bool(name) and state["nobranch"] == name and branch.startswith(prefix_lane)
    if not (new or wants or owes) or not _records_here(root):
        return
    if check_ignored:
        kept = []
        for rel in new:
            done = _git(root, "check-ignore", "-q", "--", rel)
            if done is None or done.returncode != 0:
                kept.append(rel)
        new = kept
        if not (new or wants or owes):
            return
    lease = _lease()
    prefix = shared_names.step_lease_name("")
    tree = session_home_place(root)[1]
    lane_branch = "" if tree and session_home_agent_tree(tree) else branch   # "" keeps the record's branch: line
    owes = owes and bool(lane_branch)
    took = tried = False
    try:
        if name and (new or owes) and not lease.add_files(root, REMOTE, name, holder, new, lane_branch):
            name = ""   # given back, or taken by another
        records = None
        if not name:
            step, topic = ("", "") if agent else _brief(payload)
            records = lease.tips(root, REMOTE, prefix)
            briefed = shared_names.step_lease_name(step)
            if step and briefed in records and records[briefed].fields.get("holder") == holder:
                name = briefed
                if topic and not records[name].fields.get("topic"):
                    lease.set_topic(root, REMOTE, name, holder, topic)
            else:
                name = _own(records, holder, branch)
            if not name and not agent and here not in state["tried"]:
                tried = True
                name = _take(root, holder, branch, lane_branch, step, topic, state["held"])
                took = bool(name)
            if name:
                records = None
                if new and not lease.add_files(root, REMOTE, name, holder, new, lane_branch):
                    name = ""
        if records is None and new:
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

    def done(state):
        state["lease"], state["down"], state["said"] = name, False, False
        if name and name not in state["held"]:
            state["held"].append(name)
        if took and not lane_branch.startswith(prefix_lane):
            state["nobranch"] = name
        elif lane_branch.startswith(prefix_lane) and (new or owes):
            state["nobranch"] = ""
        if tried and here not in state["tried"]:
            state["tried"].append(here)
        if took:   # files seen with no lease are listed again when next edited
            state["seen"] = [key for key in state["seen"] if not key.startswith("|")]
        state["seen"] += [key for key in (_key(name, root, branch, rel, mark) for rel in new) if key not in state["seen"]]
        lines = []
        for who, line in _notices(records or {}, holder, new, state["told"]):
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
    if not _records_here(root):
        return
    rels = []
    if not os.path.exists(os.path.join(git, "MERGE_HEAD")):   # a merge commit would list what the other side brought
        done = _git(root, "diff", "--name-only", "--no-renames", "-z", "HEAD")   # no merge-base: never a parent's files
        if done is not None and done.returncode == 0:
            rels = [rel for rel in done.stdout.split("\0") if rel.strip()]
    _touch(payload, path, holder, root, git, rels, check_ignored=False)


def _took_lease(path, command):
    """For a take the session typed: keep the step leases it names as held, and forget the files seen with no step lease,
    so the next edit or commit records them on the one now taken."""
    names = STEP_NAME.findall(command)
    if not names and not any(key.startswith("|") for key in _load(path)["seen"]):
        return

    def change(state):
        state["seen"] = [key for key in state["seen"] if not key.startswith("|")]
        state["held"] += [name for name in dict.fromkeys(names) if name not in state["held"]]
    _update(path, change)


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
        found = _checkout(cwd)
        if found:
            _touch(payload, path, holder, found[0], found[1], [], check_ignored=False)
    else:
        _shell(payload, path, holder, command, cwd)
        if takes:   # last: a commit in the same call runs before the lease is held
            _took_lease(path, command)
