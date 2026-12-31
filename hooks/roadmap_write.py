"""roadmap-write: fixed verbs that commit and push the record branch (ruling own-record-writes-and-long-jobs-leave-triage).

No model runs here. Only the holder of lease/triage may use it: the pre-tool guard does not see the push a script makes, so
the script reads the lease itself. A write is one commit built on origin's record branch tip with a temp index, so no
working tree is read or changed. A push that loses to another writer is built again on the new tip.

  roadmap-write close STEP --proof TEXT
  roadmap-write add STEP --title T --why W --source S [--note N] [--phase P] [--repo OWNER/NAME]
  roadmap-write set STEP FIELD=VALUE ...      status, lane, wait (JSON), phase, note, blockedBy (comma list); empty drops it
  roadmap-write note STEP TEXT                adds TEXT to the step's note
  roadmap-write ruling ID --title T --ruling R --quote Q --source S (--supersedes ID ... | --supersedes-none WHY)
                [--step STEP] [--at ISO]
  roadmap-write push-export                   pushes the export's own unpushed commits of this checkout

Each verb takes --dir CHECKOUT (default: the current folder). Exit 0 done, 1 refused.
Cost per call: one process, the lease read, one fetch, a few git reads, one commit and one push. No file left behind.
"""
import argparse
import datetime
import importlib.util
import json
import os
import re
import sys

HOOKS = os.path.dirname(os.path.realpath(__file__))
SKILLS = os.path.join(HOOKS, "..", "skills")
for folder in (HOOKS, os.path.join(HOOKS, "..", "lint"), os.path.join(SKILLS, "waiting-page")):
    sys.path.insert(0, folder)

import export_page  # noqa: E402  the one home of the export's commit subjects
import layout  # noqa: E402  the record branch name and the export folders
import mail  # noqa: E402  commit_tree: a commit from a temp index, no working tree
import ruled_store  # noqa: E402  the one home of a ruling entry's shape
import store_write  # noqa: E402  write_store, the fetch, build and push loop, and the lease check
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch

STEPS = ruled_store.STEP_DIR
RULINGS = ruled_store.STORE_DIR
BUILD = "roadmap/build.py"  # the record branch's own build script, which holds its note cap
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
FIELDS = ("status", "lane", "wait", "phase", "note", "blockedBy")
Refused = store_write.Refused
SKILL_BUILD = os.path.join(HOOKS, "..", "skills/roadmap/build.py")


def statuses():
    """The step statuses `set` takes: the roadmap build's own list, bar `done`, which comes by `close` with its proof."""
    spec = importlib.util.spec_from_file_location("roadmap_build", SKILL_BUILD)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return tuple(word for word in build.KNOWN_STATUS if word != "done")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def show(top, tip, path):
    """The text of `path` at `tip`, or None when the tip holds no such file."""
    if store_write.run_git(top, ["cat-file", "-e", "%s:%s" % (tip, path)])[0]:
        return None
    return store_write.must(top, "unknown", ["show", "%s:%s" % (tip, path)])


def read_step(top, tip, step):
    text = show(top, tip, STEPS + step + ".json")
    if text is None:
        raise Refused("missing", "no step %s on the record branch" % step)
    return json.loads(text)


