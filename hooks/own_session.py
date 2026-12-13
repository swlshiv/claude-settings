"""The one reader of a session's own get_session and create_session records in its transcript, and of the session
roster: the live hat leases of the repo (refs/remotes/origin/lease/<hat>, decision lease), and the session ids a
transcript's list_sessions, get_session and create_session results show (decision brief-ids-in-roster).

hooks/guard_merge.py (merge role, trust card, archive proofs), lint/report_guard.py (lane or
owner-facing pick guard) and hooks/guard_load_brake.py (lane brake) read it. It is its own small module so the Stop hook can import it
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


def agent_transcript_path(transcript, agent_id):
    """The agent's own transcript: `agent-<agent_id>.jsonl` in agent_transcript_dir. The caller passes an agent_id
    already checked against guard.AGENT_ID."""
    return os.path.join(agent_transcript_dir(transcript), "agent-" + agent_id + ".jsonl")


def tag_name(tag):
    """A tag as it is compared: stripped and casefolded, as hooks/guard.py reads tags."""
    return str(tag).strip().casefold()


def own_session_read(transcript, own_id, created=False):
    """(tags, tagged_after, parent): the tags and parent_session_id of the newest get_session result
    whose ccr.id is own_id, else None for each, and whether a set_session_tags call follows that
    result. With `created`, a create_session call whose result names own_id is a record too: its tags
    are the call's input.tags, its parent is None unless the input names parent_session_id. The newest
    record of either kind decides. Without it, only get_session counts."""
    return _scan(transcript, own_id, created)[:3]


def own_record_and_created(transcript, own_id):
    """(tags, parent, made): the tags and parent_session_id of the own newest record (get_session, or the create_session
    that made it), and made, the sessions the transcript's create_session calls started (created_sessions). A record with
    no tags key reads as tags []; with no record, tags is None. Never raises. Cost: one read of the transcript."""
    record, made = record_and_created(transcript, own_id)
    if record is None:
        return None, None, made
    parent = record.get("parent_session_id")
    return record.get("tags") or [], parent if isinstance(parent, str) and parent else None, made


def record_and_created(transcript, sid):
    """(record, made): the newest record of `sid`, a record with no tags key included, or None; and made, {session id:
    record} of created_sessions. Never raises: a transcript it cannot read is (None, {}). Cost: one read of the
    transcript; no file written, no process."""
    if not isinstance(transcript, (str, os.PathLike)):
        return None, {}
    made = {}
    try:
        record = _scan(transcript, sid, True, made, keyless=True)[3]
    except (OSError, TypeError, ValueError, RecursionError):
        return None, {}
    return record, made


def session_record(transcript, sid):
    """(record, stale): the newest record of `sid` in the transcript, from get_session or from the create_session that
    started it, a record with no tags key included; and whether a set_session_tags call follows it. A create's record
    has the shape get_session returns (_created_record). (None, False) with no record or a transcript it cannot read:
    never raises. Cost: one read of the transcript; no file written, no process."""
    if not isinstance(transcript, (str, os.PathLike)):
        return None, False
    try:
        found = _scan(transcript, sid, True, keyless=True)
    except (OSError, TypeError, ValueError, RecursionError):
        return None, False
    return found[3], found[1]


def record_tags(body, own_id):
    """The set of tags the get_session result `body` holds for own_id, empty for a record with no tags key, or None when
    it is no record of own_id. Never raises."""
    try:
        ccr = _record_json(body)["ccr"]
        return set(ccr.get("tags") or []) if ccr["id"] == own_id else None
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None


def own_session_ccr(transcript, own_id):
    """The whole `ccr` dict of the newest get_session result whose ccr.id is own_id, else None. The
    branch and source fields of the record are read from it (lane-closes-after-records). Never raises
    (_scan_or_none): a caller that needs the record treats None as no record."""
    return _scan_or_none(transcript, own_id)[3]


def own_record(transcript, own_id):
    """(tags, tagged_after, ccr) of the newest get_session result whose ccr.id is own_id, a record with no `tags` key
    included. tags is None for such a record. ccr is None when no record names own_id. The readers that judge a session
    by its parent id or title use this one: the tags readers above skip a record with no tags. Never raises
    (_scan_or_none): a transcript it cannot read is (None, False, None). Cost: one transcript read; no file written, no
    process."""
    tags, tagged_after, _parent, ccr = _scan_or_none(transcript, own_id, keyless=True)
    return tags, tagged_after, ccr


def _scan_or_none(transcript, own_id, keyless=False):
    """_scan with `created` off, for the readers that never raise, because the guard's checks must not crash on any
    input. A transcript it cannot read (no path, a missing file, a folder, bad text) is (None, False, None, None), the
    same as "no record". The type check comes first because open() reads an int as a file descriptor and would open,
    then close, a descriptor the caller owns."""
    none = (None, False, None, None)
    if not isinstance(transcript, (str, os.PathLike)):
        return none
    try:
        return _scan(transcript, own_id, False, keyless=keyless)
    except (OSError, TypeError, ValueError, RecursionError):
        return none


def created_sessions(transcript):
    """{session id: record} of the sessions the create_session calls of a transcript started, minus each one an
    archive_session call names after its create (an unarchive_session call after that restores it). A create whose
    result names no session started none. Cost: one read of the transcript; no file written, no process."""
    made = {}
    _scan(transcript, None, True, made)
    return made


def _created_record(made_id, given):
    """A create_session call's input, shaped as the record get_session returns for the session it started: its title,
    its parent_session_id, its source_url as session_context.sources, and its tags when the input has a list of them."""
    record = {"id": made_id, "title": given.get("title"), "parent_session_id": given.get("parent_session_id"),
              "session_context": {"sources": [{"git_repository": {"url": given.get("source_url")}}]}}
    if isinstance(given.get("tags"), list):
        record["tags"] = [str(t) for t in given["tags"]]
    return record


def _scan(transcript, own_id, created, made=None, keyless=False):
    """(tags, tagged_after, parent, ccr): the one pass over the transcript behind the readers. With a `made` dict,
    it also fills it with the sessions the create results name (created_sessions). With `keyless`, a get_session record
    with no `tags` key (or a null one) is a record too, with tags None, and so is a create_session call that sends none."""
    uses, newest, parent, tagged_after, newest_ccr = set(), None, None, False, None
    creates = {}  # tool_use id -> the input of a create_session call
    archived = {}  # session id -> record of a created session an archive_session call named, for an unarchive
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
                elif created and block.get("type") == "tool_use" and str(block.get("name", "")).endswith("create_session"):
                    if isinstance(block.get("input"), dict):
                        creates[block.get("id")] = block["input"]
                elif made is not None and block.get("type") == "tool_use" and str(block.get("name", "")).endswith(
                        ("archive_session", "unarchive_session")):
                    given = block.get("input", {}).get("session_id") if isinstance(block.get("input"), dict) else None
                    if str(block["name"]).endswith("unarchive_session"):
                        if given in archived:
                            made[given] = archived.pop(given)
                    elif given in made:
                        archived[given] = made.pop(given)
                elif block.get("type") == "tool_use" and str(block.get("name", "")).endswith("set_session_tags"):
                    # Only a call that names the own session changes the own tags. A call with no readable
                    # list of ids counts too: the safe reading is that it may have named this session.
                    ids = (block.get("input") or {}).get("session_ids") if isinstance(block.get("input"), dict) else None
                    if not isinstance(ids, list) or own_id in ids:
                        tagged_after = True
                elif block.get("type") == "tool_result" and (block.get("tool_use_id") in uses or block.get("tool_use_id") in creates):
                    body = block.get("content")
                    if isinstance(body, list):
                        body = "".join(b.get("text", "") for b in body if isinstance(b, dict))
                    if block.get("tool_use_id") in creates:
                        made_id = _created_session_id(body, block.get("is_error") is True)
                        if not made_id:
                            continue
                        record = _created_record(made_id, creates[block.get("tool_use_id")])
                        if made is not None:
                            made[made_id] = record
                        if made_id == own_id and ("tags" in record or keyless):
                            named = record["parent_session_id"]
                            newest, tagged_after, newest_ccr = record.get("tags"), False, record
                            parent = named if isinstance(named, str) and named else None
                        continue
                    if not isinstance(body, str):
                        continue
                    try:
                        ccr = _record_json(body)["ccr"]
                        tags = ccr.get("tags")
                        if ccr["id"] == own_id and (isinstance(tags, list) or (keyless and tags is None)):
                            newest, tagged_after, newest_ccr = tags, False, ccr
                            found = ccr.get("parent_session_id")
                            parent = found if isinstance(found, str) and found else None
                    except (ValueError, KeyError, TypeError, AttributeError):
                        continue
    return newest, tagged_after, parent, newest_ccr


# ---- The session roster (decision brief-ids-in-roster). Each hat lease on origin (decision lease) that is live is one row: the
# session that holds the hat, and the id a send names. The ids a transcript shows from the sessions tools are the second source:
# a lane has no row, but the session that started or listed it saw its id.
LEASE_TRACKING = "refs/remotes/origin/lease/"  # the hat lease refs as the checkout last fetched them (hooks/session_start.sh); never fetched here
LEASE_ROLE_WORDS = (("coordinator", "Coordinator"), ("triage", "Triage"), ("consultant", "Consultant"),
                    ("batch-runner", "Batch runner"))  # the hats in the order the roster prints them, with the role word of each
_ROSTER_ID = re.compile(r"(?<![A-Za-z0-9_])(?:session_[0-9][A-Za-z0-9]*|" + _LOCAL_ID + ")")


def _lease_rows(where, hats=None):
    """[(hat, role, title, id)] for each hat of `hats` (default every hat) whose lease ref in the checkout `where` holds a
    live lease, in hat order. The id is the record's `local:` line when it fully matches the local id shape, else the
    `holder:` line when that is a `session_<digit>...` id, else "" (the holder is a bare local uuid that no send can name). A
    released record, a record that names an act's pid or child (an act's lease is no standing session), a hat with no ref, and a
    record that cannot be judged (lease.Unknown) give no row. title is the `roster:` line, "" when the record has none.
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
        records[parts[at].strip()[len(LEASE_TRACKING):]] = (parts[at + 1], parts[at + 2])
    rows = []
    for hat, role in named:
        if hat not in records:
            continue
        sha, message = records[hat]
        record = lease._parse(sha, message)
        if "pid" in record.fields or "child" in record.fields:
            continue
        try:
            if not lease.live(record, hat):
                continue
        except lease.Unknown:
            continue
        fields = record.fields
        local, holder = fields.get("local", ""), fields.get("holder", "")
        if re.fullmatch(_LOCAL_ID, local):
            sid = local
        elif _ROSTER_ID.fullmatch(holder) and holder.startswith("session_"):
            sid = holder
        else:
            sid = ""
        rows.append((hat, role, fields.get("roster", ""), sid))
    return rows


