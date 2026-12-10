#!/usr/bin/env python3
"""The checked ledger push: `problems(...)` judges the ledger folder that bin/push-ledger is about to commit.

    problems(folder, base_tree, repo, *, dropped=(), handoff=None, prune=False, transcript=None, rev="HEAD", name=THIS_REPO)
        -> [Problem]

folder is the working copy (README.md and ledger/). base_tree is the tree of the branch the push builds on. repo is a
checkout of this repo: the base tree is read there, and so is the merge tool (merge/merge.py). rev is the revision of repo
whose docs/decisions a decision cite is checked against (the ledger branch holds no docs, so bin/push-ledger passes
origin/main). name is this repo's name, which a PR entry `<repo>#<n>` or `<owner>/<repo>#<n>` must carry to be judged.
Each Problem names its rule, its file and line, a message and a remedy that this same check accepts. An empty list means
the push may go.

Rules:
  SHAPE    every non-blank, non-heading line of the open sheet is an item line (ITEM_FORM). A heading is 1 to 6 # and a space.
  L1       the file set: a file outside the allowed set (README.md, the three sheets, ledger/group-plans/**, HANDOFF_FILES),
           a symlink, or no README.md.
  L2       a plan under ledger/group-plans/ that no line of the open sheet names. `prune` judges it as absent from the folder;
           the check deletes nothing (`prunable` lists the plans, and bin/push-ledger deletes them after a push). restart/ is exempt.
  L3       an open item whose PR field names a PR of this repo that is not open (read from `merge --reviewed --json`), or
           whose base field named such a PR and whose head field names no PR of this repo at all. A not-open PR may be
           replaced only by an open PR of this repo, and the item stays open.
  L4       byte ratchet. The open sheet: a line over 2,000 bytes may not grow, matched by item id. Any other file: the sum of
           its bytes over 2,000 a line may not grow. A file over FILE_CAP bytes may not grow (line 0 is the whole file).
           The done sheet and the owner-decisions sheet are exempt.
  L5       every item id open at the base is at the head in the open sheet, or in a new done entry that has the proof of
           CITE, or named in `dropped` (id=reason). An old base done line frees no id. A `dropped` entry for an id that is
           not gone is refused. An id still on the open sheet in a line SHAPE refuses is told to fix the line's form.
  L6       append-only. The done sheet and the owner-decisions sheet keep every base line: a line may grow in place (a head
           line starts with the whole base line), never shrink, change or vanish. A heading line (HEADING) is exempt:
           a title may be reworded. A base file absent from the folder refuses
           unless `dropped` names its path (path=cite).
  CITE     each new done entry (a new bullet and the new lines under it; text grown onto an old line is not new), and each
           dropped reason of an id, carries a proof (CITE_FORM): `PR <n>` of this repo whose REST state is MERGED or
           CLOSED (a number that names no PR, or an open one, refuses), or `owner <h:mm> <zone> <Mon d>` whose time and
           date stand on one line of the owner-decisions sheet at the head. A decision cite proves neither. A dropped plan
           path keeps its older cites (PATH_CITE_FORM): a PR cite is checked for not open only, a decision cite names a file
           in docs/decisions at `rev`, and the time of an `owner <h:mm>` cite must appear in the owner-decisions sheet.
  HANDOFF  with `handoff`, each plan under group-plans/ that the handoff names was read (Read tool call) by that session
           since its last compaction. The transcript is `transcript`, which must be named for the session, else the
           session's own (the handoff file's name).
  UNKNOWN  a read could not run (the merge tool, a PR's REST state, the base tree, the decisions folder at `rev`, the handoff
           or its transcript). It refuses: retry.

Cost of one call: one git process (git cat-file --batch, kept open for the base tree, the base files and each decision
cite), at most one merge-tool read, at most one REST read (gh) per distinct PR that a new done entry or a dropped id's reason
cites, up to PR_READ_MAX in PR_READ_BUDGET seconds (hooks/reread_check.py read_pr_states), and, with `handoff` naming a plan,
one scan of the transcript. No other process, file write or timer. The check deletes nothing.
"""
import bisect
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
import _nowindow  # noqa: E402  hooks/_nowindow.py: the one home of a no-window child start
import layout  # noqa: E402  lint/layout.py: the one home of where records live
import shared_names  # noqa: E402  hooks/shared_names.py: the one home of the GitHub org that owns this repo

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
PR_READ_MAX = 200  # time-pinned-ok: our own cap on the REST reads of one push; a PR past it reads as unknown, never as a pass
PR_READ_BUDGET = 120  # time-pinned-ok: seconds for all the REST reads of one push, a hang guard

