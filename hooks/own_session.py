"""The one reader of a session's own get_session and create_session records in its transcript, and of the session
roster: the live hat leases of the repo (refs/remotes/origin/lease/<hat>, decision lease), the session ids a
transcript's list_sessions, get_session and create_session results show, and the senders of the messages it
received (decision brief-ids-in-roster).

hooks/guard_merge.py (merge role, archive proofs) and lint/report_guard.py (lane or
owner-facing pick guard) both read it. It is its own small module so the Stop hook can import it
without loading the whole guard.
Cost: one transcript read per call, no file written. An agent's own record is a second file read, by the
caller, through agent_transcript_path.
"""
import json
import os
import re
import sys

# A get_session result for another session arrives as its untrusted text: an opening tag with a nonce, a preamble,
# the record, then a closing tag. Only a closing tag with the opening nonce ends the wrapper.
_OTHER_SESSION = re.compile(
    r'<other-session nonce="([0-9A-Fa-f]+)" untrusted="true">(.*)</other-session nonce="\1">', re.DOTALL)
# The one home of the session id shapes: a cloud `session_<id>` and a local desktop `local_<uuid>`. A `local_` word
# with no uuid, such as a file name, is no id.
_LOCAL_ID = r"local_[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}(?![A-Za-z0-9])"
_SESSION_ID = re.compile(r"session_[A-Za-z0-9_-]+")
_CREATED_ID = re.compile(_SESSION_ID.pattern + "|" + _LOCAL_ID)
_CREATED_LINE = re.compile(r"Created session (" + _CREATED_ID.pattern + ")")


def local_session_id(env):
    """The `local_<uuid>` the Claude desktop app gives its own session, which a lease's `local:` line and the roster name a
    local session by, or None. The app sets lease.HOST_ID_ENV on the CLI process at launch, and the hooks and the Bash tool
    inherit it. The hook payload's session_id is another value (the CLI's own uuid), so it names no roster row. A value of
    another shape, and an unset one, is None. Cost: one regex."""
    import lease  # lazy: lease imports this module at load
    value = env.get(lease.HOST_ID_ENV)
    return value if isinstance(value, str) and re.fullmatch(_LOCAL_ID, value) else None


def own_body_id():
    """The id a pull request body names this session by: the cloud `session_<x>` (override.remote_session_id), else the
    desktop host's `local_<uuid>`, else None. A host id of another shape is no id. Cost: two env reads."""
    from override import remote_session_id  # here, not at the top: the Stop hook imports this module without override
    cloud = remote_session_id()
    if cloud:
        return cloud
    host = os.environ.get("CLAUDE_CODE_HOST_SESSION_ID", "")
    return host if re.fullmatch(_LOCAL_ID, host) else None


def own_session_line():
    """The line a pull request body holds to name this session, or None when the session has no id."""
    own = own_body_id()
    if not own:
        return None
    return "Session: " + ("" if own.startswith("local_") else "https://claude.ai/code/") + own


def own_session_link(body):
    """True when `body` names this session. A cloud session is named by its https://claude.ai/code/session_<x> link,
    anywhere in the body. A desktop session is named by the line `Session: local_<uuid>`, on a line of its own. No
    session id, a body that is no string, or a body that names another session only, is False."""
    own = own_body_id()
    if not own or not isinstance(body, str):
        return False
    if own.startswith("local_"):
        return own_session_line() in (line.strip() for line in body.splitlines())
    return own in re.findall(r"https://claude\.ai/code/(session_[A-Za-z0-9_-]+)", body, re.ASCII)


def _created_session_id(body, is_error=False):
    """The id a successful create_session result names: the `id` or `session_id` string of a JSON object or of its
    top-level `ccr` object, or a `Created session <id>` line. None for an errored result, and for any other text, so
    a session word in an error names no session."""
    if is_error or not isinstance(body, str):
        return None
    try:
        parsed = json.loads(body)
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        nested = parsed.get("ccr")
        for holder in (parsed, nested if isinstance(nested, dict) else {}):
            for key in ("id", "session_id"):
                if isinstance(holder.get(key), str):
                    return holder[key]
        return None
    found = _CREATED_LINE.match(body.strip())
    return found.group(1) if found else None


