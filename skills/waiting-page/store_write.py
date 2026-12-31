#!/usr/bin/env python3
"""The store writer: one batch of waiting page writes becomes one pushed commit on a store branch (skill waiting-page,
decision page-moves-off-claude-artifacts, slice 2).

    python3 store_write.py --branch <store branch> --tip <commit the caller read> [--writes <file>] [--status <file>]
    python3 store_write.py --branch roadmap --setup

Give --writes, --status or both, or --setup alone. --status <file> is the hosted page's Status data (`roadmap build --status-json`), a JSON
object, committed as waiting/status.json in the same commit as the writes. A file that differs from the branch's only in
`build.builtAt` is not committed; with no writes then, no commit is made and nothing is pushed.

With no --status, a write builds that file itself, into the same commit, when the branch's roadmap/data/steps changed since
the file's own build (`build.stepsTree`; no file counts as changed). What that build cannot read it keeps from the old file
(export_page.keep_unread). A build that writes no whole file prints one line, and the writes commit with the old file. A
captured mail builds nothing.
Setup: a checkout of a HOSTED_OWNER repo whose `roadmap` branch holds no page mark gets its hosted page by --setup, or by
its first write. The same commit sets `hosted: true` and `identity` in meta/page and, when origin has no `roadmap`
branch, starts it. A caller that read no record branch gives 40 zeros as --tip. --setup on a set up repo commits nothing.
Setup refuses a repo whose extras file names a live artifact page or another record branch, and an origin of the old
account (setup_refusal). That there is no artifact page is proven by the extras file of the default branch, fetched now,
and by the checkout's own; a read of the first that fails refuses as unknown.

Run it in a checkout whose `origin` holds the branch and the `lease/triage` lease. The file holds {"writes": [...]} in the
ArtifactData batch shape (`op` set, update, str_replace or delete; `collection`; `doc_id`; `data` or `file_path`, or
`field`, `old_str`, `new_str`); other keys, and an `if_version`, are ignored: `--tip` is the version check. `update`
replaces top-level keys, and {"__delete__": true} removes one. A `set` that leaves out a stored `dismissed` keeps it. No write sets or
deletes an ask, and an update or str_replace of one names only ASK_SESSION_FIELDS.

`bin/mail take --store-branch` calls capture() for a page mail of kind answer, ask, read or undo (the rules: decision
page-moves-off-claude-artifacts, "Capture"). It and uncapture() are the only paths that write `answers/` or an ask, or
delete an ask; no flag here reaches either.

The command line also runs the checks that protect the owner's questions, on its item writes, and the review of its
replies, on its item and ask writes (judge_questions): once per batch, after the lease check and before the push loop,
never on a captured mail. A design entry that a write of
`designs` or `options` leaves on an item names `file` and `commit`, a full id that an origin ref holds with the file in it.
The picture check reads each mockup at that commit. An unreadable transcript, and a picture check that cannot run,
allow the write and print a note.
Before the review, a batch that writes a question or a reply is applied to the branch tip with no push (batch_commit), so
a refusal the tip already shows makes no model call and spends no grant.
The last of them is the review (review_batch): one model call, by hooks/call_judge.py's review_page_writes, on the items
the batch writes a question on and on the replies it writes to items and asks. A reply to an ask is judged with the ask's
`text` at --tip; an ask with no text is judged without it. A reply rule that cannot be read leaves the replies unjudged,
with a line on stderr. A judge that fails refuses a question with the judge alert, unless its text holds an `Unvetted:`
line, and passes a batch of replies alone. An owner override of the refusing rule lifts one refusal. The call can take most of a command
hook's time limit, so the caller gives the command a longer shell timeout. A one-act grant that lifted a refusal is
given back when the write is then refused (a push that fails or loses, or a doc another writer changed), so it lifts the
next try within its own window.

A capture adds the codes store-branch, sender, address and body, and its commit message holds a `Mail: <id>` line.
When the mail is in neither mail/ nor done/ (the page took it back), the take calls uncapture(), which takes that record
back out of the store by the undo rules.

The commit's parent is the branch tip. It holds each doc at waiting/<collection>/<id>.json and waiting/view.json as
view.py reads that commit. No working tree, index, HEAD or local branch moves; only remote-tracking refs are fetched.
A refusal exits 1, prints `refused: <code>` and leaves the branch. Codes: live-branch, shape, answers, dismissed, ask, private,
lease, tip, changed, missing, match, view, collision, push, and the rule name of hooks/question_form.py for a write its
item_hit or park_id_hit refuses; `unknown` for a fetch that failed. The default branch is refused under live-branch, and so is the
record branch until the repo moved to the hosted page: it is written only when it is named `roadmap` and the page mark
(waiting/meta/page.json), fetched from origin, holds the key `hosted`, true or false (false is the way back). No flag
lifts either refusal. The question checks add: message-time-matches-clock (an item's
`added` ahead of the clock), mockup-home, option-labels-match-chat, design-commit, page-item-design, and the review's
rule name (question-judge, the past-ruling rule of hooks/question_form.py, consult-before-ask, or
page-reply-in-proportion).

After the push it prints `store_write: <op> <collection>/<doc id>` per write, with ` n=<n>` for a stored item: the Stop
hooks read these lines as the page writes (lint/_transcript.py store_writes).

After a push, a session's write and a captured mail print what is left to pass on for the docs they touched (pass_on):
`notify-step-lane`, `answer-undelivered` and `answer-needs-reply` as stale_pages.py --unread prints them, the step files
read at the pushed commit. `unknown:` says what was not judged, `note:` that the commit holds no step file; the write stands.

Cost per call: git processes for the lease read, one fetch, the doc reads, the commit and one push, plus one node start for
the view. A write or a capture to the record branch adds one fetch and one `git show` of the page mark, and --status adds one
cat-file. A session's write with no --status adds one cat-file and one ls-tree, and when the steps changed
one roadmap build (about 11 s) and one more commit. A record branch that does not fetch adds one ls-remote. Setup adds
the reads of the extras file, the git config and the icon, and one ls-remote, one fetch of the default branch, one
ls-tree and at most one cat-file. A push that loses to another writer repeats the fetch, the reads, the node start and
the push, three pushes at
most. A capture adds one git log over the branch for the mail id; one whose answer, ask or withdraw the store already says
pushes an empty commit. An uncapture, run only by a take of a mail that is not there, is one fetch and one git log, and,
when a capture is found, a second git log, the doc reads, one git process per open mail and one push. No timer, no process left running, no file left behind.
An item write reads one transcript when it sets options. One that sets designs or options also reads those items at
--tip (and fetches the branch when the checkout lacks --tip); each pictured item then costs two git processes per design,
at most one fetch of origin's branches for the batch, and one node and Chromium start, from a temporary copy of page.html
that is removed.
What to pass on costs two git processes (ls-tree and cat-file of the step folder) after a push that touches an item,
answer or receipt whose item's home could name a step, else none, and writes no file.
A batch that writes a question or a reply also costs at most one model call (one `claude` process), once however often
the push is retried, with its guard.log line. A refusal or a lift adds one. A question adds the search of the repo's
ruling records, which starts git; a reply to an ask adds one ls-tree and one cat-file.
The check before the call adds one fetch and one rev-parse; the push loop pushes the commit that check built, and builds
again only when the tip moved.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for folder in (HERE, os.path.join(ROOT, "hooks"), os.path.join(ROOT, "lint")):
    sys.path.insert(0, folder)
import _nowindow  # noqa: E402
import export_page  # noqa: E402  the one home of canonical, the private-data scan and the collections
import git_reads  # noqa: E402  the one home of the default branch read
import layout  # noqa: E402  the one home of the record branch's name
import lease  # noqa: E402
import mail  # noqa: E402  commit_tree: a commit from a temp index, no working tree
import override  # noqa: E402
import page_check  # noqa: E402  the one home of the picture check
import question_form  # noqa: E402  the item and parked-line rules
import repo_colour  # noqa: E402  the one home of a repo's page identity
import ruled_store  # noqa: E402  the one home of the step folder and its reads
import shared_names  # noqa: E402  the head of the printed write line
import splice  # noqa: E402  the one home of the page's designData span
import stale_pages  # noqa: E402  parse_utc, the store's time read, and the judge of what to pass on
import swlshiv_precompaction  # noqa: E402  find_transcript
import view  # noqa: E402  the one home of the view's bytes

WAITING_DIR = "waiting"
VIEW_PATH = WAITING_DIR + "/" + export_page.VIEW_FILE
STATUS_PATH = WAITING_DIR + "/" + export_page.STATUS_FILE
OPS = ("set", "update", "str_replace", "delete")
DOC_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")  # one path part; `park.<id>` holds a dot
ANSWERS = "answers"  # the owner's words: a session may only delete one, to close it
ASK_SESSION_FIELDS = ("owner", "read", "reply", "answered", "home", "filed")  # an ask's other fields are the page's
PUSHES = 3
PICTURE_FIELDS = {"designs", "options"}  # a write that names one may change what a picture shows
FULL_ID = re.compile(r"[0-9a-f]{40}")
PAGE_SENDER = mail.PAGE_SENDER  # only its mail is captured
JUDGED_DOCS = (question_form.WAITING_ITEMS, ANSWERS, "receipts")  # one doc id names an item, its answer and its receipt
PASSED_ON = ("notify-step-lane ", "answer-undelivered ", "answer-needs-reply ", "unknown:")
MARKED = (question_form.WAITING_ITEMS, question_form.WAITING_ASKS)  # the collections a read mark names
MAIL_LINE = "Mail: "  # the commit message line that says which mail a capture wrote
RECORD_LINE = "Mail-record: "  # with it, on a capture the page can take back: `<answer|ask|withdraw> <doc id>`
HELD_LINE = "Mail-holds: "  # in place of RECORD_LINE, on a capture that wrote nothing: the store already said it
UNDONE_LINE = "Uncapture: "  # the commit message line that says which mail's capture was taken back


class Refused(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code, detail)
        self.code, self.detail = code, detail


def run_git(top, args, stdin=None):
    """(exit code, stdout, stderr) of one git in `top`, stopped only on a hang (decision hang-stop)."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", LC_ALL="C")
    with tempfile.TemporaryFile() as errors, tempfile.TemporaryFile() as feed:
        feed.write((stdin or "").encode("utf-8"))
        feed.seek(0)
        code, out, hung = _nowindow.run_until_hang(["git", *args], cwd=top, env=env, stdin=feed, stderr=errors)
        errors.seek(0)
        said = errors.read().decode("utf-8", errors="replace")
    return code, out, "git hung and was stopped" if hung else said


