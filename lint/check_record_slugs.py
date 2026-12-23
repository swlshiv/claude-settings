#!/usr/bin/env python3
"""Fails when a record file ADDED against origin/main has a slug over 32 characters.

Records live in the folders lint/layout.json marks as records. The UI crops long file names, so a slug is 32
characters or fewer, not counting `.md`. Existing files are not checked or renamed.

Also fails, over the whole tree and not the diff, when two guard test section files (tests/guard/) share a header number,
or a file's name number disagrees with its `# section <n>` header: git merges two branches' new section files clean, and
hooks/test_guard.py then stops on the pair. The header read comes from lint/_guard_sections.py, the folder from lint/rule_audit.py section_dir().

Also fails when a debt file deleted, renamed out of the debt folder, or edited to drop its Feel line against
origin/main was a feel-fix (a line starting `**Feel.**`) with no valid device-trial line (`**Device check.**`, then
simulator or device, then an ISO time with a zone): a fix CI passes can still feel wrong on a device.

Also fails on the notes (decision notes-merge-union): the old notes file takes deletes only, so a line added to it
whose count at HEAD is over its count at the merge base is refused, an in-place edit included. A note is a file in the
note folder (lint/layout.json, kind notes) that holds one line `- <slug>: <text>`, its slug equal to its file name and
not digits only (an old `note:<digits>` ref reads that way). An added note file whose name is over 32 characters, and an
added, renamed or edited note file whose line is not in that form, or that sits in a subfolder of the note folder (a
note is flat), is refused. The folder's README is not a note. A
deleted note file passes.

Also fails on the Seen field (decision notes-sightings-expiry, a note counts its sightings and expires). A note's line
may end with `Seen: YYYY-MM-DD xN`. An added note file needs a valid field: a calendar date no later than today and no
more than SEEN_EXPIRY_DAYS old, N of 1 or more. N of 2 or more is refused: the note is a debt, so --promote writes its
debt file and deletes the note. An edited or renamed note file keeps the count its merge base copy held and may not drop
the field that copy had; its date is not judged. A debt file's `Seen:` line (column one, or after `- `), when present, must be a
calendar date no later than today with N of 1 or more, at any age. Today is FIXED_TODAY (ISO) when set, else the clock.

Also fails on a note the merge base held that any branch commit raised to 2 or more, unless the branch adds or edits a debt
file of its slug that exists at HEAD: a revert of the raise, or a delete of the debt, would otherwise lose the sighting.

    python3 lint/check_record_slugs.py [file ...]
        # files given: check those, skip git, so only the slug length of a note file is read
    python3 lint/check_record_slugs.py --next-debt
        # the slug of the open debt to fix next: highest Seen count, then oldest Seen date, then slug
    python3 lint/check_record_slugs.py --debt-flow START END
        # the debt files opened and closed from the parent of START to END
    python3 lint/check_record_slugs.py --promote SLUG
        # write the debt file of the note SLUG, or raise the Seen count of the one it has, and delete the note
        # (all three read the git repo of the current directory, never the repo that holds the script)

The functions take a repo root, so lint/compliance_probes.py reads a child's records with them.
"""
import collections
import datetime
import os
import re
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import git_reads  # noqa: E402  the one home of the shallow probe (hooks/git_reads.py)
import local_time  # noqa: E402  the one home of the Central clock (hooks/local_time.py)
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import layout  # noqa: E402  the one home of where records live (lint/layout.json)
import _guard_sections  # noqa: E402  the one home of the guard test's section header and faults
import rule_audit  # noqa: E402  section_dir(): the folder hooks/test_guard.py's SECTION_DIR names

MAX = 32
ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SCRIPT = os.path.relpath(os.path.realpath(__file__), ROOT).replace(os.sep, "/")  # as a refusal names it
SLUG = re.compile(r"[a-z0-9-]+")


class Unknown(Exception):
    """A git read failed, so the added files are not known."""


def record_dirs(root):
    """The record folders of `root` as path prefixes. Raises layout.LayoutError when the layout cannot be read."""
    return tuple(folder + "/" for folder in layout.folders(root, "record"))


def git_names(root, *args):
    r = _nowindow.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Unknown("git %s failed: %s" % (args[0], r.stderr.strip()))
    return [name for name in r.stdout.split("\0") if name]