def _record_json(body):
    """The record a get_session body holds: bare JSON, or the one JSON object a nonce-matched wrapper holds.
    Anything else raises ValueError: text after the object, a closer with another nonce, an open wrapper."""
    wrapped = _OTHER_SESSION.fullmatch(body.strip())
    if not wrapped:
        return json.loads(body)
    inner = wrapped.group(2)
    start = inner.index("{")  # ValueError when the wrapper holds no object
    record, end = json.JSONDecoder().raw_decode(inner, start)
    if inner[end:].strip():
        raise ValueError("text after the record")
    return record


def agent_transcript_dir(transcript):
    """The folder the harness writes a session's agents' transcripts to: `<transcript minus .jsonl>/subagents`.
    The one home of that layout: the guards, the stall watch, the report guard and the ruling census all name
    it through here. Cost: a string join, no read, no file written."""
    root = transcript[:-len(".jsonl")] if transcript.endswith(".jsonl") else transcript
    return os.path.join(root, "subagents")


def _entries(folder, onerror):
    """The names in `folder`, sorted; [] when it is missing. Another listing failure goes to `onerror`."""
    try:
        return sorted(os.listdir(folder))
    except OSError as error:
        if onerror and not isinstance(error, (FileNotFoundError, NotADirectoryError)):
            onerror(error)
        return []


def workflow_agent_transcripts(transcript, onerror=None):
    """The transcripts of the agents the session's Workflow calls started:
    `agent_transcript_dir/workflows/<run id>/agent-<id>.jsonl`. A run's journal.jsonl is not one. Cost: one listing
    of the workflows folder and one per run, no file read."""
    runs = os.path.join(agent_transcript_dir(transcript), "workflows")
    return [os.path.join(runs, run, name) for run in _entries(runs, onerror)
            for name in _entries(os.path.join(runs, run), onerror)
            if name.startswith("agent-") and name.endswith(".jsonl")]


def agent_transcripts(transcript, onerror=None):
    """The transcripts of all the session's agents: each `*.jsonl` in agent_transcript_dir, then the Workflow agents'."""
    folder = agent_transcript_dir(transcript)
    return ([os.path.join(folder, name) for name in _entries(folder, onerror) if name.endswith(".jsonl")]
            + workflow_agent_transcripts(transcript, onerror))


def agent_transcript_path(transcript, agent_id):
    """The agent's own transcript: `agent-<agent_id>.jsonl` in agent_transcript_dir. The caller passes an agent_id
    already checked against guard.AGENT_ID."""
    return os.path.join(agent_transcript_dir(transcript), "agent-" + agent_id + ".jsonl")


def tag_name(tag):
    """A tag as it is compared: stripped and casefolded, as hooks/guard.py reads tags."""
    return str(tag).strip().casefold()


def record_tags(body, own_id):
    """The tags, by tag_name, of the get_session record `body` holds when its ccr.id is own_id, else None."""
    try:
        ccr = _record_json(body)["ccr"]
        if ccr["id"] == own_id and isinstance(ccr["tags"], list):
            return {tag_name(t) for t in ccr["tags"]}
    except (ValueError, KeyError, TypeError):
        pass
    return None


def move_tags(tags, call_input):
    """Apply one set_session_tags call's `add` and `remove` lists, by tag_name, to the set `tags`, in place."""
    for key, op in (("add", tags.update), ("remove", tags.difference_update)):
        given = call_input.get(key) if isinstance(call_input, dict) else None
        if isinstance(given, list):
            op(tag_name(t) for t in given)


def own_session_read(transcript, own_id, created=False):
    """(tags, tagged_after, parent): the tags and parent_session_id of the newest get_session result
    whose ccr.id is own_id, else None for each, and whether a set_session_tags call follows that
    result. With `created`, a create_session call whose result names own_id is a record too: its tags
    are the call's input.tags, its parent is None unless the input names parent_session_id. The newest
    record of either kind decides. Without it, only get_session counts."""
    return _scan(transcript, own_id, created)[:3]


