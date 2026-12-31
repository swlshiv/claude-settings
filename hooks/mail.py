"""The git mailbox: one home for the git plumbing, the addresses and the turn-start read (decision session-messages, page item 153).

Messages are files `mail/<addr>/<id>.md` on refs/heads/mail of MAILBOX_REPO. bin/mail sends, reads and takes; local_time.py
calls turn_start_lines on each UserPromptSubmit. The cache is a bare clone (MAILBOX_CACHE, else ~/.claude/mail.git) and only
plumbing touches it, never a working tree. No log is written.

A turn start also reads the repo's page address, repo/<owner>-<repo>, on the same grep and log. The holder of lease/triage
lists that mail. Any other session lists none of it:
page mail that the previous turn start's saved listing already held, and is still open, gives one line, its count and oldest
age (decision session-messages). First sight is silent, and no time limit is set.

Cost of a turn start: one git process (ls-remote) when the ref has not moved, and no file written. When it moved: at most four
(ls-remote, fetch, grep, log), and files written only in the cache. The four bounds sum to 30 s, so on POSIX a hung remote costs
the prompt at most 30 s (Windows is unmeasured, see debt mail-windows-timeout-hang). A failure prints "mail unknown: <reason>", never "no mail".

Cost of `mail wait`: one process, one lock file, one seen file, and one ls-remote per interval (30 s) while the ref has not
moved. A moved ref adds one fetch and one grep. A wake adds one show (the subject) and the grep's age lookup, one log. The
seen file is written at the start and at a wake. A poll with no new message writes nothing else but the hang stop's temp
files. Each `--also` address adds one grep path to the moved-ref grep, and no process or file.

`mail send` moves the cache's mail ref to its pushed commit: one git start more. `stored_body`, one mail that a Stop
check judges, is one git start and no network.

`mail status <id>` is at most four git starts (ls-remote, fetch, ls-tree, and one show for a taken message) and writes
only inside the cache.

Mail to a role sits at repo/<owner>-<repo>/<hat> or /step-<slug> (decision session-messages, "Mail to a role"). A turn
start, `mail wait` and `mail read` or `take` with no --addr add the three hat folders of the checkout and one step pattern
to the same grep: no extra process. Only while such mail is open: one local git start per hat or step with mail, and for the
session whose tracking ref names it, one lease read of origin (at most four git starts, hooks/lease.py read).

`mail send` to a step of this checkout's repo adds one fetch of the record branch, one ls-tree and one cat-file (judge).

`mail peek` (the git-mail mod's check) costs one ls-remote; a moved tip adds one fetch, one ls-tree
and one grep, and a wake what a `mail wait` wake costs. `mail mark` writes the seen file and starts no git.

send, read, take, status and wait name no bound, so each of their git starts runs under the hang stop (decision hang-stop), which
makes 3 temp files. A turn start names every bound and makes none, except the lease read of a role's holder, which runs under the hang stop.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import _nowindow  # noqa: E402  the one home of a no-window child start
import limits  # noqa: E402  the one home of the limit rows
import cut_list  # noqa: E402  the one home of a cut list's total line
import git_reads  # noqa: E402  the one home of git's lock-loss text
import shared_names  # noqa: E402  the one home of the act that attaches the mailbox

REF = "refs/heads/mail"
# The git bounds of one moved turn start, in seconds, read from the owner's rows mail-remote-seconds, mail-fetch-seconds,
# mail-grep-seconds and mail-log-seconds. Each step may run its full bound, so the four sum to the longest a hung remote can
# hold a prompt on POSIX (Windows is unmeasured, see debt mail-windows-timeout-hang). A bandaid: ls-remote measured above the old 3 s, and no error rate is measured.
REMOTE_BOUND, FETCH_BOUND, GREP_BOUND, LOG_BOUND = (
    limits.limit(row) for row in ("mail-remote-seconds", "mail-fetch-seconds", "mail-grep-seconds", "mail-log-seconds"))
PAGE_SENDER = "page/"  # the `from` mark of the page's Worker
PAGE_CLOSE = '"act":"close"'  # in the body of the page's "That answers it" mail, as its JSON.stringify writes it
LOG_LIMIT = "200"  # commits the age lookup may walk
HEADER = re.compile(r"^Msg (\S+) from (\S+) to (\S+) kind (\S+) re (\S+) try (\d+)")
SAFE = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
# Platforms that get nothing from the settings.json default: no turn-start line, and `mail` refuses. MAILBOX_HOLD_OFF=1
# lifts it for one command. Empty: no platform is held.
HELD_PLATFORMS = ()
HOLD_OFF = "MAILBOX_HOLD_OFF"
NOT_FF = "[rejected]"  # local fast-forward refusal; a hook or ACL refusal says "[remote rejected]" and is not retried
REF_RACE = git_reads.FETCH_LOCK_LOSS  # another writer moved the ref between git's read and its update, in the store or the cache
NO_ACCESS = re.compile(r"Authentication failed|could not read (Username|Password)|returned error: 40[13]\b|[Rr]epository not found|repository '[^']*' not found")  # git's words for a refused repository
FETCH_TRIES = 3
WINDOWS = sys.platform == "win32"  # read at call time, so a case can drive the Windows branch on any runner
WAIT_INTERVAL, WAIT_MAX_SECONDS = 30, 6600  # `mail wait`: poll gap, and a run that ends before the 2 h background cap
BODY_LIMIT = 160  # characters of a message's first body line that the wake line shows
UNTAKEN_KEY = "/untaken"
UNTAKEN_SECONDS = 1800  # time-pinned-ok: a request untaken this long is told to its sender; 9 in 10 are taken within 20 min
WAKE_MAX_NAMED = 5  # time-pinned-ok: only how many new messages one poll names in full, then one "showing K of N" line
BASELINE_RETRY_SECONDS = 300  # how long a failed start read is retried before `mail wait` gives up with exit 2


class MailError(Exception):
    pass


def safe(value):
    """True for a path-safe address or id: no empty part, no `.` or `..` part."""
    return bool(SAFE.match(value)) and not any(part in (".", "..") for part in value.split("/"))


def utf8(text):
    """The one encode of message text: a lone surrogate (a non-UTF-8 byte read in text mode) becomes "?", as text mode did,
    so the pushed blob and the sha the read-back computes hold the same bytes."""
    return text.encode("utf-8", errors="replace")


def _git_start(env, cache):
    """The env and the argv prefix of every git start. On Windows with gh found, two
    options skip the `manager` helper, which exits 128 on each call, and use `gh auth git-credential`, which returns the
    credential itself: no token is read, stored or passed in argv here. Elsewhere, or without gh, nothing is added."""
    run_env = dict(env, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    if not env.get("GIT_SSH_COMMAND") and not env.get("GIT_SSH"):
        run_env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o ConnectTimeout=3"
    prefix = ["git"]
    if WINDOWS and shutil.which("gh"):
        prefix += ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]
    prefix += ["-c", "commit.gpgsign=false"]
    return run_env, prefix + (["--git-dir", cache] if cache else [])


def git(args, env, cache=None, timeout=None, input_text=None):
    """One git process. Returns (returncode, stdout, stderr). Raises MailError on a timeout, a hang or a missing git.
    `timeout` None is no total time bound: only the hang stop ends the run (decision hang-stop).
    No prompt can open: a hook has no terminal to answer it. A ssh command or GIT_SSH program the caller set is kept;
    otherwise ssh runs in batch mode with a 3 s connect bound, which overrides core.sshCommand. A named timeout ends
    git's whole process tree on Windows (_nowindow.run tree=True). Elsewhere it kills git but not its ssh child, so the
    connect bound stops a connecting ssh from outliving the step."""
    run_env, prefix = _git_start(env, cache)
    # Bytes in and out: text mode on Windows may rewrite "\n" to "\r\n" on the child's stdin, which would change
    # blob bytes and put a CR in an index path.
    data = None if input_text is None else utf8(input_text)
    stop = {"hang": _nowindow.hang_seconds_default()} if timeout is None else {"timeout": timeout}
    try:
        done = _nowindow.run(prefix + args, env=run_env, input=data, capture_output=True, tree=True, **stop)
    except _nowindow.ChildHung as hung:
        raise MailError("%s in %s" % (hung, args[0]))
    except subprocess.TimeoutExpired:
        raise MailError("timeout in %s" % args[0])
    except OSError as error:
        raise MailError("git: %s" % error)
    return done.returncode, _text(done.stdout), _text(done.stderr)


def _text(value):
    """Child output as text. A str passes through: test_mail.py's SshBatchDefault patches _nowindow.run with str output."""
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value


