#!/usr/bin/env python3
"""The one reader of the ruled store: the owner's rulings that main has not yet taken in. Standard library only.

    python3 lint/ruled_store.py --session-line REPO [SHARE]   the lines the session-start hook prints, or nothing;
                                                      with a SHARE, stdin holds the text printed before them
    python3 lint/ruled_store.py list REPO             every open entry in full
    python3 lint/ruled_store.py check REPO            exit 1 on a store problem (check_store), exit 3 and a line that
                                                      starts "unknown" when the store cannot be read

The store is the folder roadmap/rulings on origin's record branch of REPO (store_ref), one JSON file per ruling. An entry holds `id`,
`at` (ISO 8601 with a zone), `ruling`, `source`, `status` ("open" or "closed"), `supersedes` (a list of
{"kind", "ref"}) or `supersedes_none` (the reason it supersedes nothing; a reason that starts with "unread" means
triage has not read it yet), and optionally `quote` (the owner's own words), `step` (the roadmap step that lands the
ruling), `lands_in` ({"path", "contains"}) and `scope` ({"visibility": "public" or "private", "repos": [names]}).
check_entry validates the whole scope. in_scope(entry, repo) reads only the visibility; no reader uses `repos` yet.

An entry is open until its ruling is on main. It closes when `status` is "closed", when the text of
`lands_in.contains` is found, whitespace-normalised, in the blob of `lands_in.path` on origin/main, or when every step it
names (`step`, or each of `steps`) has ended, done or dropped, on origin's record branch (open_entries). Triage writes
the entries, and the restart plan cites them. The decision record is ruled-store-one-home.

ENTRIES_LIFT_GUARDS is the one switch. True (decision ruled-store-one-home) lets an entry govern the guard rules it
names in its `supersedes` (kind "guard-rule"). ruling_for_guard(rule id, entries) returns the newest entry that governs
that rule, or None. An entry governs only when its status is "open", check_entry flags nothing in it, it is not
unchecked, and its steps have not all ended (the lookups read that from the step `statuses` a caller passes).
guard_ruling_line(entry) words the note a guard prints when it lets the ruled act through. False makes every entry
text only. A guard rule id is the first token of the ref, with a trailing ":" cut, in kebab-case
(guard_rule_id); a ref with no such token names no rule.

An entry whose store file was added or changed in a commit on origin's record branch made at or after CUTOFF_AT must name what it
supersedes when the kind is "ruling": the first token of the ref is the exact `id` of an entry in the store whose `at` is
strictly earlier than its own (check_store). A file last changed before CUTOFF_AT is not checked. `check` reads that
scope with one `git log --diff-merges=first-parent` over the store folder, filtered by commit date here: a merge counts
only what it adds to the store ref's main line. A pure rename (same text, new name) is not a change to an entry whose file was already old; a rename with edits is. A failed log, or a shallow repo (its log ends early), reads unknown,
like an unreadable store; `check` then names the cause in its unknown line.

Cost: this module keeps no process. A git start through _git stops on a hang and writes the hang stop's temp files
(hooks/_nowindow.py); it writes no other file. ruled_entries starts two read-only git processes
(one ls-tree, one cat-file --batch). ref_data_texts starts one ls-tree per folder and one cat-file --batch; blob_texts
starts that one cat-file --batch, and none for no names. Neither batch has a timeout; ruled_entries' stops on a hang, and
blob_texts' only for a caller that passes `hang`. A reader
whose empty answer means "not there" (step_slugs, ruling_names, ref_files, ref_holds, and
blob_texts when `hang` is passed) raises _nowindow.ChildHung for a stopped read. tree_data_texts starts no process.
step_records starts two: one ls-tree, then one cat-file --batch (none when the folder holds no step). open_entries starts one more cat-file --batch when an open entry names
`lands_in`, and one more when a kept entry names a step. check_store adds, only when the store has entries, one rev-parse (the shallow test) and one git log (oldest first, renames detected, same process), and,
only when an open entry names a `step`, one more cat-file --batch; its listing, when it fails, costs one more
rev-parse, to tell a missing ref from a lost commit or tree. step_blob starts one cat-file --batch, step_slugs one ls-tree, ref_holds one cat-file, ruling_names up to two (and two read_store reads for an alias), step_files_at one ls-tree and one cat-file --batch, and ruling_file_count
one ls-tree. step_folder reads one env value. folder_step_files starts
no process: it lists its folder once and reads each `*.json` file in it. has_step starts none: one stat. record_refs and store_ref read the repo's layout extras file and
start no git, so a call here with no ref reads that file first; record_lines and has_ruling start no process themselves (their caller's run starts the one git grep or git cat-file); step_path, step_slug and ruling_path read
nothing. A missing ref, a missing folder or a failed git start
gives [], never an error. store_commit starts one rev-parse; read_store reads the store at any ref, a commit included. read_store_at_commit adds, only when the recorded
commit is missing, at most one `git fetch origin <record branch>` per process, run once more on a lost ref lock (hooks/git_reads.py retry_lock_loss; stopped only on a hang, output kept on stderr).

An unchecked entry (`supersedes_none` starts with "unread": triage has not read what it supersedes) informs a session
and is marked "(unchecked, not law)" in the past-ruling search. It never governs a guard: ruling_for_guard and
lifted_guards skip it, even when it lists a guard ref.
"""
import contextlib
import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.realpath(__file__))
# A caller that already put hooks/ on the path (report_guard puts a stamped guard.d copy first) keeps its order: this
# module adds hooks/ last, and only when _nowindow is not importable yet, as a script run from lint/ needs. The limits
# module takes the same fallback, but only when a path list is cut (_path_batches): a hook that imports this
# module through question_form must load with no limits module.
HOOKS = os.path.join(HERE, "..", "hooks")
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:
    sys.path.append(HOOKS)
    import _nowindow  # noqa: E402

ENTRIES_LIFT_GUARDS = True  # an open entry governs the guard rules it names
MAIN_REF = "origin/main"
STORE_DIR = "roadmap/rulings/"
DATA_DIR = "roadmap/data/"  # the roadmap's data folders (steps, topics, meta) on origin's record branch
ENDED_STEP = ("done", "dropped")  # the step statuses that close an entry; "folded" does not
STEP_DIR = DATA_DIR + "steps/"  # one JSON file per roadmap step on origin's record branch; its `status` is "done" once landed
STEP_SLUG = re.compile(r"^[\w.-]+$")
STEP_FOLDER_ENV = "ROADMAP_STEPS_FOLDER"  # names a checkout's copy of the step folder, for a reader that starts no git
RULE_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
STATUSES = ("open", "closed")
REQUIRED = ("id", "at", "ruling", "source")
SCOPE_KEYS = ("visibility", "repos")
SESSION_ENTRIES = 5  # entry lines after the header; with the header and the command line, at most 7 of the 8 allowed
RULING_CUT = 100
REF_CUT = 80
# What git prints for a folder that is no repository, or has no such ref or step folder. git words a `.git` file that
# points nowhere in one of the first two ways, by version.
NO_STEPS_STDERR = (b"not a git repository", b"gitfile does not point to a valid repository", b"Not a valid object name")
# The two step-read states that mean git gave no answer at all.
TIMED_OUT, NOT_STARTED = "unreadable: git timed out", "unreadable: git did not start"
_fetched = False  # set once the process has run its one store fetch (_fetch_store_ref)
# A git start must read REPO, never an outer repo that a hook or CI step points at through these.
STRIPPED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE")
_FAR_PAST = datetime.min.replace(tzinfo=timezone.utc)
# A store file last changed in a commit before this instant keeps the refs it was written with; the ruling-ref rule
# starts here (owner grant, waiting-page item 877 option a; scope by commit, item 881 b).
CUTOFF_AT = datetime(2026, 11, 15, 11, 33, tzinfo=timezone(timedelta(hours=-6)))
EXIT_UNKNOWN = 3  # the store could not be read: neither clean nor flawed
# The cause `check` names in its unknown line, one per way the store or its history fails to read.
CAUSE_NO_GIT = "git cannot start or timed out"
CAUSE_LOST_TREE = "the store ref resolves but its commit or rulings tree is lost"
CAUSE_LOST_BLOB = "the object of a ruling file is lost"
CAUSE_NO_BLOBS = "git could not read the ruling files"
CAUSE_SHALLOW = "the repo is shallow, so the store's history ends early"
CAUSE_NO_SHALLOW_TEST = "git could not say whether the repo is shallow"
CAUSE_NO_LOG = "git log of the store failed (a lost commit in its history, or git older than 2.31)"
CAUSE_ERROR = "an error while reading the store"


