#!/usr/bin/env python3
"""The waiting page's database as this session's own `db_list` results hold it: the one reader of those results, for
`export_page.py --from-session` (decision page-moves-off-claude-artifacts). The session picks and types no record.

`page_read` gives the sha256 of the page as the session last read it, which `--page` must match.

It reads this session's transcript from the end, until it holds a call with no `cursor` for each collection, and takes
for each the chain that call starts: each later call that passes the last nextCursor, to an empty one. That is the newest
list of each, so a relist of one collection gives a mixed set, which its first list dates. A chain that does not end, a
`count` that differs from the documents read, a document that came back `tooLarge`, a list run with `asLevel` or a
filter, and a list of a page that is not the registered one each raise NoSet, as does a list that only an agent's
transcript holds. So does a set whose first list is older than a write to an exported collection of that page, by the
session or an agent of it, or older than an agent's list of the page. A failed write does not count.

Only the results of `db_list` calls hold documents, and only the block after a result's summary, so a document whose text
looks like a result stays data.

Cost: two reads of the transcript from its end (the lists, then back to the newest read of the page), one read of each
saved list file, and two reads of each transcript of the session's agents. It starts no process; layout.py starts up to two `git show` for a checkout with no extras file. It
writes nothing.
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
from shared_names import PAGE_PUBLISH_VERBS  # noqa: E402  the one home of the publish verbs

LIST_VERB = "list"
FAILED = (b'"is_error":true', b'"is_error": true')  # a failed call's result line holds neither a tool name nor a cursor
# A list input key outside these may filter the page it returns, and `count` would not show it.
# `url` is the one _transcript.as_artifact_data adds from the slug.
LIST_KEYS = frozenset(("slug", "url", "collection", "limit", "cursor", "as_file", "asLevel"))
# The block that names a saved result's file. The real block closes a bracket after the address.
SAVED = re.compile(r"\[Resource from claude-artifacts at artifact-db://[^\s\]]+\]? Binary content \([^)\r\n]*\) "
                   r"saved to ([^\r\n]+?)\s*")
FENCE = "<untrusted-document-"
AGAIN = "list it again from its first page with db_list and as_file: true"
PAGE_FILE = "index.html"  # the published page's own file in its artifact
PUBLISH_VERBS = PAGE_PUBLISH_VERBS + ("edit_version",)  # each names the page by `slug`
READ_AGAIN = ('read the page with mcp__claude-artifacts__read_file, paths ["%s"], and pass the file that read saved as '
              "--page" % PAGE_FILE)


class NoSet(Exception):
    """The one-line verdict, `unknown - ...` or `refused - ...`, of a transcript that holds no usable set."""


class ListSet:
    """`docs` {collection: {doc id: data}}, `first` the epoch of the set's earliest list, `digest` of the lists' times and
    documents, `accounts` the labels of the listed page's links, `page` its artifact id."""

    def __init__(self, docs, first, digest, accounts, page):
        self.docs, self.first, self.digest, self.accounts, self.page = docs, first, digest, accounts, page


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


def _events(path, collections):
    """(verb, input, timestamp, sidechain, result texts or None) of each db_list call of `collections`, and, with verb
    None, of each write to one of them that did not fail. The last call of the transcript at `path` comes first, so a
    result is met before its call."""
    import _transcript
    # no other line is parsed: a list's result holds `nextCursor`, and a call the tool's name
    marks = (b"nextCursor", b"ArtifactData") + FAILED + tuple(
        ("__db_" + verb).encode() for verb in (LIST_VERB,) + _transcript.SHAPED_TOOL_VERBS)
    results = {}
    with open(path, "rb") as handle:
        for line in _transcript.lines_backwards_of(handle):
            if not any(mark in line for mark in marks):
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            for block in _transcript.tool_results(record):
                results.setdefault(block.get("tool_use_id"), block)
            for use in reversed(list(_transcript.tool_uses(record))):
                name, tool_input = str(use.get("name")), use.get("input")
                if not isinstance(tool_input, dict):
                    continue
                verb = _transcript.tool_verb(name)
                result = results.get(use.get("id"))
                failed = bool(result and result.get("is_error"))
                if verb == LIST_VERB and _transcript.is_page_call(name, tool_input):
                    if tool_input.get("collection") not in collections:
                        continue
                    texts = None if failed or result is None else _result_texts(result)
                elif (not failed and _transcript.is_page_call(name, tool_input)
                      and _transcript.exported_write(tool_input, collections, verb)):
                    verb, texts = None, None
                else:
                    continue
                yield verb, tool_input, record.get("timestamp"), bool(record.get("isSidechain")), texts


def _agent_transcripts(path):
    """Each agent transcript of the session at `path`, a workflow's agents among them, under each project folder the
    session ran in."""
    session = os.path.splitext(os.path.basename(path))[0]
    pattern = os.path.join(glob.escape(os.path.dirname(os.path.dirname(path))), "*", glob.escape(session), "subagents",
                           "**", "*.jsonl")
    return glob.glob(pattern, recursive=True)


def _agent_events(path, collections):
    """The _events of each agent transcript. A transcript that cannot be read gives none."""
    for name in _agent_transcripts(path):
        try:
            yield from list(_events(name, collections))
        except OSError:
            continue


