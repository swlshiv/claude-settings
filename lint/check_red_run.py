#!/usr/bin/env python3
"""Fails when a commit adds lines to a test path and carries no red-run trailer. Stdlib and git only.

    python3 lint/check_red_run.py [--base <sha>] [--root <dir>]
        # the base is env BASE_SHA when no flag is given; the repo is the current directory unless --root names one

A new test is seen red on the old code before it is trusted (`roles-each-layer-proves-once`). The test-author
records that run as a trailer on the commit that adds the test:

    Red-run: <command> -> <N> failed on <sha>       N is 1 or more, sha is 7 or more hex digits
    Red-run: none: <reason>                         a change that adds no new claim, such as a re-pointed fixture
    Red-run: ci-pending: <file> [<Class or Class.test>]   a red run that CI makes: the `checks` run runs the file at this commit (.github/scripts/pending-red-runs.py,
                                                    decision red-run-trailer-on-test-commits)
    Red-run: ci <run id or url> -> <N> failed on <sha>   on a later commit of the range, which may add no test line: the draft run of the
                                                    pending commit, <sha> that commit's own (7 or more hex digits of it)

A `ci-pending` commit is a valid trailer for the push guard and the commit-time check, which read that a trailer is there. A pending commit that a later
revert line names, where that revert takes the test change back and is not itself reverted, is not judged.

When HEAD's tree holds .github/scripts/pending-red-runs.py, that script proves each pending line in the `checks` run, so the CLI prints one OBSERVE line
for it and wants no `ci` line. Any test file may be named, with case names after a Python file; a word that is no case name is a FAIL. A `ci` line still
resolves a file the long-file table lists, and the line is then not run.

In a repo whose HEAD lacks that script, the CLI fails each
pending commit that no later commit of the range resolves with a `ci` line of N 1 or more that names it, unless every test path it touches is the
same at head as at its parent, or the same as on the base ref. The `ci` line is the ordinary
`Red-run: <command> -> <N> failed on <sha>` line with the run in the command's place, so `RED` already matches it; the new read ties it to the pending commit.
There the CLI also fails a `ci-pending` line whose file the long-file table (.github/scripts/suite-seconds.json at HEAD) does not list; a repo with no readable table judges no file.

The check reads each non-merge commit in <base>..<head> in one `git log --numstat`. <head> is HEAD for the CLI. When
<head>'s tree holds lint/check_red_run.py (this repo), it judges a commit only when that commit's parent tree holds
the file too, so a commit from before the check landed is not judged. In a repo whose <head> lacks the file, it
judges each commit in the range. A revert commit (git's `This reverts commit <sha>.`
line) is not judged: its lines were judged once already. A test path is one that `is_test_rel` in hooks/guard.py
judges (the one home). The CLI reads it from the install of this script, never from the repo it reads. A commit
that only deletes test lines needs no trailer. A merge is not judged; the commits it brings in are.

The guard calls `judge` before a `git push` (`_red_run_found` in hooks/guard_merge.py, rule red-run). It passes the
pushed source ref as <head>, an `exclude` revision (the default base), so the push judges the lane's own commits
only, its own `is_test_rel`, so this file loads no second guard there, and the commits of the same shell call that
have not landed yet (`tip`, `pending`). It reads `REMEDY` for the refusal's text. The same push then reads the Case
trailers (`_case_found` there): `case_findings` judges the commits the push sends, with `only` naming them, and the
refusal reads `CASE_REMEDY`.

Limits: a pure rename of a test file reads as a delete and an add, so it needs `Red-run: none: <reason>`. A
branch that merged a newer main carries main's commits in the range, and the CLI judges each like the rest. The
guard's push check leaves out the commits the default base holds.

Verified line, observe mode (the CLI only): each non-merge, non-revert commit also says how it was verified:

    Verified: <command> -> <verdict>                a command that ran, and its verdict, in free text
    Verified: none: <reason>                        no command ran; the reason is not empty

A commit with no valid Verified line prints `check_red_run: OBSERVE: <sha> <subject>: no valid Verified line`, and the
exit code stays 0: only a Red-run gap sets exit 1. The rollout reads git's trees, never the disk: it judges a commit
only when <head>'s check file holds VERIFIED_ROLLOUT and so does that commit's parent's, so a repo whose check file
lacks the marker (a child repo's installed copy) judges nothing, and a commit from before the marker landed is not
judged. `gaps` and `judge` never read a Verified line, and the push guard reads none. A Verified read that git cannot
finish prints one OBSERVE line and keeps the exit code at what the Red-run read gave. Renaming the check file turns the
Verified read off.

Case trailer (the CLI and the push guard): each non-merge, non-revert commit that adds test lines also says which case it touches:

    Case: extended <path>::<case>                   the case exists in the commit's parent tree (git's tree, never the disk)
    Case: new: none covers <behaviour>              no case covers it; the commit needs a real Red-run, never `Red-run: none`

An extended case that the parent tree lacks, a new case beside `Red-run: none`, and a `Red-run: none` with no Case trailer on a
commit that changes a test path outside `SPEC_DOC_EXTENSIONS` (hooks/guard_paths.py: a Markdown or text file under a test
folder is a test path but holds no case), are FAIL lines that set exit 1. A commit with a real Red-run, or with `Red-run: none`
on document test paths only, and no valid Case trailer prints
`check_red_run: OBSERVE: <sha> <subject>: no valid Case trailer` and fails nothing. The
cite is resolved by `citation_problem(exists_only=True)` in lint/rule_audit.py, the one home of that read. It judges a commit only
when its parent's check file and <head>'s check file both hold CASE_ROLLOUT (the marker, held by that constant's own
definition), so a commit from before the marker landed is not judged, and a repo copy of the check without the marker
judges nothing. `gaps` and `judge` never read a Case trailer.

A later commit of the range corrects a wrong `Case: extended` cite, with no history rewrite:

    Case-fix: <sha> extended <path>::<case>         <sha> names the earlier commit, 7 or more hex digits

One line clears one wrong cite of the named commit: a cite in the same test file as the line's, by a case that commit's
parent tree holds. Each other FAIL stays. A line that names a case that tree lacks, or a commit with no wrong cite of
that file left to correct (one outside the range, or none), is a FAIL on the line's own commit. A revert's lines are not
read. The CLI cannot know what is published, so it takes a line for any earlier commit of the range. The push guard
counts a line only for a commit the push does not send, which the remote holds. A wrong cite that a sent line leaves on
such a commit is a FAIL on that line's commit.

Changed check (the CLI only): each non-merge, non-revert commit that adds, modifies or renames a `lint/check_*.py` file (a
test path, such as `check_x_test.py`, is not a check) passes in one of two ways. Either any non-merge commit of the range
base..head, not only that one, carries a real Red-run line (a red run of 1 or more failures) that names the check's suite as a whole word:

    Red-run: python3 lint/test_<name>.py -> 2 failed on <sha>       <name> is the check's file name, with or without `check_`

or the commit has its own `Red-run: none: <reason>` line (the reason need not name the suite) and its diff to every check file it
changes is comment-only, as `comment_only.comment_only` in lint/comment_only.py reads it (a docstring is code; a path the parent lacks,
such as a rename's new path, is code), or adds only the lines of the UTF-8 switch and removes none (`_switch_lines_only`: the import,
the call, the path line to hooks/, an `import os` or `import sys` for it; shapes from hooks/utf8_streams.py). A `none:` line anywhere
else names no run of the suite.

The suite is `lint/test_<stem>.py` or `lint/test_<stem without check_>.py`, as the commit's own tree holds it (git's tree,
never the disk); naming either one passes when both are there. A check that passes neither way is one FAIL line and sets exit 1. A tree with no suite, or a read git cannot finish, is one OBSERVE line
and sets no exit code. Like the Case read it judges a commit only when its parent's check file and <head>'s check file
both hold CHANGED_CHECK_ROLLOUT (the marker, held by that constant's own definition). `changed_check_gaps` is the one home
of the read. `gaps` and `judge` never read it, so the push guard does not.

Exit 0: clean. Exit 1: a commit is named with its short sha, subject and test path. Exit 2: UNKNOWN, because git
could not read the range or no base was given. Unknown is never 0 here: a green exit on an unread range would hide a gap.
"""
import io
import json
import ntpath
import os
import posixpath
import re
import sys
import tarfile
import tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)

