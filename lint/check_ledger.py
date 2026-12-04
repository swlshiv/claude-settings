#!/usr/bin/env python3
"""The checked ledger push: `problems(...)` judges the ledger folder that bin/push-ledger is about to commit.

    problems(folder, base_tree, repo, *, dropped=(), handoff=None, prune=False, transcript=None) -> [Problem]

folder is the working copy (README.md and ledger/). base_tree is the tree of the branch the push builds on. repo is a
checkout of this repo: the base tree is read there, and so is the merge tool (merge/merge.py). Each Problem names its
rule, its file and line, a message and a remedy that this same check accepts. An empty list means the push may go.

Rules:
  SHAPE    every non-blank, non-heading line of the open sheet is an item line (ITEM_FORM).
  L1       a file outside the allowed set (README.md, the three sheets, ledger/group-plans/**, HANDOFF_FILES).
  L2       a plan under ledger/group-plans/ that no line of the open sheet names. `prune` deletes it. restart/ is exempt.
  L3       an open item whose PR field names a PR of this repo that is not open (read from `merge --reviewed --json`).
  L4       byte ratchet: a line over 2,000 bytes or a file over 87,500 bytes may not grow against the base. Line 0 is
           the whole file. The done sheet and the owner-decisions sheet are exempt.
  L5       every item id open at the base is at the head in the open or done sheet, or named in `dropped` (id=reason).
  CITE     an id that moves to done, and each dropped reason, carries a cite (CITE_FORM).
  HANDOFF  with `handoff`, each plan under group-plans/ that the handoff names was read (Read tool call) by that session
           since its last compaction. The transcript is `transcript`, else the session's own (the handoff file's name).
  UNKNOWN  a read could not run (the merge tool, the base tree, the handoff or its transcript). It refuses: retry.

Cost of one call: one git process (the base files, by cat-file --batch), at most one merge-tool read, and, with
`handoff` naming a plan, one scan of the transcript. No other process, file write or timer.
"""
import collections
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
HOOKS = os.path.join(os.path.dirname(HERE), "hooks")
sys.path.insert(0, HOOKS)
import limits  # noqa: E402  hooks/limits.py: the one home of outsiders' numbers

OPEN = "ledger/claude-settings-open-work.md"
DONE = "ledger/claude-settings-done-work.md"
GRIPES = "ledger/claude-settings-gripes-owner-decisions.md"
PLANS = "ledger/group-plans/"
RESTART = PLANS + "restart/"
HANDOFF_DIR = "ledger/handoff/"
HANDOFF_FILES = ("mac-gripes-dec2-check.md", "mac-gripes-dec2.md", "mac-lane-brief.md",
                 "sim-manager-inbox-windows.md", "sim-manager-inbox.md", "to-mac.md")
L4_EXEMPT = (DONE, GRIPES)  # the owner's words live there
LINE_CAP = 2000  # time-pinned-ok: the ledger's own line limit (ruling 42a), not an outsider's number
FILE_CAP = int(limits.limit("read-tool-tokens") * 3.5)  # one Read of the file: the tool's token cap at 3.5 bytes a token
KEY_BYTES = 60  # time-pinned-ok: a matching width for a long line, not a limit
MERGE_TIMEOUT = 300  # time-pinned-ok: a hang guard on the one merge-tool read

ITEM_FORM = ("- <id> <body> | <lane> | <state> | PR <field>\n"
             "  id: a letter or digit, then letters, digits, . : _ or - (K27, B9.2, step:cull-x).\n"
             "  body: any text; | and backticks in it are fine, because the tail is read from the line end.\n"
             "  lane and state: text with no ' | '. field: none, or entries joined by ', ', each <n> (a PR of this repo)\n"
             "  or <repo>#<n> (another repo's PR, which is not judged).")
CITE_FORM = "PR <n> (of this repo, not open), decision <slug>, or owner <h:mm>"

ID = r"[A-Za-z0-9][A-Za-z0-9._:\-]*"
ENTRY = r"(?:[\w.\-]+(?:/[\w.\-]+)?#\d+|\d+)"
PR_FIELD = re.compile(r"PR (none|%s(?:, %s)*)" % (ENTRY, ENTRY))
ITEM_HEAD = re.compile(r"- (%s)[ \t]+\S" % ID)
BULLET_ID = re.compile(r"- (%s)(?=\s|$)" % ID)
CITE_PR = re.compile(r"\bPR\s+#?(\d+)\b")
CITE_DECISION = re.compile(r"\bdecision\s+`?[a-z0-9][a-z0-9-]*")
CITE_OWNER = re.compile(r"\bowner\s+\d{1,2}:\d{2}\b")

