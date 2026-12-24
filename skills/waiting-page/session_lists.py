#!/usr/bin/env python3
"""The waiting page's database as this session's own `db_list` results hold it: the one reader of those results, for
`export_page.py --from-session` (decision page-moves-off-claude-artifacts). The session picks and types no record.

It reads this session's transcript from the end, until it holds a call with no `cursor` for each collection, and takes
for each the chain that call starts: each later call that passes the last nextCursor, to an empty one. A chain that does
not end, a `count` that differs from the documents read, a document that came back `tooLarge`, a list run with
`asLevel` or a filter, and a list of a page that is not the registered one each raise NoSet, as does a list that only an
agent's transcript holds.

Only a tool_result of a `db_list` call is read, and only the block after its summary holds documents, so a document
whose text looks like a result stays data.

Cost: one read of the transcript from its end, one read of each saved list file, and of each agent transcript only
when a collection is missing. It starts no process; layout.py starts up to two `git show` for a checkout with no extras
file. It writes nothing.
"""
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
for _root in (os.path.join(HERE, "..", ".."), os.path.join(os.path.expanduser("~"), ".claude")):
    for _name in ("hooks", "lint"):
        sys.path.append(os.path.join(_root, _name))

LIST_VERB = "list"
# A list input key outside these may filter the page it returns, and `count` would not show it.
LIST_KEYS = frozenset(("slug", "collection", "limit", "cursor", "as_file", "asLevel"))
# The block that names a saved result's file. The real block closes a bracket after the address.
SAVED = re.compile(r"\[Resource from claude-artifacts at artifact-db://[^\s\]]+\]? Binary content \([^)\r\n]*\) "
                   r"saved to ([^\r\n]+?)\s*")
FENCE = "<untrusted-document-"
AGAIN = "list it again from its first page with db_list and as_file: true"


class NoSet(Exception):
    """The one-line verdict, `unknown - ...` or `refused - ...`, of a transcript that holds no usable set."""


class ListSet:
    """`docs` {collection: {doc id: data}}, `first` the epoch of the set's earliest list, `digest` of the lists' times and
    documents, `accounts` the labels of the listed page's links."""

    def __init__(self, docs, first, digest, accounts):
        self.docs, self.first, self.digest, self.accounts = docs, first, digest, accounts


def transcript_path():
    """This session's transcript (the copy with the latest record), "" when none can be read."""
    from proc_env import TAG_NAME  # the one home of the name of the variable that holds the session id
    session = os.environ.get(TAG_NAME)
    if not session:
        return ""
    from swlshiv_precompaction import find_transcript
    path = find_transcript(session)
    return path if path and os.access(path, os.R_OK) else ""


def _result_texts(block):
    content = block.get("content")
    if isinstance(content, str):
        return [content]
    return [b["text"] for b in content or () if isinstance(b, dict) and isinstance(b.get("text"), str)]


def _list_calls(path, collections):
    """(calls in file order, a sidechain list was seen). A call is (collection, input, timestamp, result texts or None).
    Read from the end, so a result is met before its call."""
    import _transcript
    calls, results, started, seen, aside = [], {}, set(), set(), False
    with open(path, "rb") as handle:
        for line in _transcript.lines_backwards_of(handle):
            # a list's result holds `nextCursor`, and its call the tool's name: no other line is parsed
            if b"nextCursor" not in line and b"__db_list" not in line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            for block in _transcript.tool_results(record):
                if not block.get("is_error"):
                    results.setdefault(block.get("tool_use_id"), _result_texts(block))
            for use in _transcript.tool_uses(record):
                tool_input = use.get("input")
                if _transcript.tool_verb(use.get("name")) != LIST_VERB or not isinstance(tool_input, dict):
                    continue
                name = tool_input.get("collection")
                if name not in collections or use.get("id") in seen:
                    continue
                if record.get("isSidechain"):
                    aside = True
                    continue
                seen.add(use.get("id"))
                calls.append((name, tool_input, record.get("timestamp"), results.get(use.get("id"))))
                if not tool_input.get("cursor"):
                    started.add(name)
            if len(started) == len(collections):
                break
    return calls[::-1], aside


def _agent_listed(path):
    """True when an agent transcript of the session at `path` holds a db_list call."""
    folder = os.path.join(glob.escape(os.path.splitext(path)[0]), "subagents")
    for name in glob.glob(os.path.join(folder, "**", "*.jsonl"), recursive=True):
        with open(name, "rb") as handle:
            if any(b"__db_list" in line for line in handle):
                return True
    return False


def _object(text):
    try:
        found = json.loads(text)
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def _json_lines(text, name):
    """One JSON object per line. Split on "\\n" alone: a JSON string may hold other line separators as they are."""
    rows = [_object(line) for line in text.split("\n") if line.strip()]
    if None in rows:
        raise NoSet("unknown - %s: a line of its list is not one JSON object; %s" % (name, AGAIN))
    return rows