def reason(stderr):
    text = stderr or ""
    if re.search(r"Authentication failed|could not read (Username|Password)|Permission denied", text):
        return "auth"
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return "git failed"
    # git ends a refused push with a generic "failed to push some refs" line; the cause sits in an earlier line.
    cause = next((line for line in lines if re.match(r"(! \[(remote )?rejected\]|error:|remote:)", line)), lines[-1])
    return re.sub(r"^(fatal|error): ", "", cause)[:160]


def refusal(stderr, env):
    """`reason`, and for a cloud session that GitHub refused, the act that attaches the mailbox. Such a session reaches only the
    repositories attached to it, and GitHub answers for any other one as for a wrong login or a missing repository."""
    text = reason(stderr)
    slug = shared_names.lane_source_repo({"source_url": env.get("MAILBOX_REPO")})
    if not shared_names.is_cloud(env) or not slug or not NO_ACCESS.search(stderr or ""):
        return text
    return "%s. This cloud session has no access to the mailbox: %s. Then start `~/.claude/bin/mail wait` in the background." % (
        text, shared_names.mailbox_attach(slug))


def must(args, env, cache=None, timeout=None, input_text=None, run=None):
    """git that raises MailError on a failure. `run` replaces git for one caller (mail wait's injected runner)."""
    code, out, err = (run or git)(args, env, cache, timeout, input_text)
    if code:
        raise MailError(refusal(err, env))
    # git exits 0 when core.protectNTFS skips an index path and prints only "Ignoring path" on stderr.
    if "Ignoring path" in (err or ""):
        raise MailError("git ignored a path")
    return out


def cache_path(env):
    return env.get("MAILBOX_CACHE") or os.path.join(os.path.expanduser("~"), ".claude", "mail.git")