def dump(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def check_note(top, tip, old, new):
    """Refuse a note the branch's own pre-commit check would refuse: an open note over its cap that grows. `commit-tree` runs
    no hook, so the cap and the word count are read from the tip's build script. A branch with no cap passes."""
    text = show(top, tip, BUILD)
    if text is None or new.get("status") == "done":
        return
    space = {"__file__": os.path.join(top, BUILD), "__name__": "record_build"}
    exec(compile(text, BUILD, "exec"), space)
    if "NOTE_WORDS" not in space:
        return
    words = space["note_words"](new)
    if words > space["NOTE_WORDS"] and not (old and old.get("status") != "done" and space["note_words"](old) >= words):
        raise Refused("note", "the note has %d words, over the cap of %d" % (words, space["NOTE_WORDS"]))


def append(note, text):
    return (note.rstrip() + " " + text) if note and note.strip() else text


def origin_repo(top):
    url = store_write.must(top, "unknown", ["remote", "get-url", "origin"]).strip()
    found = re.search(r"([^/:]+/[^/]+?)(?:\.git)?/?$", url)
    return found.group(1) if found else ""


def step_change(args, top, tip):
    """(path, data, message) of a verb that writes one step file."""
    path = STEPS + args.step + ".json"
    if args.verb == "add":
        if show(top, tip, path) is not None:
            raise Refused("exists", "step %s is already on the record branch" % args.step)
        old = None
        new = {"id": args.step, "title": args.title, "status": "todo", "repo": args.repo or origin_repo(top),
               "phase": args.phase, "owner": "triage", "blockedBy": [], "why": args.why, "source": args.source,
               "note": args.note}
    else:
        old = read_step(top, tip, args.step)
        new = dict(old)
    if args.verb == "close":
        new["status"] = "done"
        new["note"] = append(new.get("note"), "Done: " + args.proof)
        new.pop("wait", None)
    elif args.verb == "note":
        new["note"] = append(new.get("note"), args.text)
    elif args.verb == "set":
        for pair in args.pairs:
            field, sep, value = pair.partition("=")
            if not sep or field not in FIELDS:
                raise Refused("field", "%r is not FIELD=VALUE with FIELD one of %s" % (pair, ", ".join(FIELDS)))
            if field == "status" and value not in statuses():
                raise Refused("field", "status is one of %s; `close` sets done, with its proof" % ", ".join(statuses()))
            if not value:
                new.pop(field, None)
            elif field == "wait":
                try:
                    new[field] = json.loads(value)
                except ValueError:
                    raise Refused("field", "wait takes JSON")
            elif field == "blockedBy":
                new[field] = [part.strip() for part in value.split(",") if part.strip()]
            else:
                new[field] = value
    new["updatedAt"] = now()
    check_note(top, tip, old, new)
    return path, new, "%s step %s" % ({"close": "Close", "add": "File", "set": "Set", "note": "Note on"}[args.verb], args.step)


def ruling_change(args, top, tip):
    path = RULINGS + args.step_or_id + ".json"
    if show(top, tip, path) is not None:
        raise Refused("exists", "ruling %s is already filed" % args.step_or_id)
    entry = {"id": args.step_or_id, "at": args.at or now(), "title": args.title, "ruling": args.ruling, "quote": args.quote,
             "source": args.source, "status": "open", "supersedes": args.supersedes or []}
    if args.supersedes_none:
        entry["supersedes_none"] = args.supersedes_none
    if args.step:
        entry["step"] = args.step
    problems = ruled_store.check_entry(entry)
    if problems:
        raise Refused("ruling", "; ".join(problems))
    return path, entry, "File ruling %s" % args.step_or_id


def export_folders(top):
    """The folders an export commit may write: each artifact's export folder, and the data folder, for the steps it settles."""
    found = [entry["export"] for entry in layout.artifacts(top) if entry.get("export")]
    return tuple(folder.rstrip("/") + "/" for folder in found + ["waiting", ruled_store.DATA_DIR])


def push_export(top, branch):
    """Push this checkout's commits that origin's record branch lacks, when each is an export commit: one parent, the
    export's own subject, and paths in an export's folders. -> the pushed sha, or None when there is nothing to push."""
    tracking = store_write.fetch_branch(top, branch)
    head = store_write.must(top, "unknown", ["rev-parse", "--verify", "HEAD^{commit}"]).strip()
    rows = store_write.must(top, "unknown", ["rev-list", "--parents", "%s..%s" % (tracking, head)]).split("\n")
    rows = [row.split() for row in rows if row]
    if not rows:
        return None
    folders = export_folders(top)
    for row in rows:
        subject = store_write.must(top, "unknown", ["log", "-1", "--format=%s", row[0]]).strip()
        paths = store_write.must(top, "unknown",
                                 ["diff-tree", "--no-commit-id", "--no-renames", "-r", "--name-only", "-z", row[0]]).split("\0")
        if len(row) != 2 or not export_page.EXPORT_SUBJECT.fullmatch(subject) \
                or not all(path.startswith(folders) for path in paths if path):
            raise Refused("export", "commit %s (%s) is no export commit" % (row[0][:9], subject))
    code, out, said = store_write.run_git(top, ["push", "--porcelain", "origin", "%s:refs/heads/%s" % (head, branch)])
    if code:
        raise Refused("push", "%s Run `git pull --rebase origin %s`, then retry." % (mail.reason(said + out), branch))
    return head


def parse(argv):
    parser = argparse.ArgumentParser(prog="roadmap-write", description="Write the record branch by fixed verbs.")
    verbs = parser.add_subparsers(dest="verb", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--dir", default=".")
    close = verbs.add_parser("close", parents=[common])
    close.add_argument("step")
    close.add_argument("--proof", required=True)
    add = verbs.add_parser("add", parents=[common])
    add.add_argument("step")
    for name in ("--title", "--why", "--source"):
        add.add_argument(name, required=True)
    add.add_argument("--note", default="")
    add.add_argument("--phase", default="now")
    add.add_argument("--repo")
    change = verbs.add_parser("set", parents=[common])
    change.add_argument("step")
    change.add_argument("pairs", nargs="+")
    note = verbs.add_parser("note", parents=[common])
    note.add_argument("step")
    note.add_argument("text")
    ruling = verbs.add_parser("ruling", parents=[common])
    ruling.add_argument("step_or_id", metavar="id")
    for name in ("--title", "--ruling", "--quote", "--source"):
        ruling.add_argument(name, required=True)
    ruling.add_argument("--supersedes", nargs="+")
    ruling.add_argument("--supersedes-none")
    ruling.add_argument("--step")
    ruling.add_argument("--at")
    verbs.add_parser("push-export", parents=[common])
    args = parser.parse_args(argv)
    for slug in (getattr(args, "step", None), getattr(args, "step_or_id", None)):
        if slug is not None and not SLUG.fullmatch(slug):
            parser.error("%r is not a slug" % slug)
    return args


def run(args):
    top = store_write.must(args.dir, "unknown", ["rev-parse", "--show-toplevel"]).strip()
    store_write.check_lease(top)
    branch = layout.record_branch(top)
    if args.verb == "push-export":
        head = push_export(top, branch)
        return "roadmap-write: " + ("pushed %s to %s" % (head[:9], branch) if head else "nothing to push")
    said = []

    def build(tip):
        path, data, message = (ruling_change if args.verb == "ruling" else step_change)(args, top, tip)
        said[:] = [message]
        cache = store_write.must(top, "push", ["rev-parse", "--absolute-git-dir"]).strip()
        return mail.commit_tree(dict(os.environ, MAILBOX_CACHE=cache), tip, {path: dump(data)}, [], message)

    new = store_write.write_store(top, branch, build)
    return "roadmap-write: %s, pushed %s to %s" % (said[0], new[:9], branch)


def main(argv=None):
    args = parse(sys.argv[1:] if argv is None else argv)
    try:
        print(run(args))
    except (Refused, mail.MailError, layout.LayoutError) as err:
        said = "%s: %s" % (err.code, err.detail) if isinstance(err, Refused) else str(err)
        print("roadmap-write: refused: " + said, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    utf8_streams.force_utf8_streams()
    sys.exit(main())