SELF_REL = "lint/check_red_run.py"
RED = re.compile(r"^Red-run: \S.*? -> (\d+) failed on [0-9a-fA-F]{7,64}\s*$")
REVERT = re.compile(r"^This reverts commit ([0-9a-fA-F]{7,64})\.?\s*$", re.MULTILINE)
NONE = re.compile(r"^Red-run: none: \s*\S.*$")
PENDING = re.compile(r"^Red-run: ci-pending: \s*(\S.*)$")  # group 1 is the file, then any case names; the red run is a CI run the push has not made yet (`ci_pending_gaps`)
CASE_WORD = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*")  # a unittest name after the file of a pending line: a class or Class.test
PENDING_SCRIPT_REL = ".github/scripts/pending-red-runs.py"  # a tree that holds it proves pending lines in CI
PENDING_STEP = "Pending red run check"  # the checks.yml step that runs it
CI_RED = re.compile(r"^Red-run: ci \S+ -> (\d+) failed on ([0-9a-fA-F]{7,64})\s*$")  # the line that resolves a pending commit
VERIFIED = re.compile(r"^Verified: \S.*? -> \S.*$")
VERIFIED_NONE = re.compile(r"^Verified: none: \s*\S.*$")
VERIFIED_ROLLOUT = "verified-trailer-rollout-1"  # a check file that holds this string reads Verified lines (git grep of a rev's file)
CASE_ROLLOUT = "case-trailer-rollout-1"  # a check file that holds this string reads Case trailers; its own definition holds the string
CHANGED_CHECK_ROLLOUT = "changed-check-rollout-1"  # a check file that holds this string reads the changed-check suite naming; its own definition holds the string
CHANGED_CHECK = re.compile(r"^lint/(check_[^/]+)\.py$")
CASE_EXTENDED = re.compile(r"^Case: extended (\S+?)::(\S.*?)\s*$")
CASE_NEW = re.compile(r"^Case: new: none covers (\S.*?)\s*$")  # group 1 is <behaviour>: the commit-time search check reads it
CASE_FIX = re.compile(r"^Case-fix: ([0-9a-fA-F]{7,64}) extended (\S+?)::(\S.*?)\s*$")  # group 1 is the sha of the commit it corrects
FIELD = "\x1f"
START = "\x01"  # opens each commit in the log output, so a commit's header and its file rows split apart
MAX_PATHS = 5
# The printed remedy, one line each. The guard's push refusal quotes the first two. It leaves the third out,
# because it names a branch switch, which a refusal never names (rule git-remedy-never-names-target).
REMEDY = (
    "check_red_run: add `Red-run: <command> -> <N> failed on <sha>` (N 1 or more), or "
    "`Red-run: none: <reason>` for a change that adds no new claim, to the commit message.",
    "check_red_run: the last commit: reword it with "
    "`git commit --amend -m <subject> -m \"Red-run: ...\"`, then `git push`.",
    "check_red_run: a flagged commit that is not last, or is already pushed: "
    "`git switch -c <new branch> <sha>^`, `git cherry-pick <sha>`, "
    "`git commit --amend -m <subject> -m \"Red-run: ...\"`, "
    "`git cherry-pick <sha>..<old head>`, `git push -u origin <new branch>`, "
    "then open a replacement PR.",
)
CHANGED_REMEDY = ("check_red_run: a commit that changes lint/check_<name>.py needs a real `Red-run: <command that runs the suite> -> <N> failed on <sha>` "
                  "line, from any commit in the PR, that names its suite (lint/test_<name>.py or lint/test_check_<name>.py), "
                  "or a `Red-run: none: <reason>` line on its own commit when the change touches comments only.")
PENDING_FAIL = "its Red-run is pending a CI run, and no later commit names it"
PENDING_NOT_A_CASE = "its `Red-run: ci-pending` line holds a word after the file that is no case name (a Python class or Class.test)"
PENDING_UNLISTED = "its `Red-run: ci-pending` names a file that the long-file table does not list, so a run of it is no CI-only case: give a real Red-run line"
SUITE_SECONDS_REL = ".github/scripts/suite-seconds.json"   # the long-file table the guard reads (hooks/guard_stream.py SUITE_SECONDS_TAIL)
PENDING_REMEDY = ("check_red_run: a pending commit is resolved once its draft run is red: read that run, then `git commit --allow-empty -m <subject> "
                  "-m \"Red-run: ci <run id> -> <N> failed on <the pending commit's sha>\"` and push.")