def _page(texts, name):
    """(rows, nextCursor, count) of one result, or None for a result with no summary, such as an error or one that was
    too large to show. The documents are read from the block after the summary only."""
    for at, text in enumerate(texts or ()):
        summary = _object(text)
        if summary is not None and "nextCursor" in summary:
            break
    else:
        return None
    after = texts[at + 1] if at + 1 < len(texts) else ""
    saved = SAVED.fullmatch(after)
    if isinstance(summary.get("docs"), list):
        rows = summary["docs"]
    elif saved:
        try:
            with open(saved.group(1), encoding="utf-8") as handle:
                rows = _json_lines(handle.read(), name)
        except (OSError, UnicodeDecodeError) as err:
            raise NoSet("unknown - %s: its saved list file cannot be read (%s); %s" % (name, type(err).__name__, AGAIN))
    elif after.startswith(FENCE):
        lines = after.split("\n")
        closing = "</" + lines[0].strip()[1:]
        ends = [number for number, line in enumerate(lines) if line.strip() == closing]
        if not ends:
            return None
        rows = _json_lines("\n".join(lines[1:ends[-1]]), name)
    else:
        rows = []  # nothing to return: the summary alone
    count = summary.get("count", len(rows) if "docs" in summary else None)
    return rows, summary["nextCursor"], count


def _chain(name, calls):
    """The (input, timestamp, rows, count) of each page of the newest chain of `name`."""
    starts = [at for at, call in enumerate(calls) if not call[1].get("cursor")]
    pages, wanted = [], None
    for _name, tool_input, when, texts in calls[starts[-1]:]:
        if (tool_input.get("cursor") or None) != wanted:
            continue
        found = _page(texts, name)
        if found is None:
            continue  # a retry with the same cursor may still answer
        rows, wanted, count = found
        pages.append((tool_input, when, rows, count))
        if wanted == "":
            return pages
    raise NoSet("unknown - %s: the newest db_list chain did not reach an empty cursor; %s" % (name, AGAIN))


def _page_of(name, pages, registered):
    """The artifact id of the one registered page that each list of `name` names."""
    import layout
    found = set()
    for tool_input, _when, _rows, _count in pages:
        if tool_input.get("asLevel") is not None:
            raise NoSet("refused - %s: listed with asLevel, which may hide documents; list it without" % name)
        extra = sorted(set(tool_input) - LIST_KEYS)
        if extra:
            raise NoSet("refused - %s: listed with %s, which may leave documents out; list it without"
                        % (name, ", ".join(extra)))
        found.add(layout.artifact_id(tool_input.get("slug")))
    if len(found) != 1 or not found <= set(registered):
        raise NoSet("refused - %s: its newest list is not of one page that this repo's registry names as its waiting "
                    "page" % name)
    return found.pop()


def _docs(name, pages):
    """{doc id: data} of a chain, with each page's count checked against what was read."""
    docs = {}
    for _input, _when, rows, count in pages:
        if count != len(rows):
            raise NoSet("refused - %s: the result's count is %s and %d document(s) were read; %s"
                        % (name, count, len(rows), AGAIN))
        for row in rows:
            doc_id = row.get("id") if isinstance(row, dict) else None
            # the id names the copy's file
            if not isinstance(doc_id, str) or doc_id in ("", ".", "..") or any(c in doc_id for c in "/\\\0"):
                raise NoSet("refused - %s: a document's id is no plain file name" % name)
            if row.get("tooLarge"):
                raise NoSet("refused - %s: a document came back tooLarge, with no data; %s" % (name, AGAIN))
            if "data" not in row:
                raise NoSet("unknown - %s: a document came back with no data; %s" % (name, AGAIN))
            docs[doc_id] = row["data"]
    return docs


def read_set(top, collections):
    """The ListSet of the newest chains in this session's transcript, for the checkout `top`. NoSet when there is none."""
    import _transcript
    import layout
    path = transcript_path()
    if not path:
        raise NoSet("unknown - no transcript of this session can be read, so it holds no db_list results")
    calls, aside = _list_calls(path, collections)
    mine = {name: [call for call in calls if call[0] == name] for name in collections}
    missing = [name for name in collections if not any(not call[1].get("cursor") for call in mine[name])]
    if missing:
        names = ", ".join(missing)
        if aside or _agent_listed(path):
            raise NoSet("refused - this session's transcript holds no db_list of %s, and an agent ran lists: an agent's "
                        "results sit in its own transcript, so this session lists all six itself" % names)
        raise NoSet("unknown - this session ran no db_list of %s; list it, then run again" % names)
    try:
        registered = layout.page_accounts(top)
    except layout.LayoutError as err:
        raise NoSet("unknown - the artifacts registry cannot be read: %s" % " ".join(str(err).split()))
    chains = {name: _chain(name, mine[name]) for name in collections}
    ids = {_page_of(name, chains[name], registered) for name in collections}
    if len(ids) != 1:
        raise NoSet("refused - the newest lists are of two accounts' copies of the page; list all six from one page")
    docs = {name: _docs(name, chains[name]) for name in collections}
    times = sorted(_transcript.parse_utc_timestamp(when) or 0 for name in collections for _i, when, _r, _c in chains[name])
    digest = hashlib.sha256(json.dumps([times, docs], sort_keys=True).encode("utf-8")).hexdigest()[:16]
    return ListSet(docs, times[0], digest, registered[ids.pop()])