Problem = collections.namedtuple("Problem", "rule path line message remedy")
Item = collections.namedtuple("Item", "line id prs")


def head_bytes(path):
    """A file as it is pushed: CRLF folded to LF, because the copy carries this machine's line ends."""
    with open(path, "rb") as handle:
        return handle.read().replace(b"\r\n", b"\n")


def ledger_files(folder):
    """{path relative to folder, with /: absolute path} for README.md and every file under ledger/, the files a push commits."""
    found = {}
    readme = os.path.join(folder, "README.md")
    if os.path.isfile(readme):
        found["README.md"] = readme
    for dirpath, dirs, names in os.walk(os.path.join(folder, "ledger")):
        dirs.sort()
        for name in sorted(names):
            path = os.path.join(dirpath, name)
            found[os.path.relpath(path, folder).replace(os.sep, "/")] = path
    return found


def allowed(rel):
    return (rel == "README.md" or rel in (OPEN, DONE, GRIPES) or rel.startswith(PLANS)
            or (rel.startswith(HANDOFF_DIR) and rel[len(HANDOFF_DIR):] in HANDOFF_FILES))


def text_lines(data):
    return (data or b"").decode("utf-8", "replace").split("\n")


def line_id(line):
    """The id a bullet starts with, or None. A trailing . : , or ; is punctuation, not part of the id."""
    found = BULLET_ID.match(line)
    return found.group(1).rstrip(".:,;") if found else None


def parse_item(line):
    """-> Item fields (id, PR numbers of this repo) of an item line, or None when the line is not one (ITEM_FORM).
    The fixed tail is split from the right, so a body that holds ' | ' or a backticked fake tail is still body."""
    if not line.startswith("- "):
        return None
    parts = line.rstrip().rsplit(" | ", 3)
    if len(parts) != 4:
        return None
    head, lane, state, field = parts
    found, opened = PR_FIELD.fullmatch(field), ITEM_HEAD.match(head)
    if not (found and opened and lane.strip() and state.strip()):
        return None
    entries = [] if found.group(1) == "none" else found.group(1).split(", ")
    return opened.group(1).rstrip(".:,;"), tuple(int(e) for e in entries if e.isdigit())


def name_pattern(name):
    """A whole-name match of a file name: not inside a longer name (old-plan-b.md is not plan-b.md)."""
    return re.compile(r"(?<![\w.\-])%s(?![\w\-]|\.\w)" % re.escape(name))