CASE_REMEDY = ("check_red_run: a Case trailer names a case that exists in the commit's parent, or a table a loop there registers cases from: "
               "`Case: extended <path>::<case-or-table>`, "
               "or `Case: new: none covers <behaviour>` with a real Red-run line.")
CASE_FIX_REMEDY = ("check_red_run: a wrong `Case: extended` cite of a commit the remote already holds can stay, and a later "
                   "commit correct it, one line per wrong cite: "
                   "`git commit --allow-empty -m <subject> -m \"Case-fix: <sha> extended <path>::<case>\"`, with a case of the "
                   "same test file that the parent of <sha> holds, then `git push`.")


class Unknown(Exception):
    """A git read failed, so the range is not known."""


class Reported(Unknown):
    """A marker read that already failed once in this process and was reported by the read that hit it first."""


def git(root, *args):
    r = _nowindow.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Unknown("git %s failed: %s" % (args[0], r.stderr.strip()))
    return r.stdout


def red_run_lines(message, real_only=False):
    """The valid Red-run trailer lines of the message: a red run of 1 or more failures, or none with a reason
    (`real_only` leaves the none lines out)."""
    found = []
    for line in message.splitlines():
        red = RED.match(line)
        if (red and int(red.group(1)) >= 1) or (not real_only and NONE.match(line.rstrip())):
            found.append(line)
    return found


def has_trailer(message):
    """True when a line of the message is a valid Red-run trailer: a red run of 1 or more failures, none with a reason, or a pending CI run."""
    return bool(red_run_lines(message)) or any(PENDING.match(line.rstrip()) for line in message.splitlines())


def listed_long_files(root, rev="HEAD"):
    """The set of files the long-file table lists at `rev`, or None when the table is not there or cannot be read (a repo with no table judges no file)."""
    try:
        table = json.loads(git(root, "show", "%s:%s" % (rev, SUITE_SECONDS_REL)))
        return {path for path in table["files"] if isinstance(path, str)}
    except (Unknown, ValueError, KeyError, TypeError, AttributeError):
        return None


def ci_resolves(sha, later_messages):
    """True when a message of `later_messages` holds a `ci` line (`CI_RED`) of N 1 or more whose sha is a prefix of `sha`: the run that resolves a pending commit."""
    cited = (CI_RED.match(line) for later in later_messages for line in later.splitlines())
    return any(found and int(found.group(1)) >= 1 and sha.lower().startswith(found.group(2).lower()) for found in cited)


def nets_to_nothing(root, parent, sha, head, base, is_test_rel):
    """True when `sha` touches a test path and every test path it touches is gone: the same at `head` as at `parent`, or the same at
    `head` as on `base`. Trees are compared and no message is read. A git error is False: the commit is judged."""
    def changed(frm, to):
        return set(filter(None, git(root, "diff-tree", "-r", "-z", "--name-only", "--no-renames", frm, to).split("\0")))
    try:
        touched = {path for path in changed(parent, sha) if is_test_rel(path)}
        return bool(touched) and not touched & changed(parent, head) & changed(base, head)
    except (Unknown, OSError):
        return False


def ci_proves(root, head="HEAD"):
    """True when `head`'s tree holds the script that proves a pending line in CI. A git error is False, so the older rule judges."""
    try:
        return _in_tree(root, head, PENDING_SCRIPT_REL)
    except (Unknown, OSError):
        return False


def undone(root, rows, at, base, is_test_rel):
    """True when a later row of `rows` reverts row `at`: its revert line names the commit, its tree takes the test change back
    (`nets_to_nothing` at the revert), and it is not itself undone."""
    sha, parent = rows[at][0], rows[at][1]
    for later in range(at + 1, len(rows)):
        named = REVERT.search(rows[later][3])
        if (named and sha.lower().startswith(named.group(1).lower()) and nets_to_nothing(root, parent, sha, rows[later][0], base, is_test_rel)
                and not undone(root, rows, later, base, is_test_rel)):
            return True
    return False


def _pending_commits(root, rows, base, is_test_rel):
    """(index, row, pending texts) for each commit of `rows` whose pending lines still ask for a red run: no revert, no real red line
    beside them, and not undone by a later revert."""
    for at, row in enumerate(rows):
        _sha, parent, _subject, message, _paths = row
        lines = [line.rstrip() for line in message.splitlines()]
        pending = [found.group(1).strip() for found in map(PENDING.match, lines) if found]
        if parent is None or REVERT.search(message) or not pending:
            continue
        if any(RED.match(line) and int(RED.match(line).group(1)) >= 1 for line in lines):
            continue   # a real red line beside the pending one: nothing is pending
        if not undone(root, rows, at, base, is_test_rel):
            yield at, row, pending


def case_words_fit(path, words):
    """True when `words` can follow `path` on a pending line: none, or unittest names after a Python file."""
    return not words or (path.endswith(".py") and all(CASE_WORD.fullmatch(word) for word in words))


def pending_runs(root, rows, listed, base, is_test_rel, head="HEAD"):
    """The pending lines still to prove, oldest first, as (sha, subject, file, case words). Skips what `_pending_commits` skips, a
    commit whose test change is gone (`nets_to_nothing`), and a file of `listed` that a later `ci` line resolves. A file the table
    does not list is run though a `ci` line names its commit, and None lists no file."""
    found = []
    for at, (sha, parent, subject, _message, _paths), pending in _pending_commits(root, rows, base, is_test_rel):
        resolved = ci_resolves(sha, [row[3] for row in rows[at + 1:]])
        left = []
        for text in pending:
            path, *words = text.split()
            path = path.removeprefix("./")
            if not (resolved and listed is not None and path in listed):
                left.append((sha, subject, path, words))
        if left and not nets_to_nothing(root, parent, sha, head, base, is_test_rel):
            found += left
    return found