# The repo this check lives in: a PR entry that names it is judged like a bare number. Not swlshiv_precompaction.own_repo(cwd):
# it reads GH_REPO first, so an environment variable could make a PR of this repo count as another repo's and go unjudged.
THIS_REPO = "claude-settings"
DECISIONS = layout.kinds()["decisions"]["path"].strip("/") + "/"  # the layout's own folder: this check reads claude-settings only
ITEM_FORM = ("- <id> <body> | <lane> | <state> | PR <field>\n"
             "  id: a letter or digit, then letters, digits, . : _ or - (K27, B9.2, step:cull-x).\n"
             "  body: any text; | and backticks in it are fine, because the tail is read from the line end.\n"
             "  lane and state: text with no ' | '. field: none, or entries joined by ', ', each <n> or <repo>#<n> (a PR of\n"
             "  this repo, judged) or <other repo>#<n> (another repo's PR, which is not judged).")
CITE_FORM = ("PR <n> (a PR of this repo, merged or closed), or owner <h:mm> <zone> <Mon d> (that time and its date on one line of "
             "the owner-decisions sheet)")
PATH_CITE_FORM = "PR <n> (of this repo, not open), decision <slug> (a file in docs/decisions), or owner <h:mm>"

ID = r"[A-Za-z0-9][A-Za-z0-9._:\-]*"
ENTRY = r"(?:[\w.\-]+(?:/[\w.\-]+)?#\d+|\d+)"
PR_FIELD = re.compile(r"PR (none|%s(?:, %s)*)" % (ENTRY, ENTRY))
ITEM_HEAD = re.compile(r"- (%s)[ \t]+\S" % ID)
BULLET_ID = re.compile(r"- (%s)(?=\s|$)" % ID)
HEADING = re.compile(r"#{1,6}(?:[ \t]|$)")
HEADING_BYTES = re.compile(HEADING.pattern.encode())
CITE_PR = re.compile(r"\bPR\s+#?(\d+)\b")
CITE_DECISION = re.compile(r"\bdecision\s+`?([a-z0-9][a-z0-9-]*)")
CITE_OWNER = re.compile(r"\bowner\s+(\d{1,2}:\d{2})\b")
MONTH = (r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?"
         r"|Nov(?:ember)?|Dec(?:ember)?)\b\.?")