REF_LINE = re.compile(r"^[^:]+:" + re.escape(STORE_DIR) + r"([^:/]+)\.json:(.*)$")  # <ref>:<path>:<line>
SHA = re.compile(r"[0-9a-f]{40}")  # a full commit id: the only commit a read may be held for, since a ref can move


def _window():
    """The silence that ends one git start: hooks/git_reads.py `silence_window`, the hook's window unless the caller set one.
    The default stop where git_reads is not there (a fixture tree)."""
    try:
        import git_reads
    except ImportError:
        return _nowindow.hang_seconds_default()
    return git_reads.silence_window()


def _outside_hook():
    """The bound of a `check` or `list` run, which is no hook: its reads stop on a hang at the default."""
    try:
        import git_reads
    except ImportError:
        return contextlib.nullcontext()
    return git_reads.reads_bounded(hang=_nowindow.hang_seconds_default())


def _git_or_hung(repo_dir, args, text=None):
    """_git for a reader whose empty answer means "not there": a start the hang stop ended raises _nowindow.ChildHung,
    so the caller cannot read it as that."""
    env = {key: value for key, value in os.environ.items() if key not in STRIPPED}
    try:
        done = _nowindow.run(["git", "-C", repo_dir] + list(args), input=text, capture_output=True, env=env,
                             hang=_window())
    except _nowindow.ChildHung:
        raise
    except (OSError, subprocess.SubprocessError, ValueError):
        return None, b""
    return done.returncode, done.stdout


def _git(repo_dir, args, text=None):
    """(exit code, stdout bytes) of one git start in repo_dir, stopped only on a hang. The code is None when git cannot start
    or is stopped."""
    try:
        return _git_or_hung(repo_dir, args, text)
    except _nowindow.ChildHung:
        return None, b""


def _batch_blobs(repo_dir, specs, missing=None, failed=None, stops=False):
    """{spec: bytes} for each `ref:path` spec that names a blob, from one cat-file --batch. A missing spec is absent
    from the answer. Returns {} when git fails. A caller that must tell a lost object from a path that is not there
    passes a list as `missing`: it gets each spec that cat-file answered "missing" or did not answer at all. A caller that
    must tell a failed git start from a settled answer passes a list as `failed`: it gets True when git did not exit 0.
    With `stops` a read the hang stop ended raises (_git_or_hung)."""
    if not specs:
        return {}
    read = _git_or_hung if stops else _git
    code, out = read(repo_dir, ["cat-file", "--batch"], ("\n".join(specs) + "\n").encode("utf-8"))
    found, pos = {}, 0
    if code != 0:
        if failed is not None:
            failed.append(True)
        return found
    for index, spec in enumerate(specs):
        end = out.find(b"\n", pos)
        if end < 0:
            if missing is not None:
                missing.extend(specs[index:])  # a cut-short answer reads none of the specs after it
            break
        head = out[pos:end].split()
        pos = end + 1
        if len(head) == 3 and head[1] == b"blob" and head[2].isdigit():
            size = int(head[2])
            found[spec] = out[pos:pos + size]
            pos += size + 1  # the blob is followed by one newline
        elif missing is not None and head[-1:] == [b"missing"]:
            missing.append(spec)
    return found


def ruling_path(rid):
    """The path in the store's tree of the file of ruling `rid`."""
    return STORE_DIR + rid + ".json"


def has_ruling(commit, rid, run):
    """True when `commit` holds the file of ruling `rid`. `run(argv)` is the caller's git start: it returns (exit code, text)."""
    return run(["cat-file", "-e", commit + ":" + ruling_path(rid)])[0] == 0