def ci_pending_gaps(rows, listed, root, base, is_test_rel, head="HEAD"):
    """(fails, observes) for the pending lines of `rows` (the rows `commits` read, oldest first).

    When `head`'s tree holds PENDING_SCRIPT_REL, CI proves them: one OBSERVE line per line of `pending_runs`, and a FAIL for one
    whose words are no case names (`case_words_fit`).

    Else one FAIL line per commit that no later `ci` line (`CI_RED`, N 1 or more, a prefix of its sha) resolves and whose test change
    is not gone, and a FAIL of its own for a file that `listed` (the long-file table's files; None judges no file) does not hold,
    since such a file can be run here and has a red run of its own. Git is read only for a commit that may fail."""
    if not any(PENDING.match(line.rstrip()) for row in rows for line in row[3].splitlines()):
        return [], []  # no pending line: no git read
    fails, observes = [], []
    if ci_proves(root, head):
        for sha, subject, path, words in pending_runs(root, rows, listed, base, is_test_rel, head):
            if case_words_fit(path, words):
                observes.append('check_red_run: OBSERVE: %s %s: its Red-run is pending, and the checks run proves it (step "%s")' % (sha[:7], subject, PENDING_STEP))
            else:
                fails.append("check_red_run: FAIL: %s %s: %s" % (sha[:7], subject, PENDING_NOT_A_CASE))
        return fails, observes
    for at, (sha, parent, subject, _message, _paths), pending in _pending_commits(root, rows, base, is_test_rel):
        if listed is not None and any(text.removeprefix("./") not in listed for text in pending):
            fails.append("check_red_run: FAIL: %s %s: %s" % (sha[:7], subject, PENDING_UNLISTED))
        elif not ci_resolves(sha, [row[3] for row in rows[at + 1:]]) and not nets_to_nothing(root, parent, sha, head, base, is_test_rel):
            fails.append("check_red_run: FAIL: %s %s: %s" % (sha[:7], subject, PENDING_FAIL))
    return fails, observes


def has_verified(message):
    """True when a line of the message is a valid Verified line: a command with `->` and a verdict, or none with a reason."""
    return any(VERIFIED.match(line.rstrip()) or VERIFIED_NONE.match(line.rstrip()) for line in message.splitlines())


def case_lines(message):
    """(cited ids of the `Case: extended` lines, True when a `Case: new: none covers` line is there). Both empty
    and False when the message has no valid Case trailer."""
    extended, new = [], False
    for line in message.splitlines():
        line = line.rstrip()
        found = CASE_EXTENDED.match(line)
        if found:
            extended.append(found.group(1) + "::" + found.group(2))
        elif CASE_NEW.match(line):
            new = True
    return extended, new


def case_fixes(message):
    """(sha prefix, cited id) of each Case-fix line of the message. A revert's lines are not read."""
    if REVERT.search(message):
        return []
    found = (CASE_FIX.match(line.rstrip()) for line in message.splitlines())
    return [(line.group(1).lower(), line.group(2) + "::" + line.group(3)) for line in found if line]


def _cite_file(cited):
    """The test file of the cited id `path::case`, in one spelling."""
    return posixpath.normpath(cited.partition("::")[0].replace("\\", "/"))


def commits(root, base, head, exclude, is_test_rel, remotes=""):
    """The non-merge commits of base..head, minus those `exclude` holds, oldest first, as (sha, parent, subject,
    message, test paths it adds). One `git log --numstat` reads the range and each commit's files. Raises Unknown
    when git cannot read it, or when a revision starts with a dash, which git would read as an option.
    `remotes` is a `--remotes[=<remote>]` option (the guard passes `--remotes=<pushed remote>`): the commits those
    remote-tracking refs hold are left out too, for a push does not send them again."""
    revs = [base + ".." + head] + (["^" + exclude] if exclude else [])
    if any(rev.startswith("-") or rev.startswith("^-") for rev in revs) or head.startswith("-"):
        raise Unknown("a revision starts with a dash: " + " ".join(revs))
    if remotes:
        if not remotes.startswith("--remotes"):
            raise Unknown("not a remote-refs option: " + remotes)
        revs += ["--not", remotes]
    out = git(root, "log", "--no-merges", "--topo-order", "--reverse", "-z", "--numstat", "--no-renames",
              "--format=" + START + "%H" + FIELD + "%P" + FIELD + "%B", *revs)  # bounded: revs holds one range, one exclude and one --not option, four words at most
    found = []
    for chunk in out.split(START):
        if not chunk.strip("\0\n"):
            continue
        header, *entries = chunk.split("\0")  # a message holds no NUL: the first field is the header, the rest are file rows
        sha, parents, message = header.lstrip("\n").split(FIELD, 2)
        parent = parents.split()[0] if parents.split() else None
        paths = []
        for entry in entries:
            if entry.strip("\n"):
                added, _deleted, path = entry.lstrip("\n").split("\t", 2)
                if added != "0" and is_test_rel(path):  # "-" is a binary file: it adds content
                    paths.append(path)
        found.append((sha, parent, message.strip().split("\n", 1)[0], message, paths))
    return found


_MARKERS_AT = {}  # (root, rev) -> the rollout markers the check file at that rev holds; one git grep per key, so the Verified and Case reads share it
_UNREAD = set()  # the (root, rev) keys whose git grep failed: the second read of a key raises Reported, never a second grep