def lease_rows_read(where):
    """lease_roster_rows, but None when the lease refs of the checkout `where` cannot be read, so a caller can tell an
    unreadable roster from one with no live lease."""
    found = _lease_rows(where)
    return None if found is None else [(role, title, sid) for _hat, role, title, sid in found]


def lease_roster_rows(where):
    """[(role, title, id)] for each hat with a live lease in the checkout `where`, in hat order (coordinator, triage,
    consultant, batch-runner). id is "" when the lease records no id a send can name. [] when none is live or the refs cannot
    be read. One local git read (_lease_rows)."""
    return lease_rows_read(where) or []


def lease_send_id(where, hat):
    """The send id (`local_<uuid>` from the lease's `local:` line, else a `session_<digit>...` holder) of the live lease on
    `hat` in the checkout `where`, else None: no ref, a released or unreadable lease, or no usable id. One local git read."""
    for _hat, _role, _title, sid in _lease_rows(where, (hat,)) or ():
        return sid or None
    return None


def _listed_rows(parsed):
    """[(id, record)] from one parsed get_session or list_sessions result: a record with an id, or a list of them under
    `ccr.data`, `data` or `sessions`, or a bare list. A row with no string id is skipped."""
    if isinstance(parsed, dict):
        inner = parsed.get("ccr") if isinstance(parsed.get("ccr"), dict) else parsed
        if "id" in inner:
            rows = [inner]
        else:
            rows = next((inner[k] for k in ("data", "sessions") if isinstance(inner.get(k), list)), [])
    else:
        rows = parsed if isinstance(parsed, list) else []
    return [(row["id"], row) for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)]