def git_text(root, *args):
    r = _nowindow.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Unknown("git %s failed: %s" % (args[0], r.stderr.strip()))
    return r.stdout


def changes(root, base="origin/main", head="HEAD", renames=True, direct=False):
    """(added, moved) files of `root` from the merge base of `base` and `head` to `head` (with `direct`, from `base`
    itself, the net change of the two), from one process. `moved` holds
    (status, old, new) for each delete, modify and rename; a rename names two paths. The rename flag is explicit (-M, or
    --no-renames for the debt flow, where a rename is a delete and an add), so diff.renames in a config never moves the
    verdict. Raises Unknown when git cannot say."""
    span = [base, head] if direct else [f"{base}...{head}"]
    names = git_names(root, "diff", "--name-status", "-z", "-M" if renames else "--no-renames", *span)
    added, moved, i = [], [], 0
    while i < len(names):
        status = names[i]
        n = 2 if status[0] in "RC" else 1
        paths = names[i + 1:i + 1 + n]
        i += 1 + n
        if status == "A":
            added.append(paths[0])
        elif status[0] in "DMR":
            moved.append((status[0], paths[0], paths[-1]))
    return added, moved


def added(root):
    """The files `root` adds against its origin/main. Raises Unknown when git cannot say."""
    return changes(root)[0]


def marker(name=None):
    """The regex of a record's marker line: `**Name.**` at column one, or after `- `. With no name, any marker."""
    return re.compile(r"^(?:- )?\*\*" + (re.escape(name) if name else r"[^*]+") + r"\.\*\*")


FEEL = marker("Feel")
TRIAL = re.compile(r"^(?:- )?\*\*Device check\.\*\*\s*(simulator|device)[,\s]+(\S+)\s*$")


def has_trial(line):
    """True for a device-trial line: the marker, simulator or device, then an ISO time with a zone."""
    m = TRIAL.match(line)
    if not m:
        return False
    try:
        return datetime.datetime.fromisoformat(m.group(2).replace("Z", "+00:00")).tzinfo is not None
    except ValueError:
        return False


def show(root, ref, path):
    """The lines of `path` at `ref`, split on "\n" only: splitlines() also splits on U+2028, formfeed and lone CR, which
    would turn one line of a note into two. A trailing CR (a CRLF file) is not part of the line."""
    r = _nowindow.run(["git", "show", ref + ":" + path], cwd=root, capture_output=True)  # bytes: text mode turns CR into LF
    if r.returncode:
        raise Unknown("git show failed: %s" % r.stderr.decode("utf-8", "replace").strip())
    lines = r.stdout.decode("utf-8", "replace").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [l[:-1] if l.endswith("\r") else l for l in lines]


def debt_dirs(root):
    """The debt folders of `root`, the one home of the list debt_file tests against: the repo's own when legacy-repos
    keeps them, else the layout's candidates."""
    kept = layout.unmoved(root).get("debts")
    return (kept,) if kept else layout.candidates(root, "debts")


def debt_file(root):
    """A test of a path: is it a debt file of `root`? The folders are layout.candidates: the first one that exists, then the layout's own.
    A repo that legacy-repos keeps its debts elsewhere has that one folder: the layout's own is not where its debts are.
    The folder's README and notes file sit beside the debts but are not debts: never checked, never shown."""
    dirs = tuple(p + "/" for p in debt_dirs(root))
    not_debts = {d + "README.md" for d in dirs} | set(layout.candidates(root, "debt-notes"))
    return lambda f: f.startswith(dirs) and f.endswith(".md") and f not in not_debts


def unchecked_feel_debts(root, moved):
    """[(path, how)] for each debt whose origin/main text has a Feel line and no valid device-trial line, and that
    the branch deletes or renames out of the debt folder ("deleted"), or edits or renames inside it so the Feel
    line is gone ("dropped"). Markers count at line start, with an optional "- ". Raises Unknown when git cannot
    show a file."""
    debt = debt_file(root)
    out = []
    for status, old, new in moved:
        if not debt(old):
            continue
        lines = show(root, "origin/main", old)
        if not any(FEEL.match(l) for l in lines) or any(has_trial(l) for l in lines):
            continue
        if status == "D" or not debt(new):
            out.append((old, "deleted"))
        elif not any(FEEL.match(l) for l in show(root, "HEAD", new)):
            out.append((new, "dropped"))
    return out