def must(top, code_name, args, stdin=None):
    code, out, said = run_git(top, args, stdin)
    if code != 0:
        raise Refused(code_name, "git %s: %s" % (args[0], mail.reason(said)))
    return out


def switched(top, branch):
    """True when `branch` is the record branch the hosted page reads and its page mark, fetched now, holds a boolean
    `hosted`. False too when origin has no such branch. A fetch or read that fails is refused as unknown: it says nothing
    about the mark."""
    if branch != layout.DEFAULT_RECORD_BRANCH:  # the hosted page reads no other
        return False
    try:
        if fetch_branch(top, branch, may_be_missing=True) is None:
            return False
    except Refused as refused:
        raise Refused("live-branch", "unknown: the page mark could not be fetched: %s" % refused.detail)
    try:
        return layout.read_mark(top) is not None
    except layout.UnreadMark as err:
        raise Refused("live-branch", "unknown: the page mark %s" % err)


def default_branch_links(top):
    """The waiting page links the extras file of origin's default branch names now; [] only when git answers that the
    branch holds no such file. The branch is asked of origin by name and fetched, so a single-branch clone reads it too.
    Every read that fails raises Refused `unknown`."""
    code, out, said = run_git(top, ["ls-remote", "--symref", "origin", "HEAD"])
    name = re.search(r"^ref: refs/heads/(\S+)\tHEAD$", out, re.MULTILINE) if code == 0 else None
    if not name:
        raise Refused("unknown", "origin's default branch could not be read: %s"
                      % (mail.reason(said) if code else "origin names none"))
    tracking = fetch_branch(top, name.group(1))
    path = layout.layout()["extras"]
    if not must(top, "unknown", ["ls-tree", "--name-only", tracking, "--", path]).strip():
        return []
    text = must(top, "unknown", ["cat-file", "blob", "%s:%s" % (tracking, path)])
    try:
        return layout.page_links_in(top, text, "%s:%s" % (tracking, path))
    except layout.LayoutError as err:
        raise Refused("unknown", str(err))


def setup_refusal(top):
    """Why setup may not make the page of the repo at `top`, which has no page mark; None for a repo of an account the
    hosted page does not serve, which keeps the record branch refusal."""
    parts = mail.repo_parts(top)
    owner = parts[0].lower() if parts else ""
    if owner == shared_names.GH_DEFAULT_LOGIN:  # the account the repos moved from
        return ("origin names the old account %s. Point it at the %s account: git remote set-url origin "
                "https://github.com/%s/%s.git" % (parts[0], layout.HOSTED_OWNER, layout.HOSTED_OWNER, parts[1]))
    if owner != layout.HOSTED_OWNER:
        return None
    try:
        record = layout.record_branch(top)
        own = layout.waiting_page(top, hosted=False) if layout.has_extras(top) else "unknown"
    except layout.LayoutError as err:
        return "unknown: the extras file cannot be read: %s" % err
    if record != layout.DEFAULT_RECORD_BRANCH:
        return ("the extras key %s names %s, and the hosted page reads only %s. Remove the key, or, in a fork, make its "
                "own page (skill waiting-page, \"Make a repo's page\")"
                % (layout.RECORD_BRANCH, record, layout.DEFAULT_RECORD_BRANCH))
    try:
        links = default_branch_links(top)
    except Refused as refused:
        return "unknown: the default branch's extras file cannot be read: %s" % refused.detail
    page = own if own != "unknown" else links[0]["url"] if links else None
    if page:
        return ("this repo has a live artifact page, %s. Its roll-out moves it: freeze the old Send, then take the last "
                "export, which sets the page mark (docs/plans/one-step-page-setup.md, step 10)" % page)
    return None