def _list_rows(body):
    """(rows, has_more) of a list_sessions body: `{"ccr": {"data": [rows], "has_more": bool}}`, bare or in the
    untrusted wrapper. Each row is (id, record, archived). Raises ValueError, KeyError, TypeError or AttributeError when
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
        found.append((row["id"], row, "ARCHIVED" in str(row.get("session_status", "")).upper()))
    return found, more


def _transcript_blocks(transcript):
    """Each content block dict of the transcript, in order. A line that does not parse, a message with no content list
    and a block that is not a dict yield nothing. Raises OSError when the transcript cannot be read."""
    with open(transcript, encoding="utf-8") as handle:
        for line in handle:
            try:
                content = json.loads(line)["message"]["content"]
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(content, list):
                continue
            for block in content:
                if isinstance(block, dict):
                    yield block


def list_sessions_read(transcript):
    """(rows, whole) of the list_sessions reads in a transcript (rule lane-step-dup). `rows` maps each session id a read
    showed to (record, archived), the newest row deciding. `whole` is True when one chain of reads is the whole list: a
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
            for sid, record, archived in page:
                rows[sid] = (record, archived)
            after, partial = reads[block.get("tool_use_id")]
            linked = not partial and (after is None or (chain is not None and after == chain))
            if linked and not more:
                whole, chain = True, None
            else:
                chain = page[-1][0] if linked and page else None
    return rows, whole