# The note rules an agent must follow, one list for the refusal below and the SubagentStart brief (hooks/agent_brief.py
# imports it). {folder} is the note folder with its slash, {old} the old notes file; layout.fill_note_paths fills both.
# The first entry holds the note form: a refusal prints it alone, so no refusal names the old notes file.
AGENT_FORM_RULES = (
    "A new or edited note is its own file, {folder}<slug>.md, one line `- <slug>: <text>`: the slug is the file name, "
    "%d characters or fewer, and not digits only." % MAX,
    "The old notes file {old} takes deletes only: add no line to it and edit none.",
)
NOTE_LINE = re.compile(r"^- ([a-z0-9-]+): +\S")  # the one line a note file holds: `- <slug>: <text>`, text not empty
DIGITS = re.compile(r"[0-9]+")  # a digits-only slug reads as an old `note:<digits>` ref (hooks/feedback_guard.py)
NOTE_README = "README.md"  # the note folder's own description: not a note
CLIP = 60  # characters of a refused line that a message shows


note_dir = layout.note_dir  # the one home is lint/layout.py; kept here for the callers that read it from this check


def note_files(files, folder):
    """The note files among `files`: a .md file in the note folder other than its README."""
    return [f for f in files if f.startswith(folder) and f.endswith(".md") and f != folder + NOTE_README]


def merge_base(root):
    """The commit where HEAD left origin/main. Raises Unknown when git cannot say."""
    found = git_names(root, "merge-base", "origin/main", "HEAD")
    if not found:
        raise Unknown("git merge-base printed nothing")
    return found[0].strip()


def bad_note_form(root, files, folder):
    """[(file, why)] for the note files among `files` that sit in a folder of the note folder, whose text at HEAD is not
    one `- <slug>: <text>` line with the slug equal to the file name, or whose slug is digits only. Raises Unknown when
    git cannot show a file."""
    out = []
    for f in note_files(files, folder):
        if "/" in f[len(folder):]:
            out.append((f, "nested"))
            continue
        lines = [l for l in show(root, "HEAD", f) if l.strip()]
        slug = NOTE_LINE.match(lines[0]) if len(lines) == 1 else None
        name = os.path.basename(f)[:-3]
        if not slug or slug.group(1) != name:
            out.append((f, "form"))
        elif DIGITS.fullmatch(name):
            out.append((f, "digits"))
    return out


def new_note_lines(root, added, moved):
    """The lines the branch adds to the old notes file, in the file's order: a line whose count at HEAD is over its count
    at the merge base. A blank line is not a note. A moved line, or one of two swapped, is held already. Raises Unknown
    when git cannot show a file."""
    frozen = set(layout.candidates(root, "debt-notes"))
    touched = (frozen & set(added)) | {new for status, old, new in moved if status != "D" and new in frozen}
    out, base = [], None
    for path in sorted(touched):
        was = [old for status, old, new in moved if new == path]  # the path it had at the base: a rename names it
        if path in added or not was:
            held = collections.Counter()
        else:
            base = base or merge_base(root)
            held = collections.Counter(show(root, base, was[0]))
        seen = collections.Counter()
        for l in show(root, "HEAD", path):
            if not l.strip():
                continue
            seen[l] += 1
            if seen[l] > held[l]:
                out.append(l)
    return out


SEEN_EXPIRY_DAYS = 30  # a note whose last sighting is older than this many days expires; a new note's Seen is no older
SEEN_MARK = re.compile(r"(?<![\w-])Seen:[ \t]*")
SEEN_BODY = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}) x([0-9]+)(?![\w])")
DEBT_SEEN_LINE = re.compile(r"^(?:- )?Seen:")


def today():
    """Today's date in US Central (hooks/local_time.py, the one home of the Central clock; decision local-time-central).
    FIXED_TODAY (an ISO date) replaces the clock, so a suite pins it. Raises ValueError on a bad value."""
    pinned = os.environ.get("FIXED_TODAY")
    return datetime.date.fromisoformat(pinned) if pinned else local_time.central_parts(local_time.clock())[0].date()


