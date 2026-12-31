#!/usr/bin/env python3
"""Fails when a merge or branch silently drops or reverts earlier work. Stdlib and git only.

    python3 lint/check_silent_undo.py [--upstream BASE] [--head HEAD] [--strict]   # no BASE: the branch's tracked upstream; its own pushed copy, a gone upstream or none: origin/main
    python3 lint/check_silent_undo.py --history [REV] [--window 60] [--jobs N]   # audit, always exit 0

--jobs N reads the audit's commits in N processes (default: the processors this process may use; 1 starts none). The
output is that of --jobs 1. Progress goes to stderr.

Four reads, one verdict. Design: docs/decisions/silent-undo-check-design.md.

  lost lines  A merge commit M (in upstream..head) loses a line one parent added since the
              merge base: the line is absent from every base, M holds fewer copies than that
              parent, no other file of M gained it, it is no run of words re-wrapped inside
              the file, and no line of the same hunk reads 0.9 like it (a resolver's rewrite).
              Catches a conflict taken "ours", and a hand edit of a merge. Only a parent that
              upstream already holds counts: a line the branch alone added is the branch's own.
  reversal    The result of landing head on upstream puts a file back as it was before an
              earlier first-parent commit of upstream changed it: the exact blob (whole
              file), a -U0 hunk reversed on all but one line, or lines main only added
              that this change removes, even beside an edit. Reads only the commits
              upstream gained after the branch was cut: from where the branch's own
              first-parent line left main, up, that commit included. Catches
              `git revert`, a stale copy, and a rebase that took its own side (caught
              when the lost work is the rebase-base commit or later).
  revived     A note the branch deleted is back at head. The notes file merges by union (decision
              notes-merge-union), so a merge of the base can put a deleted note back with no conflict. A note is
              its slug (`- <slug>:` at line start), so a reworded copy counts; a `- ` line with no slug form is its
              whole stripped line. Copies are counted per slug. The
              branch's own non-merge commits (upstream..head) are replayed oldest first, each counted from its file
              state and its parent's. A slug is refused when its last count change was a delete and head holds more
              copies than that commit left. A note re-added by a non-merge commit passes, and so does a dedupe that
              keeps a copy. An edit in place changes no count, so it does not keep a note. Cost, per run (notes paths
              from lint/layout.py, kind debt-notes): one `git ls-tree` of head names the paths head holds, and a path
              it lacks reads as no text with no more reads. A listed file is read through the run's one
              `git cat-file --batch` process (class Blobs), which the rev reads, the lost-line and restore reads, and the
              lost-quote reads of the merged tree share. Three reads still use `git show`: a deleted record at upstream
              (lost quote), and the records page and the concept pages (generated_page, concept_regenerated).
              A file with no note costs no more. A file with a note adds one `git log` of upstream..head over the file.
              When that log names a commit, the process reads each commit's file and its parent's, one commit at a
              time, so at most two texts are held; each side whose tree lacks the file adds one `git ls-tree`. The
              process is closed when check() ends.
  lost quote  The range deletes a decision record whole, and an owner quote of it (a double-quoted span in a unit that
              the owner-date readers match) or a `Mistake:`/`Harm:` unit is in no kept record, rule file, concept page
              (outside its generated block) or `Home:` file. A plain Drops-lines reason does not excuse it: only
              `Drops-lines: <path> -- superseded by <slug>` does, for a later record. Runs only when a record is deleted.

A file git pairs as renamed (its own 50 percent similarity) is read as the same file: its edits
are the diff of old name to new name, as they would be in place. A file below that stays a delete and an add.

A line the merge only added to is no drop: every token survives in order and the line starts the same way. A
negation in the added text voids that only when it lands inside the original words. A negation after the last
original word is a new clause beside the old, but only in a prose file (.md, .txt, .rst). In code any added
negation voids it (`retry = 3` became `retry = 3 if not CI else 0`; see `extends`).

Blank lines and whitespace never count. The escape is a trailer in a commit message, one per
path: `Drops-lines: <path> -- <reason>`. The PR body is read too: the same line in its last paragraph
excuses its path. Among commits the oldest reason for a path wins, and a later commit does not replace it. In the merge tool (the CLI and CI pass no body) a PR-body line wins over the commits. A trailer or line with no reason excuses nothing. A deleted debt file is also excused by a
`Retire-run: <slug> -- <run URL>` line in the PR body's last paragraph that the debt-close check
(check_debt_retire.retired) accepts: a green run on the PR head or above, a Retire that holds. It needs a
run reader (run_state); with none, or a read that fails, the finding stays. Only a whole delete is excused, not a rename out of
the debts folder. Only the merge tool passes a PR body and a run reader: the CLI and CI read no body, as with a Drops-lines line
in the body, and CI's way out is a Drops-lines commit trailer. Each use prints
`ALLOWED <path>: <reason>`. On a branch it may be on any commit of the branch. In history it is
the commit, plus the branch it merged for a reversal.

A refusal prints the remedy as a complete commit message between `--- begin commit message ---` and
`--- end commit message ---` (subject, blank line, then one last paragraph of the Drops-lines, Co-Authored-By
and Claude-Session lines, which is where git reads trailers), then the command that proves it after the commit.
`remedy_text` is its one home; the merge tool prints the same text.

A read that cannot run prints UNKNOWN. Exit 0 locally, exit 2 (the repo's unknown code) when env CI is
set or with --strict, and exit 1, as any finding, when the UNKNOWN carries one (ruling: unknown in CI is red).
"""
import argparse
import collections
import contextlib
import contextvars
import difflib
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks"))
import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)
import own_session  # noqa: E402  the one home of the `Session:` line a PR body names its session by
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # a hook loads this file; a missing helper never stops that hook
    _nowindow = subprocess

TRAILER = "Drops-lines"
# A line that starts with the key. git matches the key in ASCII case only: no U+017F for `s`.
KEY = re.compile(r"^" + TRAILER + r":", re.I | re.M | re.ASCII)
KEY_LINE = re.compile(r"^" + TRAILER + r":(.*)$", re.I | re.M | re.ASCII)  # group 1 is the line's value
PATH_REASON = re.compile(r"\s*(\S.*?)\s+--\s+(\S.*?)\s*$")  # a trailer value: `<path> -- <reason>`
# The hint for a line git does not read as a trailer. %s names the commit or message that holds it.
HINT = "%s has a " + TRAILER + ": line, read not as a trailer: put it in the last paragraph, with Co-Authored-By."
MESSAGE_SUBJECT = "the message"  # what the hint names when one message text is read, not a commit
ZERO = "0" * 40
WORD = re.compile(r"[A-Za-z0-9]")


class Unknown(Exception):
    problems = ()  # findings the read made before it gave up; no reader sets them now (the octopus read gave them up), and the merge refusal still reads them
    notes = ()


class ShallowUnknown(Unknown):
    """The clone is shallow. The merge tool deepens it first."""


def git(cwd, *a, ok=(0,), input=None):
    # literal pathspecs: a path that starts with `:` is a name, never magic. surrogateescape keeps a non-UTF-8 name exact.
    # `input` is text for the child's stdin (a read that takes its questions there, such as `diff-tree --stdin`).
    more = {} if input is None else {"input": input}
    r = _nowindow.run(["git", "-C", cwd, *a], capture_output=True, encoding="utf-8", errors="surrogateescape", env=dict(os.environ, GIT_LITERAL_PATHSPECS="1"), **more)
    if r.returncode not in ok:
        raise Unknown("git %s failed: %s" % (" ".join(a[:3]), r.stderr.strip() or r.returncode))
    return r.returncode, r.stdout


def norm(line):
    return " ".join(line.split())


def counts(text):
    return collections.Counter(n for n in map(norm, text.splitlines()) if n)


def blob(cwd, rev, path):
    rc, out = git(cwd, "show", "%s:%s" % (rev, path), ok=(0, 128))
    return out if rc == 0 else absent(cwd, rev, path)


def absent(cwd, rev, path):
    """"" for a path the rev's tree does not list. A failed read of a listed path is Unknown, never empty text."""
    try:
        path.encode("utf-8")  # a non-UTF-8 name cannot be passed as an argument: the tree cannot be asked
    except UnicodeEncodeError:
        raise Unknown("the read of %s:%s failed, and the name is not UTF-8" % (rev[:9], path.encode("utf-8", "replace").decode()))
    listed = git(cwd, "ls-tree", rev, "--", path)[1].strip()
    # A gitlink is no blob: its text is "". git before 2.46 answers `cat-file --batch` for one whose commit is
    # absent with "missing" (newer git says "submodule"), so the same entry must read as "" here, not Unknown.
    if listed and all(ln.startswith("160000 commit ") and ln.split("\t", 1)[1:] == [path] for ln in listed.splitlines()):
        return ""
    if listed:
        raise Unknown("the read of %s:%s failed, though the tree lists it" % (rev[:9], path))
    return ""


ATTRIBUTION = "Generated with [Claude Code](https://claude.com/claude-code)"
SESSION_URL = re.compile(r"https://claude\.ai/code/session_[A-Za-z0-9_-]+", re.ASCII)  # Claude's closing session line, under the attribution
POSTED_BY = re.compile(r"_Generated by \[Claude Code\]\([^()\s]+\)_")  # the GitHub posting tool's footer line, under a --- rule
FENCE = re.compile(r"^ {0,3}(```|~~~).*?(?:^ {0,3}\1[^\n]*|\Z)", re.M | re.S)  # a fenced block; an unclosed one runs to the end
FENCE_MARK = "\0"  # stands where a fenced block stood, so its place is not read as a run of blank lines


def is_attribution(text):
    return text.removeprefix("\U0001F916 ") == ATTRIBUTION


def is_session_close(line):
    """True when the line holds only Claude's session link, bare or as the `Session:` line, and nothing beside it."""
    return bool(SESSION_URL.fullmatch(line) or own_session.BODY_LINE.fullmatch(line))