def parse_at(value):
    """The aware datetime of an ISO 8601 `at`, or None when it is unreadable or has no zone."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def entry_instant(entry):
    return parse_at(entry.get("at")) or _FAR_PAST


def store_ref(repo_dir):
    """("origin/<branch>", None) for the record branch of repo_dir (record_refs), the ref that holds the ruled store and
    the steps, or (None, "unreadable: <why>"). repo_dir is the repository root: from a subfolder the extras file is not
    found and the default branch is named. Starts no git and does not say whether the ref exists."""
    refs, why = record_refs(repo_dir)
    return (None, why) if why else (refs[0].removeprefix("refs/remotes/"), None)


def store_name(repo_dir):
    """The store ref of repo_dir as a message names it, also when its key cannot be read."""
    ref, why = store_ref(repo_dir)
    return ref or "origin's record branch (%s)" % why


def _load(repo_dir, ref, strict=False, stops=False):
    """(entries, state, bad, files, cause) of the store at `ref` in repo_dir. `bad` lists a problem line for each store
    file that is not a JSON object; `files` is each entry's path in the store, in the order of `entries`; `cause` says
    why the state is "unreadable", else "". `strict` is the `check` read. It makes a listing that fails on a ref that
    resolves read "unreadable" (a lost commit or tree), at the cost of one rev-parse, and a lost blob of any one entry
    read "unreadable". Without it that listing reads "absent" and a lost blob is skipped while others read, so the
    session-start hook starts no extra git process and still shows the rest. A `ref` of None is store_ref's, and a key
    that gives none reads "unreadable". With `stops` a read the hang stop ended raises. See read_store for the rest."""
    try:
        if ref is None:
            ref, why = store_ref(repo_dir)
            if why:
                return [], "unreadable", [], [], why
        read = _git_or_hung if stops else _git
        code, listing = read(repo_dir, ["ls-tree", "-z", "--name-only", ref, STORE_DIR])
        if code is None:
            return [], "unreadable", [], [], CAUSE_NO_GIT
        names = [n.decode("utf-8", "replace") for n in listing.split(b"\0") if n.endswith(b".json")]
        if code != 0:
            # The ref is read without a peel: a ref whose commit is lost still resolves, and only a ref that does not
            # resolve at all is absent.
            lost = strict and _git(repo_dir, ["rev-parse", "--verify", "--quiet", ref])[0] == 0
            return [], "unreadable" if lost else "absent", [], [], CAUSE_LOST_TREE if lost else ""
        if not names:
            return [], "absent", [], [], ""
        specs = ["%s:%s" % (ref, name) for name in names]
        missing = []
        blobs = _batch_blobs(repo_dir, specs, missing, stops=stops)
        if missing and (strict or not blobs):
            return [], "unreadable", [], [], CAUSE_LOST_BLOB
        if not blobs:
            return [], "unreadable", [], [], CAUSE_NO_BLOBS
        entries, bad = [], []
        for name, spec in zip(names, specs):
            if spec not in blobs:
                continue
            try:
                body = json.loads(blobs[spec].decode("utf-8"))
            except ValueError:
                bad.append("%s is not valid JSON" % name)
                continue
            if isinstance(body, dict):
                entries.append((body, name))
            else:
                bad.append("%s is not a JSON object" % name)
        entries.sort(key=lambda pair: entry_instant(pair[0]))
        return [e for e, _n in entries], "ok", bad, [n for _e, n in entries], ""
    except _nowindow.ChildHung:
        raise  # only a `stops` read raises it
    except Exception:
        return [], "unreadable", [], [], CAUSE_ERROR


def store_commit(repo_dir, ref=None):
    """The 40-hex commit that `ref` (the store ref when None) names in repo_dir, or None when it names no commit, git
    fails, or the record branch key gives no store ref."""
    if ref is None:
        ref = store_ref(repo_dir)[0]
        if ref is None:
            return None
    code, out = _git(repo_dir, ["rev-parse", "--verify", "--quiet", ref + "^{commit}"])
    found = out.decode("utf-8", "replace").strip()
    return found if code == 0 and SHA.fullmatch(found) else None


ABSENT = "absent"  # a path state: the commit's tree does not list the path
UNREADABLE = "unreadable"  # a path state: git cannot say, or the tree lists the path and its blob is lost


def states_at_commit(repo_dir, commit, paths, failed=None):
    """{path: state} for each of `paths` at `commit` in repo_dir, in order, read with one cat-file --batch. The state is
    the file's bytes, ABSENT for a path the commit does not hold, or UNREADABLE when git cannot answer, the tree is
    lost, or the tree lists the path and its blob is lost. It never fetches. A caller that must tell a failed git start
    from a settled answer passes a list as `failed`: it gets True for each git start that did not exit 0."""
    paths = list(dict.fromkeys(paths))
    specs = ["%s:%s" % (commit, path) for path in paths]
    blobs = _batch_blobs(repo_dir, specs, failed=failed)
    states = {path: blobs[spec] for path, spec in zip(paths, specs) if spec in blobs}
    left = [path for path in paths if path not in states]
    # cat-file says "missing" for an absent path and for a lost tree alike, so the tree is listed to tell them apart.
    ls_tree = ["--literal-pathspecs", "ls-tree", "-z", "--name-only", commit, "--"]
    for chunk in _path_batches(repo_dir, ls_tree, left):
        code, out = _git(repo_dir, ls_tree + chunk)
        if code != 0 and failed is not None:
            failed.append(True)
        listed = {name.decode("utf-8", "replace") for name in out.split(b"\0") if name}
        # A name this chunk did not ask for cannot be matched to a path, so the whole chunk reads unreadable.
        for path in chunk:
            states[path] = UNREADABLE if code != 0 or path in listed or not listed <= set(chunk) else ABSENT
    return {path: states[path] for path in paths}


def files_at_commit(repo_dir, commit, paths):
    """({path: bytes}, state) for the `paths` that `commit` holds in repo_dir, read with one cat-file --batch. A path the
    commit does not hold is left out and the state stays "ok". The state is "unreadable" when git cannot answer, the
    commit's files cannot be read (a lost tree), or a path the tree lists has a lost blob: a path absent from the answer
    is then not an absent file. It never fetches."""
    states = states_at_commit(repo_dir, commit, paths)
    found = {path: state for path, state in states.items() if isinstance(state, bytes)}
    return found, "unreadable" if any(state == UNREADABLE for state in states.values() if isinstance(state, str)) else "ok"


def is_shallow(repo_dir):
    """True when repo_dir is a shallow clone, False when it is not, None when git cannot say. A shallow log ends at the
    boundary commit, so it names the boundary, not the true last touch of a path."""
    code, out = _git(repo_dir, ["rev-parse", "--is-shallow-repository"])
    if code != 0:
        return None
    return {b"true": True, b"false": False}.get(out.strip())


def _path_batches(repo_dir, args, paths):
    """`paths` split into lists whose git start (`git -C repo_dir <args> <batch>`) stays under the command-line limit
    (hooks/cmdline_chunks.py). git status takes no pathspec file, so a long list cannot ride on stdin."""
    try:
        import cmdline_chunks  # the one home of the cut; read when a list is cut, never at import
    except ImportError:
        sys.path.append(HOOKS)
        import cmdline_chunks  # noqa: E402
    return cmdline_chunks.chunks(["git", "-C", repo_dir] + list(args), paths)


def last_commit_touching(repo_dir, ref, paths):
    """(commit, state) for the newest commit reachable from `ref` that touched one of `paths` in repo_dir. The commit is
    the 40-hex sha, or None when no commit touched any of them (an empty `paths` is no filter: it gives the newest
    commit on `ref`). The state is "unreadable" when git cannot answer. Each path is literal: a `*` in it is no glob. A
    path that was deleted counts: the deleting commit touched it. One git start answers for any list length."""
    # The revision and paths go on stdin, not argv: a long list passes the Windows command-line limit. One call also
    # keeps history simplification whole; run per batch of paths, it hides a merge commit that touches paths of
    # several batches. Stdin carries one path per line, so a path with a newline would read as two paths; record paths
    # have none.
    text = ("\n".join([ref, "--"] + list(paths)) + "\n").encode("utf-8")
    code, out = _git(repo_dir, ["--literal-pathspecs", "log", "-1", "--format=%H", "--stdin"], text)
    if code != 0:
        return None, "unreadable"
    found = out.decode("utf-8", "replace").strip()
    return (found if SHA.fullmatch(found) else None), "ok"


def uncommitted_paths(repo_dir, paths):
    """The paths git status lists as changed under `paths` in repo_dir (staged, unstaged or untracked, each file named),
    [] when none, or None when git cannot answer. Each path is literal: a `*` in it is no glob. A long list goes in
    batches (_path_batches); a path two batches both report is named once."""
    if not paths:
        return []
    args = ["--literal-pathspecs", "status", "--porcelain", "--untracked-files=all", "--"]
    changed = []
    for batch in _path_batches(repo_dir, args, list(paths)):
        code, out = _git(repo_dir, args + batch)
        if code != 0:
            return None
        changed += [line[3:] for line in out.decode("utf-8", "replace").splitlines() if line.strip()]
    return list(dict.fromkeys(changed))


def _fetch_store_ref(repo_dir):
    """One `git fetch origin <store branch>` in repo_dir, no force, no other ref, run once more on a lost ref lock (git_reads.retry_lock_loss). Its output goes to stderr, never dropped.
    Returns True when the fetch exited 0. At most one runs per process: a later call returns False. A record branch key
    that gives no store ref starts no fetch, says why on stderr and returns False."""
    global _fetched
    if _fetched:
        return False
    ref, why = store_ref(repo_dir)
    if why:
        sys.stderr.write("ruled_store: no git fetch of the store branch: %s\n" % why)
        return False
    _fetched = True
    remote, _, branch = ref.partition("/")
    env = {key: value for key, value in os.environ.items() if key not in STRIPPED}

    def fetch():
        done = _nowindow.run(["git", "-C", repo_dir, "fetch", remote, branch], capture_output=True, env=env,
                             hang=_nowindow.hang_seconds_default())
        said = (done.stdout + done.stderr).decode("utf-8", "replace")
        sys.stderr.write(said)  # each try writes its own, so a retry drops nothing
        sys.stderr.flush()
        return done.returncode, said

    try:
        import git_reads
    except ImportError:  # a fixture tree holds no git_reads: one try
        run = fetch
    else:
        def run():
            return git_reads.retry_lock_loss(("fetch",), fetch, repo_dir)
    try:
        code = run()[0]
    except (OSError, subprocess.SubprocessError, ValueError) as err:
        sys.stderr.write("ruled_store: git fetch %s %s did not run: %s\n" % (remote, branch, err))
        return False
    return code == 0


def fetch_store_tip(repo_dir, fetch_branch):
    """Fetch the store's branch of repo_dir through the caller's own fetch, and return what it returns. `fetch_branch(branch)`
    takes the branch name alone: the caller's fetch carries its own limits (depth, token, silence stop), so a caller that must
    send no token or ask for one commit keeps that rule and does not spell the store's branch. A record branch key that gives
    no store ref calls no fetch, says why on stderr and returns None: a later read of the store is unreadable. Starts nothing
    itself."""
    ref, why = store_ref(repo_dir)
    if why:
        sys.stderr.write("ruled_store: the store branch is not fetched: %s\n" % why)
        return None
    return fetch_branch(ref.partition("/")[2])


def read_store_at_commit(repo_dir, commit):
    """(entries, state) of the store at a recorded `commit`. When repo_dir does not hold the commit, one fetch of the
    store branch from origin runs and the read is tried again. A commit still missing, or a failed fetch, gives
    ([], "absent"): the caller says unknown."""
    if not store_commit(repo_dir, commit):
        _fetch_store_ref(repo_dir)
        if not store_commit(repo_dir, commit):
            return [], "absent"
    return read_store(repo_dir, commit)


def read_store(repo_dir, ref=None, strict=False, stops=False):
    """(entries, state) of the store at `ref` (the store ref when None) in repo_dir, oldest first by instant. state is "ok" (also an empty
    folder that exists), "absent" (no such ref, folder or repo) or "unreadable" (git cannot start, or fails after the
    listing worked, or the record branch key gives no store ref). With `strict` (the `check` read, see _load) a lost commit, tree or single blob reads "unreadable"
    too; without it a lost single blob is skipped. A file that is not a JSON object is skipped. Raises only with `stops`,
    when the hang stop ended a read."""
    return _load(repo_dir, ref, strict, stops)[:2]


def ruled_entries(repo_dir, ref=None):
    """The entries of the store at `ref` (the store ref when None), oldest first by instant; [] when the store is absent or unreadable."""
    return read_store(repo_dir, ref)[0]


def _norm(text):
    return " ".join(text.split())


def _lands(entry):
    lands = entry.get("lands_in")
    return isinstance(lands, dict) and isinstance(lands.get("path"), str) and isinstance(lands.get("contains"), str)


def _not_landed(entries, repo_dir, main_ref=MAIN_REF):
    """The entries whose status is not "closed" and whose `lands_in.contains` text, whitespace-normalised, is not in
    the blob at `lands_in.path` on main_ref. A path missing on main_ref leaves the entry in."""
    live = [e for e in entries if e.get("status") != "closed"]
    wanted = []
    for entry in live:
        if _lands(entry):
            spec = "%s:%s" % (main_ref, entry["lands_in"]["path"])
            if spec not in wanted:
                wanted.append(spec)
    blobs = _batch_blobs(repo_dir, wanted)
    kept = []
    for entry in live:
        if _lands(entry):
            lands = entry["lands_in"]
            needle = _norm(lands["contains"])
            blob = blobs.get("%s:%s" % (main_ref, lands["path"]))
            if needle and blob is not None and needle in _norm(blob.decode("utf-8", "replace")):
                continue
        kept.append(entry)
    return kept


def open_entries(entries, repo_dir, main_ref=MAIN_REF):
    """The entries main has not taken in: not closed, not landed (_not_landed), and not every step it names ended on
    origin's record branch (an entry that names no step, or one step not ended, stays)."""
    return _drop_done(_not_landed(entries, repo_dir, main_ref), repo_dir)