def _own_events(path, collections):
    """(the session's own list calls in file order, the sidechain lists, the writes) of the transcript at `path`, read
    back to the newest first page of each collection. A list call is (collection, input, timestamp, texts); the other two
    hold _events."""
    calls, aside, writes, started = [], [], [], set()
    for event in _events(path, collections):
        verb, tool_input, when, sidechain, texts = event
        if verb is None:
            writes.append(event)
        elif sidechain:
            aside.append(event)
        else:
            calls.append((tool_input["collection"], tool_input, when, texts))
            if not tool_input.get("cursor"):
                started.add(tool_input["collection"])
                if len(started) == len(collections):
                    break
    return calls[::-1], aside, writes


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


def _page_calls(path, page):
    """(timestamp, sidechain, sha256) of each call of the transcript at `path` on the artifact `page`, the last first: a
    publish that did not fail, with sha256 None, or a successful read_file that gave PAGE_FILE with its sha256."""
    import _transcript
    import layout
    from guard_pages import PAGE_TOOL  # the desktop tool, whose publish names the page by `url`
    tools = _transcript.CLAUDE_ARTIFACTS_DB.removesuffix("db_")
    reader, publishers = tools + "read_file", tuple(tools + verb for verb in PUBLISH_VERBS)
    # a read's result holds `sha256`, and a call the tool's name
    marks = (b"sha256", b'"%s"' % PAGE_TOOL.encode()) + FAILED + tuple(n.encode() for n in (reader,) + publishers)
    results = {}
    with open(path, "rb") as handle:
        for line in _transcript.lines_backwards_of(handle):
            if not any(mark in line for mark in marks):
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            for block in _transcript.tool_results(record):
                results.setdefault(block.get("tool_use_id"), block)
            for use in reversed(list(_transcript.tool_uses(record))):
                name, tool_input = use.get("name"), use.get("input")
                if not isinstance(tool_input, dict):
                    continue
                result = results.get(use.get("id"))
                if result and result.get("is_error"):
                    continue
                if name == PAGE_TOOL:  # the same calls hooks/guard_pages.py `page_stale_hit` reads as a publish
                    if tool_input.get("action") not in (None, "", "publish") or tool_input.get("asset") is True:
                        continue
                    link, sha = tool_input.get("url"), None
                elif name in publishers:
                    link, sha = tool_input.get("slug"), None
                elif name == reader and result:
                    link, sha = tool_input.get("slug"), _read_sha(_result_texts(result))
                    if sha is None:
                        continue
                else:
                    continue
                if layout.artifact_id(link) == page:
                    yield record.get("timestamp"), bool(record.get("isSidechain")), sha


def _read_sha(texts):
    """The sha256 of PAGE_FILE in a read_file result, from its summary block; None when it gives none."""
    for text in texts:
        summary = _object(text)
        if summary is not None and isinstance(summary.get("files"), list):
            for entry in summary["files"]:
                if isinstance(entry, dict) and entry.get("path") == PAGE_FILE and isinstance(entry.get("sha256"), str):
                    return entry["sha256"]
            return None
    return None


def page_read(page):
    """The sha256 of PAGE_FILE of the artifact `page` as the newest successful read_file of this session's own transcript
    gave it. NoSet when there is none, or when the session or an agent of it published the page after that read: an
    agent's read saves a file the session did not see, so it does not count."""
    import _transcript
    path = transcript_path()
    published = NoSet("refused - the page was published after this session's newest read of its %s: %s"
                      % (PAGE_FILE, READ_AGAIN))
    for when, sidechain, sha in _page_calls(path, page):
        if sha is None:
            raise published
        if not sidechain:
            break
    else:
        raise NoSet("refused - this session's transcript holds no read of the page's %s: %s" % (PAGE_FILE, READ_AGAIN))
    since = _transcript.parse_utc_timestamp(when) or 0
    for name in _agent_transcripts(path):
        try:
            calls = list(_page_calls(name, page))
        except OSError:
            continue
        if any(other is None and (_transcript.parse_utc_timestamp(at) or 0) >= since for at, _side, other in calls):
            raise published
    return sha


def read_set(top, collections):
    """The ListSet of the newest chains in this session's transcript, for the checkout `top`. NoSet when there is none."""
    import _transcript
    import layout
    path = transcript_path()
    if not path:
        raise NoSet("unknown - no transcript of this session can be read, so it holds no db_list results")
    calls, aside, writes = _own_events(path, collections)
    for event in _agent_events(path, collections):
        (writes if event[0] is None else aside).append(event)
    mine = {name: [call for call in calls if call[0] == name] for name in collections}
    missing = [name for name in collections if not any(not call[1].get("cursor") for call in mine[name])]
    if missing:
        names = ", ".join(missing)
        if aside:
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
    page = ids.pop()

    def since_first(event):
        """True for a call on the listed page made at or after the set's first list."""
        link = event[1].get("url" if event[0] is None else "slug")
        return (_transcript.parse_utc_timestamp(event[2]) or 0) >= times[0] and layout.artifact_id(link) == page

    if any(since_first(event) for event in writes):
        raise NoSet("refused - this set of lists is older than this session's newest write to the page: list all six "
                    "collections again, then run again")
    if any(event[4] is not None and since_first(event) for event in aside):
        raise NoSet("refused - an agent listed this page after this session's own set began, and its results sit in the "
                    "agent's transcript: list all six collections again yourself, then run again")
    digest = hashlib.sha256(json.dumps([times, docs], sort_keys=True).encode("utf-8")).hexdigest()[:16]
    return ListSet(docs, times[0], digest, registered[page], page)