def own_record_and_created(transcript, own_id):
    """(tags, parent, made): the own record of own_session_read with `created` on, and made, the {session id: tags} of
    the sessions the transcript's create_session calls started and no archive_session call archived (created_sessions).
    One read of the transcript serves both."""
    made = {}
    tags, _, parent, _ccr = _scan(transcript, own_id, True, made)
    return tags, parent, made


def own_session_ccr(transcript, own_id, made=None, under=None):
    """The whole `ccr` dict of the newest get_session result whose ccr.id is own_id, one with no tags field included.
    With a `made` dict, the same read also fills it as created_sessions does; an `under` list is filled as _scan says. The branch and source fields
    of the record are read from it (lane-closes-after-records). With no such result, the newest desktop record of
    own_id: a bare object with no `ccr` and `sessionId` equal to own_id, whole. Else None. A desktop record feeds
    no tag reader: own_session_read never returns it.

    Never raises, because the guard's checks must not crash on any input. A transcript it cannot read
    (no path, a missing file, a folder, bad text) is None, the same as "no record"; a caller that needs
    the record treats None as no record. The type check comes first because open() reads an int as a file
    descriptor and would open, then close, a descriptor the caller owns."""
    if not isinstance(transcript, (str, os.PathLike)):
        return None
    try:
        return _scan(transcript, own_id, False, made, under)[3]
    except (OSError, TypeError, ValueError, RecursionError):
        return None


def _brief_start_tags(call_input):
    """The tags a create_session call with a brief line holds as a made session: its own tags, a cs-step tag for the step
    of its brief line when it has no cs-step tag (a start's tag names the step when both are there), a cs-topic tag for that
    line's Topic when it has no cs-topic tag, and a cs-repo tag for the repo its source_url names when it has no cs-repo tag. None when the call has no brief line, so a call that never
    named one is recorded as before. Only the made sessions of _scan hold it: the call's own record keeps the call's tags.
    The import is here, not at the top: hooks/stall_watch.py imports this module with no guard and must run with
    shared_names.py missing or stale (hooks/test_stall_watch_stop.py N4a, N4b); without it no brief line is read."""
    try:
        from shared_names import (LANE_BRIEF_LINE, REPO_TAG, STEP_TAG, TOPIC_TAG, lane_brief_first_line,
                                  lane_brief_step, lane_source_repo, lane_tags)
    except ImportError:
        return None
    step = lane_brief_step(call_input) if isinstance(call_input, dict) else ""
    if not step:
        return None
    tags = [str(t) for t in lane_tags(call_input)]
    if not any(t.startswith(STEP_TAG) for t in tags):
        tags.append(STEP_TAG + step)
    topic = LANE_BRIEF_LINE.match(lane_brief_first_line(call_input)).group("topic")
    if topic and not any(t.startswith(TOPIC_TAG) for t in tags):
        tags.append(TOPIC_TAG + topic)
    repo = lane_source_repo(call_input)
    if repo and not any(t.startswith(REPO_TAG) for t in tags):
        tags.append(REPO_TAG + repo)
    return tags


def created_sessions(transcript):
    """{session id: tags} of the sessions the create_session calls of a transcript started, minus each one an
    archive_session call archived after its create: its result is there and is no error (an unarchive_session call after that restores it). A create whose
    result names no session started none. A create with a brief line holds the tags of _brief_start_tags, so a start
    with no tags is known by its step and repo. Cost: one read of the transcript; no file written, no process."""
    made = {}
    _scan(transcript, None, True, made)
    return made