def _drop_done(kept, repo_dir):
    """`kept` without each entry whose steps have all ended (_ended) on origin's record branch."""
    stepped = [(e, steps_of(e)) for e in kept]
    statuses = step_statuses(repo_dir, {slug for _e, slugs in stepped for slug in slugs}) if any(
        slugs for _e, slugs in stepped) else {}
    return [e for e, _slugs in stepped if not _ended(e, statuses)]


def _supersedes(entry):
    items = entry.get("supersedes")
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def superseder_of(entry, entries):
    """The newest entry in `entries` that supersedes the ruling `entry`, or None. A superseder has status "open", is
    not unchecked (is_unchecked), has a later `at` than `entry`, and holds a "ruling" ref whose first token is
    `entry`'s id (_ref_key, as check_store reads it). A closed entry may only have landed on main, an unchecked one
    names refs triage has not read, and a ref may only clarify, so none of them says the ruling is out of force."""
    rid, moment = entry.get("id"), entry_instant(entry)
    named = [e for e in entries if e is not entry and e.get("status") == "open" and not is_unchecked(e)
             and entry_instant(e) > moment
             and any(i.get("kind") == "ruling" and _ref_key(i) == rid for i in _supersedes(e))]
    return max(named, key=entry_instant) if named else None


def guard_rule_id(ref):
    """The guard rule id a "guard-rule" ref names, or "": the ref's first whitespace token with a trailing ":" cut,
    when that is kebab-case. A ref may carry prose after the id. The one matcher for both lookups and check_store."""
    parts = ref.split() if isinstance(ref, str) else []
    token = parts[0].rstrip(":") if parts else ""
    return token if RULE_ID.match(token) else ""


def _governs(entry, statuses=None):
    """True when an entry may govern a guard: status "open", nothing in it that check_entry flags, not unchecked, and
    not ended in `statuses`, the answer of step_statuses."""
    return (entry.get("status") == "open" and not check_entry(entry) and not is_unchecked(entry)
            and not _ended(entry, statuses or {}))


def _guard_ids(entry):
    return [guard_rule_id(i.get("ref")) for i in _supersedes(entry) if i.get("kind") == "guard-rule"]


def lifted_guards(entries, statuses=None):
    """The guard rule ids that the governing entries name (see _governs). [] while ENTRIES_LIFT_GUARDS is False."""
    if not ENTRIES_LIFT_GUARDS:
        return []
    lifted = []
    for entry in entries:
        if _governs(entry, statuses):
            lifted += [rid for rid in _guard_ids(entry) if rid and rid not in lifted]
    return lifted


def ruling_for_guard(guard_rule, entries, statuses=None):
    """The newest entry that governs `guard_rule` (a rule id), or None. None while ENTRIES_LIFT_GUARDS is False."""
    if not ENTRIES_LIFT_GUARDS:
        return None
    named = [e for e in entries if guard_rule and _governs(e, statuses) and guard_rule in _guard_ids(e)]
    return max(named, key=entry_instant) if named else None


def guard_ruling_line(entry):
    """The line a guard prints when an entry's ruling lets the act through."""
    return "ruled by %s (owner %s): %s" % (entry.get("id", "?"), entry.get("at", "?"),
                                          _norm(str(entry.get("ruling", "")))[:RULING_CUT])


def check_entry(entry):
    """One problem line per defect: a missing or empty required key, an `at` that is unreadable or has no zone, a
    `status` outside open and closed, and neither a listed `supersedes` nor a `supersedes_none` reason."""
    problems = []
    for key in REQUIRED:
        value = entry.get(key)
        if not isinstance(value, str) or not value.strip():
            problems.append("missing key %s" % key)
    if isinstance(entry.get("at"), str) and entry["at"].strip():
        try:
            moment = datetime.fromisoformat(entry["at"].strip().replace("Z", "+00:00"))
        except ValueError:
            problems.append("at is not an ISO 8601 time: %r" % entry["at"])
        else:
            if moment.tzinfo is None:
                problems.append("at has no time zone: %r" % entry["at"])
    if entry.get("status") not in STATUSES:
        problems.append("status is not open or closed: %r" % entry.get("status"))
    reason = entry.get("supersedes_none")
    if not _supersedes(entry) and not (isinstance(reason, str) and reason.strip()):
        problems.append("neither supersedes nor supersedes_none is set")
    if "scope" in entry:
        problems.extend(_scope_problems(entry["scope"]))
    return problems


def _visibilities():
    """The visibility words a scope may name: the keys layout.json maps to a caution level, bar "default"."""
    import layout  # lint/layout.py, the one reader of the visibility key
    return tuple(key for key in layout.layout()["visibility-caution"] if key != "default")


def _scope_problems(scope):
    """One problem line per defect in an entry's optional `scope`: not an object, a key outside SCOPE_KEYS, a
    `visibility` that is not a word layout.json maps, or `repos` that is not a list of text."""
    if not isinstance(scope, dict):
        return ["scope is not an object: %r" % (scope,)]
    problems = ["scope has an unknown key: %r" % key for key in scope if key not in SCOPE_KEYS]
    if "visibility" in scope and scope["visibility"] not in _visibilities():
        problems.append("scope visibility is not one of %s: %r" % (", ".join(_visibilities()), scope["visibility"]))
    repos = scope.get("repos", [])
    if not isinstance(repos, list) or not all(isinstance(r, str) and r.strip() for r in repos):
        problems.append("scope repos is not a list of repo names: %r" % (repos,))
    return problems