DATE = r"(?:%s\s+(\d{1,2})\b|(\d{4})-(\d{2})-(\d{2}))" % MONTH
DATE_FOUND = re.compile(DATE)
# `owner <h:mm>`, then an optional zone, then its date: a month name and a day, or a year-month-day with dashes.
CITE_OWNER_DATED = re.compile(r"\bowner\s+(\d{1,2}:\d{2})\b(?:\s+[A-Za-z]{2,5})?[ ,]+" + DATE)
MONTH_NUMBER = {name: number for number, name in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
BOM = b"\xef\xbb\xbf"
L3_REMEDY = "move the item to the done sheet with a cite, or name the open PR that replaced it"
L5_FORM_REMEDY = "fix the line's form: write it as `%s`" % ITEM_FORM.split("\n")[0]

Problem = collections.namedtuple("Problem", "rule path line message remedy")
Item = collections.namedtuple("Item", "line id prs")

def clean_bytes(data):
    """A file as it is judged and pushed: a leading BOM dropped, CRLF folded to LF (the copy carries this machine's line ends)."""
    return (data[len(BOM):] if data.startswith(BOM) else data).replace(b"\r\n", b"\n")


def head_bytes(path):
    with open(path, "rb") as handle:
        return clean_bytes(handle.read())


def is_link(path):
    """True for a symlink or a junction: os.walk skips one and a tree build would follow it, so the check refuses it."""
    return os.path.islink(path) or getattr(os.path, "isjunction", lambda _: False)(path)


def ledger_files(folder):
    """-> ({path relative to folder, with /: absolute path} of README.md and each file under ledger/, [each symlink, same form]).
    A symlink is listed apart and never followed: the push commits what the check read."""
    found, links = {}, []
    readme = os.path.join(folder, "README.md")
    if is_link(readme):
        links.append("README.md")
    elif os.path.isfile(readme):
        found["README.md"] = readme
    top = os.path.join(folder, "ledger")
    if is_link(top):
        links.append("ledger")
        return found, links
    for dirpath, dirs, names in os.walk(top):
        dirs.sort()
        for name in list(dirs):
            path = os.path.join(dirpath, name)
            if is_link(path):
                links.append(os.path.relpath(path, folder).replace(os.sep, "/"))
                dirs.remove(name)
        for name in sorted(names):
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, folder).replace(os.sep, "/")
            if is_link(path):
                links.append(rel)
            else:
                found[rel] = path
    return found, links


def allowed(rel):
    return (rel == "README.md" or rel in (OPEN, DONE, GRIPES) or rel.startswith(PLANS)
            or (rel.startswith(HANDOFF_DIR) and rel[len(HANDOFF_DIR):] in HANDOFF_FILES))


def text_lines(data):
    return (data or b"").decode("utf-8", "replace").split("\n")


def line_id(line):
    """The id a bullet starts with, or None. A trailing . : , or ; is punctuation, not part of the id."""
    found = BULLET_ID.match(line)
    return found.group(1).rstrip(".:,;") if found else None


def parse_item(line, name=THIS_REPO):
    """-> Item fields (id, PR numbers of this repo) of an item line, or None when the line is not one (ITEM_FORM). An entry
    `<repo>#<n>` counts when its repo part, less any owner, is `name`.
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
    numbers = []
    for entry in ([] if found.group(1) == "none" else found.group(1).split(", ")):
        repo_part, hash_, number = entry.rpartition("#")
        if not hash_ or repo_part.rsplit("/", 1)[-1] == name:
            numbers.append(int(number))
    return opened.group(1).rstrip(".:,;"), tuple(numbers)


def name_pattern(name):
    """A whole-name match of a file name: not inside a longer name (old-plan-b.md is not plan-b.md)."""
    return re.compile(r"(?<![\w.\-])%s(?![\w\-]|\.\w)" % re.escape(name))


def open_prs(repo):
    """-> (set of open PR numbers, "") from one `merge --reviewed --json`, or (None, why) when the read cannot run."""
    merge = os.path.join(repo, "merge", "merge.py")
    try:
        done = _nowindow.run([sys.executable, merge, "--reviewed", "--json"], cwd=repo, capture_output=True, timeout=MERGE_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as err:
        return None, "the merge tool did not run (%s)" % type(err).__name__
    if done.returncode:
        return None, "the merge tool exited %d" % done.returncode
    try:
        return {int(row["number"]) for row in json.loads(done.stdout.decode("utf-8"))["rows"]}, ""
    except (ValueError, KeyError, TypeError):
        return None, "the merge tool printed no readable `--reviewed --json` object"


class GitRead(Exception):
    """A read of git objects that could not run or came back unreadable."""


class Batch:
    """One `git cat-file --batch` process, asked for one object at a time and kept open until close(): the base tree, the base
    files and the decision list all go through it, so the whole check starts one git process."""

    def __init__(self, repo):
        self.width = 0  # bytes in one object id, learned from the first object read
        try:
            self.proc = _nowindow.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError as err:
            raise GitRead("git did not start (%s)" % type(err).__name__)

    def get(self, spec):
        """-> (kind, bytes) of the object `spec` names, or None when it is missing; raises GitRead when the read breaks."""
        try:
            self.proc.stdin.write(spec.encode("utf-8") + b"\n")
            self.proc.stdin.flush()
            header = self.proc.stdout.readline().split()
            if not header:
                raise GitRead("git cat-file ended early")
            if header[-1] == b"missing":
                return None
            size = int(header[2])
            data = self.proc.stdout.read(size)
            self.proc.stdout.read(1)  # the line end after the object
            if len(data) != size:
                raise GitRead("git cat-file ended early")
            self.width = len(header[0]) // 2
            return header[1], data
        except (OSError, ValueError, IndexError) as err:
            raise GitRead("git cat-file failed (%s)" % type(err).__name__)

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.proc.wait()
        except OSError:
            pass


def tree_entries(batch, data):
    """-> (mode, name, object id) of each entry of a tree object's bytes."""
    at, out = 0, []
    try:
        while at < len(data):
            end = data.index(b"\0", at)
            mode, _, name = data[at:end].partition(b" ")
            out.append((mode, name.decode("utf-8", "replace"), data[end + 1:end + 1 + batch.width].hex()))
            at = end + 1 + batch.width
    except ValueError:
        raise GitRead("a tree object was unreadable")
    return out