def _scan(transcript, own_id, created, made=None, under=None):
    """(tags, tagged_after, parent, record): the one pass over the transcript behind both readers. With a `made` dict,
    it also fills it with the sessions the create results name (created_sessions). With an `under` list, it gets the
    newest tagged `ccr` when the record returned is a newer one with no tags field."""
    uses, newest, parent, tagged_after, newest_ccr = set(), None, None, False, None
    bare = None  # a record with no tags field that follows newest_ccr
    newest_desktop = None
    creates = {}  # tool_use id -> (tags, parent) a create_session call set
    briefed = {}  # tool_use id -> the made session's tags, for a create_session call with a brief line (_brief_start_tags)
    archived = {}  # session id -> tags of a created session an archive_session call archived, for an unarchive
    archives = {}  # tool_use id -> the session id an archive_session call names
    with open(transcript, encoding="utf-8") as handle:
        for line in handle:
            try:
                content = json.loads(line)["message"]["content"]
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use" and str(block.get("name", "")).endswith("get_session"):
                    uses.add(block.get("id"))
                elif (created or made is not None) and block.get("type") == "tool_use" and str(block.get("name", "")).endswith("create_session"):
                    given = block.get("input", {}).get("tags") if isinstance(block.get("input"), dict) else None
                    brief_tags = _brief_start_tags(block.get("input"))
                    if brief_tags is not None:
                        briefed[block.get("id")] = brief_tags
                    if isinstance(given, list):
                        named = block["input"].get("parent_session_id")
                        creates[block.get("id")] = ([str(t) for t in given], named if isinstance(named, str) and named else None)
                elif made is not None and block.get("type") == "tool_use" and str(block.get("name", "")).endswith(
                        ("archive_session", "unarchive_session")):
                    given = block.get("input", {}).get("session_id") if isinstance(block.get("input"), dict) else None
                    if str(block["name"]).endswith("unarchive_session"):
                        if given in archived:
                            made[given] = archived.pop(given)
                    elif isinstance(given, str):
                        archives[block.get("id")] = given
                elif made is not None and block.get("type") == "tool_result" and block.get("tool_use_id") in archives:
                    given = archives.pop(block.get("tool_use_id"))
                    if given in made and block.get("is_error") is not True:
                        archived[given] = made.pop(given)
                elif block.get("type") == "tool_use" and str(block.get("name", "")).endswith("set_session_tags"):
                    # Only a call that names the own session changes the own tags. A call with no readable
                    # list of ids counts too: the safe reading is that it may have named this session.
                    ids = (block.get("input") or {}).get("session_ids") if isinstance(block.get("input"), dict) else None
                    if not isinstance(ids, list) or own_id in ids:
                        tagged_after = True
                elif block.get("type") == "tool_result" and (block.get("tool_use_id") in uses or block.get("tool_use_id") in creates
                                                                     or block.get("tool_use_id") in briefed):
                    body = block.get("content")
                    if isinstance(body, list):
                        body = "".join(b.get("text", "") for b in body if isinstance(b, dict))
                    if block.get("tool_use_id") in creates or block.get("tool_use_id") in briefed:
                        made_id = _created_session_id(body, block.get("is_error") is True)
                        if made is not None and made_id:
                            made[made_id] = briefed.get(block.get("tool_use_id")) or creates[block.get("tool_use_id")][0]
                        if created and made_id == own_id and block.get("tool_use_id") in creates:
                            (newest, parent), tagged_after, newest_ccr = creates[block.get("tool_use_id")], False, None
                            bare = None
                        continue
                    if not isinstance(body, str):
                        continue
                    try:
                        record = _record_json(body)
                        if own_id and isinstance(record, dict) and "ccr" not in record and record.get("sessionId") == own_id:
                            newest_desktop = record
                            continue
                        ccr = record["ccr"]
                        if ccr["id"] == own_id and isinstance(ccr.get("tags"), list):
                            newest, tagged_after, newest_ccr, bare = ccr["tags"], False, ccr, None
                            found = ccr.get("parent_session_id")
                            parent = found if isinstance(found, str) and found else None
                        elif ccr["id"] == own_id and "tags" not in ccr:
                            bare = ccr  # a cloud record with no tags field: a record, but no tag reading
                    except (ValueError, KeyError, TypeError):
                        continue
    if bare is not None:
        if under is not None and newest_ccr is not None:
            under.append(newest_ccr)
        return newest, tagged_after, parent, bare
    return newest, tagged_after, parent, newest_ccr if newest_ccr is not None else newest_desktop