def in_scope(entry, repo_dir):
    """False when the entry's `scope.visibility` names a visibility other than the one lint/layout.py reads for
    REPO_DIR. A repo whose visibility is unread, an entry with no scope or a scope check_entry refuses all stay
    in scope: nothing is hidden on a guess."""
    scope = entry.get("scope")
    if not isinstance(scope, dict) or "visibility" not in scope:
        return True
    import layout
    try:
        if _scope_problems(scope):  # reads layout.json, so it sits inside the guarded read
            return True
        mapped = layout.layout()["visibility-caution"]
        level = layout.caution(repo_dir)["level"]
    except (layout.LayoutError, OSError):
        return True
    known = {v for k, v in mapped.items() if k != "default"}
    return level not in known or level == mapped[scope["visibility"]]


def is_unchecked(entry):
    """True when triage has not read what the entry supersedes: its `supersedes_none` starts with "unread". Such an
    entry informs a session and never governs a guard, even if it lists a guard ref."""
    reason = entry.get("supersedes_none")
    return isinstance(reason, str) and reason.strip().lower().startswith("unread")


def supersedes_text(entry, cut=None):
    """The supersedes refs joined by "; ", each cut to `cut` characters when given; "none", or "unread" for an entry
    triage has not read, when it lists none."""
    refs = [str(item.get("ref", "")) for item in _supersedes(entry)]
    if not refs:
        return "unread" if is_unchecked(entry) else "none"
    if cut:
        refs = [r if len(r) <= cut else r[:cut] + "..." for r in refs]
    return "; ".join(refs)


def _one_line(entry, cut=RULING_CUT):
    text = _norm(str(entry.get("ruling", "")))
    return text if len(text) <= cut else text[:cut] + "..."


def session_lines(repo_dir, printed="", share=1):
    """The session-start block: [] when no entry is open, else a header, up to five entry lines (newest first) and the
    command line. Never raises.
    An entry line grows with the refs it supersedes, which have no count limit. Plain stdout has one cap for the whole
    start (the stdout row of hooks/limits.json), so hook_text.fit cuts the entry lines to the room PRINTED leaves, one SHARE
    of it: the header and the command line stay, then the first entries, then the line that gives their total. Without hook_text
    the lines print whole."""
    try:
        opened = open_entries(ruled_entries(repo_dir), repo_dir)
        if not opened:
            return []
        newest = sorted(opened, key=entry_instant, reverse=True)
        unread = sum(1 for e in opened if is_unchecked(e))
        header = "rulings not on main: %d open (%d with no supersedes read yet), newest first" % (len(opened), unread)
        entries = ["  %s %s: %s | supersedes %s" % (entry.get("id", "?"), entry.get("at", "?"), _one_line(entry),
                                                    supersedes_text(entry, REF_CUT)) for entry in newest[:SESSION_ENTRIES]]
        command = ("  read them in full, from the claude-settings clone: python3 lint/ruled_store.py list %s"
                   % shlex.quote(repo_dir))
        try:
            hooks = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks")
            if hooks not in sys.path:
                sys.path.append(hooks)
            import hook_text
            # print() ends the block with a newline, which counts as printed too.
            return hook_text.fit(header, entries, command, "the command below", "stdout", printed=printed + "\n",
                                 share=share).split("\n")
        except Exception:  # a cut that cannot run must not hide the rulings
            return [header] + entries + [command]
    except Exception:
        return []


def _list(repo_dir):
    with _outside_hook():
        opened = open_entries(ruled_entries(repo_dir), repo_dir)
    for entry in sorted(opened, key=entry_instant, reverse=True):
        print("%s  %s" % (entry.get("id", "?"), entry.get("at", "?")))
        print("  ruling: %s" % _norm(str(entry.get("ruling", ""))))
        print("  supersedes: %s" % supersedes_text(entry))
        if entry.get("source"):
            print("  source: %s" % entry["source"])
    return 0


def _joined(ids):
    return ids[0] if len(ids) == 1 else ", ".join(ids[:-1]) + " and " + ids[-1]


def _ref_key(item):
    """What a supersedes ref names, for the shared-ref check: a guard rule id, a quoted main sentence whole (its first
    token, often a file name, names nothing alone), else the ref's first token."""
    ref = item.get("ref")
    if item.get("kind") == "guard-rule":
        return guard_rule_id(ref)
    if item.get("kind") == "main-sentence" and isinstance(ref, str):
        return _norm(ref)
    parts = ref.split() if isinstance(ref, str) else []
    return parts[0] if parts else ""


def steps_of(entry):
    """The step slugs an entry names: its `steps` list when it has one, else its `step`."""
    listed = entry.get("steps")
    raw = listed if isinstance(listed, list) and listed else [entry.get("step")]
    return [s for s in raw if isinstance(s, str) and STEP_SLUG.match(s)]


def _ended(entry, statuses):
    """True when `entry` names a step and every step it names has ended (ENDED_STEP) in `statuses`, the answer of
    step_statuses. The one ended test."""
    slugs = steps_of(entry)
    return bool(slugs) and all(statuses.get(slug) in ENDED_STEP for slug in slugs)


def step_path(slug):
    """The repo path of the file of roadmap step `slug`."""
    return STEP_DIR + slug + ".json"


def uncommitted_steps(repo_dir):
    """The slugs of the step files git status lists as changed in repo_dir, or None when git cannot answer."""
    paths = uncommitted_paths(repo_dir, [STEP_DIR])
    return None if paths is None else {posixpath.splitext(posixpath.basename(p))[0] for p in paths}


def step_is_ascii(checkout_dir, slug):
    """True when the checkout's file of step `slug` holds ASCII bytes only, so a writer keeps it so."""
    with open(os.path.join(str(checkout_dir), step_path(slug)), "rb") as handle:
        return handle.read().isascii()


def has_data_dir(checkout_dir):
    """True when the checkout holds the roadmap data folder."""
    return os.path.isdir(os.path.join(str(checkout_dir), DATA_DIR))


def data_files(checkout_dir, folder):
    """The sorted repo-relative posix paths of the `*.json` files directly in the checkout's data folder `folder`.
    Empty when the folder is absent."""
    prefix = DATA_DIR + folder + "/"
    try:
        names = os.listdir(os.path.join(str(checkout_dir), prefix))
    except OSError:
        return []
    return sorted(prefix + n for n in names if n.endswith(".json"))


def data_names(repo_dir, ref, folder):
    """The sorted repo-relative paths of the `*.json` files directly in data folder `folder` at git `ref`, with no nested
    folder. None when git fails."""
    prefix = DATA_DIR + folder + "/"
    code, out = _git(repo_dir, ["ls-tree", "-r", "-z", "--name-only", ref, "--", prefix])
    if code != 0:
        return None
    names = set(filter(None, out.decode("utf-8", errors="replace").split("\0")))
    return sorted(n for n in names if n.endswith(".json") and "/" not in n[len(prefix):])


def blob_texts(repo_dir, ref, names, hang=None):
    """{name: text} for each path in `names` that `ref` holds, from one cat-file --batch with no timeout. Bytes that are
    not UTF-8 are replaced. When git stops early, what it answered is kept: a cut blob keeps its first part, and each
    path after it is absent. {} when git cannot start. With `hang` the read stops on that silence, and a stopped read raises _nowindow.ChildHung."""
    if not names:
        return {}
    try:
        done = _nowindow.run(["git", "-C", str(repo_dir), "cat-file", "--batch"], capture_output=True,
                             input="".join("%s:%s\n" % (ref, n) for n in names).encode("utf-8"), hang=hang)
    except OSError:
        return {}
    raw, at, found = done.stdout, 0, {}
    for name in names:
        end = raw.find(b"\n", at)
        if end < 0:  # cat-file stopped early; the rest reads as missing
            break
        head = raw[at:end]
        at = end + 1
        if head.endswith(b" missing"):
            continue
        size = int(head.rsplit(b" ", 1)[1])
        found[name] = raw[at:at + size].decode("utf-8", errors="replace")
        at += size + 1
    return found