def rollout_landed(root, rev, marker=VERIFIED_ROLLOUT):
    """True when the check file at `rev` holds `marker` (VERIFIED_ROLLOUT, or CASE_ROLLOUT for the Case read, or
    CHANGED_CHECK_ROLLOUT for the changed-check read). Git's tree is
    read, never the disk. A missing file is False. One git grep per (root, rev) reads all markers and the answer is kept
    for the rest of the process (the CLI runs once, and a sha or HEAD does not move inside it), because a process start is
    the expensive part on Windows."""
    held = _MARKERS_AT.get((root, rev))
    if held is None and (root, rev) in _UNREAD:
        raise Reported("git grep failed")
    if held is None:
        r = _nowindow.run(["git", "grep", "-h", "-o", "-F", "-e", VERIFIED_ROLLOUT, "-e", CASE_ROLLOUT, "-e", CHANGED_CHECK_ROLLOUT, rev, "--", SELF_REL],
                          cwd=root, capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode > 1:
            _UNREAD.add((root, rev))
            raise Unknown("git grep failed: " + r.stderr.strip())
        held = _MARKERS_AT[(root, rev)] = set(r.stdout.split())
    return marker in held


def verified_gaps(root, rows, head="HEAD"):
    """One OBSERVE line per commit of `rows` (the rows `commits` read) with no valid Verified line. Judges nothing when
    head's check file lacks the rollout marker. A commit is judged only when its parent's check file holds it too; a revert
    is not judged. Raises Unknown when git cannot say."""
    if not rows or not rollout_landed(root, head):
        return []
    return ["check_red_run: OBSERVE: %s %s: no valid Verified line" % (sha[:7], subject)
            for sha, parent, subject, message, _paths in rows
            if parent is not None and not REVERT.search(message) and not has_verified(message) and rollout_landed(root, parent)]


def _in_tree(root, rev, rel):
    """True when `rev`'s tree holds `rel`. Raises Unknown when git cannot say."""
    return bool(git(root, "ls-tree", "--name-only", rev, "--", rel).strip())


def _safe(rel):
    """True when `rel` stays inside the tree: no `..` part, no leading slash, no drive letter or UNC share. `ntpath` reads
    the Windows forms on every platform, so a drive-letter cite fails on Linux CI too, not only where `os.path.isabs` knows it."""
    drive, tail = ntpath.splitdrive(rel)
    parts = rel.replace("\\", "/").split("/")
    return not (drive or tail.startswith(("/", "\\")) or ".." in parts)


def _extract(root, rev, rel, into):
    """Write the file `rel` of `rev`'s tree under `into`, when the tree holds it. One `git show` on the pass path; a
    failed show asks `ls-tree` whether the file is there, so a missing file is absent and any other failure is Unknown.
    A path that leaves the tree is not written. Returns the text, or None when the tree lacks the file."""
    if not _safe(rel):
        return None
    try:
        text = git(root, "show", rev + ":" + rel)
    except Unknown:
        if _in_tree(root, rev, rel):
            raise
        return None
    dest = os.path.join(into, *rel.split("/"))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return text


def _extract_folder(root, rev, folder, into):
    """Write every file under `folder` of `rev`'s tree beneath `into`, in one `git archive` start. A folder the tree lacks
    writes nothing; any other failure is Unknown."""
    if not _safe(folder):
        return
    r = _nowindow.run(["git", "archive", "--format=tar", rev, "--", folder], cwd=root, capture_output=True)
    if r.returncode:
        if _in_tree(root, rev, folder):
            raise Unknown("git archive failed: " + r.stderr.decode("utf-8", "replace").strip())
        return
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
        for member in tar:
            if member.isfile() and _safe(member.name):
                dest = os.path.join(into, *member.name.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "wb") as f:
                    f.write(tar.extractfile(member).read())


def cited_problem(root, rev, cited):
    """Why the case `cited` (`path::case`) is not in `rev`'s tree, or None when it is. The caller passes the commit's
    parent: an extended case exists before the commit (decision test-practices P12). The file is written from the tree
    into a temp folder, so the read never sees the disk, and the guard runner's section folder goes with it. Cost: one
    `git show` for a plain cite; one more `git archive` for hooks/test_guard.py."""
    import rule_audit  # beside this file; imported on the first Case trailer, so a copy without it fails only here
    path = cited.partition("::")[0]
    if not _safe(path):
        return "the cited path is absolute or leaves the tree"
    if not path or path.endswith("/"):
        return "the cited path names a directory, not a test file"
    with tempfile.TemporaryDirectory() as into:
        try:
            if _extract(root, rev, path, into) is not None and path == "hooks/test_guard.py":
                folder = rule_audit.section_dir(into)
                if folder:
                    _extract_folder(root, rev, folder, into)
        except (OSError, tarfile.TarError) as err:  # a cite that names a tree entry that is no file
            return "the cited path could not be read as a test file: %s" % err
        return rule_audit.citation_problem(cited, into, exists_only=True)


def case_findings(root, rows, head="HEAD", only=None):
    """(fails, observes) from the Case trailers of the commits of `rows` that add test lines, and from the Case-fix lines of
    any of them. A fail is (short sha, subject, why, True for a FAIL of a Case-fix line, on the line's commit):
    an extended case the commit's parent tree lacks, a new case beside `Red-run: none`, `Red-run: none` with no Case trailer
    on a commit that changes a test path outside `SPEC_DOC_EXTENSIONS`, or a Case-fix line that corrects nothing or names
    a case that is not there (see the module docstring). An observe is a line for a commit with no valid Case trailer that
    is no fail (a real Red-run, or `Red-run: none` on document test paths only).
    `only` is the shas whose fails are returned (None is all): a commit outside it is judged only when a Case-fix names it.
    The guard passes the commits a push sends, so with `only` a Case-fix clears a cite only of a commit outside it.
    Judges nothing when head's check file lacks CASE_ROLLOUT, and skips a commit whose parent's check file lacks it, so a
    commit from before the marker landed is not judged (a repo copy of the check without the marker judges nothing). A revert and a commit with no valid Red-run trailer are not judged. A read git
    cannot finish (or a copy with no rule_audit or guard_paths, or a file or archive read that fails) stops the loop with one OBSERVE line, and the
    fails found so far stay. A marker read the Verified read already reported adds that one line too, but only when `rows` holds a commit
    this read would judge apart from the marker gate (a parent, test paths, no revert, a valid Red-run trailer), so a range with no such
    commit prints the Verified read's line alone. A cite that is absolute, leaves the tree or names a directory is one FAIL. It raises nothing."""
    # a fail is (index into rows, the wrong cite or None, why, True on a Case-fix line's commit); cleared holds indexes into fails
    fails, observes, cleared = [], [], set()
    try:
        fixes = [(at, sha, cited) for at, row in enumerate(rows) for sha, cited in case_fixes(row[3])]
        if not (fixes or any(row[4] for row in rows)) or not rollout_landed(root, head, CASE_ROLLOUT):
            return [], observes
        from guard_paths import SPEC_DOC_EXTENSIONS  # the one home of which test paths are documents
        targets = [next((i for i in range(at) if rows[i][0].lower().startswith(sha)), None) for at, sha, _cited in fixes]
        for at, (sha, parent, subject, message, paths) in enumerate(rows):
            if only is not None and sha not in only and at not in targets:
                continue
            if parent is None or not paths or REVERT.search(message) or not has_trailer(message) or not rollout_landed(root, parent, CASE_ROLLOUT):
                continue  # a commit with no valid Red-run trailer is a FAIL already
            extended, new = case_lines(message)
            has_none = any(NONE.match(line.rstrip()) for line in message.splitlines())
            if not extended and not new:
                # a document under a test folder holds no case, so only a non-document test path makes none a claim
                if has_none and any(os.path.splitext(path)[1].lower() not in SPEC_DOC_EXTENSIONS for path in paths):
                    fails.append((at, None, "no Case trailer beside `Red-run: none` (a new case needs a real red run, "
                                            "or name the case it extends)", False))
                else:
                    observes.append("check_red_run: OBSERVE: %s %s: no valid Case trailer" % (sha[:7], subject))
            if new and has_none:
                fails.append((at, None, "a Case new line beside `Red-run: none` (a new case needs a real red run)", False))
            for cited in extended:
                problem = cited_problem(root, parent, cited)
                if problem:
                    fails.append((at, cited, "Case extended %s is not in the parent tree: %s" % (cited, problem), False))
        sent = [only is None or row[0] in only for row in rows]
        named = {target for (at, _sha, _cited), target in zip(fixes, targets) if sent[at]}
        fixing = {}  # a named commit -> the newest sent commit whose Case-fix line names it
        for (at, sha, cited), target in zip(fixes, targets):
            if not sent[at] and target not in named:
                continue  # a line the push does not send still spends its cite when a sent line names the same commit
            if sent[at] and target is not None:
                fixing[target] = at
            left = [i for i, fail in enumerate(fails)
                    if i not in cleared and fail[0] == target and fail[1] and _cite_file(fail[1]) == _cite_file(cited)]
            problem = cited_problem(root, rows[target][1], cited) if left else None
            if left and not problem:
                if only is None or not sent[target]:
                    cleared.add(left[0])
            elif sent[at]:
                why = ("Case-fix extended %s is not in the parent tree of %s: %s" % (cited, sha[:7], problem) if left else
                       "its Case-fix line names %s, which has no wrong `Case: extended` cite of %s left earlier in the range "
                       "to correct" % (sha[:7], _cite_file(cited)))
                fails.append((at, None, why, True))
        for target, at in fixing.items():
            if not sent[target]:  # the push does not send that commit, so what is left on it fails the correcting commit
                fails += [(at, None, "%s still has a wrong cite: Case extended %s" % (rows[target][0][:7], fail[1]), True)
                          for i, fail in enumerate(fails) if i not in cleared and fail[0] == target and fail[1]]
    except Reported as err:  # the Verified read printed this failed marker read as its one OBSERVE line; a Case read of its own adds one
        if any(parent is not None and paths and not REVERT.search(message) and has_trailer(message)
               for _sha, parent, _subject, message, paths in rows):
            observes.append("check_red_run: OBSERVE: the Case trailer read could not run, so it is unknown: " + str(err))
    except (Unknown, ImportError, OSError, tarfile.TarError) as err:  # an unread Case trailer fails nothing, as with Verified
        observes.append("check_red_run: OBSERVE: the Case trailer read could not run, so it is unknown: " + str(err))
    kept = [fail for i, fail in enumerate(fails) if i not in cleared and (only is None or rows[fail[0]][0] in only)]
    return [(rows[at][0][:7], rows[at][2], why, fixes_line)
            for at, _cited, why, fixes_line in sorted(kept, key=lambda fail: fail[0])], observes


def case_gaps(root, rows, head="HEAD"):
    """(fails, observes) of `case_findings` for every commit of `rows`, each fail as the CLI's line."""
    fails, observes = case_findings(root, rows, head)
    return ["check_red_run: FAIL: %s %s: %s" % (sha, subject, why) for sha, subject, why, _line in fails], observes


def _check_rows(root, base, head, is_test_rel):
    """The non-merge commits of base..head that add, modify or rename a lint/check_*.py file, oldest first, as (sha, parent,
    subject, message, check stems), and the (sha, message) of every non-merge commit of the range, oldest first, which the
    Red-run lines are read from. A rename reads as a delete and an add, so the new path is the changed one. A deletion is not a change. Raises
    Unknown when git cannot read the range."""
    if base.startswith("-") or head.startswith("-"):
        raise Unknown("a revision starts with a dash: %s..%s" % (base, head))
    out = git(root, "log", "--no-merges", "--topo-order", "--reverse", "-z", "--name-status", "--no-renames",
              "--format=" + START + "%H" + FIELD + "%P" + FIELD + "%B", base + ".." + head)
    found, messages = [], []
    for chunk in out.split(START):
        if not chunk.strip("\0\n"):
            continue
        header, *entries = chunk.split("\0")
        sha, parents, message = header.lstrip("\n").split(FIELD, 2)
        messages.append((sha, message))
        tokens = [entry.strip("\n") for entry in entries if entry.strip("\n")]
        stems = []
        for status, path in zip(tokens[::2], tokens[1::2]):  # -z lists a status and a path as two fields
            hit = CHANGED_CHECK.match(path)
            if status != "D" and hit and not is_test_rel(path):
                stems.append(hit.group(1))
        if stems:
            found.append((sha, parents.split()[0] if parents.split() else None, message.strip().split("\n", 1)[0], message, stems))
    return found, messages


def _suite_candidates(stem):
    """The suites a check may have: the file-named one, then the one without the `check_` prefix."""
    return ["lint/test_%s.py" % stem] + (["lint/test_%s.py" % stem[len("check_"):]] if stem.startswith("check_") else [])


def _names_suite(red_lines, suite):
    """True when a Red-run line holds the suite's file name (without .py) as a whole word, so `test_gizmo` is not found in `test_gizmo_more`."""
    name = suite.rsplit("/", 1)[-1][:-len(".py")]
    pattern = re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)")
    return any(pattern.search(line) for line in red_lines)