# ---- The session roster (decision brief-ids-in-roster). Each hat lease on origin (decision lease) that is live is one row: the
# session that holds the hat, and the id a send names. The ids a transcript shows from the sessions tools are the second source:
# a lane has no row, but the session that started or listed it saw its id.
LEASE_TRACKING = "refs/remotes/origin/lease/"  # the hat lease refs as last fetched (hooks/session_start.sh, the lease command); never fetched here
LEASE_ROLE_WORDS = (("coordinator", "Coordinator"), ("triage", "Triage"), ("consultant", "Consultant"))  # the hats in the order the roster prints them, with the role word of each
_ROSTER_ID = re.compile(r"(?<![A-Za-z0-9_])(?:session_[0-9][A-Za-z0-9]*|" + _LOCAL_ID + ")")


def record_send_id(fields):
    """The id a send names for the lease record whose fields are `fields`: its `local:` line when that fully matches the local id
    shape, else its `holder:` line when that is a `session_<digit>...` id, else "" (the holder is a bare local uuid that no send
    can name). The one reader of a lease record's send id: the roster rows and the guards that find a session by its lease."""
    local, holder = fields.get("local", ""), fields.get("holder", "")
    if re.fullmatch(_LOCAL_ID, local):
        return local
    if _ROSTER_ID.fullmatch(holder) and holder.startswith("session_"):
        return holder
    return ""


def _live_leases(where, hats=None):
    """[(hat, role, record)] for each hat of `hats` (default every hat) whose lease ref in the checkout `where` holds a live
    lease, in hat order; record is the parsed lease record. A released record, a record that names an act's pid or child (an
    act's lease is no standing session), a hat with no ref, and a record that cannot be judged (lease.Unknown) are left out.
    None when the refs cannot be read (no folder, git did not start or failed), so a caller can tell that from no live lease.
    Cost: one `git for-each-ref` start, local; no network, no file written."""
    import lease
    if not isinstance(where, str) or not where or not os.path.isdir(where):
        return None
    named = [(hat, role) for hat, role in LEASE_ROLE_WORDS if hats is None or hat in hats]
    if not named:
        return []
    from git_reads import _git
    shown = _git(where, "for-each-ref", "--format=%(refname)%00%(objectname)%00%(contents)%00",
                 *[LEASE_TRACKING + hat for hat, _role in named])
    if shown is None or shown.returncode != 0:
        return None
    parts = shown.stdout.split("\x00")
    records = {}
    for at in range(0, len(parts) - 2, 3):
        records[parts[at].strip()[len(LEASE_TRACKING):]] = lease._parse(parts[at + 1], parts[at + 2])
    return _standing(named, records)


def _standing(named, records):
    """[(hat, role, record)] for each (hat, role) of `named` whose record in `records` ({hat: lease.Record}) is a live
    standing lease, in the order of `named` (_live_leases says what is left out)."""
    import lease
    live = []
    for hat, role in named:
        if hat not in records:
            continue
        record = records[hat]
        if "pid" in record.fields or "child" in record.fields:
            continue
        try:
            if not lease.live(record, hat):
                continue
        except lease.Unknown:
            continue
        live.append((hat, role, record))
    return live


def _lease_rows(where, hats=None):
    """[(hat, role, title, id)] for each hat of `hats` (default every hat) whose lease ref in the checkout `where` holds a
    live lease (_live_leases), in hat order. The id is the record's `local:` line when it fully matches the local id shape,
    else the `holder:` line when that is a `session_<digit>...` id, else "" (the holder is a bare local uuid that no send
    can name). title is the `roster:` line, "" when the record has none. None when the refs cannot be read.
    Cost: one `git for-each-ref` start, local; no network, no file written."""
    leases = _live_leases(where, hats)
    if leases is None:
        return None
    return [(hat, role, record.fields.get("roster", ""), record_send_id(record.fields)) for hat, role, record in leases]


def lease_held_by(where, hat, holders):
    """Whether the live lease on `hat` in the checkout `where` names one of `holders` on its `holder:` line: True or False,
    None when the refs cannot be read. It compares the holder line itself (lease.holder_id forms the session's own id), not the
    send id, which is "" for a holder of another shape. One local git read."""
    leases = _live_leases(where, (hat,))
    if leases is None:
        return None
    wanted = {h for h in holders if h}
    return any(record.fields.get("holder", "") in wanted for _hat, _role, record in leases)