def ref_data_texts(repo_dir, ref, folders):
    """{folder: {path: text}} of the data_names files of each data folder in `folders` at git `ref`, in path order, all
    read by one blob_texts. None when a listing fails."""
    names = {}
    for folder in folders:
        names[folder] = data_names(repo_dir, ref, folder)
        if names[folder] is None:
            return None
    texts = blob_texts(repo_dir, ref, [n for folder in folders for n in names[folder]])
    return {folder: {n: texts[n] for n in names[folder] if n in texts} for folder in folders}


def tree_data_texts(checkout_dir, folders):
    """{folder: {path: text}} of the data_files of each data folder in `folders` of the checkout, in path order. A file
    that cannot be read is absent. Bytes that are not UTF-8 are replaced."""
    found = {}
    for folder in folders:
        found[folder] = {}
        for name in data_files(checkout_dir, folder):
            try:
                with open(os.path.join(str(checkout_dir), name), encoding="utf-8", errors="replace") as handle:
                    found[folder][name] = handle.read()
            except OSError:
                continue
    return found


def step_tree_id(repo_dir, ref):
    """The git tree id of the step folder at `ref`: "" when `ref` holds no step file, None when git fails."""
    code, out = _git(str(repo_dir), ["ls-tree", ref, "--", STEP_DIR.rstrip("/")])
    if code != 0:
        return None
    row = out.decode("utf-8", errors="replace").split()  # mode, type, id, path
    return row[2] if row else ""


def step_first_commits(repo_dir, ref):
    """{slug: the tz-aware time of the commit that first added the step file} on `ref`. None when git fails."""
    code, out = _git(repo_dir, ["log", ref, "--diff-filter=A", "--format=@%aI", "--name-only", "--", STEP_DIR])
    if code != 0:
        return None
    seen, when = {}, None
    for line in out.decode("utf-8", errors="replace").splitlines():
        if line.startswith("@"):
            when = datetime.fromisoformat(line[1:])
        elif line.endswith(".json"):
            seen.setdefault(posixpath.basename(line)[:-len(".json")], when)
    return seen


def _step_spec(ref, slug):
    """The `ref:path` of the file of step `slug` at `ref`."""
    return "%s:%s" % (ref, step_path(slug))


def step_statuses(repo_dir, slugs):
    """{slug: status} for each roadmap step in `slugs` whose file on origin's record branch reads. A step with no file,
    or a file that is not a JSON object, is absent from the answer; so is every step when git fails or the record branch
    key gives no store ref."""
    ref, why = store_ref(repo_dir)
    if why:
        return {}
    blobs = _batch_blobs(repo_dir, sorted({_step_spec(ref, slug) for slug in slugs}))
    found = {}
    for slug in slugs:
        try:
            found[slug] = json.loads(blobs[_step_spec(ref, slug)]).get("status")
        except (KeyError, ValueError, AttributeError):
            continue
    return found


def step_files_at(repo_dir, commit, slugs):
    """{step id: (parsed value, error text)} for each of `slugs` with a step file at `commit`, or None when the commit
    holds no step file. One ls-tree, then one cat-file --batch (none when no slug has a file). Raises OSError when the
    ls-tree fails; a blob that cat-file does not give is that step's error text."""
    code, out = _git(repo_dir, ["ls-tree", "-r", "-z", "--full-tree", commit, "--", STEP_DIR.rstrip("/")])
    if code != 0:
        raise OSError("git could not list the step files at %s" % commit)
    held = {}
    for row in out.decode("utf-8", "replace").split("\0"):
        if row:
            head, _, path = row.partition("\t")
            held[path] = head.split()[2]
    if not held:
        return None
    wanted = {slug: held[step_path(slug)] for slug in slugs if step_path(slug) in held}
    found = _batch_blobs(repo_dir, list(wanted.values()))
    files = {}
    for slug, sha in wanted.items():
        try:
            files[slug] = (json.loads(found[sha]), None)
        except KeyError:
            files[slug] = (None, "git could not read it")
        except ValueError as err:
            files[slug] = (None, str(err))
    return files


def step_blob(repo_dir, ref, slug):
    """The bytes of the step file of `slug` at `ref`, or None when the file or the ref is missing, or git fails.
    The caller checks the slug against STEP_SLUG."""
    spec = _step_spec(ref, slug)
    return _batch_blobs(repo_dir, [spec]).get(spec)


def step_folder():
    """The folder STEP_FOLDER_ENV names, or None when it is unset or empty."""
    return os.environ.get(STEP_FOLDER_ENV) or None


def has_step(folder, slug):
    """True when os.path.exists finds `<slug>.json` in `folder`, so the disk's own case and link rules decide."""
    return os.path.exists(os.path.join(folder, slug + ".json"))


def folder_step_files(folder):
    """[(slug, parsed JSON value or None, error text or None)] for each `*.json` file in `folder`, in file-name order. A file
    that cannot be opened or parsed gives its error text. A listing that fails raises OSError."""
    found = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".json"):
            continue
        slug = name[:-len(".json")]
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                found.append((slug, json.load(handle), None))
        except (OSError, ValueError) as err:
            found.append((slug, None, str(err)))
    return found


def ruling_file_count(repo_dir, ref):
    """How many `*.json` names the ruling folder lists at `ref`, read or not; 0 when git fails."""
    code, listing = _git(repo_dir, ["ls-tree", "-z", "--name-only", ref, STORE_DIR])
    return sum(name.endswith(b".json") for name in listing.split(b"\0")) if code == 0 else 0


def _file_stems(repo_dir, ref, folder):
    """The names, less `.json`, of the JSON files `folder` lists at `ref`, read or not; None when git fails or the ref
    is missing. One ls-tree. A read the hang stop ended raises."""
    code, listing = _git_or_hung(repo_dir, ["ls-tree", "-z", "--name-only", ref, folder])
    if code != 0:
        return None
    return {posixpath.basename(n)[:-len(".json")] for n in listing.decode("utf-8", "replace").split("\0")
            if n.endswith(".json")}


def step_slugs(repo_dir, ref):
    """The slugs with a step file at `ref`, or None when they cannot be read. A file that cannot be parsed counts."""
    return _file_stems(repo_dir, ref, STEP_DIR)


def ruling_names(repo_dir, ref, wanted):
    """The ids of the rulings at `ref` and on MAIN_REF, or None when `ref` cannot be read. A file that cannot be parsed
    counts by its name. Aliases are read too, only when a name of `wanted` is no file's name, ignoring case. A read the
    hang stop ended raises _nowindow.ChildHung: a part answer would call a real name dead."""
    held = _file_stems(repo_dir, ref, STORE_DIR)
    if held is None:
        return None
    held |= _file_stems(repo_dir, MAIN_REF, STORE_DIR) or set()
    if not {w.lower() for w in wanted} <= {h.lower() for h in held}:
        for at in (ref, MAIN_REF):
            for entry in read_store(repo_dir, at, stops=True)[0]:
                aliases = entry.get("aliases")
                listed = aliases if isinstance(aliases, list) else []
                held |= {n for n in [entry.get("id")] + listed if isinstance(n, str) and n}
    return held


def ref_files(repo_dir, ref, folder):
    """The paths of the files under `folder` at `ref`, [] when they cannot be listed. One ls-tree. A read the hang stop
    ended raises."""
    code, listing = _git_or_hung(repo_dir, ["ls-tree", "-r", "-z", "--name-only", ref, folder + "/"])
    return [] if code != 0 else [n for n in listing.decode("utf-8", "replace").split("\0") if n]


def ref_holds(repo_dir, ref, path):
    """True when `ref` holds `path`. One cat-file. A read the hang stop ended raises."""
    return _git_or_hung(repo_dir, ["cat-file", "-e", "%s:%s" % (ref, path)])[0] == 0