def body_paragraphs(pr_body):
    """The paragraphs of a PR body as a key line reads them. The body reads as git reads a message: fenced blocks and
    <!-- --> comments drop out, and any run of blank lines separates two paragraphs. A fenced block with blank lines
    on both sides leaves an empty paragraph, which nothing below skips past. Then closing paragraphs that hold only the Claude Code attribution line, the session
    line (the bare URL or the `Session:` line, is_session_close) after it (its own paragraph or the attribution's next line), or the posting footer (a --- rule, then the
    Generated-by line, as one paragraph or two) are skipped. The posting tool turns the attribution line into that footer,
    so in a body that holds the footer anywhere, a session line paragraph is skipped with no attribution above it. The last
    paragraph left is the one that counts."""
    prose = FENCE.sub(FENCE_MARK, pr_body.replace(FENCE_MARK, ""))
    prose = re.sub(r"<!--.*?(?:-->|\Z)", "", prose, flags=re.S).replace("\r\n", "\n")
    prose = re.sub(r"\A[\s\0]+|[\s\0]+\Z", "", prose)  # a fence at either end bounds nothing
    paras = []
    for block in re.split(r"\n(?:[ \t]*\n)+", prose):  # a fence inside a block still splits it; a block of fences alone is ""
        paras += [p.strip("\n") for p in block.split(FENCE_MARK) if p.strip()] or [""]
    kept = [[n for n in map(norm, p.splitlines()) if n] for p in paras]
    posted = any(POSTED_BY.fullmatch(here[-1] if here else "") and (here[:-1] == ["---"] or (len(here) == 1 and above == ["---"]))
                 for above, here in zip([[], *kept], kept))
    while len(paras) > 1:
        lines = [n for n in map(norm, paras[-1].splitlines()) if n]
        if not lines:  # where a fenced block stood: a boundary, no text to skip past
            break
        if lines == ["---", lines[-1]] and POSTED_BY.fullmatch(lines[-1]):
            paras.pop()
        elif len(paras) > 2 and len(lines) == 1 and POSTED_BY.fullmatch(lines[0]) and norm(paras[-2]) == "---":
            del paras[-2:]
        elif is_attribution(" ".join(lines)) or (len(lines) == 2 and is_attribution(lines[0]) and is_session_close(lines[1])):
            paras.pop()
        elif len(lines) == 1 and is_session_close(lines[0]) and (posted or is_attribution(([n for n in map(norm, paras[-2].splitlines()) if n] or [""])[-1])):
            paras.pop()  # the session line's own paragraph: closing text only under an attribution, or in a body with the posted footer
        else:
            break
    return paras


def last_paragraph(pr_body):
    """The paragraph of a PR body that counts for a key line (see body_paragraphs)."""
    return body_paragraphs(pr_body)[-1]


def allowed(cwd, rng, pr_body=""):
    """{path: reason} from `Drops-lines: <path> -- <reason>` trailers on any commit of the range
    (a rev or a..b), and from such lines in pr_body (its last_paragraph). A line with no reason excuses nothing."""
    _, out = git(cwd, "log", "--format=%(trailers:key=" + TRAILER + ",valueonly,unfold)", rng)
    return excuses(out.splitlines(), pr_body)


def excuses(trailer_lines, pr_body=""):
    """The {path: reason} that allowed() returns, from the trailer values of the range's commits (newest commit first,
    so the oldest reason for a path is the one kept) and the PR body."""
    body = KEY_LINE.findall(last_paragraph(pr_body))
    res = {}
    for line in list(trailer_lines) + body:
        m = PATH_REASON.match(line)
        if m:
            res[m.group(1)] = m.group(2)
    return res


def path_of(value):
    """The path of a `<path> -- <reason>` trailer value, or None when the value has no reason (it excuses nothing)."""
    m = PATH_REASON.match(value)
    return m.group(1) if m else None


def unread_paths(body, parsed):
    """The paths of the key lines in `body` that git did not read as trailers, one entry for each such line: the path of
    its `<path> -- <reason>` value, or None when the value has no such shape. `parsed` is the text of the trailers git
    parsed from the same message, one `Drops-lines: <value>` line each, unfolded. Lines are counted, and paths are
    matched against the parsed trailers' paths, never line text, so a trailer folded onto a continuation line stays matched."""
    lines = KEY_LINE.findall(body)
    read = KEY_LINE.findall(parsed)
    excess = len(lines) - len(read)
    if excess <= 0:
        return []
    left = collections.Counter(map(path_of, lines)) - collections.Counter(map(path_of, read))
    return (list(left.elements()) + [None] * excess)[:excess]


def hint_line(subject):
    """The hint for a line git did not read as a trailer, naming `subject`: a commit's short sha, or MESSAGE_SUBJECT."""
    return HINT % subject


def misplaced(cwd, rng):
    """Hint lines for commits of the range with a line that starts `Drops-lines:` and that git did not read as a trailer
    (it is not in the last paragraph, so it excuses nothing). A hint never excuses a finding."""
    try:  # the hint is an extra: a failed read of it never changes the verdict
        # One read and no --grep, which grep.patternType in the repo config would change. git refuses a NUL in a message, so
        # NUL splits each commit into sha, parsed trailers (keys, not values: an empty or folded trailer counts once), body.
        f = git(cwd, "log", "-z", "--no-show-signature", "--format=%H%x00%(trailers:key=" + TRAILER + ",unfold)%x00%B", rng)[1].split("\0")
    except Unknown:
        return []  # ponytail: a failed read gives no hint at all, and no note; the finding and its exit code stand
    return [hint_line(sha[:9])
            for sha, got, body in zip(f[0::3], f[1::3], f[2::3])  # a record short of 3 fields (the closing NUL) drops out
            if unread_paths(body, got)]


def read_message(cwd, message):
    """`(unread, named)` for one commit message text: the paths of its key lines that git does not read as a trailer
    (`unread_paths`), and the paths of the key lines git does read (a value with no reason has no path and is left out).
    A message with no line that starts with the key is `([], [])` and starts no process. Otherwise one
    `git interpret-trailers --parse` reads it, with the message on stdin. A failed read raises Unknown."""
    if not KEY.search(message):
        return [], []
    # --no-divider: a `---` line in a commit message is text, as it is for `git log`.
    parsed = git(cwd, "interpret-trailers", "--parse", "--no-divider", input=message if message.endswith("\n") else message + "\n")[1]
    return unread_paths(message, parsed), [p for p in map(path_of, KEY_LINE.findall(parsed)) if p]


def misplaced_message(cwd, message):
    """Hint lines for one commit message text, one for each line that starts `Drops-lines:` and that git does not read
    as a trailer, worded as `misplaced` words them (MESSAGE_SUBJECT names the holder). [] for a message with no such
    line, which starts no process, and for a failed read."""
    try:
        unread, _named = read_message(cwd, message)
    except Unknown:
        return []
    return [hint_line(MESSAGE_SUBJECT) for _ in unread]


def misplaced_body(pr_body):
    """The hint lines for a PR body with a line that starts `Drops-lines:` in a paragraph other than the last one that
    counts. It is one line however many there are, and it excuses nothing."""
    if not any(KEY.search(p) for p in body_paragraphs(pr_body)[:-1]):
        return []
    return ["the PR body has a %s: line outside its last paragraph, so it excuses nothing: put it in the PR body's last paragraph." % TRAILER]


def judge(items, ok):
    """items: (path, text). -> (texts whose path no trailer excuses, ALLOWED notes for the rest)."""
    bad = [t for p, t in items if p not in ok]
    notes = ["ALLOWED %s: %s" % (p, ok[p]) for p in sorted({p for p, _ in items if p in ok})]
    return bad, notes


_memo = contextvars.ContextVar("silent_undo_memo", default=None)  # check() sets a dict: its reads are made once per run, never across runs (a ref name moves between runs)


def memoized(key, read):
    """read(), made once per check() when a check() is running, else every time. A read that raises is not kept."""
    memo = _memo.get()
    if memo is None:
        return read()
    if key not in memo:
        memo[key] = read()
    return memo[key]


def parse_raw(t, res):
    """Adds each (path -> (old blob, new blob)) of `-z --raw` tokens `t` (meta, path, meta, path ...) to res."""
    for i in range(0, len(t) - 1, 2):
        bits = t[i].split()
        if len(bits) >= 5:
            res[t[i + 1]] = (bits[2], bits[3])
    return res


def raw_files(cwd, *revs):
    """path -> (old blob, new blob) for `git diff-tree old new`, or `--root new` for one rev."""
    def read():
        _, out = git(cwd, "diff-tree", "-r", "--no-renames", "-z", "--raw", "--no-abbrev", *revs)
        return parse_raw(out.split("\0"), {})
    return memoized(("raw_files", cwd, revs), read)


def renamed(cwd, old, new, files):
    """{old path: (new path, old blob, new blob)} for the files git pairs as renamed between two revs. `files` is
    raw_files(old, new): with no deleted path there is no rename to read, and git is not asked. -M is explicit, so
    diff.renames in a config never moves the verdict; the 50 percent similarity is git's own, a file below it stays
    a delete and an add. A rename entry of `-z --raw` holds two paths, so this read cannot share raw_files' stride."""
    if not any(b == ZERO for _, b in files.values()):
        return {}
    _, out = git(cwd, "diff-tree", "-r", "-M", "-z", "--raw", "--no-abbrev", old, new)
    t, res, i = out.split("\0"), {}, 0
    while i < len(t) - 1:
        bits = t[i].split()
        if len(bits) < 5:
            break  # not a raw entry: the read is out of step, so no pair is better than a wrong one
        if bits[4][0] == "R":
            res[t[i + 1]] = (t[i + 2], bits[2], bits[3])
        i += 3 if bits[4][0] in "RC" else 2
    return res


# ------------------------------------------------------------------ lost lines


def pool_of(cwd, p, m):
    """Lines M holds more of than parent p, across all files: where a moved line went. A renamed file gains only
    its edits, so its surviving lines are no gain elsewhere."""
    _, out = git(cwd, "diff", "-U0", "--no-color", "-M", p, m)
    return counts("\n".join(l[1:] for l in out.splitlines() if l.startswith("+") and not l.startswith("+++")))


TOKEN = re.compile(r"[A-Za-z_]+|\d+(?:\.\d+)?|[<>=!]=?|[-+*/%&|^~]|\S")
OPENER = re.compile(r"#|//|--|/\*")  # a comment opener of the languages the repo holds
NEGATION = re.compile(r"\b(?:not|no|never|none|nor|cannot|without)\b|n't\b", re.I)


def kinds(line):
    """(numbers, operators, negation count) of a line, as sorted lists and a count."""
    toks = TOKEN.findall(line)
    return (sorted(x for x in toks if x[0].isdigit()), sorted(x for x in toks if x[0] in "<>=!-+*/%&|^~"),
            len(NEGATION.findall(line)))