def _switch_line_shapes():
    """The line shapes a tool adds to switch its streams to UTF-8: the import, the call, and the path line that reaches the helper's folder. The
    names come from hooks/utf8_streams.py, never from a copy here (decision `red-run-trailer-on-test-commits`)."""
    import utf8_streams
    module, fn = re.escape(utf8_streams.__name__), re.escape(utf8_streams.force_utf8_streams.__name__)
    folder = re.escape(os.path.basename(os.path.dirname(os.path.abspath(utf8_streams.__file__))))
    tail = r"(\s+#.*)?$"
    return [re.compile(r"^\s*import %s%s" % (module, tail)),
            re.compile(r"^\s*%s\.%s\((errors=\"\w+\")?\)%s" % (module, fn, tail)),
            re.compile(r"^\s*import (os|sys|os, sys)$"),
            re.compile(r"^\s*sys\.path\.insert\(0, os\.path\.join\(os\.path\.dirname\(os\.path\.abspath\(__file__\)\)(, \"\.\.\")*, \"%s\"\)\)%s" % (folder, tail))]


def _switch_lines_only(root, parent, sha, path):
    """True when the commit's diff to `path` only adds lines of the UTF-8 switch (the import, the call, the path line to hooks/, an `import os` or
    `import sys` for it) and removes nothing. A check file the parent lacks, a mode change and a rename are code."""
    try:
        diff = git(root, "diff", "--unified=0", "--no-renames", parent, sha, "--", path)
    except Unknown:
        return False
    shapes = _switch_line_shapes()
    added, in_hunk = 0, False
    for line in diff.splitlines():
        if not in_hunk:  # the header: a mode change, an add or a delete is code
            if line.startswith(("old mode", "new mode", "new file", "deleted file")):
                return False
            in_hunk = line.startswith("@@")
            continue
        if line.startswith("-"):
            return False
        if line.startswith("+"):
            if not any(shape.match(line[1:]) for shape in shapes):
                return False
            added += 1
    return added > 0