def record_refs(repo_dir):
    """((origin ref, local ref), None) for the record branch of repo_dir (lint/layout.py record_branch), or
    ((), "unreadable: <why>") when its key is no branch name or the layout files cannot be read. Starts no git and does
    not say whether a ref exists."""
    import layout  # lint/layout.py, the one reader of the record branch key
    try:
        branch = layout.record_branch(repo_dir)
    except (layout.LayoutError, OSError, UnicodeDecodeError) as exc:
        return (), "unreadable: " + type(exc).__name__
    return ("refs/remotes/origin/" + branch, "refs/heads/" + branch), None


def record_lines(commit, run):
    """([[path, line number, stripped text], ...], None) for every line of the step folder and the ruled store at
    `commit`, or (None, reason). `run(argv)` is the caller's child start: it returns a CompletedProcess with text
    stdout, or a reason string."""
    done = run(["git", "grep", "-n", "-e", "", commit, "--", STEP_DIR.rstrip("/"), STORE_DIR])
    if isinstance(done, str):
        # git grep exits 1 when the folders hold no line: that is a read with no row, not a gap
        return ([], None) if done.endswith("exited 1") else (None, done)
    rows = []
    for line in done.stdout.splitlines():
        _, _, rest = line.partition(":")  # `<commit>:<path>:<line>:<text>`
        path, _, rest = rest.partition(":")
        number, _, text = rest.partition(":")
        rows.append([path, number, text.strip()])
    return rows, None


def ruling_ref_lines(refs, run):
    """([(ruling id, line text), ...], None) for every `"ref":` line of the ruled store on each of `refs`, through one
    git grep, or (None, reason). The file stem is the ruling id. `run(argv)` is the caller's child start: it returns a
    CompletedProcess with text stdout and stderr, or a reason string. Every ref in `refs` must resolve."""
    done = run(["git", "grep", "-I", "--no-color", "-e", '"ref":', *refs, "--", STORE_DIR.rstrip("/")])
    if isinstance(done, str):
        return None, done
    # Exit 1 with no stderr is "no ref lines". Exit 1 with stderr is a blob git could not read.
    if done.returncode not in (0, 1) or done.stderr.strip():
        return None, "unreadable: git grep exit %d: %s" % (done.returncode, " ".join(done.stderr.split())[:120])
    rows = []
    for line in done.stdout.splitlines():
        match = REF_LINE.match(line)
        if not match:
            return None, "unreadable: odd git grep line"
        rows.append((match.group(1), match.group(2)))
    return rows, None


def is_step_file(path):
    """True when `path` (backslashes read as `/`) ends in STEP_DIR plus one name and `.json`, at the start or after a `/`."""
    path = path.replace("\\", "/")
    if not path.endswith(".json"):
        return False
    folder, _, name = path.rpartition("/")
    folder += "/"
    return len(name) > len(".json") and (folder == STEP_DIR or folder.endswith("/" + STEP_DIR))


def step_slug(path):
    """The step id of `path`, its file name without the extension, when it is under STEP_DIR, else None."""
    if not path.startswith(STEP_DIR):
        return None
    return posixpath.splitext(posixpath.basename(path))[0]


def step_records(repo_dir):
    """(records, state, bad): {slug: parsed JSON object} for each `*.json` file in STEP_DIR at
    `refs/remotes/origin/<record branch>` (lint/layout.py record_branch), through two git starts: the tree (`ls-tree`),
    then the blobs by id (`cat-file --batch`). `bad` names each step file that is no JSON object or is not UTF-8; it is
    left out of `records`. state is "ok", "absent" (no repo, no such ref, or no steps folder on it) or
    "unreadable: <why>" (git failed, hung or answered oddly, the record branch key is no branch name, or the layout
    files cannot be read). Never falls back to a local branch and never fetches. Each start stops only on a hang
    (_window), with no total time, and a hung one ends the read as TIMED_OUT."""
    files, state = _read_step_bytes(repo_dir)
    if state != "ok":
        return {}, state, []
    records, bad = {}, []
    for name, raw in files.items():
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):  # a step nested past the parser stack is a bad file, not a failed read
            data = None
        if isinstance(data, dict):
            records[name[:-5]] = data
        else:
            bad.append(name)
    return records, "ok", bad


def step_texts(repo_dir):
    """({git path: text}, state): the raw view of the files `step_records` reads, from the same two starts, with the
    same state. Each key is STEP_DIR plus the file name (`roadmap/data/steps/<slug>.json`), so a caller never spells the
    folder. The text is decoded with errors="replace", so a file that is not UTF-8 or does not parse still comes back,
    for a check that scans a broken file as text."""
    files, state = _read_step_bytes(repo_dir)
    if state != "ok":
        return {}, state
    return {STEP_DIR + name: raw.decode("utf-8", "replace") for name, raw in files.items()}, "ok"


def _step_git(repo_dir, args, text=None):
    """(finished git, "") for one start of the step read, or (None, state) when git gave no answer. It goes through
    git_reads._git, so a temp file that cannot be made (a full disk) leaves the read on pipes. LC_ALL=C: the caller
    matches stderr."""
    import git_reads
    env = {key: value for key, value in os.environ.items() if key not in STRIPPED}
    why = []
    done = git_reads._git(repo_dir, *args, stdin=text, env=dict(env, LC_ALL="C"), why=why, hang=_window(), binary=True)
    if done is not None:
        return done, ""
    if isinstance(why[0], (git_reads.Hung, subprocess.TimeoutExpired)):
        return None, TIMED_OUT
    return None, NOT_STARTED if isinstance(why[0], OSError) else "unreadable: " + type(why[0]).__name__


def why_unread(repo_dir):
    """Why the step read of `repo_dir` that answered "absent" could not read the record branch, or None when that branch
    is not there or holds no steps folder: git says the same of a ref that is there and cannot be read. One or two git
    starts more, so only a check that must not pass on an unread branch asks; a hook does not."""
    refs, why = record_refs(repo_dir)
    if why:
        return why
    ref = refs[0]
    done, why = _step_git(repo_dir, ["for-each-ref", "--format=%(objectname)", ref])
    if why:
        return why
    if done.returncode != 0 or done.stderr.strip():  # a ref to a lost object, or a ref file git skips as broken
        return "unreadable: git cannot read " + ref
    if not done.stdout.strip():
        return None
    done, why = _step_git(repo_dir, ["ls-tree", "--full-tree", ref, "--", STEP_DIR.rstrip("/")])
    if why:
        return why
    return None if done.returncode == 0 and not done.stdout.strip() else "unreadable: git gave no tree of " + ref


def _read_step_bytes(repo_dir):
    """({file name: raw bytes}, state) for each `*.json` file in STEP_DIR on origin's record branch: the one reader
    below step_records and step_texts. state is as step_records gives it; the dict is empty unless it is "ok"."""
    refs, why = record_refs(repo_dir)
    if why:
        return {}, why
    try:
        # --full-tree: else ls-tree narrows the listing to repo_dir's own folder.
        done, why = _step_git(repo_dir, ["ls-tree", "--full-tree", "-z", "%s:%s" % (refs[0], STEP_DIR.rstrip("/"))])
        if why:
            return {}, why
        if done.returncode != 0:
            # A .git entry that is no repository holds no roadmap, and neither does a missing ref or folder. git says the
            # same of a ref that is there and cannot be read: why_unread tells the two apart.
            if any(words in done.stderr for words in NO_STEPS_STDERR):
                return {}, "absent"
            return {}, "unreadable: git gave no tree"
        entries = []
        for row in done.stdout.split(b"\0"):
            meta, _, raw_name = row.partition(b"\t")
            name = raw_name.decode("utf-8", "replace")
            if meta.split()[1:2] == [b"blob"] and name.endswith(".json"):  # a subtree or a submodule is no file
                entries.append((name, meta.split()[2]))
        if not entries:
            return {}, "ok"
        done, why = _step_git(repo_dir, ["cat-file", "--batch"], b"".join(sha + b"\n" for _, sha in entries))
        if why:
            return {}, why
        if done.returncode != 0:
            return {}, "unreadable: git cat-file exit %d" % done.returncode
        out, files, pos = done.stdout, {}, 0
        for name, _sha in entries:
            nl = out.index(b"\n", pos)
            head = out[pos:nl].split()
            if len(head) != 3 or head[1] != b"blob":
                return {}, "unreadable: git gave no blob for " + name
            size = int(head[2])
            files[name] = out[nl + 1:nl + 1 + size]
            pos = nl + 1 + size + 1
        return files, "ok"
    except Exception as exc:
        return {}, "unreadable: " + type(exc).__name__