def tree_files(batch, tree):
    """-> {path: object id} of every file in a tree, read tree by tree."""
    found, todo = {}, [("", tree)]
    while todo:
        prefix, spec = todo.pop()
        got = batch.get(spec)
        if got is None or got[0] != b"tree":
            if prefix:
                continue
            raise GitRead("the base tree is missing")
        for mode, name, sha in tree_entries(batch, got[1]):
            if mode == b"40000":
                todo.append((prefix + name + "/", sha))
            elif mode != b"160000":  # a submodule holds no file
                found[prefix + name] = sha
    return found


def excess(data):
    """The bytes over LINE_CAP, summed over the lines of a file."""
    return sum(max(0, len(line) - LINE_CAP) for line in data.split(b"\n"))


def long_key(line):
    """Matches an open-sheet line to its base line: an item by its id, any other line by its first bytes."""
    found = re.match(rb"- (%s)[ \t]" % ID.encode(), line)
    return b"id:" + found.group(1) if found else b"head:" + line[:KEY_BYTES]


def ratchet(rel, new, old):
    """The L4 problems of one file against its base bytes (None: no base file, so growth from zero)."""
    out, old = [], old or b""
    if len(new) > FILE_CAP and len(new) > len(old):
        out.append(Problem("L4", rel, 0, "the file is %d bytes, over %d, and grew from %d" % (len(new), FILE_CAP, len(old)),
                           "shrink the file to at most %d bytes" % max(len(old), FILE_CAP)))
    if rel != OPEN:
        if excess(new) > excess(old):
            out.append(Problem("L4", rel, None, "its lines hold %d bytes over %d a line, up from %d" % (excess(new), LINE_CAP, excess(old)),
                               "shorten long lines until the excess is at most %d bytes in all" % excess(old)))
        return out
    was = {}
    for line in old.split(b"\n"):
        key = long_key(line)
        was[key] = max(was.get(key, 0), len(line))
    for number, line in enumerate(new.split(b"\n"), 1):
        before = was.get(long_key(line), 0)
        if len(line) > LINE_CAP and len(line) > before:
            out.append(Problem("L4", rel, number, "the line is %d bytes, over %d, and grew from %d" % (len(line), LINE_CAP, before),
                               "shorten the line to at most %d bytes" % max(before, LINE_CAP)))
    return out


def lost_lines(old, new):
    """-> [(line number in old, line)] of each line of old that no line of new starts with. A line grown in place keeps its
    start, so it is kept. Blank lines and heading lines (HEADING) are not judged."""
    heads = sorted(new.split(b"\n"))
    out = []
    for number, line in enumerate(old.split(b"\n"), 1):
        line = line.rstrip()
        if line and not HEADING_BYTES.match(line):
            at = bisect.bisect_left(heads, line)
            if at == len(heads) or not heads[at].startswith(line):
                out.append((number, line))
    return out