def _asked_leases(where):
    """_live_leases as origin holds them now: a take or give back from another clone or cloud session writes no tracking ref
    here, so the fetched refs can name a hat that was given back and miss one just taken. None when origin cannot be read, a checkout with no origin included, so
    a caller says nothing. Cost: lease.records."""
    import lease
    try:
        records = lease.records(where, "origin", [hat for hat, _role in LEASE_ROLE_WORDS])
    except lease.Unknown:
        return None
    return _standing(LEASE_ROLE_WORDS, records)


def held_hat_lines(where, session_id, ask=False):
    """The line a resumed or compacted session reads for each hat it holds, so it takes the hat again and reads its role
    text (lease take prints it). The holder is lease.holder_id's, from the env, else the hook payload's `session_id`. [] when
    it holds none, has no id, or the leases cannot be read. With `ask` it asks origin (_asked_leases), for a compaction, where
    no fetch ran. Without, it reads the tracking refs (one local git read): session_start.sh asks so only after its own
    refresh of them succeeded."""
    import lease
    holder = lease.holder_id(os.environ, session_id)
    if not holder or not isinstance(where, str) or not os.path.isdir(where):
        return []
    return ["you hold `%s`; run `~/.claude/bin/lease take %s` now" % (hat, hat)
            for hat, _role, record in (_asked_leases if ask else _live_leases)(where) or () if record.fields.get("holder", "") == holder]


def lease_rows_read(where):
    """lease_roster_rows, but None when the lease refs of the checkout `where` cannot be read, so a caller can tell an
    unreadable roster from one with no live lease."""
    found = _lease_rows(where)
    return None if found is None else [(role, title, sid) for _hat, role, title, sid in found]


def lease_roster_rows(where):
    """[(role, title, id)] for each hat with a live lease in the checkout `where`, in hat order (coordinator, triage,
    consultant). id is "" when the lease records no id a send can name. [] when none is live or the refs cannot
    be read. One local git read (_lease_rows)."""
    return lease_rows_read(where) or []


def lease_send_id(where, hat):
    """The send id (`local_<uuid>` from the lease's `local:` line, else a `session_<digit>...` holder) of the live lease on
    `hat` in the checkout `where`, else None: no ref, a released or unreadable lease, or no usable id. One local git read."""
    for _hat, _role, _title, sid in _lease_rows(where, (hat,)) or ():
        return sid or None
    return None


def _listed_rows(parsed):
    """[(id, tags)] from one parsed get_session or list_sessions result: a record with an id, or a list of them under
    `ccr.data`, `data` or `sessions`, or a bare list. A row with no string id or no list of tags is skipped."""
    if isinstance(parsed, dict):
        inner = parsed.get("ccr") if isinstance(parsed.get("ccr"), dict) else parsed
        if "id" in inner:
            rows = [inner]
        else:
            rows = next((inner[k] for k in ("data", "sessions") if isinstance(inner.get(k), list)), [])
    else:
        rows = parsed if isinstance(parsed, list) else []
    return [(row["id"], [str(t) for t in row["tags"]]) for row in rows
            if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("tags"), list)]


def _list_rows(body):
    """(rows, has_more) of a list_sessions body: `{"ccr": {"data": [rows], "has_more": bool}}`, bare or in the
    untrusted wrapper. Each row is (id, tags, archived). Raises ValueError, KeyError, TypeError or AttributeError when
    the body is not that."""
    ccr = _record_json(body)["ccr"]
    rows, more = ccr["data"], ccr["has_more"]
    if not isinstance(rows, list) or not isinstance(more, bool):
        raise ValueError("not a list page")
    found = []
    for row in rows:
        tags = row.get("tags") or []
        if not isinstance(row.get("id"), str) or not isinstance(tags, list):
            raise ValueError("not a session row")
        found.append((row["id"], [str(t) for t in tags], "ARCHIVED" in str(row.get("session_status", "")).upper()))
    return found, more