def parse_seen(text):
    """(date, count) of the last `Seen: YYYY-MM-DD xN` on `text`, or None when there is none or it is malformed: a date
    that is no calendar day, a count of 0, or no count. A malformed field is told from a missing one by SEEN_MARK.
    The text is read as text, never as code."""
    marks = list(SEEN_MARK.finditer(text))
    m = SEEN_BODY.match(text, marks[-1].end()) if marks else None
    if not m:
        return None
    try:
        date = datetime.date.fromisoformat(m.group(1))
    except ValueError:
        return None
    count = int(m.group(2))
    return (date, count) if count >= 1 else None


def expired_notes(root, now):
    """([(date, slug)] expired, [slug] undated) for the note files in the note folder of the checkout `root`, each in slug
    order, from one listing and one read of each note. A note expires when `now` is more than SEEN_EXPIRY_DAYS after its
    last valid Seen date (decision notes-sightings-expiry). A note with no valid Seen field is undated: it is listed
    apart and never expired, because it holds no sighting date to judge. Both lists are empty when the folder is absent.
    Raises layout.LayoutError when the layout cannot be read."""
    base = os.path.join(root, *note_dir(root).strip("/").split("/"))
    if not os.path.isdir(base):
        return [], []
    expired, undated = [], []
    for name in sorted(os.listdir(base)):
        if not name.endswith(".md") or name == NOTE_README:
            continue
        with open(os.path.join(base, name), encoding="utf-8", errors="replace") as handle:
            seen = parse_seen(note_text(handle.read().splitlines()))
        if seen is None:
            undated.append(name[:-3])
        elif (now - seen[0]).days > SEEN_EXPIRY_DAYS:
            expired.append((seen[0], name[:-3]))
    return expired, undated


def seen_problem(text, now, added=True, floor=0, kept=False, slug="<slug>"):
    """Why the note text `text` fails the Seen rule, else ''. An added note needs a valid field whose date is no older
    than SEEN_EXPIRY_DAYS. An edited one needs none, unless its base copy had one (`kept`): the edit may not drop it. A
    field it carries must be valid (the age is not judged, so an old note is never red for being old). Either way the
    date is not in the future, N is under 2 (a second sighting makes the note a debt), and N is not below `floor`, the
    count the merge base held."""
    if not SEEN_MARK.search(text):
        if kept:
            return "drops its Seen field (its copy at the merge base had one)"
        return "has no Seen: YYYY-MM-DD xN (a note counts its sightings)" if added else ""
    seen = parse_seen(text)
    if seen is None:
        return "has a Seen field that is not Seen: YYYY-MM-DD xN (a calendar date, N of 1 or more)"
    date, count = seen
    if date > now:
        return "has a Seen date (%s) in the future" % date
    if added and date < now - datetime.timedelta(days=SEEN_EXPIRY_DAYS):
        return "has a Seen date (%s) more than %d days old" % (date, SEEN_EXPIRY_DAYS)
    if count < floor:
        return "lowers its sightings from x%d to x%d" % (floor, count)
    if count >= 2:
        return "has %d sightings, so it is a debt: run %s --promote %s" % (count, SCRIPT, slug)
    return ""


def note_text(lines):
    """The text of a note file: its non-blank lines joined, so one read serves the one-line form and a malformed copy."""
    return " ".join(l for l in lines if l.strip())


def note_seen_failures(root, now, files, moved, folder, skip=()):
    """[(path, why)] for each note file the branch adds, edits or renames that fails the Seen rule, in path order. An added
    file is judged alone. An edited or renamed file also reads its merge base copy, for the count floor and the kept field.
    A deleted file passes. A file in `skip` already failed on its form. Raises Unknown when git cannot show a file."""
    out, base = [], None
    adds = [(f, None) for f in note_files(files, folder)]
    edits = [(new, old) for status, old, new in moved if status in "MR" and note_files([new], folder)]
    for path, old in sorted(adds + edits):
        if path in skip:
            continue
        held = None
        if old is not None:
            base = base or merge_base(root)
            held = note_text(show(root, base, old))
        floor = (parse_seen(held) or (None, 0))[1] if held else 0
        kept = bool(held and SEEN_MARK.search(held))
        why = seen_problem(note_text(show(root, "HEAD", path)), now, added=old is None, floor=floor, kept=kept,
                           slug=os.path.basename(path)[:-3])
        if why:
            out.append((path, why))
    return out