def open_prs(repo):
    """-> (set of open PR numbers, "") from one `merge --reviewed --json`, or (None, why) when the read cannot run."""
    merge = os.path.join(repo, "merge", "merge.py")
    try:
        done = subprocess.run([sys.executable, merge, "--reviewed", "--json"], cwd=repo, capture_output=True, timeout=MERGE_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as err:
        return None, "the merge tool did not run (%s)" % type(err).__name__
    if done.returncode:
        return None, "the merge tool exited %d" % done.returncode
    try:
        return {int(row["number"]) for row in json.loads(done.stdout.decode("utf-8"))["rows"]}, ""
    except (ValueError, KeyError, TypeError):
        return None, "the merge tool printed no readable `--reviewed --json` object"


def base_files(repo, base_tree, paths):
    """-> {path: bytes or None} of each path in the base tree (None: absent there), by one `git cat-file --batch`; None when git fails."""
    spec = "".join("%s:%s\n" % (base_tree, path) for path in paths)
    done = subprocess.run(["git", "-C", repo, "cat-file", "--batch"], input=spec.encode("utf-8"), capture_output=True)
    if done.returncode:
        return None
    raw, at, found = done.stdout, 0, {}
    try:
        for path in paths:
            end = raw.index(b"\n", at)
            header = raw[at:end].split()
            if header[-1] == b"missing" or header[1] != b"blob":
                found[path], at = None, end + 1
                continue
            size = int(header[2])
            found[path], at = raw[end + 1:end + 1 + size], end + size + 2
    except (ValueError, IndexError):
        return None
    return found


def long_key(rel, line):
    """Matches a head line to its base line: an open item by its id, any other line by its first bytes."""
    if rel == OPEN:
        found = re.match(rb"- (%s)[ \t]" % ID.encode(), line)
        if found:
            return b"id:" + found.group(1)
    return b"head:" + line[:KEY_BYTES]


def ratchet(rel, new, old):
    """The L4 problems of one file against its base bytes (None: no base file, so growth from zero)."""
    out, old = [], old or b""
    if len(new) > FILE_CAP and len(new) > len(old):
        out.append(Problem("L4", rel, 0, "the file is %d bytes, over %d, and grew from %d" % (len(new), FILE_CAP, len(old)),
                           "shrink the file to at most %d bytes" % max(len(old), FILE_CAP)))
    was = {}
    for line in old.split(b"\n"):
        key = long_key(rel, line)
        was[key] = max(was.get(key, 0), len(line))
    for number, line in enumerate(new.split(b"\n"), 1):
        before = was.get(long_key(rel, line), 0)
        if len(line) > LINE_CAP and len(line) > before:
            out.append(Problem("L4", rel, number, "the line is %d bytes, over %d, and grew from %d" % (len(line), LINE_CAP, before),
                               "shorten the line to at most %d bytes" % max(before, LINE_CAP)))
    return out


def has_cite(text, read_open):
    """True when text holds a cite (CITE_FORM); False when it holds none; None when only a PR cite is there and the open set
    (read_open(), called only then) is unknown."""
    if CITE_DECISION.search(text) or CITE_OWNER.search(text):
        return True
    numbers = [int(n) for n in CITE_PR.findall(text)]
    if not numbers:
        return False
    live = read_open()
    return None if live is None else any(n not in live for n in numbers)


def transcript_reads(path):
    """The Read tool calls of the session's own transcript since its newest compaction boundary (none: since the start), as
    lower-case paths with /; None when the transcript cannot be read. The transcript lookup and the boundary lines are
    hooks/precompact_handoff.py's."""
    for folder in (HERE, HOOKS):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    import _transcript
    import precompact_handoff
    boundary = max(precompact_handoff._boundary_lines(path), default=0)
    records = []
    try:
        with open(path, "rb") as handle:
            for number, line in enumerate(handle, 1):
                if number > boundary and (b"Read" in line or b"is_error" in line or b"success" in line):
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(rec, dict):
                        records.append(rec)
    except OSError:
        return None
    failed = _transcript.failed_tool_use_ids(records)
    reads = set()
    for rec in records:
        if rec.get("isSidechain") or rec.get("agent_id"):
            continue
        for use in _transcript.tool_uses(rec):
            given = use.get("input")
            if use.get("name") == "Read" and use.get("id") not in failed and isinstance(given, dict) \
                    and isinstance(given.get("file_path"), str):
                reads.add(given["file_path"].replace("\\", "/").lower())
    return reads


def handoff_problems(folder, plans, handoff, transcript):
    """The HANDOFF problems: each plan (path under ledger/group-plans/) that the handoff names and the session has not read since its last compaction."""
    try:
        with open(handoff, encoding="utf-8") as handle:
            lines = handle.read().split("\n")
    except OSError as err:
        return [Problem("UNKNOWN", handoff, None, "the handoff could not be read (%s)" % type(err).__name__,
                        "retry, or pass the right --handoff path")]
    named = []
    for rel in plans:
        pattern = name_pattern(rel.rsplit("/", 1)[-1])
        at = next((n for n, line in enumerate(lines, 1) if pattern.search(line)), None)
        if at:
            named.append((rel, at))
    if not named:
        return []
    if not transcript:
        sys.path.insert(0, HOOKS)
        import precompact_handoff
        transcript = precompact_handoff.find_transcript(os.path.splitext(os.path.basename(handoff))[0])
    reads = transcript_reads(transcript) if transcript and os.path.isfile(transcript) else None
    if reads is None:
        return [Problem("UNKNOWN", handoff, None, "the session's transcript could not be read (%s)" % (transcript or "not found"),
                        "retry, or pass the transcript path (--transcript PATH)")]
    out = []
    for rel, at in named:
        whole = os.path.abspath(os.path.join(folder, rel)).replace("\\", "/").lower()
        if not any(read == whole or read.endswith("/" + rel.lower()) for read in reads):
            out.append(Problem("HANDOFF", handoff, at, "the handoff names %s, which this session has not read since its last compaction" % rel,
                               "read it, or drop the pointer from the handoff"))
    return out


def problems(folder, base_tree, repo, *, dropped=(), handoff=None, prune=False, transcript=None):
    out = []
    files = {}
    for rel, path in ledger_files(folder).items():
        if allowed(rel):
            files[rel] = head_bytes(path)
        else:
            out.append(Problem("L1", rel, None, "the file is outside the allowed set",
                               "delete it from the folder"))
    open_text = files.get(OPEN, b"").decode("utf-8", "replace")

    items = []
    for number, line in enumerate(open_text.split("\n"), 1):
        line = line.rstrip("\r")
        if not line.strip() or line.startswith("#"):
            continue
        parsed = parse_item(line)
        if parsed:
            items.append(Item(number, *parsed))
        else:
            out.append(Problem("SHAPE", OPEN, number, "the line is not an item line",
                               "write it as `%s`, or delete it (owner words go in the owner-decisions sheet)" % ITEM_FORM.split("\n")[0]))

    for rel in sorted(files):
        if rel.startswith(PLANS) and not rel.startswith(RESTART) and not name_pattern(rel.rsplit("/", 1)[-1]).search(open_text):
            if prune:
                os.remove(os.path.join(folder, *rel.split("/")))
                del files[rel]
            else:
                out.append(Problem("L2", rel, None, "no line of the open sheet names this plan",
                                   "name it in an open item, or delete it with --prune"))

    asked = [OPEN] + [rel for rel in files if rel not in L4_EXEMPT]
    base = base_files(repo, base_tree, asked)
    if base is None:
        out.append(Problem("UNKNOWN", None, None, "the base tree could not be read", "retry"))
    else:
        for rel in sorted(files):
            if rel not in L4_EXEMPT:
                out.extend(ratchet(rel, files[rel], base.get(rel)))

    state = {}

    def opened():
        """The open PR set, read at most once per call; None, and one UNKNOWN problem, when the read fails."""
        if "set" not in state:
            state["set"], why = open_prs(repo)
            if state["set"] is None:
                out.append(Problem("UNKNOWN", None, None, why, "retry"))
        return state["set"]

    for item in items:
        if item.prs:
            live = opened()
            gone = [n for n in item.prs if live is not None and n not in live]
            if gone:
                out.append(Problem("L3", OPEN, item.line, "item %s names PR %s, which is not open" % (item.id, ", ".join(map(str, gone))),
                                   "move the item to the done sheet with a cite, or fix its PR field"))

    if base is not None:
        kept = {item.id for item in items}
        gone = sorted({line_id(line) for line in text_lines(base[OPEN]) if line_id(line)} - kept)
        reasons = {}
        for entry in dropped:
            who, equals, why = entry.partition("=")
            if not equals or not who.strip():
                out.append(Problem("CITE", None, None, "the --dropped entry %r is not id=reason" % entry,
                                   "write it as id=<reason with a cite>"))
            reasons[who.strip()] = why
        done_bullets = collections.defaultdict(list)
        for number, line in enumerate(text_lines(files.get(DONE)), 1):
            if line_id(line):
                done_bullets[line_id(line)].append((number, line))
        for who in gone:
            if who in reasons:
                if has_cite(reasons[who], opened) is False:
                    out.append(Problem("CITE", None, None, "dropped item %s has no cite in its reason" % who,
                                       "give the reason a cite: %s" % CITE_FORM))
            elif who in done_bullets:
                cites = [has_cite(line, opened) for _, line in done_bullets[who]]
                if not any(cites) and None not in cites:
                    out.append(Problem("CITE", DONE, done_bullets[who][0][0], "item %s moved to done with no cite" % who,
                                       "add a cite to its done line: %s" % CITE_FORM))
            else:
                out.append(Problem("L5", OPEN, None, "item %s is in neither the open sheet nor the done sheet, and not dropped" % who,
                                   "put it back, move it to the done sheet with a cite, or pass --dropped %s=<reason with a cite>" % who))

    if handoff:
        plans = [rel for rel in sorted(files) if rel.startswith(PLANS)]
        out.extend(handoff_problems(folder, plans, handoff, transcript))
    return out
