#!/usr/bin/env python3
"""The store writer: one batch of waiting page writes becomes one pushed commit on a store branch (skill waiting-page,
decision page-moves-off-claude-artifacts, slice 2).

    python3 store_write.py --branch <store branch> --tip <commit the caller read> --writes <file>

Run it in a checkout whose `origin` holds the branch and the `lease/triage` lease. The file holds {"writes": [...]} in the
ArtifactData batch shape (`op` set, update, str_replace or delete; `collection`; `doc_id`; `data` or `file_path`, or
`field`, `old_str`, `new_str`); other keys, and an `if_version`, are ignored: `--tip` is the version check. `update`
replaces top-level keys, and {"__delete__": true} removes one. A `set` that leaves out a stored `dismissed` keeps it. No write deletes an
ask, sets over one the store holds, or changes the owner's `text` of one.

The commit's parent is the branch tip. It holds each doc at waiting/<collection>/<id>.json and waiting/view.json as
view.py reads that commit. No working tree, index, HEAD or local branch moves; one remote-tracking ref is fetched.
A refusal exits 1, prints `refused: <code>` and leaves the branch. Codes: live-branch, shape, answers, dismissed, ask, private,
lease, tip, changed, missing, match, view, collision, push, and the rule name of hooks/question_form.py for a write its
item_hit or park_id_hit refuses; `unknown` for a fetch that failed. The record branch and the default branch are
refused under live-branch, with no flag to lift it.

Cost per call: git processes for the lease read, one fetch, the doc reads, the commit and one push, plus one node start for
the view. A push that loses to another writer repeats the fetch, the reads, the node start and the push, three pushes at
most. No timer, no process left running, no file left behind.
"""
import argparse
import json
import os
import re
import sys
import tempfile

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
import question_form  # noqa: E402  the item and parked-line rules
import view  # noqa: E402  the one home of the view's bytes

STORE_DIR = "waiting"
VIEW_PATH = STORE_DIR + "/" + export_page.VIEW_FILE
OPS = ("set", "update", "str_replace", "delete")
DOC_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")  # one path part; `park.<id>` holds a dot
ANSWERS = "answers"  # the owner's words: a session may only delete one, to close it
PUSHES = 3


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


def check_branch(top, branch):
    """Refuse the record branch, by its default name and by the name the repo's extras file gives it, and the default
    branch, by origin's HEAD and by its usual names: main moves only by pull request."""
    try:
        record = (layout.DEFAULT_RECORD_BRANCH, layout.record_branch(top))
    except layout.LayoutError as err:
        raise Refused("live-branch", "unknown: the record branch name cannot be read: %s" % err)
    base, head = git_reads.read_default_base(top)
    if base is None and head is None:
        raise Refused("live-branch", "unknown: git could not read the default branch")
    default = ["main", "master"] + [name.removeprefix("origin/") for name in (base, head) if name]
    if branch.casefold() in (name.casefold() for name in (*record, *default)):
        raise Refused("live-branch", "%s is the record branch or the default branch, which this writer does not write" % branch)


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


def doc_path(write):
    return "%s/%s/%s.json" % (STORE_DIR, write["collection"], write["doc_id"])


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


def read_docs(top, commit):
    """{collection: {doc id: data}} of the store at `commit`, the shape view.py reads."""
    held = blobs(top, commit, [STORE_DIR + "/" + name for name in export_page.COLLECTIONS])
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
        asked = found.get(key[1]) if key[0] == question_form.WAITING_ASKS else None
        if op == "delete":
            deleted = found.pop(key[1], None) is not None or deleted
        elif op == "set":
            if asked is not None:
                raise Refused("ask", "no session replaces an ask, so use update: %s" % key[1])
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
        if isinstance(asked, dict) and op in ("update", "str_replace") and found[key[1]].get("text") != asked.get("text"):
            raise Refused("ask", "no session changes the text of an ask: %s" % key[1])
    return touched, deleted


def commit(top, tip, writes):
    """The sha of one commit on `tip` that holds `writes` and the view of its own store."""
    docs = read_docs(top, tip)
    touched, deleted = apply(docs, writes)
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
    message = "%sstore write: %s" % ("DELETE: " if deleted else "", ", ".join("%s/%s" % key for key in sorted(touched)))
    cache = must(top, "push", ["rev-parse", "--absolute-git-dir"]).strip()
    try:
        return mail.commit_tree(dict(os.environ, MAILBOX_CACHE=cache), tip, adds, removes, message)
    except mail.MailError as err:
        raise Refused("push", "the commit was not made: %s" % err)


def write_store(top, branch, read_tip, writes):
    """Push the commit, again on the new tip when another writer got there first. -> the pushed sha."""
    ref, tracking = "refs/heads/" + branch, "refs/remotes/origin/" + branch
    paths = sorted({doc_path(write) for write in writes})
    for _ in range(PUSHES):
        must(top, "unknown", ["fetch", "--quiet", "--no-tags", "origin", "+%s:%s" % (ref, tracking)])
        tip = must(top, "unknown", ["rev-parse", "--verify", tracking + "^{commit}"]).strip()
        if run_git(top, ["merge-base", "--is-ancestor", read_tip, tip])[0] != 0:
            raise Refused("tip", "the store branch %s does not hold the commit %s" % (branch, read_tip))
        then, now = blobs(top, read_tip, paths), blobs(top, tip, paths)
        changed = [path for path in paths if then.get(path) != now.get(path)]
        if changed:
            raise Refused("changed", "changed since %s: %s" % (read_tip, ", ".join(changed)))
        new = commit(top, tip, writes)
        code, out, said = run_git(top, ["push", "--porcelain", "origin", "%s:%s" % (new, ref)])
        if code == 0:
            return new
        lost = any(line.startswith("!") and "[rejected]" in line and ("fetch first" in line or "non-fast-forward" in line)
                   for line in out.splitlines())
        if not lost:
            raise Refused("push", mail.reason(said + out))
    raise Refused("collision", "other writers landed first %d times" % PUSHES)


def main(argv):
    parser = argparse.ArgumentParser(prog="store_write.py", allow_abbrev=False)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--tip", required=True, help="the store branch commit the caller read")
    parser.add_argument("--writes", required=True)
    args = parser.parse_args(argv)
    try:
        top = must(os.getcwd(), "shape", ["rev-parse", "--show-toplevel"]).strip()
        check_branch(top, args.branch)
        if not re.fullmatch(r"[0-9a-f]{40,64}", args.tip):
            raise Refused("tip", "--tip is not a full commit sha")
        writes = load_writes(args.writes)
        for write in writes:
            judge(write, top)
        check_lease(top)
        new = write_store(top, args.branch, args.tip, writes)
    except Refused as refused:
        print("refused: %s\n%s" % (refused.code, refused.detail))
        return 1
    print("wrote %s on %s" % (new, args.branch))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