def debt_seen_problem(lines, now):
    """Why the Seen lines of a debt file fail, else ''. A line that starts `Seen:` at column one, or after one leading
    `- `, must be a calendar date no later than `now` and N of 1 or more. There is no age limit. No Seen line is fine."""
    for line in lines:
        if DEBT_SEEN_LINE.match(line):
            seen = parse_seen(line)
            if seen is None:
                return "has a Seen line that is not Seen: YYYY-MM-DD xN (a calendar date, N of 1 or more)"
            if seen[0] > now:
                return "has a Seen date (%s) in the future" % seen[0]
    return ""


def debt_seen_failures(root, now, files, moved):
    """[(path, why)] for each debt file the branch adds, edits or renames in whose Seen line is malformed or in the
    future: one show each. Raises Unknown when git cannot show a file."""
    debt = debt_file(root)
    paths = [f for f in files if debt(f)] + [new for status, _old, new in moved if status in "MR" and debt(new)]
    return [(path, why) for path in dict.fromkeys(paths) for why in [debt_seen_problem(show(root, "HEAD", path), now)] if why]


def raised_notes(root, folder):
    """The note files of `folder` in which a branch commit raised the count to 2 or more, sorted. One git log.
    --full-history, because CI tests a synthetic merge commit: history simplification would prune a raise that the branch
    later reverts. Read as bytes, as show() does. Raises Unknown when git cannot say."""
    r = _nowindow.run(["git", "log", "--full-history", "--no-merges", "--no-renames", "-p", "-U0", "--no-color",
                       "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/", "--format=",
                       "origin/main..HEAD", "--", folder], cwd=root, capture_output=True)
    if r.returncode:
        raise Unknown("git log failed: %s" % r.stderr.decode("utf-8", "replace").strip())
    found, path, held, hunk = set(), None, 0, False
    for line in r.stdout.decode("utf-8", "replace").split("\n"):
        if line.startswith("diff --git "):
            path, held, hunk = None, 0, False
        elif line.startswith("@@"):
            hunk = True
        elif not hunk:
            if line.startswith("+++ b/"):
                path = line[len("+++ b/"):].rstrip("\t\r")
        elif line[:1] in ("-", "+"):
            count = (parse_seen(line) or (None, 0))[1]
            if line[0] == "-":  # a hunk's removed lines come first, so `held` is known at the added ones
                held = max(held, count)
            elif path and count >= 2 and count > held:
                found.add(path)
    return sorted(note_files(found, folder))


def unpromoted_notes(root, folder, files, moved):
    """The notes of raised_notes that the merge base held and that have no debt the branch adds or edits. `files` and
    `moved` are changes() of the branch, so a debt they name exists at HEAD. A path with no net change is the base's own
    when it is in the checkout; one the branch added and later deleted is in neither. Raises Unknown when git cannot say."""
    debt = debt_file(root)
    kept = {os.path.basename(f)[:-3] for f in files + [new for status, _old, new in moved if status in "MR"] if debt(f)}
    gone = {old for _status, old, _new in moved}
    return [path for path in raised_notes(root, folder)
            if os.path.basename(path)[:-3] not in kept
            and (path in gone or (path not in files and os.path.isfile(os.path.join(root, *path.split("/")))))]


def raised_debt(text, date):
    """The debt text `text` with one more sighting, dated `date`: its last valid Seen line is rewritten in place, else one
    is added at x2 (a debt with no Seen line counts as 1)."""
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if DEBT_SEEN_LINE.match(line) and parse_seen(line)]
    if not at:
        eol = "\r\n" if "\r\n" in text else "\n"
        return "%s%s%sSeen: %s x2%s" % (text.rstrip("\r\n"), eol, eol, date, eol)
    line = lines[at[-1]]
    mark = list(SEEN_MARK.finditer(line))[-1]
    end = SEEN_BODY.match(line, mark.end()).end()
    lines[at[-1]] = "%sSeen: %s x%d%s" % (line[:mark.start()], date, parse_seen(line)[1] + 1, line[end:])
    return "\n".join(lines)