def _peer_sender_ids(record):
    """The session ids of the sender, when `record` is the harness's own record of a message this session received:
    a meta user record, or a queued_command attachment (a message that arrived during a turn), with an origin of kind
    peer. Only that structural field is read, because a message's text can name any id. `from` is the id, with
    `bridge:` before a cloud one; a `uds:` socket's id is in `fromSession`."""
    holder = record
    if record.get("type") == "attachment":
        holder = record.get("attachment")
        if not isinstance(holder, dict) or holder.get("type") != "queued_command":
            return []
    elif record.get("type") != "user":
        return []
    origin = holder.get("origin")
    if holder.get("isMeta") is not True or not isinstance(origin, dict) or origin.get("kind") != "peer":
        return []
    named = (origin.get(key) for key in ("from", "fromSession"))
    ids = (value.removeprefix("bridge:") for value in named if isinstance(value, str))
    return [sid for sid in ids if _CREATED_ID.fullmatch(sid)]


def _transcript_blocks(transcript, senders=None):
    """Each content block dict of the transcript, in order. A line that does not parse, a message with no content list
    and a block that is not a dict yield nothing. With a `senders` set, the same pass adds to it the sender id of each
    received message (_peer_sender_ids). Raises OSError when the transcript cannot be read."""
    with open(transcript, encoding="utf-8") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            if senders is not None:
                senders.update(_peer_sender_ids(record))
            message = record.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, list):
                continue
            for block in content:
                if isinstance(block, dict):
                    yield block


def list_sessions_read(transcript):
    """(rows, whole) of the list_sessions reads in a transcript (rule lane-step-dup). `rows` maps each session id a read
    showed to (tags, archived), the newest row deciding. `whole` is True when one chain of reads is the whole list: a
    read with no cursor, then reads whose after_id is the previous page's last row id, the last with has_more false.
    A tags, mine or before_id read lists only part of the sessions and breaks a chain, as does an after_id that is not
    the previous page's last row id. A read whose text does not parse adds no rows and breaks the chain. A whole read
    stays whole after later reads, because every session they show is a row here.
    Cost: one read of the transcript; no file written, no process."""
    rows, whole, chain = {}, False, None  # chain: the last row id of the newest page of an unbroken chain, else None
    reads = {}  # tool_use id -> (after_id, partial) of a list_sessions call
    for block in _transcript_blocks(transcript):
        given = block.get("input")
        if block.get("type") == "tool_use" and str(block.get("name", "")).endswith("list_sessions"):
            partial = not isinstance(given, dict) or bool(given.get("before_id") or given.get("tags") or given.get("mine"))
            after = given.get("after_id") if isinstance(given, dict) and not partial else None
            reads[block.get("id")] = (after if isinstance(after, str) and after else None, partial)
        elif block.get("type") == "tool_result" and block.get("tool_use_id") in reads:
            body = block.get("content")
            if isinstance(body, list):
                body = "".join(b.get("text", "") for b in body if isinstance(b, dict))
            try:
                page, more = _list_rows(body)
            except (ValueError, KeyError, TypeError, AttributeError):
                chain = None
                continue
            for sid, tags, archived in page:
                rows[sid] = (tags, archived)
            after, partial = reads[block.get("tool_use_id")]
            linked = not partial and (after is None or (chain is not None and after == chain))
            if linked and not more:
                whole, chain = True, None
            else:
                chain = page[-1][0] if linked and page else None
    return rows, whole


def _sessions_seen(transcript, senders):
    """The pass behind sessions_seen. Raises OSError when the transcript cannot be read."""
    kinds, seen = {}, []
    for block in _transcript_blocks(transcript, senders):
        name = str(block.get("name", ""))
        if block.get("type") == "tool_use":
            for kind in ("list_sessions", "get_session", "create_session"):
                if name.endswith(kind):
                    given = block.get("input", {}).get("tags") if isinstance(block.get("input"), dict) else None
                    kinds[block.get("id")] = (kind, given)
        elif block.get("type") == "tool_result" and block.get("tool_use_id") in kinds:
            kind, given = kinds[block.get("tool_use_id")]
            body = block.get("content")
            if isinstance(body, list):
                body = "".join(b.get("text", "") for b in body if isinstance(b, dict))
            if not isinstance(body, str):
                continue
            if kind == "create_session":
                created = _created_session_id(body, block.get("is_error") is True)
                if created and isinstance(given, list):
                    seen.append((created, [str(t) for t in given]))
                continue
            try:
                seen += _listed_rows(_record_json(body))
            except (ValueError, KeyError, TypeError):
                continue
    return seen