def _comment_only_commit(root, parent, sha, stems):
    """True when the commit's diff to every check file it changes is comment-only, or adds only the lines of the UTF-8 switch. A check file the
    parent lacks (a rename's new path, an add) cannot be compared, so it is code; so is any file git cannot read from a tree."""
    import comment_only  # beside this file; imported on the first none: line over an unnamed suite
    for stem in stems:
        try:
            if not comment_only.comment_only(parent, sha, "lint/%s.py" % stem, root=root) and not _switch_lines_only(root, parent, sha, "lint/%s.py" % stem):
                return False
        except comment_only.narration.Unread:
            return False
    return True


def changed_check_gaps(root, base, head="HEAD"):
    """(fails, observes) from the commits of base..head that add, modify or rename a lint/check_*.py file (the CLI only: `gaps`
    and `judge` never read it). A check passes when any commit of the range carries a real Red-run line (a red run of 1 or more
    failures) that names its suite (a `Red-run: ci-pending` line counts when a later ci line resolves its commit, `ci_resolves`, or when CI proves it, `ci_proves`), or, failing that, when its commit has its own `Red-run: none:` line and its diff to every
    check file the commit changes is comment-only (`comment_only.comment_only`; a docstring is code). The suite is the file the
    commit's own tree holds, never the disk. A fail is one line per check that neither way passes. An observe is a check whose
    commit tree holds no suite, or a read that cannot run. Judges nothing
    when head's check file lacks CHANGED_CHECK_ROLLOUT, and skips a commit whose parent's check file lacks it, and a revert. A read git cannot finish stops the loop with
    one OBSERVE line, and the fails found so far stay. It raises nothing."""
    fails, observes = [], []
    try:
        import guard  # is_test_rel is the one home of what a test path is (hooks/guard.py)
        rows, messages = _check_rows(root, base, head, guard.is_test_rel)
        if not rows or not rollout_landed(root, head, CHANGED_CHECK_ROLLOUT):  # no changed check: no marker grep, so a range without one costs no extra start
            return fails, observes
        range_red = [line for _sha, message in messages for line in red_run_lines(message, real_only=True)]  # `Red-run: none` names no run of the suite
        for at, (sha, message) in enumerate(messages):  # a pending line counts once a later ci line resolves its commit
            pending = [line for line in message.splitlines() if PENDING.match(line.rstrip())]
            if pending and ci_resolves(sha, [later for _s, later in messages[at + 1:]]):
                range_red += pending
        if any(PENDING.match(line.rstrip()) for _sha, message in messages for line in message.splitlines()) and ci_proves(root, head):
            judged = commits(root, base, head, "", guard.is_test_rel)
            range_red += [path for _sha, _subject, path, words in pending_runs(root, judged, listed_long_files(root, head), base, guard.is_test_rel, head)
                          if case_words_fit(path, words)]
        for sha, parent, subject, message, stems in rows:
            if parent is None or REVERT.search(message) or not rollout_landed(root, parent, CHANGED_CHECK_ROLLOUT):
                continue
            held = set(git(root, "ls-tree", "--name-only", sha, "--", *[s for stem in stems for s in _suite_candidates(stem)]).split("\n"))
            tidy = None  # whether this commit's own none: line stands over comment-only changes, read once and only when a suite is unnamed
            for stem in stems:
                present = [suite for suite in _suite_candidates(stem) if suite in held]
                check = "lint/%s.py" % stem
                if not present:
                    observes.append("check_red_run: OBSERVE: %s %s: %s has no suite in the commit's tree (%s), so its Red-run line is not checked"
                                    % (sha[:7], subject, check, " or ".join(_suite_candidates(stem))))
                    continue
                if any(_names_suite(range_red, suite) for suite in present):
                    continue
                if tidy is None:
                    tidy = any(NONE.match(line.rstrip()) for line in message.splitlines()) and _comment_only_commit(root, parent, sha, stems)
                if not tidy:
                    fails.append("check_red_run: FAIL: %s %s: changes %s but no real Red-run line in the range names its suite %s"
                                 % (sha[:7], subject, check, " or ".join(suite[len("lint/"):-len(".py")] for suite in present)))
    except (Unknown, ImportError, OSError) as err:  # an unread changed-check read fails nothing, as with Verified; Reported is one of these
        observes.append("check_red_run: OBSERVE: the changed-check read could not run, so it is unknown: " + str(err))
    return fails, observes


def check_landed(root, rev):
    return bool(git(root, "ls-tree", "--name-only", rev, "--", SELF_REL).strip())


def _shown(paths):
    return cut_list.joined(paths, MAX_PATHS)


def pending_gap(message, paths):
    """The `found` row `("new", subject, test paths shown)` for a commit that has not landed, when it adds test lines
    with no valid trailer and is no revert (item 7), else None. The guard judges a lone `git commit` through it,
    with the staged test paths and the `-m` text."""
    if not paths or REVERT.search(message) or has_trailer(message):
        return None
    return ("new", message.strip().split("\n", 1)[0], _shown(paths))