def head_line_of(who, new):
    """The number of the first line of new that is a bullet with id `who`, or None: where a changed line now stands."""
    for number, line in enumerate(text_lines(new), 1):
        if who and line_id(line) == who:
            return number
    return None


def has_cite(text, read_open, decision_file, owner_sheet=None):
    """True when text holds a cite (CITE_FORM); False when it holds none; None when a cite is there but a read it needs failed.
    read_open() is the open PR set and decision_file(slug) says whether docs/decisions holds the slug; each gives None when its
    read failed, and is called only when text holds that kind of cite. With owner_sheet (the owner-decisions sheet's text), an
    `owner <h:mm>` cite counts only when that time appears there."""
    for when in CITE_OWNER.findall(text):
        if owner_sheet is None or re.search(r"(?<![\d:])%s(?![\d:])" % re.escape(when), owner_sheet):
            return True
    unknown = False
    for slug in CITE_DECISION.findall(text):
        found = decision_file(slug)
        if found:
            return True
        unknown = unknown or found is None
    numbers = [int(n) for n in CITE_PR.findall(text)]
    if numbers:
        live = read_open()
        if live is None:
            unknown = True
        elif any(n not in live for n in numbers):
            return True
    return None if unknown else False


YEAR_AFTER = re.compile(r",?\s+(\d{4})\b")


def date_when(found, text, first):
    """(month number, day, year or None) of one DATE match, whose groups start at group `first` of its pattern: a month name and
    day, with a year only when `text` writes one right after it (`Dec 3, 2026`), or an ISO date."""
    month, day, iso_year, iso_month, iso_day = found.group(*range(first, first + 5))
    if month:
        tail = YEAR_AFTER.match(text, found.end())
        return MONTH_NUMBER[month[:3].lower()], int(day), int(tail.group(1)) if tail else None
    return int(iso_month), int(iso_day), int(iso_year)


def same_day(cite, sheet):
    """True when two date_when results are one day: month and day equal, and the years equal when both give one."""
    return cite[:2] == sheet[:2] and (cite[2] is None or sheet[2] is None or cite[2] == sheet[2])


def owner_proof(text, owner_sheet):
    """True when text holds an `owner <h:mm> <date>` cite whose time and date stand together on one line of owner_sheet (the
    owner-decisions sheet's text). A time alone, or a date that is not on the time's line, proves nothing: 356 of the 1,440
    clock times are on that sheet, so a guessed time alone would pass about 1 time in 4. A leading zero on the hour is the
    same time. A cite's year must equal the line's year when both give one; a cite with no year matches by month and day."""
    for cite in CITE_OWNER_DATED.finditer(text):
        hour, minute = cite.group(1).split(":")
        want = date_when(cite, text, 2)
        pattern = re.compile(r"(?<![\d:])0?%d:%s(?![\d:])" % (int(hour), minute))
        for line in owner_sheet.split("\n"):
            if pattern.search(line) and any(same_day(want, date_when(found, line, 1)) for found in DATE_FOUND.finditer(line)):
                return True
    return False


def new_entries(old, new):
    """-> [(line number of its bullet, the entry's text)] for each new entry of a done sheet. An entry is a new bullet (a line
    that starts `- `) together with the new lines under it that are not bullets. A line is new when no line of old is its start:
    a line grown in place is old text, and a line cut short from an old line is new text (L6 judges the old line). A heading
    ends an entry.
    Blank lines and old lines are not judged."""
    kept = [line.rstrip() for line in text_lines(old) if line.strip() and not HEADING.match(line)]

    def fresh(line):
        return not any(line.startswith(base) for base in kept)

    out, current = [], None
    for number, line in enumerate(text_lines(new), 1):
        line = line.rstrip()
        if not line:
            continue
        if HEADING.match(line):
            current = None
        elif line.startswith("- "):
            current = [number, line] if fresh(line) else None
            if current:
                out.append(current)
        elif current and fresh(line):
            current[1] += "\n" + line
    return [tuple(entry) for entry in out]