def promoted_debt(slug, note, date):
    """The text of a new debt file for the note text `note` of `slug`: two sightings or more, dated `date`."""
    text = re.sub(r"^- %s: *" % slug, "", note)
    seen = parse_seen(text)
    if seen:  # the Seen field moves to its own line
        mark = list(SEEN_MARK.finditer(text))[-1]
        text = text[:mark.start()] + text[SEEN_BODY.match(text, mark.end()).end():]
    gap = "Unknown: promoted from note %s; fill before the fix." % slug
    return ("# %s\n\n**What.** %s\n\n**Where.** %s\n\n**Decision.** none\n\n**Retire.** %s\n\nSeen: %s x%d\n"
            % (slug.replace("-", " "), text.strip(), gap, gap, date, max(seen[1] if seen else 1, 2)))


def debt_path(root, slug):
    """The path from `root` of the debt file of `slug`: in the first folder of debt_dirs that holds it, else in the first
    that exists, else in the first one."""
    dirs = list(dict.fromkeys(debt_dirs(root)))
    held = [d for d in dirs if os.path.isfile(os.path.join(root, *d.split("/"), slug + ".md"))]
    home = (held or [d for d in dirs if os.path.isdir(os.path.join(root, *d.split("/")))] or dirs)[0]
    return home + "/" + slug + ".md"