def _sessions_seen(transcript):
    """The pass behind sessions_seen. Raises OSError when the transcript cannot be read."""
    kinds, seen = {}, []
    for block in _transcript_blocks(transcript):
        name = str(block.get("name", ""))
        if block.get("type") == "tool_use":
            for kind in ("list_sessions", "get_session", "create_session"):
                if name.endswith(kind):
                    kinds[block.get("id")] = (kind, block.get("input"))
        elif block.get("type") == "tool_result" and block.get("tool_use_id") in kinds:
            kind, given = kinds[block.get("tool_use_id")]
            body = block.get("content")
            if isinstance(body, list):
                body = "".join(b.get("text", "") for b in body if isinstance(b, dict))
            if not isinstance(body, str):
                continue
            if kind == "create_session":
                created = _created_session_id(body, block.get("is_error") is True)
                if created and isinstance(given, dict):
                    seen.append((created, _created_record(created, given)))
                continue
            try:
                seen += _listed_rows(_record_json(body))
            except (ValueError, KeyError, TypeError):
                continue
    return seen


def sessions_seen(transcript):
    """[(id, record)] for each session the transcript's get_session, list_sessions and create_session results show, each
    sighting its own entry. A create_session result names the id and the call's input is the record (_created_record). A line or result
    that does not parse is skipped. The ids are data. Never raises, because the guard's checks must not crash on any
    input: a transcript it cannot read (no path, a missing file, a folder) is None, which is not the same as an empty list."""
    if not isinstance(transcript, (str, os.PathLike)):
        return None
    try:
        return _sessions_seen(transcript)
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
            "Status is from the lease records, not live: run list_sessions for live status (tag cs-repo:%s). A brief names "
            "a role or a slug, never an id typed by hand; send_message takes the id from a row below or from "
            "your own list_sessions read. A standing session takes its hat lease with `lease take <hat>` to appear here." % repo]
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
        return hook_text.fit("\n".join(head), lines, "", "run list_sessions (tag cs-repo:%s) for the rest" % repo,
                             "stdout", printed=printed + "\n", share=share).split("\n")
    except Exception:  # a cut that cannot run must not hide the roster
        return head + lines


if __name__ == "__main__":
    # `own_session.py roster-lines <checkout> [<share>]`: the SessionStart roster block. With a share, stdin holds the text
    # already printed (hook_text.fit printed=, share=). Silent on any failure.
    if len(sys.argv) in (3, 4) and sys.argv[1] == "roster-lines":
        try:
            if len(sys.argv) == 4:
                seen = sys.stdin.buffer.read().decode("utf-8", "replace")
                print("\n".join(roster_session_lines(sys.argv[2], seen, int(sys.argv[3]))))
            else:
                print("\n".join(roster_session_lines(sys.argv[2])))
        except Exception:
            pass