def pr_states(numbers, cwd, name):
    """{number: OPEN, CLOSED, MERGED, NOTPR or None} of each PR number of this repo, one REST read each, by
    hooks/reread_check.py read_pr_states (the one home of that read). The repo is passed by name so GH_REPO cannot redirect it.
    A number the read did not reach, or could not read, is None. Never raises."""
    if not numbers:
        return {}
    try:
        import reread_check
        return reread_check.read_pr_states(sorted(set(numbers)), cwd, max_ids=PR_READ_MAX, budget=PR_READ_BUDGET,
                                           repo="%s/%s" % (shared_names.SETTINGS_ORG, name))
    except Exception:
        return {n: None for n in numbers}


def pr_proof(text, states):
    """True when a PR cite in text names a PR whose state is MERGED or CLOSED; None when none does and a cited PR is unread;
    else False (no PR cite, a number that names no pull request, an open PR)."""
    numbers = [int(n) for n in CITE_PR.findall(text)]
    if any(states.get(n) in ("MERGED", "CLOSED") for n in numbers):
        return True
    return None if any(states.get(n) is None for n in numbers) else False


def transcript_reads(path):
    """The Read tool calls of the session's own transcript since its newest compaction boundary (none: since the start), as
    lower-case paths with /; None when the transcript cannot be read. The transcript lookup and the boundary lines are
    hooks/swlshiv_precompaction.py's."""
    for folder in (HERE, HOOKS):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    import _transcript
    import swlshiv_precompaction
    boundary = max(swlshiv_precompaction._boundary_lines(path), default=0)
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


def session_id(path):
    return os.path.splitext(os.path.basename(path))[0]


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
    if transcript and session_id(transcript) != session_id(handoff):
        return [Problem("HANDOFF", handoff, None, "the transcript %s is not named for this session (%s)" % (transcript, session_id(handoff)),
                        "pass the transcript named <session id>.jsonl, or leave out --transcript")]
    if not transcript:
        sys.path.insert(0, HOOKS)
        import swlshiv_precompaction
        transcript = swlshiv_precompaction.find_transcript(session_id(handoff))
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


def unnamed_plans(rels, open_text):
    """-> the plans (paths under ledger/group-plans/, not restart/) among rels that no line of open_text names."""
    return [rel for rel in sorted(rels) if rel.startswith(PLANS) and not rel.startswith(RESTART)
            and not name_pattern(rel.rsplit("/", 1)[-1]).search(open_text)]


def prunable(folder):
    """-> the plans `prune` would delete from the folder (paths with /), for bin/push-ledger to delete after a push."""
    found, _ = ledger_files(folder)
    rels = [rel for rel in found if allowed(rel)]
    return unnamed_plans(rels, head_bytes(found[OPEN]).decode("utf-8", "replace") if OPEN in found else "")


def shape_remedy(line):
    """The SHAPE remedy for a line: the item form, or the way out that L5 accepts for a bullet that holds an id."""
    who = line_id(line)
    move = "move its words to the owner-decisions sheet"
    if who:
        return ("write it as `%s`, or %s and pass --dropped %s=owner <h:mm> <zone> <Mon d>, with that time and its date on one "
                "line of the owner-decisions sheet" % (ITEM_FORM.split("\n")[0], move, who))
    return "write it as `%s`, or %s" % (ITEM_FORM.split("\n")[0], move)