def _apply_commit(recent, tokens):
    """Update `recent`, the set of paths in scope, with one commit's `--name-status -z` tokens. The tokens run status,
    path; a rename or copy (R or C) carries the old path, then the new one. A deleted file leaves the set. A pure
    rename or copy (score 100) carries scope from the old path to the new one, and adds the new path only when the old
    path is in the set. A rename with edits adds the new path. A rename and a delete drop the old path. Any other status
    adds its path."""
    # git ends the format line of a commit that has names with a newline, which the first token carries.
    tokens = [t for t in tokens if t]
    if tokens:
        tokens[0] = tokens[0].removeprefix(b"\n")
    before = set(recent)
    drop, add = set(), set()
    i = 0
    while i < len(tokens):
        kind = tokens[i][:1]
        if kind in (b"R", b"C"):
            if i + 2 >= len(tokens):
                break
            old, new = (t.decode("utf-8", "replace") for t in tokens[i + 1:i + 3])
            if kind == b"R":
                drop.add(old)
            if tokens[i][1:] != b"100" or old in before:
                add.add(new)
            i += 3
        else:
            if i + 1 >= len(tokens):
                break
            path = tokens[i + 1].decode("utf-8", "replace")
            (drop if kind == b"D" else add).add(path)
            i += 2
    recent.difference_update(drop)
    recent.update(add)


def _recent_files(repo_dir, ref):
    """(paths, cause): the set of store paths added or changed in a commit on `ref`, the store ref, made at or after CUTOFF_AT, and
    "". paths is None, and cause names why, when that cannot be read: a shallow repo (its log ends early), git that
    cannot start, or a log that exits nonzero.
    One git log walks the whole history oldest first, with renames detected: a pure rename moves an entry's scope to its
    new path and adds nothing for a file that was already old; a rename with edits is a change.
    A merge is diffed against its first parent only, so it counts as what it adds to the store ref's main line; against the other parent it would also list every file the main line changed, and
    flag an old entry. A side-branch commit is still walked and counts on its own date. The commits are filtered by
    committer date here, never by --since: git stops a --since walk at the first older commit, which hides a file
    changed on a branch whose commits are dated before the cutoff but merged after it. --diff-merges needs git 2.31;
    an older git fails the log, which reads unknown, never clean."""
    code, out = _git(repo_dir, ["rev-parse", "--is-shallow-repository"])
    if code is None:
        return None, CAUSE_NO_GIT
    if code != 0:
        return None, CAUSE_NO_SHALLOW_TEST
    if out.strip() != b"false":
        return None, CAUSE_SHALLOW
    code, out = _git(repo_dir, ["log", "--diff-merges=first-parent", "--find-renames", "--name-status", "-z",
                                "--reverse", "--format=%x01%ct", ref, "--", STORE_DIR])
    if code is None:
        return None, CAUSE_NO_GIT
    if code != 0:
        return None, CAUSE_NO_LOG
    cutoff = int(CUTOFF_AT.timestamp())
    recent = set()
    for record in out.split(b"\1")[1:]:
        stamp, *tokens = record.split(b"\0")
        if int(stamp) >= cutoff:
            _apply_commit(recent, tokens)
    return recent, ""


def _ruling_ref_problems(entries, files, recent):
    """Problem lines for each "ruling" ref, on entries whose file is in `recent`, whose first token is not the exact
    id of a store entry with an earlier `at`. A ref is judged on its id alone, so prose after the id never matters."""
    instants = {}
    for entry in entries:
        if isinstance(entry.get("id"), str):
            instants.setdefault(entry["id"], []).append(entry_instant(entry))
    problems = []
    for entry, name in zip(entries, files):
        if name not in recent:
            continue
        at = entry_instant(entry)
        rid = entry.get("id", "?")
        for item in _supersedes(entry):
            if item.get("kind") != "ruling":
                continue
            ref = item.get("ref")
            parts = ref.split() if isinstance(ref, str) else []
            if not parts:
                problems.append("%s: ruling ref is empty or not a string" % rid)
            elif parts[0] not in instants:
                problems.append("%s: ruling ref %s names no ruling in the store" % (rid, parts[0]))
            elif not any(moment < at for moment in instants[parts[0]]):
                problems.append("%s: ruling ref %s names a ruling not earlier than it" % (rid, parts[0]))
    return problems


def _check_state(repo_dir):
    """(problems, state, cause) of the store: the problem lines of check_store, the read state of read_store, and why
    the state is "unreadable" ("" otherwise)."""
    ref = store_ref(repo_dir)[0]
    entries, state, bad, files, cause = _load(repo_dir, ref, strict=True)
    problems = list(bad)
    for entry in entries:
        rid = entry.get("id", "?")
        problems += ["%s: %s" % (rid, p) for p in check_entry(entry)]
        if any(not rule for rule in _guard_ids(entry)):
            problems.append("entry %s: guard-rule ref names no rule id" % rid)
    if entries:
        recent, log_cause = _recent_files(repo_dir, ref)
        if recent is None:
            state, cause = "unreadable", log_cause
        else:
            problems += _ruling_ref_problems(entries, files, recent)
    unlanded = _not_landed(entries, repo_dir)
    opened = _drop_done(unlanded, repo_dir)
    shared = {}
    for entry in opened:
        for item in _supersedes(entry):
            name = _ref_key(item)
            if name:
                ids = shared.setdefault((item.get("kind"), name), [])
                if entry.get("id") not in ids:
                    ids.append(entry.get("id", "?"))
    for (_kind, name), ids in shared.items():
        if len(ids) > 1:
            problems.append("entries %s both supersede %s" % (_joined(ids), name))
    return problems, state, cause


def check_store(repo_dir):
    """One problem line per defect in the store: a file that is not a JSON object; each check_entry problem (prefixed by
    the entry's id); a guard-rule ref that names no rule id; on an entry whose file was added or changed in a commit made
    at or after CUTOFF_AT, a "ruling" ref whose first token is empty, is not a string, names no entry in the store, or
    names an entry whose `at` is not strictly earlier; two or more open entries that supersede one ref of one kind. An entry
    whose steps have all ended is no problem, and is left out of that pair check.
    [] when the store is clean or absent, and also when it is unreadable: a caller that must tell the two apart uses
    _check_state, as _check does."""
    with _outside_hook():
        return _check_state(repo_dir)[0]


def _check(repo_dir):
    with _outside_hook():
        problems, state, cause = _check_state(repo_dir)
    for problem in problems:
        print(problem)
    if state == "unreadable":
        print("unknown: the ruled store or its history could not be read (%s), so it is neither clean nor flawed"
              % (cause or CAUSE_ERROR))
        return EXIT_UNKNOWN
    return 1 if problems else 0


def main(argv):
    try:
        if len(argv) == 2 and argv[0] == "--session-line":
            for line in session_lines(argv[1]):
                print(line)
            return 0
        if len(argv) == 3 and argv[0] == "--session-line":
            # `--session-line REPO SHARE`: stdin holds the text session start printed already (hook_text.fit printed=, share=).
            seen = sys.stdin.buffer.read().decode("utf-8", "replace")
            for line in session_lines(argv[1], seen, int(argv[2])):
                print(line)
            return 0
        if len(argv) in (1, 2) and argv[0] in ("list", "check"):
            repo = argv[1] if len(argv) == 2 else "."
            return _list(repo) if argv[0] == "list" else _check(repo)
    except Exception:
        return 0 if argv[:1] == ["--session-line"] else 2
    sys.stderr.write(__doc__.split("\n\n")[0] + "\n")
    return 2


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