def sessions_seen(transcript, senders=None):
    """[(id, tags)] for each session the transcript's get_session, list_sessions and create_session results show, each
    sighting its own entry. A `senders` set gets the ids that sent this session a message, from the same read; any
    other value collects none. A create_session result names the id and the call's input names the tags. A line or
    result that does not parse is skipped. The ids are data. Never raises, because the guard's checks must not crash on any
    input: a transcript it cannot read (no path, a missing file, a folder) is None, which is not the same as an empty list."""
    if not isinstance(transcript, (str, os.PathLike)):
        return None
    try:
        return _sessions_seen(transcript, senders if isinstance(senders, set) else None)
    except (OSError, TypeError, ValueError, RecursionError):
        return None


def roster_session_lines(where, printed="", share=1):
    """The lines SessionStart prints for the roster of the checkout `where`, a list of strings. Rows come from
    lease_roster_rows; the source and the status words say the roster is the lease records', not live. A hat whose lease
    records no usable id prints its role and says the id is not recorded.
    Rows are the part that grows. Plain stdout has one cap for the whole start (the stdout row of hooks/limits.json), so
    hook_text.fit cuts them to the room PRINTED leaves, one SHARE of it: the header and status lines stay, then the first
    rows, then a last line naming list_sessions. The status line comes before the rows so the cut cannot lose it.
    Without hook_text the lines print whole."""
    from git_reads import github_repo
    rows = lease_roster_rows(where)
    if not rows:
        return ["roster: no live hat lease on origin (read from refs/remotes/origin/lease/<hat>); a standing session takes "
                "its hat lease with `lease take <hat>` to appear here; run list_sessions for the ids, and never type an "
                "id by hand."]
    repo = github_repo(where) or "unknown repo"
    head = ["standing sessions of %s, from the live hat leases on origin (refs/heads/lease/<hat>):" % repo,
            "Status is from the lease records, not live: run list_sessions for live status. A brief names "
            "a role or a slug, never an id typed by hand; send_message takes the id from a row below or from "
            "your own list_sessions read. A standing session takes its hat lease with `lease take <hat>` to appear here."]
    lines = []
    for role, title, sid in rows:
        named = "%s%s" % (role, ' "%s"' % title if title else "")
        if sid:
            lines.append("  %s, %s, repo %s" % (named, sid, repo))
        else:
            lines.append("  %s: lease held, id not recorded: the holder gives back and takes once to show its id, repo %s"
                         % (named, repo))
    try:
        import hook_text
        # print() ends the block with a newline, which counts as printed too.
        return hook_text.fit("\n".join(head), lines, "", "run list_sessions for the rest",
                             "stdout", printed=printed + "\n", share=share).split("\n")
    except Exception:  # a cut that cannot run must not hide the roster
        return head + lines


if __name__ == "__main__":
    # `own_session.py roster-lines <checkout> [<share> [<resumed session id>]]`: the SessionStart roster block. With a share,
    # stdin holds the text already printed (hook_text.fit printed=, share=). With a session id, which the hook passes on a
    # resume whose refresh succeeded, the held-hat lines print first and whole, and the roster is cut to the room they leave. Silent on any failure.
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    if len(sys.argv) in (3, 4, 5) and sys.argv[1] == "roster-lines":
        try:
            seen = sys.stdin.buffer.read().decode("utf-8", "replace") if len(sys.argv) > 3 else ""
            if len(sys.argv) == 5:
                for line in held_hat_lines(sys.argv[2], sys.argv[4]):
                    print(line, flush=True)
                    seen += line + "\n"
            share = int(sys.argv[3]) if len(sys.argv) > 3 else 1
            print("\n".join(roster_session_lines(sys.argv[2], seen, share)))
        except Exception:
            pass