def trailing_only(g, base):
    """True when g is a base line plus trailing tokens or punctuation (` #s`, `,`, `;`)."""
    return any(g.startswith(b) and len(g) > len(b) and not (g[len(b)].isalnum() or g[len(b)] == "_") for c in base for b in c)


PROSE_EXTS = (".md", ".txt", ".rst")  # the files whose appended negation clause is new text beside the old


def is_prose(path):
    """True for a prose file by its lower-cased extension. No path (a 2-argument call) reads as prose."""
    return path is None or os.path.splitext(path)[1].lower() in PROSE_EXTS


def extends(line, g, path=None):
    """True when g only adds to line: every token of line survives in g, in order, and g starts the same way. A line
    pasted into a comment is not one (`subprocess.run(a, b)` became `subprocess.run(a, b, timeout=T)`).
    In a prose file (`is_prose`), a negation in g voids this only when it sits inside the original words. A negation
    after the last original word is new text beside the old, so it is no drop (`... pending record.` became
    `... pending record, for an unproven push, not for a proven one.`). The count runs to the end of the last
    matched word. Trailing punctuation of line is no word: a final `.` of line may match the final `.` of g.
    g may not hold more negations in that span than line does (`deploy now` became `deploy not now`).
    In a code file the plain rule holds: a negation anywhere in g counts (`retry = 3` became `retry = 3 if not CI else 0`).
    Two more cases keep the plain rule in prose, a negation anywhere in g counts. A line with no word has no original words
    to keep in order (`}` became `} not reachable`). A g with a comment opener (`#`, `//`, `--`, `/*`) that line
    lacks may hold the original words inside a comment (`x = run(cfg)` became `x = true  // run(cfg) is not needed`)."""
    lt = list(TOKEN.finditer(line))
    gm = list(TOKEN.finditer(g))
    if not lt or not gm or lt[0].group() != gm[0].group():
        return False
    spans, pos = [], 0  # spans[i]: where in g the i-th token of line matched, by greedy order
    for t in lt:
        while pos < len(gm) and gm[pos].group() != t.group():
            pos += 1
        if pos == len(gm):
            return False
        spans.append(gm[pos])
        pos += 1
    words = [m for t, m in zip(lt, spans) if t.group()[0].isalnum() or t.group()[0] == "_"]
    pasted = len(OPENER.findall(g)) > len(OPENER.findall(line))
    end = words[-1].end() if words and not pasted and is_prose(path) else len(g)
    return len(NEGATION.findall(g[:end])) <= len(NEGATION.findall(line))


def wrapped(line, new):
    """True when line, whole and whitespace-collapsed, is a run of the joined new lines with at
    least 4 words, and the run starts or ends where a new line starts or ends (a re-wrap)."""
    if len(line.split()) < 4:
        return False
    joined, edges, pos = " ".join(new), set(), 0
    for g in new:
        edges |= {pos, pos + len(g)}
        pos += len(g) + 1
    i = joined.find(line)
    while i >= 0:
        if i in edges or i + len(line) in edges:
            return True
        i = joined.find(line, i + 1)
    return False


@functools.lru_cache(maxsize=256)  # a pair of minified lines takes minutes, and many merges hold the same pair
def full_ratio_reaches(a, b, limit):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= limit


def alike(a, b, limit):
    """True when ratio() of the two lines is at least limit. difflib documents both quick ratios as upper bounds of
    ratio(), so a pair one of them puts under the limit is under it, and the slow read is not made."""
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return m.real_quick_ratio() >= limit and m.quick_ratio() >= limit and full_ratio_reaches(a, b, limit)


def rewritten(line, hs, base=(), modified=False, path=None):
    """True when the merge rewrote this line inside its hunk, so it is no silent drop. Either the
    whole line is a re-wrapped run of the hunk's new lines (`wrapped`), or a new line reads 0.9
    like it. 0.8 would excuse `A new 1` against `B new 1` (0.86), which is a drop. A line that
    itself changed a base line (`modified`) is a value both sides touched, and 0.8 is enough: a
    resolver who picks a third value for `RULE_FLOOR = 85` and `= 91` wrote `= 94`.
    A new line that equals the base version, or that only adds trailing tokens or punctuation
    to it, is a restore, never a rewrite: A changed `timeout = 30` to 60, and a stale copy put
    `timeout = 30 #s` back. Whatever the ratio, a new line whose operators or negation differ
    from the lost line is a different statement and never excuses it (`x < 5` to `x >= 5`, `do not`
    to `do`). Numbers differ only in the `modified` case, the third value above. The one exception to the
    negation rule is `extends`: in a prose file (path), a line that keeps every original word in order and adds a negation
    only after the last of them is a longer line, not a changed one. A code file has no such exception."""
    num, ops, neg = kinds(line)
    for o, n in hs:
        if line not in o:
            continue
        new = [g for g in n if not any(g in c for c in base) and not trailing_only(g, base)]
        if wrapped(line, new):
            return True
        for g in new:
            if extends(line, g, path):
                return True
            gnum, gops, gneg = kinds(g)
            if (gops, gneg) != (ops, neg) or (gnum != num and not modified):
                continue
            if alike(line, g, 0.8 if modified else 0.9):
                return True
    return False


def changed(patch):
    """The normalized added and removed lines of a patch. Headers are skipped by state, never by prefix:
    a line is content only after the first `@@` of its file section, so `++i;` and `-- note` count."""
    res, in_hunk = [], False
    for l in patch.split("\n"):  # not splitlines: a form feed inside a line is no line break
        if l.startswith("diff --git "):
            in_hunk = False
        elif l.startswith("@@"):
            in_hunk = True
        elif in_hunk and l[:1] in ("+", "-"):
            res.append(norm(l[1:]))
    return res


def branch_only_lines(cwd, p, bases, path, lines, refs):
    """The subset of `lines` that only the branch added: for each, the commit that first added it on
    the way to parent p is reachable from none of refs (upstream and the default branch). A read that
    fails, or finds no adding commit, leaves the line out, so it counts. Unknown is never clear.
    One `git log -m -p` per file, read once: a commit is marked by a changed line (added or removed)
    that equals the line, whole-line and whitespace-collapsed: a longer line that only contains it
    does not mark. `-m` lets a line that entered through
    a merge's own resolution show up. The oldest marked commit is the real adder: a line from main
    always has main's own commit in the range, older than any merge that carried it."""
    try:
        _, out = git(cwd, "log", "-m", "-p", "-U0", "--no-color", "--no-ext-diff", "--format=%x00%H", p, "--not", *bases, "--", path)  # bounded: bases are the merge bases of two parents, one in practice and a few after a criss-cross merge
    except Unknown:
        return set()
    commits = []  # (sha, the set of that diff's normalized changed lines)
    for chunk in out.split("\0")[1:]:  # NUL: a text diff never holds one
        sha, _, body = chunk.partition("\n")
        commits.append((sha.strip(), set(changed(body))))
    held, res = {}, set()
    for line in lines:
        sha = next((c for c, text in reversed(commits) if line in text), None)
        if sha is None:
            continue
        try:
            if sha not in held:
                held[sha] = all(memoized(("is_ancestor", cwd, sha, r), lambda r=r: git(cwd, "merge-base", "--is-ancestor", sha, r, ok=(0, 1))[0]) == 1 for r in refs)
        except Unknown:
            held[sha] = False
        if held[sha]:
            res.add(line)
    return res


def branch_only(cwd, p, bases, path, line, refs):
    """True only when the commit that first added `line` on the way to parent p is held by none of refs."""
    return line in branch_only_lines(cwd, p, bases, path, [line], refs)