def problems(folder, base_tree, repo, *, dropped=(), handoff=None, prune=False, transcript=None, rev="HEAD", name=THIS_REPO):
    out = []
    found, links = ledger_files(folder)
    files = {}
    for rel, path in found.items():
        if allowed(rel):
            files[rel] = head_bytes(path)
        else:
            out.append(Problem("L1", rel, None, "the file is outside the allowed set", "move it out of the ledger folder"))
    for rel in links:
        out.append(Problem("L1", rel, None, "the path is a symlink, which the push does not follow",
                           "replace it with a real file or folder"))
    if "README.md" not in files and "README.md" not in links:
        out.append(Problem("L1", "README.md", None, "the folder has no README.md, which the push commits", "add README.md to the folder"))
    open_text = files.get(OPEN, b"").decode("utf-8", "replace")

    items = []
    for number, line in enumerate(open_text.split("\n"), 1):
        line = line.rstrip("\r")
        if not line.strip() or HEADING.match(line):
            continue
        parsed = parse_item(line, name)
        if parsed:
            items.append(Item(number, *parsed))
        else:
            out.append(Problem("SHAPE", OPEN, number, "the line is not an item line", shape_remedy(line)))

    for rel in unnamed_plans(files, open_text):
        if prune:
            del files[rel]  # judged as absent from the folder; bin/push-ledger deletes the file after a push
        else:
            out.append(Problem("L2", rel, None, "no line of the open sheet names this plan",
                               "name it in an open item, or pass --prune (a plan not in the base tree), or --prune with "
                               "--dropped %s=<reason with a cite> (a plan in the base tree)" % rel))

    state = {}

    def opened():
        """The open PR set, read at most once per call; None, and one UNKNOWN problem, when the read fails."""
        if "set" not in state:
            state["set"], why = open_prs(repo)
            if state["set"] is None:
                out.append(Problem("UNKNOWN", None, None, why, "retry"))
        return state["set"]

    batch, listing, unread, names = None, None, [], {}

    def unreadable(err, what="the base tree could not be read (%s)"):
        """One UNKNOWN problem for the first git read that fails; every later read gives None."""
        if not unread:
            out.append(Problem("UNKNOWN", None, None, what % err, "retry"))
        unread.append(err)

    def decision_file(slug):
        """True when docs/decisions at rev holds slug.md, False when not, None when the read failed."""
        if batch is None or unread:
            return None
        try:
            if "set" not in names:
                got = batch.get("%s:%s" % (rev, DECISIONS.rstrip("/")))
                if got is None or got[0] != b"tree":
                    raise GitRead("no tree at %s:%s" % (rev, DECISIONS.rstrip("/")))
                names["set"] = {n for _, n, _ in tree_entries(batch, got[1])}
            return slug + ".md" in names["set"]
        except GitRead as err:
            unreadable(err, "the decision list could not be read (%s)")
            return None

    try:
        try:
            batch = Batch(repo)
            listing = tree_files(batch, base_tree)
        except GitRead as err:
            unreadable(err)

        def base_bytes(rel):
            sha = listing.get(rel)
            got = batch.get(sha) if sha else None
            return None if got is None else clean_bytes(got[1])

        base_open, sheets = None, {}
        if listing is not None:
            try:
                for rel in sorted(files):
                    if rel not in L4_EXEMPT:
                        out.extend(ratchet(rel, files[rel], base_bytes(rel)))
                base_open = base_bytes(OPEN) or b""
                for rel in (DONE, GRIPES):
                    sheets[rel] = base_bytes(rel)
            except GitRead as err:
                unreadable(err)
                base_open = None
        base_items = {}
        for line in text_lines(base_open):
            parsed = parse_item(line.rstrip("\r"), name)
            if parsed:
                base_items.setdefault(parsed[0], set()).update(parsed[1])

        for item in items:
            before = base_items.get(item.id, ())
            if not (item.prs or before):
                continue
            live = opened()
            if live is None:
                continue
            gone = [n for n in item.prs if n not in live]
            if gone:
                out.append(Problem("L3", OPEN, item.line, "item %s names PR %s, which is not open" % (item.id, ", ".join(map(str, gone))),
                                   L3_REMEDY))
            lost = sorted(n for n in before if n not in live)
            if lost and not item.prs:
                out.append(Problem("L3", OPEN, item.line, "item %s drops PR %s, which is not open, from its PR field and names no open PR"
                                   " in its place" % (item.id, ", ".join(map(str, lost))), L3_REMEDY))

        if base_open is not None:
            kept = {item.id for item in items}
            gone = sorted({line_id(line) for line in text_lines(base_open) if line_id(line)} - kept)
            absent = sorted(rel for rel in listing if allowed(rel) and rel != "README.md" and rel not in files and rel not in links)
            reasons = {}
            for entry in dropped:
                who, equals, why = entry.partition("=")
                if not equals or not who.strip():
                    out.append(Problem("CITE", None, None, "the --dropped entry %r is not id=reason" % entry,
                                       "write it as id=<reason with a cite>"))
                else:
                    reasons[who.strip()] = why
            for who in sorted(reasons):
                if who not in gone and who not in absent:
                    out.append(Problem("L5", None, None, "the --dropped entry %s names nothing that is gone" % who,
                                       "remove the entry"))
            owner_sheet = files.get(GRIPES, b"").decode("utf-8", "replace")
            entries = new_entries(sheets.get(DONE), files[DONE]) if DONE in files else []
            new_ids = {line_id(text) for _, text in entries if line_id(text)}
            on_open_sheet = {line_id(line) for line in open_text.split("\n") if line_id(line)}
            # Each new done entry and each --dropped reason of a gone id is judged by one proof (owner_proof, pr_proof); the
            # PR states of every cite that needs a read come from one batch of REST reads.
            judged = [("entry", number, text, owner_proof(text, owner_sheet)) for number, text in entries]
            judged += [("drop", who, reasons[who], owner_proof(reasons[who], owner_sheet)) for who in gone if who in reasons]
            states = pr_states([int(n) for _, _, text, ok in judged if not ok for n in CITE_PR.findall(text)], repo, name)
            unread_prs = set()
            for kind, key, text, ok in judged:
                verdict = True if ok else pr_proof(text, states)
                if verdict is None:
                    unread_prs.update(int(n) for n in CITE_PR.findall(text) if states.get(int(n)) is None)
                elif verdict is False and kind == "entry":
                    who = line_id(text) or text.split("\n")[0][:40]
                    out.append(Problem("CITE", DONE, key, "the new done entry %s has no proof" % who,
                                       "give the entry a cite: %s" % CITE_FORM))
                elif verdict is False:
                    out.append(Problem("CITE", None, None, "dropped item %s has no proof in its reason" % key,
                                       "give the reason a cite: %s" % CITE_FORM))
            if unread_prs:
                out.append(Problem("UNKNOWN", None, None, "the state of PR %s could not be read" % ", ".join(map(str, sorted(unread_prs))),
                                   "retry"))
            for who in gone:
                if who in reasons or who in new_ids:
                    continue
                if who in on_open_sheet:
                    out.append(Problem("L5", OPEN, None, "item %s is still on the open sheet, in a line that is not an item line" % who,
                                       L5_FORM_REMEDY))
                else:
                    out.append(Problem("L5", OPEN, None, "item %s is in neither the open sheet nor a new, proven done entry, and not dropped" % who,
                                       "put it back, move it to the done sheet with a cite, or move its words to the owner-decisions sheet "
                                       "and pass --dropped %s=owner <h:mm> <zone> <Mon d>, with that time and its date on one line of "
                                       "the owner-decisions sheet" % who))
            for rel in absent:
                if rel not in reasons:
                    out.append(Problem("L6", rel, None, "the base file is absent from the folder, so the push would delete it",
                                       "restore it, or pass --dropped %s=<reason with a cite>" % rel))
                elif has_cite(reasons[rel], opened, decision_file, owner_sheet) is False:
                    out.append(Problem("CITE", rel, None, "the dropped file %s has no cite in its reason" % rel,
                                       "give the reason a cite: %s" % PATH_CITE_FORM))
            for rel in (DONE, GRIPES):
                lost = lost_lines(sheets[rel], files[rel]) if sheets.get(rel) and rel in files else []
                if lost:
                    first = lost[0][1]
                    out.append(Problem("L6", rel, head_line_of(line_id(first.decode("utf-8", "replace")), files[rel]),
                                       "%d base line(s) are gone or shorter at the head; the first, base line %d: %s"
                                       % (len(lost), lost[0][0], first[:80].decode("utf-8", "replace")),
                                       "restore the line; a line may grow in place, never shrink, change or vanish"))
    finally:
        if batch is not None:
            batch.close()

    if handoff:
        plans = [rel for rel in sorted(files) if rel.startswith(PLANS)]
        out.extend(handoff_problems(folder, plans, handoff, transcript))
    return out