def ensure_cache(cache):
    """A bare repo written as files: `git init` would cost a process start the moved-turn bound has no room for."""
    if os.path.exists(os.path.join(cache, "HEAD")):
        return
    for sub in ("objects", "refs"):
        os.makedirs(os.path.join(cache, sub), exist_ok=True)
    with open(os.path.join(cache, "config"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("[core]\n\trepositoryformatversion = 0\n\tbare = true\n")
    with open(os.path.join(cache, "HEAD"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("ref: %s\n" % REF)


def remote_tip(env, run=None, *, bound):
    """The remote mail ref's sha, or None when the store has no mail ref yet. `bound` is the ls-remote timeout, and every
    caller names it: REMOTE_BOUND for a read a prompt waits on, None (the hang stop alone) for one no prompt waits on."""
    out = must(["ls-remote", env["MAILBOX_REPO"], REF], env, timeout=bound, run=run)
    return out.split()[0] if out.strip() else None


def fetch(env, timeout=None, run=None):
    """Fetch the mail ref into the cache. Every session of a machine shares that cache, so a lost ref lock is retried."""
    ensure_cache(cache_path(env))
    args = ["fetch", "--quiet", "--no-tags", env["MAILBOX_REPO"], "+%s:%s" % (REF, REF)]
    for attempt in range(1, FETCH_TRIES + 1):
        try:
            must(args, env, cache_path(env), timeout, run=run)
            return
        except MailError as error:
            if attempt == FETCH_TRIES or REF_RACE not in str(error):
                raise


def sync(env, remote_bound):
    """Bring the cache to the remote tip. Returns the tip, or None for an empty store. `remote_bound` is the ls-remote
    timeout, and every caller names it: bin/mail send, read and take pass None, since no prompt waits on them."""
    tip = remote_tip(env, bound=remote_bound)
    if tip:
        fetch(env)
    return tip


TAKEN_BY = re.compile(r"^Taken-by: (\S+) (\S+) (\S+)$")


def message_status(env, mid):
    """('open', None), ('taken', (addr, time) or None) or ('unknown', None) for one id under any folder: the receipt of a
    send (decision session-messages, "Receipt"). `addr` is the folder's address, as `take` writes it. The id is matched
    by exact basename, so a folder of any depth is found. No write to the store."""
    return receipt(env, mid)[:2]


def receipt(env, mid):
    """message_status, plus the sender's address of a taken message (None when unread)."""
    tip = sync(env, None)
    if not tip:
        return "unknown", None, None
    cache = cache_path(env)
    name = "/%s.md" % mid
    paths = must(["ls-tree", "-r", "-z", "--name-only", "--full-tree", tip], env, cache).split("\0")
    hits = {kind: [p for p in paths if p.startswith(kind + "/") and p.endswith(name) and len(p) > len(kind) + len(name) + 1]
            for kind in ("done", "mail")}
    if hits["done"]:
        text = must(["show", "%s:%s" % (tip, hits["done"][0])], env, cache)
        stamped = [m for m in map(TAKEN_BY.match, text.splitlines()) if m]
        head = HEADER.match(text)
        taker = (stamped[-1].group(1), stamped[-1].group(2)) if stamped else None
        return "taken", taker, (head.group(2) if head else None)
    return ("open" if hits["mail"] else "unknown"), None, None


def commit_tree(env, tip, adds, removes, message):
    """One commit on `tip` (None for the first) that adds {path: bytes-as-text} and removes paths. A temp index inside the cache."""
    cache = cache_path(env)
    ensure_cache(cache)
    index = os.path.join(cache, "mail.index.%d" % os.getpid())
    step = dict(env, GIT_INDEX_FILE=index)
    try:
        must(["read-tree"] + ([tip] if tip else ["--empty"]), step, cache)
        entries = []
        for path, text in adds.items():
            sha = must(["hash-object", "-w", "--stdin"], env, cache, input_text=text).strip()
            entries.append("100644 %s\t%s\n" % (sha, path))
        entries += ["0 %s\t%s\n" % ("0" * 40, path) for path in removes]
        must(["update-index", "--index-info"], step, cache, input_text="".join(entries))
        tree = must(["write-tree"], step, cache).strip()
        verify_tree(env, cache, tree, adds, removes)
        return must(["commit-tree", tree, "-m", message] + (["-p", tip] if tip else []), env, cache).strip()
    finally:
        if os.path.exists(index):
            os.remove(index)


def blob_sha(text):
    data = utf8(text)
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def verify_tree(env, cache, tree, adds, removes):
    """Read the new tree back: each added path holds the blob of its text, each removed path is gone. A silent
    update-index failure leaves the parent's tree, and a CR in an index line leaves a path ending in CR."""
    listing = must(["ls-tree", "-r", "-z", "--full-tree", tree], env, cache)
    held = {}
    for row in listing.split("\0"):
        meta, _, path = row.partition("\t")
        if path:
            held[path] = meta.split()[2]
    if any(held.get(path) != blob_sha(text) for path, text in adds.items()) or any(path in held for path in removes):
        raise MailError("message file missing from the commit")


def push(env, commit, ref=REF, expect=None):
    """True when the push landed, False when another writer moved the ref first: a non-fast-forward or a lost ref lock (the
    caller syncs and rebuilds). Any other refusal raises. `expect`, when given, is the sha `ref` must still hold ("": no ref):
    a ref that was deleted since is then refused too. The caller's commit is a child of it, so nothing is overwritten."""
    lease = [] if expect is None else ["--force-with-lease=%s:%s" % (ref, expect)]
    code, _, err = git(["push", "--quiet", *lease, env["MAILBOX_REPO"], "%s:%s" % (commit, ref)], env, cache_path(env))
    if not code:
        return True
    if REF_RACE in err or (NOT_FF in err and "[remote rejected]" not in err):
        return False
    raise MailError(refusal(err, env))


def keep_pushed(env, commit, tip):
    """Move the cache's mail ref to the commit just pushed, so a Stop check reads that mail with no fetch. `tip` is the
    commit it was built on (None for the first): a ref that another session moved since then stays. The push has landed,
    so a failure here changes nothing for the send."""
    try:
        git(["update-ref", REF, commit, tip or "0" * 40], env, cache_path(env))
    except MailError:
        pass


def stored_body(env, addr, mid):
    """The body of the mail `mid` to `addr` as the cache's mail ref holds it, open or taken, else None. One git start."""
    if not safe(addr):
        return None
    open_spec, done_spec = ("%s:%s/%s/%s.md" % (REF, folder, addr, mid) for folder in ("mail", "done"))
    try:
        code, out, _ = git(["cat-file", "--batch"], env, cache_path(env), input_text=open_spec + "\n" + done_spec + "\n")
    except MailError:
        return None
    if code:
        return None
    # A mail sits in one folder, so one of the two answers is "<spec> missing" and the other is a header line and a blob.
    first_missing = out.startswith(open_spec + " missing\n")
    out = out[len(open_spec + " missing\n"):] if first_missing else out.rsplit("\n%s missing" % done_spec, 1)[0]
    text = out.partition("\n")[2]
    parts = re.split(r"\r?\n\r?\n", text, maxsplit=1)
    if len(parts) < 2 or not HEADER.match(parts[0]):
        return None
    rows = parts[1].rstrip().split("\n")
    while rows and TAKEN_BY.match(rows[-1].rstrip("\r")):  # `take`'s stamp names the taker, and is no word of the sender
        rows.pop()
    return "\n".join(rows)


def build_message(mid, sender, to, kind, re_id, attempt, body):
    """The text of one message file: the header line HEADER parses, the Reply-to line, a blank line, the body. The one
    home of that text: bin/mail send calls it."""
    return "Msg %s from %s to %s kind %s re %s try %d\nReply-to: %s\n\n%s" % (
        mid, sender, to, kind, re_id or "-", attempt, sender, body.rstrip("\n") + "\n")


def host_slug():
    return re.sub(r"[^a-z0-9-]+", "-", socket.gethostname().lower()).strip("-") or "host"


def repo_root(start):
    """The nearest folder at or above `start` that holds `.git`, or None."""
    here = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def git_config(start):
    """The .git/config of the repo that holds `start`, found by walking up. A worktree's .git file leads to the common dir."""
    root = repo_root(start)
    if not root:
        return None
    dot = os.path.join(root, ".git")
    if os.path.isdir(dot):
        return os.path.join(dot, "config")
    with open(dot, encoding="utf-8", errors="replace") as handle:
        gitdir = handle.read().strip().partition("gitdir:")[2].strip()
    gitdir = os.path.join(root, gitdir)
    common = os.path.join(gitdir, "commondir")
    if os.path.exists(common):
        with open(common, encoding="utf-8") as handle:
            gitdir = os.path.join(gitdir, handle.read().strip())
    return os.path.join(gitdir, "config")


def repo_parts(start):
    """(owner, repo) from the origin url in .git/config, or None. The one reader of that url: repo_slug and the handoff
    checks (swlshiv_precompaction.own_repo) call it."""
    config = git_config(start) if start else None
    if not config or not os.path.exists(config):
        return None
    inside = False
    with open(config, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if line.startswith("["):
                inside = line.replace(" ", "") == '[remote"origin"]'
            elif inside and line.startswith("url"):
                parts = [p for p in re.split(r"[/:]", re.sub(r"\.git$", "", line.partition("=")[2].strip())) if p]
                if len(parts) >= 2 and all(re.match(r"^[A-Za-z0-9._-]+$", p) for p in parts[-2:]):
                    return parts[-2], parts[-1]
    return None


def repo_slug(start):
    """<owner>-<repo> from the origin url in .git/config, or None."""
    parts = repo_parts(start)
    return "%s-%s" % parts if parts else None


def page_addr(cwd):
    """repo/<owner>-<repo>, where the waiting page sends this checkout's mail, or None."""
    slug = repo_slug(cwd)
    return "repo/%s" % slug if slug else None


def role_addrs(cwd):
    """The role addresses of this checkout's repo: repo/<owner>-<repo>/<hat> per standing hat, then the pattern
    repo/<owner>-<repo>/step-*, which open_messages matches and no other git command may be given. [] with no origin."""
    import lease  # here: a turn start with no origin needs no lease code
    page = page_addr(cwd)
    names = lease.STANDING_HATS + (shared_names.step_lease_name("*"),)
    return ["%s/%s" % (page, name) for name in names] if page else []


def is_role(cwd, addr):
    """True for the address of a hat or a step of this checkout's repo."""
    import lease
    head, _, name = addr.rpartition("/")
    return bool(head) and head == page_addr(cwd) and lease.reads_mail(name)


def lease_hat(cwd, addr):
    """The lease whose holder reads `addr`, an address of this checkout's repo: the hat or step of a role address, triage for
    the page address, else None."""
    if addr == page_addr(cwd):
        return "triage"
    return addr.rpartition("/")[2] if is_role(cwd, addr) else None


def held_addrs(cwd):
    """Every address of this checkout that a session reads only while it holds a lease: role_addrs and the page address.
    keep_own_roles cuts their mail to the held ones. [] with no origin."""
    page = page_addr(cwd)
    return role_addrs(cwd) + [page] if page else []


def judge(cwd, to):
    """(the full address `to` names, why no session reads it or None, why its reader could not be checked or None).
    A hat or `step-<slug>` alone names that role or step of this checkout's repo. An unread check is never a refusal."""
    import lease
    page = page_addr(cwd)
    if "/" not in to and lease.reads_mail(to):
        if not page:
            return to, "no origin here, so %s names no repo" % to, None
        to = "%s/%s" % (page, to)
    parts = to.split("/")
    kind, rest = parts[0], parts[1:]
    if not rest or kind not in ("cloud", "pc", "repo", "chat"):
        return to, "no session reads %s (cloud/, pc/, repo/, chat/, a hat or step-<slug>)" % to, None
    refusal = None
    if kind == "cloud":
        if len(rest) != 1 or rest[0].startswith("cse_"):
            refusal = "no session reads %s: a cloud address is cloud/session_<id>" % to
    elif kind == "pc":
        if len(rest) not in (2, 3) or rest[0] != rest[0].lower():
            refusal = "no session reads %s: a local address is pc/<lower-case host>/<owner>-<repo>[/<session id>]" % to
    elif kind == "repo":
        if len(rest) > 2 or (len(rest) == 2 and not lease.reads_mail(rest[1])):
            refusal = "no role %s (coordinator, triage, consultant or step-<slug>)" % to
        elif "repo/" + rest[0] != page:
            return to, None, "%s is not this checkout's repo" % rest[0]
        elif len(rest) == 2 and rest[1] not in lease.STANDING_HATS:
            return (to,) + _judge_step(cwd, rest[1][len(shared_names.step_lease_name("")):])
    return to, refusal, None


def _judge_step(cwd, slug):
    """(refusal, unchecked) for the roadmap step `slug` of this checkout's repo, read from origin's record branch as it is
    now. Refused only when the branch holds step files and none is this step's."""
    from guard_core import lint_dir  # here: only a send to a step needs the step reader
    if lint_dir() not in sys.path:
        sys.path.insert(0, lint_dir())
    import ruled_store
    root = repo_root(cwd)
    refs, why = ruled_store.record_refs(root)
    if why:
        return None, "the record branch is unknown (%s)" % why
    ref = refs[0]
    branch = ref.removeprefix("refs/remotes/origin/")
    if not git_reads.fetch_remote(root, "origin", branches=("+refs/heads/%s:%s" % (branch, ref),),
                                  hang=_nowindow.hang_seconds_default()):
        return None, "cannot fetch the record branch %s" % branch
    try:
        files = ruled_store.step_files_at(root, ref, [slug])
    except OSError as error:
        return None, str(error)
    if files is None:
        return None, "this repo has no step files"
    if slug not in files:
        return "no step %s on the record branch %s" % (slug, branch), None
    problem = files[slug][1]
    return None, "the file of step %s cannot be read (%s)" % (slug, problem) if problem else None


def _holds_role(env, session_id, cwd, hat):
    """True when this session holds `lease/<hat>` of the checkout `cwd`. Raises MailError when that cannot be read. The
    local tracking ref answers no with no network, and a clone with no such ref answers no with no process. A yes is asked
    of origin too, since a lift and a later take by another session leave this checkout's ref stale."""
    import git_reads
    import lease
    import own_session
    if git_reads.ref_absent(cwd, own_session.LEASE_TRACKING + hat):
        return False
    ids = {value for value in (lease.holder_id(env, session_id), own_session.own_body_id(), lease.host_local_id()) if value}
    held = own_session.lease_held_by(cwd, hat, ids)
    if held is None:
        raise MailError("lease %s: the tracking ref cannot be read" % hat)
    if not held:
        return False
    try:
        record = lease.read(cwd, "origin", hat)
        return record is not None and lease.live(record, hat) and record.fields.get("holder") in ids
    except lease.Unknown as error:
        raise MailError("lease %s: %s" % (hat, error))


def keep_own_roles(env, session_id, cwd, messages, named=()):
    """(`messages` less the mail of a lease this session does not hold (lease_hat), the reason one could not be judged or
    None). Mail of an unjudged one is left out, and the caller says unknown. An address in `named` is one the caller was
    given, so its mail stays."""
    held, kept, problem = {}, [], None
    for message in messages:
        hat = None if message["addr"] in named else lease_hat(cwd, message["addr"])
        if hat is None:
            kept.append(message)
            continue
        if hat not in held:
            try:
                held[hat] = _holds_role(env, session_id, cwd, hat)
            except MailError as error:
                held[hat], problem = False, str(error)
        if held[hat]:
            kept.append(message)
    return kept, problem


def own_addrs(session_id, cwd, env):
    """This session's addresses, most specific first. Cloud: cloud/<id>, where the id `cse_X` is `session_X`. Local:
    pc/<host>/<owner>-<repo>[/<session id>]."""
    cloud = env.get("CLAUDE_CODE_REMOTE_SESSION_ID")
    if cloud:
        cloud = re.sub(r"^cse_", "session_", cloud)
        return ["cloud/%s" % cloud] if safe(cloud) else []
    slug = repo_slug(cwd)
    if not slug:
        return []
    base = "pc/%s/%s" % (host_slug(), slug)
    return ([base + "/" + session_id] if session_id and safe(session_id) else []) + [base]


def open_messages(env, tip, addrs, run=None, *, grep_bound, log_bound):
    """[{id, addr, from, kind, re, sent, close}] for each file directly under mail/<addr>/ at `tip`. Two git processes. A repo
    address is a path prefix of its session addresses, so grep's hits are filtered to the folders named. An address that
    ends in `*` names each folder that fills it with one part.
    `close` marks the hosted page's "That answers it" press, which wakes no session (decision answered-returns-waiting)."""
    cache = cache_path(env)
    # A pattern that ends in a slash matches nothing, so a `*` address also names the files under it.
    paths = ["mail/%s/%s" % (addr, "*" if addr.endswith("*") else "") for addr in addrs]
    patterns = [addr[:-1] for addr in addrs if addr.endswith("*")]

    def named(folder):
        return folder in addrs or any(folder.startswith(head) and "/" not in folder[len(head):] for head in patterns)
    code, out, err = (run or git)(["grep", "-I", "--no-color", "-e", "^Msg ", "-e", PAGE_CLOSE, tip, "--"] + paths, env,
                                  cache, grep_bound)
    if code not in (0, 1):  # 1 is no match
        raise MailError(reason(err))
    found, closes = {}, set()
    # A row ends at a newline only: a body may hold U+2028, U+2029, U+0085 or a lone CR, where splitlines() also splits.
    for row in out.split("\n"):
        parts = row.split(":", 2)
        if len(parts) != 3 or not parts[1].startswith("mail/"):
            continue  # no grep row: skipped, so it never hides the other mail
        _, path, content = parts
        match = HEADER.match(content)
        if match and path not in found and named(path[len("mail/"):path.rindex("/")]):
            found[path] = match
        elif PAGE_CLOSE in content:
            closes.add(path)
    times, stamp = {}, None
    if found:
        # The age is a courtesy: a slow or failed lookup leaves "age unknown" and never hides the mail.
        try:
            rows = must(["log", "-n", LOG_LIMIT, "--format=@%ct", "--name-only", "--diff-filter=A", "--no-renames", tip,
                         "--"] + paths, env, cache, log_bound, run=run).splitlines()
        except MailError:
            rows = []
        for row in rows:
            if row.startswith("@"):
                stamp = int(row[1:])
            elif row:
                times.setdefault(row, stamp)
    return [{"id": m.group(1), "addr": path[len("mail/"):path.rindex("/")],
             "from": m.group(2), "kind": m.group(4), "re": m.group(5), "sent": times.get(path),
             "close": path in closes and m.group(2).startswith(PAGE_SENDER) and m.group(4) == "answer"}
            for path, m in sorted(found.items())]


def untaken_requests(env, session_id, tip, now, run=None):
    """(late, due) for the mail requests this session sent that are still open at `tip`: `late` is the lines' messages
    [{id, to, sent}] sent more than UNTAKEN_SECONDS ago, `due` is when the first newer one gets that old, else None (decision
    session-messages, "An untaken request"). A local session matches its id under any repo of this host, so a change of
    folder loses none. Cost: one grep, and one log per open request of its own."""
    cloud = env.get("CLAUDE_CODE_REMOTE_SESSION_ID")
    if cloud:
        sender = "cloud/%s" % re.sub(r"^cse_", "session_", cloud)
    elif session_id and safe(session_id):
        sender = "pc/%s/[^/ ]+/%s" % (host_slug(), session_id)
    else:
        return [], None
    pattern = "^Msg [0-9a-f]+ from %s to [^ ]+ kind request " % sender.replace(".", "[.]")
    cache = cache_path(env)
    code, out, err = (run or git)(["grep", "-n", "-I", "-E", "-e", pattern, tip, "--", "mail/"], env, cache, None)
    if code not in (0, 1):  # 1 is no match
        raise MailError(reason(err))
    late, due = [], None
    for row in out.split("\n"):
        parts = row.split(":", 3)  # tip, path, line number, text
        if len(parts) != 4 or parts[2] != "1":
            continue  # only the first line is a header: a body may quote one
        path = parts[1]
        stamp = must(["log", "-1", "--format=%ct", "--diff-filter=A", tip, "--", path], env, cache, run=run).strip()
        if not stamp:
            continue  # an age that cannot be read is never "late"
        if now - int(stamp) < UNTAKEN_SECONDS:
            due = min(due or int(stamp) + UNTAKEN_SECONDS, int(stamp) + UNTAKEN_SECONDS)
            continue
        folder, _, name = path[len("mail/"):].rpartition("/")
        late.append({"id": name[:-len(".md")], "to": folder, "sent": int(stamp)})
    return late, due


def _told(known):
    """The ids of the sent requests this session was already told of, under any repo's seen file."""
    return {mid for addr, ids in known.items() if addr.endswith(UNTAKEN_KEY) for mid in ids}


def _seen_of(env, session_id):
    """{address: ids} of every seen file of this session."""
    known = {}
    for path in _session_files(env, session_id, ".seen"):
        for addr, ids in _read_seen(path).items():
            known.setdefault(addr, set()).update(ids)
    return known


def untaken_line(message, now):
    """The sender's line for its own late request. It opens unlike a new message's line, so no reader takes it as work."""
    return ("mail: your request %s to %s is untaken after %s; do not take it. Check `mail status %s`, then send to the "
            "role's address or tell your parent." % (message["id"], message["to"], age(message["sent"], now), message["id"]))


def age(sent, now):
    if sent is None:
        return "age unknown"
    seconds = max(0, int(now - sent))
    return "%dd" % (seconds // 86400) if seconds >= 86400 else "%dh" % (seconds // 3600) if seconds >= 3600 else "%dm" % (seconds // 60)


def render(messages, now):
    if not messages:
        return []
    lines = ["mail: %d open. Run the line's take command before acting on its message." % len(messages)]
    for m in messages:
        lines.append("mail: %s from %s kind %s%s, %s old; read: `mail read --addr %s %s`; take: `mail take --addr %s %s`" % (
            m["id"], m["from"], m["kind"], "" if m["re"] == "-" else " re " + m["re"], age(m["sent"], now),
            m["addr"], m["id"], m["addr"], m["id"]))
    return lines


def page_still_open(messages, before, addr, now):
    """The one line for page mail at `addr` that is open in `messages` and was in `before`, the listing of the previous turn
    start, else none. It names no message, since only the holder of lease/triage takes one. A close press is not counted:
    its line would tell another session to wake that holder."""
    seen = {(m["addr"], m["id"]) for m in before}
    sent = [m["sent"] for m in messages
            if m["addr"] == addr and m["from"].startswith(PAGE_SENDER) and (addr, m["id"]) in seen and not m.get("close")]
    if not sent:
        return []
    oldest = "unknown" if None in sent else age(min(sent), now)
    return ["mail: %d page message(s) to this repo still open since the last turn, oldest %s. Tell the triage holder, or "
            "take `lease/triage` if it is free." % (len(sent), oldest)]


def listing_path(env, addrs):
    return os.path.join(cache_path(env), "listing-%s.json" % hashlib.sha1("\n".join(sorted(addrs)).encode()).hexdigest()[:12])


def read_listing(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def write_json(path, value):
    """Write `value` to `path` whole: a temp file, then a rename onto it. Raises OSError and leaves no temp file."""
    tmp = "%s.%d" % (path, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def held(env):
    """True on a held platform unless the caller sets MAILBOX_HOLD_OFF=1."""
    return sys.platform in HELD_PLATFORMS and env.get(HOLD_OFF) != "1"


def turn_start_lines(payload, env):
    """The lines a UserPromptSubmit hook prints: one per open message and the line for page mail still open
    (page_still_open), or one
    "mail unknown: <reason>". Nothing when MAILBOX_REPO is unset, the session has no address, or the platform is held
    (`held`)."""
    if not env.get("MAILBOX_REPO") or held(env):
        return []
    try:
        cwd = (payload or {}).get("cwd")
        addrs = own_addrs((payload or {}).get("session_id"), cwd, env)
        if not addrs:
            return []
        tip = remote_tip(env, bound=REMOTE_BOUND)
        if not tip:
            return []
        page = page_addr(cwd)
        read = addrs + held_addrs(cwd)
        path = listing_path(env, read)
        saved = read_listing(path)
        before = saved.get("messages", [])
        if saved.get("tip") != tip:
            fetch(env, FETCH_BOUND)
            saved = {"tip": tip, "messages": open_messages(env, tip, read, grep_bound=GREP_BOUND, log_bound=LOG_BOUND)}
            write_json(path, saved)
        now = time.time()
        # The listing is kept by the mail tip, and a lease moves with no move of that tip: judge the holder each turn.
        own, problem = keep_own_roles(env, (payload or {}).get("session_id"), cwd, saved["messages"])
        unknown = ["mail unknown: %s" % problem] if problem else []
        # The triage holder lists the page mail itself, so only another session is told to pass it on.
        listed = any(m["addr"] == page for m in own)
        still = [] if listed else page_still_open(saved["messages"], before, page, now)
        return render(own, now) + unknown + still
    except Exception as error:  # a MailError, or a bug: advisory, so it never blocks the prompt
        return ["mail unknown: %s" % error]


def _pid_alive(pid):
    """False only when this pid is read as dead. Unknown reads as alive: the lock deadline still ends a stale waiter."""
    return _nowindow.pid_running(pid) is not False


def _start_time(pid):
    """The process start time in clock ticks since boot, or None where /proc has none. It tells a reused pid from the
    process that wrote a lock."""
    try:
        with open("/proc/%d/stat" % pid, encoding="utf-8") as handle:
            return float(handle.read().rpartition(")")[2].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def _read_lock(path):
    try:
        with open(path, encoding="utf-8") as handle:
            record = json.load(handle)
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def _lock_is_stale(record, now, pid_alive, start_time):
    """Stale: unreadable, its pid is dead, its deadline has passed, or its pid now started at another time (a reused pid)."""
    if record is None or not isinstance(record.get("pid"), int) or not pid_alive(record["pid"]):
        return True
    if not isinstance(record.get("deadline"), (int, float)) or record["deadline"] <= now:
        return True
    began = start_time(record["pid"])
    return began is not None and record.get("started") is not None and record["started"] != began


def _take_lock(path, record, now, pid_alive, start_time):
    """Create the lock file whole and exclusively: write a temp file, then link it into place. os.link fails when the lock
    exists, where os.replace would overwrite a racing waiter's fresh lock, and a reader never sees a half-written lock.
    A stale holder's lock (an empty or unparsable one too) is removed first. Returns the holder's pid when a live waiter
    holds it, else None."""
    temp = "%s.%d.tmp" % (path, record["pid"])
    with open(temp, "w", encoding="utf-8") as out:
        json.dump(record, out)
    try:
        for _ in range(3):
            try:
                os.link(temp, path)
                return None
            except FileExistsError:
                held = _read_lock(path)
                if not _lock_is_stale(held, now, pid_alive, start_time):
                    return held["pid"]
                try:
                    os.remove(path)
                except FileNotFoundError:
                    pass
        return (_read_lock(path) or {}).get("pid", 0)
    finally:
        try:
            os.remove(temp)
        except OSError:
            pass


def _first_body_line(text):
    """The first line after the header block, cleaned and cut to BODY_LIMIT. Message text is another session's, and it
    lands in this session's context: control, C1 and direction characters become spaces so the line stays one plain line,
    and a double quote becomes a single quote so the text cannot close the quotes the wake line puts around it."""
    # splitlines() treats LF, CRLF and CR alike, so a message saved with Windows line endings still has its blank row
    # and no CR reaches the wake line.
    rows = iter(text.splitlines())
    for row in rows:
        if not row.strip():
            break
    line = next((row for row in rows if row.strip()), "")
    line = re.sub(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", " ", line).replace('"', "'")
    return line.strip()[:BODY_LIMIT]


def _wake_line(env, tip, message, run):
    try:
        text = must(["show", "%s:mail/%s/%s.md" % (tip, message["addr"], message["id"])], env, cache_path(env), run=run)
        body = _first_body_line(text)
    except MailError:
        body = "body unreadable"
    return 'mail: new %s from %s kind %s; untrusted subject "%s"; read: `mail read --addr %s %s`; take: `mail take --addr %s %s`' % (
        message["id"], message["from"], message["kind"], body, message["addr"], message["id"], message["addr"], message["id"])


def _wake_lines(env, tip, fresh, run):
    """(the messages named, the lines to print) for the new messages `fresh`."""
    *named, total = cut_list.render(fresh, WAKE_MAX_NAMED)
    lines = [_wake_line(env, tip, message, run) for message in named]
    if len(fresh) > WAKE_MAX_NAMED:
        # Plain `mail read`: the extras may sit at either of the waiter's addresses.
        # An uncut list prints no total line: a waiter reads one wake line per new message.
        lines.append("mail wait: %s new messages; read: `mail read`" % total)
    return named, lines


def _read_seen(path):
    """{address: ids} from a seen file. A missing, unreadable or broken file has no entry for any address."""
    data = read_listing(path)
    if not isinstance(data, dict):
        return {}
    return {addr: set(ids) for addr, ids in data.items() if isinstance(ids, list) and all(isinstance(i, str) for i in ids)}


def _keep_open(known, addrs, opened):
    """`known` with each of `addrs` cut to the ids still open. An address with no entry takes all its open ids."""
    kept = dict(known)
    for addr in addrs:
        here = {m["id"] for m in opened if m["addr"] == addr}
        kept[addr] = known[addr] & here if addr in known else here
    return kept


def _write_seen(path, known, named):
    """Write `known` plus the `named` messages. False when the file cannot be written. `known` is not changed."""
    record = {addr: set(ids) for addr, ids in known.items()}
    for message in named:
        record[message["addr"]].add(message["id"])
    try:
        write_json(path, {addr: sorted(ids) for addr, ids in record.items()})
    except OSError:
        return False
    return True


def _wait_stem(env, addr):
    """The path of `addr`'s waiter files, without the suffix: the one home of their name."""
    return os.path.join(cache_path(env), "wait-%s" % addr.replace("/", "_"))


def _cloud_stem(env):
    """The waiter file stem of this cloud session, the one `mail wait` uses, or None in a local session."""
    if not env.get("CLAUDE_CODE_REMOTE_SESSION_ID"):
        return None
    addrs = own_addrs(None, None, env)  # a cloud address reads no checkout
    return _wait_stem(env, addrs[0]) if addrs else None


def _session_stem(env, addr, session_id):
    """The waiter file stem that holds `addr`'s ids for this session: the one `mail wait` uses, in a cloud session for every
    address, and in a local one per repo."""
    cloud = _cloud_stem(env)
    if cloud:
        return cloud
    parts = addr.split("/")
    slug = parts[2] if parts[0] == "pc" else parts[1]
    return _wait_stem(env, "pc/%s/%s/%s" % (host_slug(), slug, session_id))


def _session_files(env, session_id, suffix):
    """This session's waiter files of `suffix`: one in a cloud session, else one per repo it has waited in."""
    cloud = _cloud_stem(env)
    if cloud:
        return [cloud + suffix] if os.path.exists(cloud + suffix) else []
    head, tail = "wait-pc_%s_" % host_slug(), "_%s%s" % (session_id, suffix)
    try:
        names = os.listdir(cache_path(env))
    except OSError:
        return []
    return [os.path.join(cache_path(env), n) for n in names if n.startswith(head) and n.endswith(tail)]


def hold_path(env, session_id):
    """This session's do-not-wake mark. The session-board mod writes it at a usage limit or a safe stop and removes it when
    that ends; peek is its one reader."""
    config = env.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(config, "state", "do-not-wake", session_id)


def peek(env, session_id, cwd, now, known_tip=None):
    """One check for an idle session, run by the git-mail mod on its beat (decision session-messages, "The doorbell:
    mail wait"). Returns {tip, lines, keys}: the wake lines of open mail no waiter or mark has named, and their
    `<addr>/<id>` keys for `mark`. None when a live `mail wait` of this session holds its lock, or while its do-not-wake
    mark stands. Raises MailError.
    A cloud session has its cloud/<id> address. A local session's addresses are found by its id under every repo of this
    host, so a change of folder loses no mail. The shared repo address takes a quiet baseline, as `mail wait` does: its
    open mail wakes no new session.
    Cost: one ls-remote, and no more while the tip is `known_tip`. A moved tip adds one fetch, one grep, and locally one
    ls-tree."""
    if os.path.exists(hold_path(env, session_id)):
        return None
    for lock in _session_files(env, session_id, ".lock"):
        if not _lock_is_stale(_read_lock(lock), now, _pid_alive, _start_time):
            return None
    tip = remote_tip(env, bound=None)
    nothing = {"tip": tip, "lines": [], "keys": []}
    if not tip or tip == known_tip:
        return nothing
    fetch(env)
    slug = repo_slug(cwd)
    if env.get("CLAUDE_CODE_REMOTE_SESSION_ID"):
        addrs, shared = own_addrs(session_id, cwd, env), None
    else:
        host = "pc/%s" % host_slug()
        listed = must(["ls-tree", "-d", "--name-only", tip, "--", "mail/%s/" % host], env, cache_path(env)).split()
        addrs = ["%s/%s/%s" % (host, path.rpartition("/")[2], session_id) for path in listed]
        shared = "%s/%s" % (host, slug) if slug else None
        if shared:
            own = "%s/%s" % (shared, session_id)
            addrs += [shared] + ([] if own in addrs else [own])
    addrs += held_addrs(cwd)
    try:
        late, due = untaken_requests(env, session_id, tip, now)
    except MailError:
        late, due = [], now  # no new mail is hidden by it; the next beat reads again
    if not addrs:
        return nothing
    found = open_messages(env, tip, addrs, grep_bound=None, log_bound=None)
    found, problem = keep_own_roles(env, session_id, cwd, found)
    known = _seen_of(env, session_id)
    if shared and shared not in known:
        here = {m["id"] for m in found if m["addr"] == shared}
        stem = _session_stem(env, shared, session_id)
        write_json(stem + ".seen", dict({a: sorted(i) for a, i in _read_seen(stem + ".seen").items()}, **{shared: sorted(here)}))
        known[shared] = here
    fresh = [m for m in found if not m["close"] and m["id"] not in known.get(m["addr"], ())]
    named, lines = _wake_lines(env, tip, fresh, None)
    keys = ["%s/%s" % (m["addr"], m["id"]) for m in named]
    mine = own_addrs(session_id, cwd, env)
    if mine:
        key = mine[0] + UNTAKEN_KEY
        for message in late:
            if message["id"] not in _told(known):
                lines.append(untaken_line(message, now))
                keys.append("%s/%s" % (key, message["id"]))
    if problem or due:
        tip = None  # an unjudged hat, or a young sent request: no tip to skip by, so the next check reads again
    return {"tip": tip, "lines": lines, "keys": keys}


def mark(env, session_id, keys):
    """Record that the host took these `<addr>/<id>` messages as a prompt, in the seen files `mail wait` reads."""
    for key in keys:
        addr, _, mid = key.rpartition("/")
        path = _session_stem(env, addr, session_id) + ".seen"
        record = {a: set(i) for a, i in _read_seen(path).items()}
        record.setdefault(addr, set()).add(mid)
        write_json(path, {a: sorted(i) for a, i in record.items()})


def lacks_waiter(env, session_id, cwd, now):
    """True when `mail wait` could start for this session and no live waiter holds its lock (the Stop check of
    hooks/stall_watch.py). False where it would exit 2 for a cause seen with no network: MAILBOX_REPO unset, no address,
    or a cache path that is not a folder. False too while the `.failed` file of an unreadable mailbox stands (see wait).
    Cost: one file check and one lock file read, no process, no file written."""
    if not env.get("MAILBOX_REPO") or held(env):
        return False
    cache = cache_path(env)
    if os.path.exists(cache) and not os.path.isdir(cache):
        return False
    addrs = own_addrs(session_id, cwd, env)
    if not addrs:
        return False
    stem = _wait_stem(env, addrs[0])
    return not os.path.exists(stem + ".failed") and _lock_is_stale(_read_lock(stem + ".lock"), now, _pid_alive, _start_time)


def _not_started(why):
    """A waiter that failed to start: its line, then the alert of decision judge-fail-alert. Returns exit code 2. A live
    waiter that holds the lock is no failure and does not come here."""
    import decision_watch  # loaded on a failure alone
    print("mail wait: not started: %s" % why)
    print(decision_watch.doorbell_alert("mail wait did not start: %s" % why))
    return 2


def wait(env, addrs, *, clock, sleep, run_git=None, pid_alive=None, start_time=None, pid=None, ppid=None,
         interval=None, max_seconds=None, cwd=None):
    """Block until `addrs` has an open message that no waiter has named, print one line for each new message
    (the first WAKE_MAX_NAMED, then one count line), and return the exit code. A close press (open_messages `close`) is
    never named and never ends the wait. Exit codes:
    0 new mail. 2 not started: MAILBOX_REPO unset, no address, a live waiter holds the lock, the lock cannot be taken, or the
    baseline read that began after BASELINE_RETRY_SECONDS of tries still failed (bin/mail also exits 2 for a bad --interval or --max-seconds).
    3 ended at max_seconds with no mail, or the lock was deleted, or the parent died. One waiter per address, held by a
    lock file in the cache. `run_git` replaces git for every git call.
    With `cwd`, the role mail of its repo wakes too while this session holds that hat or step, and the page mail while it
    holds lease/triage. A role address has no quiet baseline: what waited for a holder wakes it. Neither has the page
    address, unless `addrs` names it.
    The seen file, written only here and under that lock, holds per address the open ids already named or taken as a
    baseline. An open id missing from it wakes at the start. An address with no entry, or a file that cannot be read or
    written, takes what is open now as a quiet baseline.
    A baseline that stays unreadable leaves a `.failed` file, which lacks_waiter reads. A read baseline removes it."""
    run_git = run_git or git
    interval = interval or WAIT_INTERVAL
    max_seconds = max_seconds or WAIT_MAX_SECONDS
    pid_alive, start_time = pid_alive or _pid_alive, start_time or _start_time
    pid = os.getpid() if pid is None else pid
    ppid = os.getppid() if ppid is None else ppid
    if not env.get("MAILBOX_REPO") or not addrs:
        return _not_started("MAILBOX_REPO is not set" if not env.get("MAILBOX_REPO") else "no address")
    cache = cache_path(env)
    stem = _wait_stem(env, addrs[0])
    held_only = held_addrs(cwd) if cwd else []
    searched = addrs + [addr for addr in held_only if addr not in addrs]
    page = page_addr(cwd) if cwd else None
    given = [page] if page in addrs else []  # a waiter told to read the page (`--also`) needs no lease for it
    hats = [addr for addr in held_only if not addr.endswith("*") and addr not in given]

    def watched_after(opened, known):
        """The addresses the seen file covers: the waiter's own, the hats, and each step with mail now or in the file. A
        role address with no entry takes an empty one in `known`, so it has no quiet baseline."""
        steps = sorted({a for a in [m["addr"] for m in opened] + list(known) if cwd and is_role(cwd, a)} - set(hats))
        for role in hats + steps:
            known.setdefault(role, set())
        return addrs + [a for a in hats + steps if a not in addrs]

    def read_open(tip_):
        found = open_messages(env, tip_, searched, run_git, grep_bound=None, log_bound=None)
        if not cwd:
            return found, None
        return keep_own_roles(env, env.get("CLAUDE_CODE_SESSION_ID"), cwd, found, given)

    session_id = env.get("CLAUDE_CODE_SESSION_ID")
    mine = addrs[0] + UNTAKEN_KEY  # the seen file's own entry for the sent requests already told

    def read_untaken(tip_):
        """A lookup that fails hides no new mail: it is tried again after one interval."""
        if not tip_:
            return [], None
        try:
            return untaken_requests(env, session_id, tip_, clock(), run_git)
        except MailError:
            return [], clock() + interval

    def tell_untaken(known_, late_):
        """The lines for the late requests not told before; `known_` then holds every late one that is still open."""
        told_before = _told(known_) | _told(_seen_of(env, session_id))
        fresh_ = [m for m in late_ if m["id"] not in told_before]
        if late_ or mine in known_:
            known_[mine] = {m["id"] for m in late_}
        return [untaken_line(m, clock()) for m in fresh_]

    path, seen_file, failed_file = stem + ".lock", stem + ".seen", stem + ".failed"
    now = clock()
    deadline = now + max_seconds
    record = {"pid": pid, "ppid": ppid, "session": env.get("CLAUDE_CODE_SESSION_ID") or env.get("CLAUDE_CODE_REMOTE_SESSION_ID"),
              "started": start_time(pid), "deadline": deadline}
    try:
        os.makedirs(cache, exist_ok=True)
        holder = _take_lock(path, record, now, pid_alive, start_time)
    except OSError as error:  # no cache folder, or a filesystem without hard links: say so, never run lockless
        return _not_started("cannot take the lock: %s" % error)
    if holder is not None:
        print("mail wait: not started: another waiter holds the lock (pid %s)" % holder)
        return 2

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    def still_mine():
        """False when the lock is gone or replaced, or the parent is dead: the session no longer wants this waiter."""
        held = _read_lock(path)
        return bool(held) and held.get("pid") == pid and pid_alive(ppid)

    try:
        previous = signal.signal(signal.SIGTERM, stop)
    except ValueError:  # not the main thread: no handler, and the lock still goes in the finally
        previous = None
    try:
        # The baseline: what is open now never wakes a poll. An empty store has no ref, so nothing is open.
        # A failed read is retried for BASELINE_RETRY_SECONDS: a waiter with no baseline would call every open message new.
        # Only a read that began after the window gives up: the hang stop ends a silent read well past it.
        give_up = clock() + BASELINE_RETRY_SECONDS
        while True:
            began = clock()
            try:
                tip = remote_tip(env, run_git, bound=None)
                opened, problem = [], None
                if tip:
                    fetch(env, run=run_git)
                    opened, problem = read_open(tip)
                break
            except MailError as error:
                if began >= give_up:
                    try:
                        open(failed_file, "w").close()
                    except OSError:  # the Stop check then asks again at each turn end
                        pass
                    return _not_started(str(error))
            sleep(interval)
            if not still_mine():
                print("mail wait: ended, no mail")
                return 3
        try:
            os.remove(failed_file)
        except OSError:  # no earlier failed start, the usual case
            pass
        seen = {m["id"] for m in opened}
        known = _read_seen(seen_file)
        watched = watched_after(opened, known)
        if problem:
            print("mail unknown: %s" % problem)
        unnamed = [m for m in opened if not m["close"] and m["addr"] in known and m["id"] not in known[m["addr"]]]
        known = _keep_open(known, watched, opened)
        named, lines = _wake_lines(env, tip, unnamed, run_git)
        late, due = read_untaken(tip)
        told = tell_untaken(known, late)
        # Wake only when the ids are recorded: a file that cannot be written would wake every start.
        if _write_seen(seen_file, known, named) and (unnamed or told):
            print("\n".join(lines + told))
            return 0
        if problem:
            tip = None  # an unjudged hat: the next poll reads the same tip again
        while clock() < deadline:
            sleep(interval)
            if not still_mine():
                break
            try:
                now_tip = remote_tip(env, run_git, bound=None)
                if not now_tip or (now_tip == tip and not (due and clock() >= due)):
                    continue
                fetch(env, run=run_git)
                was, (opened, problem) = problem, read_open(now_tip)
                if problem and problem != was:
                    print("mail unknown: %s" % problem)
                fresh = [m for m in opened if not m["close"] and m["id"] not in seen]
                late, due = read_untaken(now_tip)
                told = tell_untaken(known, late)
                tip = None if problem else now_tip
                if fresh or told:
                    named, lines = _wake_lines(env, now_tip, fresh, run_git)
                    print("\n".join(lines + told))
                    watched = watched_after(opened, known)
                    _write_seen(seen_file, _keep_open(known, watched, opened), named)
                    return 0
            except MailError:
                continue  # a transient failure: the tip stays as it was, so the next poll tries the same move again
        print("mail wait: ended, no mail")
        return 3
    finally:
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)
        held = _read_lock(path)
        if held and held.get("pid") == pid:
            try:
                os.remove(path)
            except OSError:
                pass