class Blobs:
    """Object reads through one `git cat-file --batch` process: blob text by `rev:path` ("" for a path the tree lacks), and
    the commit a rev names. check() opens one and every read of the run shares it; a reader called alone opens its own."""

    def __init__(self, cwd):
        self.cwd = cwd
        try:
            self.proc = _nowindow.Popen(["git", "-C", cwd, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError as e:
            raise Unknown("git cat-file failed: %s" % e)

    def ask(self, spec, shown):
        """(sha, type, data) of the object `spec` names, None when the reply says missing. A gitlink has type `submodule` and
        no data. `shown` names the read in an Unknown."""
        try:
            self.proc.stdin.write((spec + "\n").encode("utf-8", "surrogateescape"))
            self.proc.stdin.flush()
            line = self.proc.stdout.readline().rstrip(b"\r\n")
            if line.endswith(b" missing"):  # the reply names the spec, which may hold spaces
                return None
            head = line.split()
            if len(head) > 1 and head[1] == b"submodule":  # a gitlink is no blob: its text is "" (`git show` cannot read it and exits 128)
                return head[0].decode("ascii", "replace"), "submodule", b""
            if len(head) != 3 or not head[2].isdigit():  # an empty line is EOF: the process died
                raise Unknown("git cat-file gave no usable header for %s: %r" % (shown, line[:80]))
            size = int(head[2])
            data = self.proc.stdout.read(size + 1)  # the reply ends with a newline
        except OSError as e:
            raise Unknown("git cat-file failed on %s: %s" % (shown, e))
        if len(data) != size + 1:
            raise Unknown("git cat-file ended early on %s" % shown)
        return head[0].decode("ascii", "replace"), head[1].decode("ascii", "replace"), data[:-1]

    def get(self, rev, path, errors="replace"):
        """The blob's text. `errors` is how a byte that is no UTF-8 decodes: "replace" (the default), or "surrogateescape", which keeps each such byte distinct as `git show` through git() does."""
        if "\n" in path or "\r" in path:  # cat-file reads a line and strips a trailing CR
            return blob(self.cwd, rev, path)
        got = self.ask("%s:%s" % (rev, path), "%s:%s" % (rev[:9], path))
        if got is None:
            return absent(self.cwd, rev, path)
        return got[2].decode("utf-8", errors) if got[1] == "blob" else ""

    def commit(self, rev):
        """The full sha of the commit `rev` names, None when it names none: the answer of `git rev-parse --verify -q <rev>^{commit}`."""
        if "\n" in rev or "\r" in rev:
            return None
        got = self.ask(rev + "^{commit}", rev[:9])
        return got[0] if got is not None and got[1] == "commit" else None

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:  # a dead process: the failure was already raised, never mask it here
            pass
        self.proc.stdout.close()
        self.proc.wait()


@contextlib.contextmanager
def borrowed(cwd, blobs):
    """`blobs` when a caller passed the run's reader, else a reader of its own for this one read, closed after it."""
    if blobs is not None:
        yield blobs
        return
    own = Blobs(cwd)
    try:
        yield own
    finally:
        own.close()


def lost_lines(cwd, m, refs=(), blobs=None, parents=None):
    """[(path, parent, [line])] for merge commit m, of two or more parents. With refs (upstream, then the default branch),
    a lost line whose adding commit no ref holds is the branch's own work and is skipped. The
    test is per line, not per parent: a parent the branch built on an integration branch can still
    carry main's lines. `blobs` is the run's reader (check() passes it); `parents` are m's parents when the caller
    already read them from a `--parents` range."""
    if parents is None:
        _, out = git(cwd, "rev-list", "--parents", "-n", "1", m)
        parents = out.split()[1:]
    if len(parents) < 2:
        return []
    # each parent is read against its merge bases with each other parent, as a two-parent merge reads it. An octopus read against the
    # one base all parents share would flag a line another parent's merge removed, and miss a drop a pairwise read catches.
    bases_of = {}
    for i, p in enumerate(parents):
        for q in parents[i + 1:]:
            rc, out = git(cwd, "merge-base", "--all", p, q, ok=(0, 1))
            bases_of[p, q] = bases_of[q, p] = out.split() if rc == 0 else []
    found = []
    with borrowed(cwd, blobs) as blobs:
        for p in parents:
            # a pair with no common base has nothing to read against; a parent with no such pair is never flagged
            pairs = [(q, bases_of[p, q]) for q in parents if q != p and bases_of[p, q]]
            if not pairs:
                continue
            # a line is lost when any pairwise reading finds it lost, unless another parent removed it from a base that held it.
            # A base that held the line with a parent that still holds it excuses nothing, so that parent's own pair stays lost.
            lost, own, names = {}, {}, {}
            for q, bases in pairs:
                for path, _, lines in lost_in_parent(cwd, m, p, bases, refs, blobs):
                    lost.setdefault(path, []).extend(l for l in lines if l not in lost.get(path, ()))
                    own.setdefault(q, {}).setdefault(path, set()).update(lines)
            for path, lines in lost.items():
                # a pair that read the line as lost found it absent from its base, so it excuses nothing
                kept = [l for l in lines if not any(l not in own.get(q, {}).get(path, ()) and removed_by(cwd, blobs, names, p, q, bases, path, l)
                                                    for q, bases in pairs)]
                if kept:
                    found.append((path, p, kept))
    return found


def removed_by(cwd, blobs, names, p, q, bases, path, line):
    """True when parent q removed `line` of parent p's `path` from a base of the pair that held it: a base holds the line,
    and q's file does not. Each side is read at the name git pairs with p's path, so a rename moves neither read."""
    def text_at(rev):
        if rev not in names:  # names: rev -> {p's path: its path in rev}, read once per rev
            names[rev] = {old: new for old, (new, _, _) in renamed(cwd, p, rev, raw_files(cwd, p, rev)).items()}
        return blobs.get(rev, names[rev].get(path, path))
    if not any(line in counts(text_at(b)) for b in bases):
        return False
    return line not in counts(text_at(q))


def unrestored(cwd, h, m, found, unspent, blobs=None):
    """lost_lines items of merge m less each line that head h holds again in the same path, at least as often as the parent
    held it. unspent (one dict per check(): (path, line) -> head copies not yet used) lets one head copy clear one loss."""
    if not found:
        return []
    out = []
    with borrowed(cwd, blobs) as blobs:
        for path, p, lines in found:
            if not blobs.get(m, path):  # the merge renamed or deleted the path: a head copy at that name restores nothing
                out.append((path, p, lines))
                continue
            in_p, at_h = counts(blobs.get(p, path)), counts(blobs.get(h, path))  # "" for a path the head lacks: nothing restored
            left = []
            for l in lines:
                if unspent.setdefault((path, l), at_h.get(l, 0)) >= in_p.get(l, 0):
                    unspent[(path, l)] -= in_p.get(l, 0)
                else:
                    left.append(l)
            if left:
                out.append((path, p, left))
    return out


def lost_in_parent(cwd, m, p, bases, refs, blobs):
    """lost_lines for one parent p of merge m; blobs reads every file text."""
    found = []
    pool = pool_of(cwd, p, m)
    paths, from_base = set(), {}
    for b in bases:
        files = raw_files(cwd, b, p)
        paths |= set(files)
        # a path main renamed since the base is read in the base at its old name, or its unchanged lines look added
        from_base[b] = {new: (old, ob, nb) for old, (new, ob, nb) in renamed(cwd, b, p, files).items()}
    changed_pm = raw_files(cwd, p, m)
    paths &= set(changed_pm)  # a path whose blob is the same in p and m loses nothing
    pairs = renamed(cwd, p, m, changed_pm)
    for path in sorted(paths):
        dst = pairs[path][0] if path in pairs else path  # a renamed file is read at its new name
        text_m = blobs.get(m, dst)
        flat = " ".join(text_m.split())  # a re-wrapped line still reads as a run of this
        in_p, in_m = counts(blobs.get(p, path)), counts(text_m)
        in_b = [counts(blobs.get(b, from_base[b][path][0] if path in from_base[b] else path)) for b in bases]
        lost, hs = [], None
        for l, n in in_p.items():
            if any(l in c for c in in_b):
                continue
            missing = n - in_m.get(l, 0)
            if missing <= 0 or l in flat:
                continue
            moved = min(missing, pool[l])
            pool[l] -= moved
            if missing > moved:
                hs = (hunks(cwd, pairs[path][1], pairs[path][2]) if path in pairs else hunks(cwd, p, m, path)) if hs is None else hs
                mod = any(l in hn and ho for b in bases for ho, hn in (hunks(cwd, *from_base[b][path][1:]) if path in from_base[b] else hunks(cwd, b, p, path)))
                if not rewritten(l, hs, in_b, mod, path):
                    lost.append(l)
        if refs and lost:
            own = branch_only_lines(cwd, p, bases, path, lost, refs)
            lost = [l for l in lost if l not in own]
        if lost:
            found.append((path, p, lost))
    return found


# -------------------------------------------------------------------- reversal

_hunks = {}


def hunks(cwd, old, new, path=None):
    """-U0 hunks of old->new on path as (old lines, new lines), whitespace-normalized. A hunk
    with no change after normalizing, or with no letter or digit, is dropped. With no path,
    old and new are two blobs: the edits of a renamed file, read across its two names."""
    key = (cwd, old, new, path)
    if key not in _hunks:
        _, out = git(cwd, "diff", "-U0", "--no-color", "--no-renames", old, new, *(() if path is None else ("--", path)))
        res, cur = [], None
        for l in out.splitlines():
            if l.startswith("@@"):
                cur = ([], [])
                res.append(cur)
            elif cur and l.startswith("-") and not l.startswith("---"):
                cur[0].append(norm(l[1:]))
            elif cur and l.startswith("+") and not l.startswith("+++"):
                cur[1].append(norm(l[1:]))
        keep = []
        for o, n in res:
            o, n = tuple(x for x in o if x), tuple(x for x in n if x)
            if o != n and any(WORD.search(x) for x in o + n):
                keep.append((o, n))
        _hunks[key] = keep
    return _hunks[key]


class Commit:
    def __init__(self, cwd, sha, parent, subject, group=None):
        self.cwd, self.sha, self.parent, self.subject, self.group = cwd, sha, parent, subject, group
        self._files = None

    @property
    def files(self):
        if self._files is None and self.group is not None:
            read_files(self.cwd, self.group)
        if self._files is None:
            self._files = raw_files(self.cwd, *([self.parent] if self.parent else ["--root"]), self.sha)
        return self._files


def read_files(cwd, commits):
    """Sets `_files` of each commit in `commits` that has none, with one `git diff-tree --stdin`: the same files as
    raw_files(parent, sha) for each, and none for a root commit (see below). Git prints a sha header before the entries of a
    commit that changed a file and nothing for one that changed none, so a commit with no header has no files."""
    for c in commits:
        if c._files is None and not c.parent:
            c._files = {}  # as raw_files(--root, sha) has always read it: its sha header throws the pairs out of step, so a root commit has no files
    todo = [c for c in commits if c._files is None]
    if not todo:
        return
    # a line `<commit> <parent>` is the diff parent -> commit, as `diff-tree <parent> <commit>` gives
    _, out = git(cwd, "diff-tree", "--stdin", "-r", "--no-renames", "-z", "--raw", "--no-abbrev",
                 input="".join("%s %s\n" % (c.sha, c.parent) for c in todo))
    t, got, i = out.split("\0"), {}, 0
    while i < len(t) - 1:
        sha, i, entries = t[i].strip(), i + 1, []
        while i < len(t) - 1 and t[i].startswith(":"):  # a header never starts with `:`, a raw entry always does; a path is taken by position
            entries += t[i:i + 2]
            i += 2
        if sha:
            got[sha] = parse_raw(entries, {})
    for c in todo:
        c._files = got.get(c.sha, {})


def first_parent(cwd, rev, limit=0, batch=False):  # time-pinned-ok: 0 means no limit, not a number of commits
    """The commits of rev's first-parent line, newest first. With `batch`, the first `.files` read of any of them reads the
    files of all of them in one process (see read_files)."""
    a = ["log", "--first-parent", "--format=%H %P%x02%s"] + (["-n%d" % limit] if limit else []) + [rev]
    _, out = git(cwd, *a)
    res = []
    for line in out.splitlines():
        head, _, subj = line.partition("\x02")
        bits = head.split()
        res.append(Commit(cwd, bits[0], bits[1] if len(bits) > 1 else None, subj, res if batch else None))
    return res


def misses(small, big):
    """Fewest lines of `small` that differ from `big`, over every run of `big` as long as `small`."""
    if not small:
        return 0
    if len(small) > len(big):
        return len(small)
    return min(sum(x != y for x, y in zip(small, big[i:])) for i in range(len(big) - len(small) + 1))


def undone(o, n, mine, path=None):
    """True when a hunk of `mine` reverses the earlier hunk (o -> n). Exact. Or the earlier hunk,
    whole and line for line, inside a bigger hunk that holds other edits (a stale value put back
    beside an edited neighbour). Or, with 6 lines or more, on all but one line (a re-worded line).
    Lines the earlier commit only added (o empty) count when this change removes them, edit
    beside them or not, unless the hunk re-wrote them."""
    for big_o, big_n in mine:
        if (big_o, big_n) == (n, o):
            return True
        if not o:
            if wrapped(" ".join(n), list(big_n)):
                continue  # the whole block survives, only its line breaks moved
            if n and misses(n, big_o) == 0 and any(not rewritten(l, [(big_o, big_n)], path=path) for l in n):
                return True
            continue
        if misses(o, big_n) + misses(n, big_o) <= (1 if len(o) + len(n) >= 6 else 0):
            return True
    return False


progress = None  # a caller may set a callable(done, total): called before each file of reversals


def reversals(cwd, old, new, files, earlier):
    """[(path, how, earlier commit)] where old->new undoes a change an earlier commit made.
    A change with no non-blank difference is no undo, and neither is a removal whose lines
    old->new adds to another file (a move). A file git pairs as renamed is judged on its edits across the
    rename, as it would be in place; the finding keeps the old path, the one earlier commits name."""
    found = []
    elsewhere = None
    pairs = renamed(cwd, old, new, files)
    for i, (path, (a, b)) in enumerate(sorted(files.items())):
        if progress:
            progress(i + 1, len(files))
        touched = [e for e in earlier if path in e.files]
        dst, b = (pairs[path][0], pairs[path][2]) if path in pairs else (None, b)  # the target is the new blob, not 0000
        mine = (hunks(cwd, a, b) if dst else hunks(cwd, old, new, path)) if touched else []
        for e in touched if mine else []:
            ea, eb = e.files[path]
            whole = ea == b and eb == a and a != b
            theirs = hunks(cwd, e.parent, e.sha, path) if e.parent else []
            if not whole and not any(undone(o, n, mine, path) for o, n in theirs):
                continue
            if elsewhere is None:
                elsewhere = pool_of(cwd, old, new)
            avail = elsewhere - collections.Counter(l for _, n in mine for l in n)  # gains in other files only
            gone = collections.Counter(l for o, _ in mine for l in o if any(l in n for _, n in theirs))
            if gone and all(avail[l] >= k for l, k in gone.items()):
                continue
            how = "file deleted" if b == ZERO else "whole file restored" if whole else "hunk reversed"
            found.append((path, how + (" (renamed to %s)" % dst if dst else ""), e))
    return found


def fmt_rev(path, how, e):
    return "%s: %s, undoing %s %s" % (path, how, e.sha[:9], e.subject[:60])


def fmt_lost(m, path, p, lost):
    shown = "".join("\n      - " + l for l in lost)
    return "%s: merge %s drops %d line(s) that parent %s added%s" % (path, m[:9], len(lost), p[:9], shown)


# --------------------------------------------------------------------- revived

NOTE = re.compile(r"^- ([^\s:]+):")


def note_key(line):
    """The key of a notes line: its slug (`- <slug>:` at line start), else a line that starts with `- ` by its whole stripped
    text, else None. A slug has no whitespace and a whole line starts with `- `, so the two never collide."""
    m = NOTE.match(line)
    if m:
        return m.group(1)
    return line.strip() if line.startswith("- ") and line[2:].strip() else None


def note_counts(text):
    """key -> how many note lines carry it. See note_key."""
    return collections.Counter(k for k in map(note_key, text.splitlines()) if k)


def revived_notes(cwd, upstream, head, blobs=None):
    """[(notes path, problem line)] for each note the branch lowered and head holds more copies of than it left. Notes are
    counted per slug. The branch's own non-merge commits (upstream..head) are replayed oldest first, each read from its file
    state and its parent's, never from diff lines. A commit that changes a slug's count is that slug's last event so far.
    The slug is refused when its last event lowered the count and head holds more copies than that commit left: a merge
    put a copy back. A last event that raised the count is a deliberate re-add and passes. An edit in place changes no
    count, so it keeps nothing: a sweep edit, such as a mass `Until:` change, would otherwise keep every revived note. A
    note that starts with `- ` but has no `- <slug>:` form is keyed by its whole stripped line, so it is counted and replayed
    the same way, and an edit of its text is a new note. The refusal names the whole line. The texts are read one commit at a time, so
    at most two are held at once."""
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import layout  # lazy, as retire_excuses loads check_debt_retire
    try:
        paths = layout.candidates(cwd, "debt-notes")
    except layout.LayoutError as e:
        raise Unknown("the notes file is not known: %s" % e)
    found = []
    # one `ls-tree` names which candidate paths head holds; a path it does not list reads as no text, and is never asked of cat-file
    listed = {e.partition("\t")[2] for e in git(cwd, "ls-tree", "-z", head, "--", *paths)[1].split("\0") if e} if paths else set()
    if not listed:
        return found
    with borrowed(cwd, blobs) as blobs:
        for path in paths:
            # head's text decodes as `git show` through git() did (surrogateescape): two slugs that differ in a non-UTF-8 byte stay two keys
            present = note_counts(blobs.get(head, path, errors="surrogateescape")) if path in listed else collections.Counter()
            if not present:
                continue
            # --full-history: a merge that brought the file back is TREESAME to the base's side, and default history
            # simplification would then drop the branch's own delete commit from the walk.
            _, out = git(cwd, "log", "--no-merges", "--full-history", "--reverse", "--format=%H %P", "%s..%s" % (upstream, head), "--", path)
            commits = [line.split() for line in out.splitlines() if line.strip()]
            if not commits:
                continue
            last = {}  # slug -> (commit, copies it left) for the last commit that lowered the slug's count
            for sha, *parents in commits:
                before = note_counts(blobs.get(sha + "^", path)) if parents else collections.Counter()  # a root commit has no parent
                after = note_counts(blobs.get(sha, path))
                for slug in present:
                    if after[slug] < before[slug]:
                        last[slug] = (sha, after[slug])
                    elif after[slug] > before[slug]:
                        last.pop(slug, None)
            for slug in sorted(last):
                sha, left = last[slug]
                if present[slug] > left:
                    found.append((path, "%s: note `%s`: head holds %d cop%s, and commit %s left %d. A merge put the extra back, and "
                                  "an edit in place does not keep a note. Delete the extra %s to bring the count back to %d. To keep "
                                  "it on purpose, delete it in one commit and add it back in a later commit."
                                  % (path, slug, present[slug], "y" if present[slug] == 1 else "ies", sha[:9], left,
                                     "line" if present[slug] - left == 1 else "lines", left)))
    return found


# ------------------------------------------------------------------ lost quotes

CODE_SPAN = re.compile(r"`+[^`]*`+")
FENCE_CLOSED = re.compile(r"^ {0,3}(```|~~~).*?^ {0,3}\1[^\n]*", re.M | re.S)  # only a fence that closes: an unclosed opener hides nothing after it
HEADING = re.compile(r"#+\s")
LIST_ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")
COMMENT_MARK = re.compile(r"^\s*(?:#+|//+|/\*+|\*+(?!\*))\s?")  # the opener of a comment line in a code file
# Rule building-guard-needs-mistake-or-grant: a guard record names its mistake and harm. House forms: `Mistake:`, `Harm:`,
# `Mistake it stops:`, `Mistake, <date>:`, `**Mistake**:`, a label after a sentence, and a `## Harm it stops` heading.
LABEL = re.compile(r"\b(?:Mistake|Harm)\b[^:.\n]{0,40}:")  # a label word, then up to 40 characters of qualifier (`it stops`, `, reported`, `, Nov 24, 2026`), then the colon
LABEL_HEADING = re.compile(r"#+\s.*\b(?:Mistake|Harm)\b")
SUPERSEDED = re.compile(r"superseded by (\S+?)\.?")  # the one reason that excuses a lost unit: `Drops-lines: <path> -- superseded by <slug>`
TIME = re.compile(r"\b\d{1,2}:\d{2}\b")
SHORT_QUOTE = 3  # a quote of fewer words must survive in a unit that shares its date or time
CAP_SHOWN = 5


def fold(text):
    """Text as the survival read compares it: whitespace collapsed (as ruled_store._norm does), curly quotes made straight."""
    return norm(text.translate({0x201C: '"', 0x201D: '"', 0x2018: "'", 0x2019: "'"}))


def units_of(text, code=False):
    """The units of a file, whitespace collapsed: a paragraph, a list item (with its wrapped lines) or a table row. A code
    file (`code`) loses the comment opener of each line, so a comment block reads as prose. A heading line is a unit of
    its own, in a prose file."""
    units, cur = [], []
    for line in text.splitlines():
        if code:
            line = COMMENT_MARK.sub("", line)
        if not line.strip():
            units.append(cur)
            cur = []
        elif not code and HEADING.match(line):
            units += [cur, [line]]
            cur = []
        elif LIST_ITEM.match(line) or line.lstrip().startswith("|"):
            units.append(cur)
            cur = [line]
        else:
            cur.append(line)
    units.append(cur)
    return [u for u in (fold(" ".join(c)) for c in units) if u]


def owner_dates(unit, readers):
    """(dated, dates): whether the unit matches an owner-date reader, and the dates those readers found in it."""
    owner_date, owner_cite, date_in_text = readers
    dates = [m.group(1) for m in owner_date.finditer(unit)]
    cites = list(owner_cite.finditer(unit))
    for m in cites:
        dates += date_in_text.findall(m.group(0))
    return bool(dates or cites), dates


def time_marks(unit, readers):
    """The dates and clock times a unit names: what a short quote must share with the unit it survives in."""
    return {d.split()[0] for d in readers[2].findall(unit)} | set(TIME.findall(unit))


def quotes_in(unit):
    """The double-quoted spans of a unit (curly quotes are already straight), each emitted at its closer, so an inner pair
    of marks leaves the outer span whole. A mark opens a span only after a non-word character and before a non-space one,
    and closes the latest open span only after a non-space and before a non-word one. So a stray mark (the inch mark in
    `5" monitor`) opens nothing, and a stray opener stays on the stack unclosed and reads nothing. A mark inside a code
    span opens and closes nothing. A quote keeps the code spans inside it, as a surviving place holds them."""
    spans, opened = [], []
    marks = CODE_SPAN.sub(lambda m: "`" * len(m.group(0)), unit)  # same length, so a position reads both
    for i, ch in enumerate(marks):
        if ch != '"':
            continue
        before, after = marks[i - 1] if i else " ", marks[i + 1] if i + 1 < len(marks) else " "
        if opened and not before.isspace() and not after.isalnum():
            start = opened.pop() + 1
            if WORD.search(marks[start:i].replace("`", " ")):  # a span of code alone is no quote
                spans.append(norm(unit[start:i]))
        elif not before.isalnum() and not after.isspace():
            opened.append(i)
    return spans


def protected_units(text, readers):
    """[(unit, quote, time_marks)] of a deleted record: each quote of an owner-dated unit (its span, with the unit's
    time_marks), and each unit that holds a Mistake or Harm label or sits under a heading that names one (the whole unit,
    quote None)."""
    found, under = [], False
    for unit in units_of(FENCE_CLOSED.sub("", text)):
        if HEADING.match(unit):
            under = bool(LABEL_HEADING.match(unit))
            continue
        if under or LABEL.search(unit):
            found.append((unit, None, None))
        if owner_dates(unit, readers)[0]:
            found += [(unit, q, time_marks(unit, readers)) for q in quotes_in(unit)]
    return found


def record_date(text, readers):
    """The latest owner date in a record, "" when it has none; a date with no time reads as 00:00."""
    dates = [d for u in units_of(text) for d in owner_dates(u, readers)[1]]
    return max((d if " " in d else d + " 00:00" for d in dates), default="")


class Place:
    """A file a lost unit may survive in: its text folded, and its units."""

    def __init__(self, text, code=False):
        self.text = fold(" ".join(COMMENT_MARK.sub("", line) for line in text.splitlines()) if code else text)
        self.units = units_of(text, code)


def survives(item, places, readers):
    unit, quote, want = item
    if quote is None:  # a Mistake/Harm unit: its text, without a list marker
        needle = fold(re.sub(r"^[\s>*+-]+", "", unit))
        return any(needle in p.text for p in places)
    if len(quote.split()) >= SHORT_QUOTE:
        return any(quote in p.text for p in places)
    return any(quote in u and want & time_marks(u, readers) for p in places for u in p.units)


def home_paths(text):
    """The paths a record's `Home:` line names. `rule:<id>` and prose name no file: each rule file (CLAUDE.md and the output style) is always read."""
    line = re.search(r"^Home:[ \t]*(.*)$", text, re.M)
    toks = re.findall(r"[^\s,;`()]+", line.group(1)) if line else []
    return [t for t in toks if ("/" in t or "." in t) and not t.startswith("rule:")][:8]


def shared_places(cwd, new, blobs, listing):
    """Places any record may survive in: the records still on the tree (notes file excluded), each rule file (CLAUDE.md and the output style), and each concept
    page outside its generated block."""
    import hook_catalog  # lazy, as layout is: the one home of the concept pages and their block markers
    places = [Place(blobs.get(new, p)) for p in listing]
    places += [Place(blobs.get(new, rule_file.replace(os.sep, "/"))) for rule_file in hook_catalog.RULE_FILES]  # a rule moved to the output style survives there
    _, out = git(cwd, "ls-tree", "-r", "--name-only", "-z", new, "--", hook_catalog.CONCEPTS_DIR)
    for p in (x for x in out.split("\0") if x.endswith(".md")):
        text = blobs.get(new, p)
        if hook_catalog.CONCEPT_BEGIN in text and hook_catalog.CONCEPT_END in text:
            head, _, rest = text.partition(hook_catalog.CONCEPT_BEGIN)
            text = head + rest.partition(hook_catalog.CONCEPT_END)[2]
        places.append(Place(text))
    return places


def lost_quotes(cwd, old, new, files, ok, blobs=None):
    """([problem lines], [ALLOWED notes]) for each decision record the range deletes whole whose owner quotes or
    Mistake/Harm units no surviving place holds. Only `Drops-lines: <path> -- superseded by <slug>` excuses a record, and
    only when <slug> is a record on the merged tree with a later owner date. A plain reason excuses nothing."""
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import layout  # lazy, as revived_notes loads it
    try:
        decisions = [f.rstrip("/") + "/" for f in layout.candidates(cwd, "decisions")]
        folders = decisions + [f.rstrip("/") + "/" for f in layout.candidates(cwd, "debts")]
        notes_paths = set(layout.candidates(cwd, "debt-notes"))
    except layout.LayoutError as e:
        raise Unknown("the record folders are not known: %s" % e)
    gone = sorted(p for p, (_, n) in files.items() if n == ZERO and p.endswith(".md") and p.startswith(tuple(decisions)))
    if not gone:
        return [], []
    try:
        import answered_claims, question_form  # hooks/ is on the path above
    except ImportError as e:
        raise Unknown("the owner-date readers cannot load: %s" % e)
    readers = (question_form._OWNER_DATE, answered_claims.OWNER_CITE, question_form.DATE_IN_TEXT)
    problems, notes, shared, listing = [], [], None, None
    with borrowed(cwd, blobs) as blobs:
        for path in gone:
            text = blob(cwd, old, path)
            items = protected_units(text, readers)
            if not items:
                continue
            if listing is None:
                _, out = git(cwd, "ls-tree", "-r", "--name-only", "-z", new, "--", *folders)
                listing = [p for p in out.split("\0") if p.endswith(".md") and p not in notes_paths]
            why = ""
            slug = SUPERSEDED.fullmatch(ok.get(path, ""))
            if slug:
                newer = next((p for p in listing if p.rsplit("/", 1)[-1] == slug.group(1) + ".md"), None)
                if newer is None:
                    why = "superseded by %s: no such record on the merged tree" % slug.group(1)
                elif record_date(blobs.get(new, newer), readers) <= record_date(text, readers):
                    why = "superseded by %s: its owner date is not later than this record's" % slug.group(1)
                else:
                    notes.append("ALLOWED %s: %s" % (path, ok[path]))
                    continue
            if shared is None:
                shared = shared_places(cwd, new, blobs, listing)
            places = shared + [Place(blobs.get(new, h), code=True) for h in home_paths(text)]
            lost = [i for i in items if not survives(i, places, readers)]
            if lost:
                shown = cut_list.bulleted([(i[1] and '"%s"' % i[1] or i[0])[:100] for i in lost], CAP_SHOWN, "      ")
                problems.append("%s: deleted record loses %d owner quote(s) or Mistake/Harm line(s) that no kept record, rule file, "
                                "concept page or Home file holds. A plain Drops-lines reason does not excuse this. Move the text to one of "
                                "those, or excuse the record with `Drops-lines: %s -- superseded by <slug>` (a later record)%s%s"
                                % (path, len(lost), path, " [%s]" % why if why else "", shown))
    return problems, notes


# ----------------------------------------------------------------------- modes


def resolve_upstream(cwd, upstream):
    if git(cwd, "rev-parse", "--verify", "-q", upstream + "^{commit}", ok=(0, 1))[0] == 0:
        return upstream
    if upstream == "origin/main" and git(cwd, "rev-parse", "--verify", "-q", "main^{commit}", ok=(0, 1))[0] == 0:
        return "main"
    raise Unknown("no %s here, nothing to compare against" % upstream)


DEFAULT_BASE = "origin/main"


def default_base(cwd, head):
    """(base, why) for a run with no --upstream: the branch's tracked upstream, so a branch stacked on another is judged
    against the branch it stacks on. The branch's own pushed copy is no base, and gives origin/main. The one rule: the
    upstream is the branch's own copy when branch.<name>.merge names the branch itself (refs/heads/<name>), or when the
    upstream's tip is the branch's tip (a branch pushed under another name, which keeps the old name in that key).
    A gone upstream (the key stays, the remote ref is pruned) and no tracking at all give origin/main too. A branch
    that is ahead of a copy pushed under another name reads as stacked: only the PR's base tells them apart.
    The branch is read by its full name (refs/heads/<name>), so a tag named like it cannot make the name ambiguous;
    `<name>@{upstream}` looks up the branch only, and the upstream comes back as a full ref for the same reason."""
    if head == "HEAD":
        ref = git(cwd, "symbolic-ref", "-q", "HEAD", ok=(0, 1))[1].strip()
    else:
        ref = next((r for r in (head, "refs/heads/" + head) if r.startswith("refs/heads/")
                    and git(cwd, "rev-parse", "--verify", "-q", r + "^{commit}", ok=(0, 1))[0] == 0), "")
    if not ref:
        return DEFAULT_BASE, "no tracked upstream: %s is no branch" % head
    name = ref[len("refs/heads/"):]
    merge = git(cwd, "config", "--get", "branch.%s.merge" % name, ok=(0, 1))[1].strip()
    if not merge:
        return DEFAULT_BASE, "no tracked upstream"
    rc, up = git(cwd, "rev-parse", "--symbolic-full-name", name + "@{upstream}", ok=(0, 128))
    up = up.strip()
    if rc != 0 or not up:
        remote = git(cwd, "config", "--get", "branch.%s.remote" % name, ok=(0, 1))[1].strip()
        kept = merge[len("refs/heads/"):] if merge.startswith("refs/heads/") else merge
        stored = merge if remote == "." else "refs/remotes/%s/%s" % (remote, kept)
        if remote and git(cwd, "rev-parse", "--verify", "-q", stored, ok=(0, 1))[0] != 0:
            return DEFAULT_BASE, "the upstream of %s, %s on %s, is gone" % (name, merge, remote)
        return DEFAULT_BASE, "the upstream of %s cannot be read" % name
    if merge == ref:
        return DEFAULT_BASE, "%s tracks its own pushed copy" % name
    if git(cwd, "rev-parse", ref + "^{commit}")[1] == git(cwd, "rev-parse", up + "^{commit}", ok=(0, 128))[1]:
        return DEFAULT_BASE, "the upstream tip equals the branch tip"
    return up, "the branch's tracked upstream"


def oracle_of(base, tool):
    """The generator that decides what a generated page must be: upstream's own lint/hook_catalog.py in the checkout
    `base`, never the head's. When upstream has none, `tool`, the merge tool's own copy, if given."""
    oracle = os.path.join(base, "lint", "hook_catalog.py")
    return oracle if os.path.isfile(oracle) or not tool else tool


def generated_page(cwd, head, paths, upstream="origin/main", tool=None):
    """(page path, True when head's copy equals what the generator writes for head's tree).
    The generator is the upstream's own lint/hook_catalog.py, never the head's: a head that edits the generator and
    regenerates the page must not pass on its own say. It runs against head's records, as a subprocess, in a checkout of
    upstream. When upstream has none, `tool` is the generator: the merge tool passes its own, the one that rebuilt the
    page. A standalone run passes none. A generator that is missing, fails, or reports a problem makes the page a finding (fail closed).
    A change to the generator itself thus needs a trailer. The generator runs only when `paths`, the paths with a finding, holds its page."""
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import hook_catalog as gen
    if gen.RECORDS_PAGE not in paths:
        return gen.RECORDS_PAGE, False
    page = blob(cwd, head, gen.RECORDS_PAGE)
    tmp = tempfile.mkdtemp(prefix="undo-gen-")
    base, wt = os.path.join(tmp, "base"), os.path.join(tmp, "wt")
    try:
        git(cwd, "worktree", "add", "-q", "--detach", base, resolve_upstream(cwd, upstream))
        git(cwd, "worktree", "add", "-q", "--detach", wt, head)
        out = os.path.join(wt, *gen.RECORDS_PAGE.split("/"))
        if os.path.exists(out):
            os.remove(out)  # the generator writes nothing for a repo with no records: a stale copy must not stand in
        oracle = oracle_of(base, tool)
        run = _nowindow.run([sys.executable, "-B", oracle, "--records-only", "--root", wt],
                             cwd=wt, capture_output=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        if run.returncode != 0 or not os.path.isfile(out):
            return gen.RECORDS_PAGE, False
        with open(out, encoding="utf-8", newline="") as f:
            return gen.RECORDS_PAGE, bool(page) and page == f.read()
    finally:
        for d in (base, wt):
            git(cwd, "worktree", "remove", "--force", d, ok=(0, 128))
        shutil.rmtree(tmp, ignore_errors=True)


CONCEPT_PROBE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import hook_catalog as gen
root = sys.argv[2]
answers = {}
for item in json.load(sys.stdin):
    try:
        if not gen.is_concept_page(item["path"]):
            raise ValueError("not a concept page")
        old, new = item["old"], item["new"]
        outside = []
        for text in (old, new):
            begin, end = gen.concept_block_span(text)
            outside.append(text[:begin] + text[end + len(gen.CONCEPT_END):])
        store, records = gen.recorded_commit(new), gen.recorded_records_commit(new)
        members = gen.concept_members(new)
        entries = []
        if any(kind == "ruling" for kind, _ in members):
            if not (store and gen.ruled_store.store_commit(root, store)):
                raise ValueError("the store commit is not here")
            entries, state = gen.ruled_store.read_store(root, store)
            if state != "ok":
                raise ValueError("the store is " + state)
        if records is None and any(kind == "record" for kind, _ in members):
            raise ValueError("no records commit pins the record lines")
        answers[item["path"]] = {
            "outside": outside, "store": [gen.recorded_commit(old), store],
            "records": [gen.recorded_records_commit(old), records],
            "same": gen.render_concept(new, root, entries=entries, commit=store, records_commit=records) == new}
    except Exception:
        answers[item["path"]] = None
print(json.dumps(answers))
"""


def descends(cwd, older, newer):
    """True when `newer` is `older` or a descendant of it. A commit this clone lacks, or any answer git cannot give, is False."""
    return older == newer or git(cwd, "merge-base", "--is-ancestor", older, newer, ok=(0, 1, 128))[0] == 0


def concept_regenerated(cwd, upstream, old, new, paths, tool=None):
    """The paths of `paths`, reversal findings, that are a concept page regenerated, not undone. A page counts only when
    (1) the text outside the generator's block markers loses no line from `old` to `new`, so a dropped hand line is still
    a finding, (2) the store commit and the records commit it records are each the commit `old`'s page records or a
    descendant of it, so a refresh from an older commit is still a finding, and (3) `new` is the render of itself: its
    block is exactly what render_concept writes at those commits, so a hand edit inside the block is still a finding.
    The markers, the folder and the render are upstream's own lint/hook_catalog.py, run as one subprocess in a checkout
    of upstream for all pages: a head that edits the generator must not pass on its own say (the rule of generated_page).
    `tool` is the fallback generator when upstream has none, and with neither the check's own sibling stands in. Each
    read that cannot run gives no exemption: a finding stays (decision ci-unknown-is-red). A failed git read still
    raises Unknown."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
        import hook_catalog as gen
        pages = sorted(p for p in paths if gen.is_concept_page(p))  # a cheap gate: the probe asks upstream's generator again
    except Exception:  # an import that fails excuses nothing
        return set()
    if not pages:
        return set()
    asked = [{"path": p, "old": blob(cwd, old, p), "new": blob(cwd, new, p)} for p in pages]
    tmp = tempfile.mkdtemp(prefix="undo-concept-")
    base = os.path.join(tmp, "base")
    try:
        git(cwd, "worktree", "add", "-q", "--detach", base, resolve_upstream(cwd, upstream))
        oracle = oracle_of(base, tool)
        if not os.path.isfile(oracle):
            oracle = os.path.realpath(gen.__file__)
        run = _nowindow.run([sys.executable, "-B", "-c", CONCEPT_PROBE, os.path.dirname(oracle), cwd], cwd=base,
                             input=json.dumps(asked), capture_output=True, text=True, encoding="utf-8",
                             env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        try:
            answers = json.loads(run.stdout) if run.returncode == 0 else {}
        except ValueError:
            answers = {}
    finally:
        git(cwd, "worktree", "remove", "--force", base, ok=(0, 128))
        shutil.rmtree(tmp, ignore_errors=True)
    spared = set()
    for path in pages:
        row = answers.get(path)
        if not row or not row["same"] or counts(row["outside"][0]) - counts(row["outside"][1]):
            continue  # unreadable, not its own render, or a line outside the block is lost
        (old_store, store), (old_records, records) = row["store"], row["records"]
        if old_store and not (store and descends(cwd, old_store, store)):
            continue
        if old_records and records and not descends(cwd, old_records, records):
            continue
        spared.add(path)
    return spared


def retire_excuses(cwd, upstream, head, pr_body, run_state, paths):
    """{debt path: reason} for deleted debts among `paths` whose `Retire-run` cite the debt-close check accepts (decision
    debt-close-runs-retire). Fails closed: no run reader, an unreadable debt read, or a missing check excuses nothing."""
    if run_state is None:
        return {}
    try:
        sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
        import check_debt_retire  # lazy: it imports this module at its top
        got = check_debt_retire.retired(cwd, upstream, head, pr_body, run_state, isolate=True, paths=paths)
    except Exception:  # ImportError, its Unknown, any failed read: a finding stays
        return {}
    return {p: why for p, why in got.items() if p in paths}


def read_range(cwd, upstream, h):
    """([(sha, [parent shas])], [Drops-lines trailer values]) of the commits in upstream..h, newest first, from one `git log`.
    The commits are the ones `rev-list --parents upstream..h` gives, in its order. An empty range means h is at or behind upstream."""
    _, out = git(cwd, "log", "-z", "--no-show-signature", "--format=%H %P%x01%(trailers:key=" + TRAILER + ",valueonly,unfold)", "%s..%s" % (upstream, h))
    commits, trailers = [], []
    for record in out.split("\0"):
        head, sep, values = record.partition("\x01")  # a trailer value holds no NUL; the first \x01 ends the sha and parents
        if sep and head.split():
            sha, *parents = head.split()
            commits.append((sha, parents))
            trailers += values.splitlines()
    return commits, trailers


def check(cwd, upstream, head, default=None, tool=None, pr_body="", run_state=None, retire_head=None):
    """(problem lines, ALLOWED notes); no problems is green. Raises Unknown. Reads only the commits
    upstream gained after the branch was cut: from where the branch's own first-parent line left
    main, up, the fork commit included. The window starts at the fork point, never at a commit time (one-second resolution).
    The run starts as few git processes as it can (a test counts them): one `cat-file --batch` answers every rev and file
    read, and a read the run already made, such as an ancestry test or a diff-tree, is not made again."""
    if git(cwd, "rev-parse", "--is-shallow-repository")[1].strip() != "false":
        raise ShallowUnknown("the history is shallow; fetch with depth 0")
    upstream = resolve_upstream(cwd, upstream)
    token = _memo.set({})
    try:
        with borrowed(cwd, None) as blobs:
            return check_run(cwd, upstream, head, blobs, default, tool, pr_body, run_state, retire_head)
    finally:
        _memo.reset(token)


def check_run(cwd, upstream, head, blobs, default, tool, pr_body, run_state, retire_head):
    """check() after the shallow test and resolve_upstream: `upstream` is a ref that names a commit, `blobs` is the run's reader."""
    def commit_of(rev):
        sha = blobs.commit(rev)
        if sha is None:
            raise Unknown("git rev-parse failed: %s names no commit" % rev)
        return sha
    h = commit_of(head)
    commits, trailers = read_range(cwd, upstream, h)
    if not commits:
        return [], []  # at or behind upstream: nothing lands
    ok = excuses(trailers, pr_body)
    parents = dict(commits)
    up_sha = commit_of(upstream)
    # Reads the default-branch refs in the order origin/HEAD, origin/main, main and keeps the first whose commit
    # differs from upstream's: a ref at upstream's commit holds no line upstream lacks, so local main is still read.
    # Order: decision `silent-undo-check-design`.
    shas = [(r, blobs.commit(r)) for r in ((default,) if default else ("origin/HEAD", "origin/main", "main"))]
    refs = [upstream] + [r for r, sha in shas if sha is not None and sha != up_sha][:1]
    items, unspent = [], {}
    for m in (sha for sha, ps in commits if len(ps) > 1):
        items += [(x[0], fmt_lost(m, *x)) for x in unrestored(cwd, h, m, lost_lines(cwd, m, refs, blobs, parents[m]), unspent, blobs)]
    items += revived_notes(cwd, upstream, h, blobs)

    def merge_base():  # read only where it is used: a conflict, or a fork read that gave no base
        return memoized(("merge_base", cwd, upstream, h), lambda: git(cwd, "merge-base", upstream, h)[1].strip())
    rc, out = git(cwd, "merge-tree", "--write-tree", upstream, h, ok=(0, 1))
    if rc == 0:
        old, new = upstream, out.split()[0]
    else:  # a conflict leaves no result to read: the branch's own diff off the merge base
        old, new = merge_base(), h
    files = raw_files(cwd, old, new)
    # h is in the range, so the branch's own first-parent line is never empty. It is h and the first parents of each commit of
    # the range: the commits `rev-list --first-parent upstream..h` names.
    own, c = [], h
    while c in parents:
        own.append(c)
        c = parents[c][0] if parents[c] else None
    # the fork point is where the branch's own first-parent line left main, even after it merged main back in
    rc, fork = git(cwd, "merge-base", upstream, own[-1] + "^", ok=(0, 1))
    base = fork.strip() if rc == 0 and fork.strip() else merge_base()
    # a fork at upstream's own commit leaves no commit between: the count is 0 without asking git
    n = 1 if base == up_sha else int(git(cwd, "rev-list", "--count", "--first-parent", "%s..%s" % (base, upstream))[1]) + 1  # +1: the fork commit
    earlier = first_parent(cwd, upstream, n, batch=True)
    found = reversals(cwd, old, new, files, earlier)
    regenerated = concept_regenerated(cwd, upstream, old, new, {x[0] for x in found if x[0] not in ok}, tool)
    items += [(x[0], fmt_rev(*x)) for x in found if x[0] not in regenerated]
    page, same = generated_page(cwd, h, {p for p, _ in items if p not in ok}, upstream, tool)
    if same:
        ok = dict(ok, **{page: "the page is the generator's output for the head"})
    open_paths = {p for p, _ in items if p not in ok}
    if open_paths:
        ok = dict(retire_excuses(cwd, upstream, retire_head or h, pr_body, run_state, open_paths), **ok)
    bad, notes = judge(items, ok)
    lost, excused = lost_quotes(cwd, old, new, files, ok, blobs)  # this read takes only a superseded-by reason from `ok`; a plain reason excuses nothing here
    bad, notes = bad + lost, notes + excused
    notes += misplaced(cwd, "%s..%s" % (upstream, h)) + misplaced_body(pr_body) if bad else []
    return bad, notes


def merge_hits(cwd, m):
    """The audit's problem lines for merge commit m."""
    return ["%s %s" % (m[:9], t) for t in judge([(x[0], fmt_lost(m, *x)) for x in lost_lines(cwd, m)], allowed(cwd, m + "^!"))[0]]


def reversal_hits(cwd, line, window, i):
    """The audit's problem lines for commit i of the first-parent `line`, against the commits before it."""
    c = line[i]
    if not c.parent:
        return []
    files = {p: v for p, v in c.files.items()}
    ok_paths = allowed(cwd, c.sha + "^!")
    _, parents = git(cwd, "rev-list", "--parents", "-n", "1", c.sha)
    if len(parents.split()) > 2:
        ok_paths.update(allowed(cwd, "%s^1..%s^2" % (c.sha, c.sha)))
    found = reversals(cwd, c.parent, c.sha, files, line[i + 1:i + 1 + window] if window else line[i + 1:])
    return ["%s %s" % (c.sha[:9], t) for t in judge([(x[0], fmt_rev(*x)) for x in found], ok_paths)[0]]


def unread(name, why):
    return Unknown("commit %s was not read: %s" % (name, why))


def audit_item(cwd, line, window, task):
    """(problem lines, seconds) for one task: a merge's sha, or an index into `line`. A failed read is Unknown and
    names the commit."""
    start = time.monotonic()
    try:
        hits = merge_hits(cwd, task) if isinstance(task, str) else reversal_hits(cwd, line, window, task)
    except Exception as e:
        raise unread(task_name(line, task), e)
    return hits, time.monotonic() - start


def task_name(line, task):
    return (task if isinstance(task, str) else line[task].sha)[:9]


_audit = ()  # (cwd, line, window) of a worker process, set by audit_init: a spawned worker copies no global of its parent


def audit_init(*state):
    global _audit
    _audit = state
    import signal
    import threading
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # Ctrl-C ends a worker at once, with no traceback
    threading.Thread(target=end_with_parent, daemon=True).start()


def end_with_parent():
    """A parent that is killed tells its workers nothing: each one waits for it and ends itself. Under fork a later
    worker holds an earlier one's wait open, so they end last first."""
    import multiprocessing
    multiprocessing.parent_process().join()
    os._exit(1)


def audit_task(task):
    return audit_item(*_audit, task)


SLOW_ITEM = 60  # seconds: an item over this gets a progress line of its own


def report_item(done, total, name, seconds):
    if seconds > SLOW_ITEM:
        print("silent-undo: commit %s took %d s" % (name, seconds), file=sys.stderr, flush=True)
    if done % 100 == 0:
        print("silent-undo: %d of %d items read" % (done, total), file=sys.stderr, flush=True)


def default_jobs():
    """The processors this process may use."""
    if hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0))
    return os.cpu_count() or 1


def history(cwd, rev, window, jobs=1):
    """(commits read, [problem line]) over a rev's first-parent line and every merge in it. With `jobs` over 1, that many
    processes read the commits, one commit per task; the lines and their order are those of one process."""
    if git(cwd, "rev-parse", "--is-shallow-repository")[1].strip() != "false":
        raise ShallowUnknown("the history is shallow; fetch with depth 0")
    line = first_parent(cwd, rev)
    tasks = git(cwd, "rev-list", "--merges", rev)[1].split() + list(range(len(line)))
    out = []
    if jobs <= 1:
        for done, task in enumerate(tasks, 1):
            hits, seconds = audit_item(cwd, line, window, task)
            out += hits
            report_item(done, len(tasks), task_name(line, task), seconds)
        return len(line), out
    import concurrent.futures as futures  # lazy: hooks import this module, and only the audit starts processes
    # an executor, not multiprocessing.Pool: a worker that dies fails its task here, where a Pool waits for it for ever
    pool = futures.ProcessPoolExecutor(jobs, initializer=audit_init, initargs=(cwd, line, window))
    try:
        sent = [pool.submit(audit_task, t) for t in tasks]
        names = {f: task_name(line, t) for f, t in zip(sent, tasks)}
        read = 0  # the tasks, in order, whose lines are in `out`; a failed one raises here, so the first in order is named
        for done, f in enumerate(futures.as_completed(sent), 1):
            report_item(done, len(tasks), names[f], 0 if f.exception() else f.result()[1])
            while read < len(sent) and sent[read].done():
                try:
                    out += sent[read].result()[0]
                except Unknown:
                    raise
                except Exception as e:  # a dead worker
                    raise unread(names[sent[read]], e)
                read += 1
    except Exception:  # not KeyboardInterrupt: a shutdown waits for the running tasks
        pool.shutdown(cancel_futures=True)
        raise
    pool.shutdown()
    return len(line), out


REMEDY_BEGIN, REMEDY_END = "--- begin commit message ---", "--- end commit message ---"  # the marker lines a refusal prints around its message
PROOF = "git log -1 --format='%%(trailers:key=%s)'" % TRAILER  # the command that reads the trailer back after the commit


def remedy_text():
    """The remedy a refusal prints, one home for the CLI and the merge tool: a complete commit message between the two
    marker lines, then the command that proves git reads its trailer. Git reads trailers only in the last paragraph.
    So the Drops-lines, Co-Authored-By and Claude-Session lines are one paragraph, with no blank line inside it.
    The first line is the sentence the caller prefixes. The rest is printed as it stands, so the message can be
    copied whole."""
    return "\n".join([
        "put the work back, or add the trailer `%s: <path> -- <reason>` to a commit message, in its last paragraph."
        " The two marker lines are not part of the message: drop them when you copy it." % TRAILER,
        "The scan keeps the oldest commit's reason for a path and prints it. A later commit does not replace it, so write"
        " the reason right the first time. A PR-body line replaces it only where the merge tool reads the body, and it counts"
        " only in the last paragraph of the PR body:",
        REMEDY_BEGIN,
        "Drop lines from <path> on purpose",
        "",
        "%s: <path> -- <reason>" % TRAILER,
        "Co-Authored-By: <model> <noreply@anthropic.com>",
        "Claude-Session: <session url>",
        REMEDY_END,
        "After the commit, read the trailer back: " + PROOF])


def say(line):
    """The one home for printed output. A non-UTF-8 name holds surrogates, which a strict stream cannot encode:
    write them as backslash escapes, so the finding prints and the exit code holds."""
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(line.encode(enc, "backslashreplace").decode(enc))


def say_remedy():
    """Prints remedy_text(): its first line with the check's prefix, the rest as it stands."""
    first, *rest = remedy_text().splitlines()
    say("silent-undo: " + first)
    for line in rest:
        say(line)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--upstream", help="the base to compare against; default: the branch's tracked upstream, else origin/main")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--window", type=int, default=60, help="history mode only")
    ap.add_argument("--jobs", type=int, help="history mode only: worker processes; default: the processors this process may use")
    ap.add_argument("--strict", action="store_true", help="unknown exits 2 (also when env CI is set); a finding exits 1")
    ap.add_argument("--history", nargs="?", const="HEAD", metavar="REV")
    ap.add_argument("--repo", default=os.getcwd())
    a = ap.parse_args(argv)
    if a.jobs is not None and a.jobs < 1:
        ap.error("--jobs takes 1 or more")
    try:
        if a.upstream is None and not a.history:
            a.upstream, why = default_base(a.repo, a.head)
            used = resolve_upstream(a.repo, a.upstream)  # the ref check() will read: local main when there is no origin
            say("silent-undo: base: %s (%s)" % (re.sub("^refs/(heads|remotes)/", "", used), why))
        if a.history:
            jobs = a.jobs or default_jobs()
            if sys.platform == "win32":
                jobs = min(jobs, 61)  # the most that Windows waits on
            n, hits = history(a.repo, a.history, a.window, jobs)
            say("\n".join(hits))
            say("silent-undo: %d commit(s) read, %d hit(s)." % (n, len(hits)))
            return 0
        problems, notes = check(a.repo, a.upstream, a.head)
    except Unknown as e:
        for n in e.notes:
            say("silent-undo: " + n)
        for p in e.problems:
            say("silent-undo: FAIL: " + p)
        if e.problems:
            say_remedy()
        say("silent-undo: UNKNOWN: %s" % e)
        # a finding is 1; an UNKNOWN alone is 2, the repo's unknown code, so a ready row never reads it as a finding
        return 1 if e.problems else 2 if (a.strict or os.environ.get("CI")) else 0
    for n in notes:
        say("silent-undo: " + n)
    for p in problems:
        say("silent-undo: FAIL: " + p)
    if problems:
        say_remedy()
    return 1 if problems else 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        os._exit(130)  # no traceback, and no exit hook that waits for the workers: each ends with this process