def check_branch(top, branch, setup=False):
    """Refuse the default branch, by origin's HEAD and by its usual names (main moves only by pull request), and the
    record branch, by its default name and by the name the repo's extras file gives it, unless the repo moved to the
    hosted page (switched). With `setup`, a repo that setup may give a page passes too. -> True when this write makes
    the page."""
    try:
        record = (layout.DEFAULT_RECORD_BRANCH, layout.record_branch(top))
    except layout.LayoutError as err:
        raise Refused("live-branch", "unknown: the record branch name cannot be read: %s" % err)
    base, head = git_reads.read_default_base(top)
    if base is None and head is None:
        raise Refused("live-branch", "unknown: git could not read the default branch")
    default = ["main", "master"] + [name.removeprefix("origin/") for name in (base, head) if name]
    name = branch.casefold()
    if name in (found.casefold() for found in default):
        raise Refused("live-branch", "%s is the default branch, which this writer does not write" % branch)
    if name not in (found.casefold() for found in record) or switched(top, branch):
        return False
    why = setup_refusal(top) if setup else None
    parts = mail.repo_parts(top)
    if setup and why is None and branch == layout.DEFAULT_RECORD_BRANCH and parts and parts[0].lower() == layout.HOSTED_OWNER:
        return True
    raise Refused("live-branch", "%s is the record branch, which this writer writes only once the page mark there holds "
                  "`hosted`%s" % (branch, ": " + why if why else ""))


def page_identity(top):
    """The waiting page identity of the checkout at `top` (repo_colour.identity); {} with a note when it is unknown,
    never a guess."""
    try:
        found, why = repo_colour.identity(top)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, layout.LayoutError) as err:
        note("page identity", "%s: %s" % (type(err).__name__, err))
        return {}
    if why:
        note("page icon", why)
    return found


def no_tip(read_tip):
    """True for 40 zeros, git's id for no commit: the caller read no record branch."""
    return set(read_tip) == {"0"}