def promote(root, slug, date):
    """Writes the debt file of the note `slug` of the checkout `root` at debt_path, or raises the Seen count of the one it
    has, then deletes the note. Returns the debt's path from `root`. Writes no git state. Raises Unknown when `slug` names
    no note, or names a file of the debt folder that is no debt."""
    def there(rel):
        return os.path.join(root, *rel.split("/"))
    folder = note_dir(root)
    note = there(folder + slug + ".md")
    if not SLUG.fullmatch(slug) or not os.path.isfile(note):
        raise Unknown("no note file %s%s.md" % (folder, slug))
    rel = debt_path(root, slug)
    if not debt_file(root)(rel) or slug == "readme":  # "readme" is README.md on a filesystem that ignores case
        raise Unknown("%s is not a debt file, so give the note another slug" % rel)
    if os.path.isfile(there(rel)):
        with open(there(rel), encoding="utf-8", errors="surrogateescape", newline="") as handle:
            text = raised_debt(handle.read(), date)
    else:
        with open(note, encoding="utf-8", errors="replace") as handle:  # universal newlines: a CRLF end is not text
            text = promoted_debt(slug, note_text(handle.read().split("\n")), date)
        os.makedirs(os.path.dirname(there(rel)), exist_ok=True)
    with open(there(rel), "w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
        handle.write(text)
    os.remove(note)
    return rel


def open_debts(root):
    """[(slug, count, date)] for each debt file in the debt folders of the checkout `root`, from one listing of each
    folder and one read of each debt. The count and date come from the last valid Seen line (`Seen:` at column one,
    or after `- `); a debt with no valid Seen line counts as 1 with no date."""
    debt = debt_file(root)
    found = []
    for folder in dict.fromkeys(debt_dirs(root)):
        base = os.path.join(root, *folder.split("/"))
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if not debt(folder + "/" + name):
                continue
            with open(os.path.join(base, name), encoding="utf-8", errors="replace") as handle:
                seen = [parse_seen(l) for l in handle.read().splitlines() if DEBT_SEEN_LINE.match(l)]
            date, count = (seen[-1] if seen and seen[-1] else (None, 1))
            found.append((name[:-3], count, date))
    return found


def next_debt(root, found=None):
    """The slug of the open debt to fix next, or None when there is none: the highest Seen count, then the oldest Seen
    date (a debt with no date after the dated ones), then the slug. `found` is a read of open_debts the caller holds."""
    ranked = sorted(open_debts(root) if found is None else found, key=lambda d: (-d[1], d[2] is None, d[2] or datetime.date.max, d[0]))
    return ranked[0][0] if ranked else None


def debt_flow(root, start, end):
    """(opened slugs, closed slugs): the debt files added and deleted from the parent of `start` (the empty tree when
    `start` is a root commit of a full clone) to `end`, so `start` itself counts. The count is net: a debt that `start` adds and a later
    commit deletes is in neither list. One git diff with renames off, one rev-parse that START is a commit, one for its
    parent, and a hash-object only when it has none. The folder's README and notes file are no debts. Raises Unknown
    when git cannot say, and when `start` names no commit (never read as a root commit)."""
    def run(*args, **kw):
        return _nowindow.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", **kw)
    if run("rev-parse", "--verify", "--quiet", start + "^{commit}").returncode:
        raise Unknown("%s names no commit" % start)
    parent = run("rev-parse", "--verify", "--quiet", start + "^")
    if parent.returncode:
        if git_reads.is_shallow(root, hang=_nowindow.hang_seconds_default()) is not False:  # a shallow boundary commit has no parent: its window is unknown
            raise Unknown("%s has no parent in a clone that may be shallow" % start)
        parent = run("hash-object", "-t", "tree", "--stdin", input="")
        if parent.returncode:
            raise Unknown("git hash-object failed: %s" % parent.stderr.strip())
    added_files, moved = changes(root, parent.stdout.strip(), end, renames=False, direct=True)
    debt = debt_file(root)
    return (sorted(os.path.basename(f)[:-3] for f in added_files if debt(f)),
            sorted(os.path.basename(old)[:-3] for status, old, _new in moved if status == "D" and debt(old)))


def cwd_root():
    """The top of the git repo of the current directory, never the repo that holds this script. Raises Unknown outside
    a repo or when git cannot run."""
    return os.path.normpath(git_text(os.getcwd(), "rev-parse", "--show-toplevel").strip())


def report_command(args):
    """The exit code of `--next-debt`, `--debt-flow START END` or `--promote SLUG` when `args` is one of them, else None.
    All read the repo of the current directory, so the installed copy under ~/.claude reads the repo a session works in;
    outside any repo they print UNKNOWN and exit 1."""
    next_flag = args[:1] == ["--next-debt"] and len(args) == 1
    flow_flag = args[:1] == ["--debt-flow"] and len(args) == 3 and not any(a.startswith("-") for a in args[1:])
    promote_flag = args[:1] == ["--promote"] and len(args) == 2 and not args[1].startswith("-")
    if not (next_flag or flow_flag or promote_flag):
        return None
    try:
        root = cwd_root()
    except (Unknown, OSError) as err:
        print("check_record_slugs: UNKNOWN, no git repo at the current directory (%s)" % err)
        return 1
    try:
        if next_flag:
            slug = next_debt(root)
            if slug is None:
                print("check_record_slugs: no open debt", file=sys.stderr)
            else:
                print(slug)
            return 0
        if promote_flag:
            try:
                rel = promote(root, args[1], today())
            except (Unknown, OSError, ValueError) as err:  # ValueError: a bad FIXED_TODAY
                print("check_record_slugs: FAIL: not promoted: %s" % err)
                return 1
            print("check_record_slugs: promoted note %s to %s" % (args[1], rel))
            return 0
        opened, closed = debt_flow(root, args[1], args[2])
    except layout.LayoutError as err:
        print("check_record_slugs: FAIL: " + str(err))
        return 1
    except Unknown as err:  # a pace number that could not be read is unknown, never 0
        print("check_record_slugs: UNKNOWN, " + str(err))
        return 1
    print("debts opened %d, closed %d" % (len(opened), len(closed)))
    for slug in opened:
        print("+ " + slug)
    for slug in closed:
        print("- " + slug)
    return 0


def tracked(root):
    return git_names(root, "ls-files", "-z")


def too_long(files, dirs):
    """The record files among `files` whose slug is over MAX characters. Same normpath as
    lint/check_ruling_kind.py, so ./decisions/x.md is judged like decisions/x.md."""
    return [f for f in files if os.path.normpath(f).replace("\\", "/").startswith(dirs)
            and f.endswith(".md") and len(os.path.basename(f.replace("\\", "/"))[:-3]) > MAX]


def section_faults(root):
    """[(path, message)] for each guard test section file of `root` that has a bad header, a name that disagrees with its
    header, or a header number another file holds. Paths are relative to `root`, with forward slashes."""
    rel = rule_audit.section_dir(root)
    if not rel:
        runner = "hooks/test_guard.py"
        if os.path.isfile(os.path.join(root, *runner.split("/"))):  # a runner whose folder cannot be read is red, never green
            return [(runner, "names no SECTION_DIR folder this check can read")]
        return []  # a root with no runner holds no section set
    folder = os.path.join(root, *rel.split("/"))
    return [(os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/"), message)
            for name, message in _guard_sections.faults(_guard_sections.read(folder))]


def main(args):
    done = report_command(args)
    if done is not None:
        return done
    unknown = [a for a in args if a.startswith("-")]
    if unknown:  # read as a file name, an unknown option would skip git and check nothing
        print("check_record_slugs: FAIL: unknown option: %s" % " ".join(unknown))
        return 1
    try:
        dirs = record_dirs(ROOT)
        folder = note_dir(ROOT)
    except layout.LayoutError as err:  # a check that cannot read its folders is red, never green
        print("check_record_slugs: FAIL: " + str(err))
        return 1
    sections = section_faults(ROOT)  # the tree, not the diff or the file arguments: a git read that fails does not hide it
    for f, message in sections:
        print("check_record_slugs: FAIL: guard test section file %s: %s" % (message, f))
    try:
        if args:  # files given: git is not read, so the feel-fix and note checks do not run
            files, feel, bad_form, new_lines, renamed, seen, unpromoted = args, [], [], [], [], [], []
        else:
            files, moved = changes(ROOT)
            feel = unchecked_feel_debts(ROOT, moved)
            renamed = [new for status, old, new in moved if status == "R"]  # a note like a deleted one reads as a rename
            edited = [new for status, old, new in moved if status == "M"]
            bad_form = bad_note_form(ROOT, files + renamed + edited, folder)
            new_lines = new_note_lines(ROOT, files, moved)
            now = today()
            seen = [("a note", f, why) for f, why in
                    note_seen_failures(ROOT, now, files, moved, folder, skip={f for f, _why in bad_form})]
            seen += [("a debt file", f, why) for f, why in debt_seen_failures(ROOT, now, files, moved)]
            named = {f for _kind, f, _why in seen} | {f for f, _why in bad_form}  # one refusal for each note
            unpromoted = [f for f in unpromoted_notes(ROOT, folder, files, moved) if f not in named]
    except layout.LayoutError as err:
        print("check_record_slugs: FAIL: " + str(err))
        return 1
    except ValueError as err:  # FIXED_TODAY is the only value read here that can fail to parse
        print("check_record_slugs: FAIL: FIXED_TODAY is not an ISO date (%s)" % err)
        return 1
    except Unknown as err:
        print("check_record_slugs: UNKNOWN, " + str(err))
        # Unknown is red in CI, and red anywhere once a section fault has printed: that fault is a verdict already.
        return 1 if os.environ.get("CI") or sections else 0
    bad = too_long(files, dirs + (folder,)) + too_long(note_files(renamed, folder), (folder,))
    bad_long_note = [f for f in bad if f.startswith(folder)]
    for f in bad:
        print("check_record_slugs: FAIL: slug over %d characters: %s" % (MAX, f))
    for f, why in bad_form:
        if why == "nested":
            print("check_record_slugs: FAIL: a note file sits directly in %s, not in a folder of it: %s" % (folder, f))
        elif why == "digits":
            print("check_record_slugs: FAIL: a note slug is more than digits, so it is not read as an old note number: %s"
                  % f)
        else:
            print("check_record_slugs: FAIL: a note file holds one line `- <slug>: <text>`, its slug the file name: %s"
                  % f)
    for line in new_lines:
        print("check_record_slugs: FAIL: a new or edited note line is refused: %s" % line[:CLIP])
    if new_lines or bad_form or bad_long_note:  # the remedy is the note form only: it never names the old notes file
        print("check_record_slugs: note rule: " + layout.fill_note_paths(ROOT, AGENT_FORM_RULES[0]))
    for kind, f, why in seen:
        print("check_record_slugs: FAIL: %s %s: %s" % (kind, why, f))
    for f in unpromoted:
        slug = os.path.basename(f)[:-3]
        print("check_record_slugs: FAIL: a commit raised a note to two or more sightings, so it is a debt: run %s "
              "--promote %s (restore the note first if it is gone) and keep the debt: %s"
              % (SCRIPT, slug, debt_path(ROOT, slug)))
    for f, how in feel:
        print("check_record_slugs: FAIL: feel-fix debt %s with no device check: %s"
              % ("deleted" if how == "deleted" else "lost its Feel line", f))
    return 1 if bad or bad_form or new_lines or seen or unpromoted or feel or sections else 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