def amended(row, tip):
    """The `commits` row of head's commit after the amend `tip`, as `judge` takes it."""
    sha, parent, subject, message, paths = row
    if tip[0] is not None:
        message = tip[0]
        subject = message.strip().split("\n", 1)[0]
    return sha, parent, subject, message, paths + [path for path in tip[1] if path not in paths]


def unlanded(root, rows, head, tip=None, pending=()):
    """`rows` as the commits of one shell call will leave them (`tip` and `pending` as `judge` takes them): head's row
    amended, then one row per new commit, sha `new`, with head as its parent. A second new commit of one call is
    judged against head's tree too."""
    if tip is not None:
        tip_sha = git(root, "rev-parse", head + "^{commit}").strip()
        rows = [amended(row, tip) if row[0] == tip_sha else row for row in rows]
    return rows + [("new", head, message.strip().split("\n", 1)[0], message, paths) for message, paths in pending]


def judge(root, base, head="HEAD", exclude="", *, is_test_rel=None, tip=None, pending=(), rows=None, remotes=""):
    """(found, last) for the commits of base..head, minus those `exclude` and `remotes` hold (see `commits`).
    `found` is one (short sha, subject, test paths shown) per commit that adds test lines with no valid trailer,
    and `last` the short sha of the newest commit read. Raises Unknown when git cannot say.

    `is_test_rel` says what a test path is: the guard passes its own, and a call with none imports the guard's, once.
    The rollout reads head's tree, at the first commit that could be a gap.
    A shell call may hold commits that have not landed. `tip` is (message or None, extra test paths) for an amend of
    head's commit: the message replaces the commit's own, None keeps it, and the paths are the test lines the amend
    stages besides. `pending` holds a (message, test paths) for each new commit the call makes. Both are judged like
    a landed commit, and the pending ones show as sha `new`. `rows` is the list `commits` returned for the same range, so a
    caller that reads more than one check from it runs one git log."""
    if is_test_rel is None:
        import guard  # is_test_rel is the one home of what a test path is (hooks/guard.py)
        is_test_rel = guard.is_test_rel
    found, rollout, last = [], None, ""
    tip_sha = git(root, "rev-parse", head + "^{commit}").strip() if tip is not None else ""
    for row in (rows if rows is not None else commits(root, base, head, exclude, is_test_rel, remotes)):
        sha, parent, subject, message, paths = amended(row, tip) if row[0] == tip_sha else row
        last = sha[:7]
        if parent is None or not paths or REVERT.search(message) or has_trailer(message):
            continue
        if rollout is None:
            rollout = check_landed(root, head)  # git's tree, not the disk: only a repo that tracks the check has a rollout
        if rollout and not check_landed(root, parent):
            continue
        found.append((sha[:7], subject, _shown(paths)))
    for message, paths in pending:
        row = pending_gap(message, paths)
        if row:
            found.append(row)
            last = "new"
    return found, last


def gaps(root, base, head="HEAD", exclude="", *, is_test_rel=None, tip=None, pending=(), rows=None):
    """One line per commit that adds test lines with no valid trailer (see `judge`). Raises Unknown when git cannot say."""
    found, _last = judge(root, base, head, exclude, is_test_rel=is_test_rel, tip=tip, pending=pending, rows=rows)
    return ["check_red_run: FAIL: %s %s: adds lines to %s with no valid Red-run trailer" % row for row in found]


def main(args):
    base, root = os.environ.get("BASE_SHA", ""), os.getcwd()
    rest = list(args)
    while rest:
        flag = rest.pop(0)
        if flag not in ("--base", "--root") or not rest:
            print("check_red_run: FAIL: usage: check_red_run.py [--base <sha>] [--root <dir>]")
            return 1
        if flag == "--base":
            base = rest.pop(0)
        else:
            root = rest.pop(0)
    if not base:
        print("check_red_run: UNKNOWN, no base: pass --base <sha> or set BASE_SHA")
        return 2
    try:
        import guard  # is_test_rel is the one home of what a test path is (hooks/guard.py)
        rows = commits(root, base, "HEAD", "", guard.is_test_rel)  # one git log serves both reads
        pending_bad, pending_observed = ci_pending_gaps(rows, listed_long_files(root), root, base, guard.is_test_rel)
        bad = gaps(root, base, rows=rows) + pending_bad
    except Unknown as err:
        print("check_red_run: UNKNOWN, " + str(err))
        return 2
    try:
        observed = verified_gaps(root, rows)
    except Unknown as err:  # observe mode fails nothing: an unread Verified line never sets the exit code
        observed = ["check_red_run: OBSERVE: the Verified line read could not run, so it is unknown: " + str(err)]
    changed_bad, changed_observed = changed_check_gaps(root, base)  # never raises: an unread changed-check read is one OBSERVE line
    case_bad, case_observed = case_gaps(root, rows)  # never raises: an unread Case trailer is one OBSERVE line, a cite git cannot read is one FAIL
    for line in bad + case_bad + changed_bad + observed + pending_observed + case_observed + changed_observed:
        print(line)
    if any(PENDING_FAIL not in line and PENDING_UNLISTED not in line and PENDING_NOT_A_CASE not in line for line in bad):
        print("\n".join(REMEDY))
    if any(PENDING_UNLISTED in line for line in bad):
        print("check_red_run: a `ci-pending` line is for a file in the long-file table (%s) that no case name narrows. Any other test file has a red run you make here: `Red-run: <command> -> <N> failed on <sha>`." % SUITE_SECONDS_REL)
    if any(PENDING_NOT_A_CASE in line for line in bad):
        print("check_red_run: after the file, a `ci-pending` line takes unittest names only (`Class` or `Class.test`), for a Python file. "
              "Reword the line: `git commit --amend`, or for a pushed commit add an `amend! <sha>` commit, autosquash it and push with a lease.")
    if any(PENDING_FAIL in line for line in bad):
        print(PENDING_REMEDY)
    if case_bad:
        print(CASE_REMEDY)
        print(CASE_FIX_REMEDY)
    if changed_bad:
        print(CHANGED_REMEDY)
    return 1 if bad or case_bad or changed_bad else 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