def load_writes(path):
    """The writes of the --writes file, each with its data resolved, so the rules judge the value that is applied."""
    try:
        with open(path, encoding="utf-8") as handle:
            writes = json.load(handle)["writes"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise Refused("shape", "the writes file is not {\"writes\": [...]} (%s)" % type(err).__name__)
    if not isinstance(writes, list) or not writes:
        raise Refused("shape", "the writes file holds no write")
    found = []
    for number, write in enumerate(writes):
        if not (isinstance(write, dict) and write.get("op") in OPS and write.get("collection") in export_page.COLLECTIONS
                and isinstance(write.get("doc_id"), str) and DOC_ID.fullmatch(write["doc_id"])):
            raise Refused("shape", "write %d names no known op, collection and doc_id" % number)
        write = dict(write)
        if write["op"] in ("set", "update"):
            write["data"] = question_form._write_data(write, os.getcwd())
            if not isinstance(write["data"], dict):
                raise Refused("shape", "write %d holds no data object" % number)
        if write["op"] == "str_replace" and not (all(isinstance(write.get(k), str) for k in ("field", "old_str", "new_str"))
                                                 and write["old_str"]):
            raise Refused("shape", "write %d needs field, old_str and new_str" % number)
        found.append(write)
    return found


def load_status(path):
    """The text of the --status file, which holds one JSON object."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
        data = json.loads(text)
    except (OSError, ValueError) as err:
        raise Refused("shape", "the status file cannot be read as JSON (%s)" % type(err).__name__)
    if not isinstance(data, dict):
        raise Refused("shape", "the status file is not one JSON object")
    return text


def unbuilt(text):
    """The status data less `build.builtAt`, the time it was built; None when `text` is not a JSON object."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    if isinstance(data.get("build"), dict):
        data["build"] = {key: value for key, value in data["build"].items() if key != "builtAt"}
    return data


def new_status(top, tip, status):
    """`status`, or None when it is None or the branch at `tip` holds the same data but for `build.builtAt`."""
    if status is None:
        return None
    code, held, _ = run_git(top, ["cat-file", "blob", "%s:%s" % (tip, STATUS_PATH)])
    return None if code == 0 and unbuilt(held) == unbuilt(status) else status


def built_status(top, branch, tip, docs):
    """The status data built from `tip` of the store branch `branch`, when its step files changed since the status file's
    own build; else None. `docs` is the store after the write's own changes."""
    code, held, _ = run_git(top, ["cat-file", "blob", "%s:%s" % (tip, STATUS_PATH)])
    if code != 0:
        held = None
    if not export_page.status_stale(top, tip, held):
        return None
    return export_page.build_status(top, branch, tip, held, list(docs[question_form.WAITING_ITEMS].values()))


def doc_path(write):
    return "%s/%s/%s.json" % (WAITING_DIR, write["collection"], write["doc_id"])


def private_scan(node, label):
    finds = []
    export_page.scan(node, label, finds)
    if finds:  # the path and the kind only, never the value
        raise Refused("private", "; ".join("%s: %s" % find for find in finds))


def judge(write, top):
    """Refuse a write by what it names, not by the doc it lands on: a stored doc may hold the owner's `dismissed`."""
    op, collection = write["op"], write["collection"]
    if export_page.kinds_in(write["doc_id"]):
        raise Refused("private", "a doc_id in %s" % collection)
    if collection == ANSWERS and op != "delete":
        raise Refused("answers", "no session writes an answer: %s" % write["doc_id"])
    if collection == question_form.WAITING_ASKS and op == "delete":
        raise Refused("ask", "no session deletes an ask: %s" % write["doc_id"])
    if collection == question_form.WAITING_ASKS:
        named = [write["field"].split(".", 1)[0]] if op == "str_replace" else list(write.get("data") or ())
        if set(named) & set(question_form.PAGE_ONLY_ITEM_FIELDS):
            raise Refused("dismissed", question_form.PAGE_ONLY_REASON)
        if op == "set" or set(named) - set(ASK_SESSION_FIELDS):  # the detail echoes no field name: it may be private
            raise Refused("ask", "no session sets an ask or writes a field but %s: %s"
                          % (", ".join(ASK_SESSION_FIELDS), write["doc_id"]))
    if op == "delete":
        return
    label = "%s/%s" % (collection, write["doc_id"])
    private_scan(write["new_str"] if op == "str_replace" else write["data"], label)  # before a rule echoes a value
    if collection == question_form.WAITING_ITEMS:
        rule, matched = question_form.item_hit(op, write, top, override.remote_session_id())
        if rule:
            raise Refused(rule, matched)
    if collection == "meta" and write["doc_id"] == "page" and op in ("set", "update"):
        matched = question_form.park_id_hit(op, write["data"])
        if matched:
            raise Refused(question_form.PARK_RULE, matched)


def check_lease(top):
    try:
        held = lease.holds(top, "origin", "triage", lease.holder_id(os.environ))
    except lease.Unknown as err:
        raise Refused("lease", "unknown: %s" % err)
    if not held:
        raise Refused("lease", "this session does not hold lease/triage")


def blobs(top, commit, paths):
    """{path: blob sha} of the files of `commit` under `paths`; a path it does not hold is absent."""
    listing = must(top, "tip", ["ls-tree", "-r", "-z", "--full-tree", commit, "--", *paths])
    return {row.partition("\t")[2]: row.split()[2] for row in listing.split("\0") if row}


def read_docs(top, commit, paths=None):
    """{collection: {doc id: data}} of the store at `commit`, the shape view.py reads; only the docs at `paths` when given."""
    held = blobs(top, commit, paths or [WAITING_DIR + "/" + name for name in export_page.COLLECTIONS])
    wanted = [(path, sha) for path, sha in sorted(held.items()) if path.endswith(".json")]
    docs = {name: {} for name in export_page.COLLECTIONS}
    if not wanted:
        return docs
    out = must(top, "view", ["cat-file", "--batch"], "".join(sha + "\n" for _, sha in wanted))
    data, at = out.encode("utf-8"), 0  # cat-file's sizes are byte counts
    for path, _ in wanted:
        end = data.index(b"\n", at)
        size = int(data[at:end].split()[2])
        _, collection, name = path.split("/", 2)
        try:
            docs[collection][name[:-len(".json")]] = json.loads(data[end + 1:end + 1 + size])
        except ValueError:
            raise Refused("view", "%s is not one JSON doc" % path)
        at = end + 1 + size + 1
    return docs


def apply(docs, writes):
    """Apply `writes` in order to `docs`. -> (the (collection, doc id) pairs touched, whether a doc was deleted)."""
    before = {name: dict(found) for name, found in docs.items()}
    touched, deleted = set(), False
    for write in writes:
        op, key = write["op"], (write["collection"], write["doc_id"])
        found, name = docs[key[0]], "%s/%s" % key
        touched.add(key)
        if op == "delete":
            deleted = found.pop(key[1], None) is not None or deleted
        elif op == "set":
            data = dict(write["data"])
            stored = before[key[0]].get(key[1])
            if isinstance(stored, dict) and "dismissed" in stored:
                data["dismissed"] = stored["dismissed"]
            found[key[1]] = data
        elif op == "update":
            if not isinstance(found.get(key[1]), dict):
                raise Refused("missing", "update of %s, which the store does not hold" % name)
            data = dict(found[key[1]])
            for field, value in write["data"].items():
                if isinstance(value, dict) and value.get("__delete__") is True:
                    data.pop(field, None)
                else:
                    data[field] = value
            found[key[1]] = data
        else:
            data = json.loads(json.dumps(found.get(key[1])))  # a copy: `before` shares the stored object
            *parents, last = write["field"].split(".")
            node = data
            for part in parents:
                node = node.get(part) if isinstance(node, dict) else None
            text = node.get(last) if isinstance(node, dict) else None
            if not isinstance(text, str) or text.count(write["old_str"]) != 1:
                raise Refused("match", "old_str is not in %s.%s exactly once" % (name, write["field"]))
            node[last] = text.replace(write["old_str"], write["new_str"])
            private_scan(node[last], "%s.%s" % (name, write["field"]))  # the pieces can join into private text
            found[key[1]] = data
    # switched() reads the mark: a record branch without it takes no more writes from here
    if has_page_mark(before) and not has_page_mark(docs):
        raise Refused("shape", "these writes leave meta/page with no boolean `hosted`, which would lock this writer out "
                      "of the record branch: use `update`, or keep `hosted` true or false in the data")
    return touched, deleted


def has_page_mark(docs):
    page = docs.get("meta", {}).get("page")
    return isinstance(page, dict) and isinstance(page.get("hosted"), bool)


def commit(top, tip, docs, writes, trailer=None, status=None, mark=None):
    """The sha of one commit on `tip` (None starts a branch) that holds `writes`, applied to `docs` (its store), the view
    of that store, and `status` as the status file when it is given. `mark` is the write that makes the page, applied
    first, so apply() holds `writes` to it."""
    marked = apply(docs, [mark])[0] if mark else set()
    touched, deleted = apply(docs, writes)
    touched |= marked
    adds, removes = {}, []
    for collection, doc_id in sorted(touched):
        path = doc_path({"collection": collection, "doc_id": doc_id})
        if doc_id in docs[collection]:
            adds[path] = export_page.canonical(docs[collection][doc_id])
        else:
            removes.append(path)
    try:
        adds[VIEW_PATH] = view.view_of(docs).decode("utf-8")
    except view.ViewError as err:
        raise Refused("view", str(err))
    named = ["%s/%s" % key for key in sorted(touched)]
    if status is not None:
        adds[STATUS_PATH] = status
        named.append(export_page.STATUS_FILE)
    message = "%sstore write: %s" % ("DELETE: " if deleted else "", ", ".join(named) or "no doc")
    if trailer:
        message += "\n\n" + trailer
    cache = must(top, "push", ["rev-parse", "--absolute-git-dir"]).strip()
    try:
        return mail.commit_tree(dict(os.environ, MAILBOX_CACHE=cache), tip, adds, removes, message)
    except mail.MailError as err:
        raise Refused("push", "the commit was not made: %s" % err)


def fetch_branch(top, branch, may_be_missing=False):
    """Fetch the store branch. -> its remote-tracking ref. With `may_be_missing`, None when origin answers that it has no
    such branch; a fetch or listing that fails is refused as unknown all the same."""
    tracking = "refs/remotes/origin/" + branch
    try:
        must(top, "unknown", ["fetch", "--quiet", "--no-tags", "origin", "+refs/heads/%s:%s" % (branch, tracking)])
    except Refused:
        # ls-remote --exit-code exits 2 for no matching ref, and only then
        if may_be_missing and run_git(top, ["ls-remote", "--exit-code", "origin", "refs/heads/" + branch])[0] == 2:
            return None
        raise
    return tracking


def write_store(top, branch, build, may_be_missing=False):
    """Push the commit build(tip) makes, built again on the new tip when another writer got there first. -> the pushed sha,
    or None when build makes no commit. With `may_be_missing`, a branch origin does not have builds from the tip None."""
    ref = "refs/heads/" + branch
    for _ in range(PUSHES):
        tracking = fetch_branch(top, branch, may_be_missing)
        tip = tracking and must(top, "unknown", ["rev-parse", "--verify", tracking + "^{commit}"]).strip()
        new = build(tip)
        if new is None:
            return None
        code, out, said = run_git(top, ["push", "--porcelain", "origin", "%s:%s" % (new, ref)])
        if code == 0:
            return new
        lost = any(line.startswith("!") and "[rejected]" in line and ("fetch first" in line or "non-fast-forward" in line)
                   for line in out.splitlines())
        if not lost:
            raise Refused("push", mail.reason(said + out))
    raise Refused("collision", "other writers landed first %d times" % PUSHES)


def push_and_pass_on(top, branch, build, landed):
    """write_store for a captured mail, then pass_on for what it pushed. `landed` is {commit: (docs, writes)}."""
    new = write_store(top, branch, build)
    if new in landed:
        pass_on(top, new, *landed[new])
    return new


def write_lines(docs, writes, held):
    """One line per write of `writes`, for the Stop hooks; `docs` is the store after them, `held` the items before them,
    which a deleted item takes its n from."""
    for write in writes:
        line = "%s%s %s/%s" % (shared_names.STORE_WRITE_PREFIX, write["op"], write["collection"], write["doc_id"])
        item = None
        if write["collection"] == question_form.WAITING_ITEMS:
            item = docs[write["collection"]].get(write["doc_id"], held.get(write["doc_id"]))
        n = item.get("n") if isinstance(item, dict) else None
        yield "%s n=%s" % (line, n) if str(n).isdigit() else line


def pass_on(top, commit, docs, writes):
    """Print what the pushed `commit` leaves to pass on, for the docs `writes` touched alone; `docs` is the store after
    them. The write has landed, so a failure prints `unknown:` and never raises."""
    try:
        ids = {write["doc_id"] for write in writes if write["collection"] in JUDGED_DOCS}
        items, answers, receipts = ([{"id": key, "data": docs[name][key]} for key in sorted(ids & set(docs[name]))]
                                    for name in JUDGED_DOCS)
        slugs = {name for row in items for name in stale_pages.home_step_names(row["data"].get("home"))
                 if ruled_store.STEP_SLUG.match(name)}
        files = ruled_store.step_files_at(top, commit, slugs) if slugs else {}
        unknown = []
        answered, notify, undelivered, unchecked = stale_pages.judge_answers(
            items, answers, receipts, None, None, files, question_form._page_repo(top), unknown)
        for line in answered + notify + undelivered + unknown:
            if line.startswith(PASSED_ON):
                print(line)
        # the line counts every unread noted answer of the store, and prints only when these writes saved one of them:
        # a later write to its item does not repeat it
        saved = {write["doc_id"] for write in writes if write["collection"] == "answers"}
        noted = stale_pages.noted_answers(*([{"id": key, "data": docs[name][key]} for key in sorted(docs[name])]
                                            for name in JUDGED_DOCS))
        if saved.intersection(key for key, _ in noted):
            print(stale_pages.fan_out_line(noted))
        if unchecked:
            print("note: the store commit holds no step file, so no step lane was checked")
    except Exception as err:  # a Refused from a git read, or a defect in the judge
        print("unknown: what to pass on was not judged (%s: %s)" % (type(err).__name__, err))


def batch_commit(top, branch, read_tip, writes, tip, lines, docs_of, status=None, identity=None):
    """The commit of a session's `writes` and `status` file on `tip`, refused when a doc it touches changed since
    `read_tip`; None when there is no write and the status did not change. `lines` is filled with the write lines of that
    commit, and `docs_of` takes {commit: the store after its writes}. `identity` is not None when the write makes the
    page, and holds what the page takes where meta/page has none; `read_tip` is None for --setup, which reads no doc."""
    paths = sorted({doc_path(write) for write in writes})
    unread = read_tip is None or no_tip(read_tip) and tip is None
    if not unread and (tip is None or run_git(top, ["merge-base", "--is-ancestor", read_tip, tip])[0] != 0):
        raise Refused("tip", "the store branch %s does not hold the commit %s" % (branch, read_tip))
    then, now = ({}, {}) if unread else (blobs(top, read_tip, paths), blobs(top, tip, paths))
    changed = [path for path in paths if then.get(path) != now.get(path)]
    if changed:
        raise Refused("changed", "changed since %s: %s" % (read_tip, ", ".join(changed)))
    status = status if tip is None else new_status(top, tip, status)
    docs = read_docs(top, tip) if tip else {name: {} for name in export_page.COLLECTIONS}
    mark = None
    if identity is not None and not has_page_mark(docs):
        page = docs["meta"].get("page") or {}
        held_identity = page.get("identity")
        added = {"hosted": True}
        if identity or held_identity:
            added["identity"] = dict(identity, **(held_identity or {}))
        mark = {"op": "set", "collection": "meta", "doc_id": "page", "data": dict(page, **added)}
        # a first `set` of meta/page keeps the mark and identity it leaves out
        writes = [dict(write, data=dict(added, **write["data"]))
                  if (write["op"], write["collection"], write["doc_id"]) == ("set", "meta", "page") else write
                  for write in writes]
    if not writes and status is None and mark is None:
        return None
    held = dict(docs[question_form.WAITING_ITEMS])
    new = commit(top, tip, docs, writes, status=status, mark=mark)
    docs_of[new] = docs
    lines[:] = write_lines(docs, writes, held)
    return new


def note(rule, why):
    """Say that a check did not run; the write goes on."""
    print("note: %s: unknown: %s" % (rule, why), file=sys.stderr)


def judge_questions(top, branch, read_tip, writes, started, build, may_be_missing=False):
    """The checks that protect the owner's questions, on a session's item writes, and the review of its item and ask
    replies. Each calls the judge that the ArtifactData hook calls. `started` is the time.monotonic reading the model
    call's limit counts from. `build(tip)` makes the batch's commit on `tip`, or raises the refusal. Raises Refused."""
    items = [write for write in writes if write["collection"] == question_form.WAITING_ITEMS]
    pairs = [(write["op"], write) for write in items]
    ask_pairs = [(write["op"], write) for write in writes if write["collection"] == question_form.WAITING_ASKS]
    if items:
        check_items(top, branch, read_tip, items, pairs)

    # last: a code check, and a refusal the branch tip already shows, come with no model call and spend no grant.
    # `build(tip) and None`: write_store pushes nothing when its build gives no commit.
    review_batch(top, read_tip, pairs, ask_pairs, started,
                 lambda: write_store(top, branch, lambda tip: build(tip) and None, may_be_missing))


def check_items(top, branch, read_tip, items, pairs):
    """The checks of a batch's item writes that make no model call. Raises Refused."""
    import guard_merge  # imported here, so a capture and a write of no item do not load the guard
    import guard_pages
    hit = guard_merge.written_time_hit(guard_merge.DATA_TOOL, {"action": "batch", "writes": items}, top)
    if hit:
        raise Refused("message-time-matches-clock", hit[1])
    try:
        unhomed = question_form.design_file_problems(pairs, top)
    except Exception as err:  # a layout that cannot be read is not judged
        note("mockup-home", "%s: %s" % (type(err).__name__, err))
        unhomed = []
    if unhomed:
        doc_id, slug, problem = unhomed[0]
        raise Refused("mockup-home", "item %s, design %s: %s%s" % (doc_id, slug, problem, guard_pages.MOCKUP_HOME_FIX))
    transcript = swlshiv_precompaction.find_transcript(os.environ.get(lease.LOCAL_ENV) or "")
    rule, matched = question_form.page_label_hit(pairs, transcript, top)
    if rule == question_form.LABELS_UNKNOWN:
        note(question_form.LABELS_RULE, matched)
    elif rule:
        raise Refused(rule, "%s\n%s" % (matched, question_form.PAGE_REASONS[rule]))
    pictured, why = page_check.pictured_items(merged_items(top, branch, read_tip, items))
    if why:
        note("page-item-design", why)
    check_pictures(list(zip(pictured, read_mockups(top, pictured))))


def review_batch(top, read_tip, pairs, ask_pairs, started, preflight):
    """The one review of the (op, write) item `pairs` and ask `ask_pairs`, by the hook's own review. A batch with no
    question and no reply makes no call; one with either runs `preflight` first. A failed judge's alert is printed
    whether the write is then refused or not."""
    judged = question_form.judged_item_writes(pairs, top)
    replies = question_form.reply_item_writes(pairs, top)
    asked = question_form.reply_item_writes(ask_pairs, top)
    if not (judged or replies or asked):
        return
    import call_judge
    ruled = call_judge.reply_rule() if replies or asked else ""  # "" comes with its own stderr line: not judged
    if not ruled:
        replies, asked = [], []
    if not (judged or replies or asked):
        return
    preflight()
    replies += with_ask_words(top, read_tip, asked)  # after preflight, which proves the checkout holds read_tip
    import decision_watch
    session = os.environ.get(lease.LOCAL_ENV)
    import swlshiv_precompaction
    payload = {"session_id": session, "cwd": top, "transcript_path": swlshiv_precompaction.find_transcript(session or "")}
    got = call_judge.review_page_writes(payload, judged, replies, ruled, started)
    alert = decision_watch.with_judge_alert(None)  # None when no judge call failed
    if alert:
        print(alert.get("hookSpecificOutput", {}).get("additionalContext") or alert["systemMessage"], file=sys.stderr)
    if got.context:
        print(got.context, file=sys.stderr)
    if got.rule and not override_lifts(session, got.rule):
        raise Refused(got.rule, "%s %s\n%s" % (got.reason.strip(), call_judge.cite_of(got.rule), override.offer(got.rule)))


def with_ask_words(top, read_tip, entries):
    """The ask reply `entries`, each with the `text` its ask holds in the store at `read_tip`."""
    if not entries:
        return []
    import call_judge
    paths = sorted({doc_path({"collection": question_form.WAITING_ASKS, "doc_id": e["doc_id"]}) for e in entries})
    held = read_docs(top, read_tip, paths)[question_form.WAITING_ASKS]
    found = []
    for entry in entries:
        doc = held.get(entry["doc_id"])
        words = doc.get("text") if isinstance(doc, dict) else None
        if isinstance(words, str) and words.strip():
            found.append(call_judge.with_ask(entry, words))
        else:
            note(call_judge.REPLY_RULE, "ask %s holds no text, so its reply is judged without it" % entry["doc_id"])
            found.append(entry)
    return found


def override_lifts(session, rule):
    """True when the owner's override lifts this refusal of `rule`, which spends a one-act grant. A failed read is no
    lift. Either outcome gets its guard.log line: a typed `override` binds only to a refusal the log holds."""
    try:
        lifted = override.take(session, None, override.now(), rule)
    except Exception:
        lifted = None
    lifts = lifted in override.LIFTS
    try:  # the log line never decides: a grant that take() spent stays a lift
        import guard_core
        guard_core.set_log_session(session)
        guard_core.record("store_write.py", lifted if lifts else "deny", rule, "store write")
    except Exception:
        pass
    if lifts:
        print("note: %s: lifted by the owner's override" % rule, file=sys.stderr)
    return lifts


def merged_items(top, branch, read_tip, writes):
    """{doc id: item as the batch leaves it} of each item whose designs or options `writes` set. The docs are read at
    `read_tip`: batch_commit refuses a batch whose docs changed since."""
    ids = sorted({write["doc_id"] for write in writes
                  if write["op"] in ("set", "update") and not PICTURE_FIELDS.isdisjoint(write["data"])})
    if not ids:
        return {}
    if no_tip(read_tip):
        docs = {name: {} for name in export_page.COLLECTIONS}
    else:
        if run_git(top, ["cat-file", "-e", read_tip + "^{commit}"])[0] != 0:
            fetch_branch(top, branch)
        docs = read_docs(top, read_tip,
                         [doc_path({"collection": question_form.WAITING_ITEMS, "doc_id": i}) for i in ids])
    found = {}
    for doc_id in ids:
        try:
            apply(docs, [write for write in writes if write["doc_id"] == doc_id])
        except Refused:  # batch_commit refuses the same write, under its own code
            continue
        if doc_id in docs[question_form.WAITING_ITEMS]:
            found[doc_id] = docs[question_form.WAITING_ITEMS][doc_id]
    return found


def mockup_at(top, commit, path):
    """The mockup's text at `commit`, or None when no origin ref holds the commit or the commit does not hold `path`."""
    code, out, _ = run_git(top, ["for-each-ref", "--count=1", "--contains=" + commit, "refs/remotes/origin"])
    if code != 0 or not out.strip():
        return None
    code, out, _ = run_git(top, ["cat-file", "blob", "%s:%s" % (commit, path)])
    return out if code == 0 else None


def read_mockups(top, items):
    """[{design slug: mockup text}], one per item, each read at the commit its entry names. Origin is fetched once, on
    the first miss."""
    fetched, found = False, []
    for item in items:
        mockups, designs = {}, item.get("designs")
        for number, entry in enumerate(designs if isinstance(designs, list) else []):
            entry = entry if isinstance(entry, dict) else {}
            commit, path, text = entry.get("commit"), entry.get("file"), None
            if isinstance(commit, str) and FULL_ID.fullmatch(commit) and isinstance(path, str):
                text = mockup_at(top, commit, path)
                if text is None and not fetched:
                    must(top, "unknown", ["fetch", "--quiet", "--no-tags", "origin",
                                          "+refs/heads/*:refs/remotes/origin/*"])
                    fetched, text = True, mockup_at(top, commit, path)
            if text is None:
                raise Refused("design-commit", "item %s, design %d: `commit` must be a full 40-hex id that an origin "
                              "ref holds, with the design's `file` in it. Commit and push the mockup, then name that "
                              "commit." % (item["id"], number + 1))
            if isinstance(entry.get("slug"), str):
                mockups[entry["slug"]] = text
        found.append(mockups)
    return found


def check_pictures(pictured):
    """Run the page's picture check once per (item, mockups), on a copy of page.html whose designData holds them."""
    for index, (item, mockups) in enumerate(pictured):
        try:
            with open(os.path.join(HERE, "page.html"), encoding="utf-8", newline="") as handle:
                page = handle.read()
            start, end = splice.design_span(page, "page.html")
            data = json.dumps(mockups).replace("<", "\\u003c")  # a mockup's own </script> must not end the block
            with tempfile.TemporaryDirectory() as scratch:
                copy = os.path.join(scratch, "page.html")
                with open(copy, "w", encoding="utf-8", newline="") as handle:
                    handle.write('%s<script type="application/json" id="designData">%s</script>%s'
                                 % (page[:start], data, page[end:]))
                code, text = page_check.run_check_designs(copy, item)
        except (Exception, SystemExit) as err:  # design_span exits on a page with no one block
            code, text = 3, "%s: %s" % (type(err).__name__, err)
        if code == 1:
            raise Refused("page-item-design", "item %s: %s (decision page-item-design)" % (item["id"], text))
        left = len(pictured) - index - 1 if code == page_check.CHECK_HUNG else 0  # a hung run ends the batch's checks
        if code != 0:
            unchecked = ", %d item(s) after it not checked" % left if left else ""
            note("page-item-design", "item %s: %s%s" % (item["id"], text, unchecked))
        if code == page_check.CHECK_HUNG:
            return


def newest_at(answer):
    """(epoch seconds, text) of the newest of an answer's `at` and messages[].at, or (None, "") when none is readable."""
    if not isinstance(answer, dict):
        return None, ""
    messages = answer.get("messages")
    nodes = [answer, *(messages if isinstance(messages, list) else [])]
    times = [(stale_pages.parse_utc(node.get("at")), node.get("at")) for node in nodes if isinstance(node, dict)]
    return max((found for found in times if found[0] is not None), default=(None, ""))


def newest_time(answer):
    """The newest of an answer's `at` and messages[].at as epoch seconds, or None when it holds no readable time."""
    return newest_at(answer)[0]


def not_newer(record, held):
    """True when `held` has a time and `record`, which has one, is not newer."""
    found = newest_time(held)
    return found is not None and newest_time(record) <= found


def parked_line(docs, target):
    """True when `target` is `park.<id>` of a line that meta/page holds parked."""
    parked = (docs["meta"].get("page") or {}).get("parked") or []
    return any(isinstance(line, dict) and "park." + str(line.get("id")) == target for line in parked)


def undo_body(body):
    """True for {coll, id, of, prior, at, act?}: no act is an Undo. An ask takes an Undo with a null `prior` alone."""
    act = body.get("act")
    if body.get("coll") not in (ANSWERS, question_form.WAITING_ASKS) or "prior" not in body:
        return False
    if act not in (None, "withdraw", "unwithdraw"):
        return False
    prior, of = body["prior"], body.get("of")
    if body["coll"] == question_form.WAITING_ASKS:
        if act is not None or prior is not None:
            return False
    elif prior is not None and newest_time(prior) is None:
        return False
    if act == "unwithdraw":
        return prior is not None
    return isinstance(of, str) and stale_pages.parse_utc(of) is not None


def undo_writes(docs, target, body):
    """The writes that take back a record. Undo and withdraw act only while the store holds the record `of` names."""
    coll, act, prior = body["coll"], body.get("act"), body["prior"]
    stored = docs[coll].get(target)
    restore = {"op": "set", "collection": coll, "doc_id": target, "data": prior}
    item = docs[question_form.WAITING_ITEMS].get(target)
    last = (item or {}).get("lastAnswer")
    used = prior is not None and not_newer(prior, last)  # the writer read it, so it is not stored again
    if act == "unwithdraw":
        # A ruling (page.html isRuling) is closed, and its overturn is still the owner's to put back.
        is_open = parked_line(docs, target) if target.startswith("park.") else item is not None and (
            item.get("status") != "closed" or item.get("arbiter") is True and prior.get("choice") == "overturn")
        return [restore] if stored is None and is_open and not used else []
    if stored is None or newest_time(stored) != stale_pages.parse_utc(body["of"]):
        return []
    delete = {"op": "delete", "collection": coll, "doc_id": target}
    if act == "withdraw":
        return [delete]
    if prior is not None:
        # A replied follow-up stays stored (stale_pages.py reply batch), so a `prior` that is that record is put back.
        kept = used and prior.get("followup") is True and newest_time({"at": prior.get("at")}) == newest_time({"at": last.get("at")})
        return [restore] if kept or not used else [delete]
    # A message newer than `at` was added over a kept answer, and that answer's receipt still holds.
    added = newest_time({"at": stored.get("at")}) != newest_time(stored)
    if coll == ANSWERS and not added and stored.get("act") != "close" and target in docs["receipts"]:
        return [delete, {"op": "delete", "collection": "receipts", "doc_id": target}]
    return [delete]


def captured_writes(docs, kind, target, body):
    """The writes a page mail makes on `docs`; none when the store already holds what it says."""
    if kind == "undo":
        return undo_writes(docs, target, body)
    missing = Refused("missing", "the store holds no target for this %s mail" % kind)
    if kind == "answer":
        item = docs[question_form.WAITING_ITEMS].get(target)
        if target.startswith("park."):
            if not parked_line(docs, target):
                raise missing
        elif item is None:
            raise missing
        if any(not_newer(body, held) for held in (docs[ANSWERS].get(target), (item or {}).get("lastAnswer"))):
            return []
        return [{"op": "set", "collection": ANSWERS, "doc_id": target, "data": body}]
    if kind == "ask":
        if target in docs[question_form.WAITING_ASKS]:
            return []
        return [{"op": "set", "collection": question_form.WAITING_ASKS, "doc_id": target, "data": body}]
    stored = docs[body["coll"]].get(target)
    if stored is None:
        raise missing
    if stored.get("dismissed") == body["dismissed"]:
        return []
    return [{"op": "update", "collection": body["coll"], "doc_id": target, "data": {"dismissed": body["dismissed"]}}]


def capture(branch, mid, kind, addr, sender, re_id, text):
    """Write one page mail of kind answer, ask, read or undo into the store on `branch`, once per mail id. `addr` is the address
    the mail sits under. A refusal raises Refused. A rerun, or a mail the store is already past, changes no doc; an answer,
    ask or withdraw the store already says still commits, with a `Mail-holds:` line."""
    if not branch:
        raise Refused("store-branch", "a %s mail is taken only with --store-branch <branch>" % kind)
    if not sender.startswith(PAGE_SENDER):
        raise Refused("sender", "only mail from %s is captured" % PAGE_SENDER)
    top = must(os.getcwd(), "shape", ["rev-parse", "--show-toplevel"]).strip()
    slug = mail.repo_slug(top)
    if not slug or addr != "repo/" + slug:  # another repo's page mail must not reach this repo's store
        raise Refused("address", "the mail is not for this checkout's repo")
    check_branch(top, branch)
    try:
        body = json.loads(text)
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise Refused("body", "the body is not a JSON object")
    target = re_id if kind == "answer" else body.get("id")
    if not (isinstance(target, str) and DOC_ID.fullmatch(target)):
        raise Refused("missing" if kind == "answer" else "body", "the %s mail names no doc id" % kind)
    if export_page.kinds_in(mid) or export_page.kinds_in(target):  # both reach the public commit message
        raise Refused("private", "the mail id or the doc id")
    private_scan(body, kind)
    if kind == "answer" and newest_time(body) is None:
        raise Refused("body", "the answer holds no readable time")
    if kind == "read":
        mark = body.get("dismissed", False)
        if body.get("coll") not in MARKED or not (mark is None or isinstance(mark, str)
                                                  and stale_pages.parse_utc(mark) is not None):
            raise Refused("body", "a read mark is {coll: %s, id, dismissed: a time or null}" % " or ".join(MARKED))
    if kind == "undo" and not undo_body(body):
        raise Refused("body", "an undo is {coll: %s or %s, id, of: a time, prior: a record or null, act?}"
                      % (ANSWERS, question_form.WAITING_ASKS))
    check_lease(top)
    line = MAIL_LINE + mid
    record = "withdraw" if kind == "undo" and body.get("act") == "withdraw" else kind
    trailer = line + ("\n%s%s %s" % (RECORD_LINE, record, target) if record in ("answer", "ask", "withdraw") else "")

    landed = {}  # {commit: (the store after it, its writes)}

    def build(tip):
        said = must(top, "unknown", ["log", "--fixed-strings", "--grep=" + line, "--format=%B%x00", tip])
        if any(line in message.splitlines() for message in said.split("\0")):  # a whole line: ids prefix each other
            return None
        docs = read_docs(top, tip)
        writes = captured_writes(docs, kind, target, body)
        if writes:
            new = commit(top, tip, docs, writes, trailer)
            landed[new] = docs, writes
            return new
        # An empty commit, so an earlier mail's uncapture leaves what this later one says too.
        said_already = (record == "ask" or record == "answer" and docs[ANSWERS].get(target) == body
                        or record == "withdraw" and docs[body["coll"]].get(target) is None)
        return commit(top, tip, docs, [], "%s\n%s%s %s" % (line, HELD_LINE, record, target)) if said_already else None

    return push_and_pass_on(top, branch, build, landed)


def withdraw_named(open_mail, coll, target, record):
    """True when an open page `withdraw` mail names `record`. `open_mail` yields (sender, kind, text) per open mail."""
    for sender, kind, text in open_mail:
        try:
            body = json.loads(text)
        except ValueError:
            continue
        if (sender.startswith(PAGE_SENDER) and kind == "undo" and isinstance(body, dict) and undo_body(body)
                and body.get("act") == "withdraw" and body["coll"] == coll and body.get("id") == target
                and stale_pages.parse_utc(body["of"]) == newest_time(record)):
            return True
    return False


def uncapture(branch, mid, addrs, open_mail):
    """Take back what capture wrote for the page mail `mid`, which is in neither mail/ nor done/ under `addrs`: an answer
    or an ask by an Undo, a withdraw by an unwithdraw (undo_writes). `open_mail(addr)` yields (sender, kind, text) of the
    open mail there. -> the pushed sha, or None when there is nothing to write. A refusal raises Refused."""
    top = must(os.getcwd(), "shape", ["rev-parse", "--show-toplevel"]).strip()
    slug = mail.repo_slug(top)
    addr = "repo/%s" % slug
    if not slug or addr not in addrs:  # capture takes this address alone, so another's mail was never looked for
        return None
    check_branch(top, branch)
    line, undone = MAIL_LINE + mid, UNDONE_LINE + mid
    landed = {}

    def build(tip):
        said = must(top, "unknown", ["log", "--fixed-strings", "--grep=" + line, "--grep=" + undone,
                                     "--format=%H%n%B%x00", tip])
        found = None
        for entry in said.split("\0"):
            sha, _, message = entry.lstrip("\n").partition("\n")
            lines = message.splitlines()
            if undone in lines:
                return None
            if line in lines:
                found = next(((sha, *row[len(RECORD_LINE):].split(" ", 1)) for row in lines if row.startswith(RECORD_LINE)),
                             None)
        if found is None:
            return None
        sha, record, target = found
        held = HELD_LINE + "%s %s" % (record, target)
        # A later Withdraw of the record is what was last asked, unless it was taken back too.
        again = RECORD_LINE + "%s %s" % (record, target) if record == "withdraw" else None
        greps = ["--grep=" + text for text in [held] + ([again, UNDONE_LINE] if again else [])]
        said = must(top, "unknown", ["log", "--fixed-strings", *greps, "--format=%B%x00", "%s..%s" % (sha, tip)])
        later = [message.strip().splitlines() for message in said.split("\0")]  # whole lines: ids prefix each other
        dead = {MAIL_LINE + row[len(UNDONE_LINE):] for rows in later for row in rows if row.startswith(UNDONE_LINE)}
        if any(held in rows or again in rows and not dead.intersection(rows) for rows in later):
            return None
        coll = question_form.WAITING_ASKS if record == "ask" else ANSWERS
        parent = read_docs(top, sha + "^")[coll].get(target)
        captured = parent if record == "withdraw" else read_docs(top, sha)[coll].get(target)
        if captured is None or withdraw_named(open_mail(addr), coll, target, captured):
            return None
        check_lease(top)
        if record == "withdraw":
            body = {"coll": coll, "act": "unwithdraw", "prior": captured, "of": None}
        else:
            body = {"coll": coll, "prior": None if record == "ask" else parent, "of": newest_at(captured)[1]}
        docs = read_docs(top, tip)
        writes = undo_writes(docs, target, body)
        if not writes:
            return None
        new = commit(top, tip, docs, writes, undone)
        landed[new] = docs, writes
        return new

    return push_and_pass_on(top, branch, build, landed)


def main(argv):
    parser = argparse.ArgumentParser(prog="store_write.py", allow_abbrev=False)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--tip", help="the store branch commit the caller read, 40 zeros when there is no branch")
    parser.add_argument("--setup", action="store_true", help="make the repo's hosted page and write nothing else")
    parser.add_argument("--writes")
    parser.add_argument("--status", help="the hosted page's Status data, committed as " + STATUS_PATH)
    args = parser.parse_args(argv)
    if args.setup:
        if (args.tip, args.writes, args.status) != (None, None, None):
            parser.error("--setup takes no --tip, --writes or --status")
    elif args.tip is None:
        parser.error("--tip is required")
    elif args.writes is None and args.status is None:
        parser.error("give --writes, --status or both")
    started = time.monotonic()
    try:
        top = must(os.getcwd(), "shape", ["rev-parse", "--show-toplevel"]).strip()
        setting = check_branch(top, args.branch, setup=True)
        if args.setup and not setting:
            if args.branch != layout.DEFAULT_RECORD_BRANCH:
                raise Refused("live-branch", "--setup takes --branch %s, the one branch the hosted page reads"
                              % layout.DEFAULT_RECORD_BRANCH)
            print("already set up: %s holds the page mark" % args.branch)
            return 0
        if not args.setup and not re.fullmatch(r"[0-9a-f]{40,64}", args.tip):
            raise Refused("tip", "--tip is not a full commit sha")
        writes = [] if args.writes is None else load_writes(args.writes)
        status = None if args.status is None else load_status(args.status)
        for write in writes:
            judge(write, top)
        check_lease(top)
        identity = page_identity(top) if setting else None
        lines = []  # of the last commit built, which is the one pushed: a tip never comes back
        built = {}  # {tip: the batch's commit on it}, so the check before the review and the push build it once
        docs_of = {}

        def build(tip):
            if tip not in built:
                built[tip] = batch_commit(top, args.branch, args.tip, writes, tip, lines, docs_of, status, identity)
            return built[tip]

        def push_build(tip):
            """build(tip), with the status file built again when it is stale and no --status was passed. Only the push
            builds it: the check before the review must not spend the review's time on a build. --setup builds none, and
            a branch origin does not have holds no step file."""
            new = build(tip)
            fresh = None if status is not None or args.setup or tip is None else built_status(top, args.branch, tip, docs_of[new])
            if fresh is None:
                return new
            return batch_commit(top, args.branch, args.tip, writes, tip, lines, docs_of, fresh, identity)

        judge_questions(top, args.branch, args.tip, writes, started, build, setting)
        try:
            new = write_store(top, args.branch, push_build, setting)
        except Refused:
            override.give_back()  # the write did not land, so the grant its review spent lifts the next try
            raise
    except Refused as refused:
        print("refused: %s\n%s" % (refused.code, refused.detail))
        return 1
    if new is None:
        print("already set up: %s holds the page mark" % args.branch if args.setup
              else "no commit: %s on %s differs only in build.builtAt" % (STATUS_PATH, args.branch))
        return 0
    print("\n".join([*lines, "wrote %s on %s" % (new, args.branch)]))
    if writes:
        pass_on(top, new, docs_of[new], writes)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
