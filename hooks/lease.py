#!/usr/bin/env python3
"""lease: the one home of a named lease held in git. Take it, give it back, or lift it.

Usage:
  lease take NAME [--holder ID] [--roster TEXT] [--topic TEXT] [--repo-dir D] [--remote R]
  lease give back NAME [--holder ID] [--repo-dir D] [--remote R]   (`give NAME` does the same; `give back` alone is a usage error)
  lease lift NAME [--repo-dir D] [--remote R]
  lease show NAME [--repo-dir D] [--remote R]
  lease run NAME [--holder ID] [--roster TEXT] [--repo-dir D] [--remote R] -- CMD...   (an act's lease: held while CMD runs)

A lease is the ref refs/heads/lease/NAME on the remote. Its record is a commit with an empty tree whose message lines are
`lease NAME`, `holder:`, `repo:`, `taken:`, `roster:` and `topic:`, plus `files:`, `branch:` and `touched:` once `add_files` wrote them (see add_files), and a `local:` line when the holder is the caller's own id and the host names the session by a valid local id (CLAUDE_CODE_HOST_SESSION_ID, `local_<uuid>`; the roster prints it as the id a send names; `holder:` stays the bare uuid). A standing lease has no expiry: it ends when the holder gives it back or
the owner lifts it. An act's lease (`run`, or `take` with a pid) also names `pid:`, `host:` and, once `run` has started its command, `child:`: it ends when its act ends, and reads free once
both pids are dead on this host. A run killed outright keeps the lease while its command lives. A pid on another host reads UNKNOWN, never free. A released record carries the line `expires: 0`. A give back and a lift push such a record and never
delete the ref: the cloud git proxy refuses a ref delete and every push outside refs/heads. A ref the owner deleted by hand
reads as free.

take    one force-with-lease push that names the sha it expects (empty when the ref is absent), so one of two takes at once
        loses. The holder taking again is `own` and pushes nothing. Another holder's live lease is `held`.
        `--topic` records a `topic:` line. The holder taking again under a different topic is refused and nothing changes; with no topic, or onto a
        record that has none, it is `own`. One retake writes: a plain take by the holder of a live act lease (a record with `pid:`) that records no
        other topic rewrites it as a standing lease and is `taken`; the new record has the topic given, else the one recorded.
        A take of a hat (`coordinator`, `triage`, `consultant`) that ends `taken` or `own` also prints the paths of the hat's
        role text (the operating model's bullet for it) and its brief template, then the bullet itself, so the session that took the hat reads it. It reads one
        file and starts no process. A read that fails prints no bullet and the take still exits 0.
        A take of a hat that ends `taken` or `own` also gives back the holder's `by: code` step leases, one line each.
        A take of `coordinator` or `triage` then prints one delegate-first line (`DELEGATE_FIRST`).
        A take of a step lease (`step-<slug>`) that ends `taken` or `own` then prints one line per other live step lease (`step_list`): slug,
        topic, holder, age. `bin/lane-start` prints the same lines. It holds nothing back: a listing that fails prints one `unknown` line and
        the take keeps its exit code.
give back  the holder's release. `not-holder` for anyone else, `free` when no live lease is there. With no --holder, a desktop session
        recorded by its `local_` id is the holder too.
lift    the owner's release. It reads only the ref's sha, never the commit message, so a corrupt record can still be lifted.
show    prints the state and the holder.
add_files  a library call, no command: unions `paths` into the `files:` line (one JSON list, each path once, never cut) of a live lease
        that `holder` holds, sets `branch:` and `touched:`, and keeps every other line. For any other session, or a free lease, it writes
        nothing. A retake that makes an act lease standing keeps the three lines.
run     takes the lease with this process's pid, records the `child:` pid, runs CMD, gives back only a record it took itself, and exits with CMD's code (1 when held, even by the same holder).
        CMD starts behind a stand-in, after the record lands, on every platform: `child:` is CMD's pid on POSIX (the stand-in becomes CMD) and CMD's parent's pid on Windows
        (the stand-in runs CMD and exits with its code). A SIGINT or SIGTERM to the run goes to CMD (on Windows as a CTRL_BREAK to its process group). One that lands before
        CMD starts ends the stand-in: the run gives back, exits 128 plus the signal, and says CMD never ran.

Tracking ref: after `take`, `give back` or `lift` of a hat or a step on the remote `origin`, whatever the result and also after an UNKNOWN, the command
(never the library calls, never `show` or `run`) fetches the lease's ref into refs/remotes/origin/lease/<name>, which local readers of a hat or a step read.
A failed fetch, one of an absent ref included, prints one stderr line, keeps the exit code and leaves the tracking ref as it was. A take, give
back or lift made from another clone, machine or cloud session stays unseen until the next fetch.

Holder: --holder, else holder_id() of the caller's environment (`session_X` for the cloud id `cse_X`, else
CLAUDE_CODE_SESSION_ID). A caller with no id cannot take or give back.
Exit codes: 0 done (take: taken or own; give: given or free; lift: lifted or free; show), 1 refused (held, other-topic, not-holder),
2 UNKNOWN (a read or push that failed or was stopped) or a bad argument. A read that fails is UNKNOWN, never free.
Time: a read has no total time. Each of its git calls stops only on a hang, in a hook or outside one: the hook read's silence window
(`_read_git`, decision `hang-stop`). A push keeps PUSH_TIMEOUT_S (30 s) for each of its git calls.
Cost: holds() and read() start git for `ls-remote`, one `fetch` of the ref (once more when that fetch fails) and one `log` on a sha not
seen before in this process; tips() starts the same, one `ls-remote`, one `fetch` and one `log` for all the leases under its prefix together.
records() starts one `ls-remote`, then a `fetch` and a `log` for each name it is given that the remote holds. add_files() is a read and a push,
again when the ref moved, three times at most. A take of a step lease then adds one tips() read over the step leases. A take of a hat lists them in its own `ls-remote`, so it adds only
that read's `fetch` and `log`, and only when there is a step lease.
A sha seen before costs the `ls-remote` alone. A commit never changes, so the sha-to-record cache is safe. The
ref's own sha is never cached. The fetch is a dry run (`--dry-run --porcelain`): it brings the objects and prints the tip it got, and writes no ref,
no remote-tracking ref and no FETCH_HEAD, so two reads never share a ref lock. The `log` reads the records at those shas, so a record
is always the tip the fetch got, never an older sha the `ls-remote` saw. A git without `--porcelain` (older than 2.41) exits 129 on the dry-run fetch, so a clean read starts git 5 times
(`ls-remote`, the dry-run fetch, a plain fetch into refs of the read's own under refs/lease-read/, `for-each-ref` to read them, and one `update-ref --stdin` that deletes them). That
`update-ref` runs under PUSH_TIMEOUT_S. A push (take, give back or lift) starts git six times: `remote get-url`,
`for-each-ref` (before), `mktree`, `commit-tree`, `push` and `for-each-ref` (after), plus one `update-ref -d` per new tracking ref; a take also starts `config` once. The push
goes to the remote's URL, and a second remote of the same URL rides on the push command (`-c`, never written to config). A push by URL writes no
remote-tracking ref. A push by remote name (the fallback, when the push URL cannot be read) makes git write one: the clean-up deletes a new ref
(by its full name and its new value), and a ref that was there before is left as git moved it, to the pushed record. Newer git is reported,
unverified, to pair a bare push URL with the one configured remote of that URL; the second remote makes that pairing not unique. A snapshot that
fails skips the clean-up. The command's take, give back or lift of a hat on origin adds one `fetch`, which stops only on a hang, as a read does, and
writes the hat's tracking ref and its objects. No timer, no process left running, no other file written.
"""
import argparse
import calendar
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from collections import namedtuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import own_session  # noqa: E402  the one home of the local id shape (_LOCAL_ID)
import override  # noqa: E402  the one home of the cloud session id (hooks/override.py, remote_session_id)
import shared_names  # noqa: E402  the one home of a step lease name

PUSH_TIMEOUT_S = 30
REF_PREFIX = "refs/heads/lease/"
STANDING_HATS = ("coordinator", "triage", "consultant")  # the hats whose lease makes a session the standing merge role (ruling own-993-a-standing-leases)
BRAKE_HATS = STANDING_HATS + ("resource-manager",)  # the hats that the load brake lets go on at Full (decision machine-load-brake, Started sessions). A resource-manager lease proves nothing else: no merge role, no roster row
HATS = STANDING_HATS  # the hats that name a session role: a take of one prints that role's text and brief paths
TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "project-ops", "templates")  # the one home of role text and briefs
ROLE_TEXT_FILE = "operating-model.md"
DELEGATE_FIRST = ("Delegate first: send independent reads and checks to agents, and a read-only sweep to Explore. "
                  "Independent calls go in one turn. With ultracode on, reads fan out by Workflow.")


def reads_mail(name):
    """True for a lease whose holder reads the mail sent to its name: a standing hat or a roadmap step (decision session-messages,
    "Mail to a role"). The name shared_names.step_lease_name("*") gives the pattern of every step passes too."""
    prefix = shared_names.step_lease_name("")
    return name in STANDING_HATS or (name.startswith(prefix) and name != prefix)


DELEGATE_HATS = ("coordinator", "triage")  # the hats whose take prints DELEGATE_FIRST
LOCAL_ENV = "CLAUDE_CODE_SESSION_ID"
HOST_ID_ENV = "CLAUDE_CODE_HOST_SESSION_ID"  # the desktop host's name for the session: `local_<uuid>`, the id a send_message takes
READ_REF_PREFIX = "refs/lease-read/"  # the dry-run fetch names a ref it never writes; the old-git fallback writes and deletes one
GIT_USAGE_EXIT = 129  # git exits 129 for an option it does not know
NO_TRACK_REMOTE = "remote.lease-no-track"  # the -c key prefix of the second remote a push carries (see _push_record)
FETCH_TRIES = 2  # a read's fetch and its one retry
HOLDER_MAX = 200
FILE_KEYS = ("files", "branch", "touched")  # the lines add_files writes
GIT_ENV = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}  # a credential prompt would hang until the time runs out
GIT_IDENT = ["-c", "user.name=lease", "-c", "user.email=lease@localhost"]

Record = namedtuple("Record", "sha fields released")
Taken = namedtuple("Taken", "status holder output sha topic", defaults=("", ""))  # status: taken, own, held or other-topic; sha: the record a `taken` pushed; topic: the recorded one, on other-topic
Given = namedtuple("Given", "status output")  # status: given, not-holder or free


class Unknown(Exception):
    """A read or push that failed, ran past its time, or returned what this module cannot read. It refuses; it never reads as free."""


class Refused(Unknown):
    """A push the remote refused with the ref unmoved, or a ref that kept changing under it. The read worked: only the write failed."""


_records = {}  # (repo, sha) -> the record's message: a commit never changes


def ref_of(name):
    return REF_PREFIX + name


def holder_id(env, payload_session_id=None):
    """The caller's holder id: `session_X` for a cloud id `cse_X`, else the local session id, else the hook payload's. None when none is set.
    A cloud value that is set but not of the form cse_X gives no id: it never falls through to the local or payload id."""
    if env.get(override.LANE_ENV):
        return override.session_id_in(env)
    return env.get(LOCAL_ENV) or payload_session_id or None


def host_local_id():
    """The desktop host's id for this session (`local_<uuid>`, the id a send_message takes), or None when the env sets none or sets one of another shape. The one reader of HOST_ID_ENV. It reads os.environ only, so a fuzzed call has no argument to mistype."""
    value = os.environ.get(HOST_ID_ENV, "")
    return value if re.fullmatch(own_session._LOCAL_ID, value) else None


def _read_git(cmd, **kwargs):
    """`cmd` with no time limit, stopped only on a hang: no output and no CPU for the hook read's silence window, so a hung read ends
    before the app cuts the hook (a cut hook lets the call through). With no hang check (no bin/verdict) or no temp file for it (a full
    disk) nothing else would end a hung git, so there the window caps the whole call. The window is read from its row, not through
    git_reads.silence_window: a process under git_reads.reads_bounded would get its stop, which can be as long as the hook cut. A row
    that cannot be read is Unknown, and git does not start."""
    import git_reads  # lazy, as limits: only a lease read needs the window
    import limits
    try:
        window = limits.limit(git_reads.READ_SILENCE_ROW)
    except Exception as err:
        raise Unknown("cannot read the lease read's silence window: %s" % err) from None
    if os.path.isfile(_nowindow.VERDICT_PATH):
        try:
            return _nowindow.run(cmd, hang=window, **kwargs)
        except _nowindow.NoTempFile:  # raised before git starts
            pass
    return _nowindow.run(cmd, timeout=window, **kwargs)


def _git(repo, args, timeout=None, input=None):
    """One git child, through the no-window wrapper. -> (code, stdout, stderr). With `timeout` None, a read, it is `_read_git`'s hang
    stop; else it may run `timeout` seconds. A start that fails or a stop is Unknown."""
    kwargs = dict(cwd=repo, input=input, capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, **GIT_ENV))
    try:
        done = _read_git(["git", *args], **kwargs) if timeout is None else _nowindow.run(["git", *args], timeout=timeout, **kwargs)
    except subprocess.TimeoutExpired as err:  # _nowindow.ChildHung is one: its own text says it hung
        why = str(err) if isinstance(err, _nowindow.ChildHung) else "ran past %.0fs" % err.timeout
        raise Unknown("git %s: %s" % (args[0], why)) from None
    except OSError as err:
        raise Unknown("git did not start: %s" % err) from None
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def _tip(repo, remote, name, also=None):
    """The ref's sha on the remote, or '' when the ref is absent. A failed read is Unknown. With `also`, (a name prefix, a dict), the
    same `ls-remote` lists the leases under the prefix into the dict, {name: sha}."""
    ref = ref_of(name)
    code, out, err = _git(repo, ["ls-remote", remote, ref] + ([REF_PREFIX + also[0] + "*"] if also else []))
    if code:
        raise Unknown("cannot read %s on %s: %s" % (ref, remote, err or out))
    tip = ""
    for line in out.splitlines():
        sha, _, found = line.partition("\t")
        if found == ref:  # ls-remote matches a pattern by its tail: only this exact ref counts
            tip = sha
        elif also and found.startswith(REF_PREFIX + also[0]):
            also[1][found[len(REF_PREFIX):]] = sha
    return tip


def _parse(sha, message):
    fields = {}
    for line in message.splitlines()[1:]:
        m = re.fullmatch(r"([a-z]+): (.*)", line)
        if m:
            fields.setdefault(m.group(1), m.group(2))
    return Record(sha, fields, fields.get("expires") == "0")


def _fetched_tips(repo, remote, pattern):
    """-> {lease name: (sha, message)} of the lease refs `pattern` names (one lease name, or a name prefix and `*`), as one fetch got them, with
    their commits' objects in the repo. Writes no ref: a dry-run fetch prints the tips it got, so two reads in one clone share no ref lock, and
    the message is None. An old git with no --porcelain fetches into refs of this read's own, reads the messages there, then deletes those refs."""
    ref = ref_of(pattern)
    head, star, _ = pattern.partition("*")
    token = "%d.%s" % (os.getpid(), os.urandom(4).hex())
    own = READ_REF_PREFIX + (token + "/*" if star else "%s.%s" % (pattern, token))
    start = own.rstrip("*")
    for _ in range(FETCH_TRIES):  # one lost race must not read as Unknown: fetch once more
        code, out, err = _git(repo, ["fetch", "--dry-run", "--porcelain", "--no-write-fetch-head", "--refmap=", remote,
                                     "+%s:%s" % (ref, own)])
        if code == GIT_USAGE_EXIT:
            break
        if not code:
            rows = [parts for parts in (line.split() for line in out.splitlines()) if len(parts) == 4 and parts[3].startswith(start)]
            return {head + parts[3][len(start):]: (parts[2], None) for parts in rows}
    else:
        raise Unknown("cannot fetch %s from %s: %s" % (ref, remote, err or out))
    for _ in range(FETCH_TRIES):  # git older than 2.41: no --porcelain
        code, out, err = _git(repo, ["fetch", "-q", "--no-write-fetch-head", "--refmap=", remote, "+%s:%s" % (ref, own)])
        if not code:
            break
    else:
        raise Unknown("cannot fetch %s from %s: %s" % (ref, remote, err or out))
    found, made = {}, []
    try:
        code, out, err = _git(repo, ["for-each-ref", "--format=%(refname)%00%(objectname)%00%(contents)%00", start.rstrip("/")])
        if code:
            raise Unknown("cannot read the fetched lease %s: %s" % (ref, err or out))
        parts = out.split("\0")
        for at in range(0, len(parts) - 2, 3):
            local, sha, message = parts[at].strip(), parts[at + 1], parts[at + 2]
            made.append(local)
            found[head + local[len(start):]] = (sha, message)
    finally:
        if made or not star:
            try:
                _git(repo, ["update-ref", "--stdin"], PUSH_TIMEOUT_S, input="".join("delete %s\n" % local for local in made or [own]))
            except Unknown:
                pass  # a leftover read ref is harmless; the read's own result stands
    return found


def _records_at(repo, remote, pattern, seen):
    """-> {name: (sha, message)} of the records of the leases in `seen`, {name: the sha the ls-remote saw}, all named by `pattern`. A ref
    that moved since reads as the sha the fetch got. A sha new to this process costs one fetch of `pattern` and one log, however many leases
    `seen` holds. Cached by (repo, sha): a commit never changes."""
    top = os.path.realpath(repo)
    if all((top, sha) in _records for sha in seen.values()):
        return {name: (sha, _records[top, sha]) for name, sha in seen.items()}
    fetched = _fetched_tips(repo, remote, pattern)
    missing = [name for name in seen if name not in fetched]
    if missing:  # listed, then not fetched: never read as free
        raise Unknown("cannot read the tip of %s that the fetch from %s got" % (ref_of(missing[0]), remote))
    for name in seen:
        sha, message = fetched[name]
        if message is not None:
            _records[top, sha] = message.rstrip()
    unread = [fetched[name][0] for name in seen if (top, fetched[name][0]) not in _records]
    if unread:  # the shas go in on stdin, so the command line does not grow with the leases
        code, out, err = _git(repo, ["log", "--no-walk=unsorted", "-z", "--format=%H%n%B", "--stdin"], input="\n".join(unread))
        if code:
            raise Unknown("cannot read the fetched lease %s: %s" % (ref_of(pattern), err or out))
        for entry in out.split("\0"):
            sha, _, message = entry.partition("\n")
            if sha:
                _records[top, sha] = message.rstrip()
    return {name: (fetched[name][0], _records[top, fetched[name][0]]) for name in seen}


def read(repo, remote, name, also=None):
    """The lease's Record(sha, fields, released), or None when the ref is absent. Raises Unknown when the read fails or hangs."""
    sha = _tip(repo, remote, name, also)
    if not sha:
        return None
    return record_of(repo, remote, name, sha)


def listed(repo, remote, prefix):
    """{lease name: sha} of every lease ref whose name starts with `prefix`, the released and the dead ones too, from one `ls-remote`. It
    reads no record. Raises Unknown when the read fails."""
    code, out, err = _git(repo, ["ls-remote", remote, REF_PREFIX + prefix + "*"])
    if code:
        raise Unknown("cannot list %s on %s: %s" % (REF_PREFIX + prefix + "*", remote, err or out))
    found = {}
    for line in out.splitlines():
        sha, _, ref = line.partition("\t")
        if ref.startswith(REF_PREFIX + prefix):
            found[ref[len(REF_PREFIX):]] = sha
    return found


def tips(repo, remote, prefix, seen=None):
    """{lease name: Record} of the live leases whose name starts with `prefix` (see `live`). Cost: one `ls-remote`, and when any record is new
    to this process one `fetch` and one `log` for all of them. Raises Unknown when the read fails, or when a lease under the
    prefix is an act's on another host, which cannot be told free."""
    seen = listed(repo, remote, prefix) if seen is None else seen  # `seen`: a listing another read's ls-remote made
    found = _records_at(repo, remote, prefix + "*", seen)
    records = {name: _parse(*got) for name, got in found.items()}
    return {name: record for name, record in records.items() if live(record, name)}


def records(repo, remote, names):
    """{lease name: Record} of those of `names` whose ref the remote holds, released ones too. It judges no record and fetches no other
    lease. Cost: one `ls-remote`, then record_of for each of those names. Raises Unknown when a read fails; the first ends the group."""
    seen = listed(repo, remote, "")
    return {name: record_of(repo, remote, name, seen[name]) for name in names if name in seen}


def record_of(repo, remote, name, sha):
    """The Record of lease NAME for a sha that `listed` gave: the same fetch and cache as `read`, with no second `ls-remote`."""
    return _parse(*_records_at(repo, remote, name, {name: sha})[name])


def _pid_alive(pid):
    """False only when no process on this host has this pid. A pid that cannot be told reads alive: the safe side. Not a line over
    _nowindow.pid_running: an act lease has no expiry, and here a Windows open error other than access denied reads dead, so no such
    error holds a lease until a lift. pid_running answers it as unknown, the same as a failed exit read, which reads alive here."""
    if os.name == "nt":  # os.kill(pid, 0) is CTRL_C_EVENT there
        try:
            import ctypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return ctypes.get_last_error() == 5  # access denied: it exists
            code = ctypes.c_ulong()
            ok = kernel.GetExitCodeProcess(handle, ctypes.byref(code))
            kernel.CloseHandle(handle)
            return not ok or code.value == 259  # STILL_ACTIVE
        except Exception:
            return True
    try:
        # system-home: an act lease has no expiry, so this read takes an unknown answer as alive, and its Windows half reads an odd open error as dead
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (OSError, OverflowError, ValueError):
        return True
    return True


def live(record, name="?"):
    """True when the record is a lease that still holds. A released record does not. An act's record names its run's `pid:`, the command's
    `child:` once the run has started it, and `host:`: it holds while either pid lives on this host, so a killed run whose command lives still
    holds. A record whose pids are all dead reads free. A pid on another host cannot be read from here, so it raises Unknown (never free). A
    record with no `pid:` and no `child:` line is a standing lease: it holds until given back or lifted. A pid with no `host:` line reads as
    this host's."""
    if record.released:
        return False
    pids = [record.fields[key] for key in ("pid", "child") if key in record.fields]
    if not pids:
        return True
    host = record.fields.get("host")
    if host is not None and host != _host():
        raise Unknown("lease %s is held by an act on host %s (pid %s); its pid cannot be read from here" % (name, host, pids[0]))
    return any(not pid.isdigit() or _pid_alive(int(pid)) for pid in pids)


def _host():
    return _line(socket.gethostname())


def holds(repo, remote, name, holder):
    """True only when the lease is live and its holder line is `holder`. Raises Unknown on a failed read."""
    record = read(repo, remote, name)
    return bool(holder) and record is not None and live(record, name) and record.fields.get("holder") == holder


def _line(text):
    """One capped line: untrusted text cannot add a `holder:` or `expires:` line. It ends in no space, so a last line reads back as written."""
    return " ".join(str(text).split())[:HOLDER_MAX].rstrip()


def _push_record(repo, remote, name, expected, message):
    """Make a record commit with `message` and push it, naming `expected` as the sha the ref must still hold (empty: the ref must be absent).
    -> (code, push output, sha of the record commit). The output of the push is kept for the caller."""
    ref = ref_of(name)
    deadline = time.monotonic() + PUSH_TIMEOUT_S
    code, url, _ = _git(repo, ["remote", "get-url", "--push", remote], PUSH_TIMEOUT_S)
    target = url if code == 0 and url else remote
    # Newer git is reported, unverified, to pair a bare push URL with the one configured remote of that URL and update its tracking ref. A second
    # remote of the same URL, on this command's -c only, makes that pairing not unique; older git never pairs a URL, so it is inert there. The
    # target is the URL, or the caller's own string when it is no remote name (`--remote <url>`, or a get-url that failed): the same second remote.
    shadow = ["-c", "%s.url=%s" % (NO_TRACK_REMOTE, target)]
    before = _tracking_refs(repo, name)
    code, tree, err = _git(repo, ["mktree"], PUSH_TIMEOUT_S, input="")
    if code:
        raise Unknown("cannot make the lease tree: " + err)
    # The message goes in on stdin: a long `files:` line could pass Windows' argument limit.
    code, sha, err = _git(repo, [*GIT_IDENT, "commit-tree", tree, "-F", "-"], deadline - time.monotonic(), input=message + "\n")
    if code:
        raise Unknown("cannot make the lease commit: " + err)
    code, out, err = _git(repo, [*shadow, "push", "-q", "--force-with-lease=%s:%s" % (ref, expected), target, "%s:%s" % (sha, ref)],
                          deadline - time.monotonic())
    _drop_new_tracking_refs(repo, name, before)
    return code, (out + "\n" + err).strip(), sha


def _tracking_refs(repo, name):
    """{full ref name: sha} of every remote-tracking ref for the lease branch in `repo`, or None when the read failed (a failed read skips the clean-up)."""
    try:
        code, out, _ = _git(repo, ["for-each-ref", "--format=%(refname) %(objectname)", "refs/remotes/*/lease/" + name], PUSH_TIMEOUT_S)
    except Unknown:
        return None
    if code:
        return None
    found = {}
    for line in out.splitlines():
        ref, _, sha = line.partition(" ")
        if ref.startswith("refs/remotes/") and ref.endswith("/lease/" + name):
            found[ref] = sha
    return found


def _drop_new_tracking_refs(repo, name, before):
    """The backstop: delete each remote-tracking ref for the lease that the push wrote and `before` (the snapshot taken ahead of it) did not hold.
    A ref that was there before is left alone. Each delete names the ref in full and the sha it now holds, so nothing else can go. Never raises: the push's result stands."""
    if before is None:
        return
    after = _tracking_refs(repo, name)
    for ref, sha in (after or {}).items():
        if ref not in before:
            try:
                _git(repo, ["update-ref", "-d", ref, sha], PUSH_TIMEOUT_S)
            except Unknown:
                pass


def _released_message(name, how):
    return "lease %s\nexpires: 0\nreleased: %s\nby: %s" % (name, int(time.time()), how)


def _without_credential(url):
    """The URL without the user and password in front of its host: a lease record is shared, so it never carries a credential."""
    return re.sub(r"^([A-Za-z][A-Za-z0-9+.-]*://)[^/]*@", r"\1", url)


def _taken_message(repo, remote, name, holder, roster, pid=None, child=None, topic=None):
    code, url, _ = _git(repo, ["config", "--get", "remote.%s.url" % remote], PUSH_TIMEOUT_S)
    lines = ["lease " + name, "holder: " + _line(holder), "repo: " + _line(_without_credential(url if code == 0 and url else remote)),
             "taken: " + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())]
    if roster:
        lines.append("roster: " + _line(roster))
    if topic:
        lines.append("topic: " + _line(topic))
    host_id = host_local_id()
    own = (holder_id(os.environ), os.environ.get(LOCAL_ENV), host_id and host_id.removeprefix("local_"))
    # The holder line stays the bare uuid; this line is the id a send names. A take in another session's name gets none,
    # or the caller would still match the lease it handed over.
    if host_id and holder.removeprefix("local_") in own:
        lines.append("local: " + host_id)
    if pid is not None:  # an act's lease: it ends with the process that named it
        lines += ["pid: %d" % pid, "host: " + _host()]
        if child is not None:  # the command the run started: it keeps the lease when the run is killed
            lines.append("child: %d" % child)
    return "\n".join(lines)


def _lane_branch(branch):
    """True for `lane/<...>`, the one kind of branch a `by: code` record names."""
    return bool(branch) and branch.startswith(shared_names.lane_head_refs("")[1])


def take(repo, remote, name, holder, roster=None, pid=None, topic=None, by_code=None, also=None):
    """Take the lease. -> Taken(status, holder, output, sha, topic): `taken`, `own` (the holder took it before; nothing pushed), `held` (another holder's live lease)
    or `other-topic` (the holder's own live lease records a topic other than `topic`; nothing pushed, and `topic` in the result is the recorded one).
    `topic` is what the holder holds the lease for, one line capped like the roster. A take with none, or onto a record with none, never reads `other-topic`.
    `pid` makes it an act's lease: the record names the pid and this host, and it reads free once that pid is dead (see `live`). With no pid it never expires:
    a plain take by the holder of a live act lease replaces that record with a standing one, so the lease outlives its act.
    `by_code` is the lane branch of a take that the edit record makes itself (decision lease, "Code takes a step lease"), "" for none:
    the record gets `by: code`, and the branch when it is a `lane/` one, and it never takes over a live lease. A plain take with no `by_code` clears that mark from
    the holder's own lease (`own`, one push), and replaces another holder's lease that carries it.
    `also` is `_tip`'s: the take's own read lists other leases too.
    The push names the sha it read, so of two takes at once one loses and reads held. Raises Unknown."""
    if not holder:
        raise Unknown("no holder id: the caller has no session id")
    topic = _line(topic) if topic else ""
    for _ in range(3):
        record = read(repo, remote, name, also)
        by_hand = by_code is None and pid is None   # a take that the session or its lane typed
        replaces = by_hand and record is not None and record.fields.get("by") == "code" and record.fields.get("holder") != holder
        if record is not None and live(record, name) and not replaces:
            who = record.fields.get("holder", "unknown")
            held_for = record.fields.get("topic", "")
            if who == holder and topic and held_for and topic != held_for:
                return Taken("other-topic", who, "", topic=held_for)
            makes_standing = who == holder and pid is None and ("pid" in record.fields or "child" in record.fields)
            if who == holder and by_hand and record.fields.get("by") == "code":
                if _rewrite(repo, remote, name, holder, lambda fields: _with_topic(
                        {key: value for key, value in fields.items() if key != "by"}, topic)):
                    return Taken("own", who, "")
                continue
            if not makes_standing:
                return Taken("own" if who == holder else "held", who, "")
        kept = topic  # the holder's act lease made standing keeps its recorded topic
        if not kept and record is not None and live(record, name) and not replaces:
            kept = record.fields.get("topic", "")
        message = _taken_message(repo, remote, name, holder, roster, pid, topic=kept)
        if by_code is not None:
            message = "\n".join([message, "by: code"] + (["branch: " + _line(by_code)] if _lane_branch(by_code) else []))
        if record is not None and live(record, name) and not replaces:  # the act lease made standing keeps what add_files wrote
            message = "\n".join([message] + ["%s: %s" % (key, record.fields[key]) for key in FILE_KEYS if key in record.fields])
        code, out, sent = _push_record(repo, remote, name, record.sha if record else "", message)
        if not code:
            return Taken("taken", holder, out, sent)
        now = read(repo, remote, name)  # a moved ref is another take; an unmoved ref is a push the remote refused
        if (now.sha if now else "") == (record.sha if record else ""):
            raise Unknown("the remote refused the push that takes lease %s: %s" % (name, out))
    raise Unknown("lease %s kept changing while it was taken" % name)


def put(repo, remote, name, expected, message):
    """Push `message` as the record of lease NAME when the ref still holds `expected` (the sha a read saw; '' for an absent ref): one
    force-with-lease push, as `take` makes it, for a caller that builds its own record. -> the sha of the record that landed (a push
    whose reply was lost counts), or None when the ref moved first, so another writer won. Raises Refused when the push failed with the
    ref unmoved, and Unknown when the read that tells the two apart fails."""
    code, out, sent = _push_record(repo, remote, name, expected, message)
    if not code:
        return sent
    now = read(repo, remote, name)
    if now is not None and now.sha == sent:
        return sent
    if (now.sha if now else "") != expected:
        return None
    raise Refused("the remote refused the push that writes lease %s: %s" % (name, out))


def _rewrite(repo, remote, name, holder, change):
    """Write `change(fields)` as the record of lease NAME, when it is live and `holder` holds it. A change that alters nothing pushes
    nothing. -> True when the record stands, False when the caller does not hold the lease (nothing is written). A ref that moved is read
    and changed again, three tries at most. Raises as `put` does."""
    for _ in range(3):
        record = read(repo, remote, name)
        if not holder or record is None or not live(record, name) or record.fields.get("holder") != holder:
            return False
        fields = change(dict(record.fields))
        if fields == record.fields:
            return True
        message = "\n".join(["lease " + name] + ["%s: %s" % item for item in fields.items()])
        if put(repo, remote, name, record.sha, message) is not None:
            return True
    raise Unknown("lease %s kept changing while it was written" % name)


def _with_topic(fields, topic):
    """`fields`, with the topic `topic` when they record none."""
    if topic and not fields.get("topic"):
        fields["topic"] = _line(topic)
    return fields


def set_topic(repo, remote, name, holder, topic):
    """Give the holder's lease the topic `topic` when it records none, as _rewrite does."""
    return _rewrite(repo, remote, name, holder, lambda fields: _with_topic(fields, topic))


def _rewrite_files(repo, remote, name, holder, change, branch=None):
    """Set the `files:` line of lease NAME to `change(its list)`, and `branch:` and `touched:` when `branch` is given. A `by: code`
    record takes a `lane/` branch only. Every other line stays. -> as _rewrite does."""
    def files(fields):
        try:
            held = json.loads(fields.get("files", "[]"))
        except ValueError:
            held = None
        if not isinstance(held, list):  # never overwrite a line that cannot be read
            raise Unknown("the files: line of lease %s is not a JSON list" % name)
        changed = change(held)
        if branch is None and changed == held:
            return fields
        fields["files"] = json.dumps(changed)  # one line, and not through _line: never cut
        if branch is not None:
            if branch and (fields.get("by") != "code" or _lane_branch(branch)):
                fields["branch"] = _line(branch)
            fields["touched"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return fields
    return _rewrite(repo, remote, name, holder, files)


def add_files(repo, remote, name, holder, paths, branch=None):
    """Union `paths` into the holder's `files:` line and set `branch:` and `touched:`, as _rewrite_files does."""
    return _rewrite_files(repo, remote, name, holder, lambda held: list(dict.fromkeys(held + list(paths))), branch or "")


def drop_files(repo, remote, name, holder, paths):
    """Take `paths` out of the holder's `files:` line, as _rewrite_files does: the lease stays, even with no file left."""
    gone = set(paths)
    return _rewrite_files(repo, remote, name, holder, lambda held: [path for path in held if path not in gone])


def drop_mark_path(repo):
    """The file in the clone's common git folder that changes when after_merge drops files or gives a lease back, so the edit
    record (hooks/guard_edit_lease.py) lists a file anew. None when the folder cannot be found. No process."""
    import guard_inject  # lazy: its no-process readers of a checkout
    claims = guard_inject._search_claims()
    git = claims._git_dir(claims._repo_of(repo))
    return os.path.join(git, "lease-files-dropped") if git else None


def _mark_dropped(repo):
    try:
        with open(drop_mark_path(repo), "w", encoding="utf-8") as handle:
            handle.write(str(time.time_ns()))
    except (OSError, TypeError):
        pass  # only the edit record's cache goes stale


def after_merge(repo, remote, holder, branch, merged):
    """`holder`'s step leases once a pull request of `branch` merged; `merged()` gives the paths it brought (decision lease, "A merge
    updates the step lease"). The paths leave each `files:` line. A lease that code took (`by: code`) for `branch` is given back; one
    with no `branch:` line counts as taken for `lane/<step>`. No
    other holder's lease is written. -> [(name, why)] of each lease not updated. Raises Unknown when the step leases cannot be read."""
    if not holder:
        return []
    mine = [(name, record) for name, record in sorted(tips(repo, remote, shared_names.step_lease_name("")).items())
            if record.fields.get("holder") == holder]
    paths, failed = None, []  # `merged` is read once, and only when a lease needs it
    for name, record in mine:
        try:
            lane = record.fields.get("branch") or shared_names.lane_head_refs("")[1] + name[len(shared_names.step_lease_name("")):]
            if record.fields.get("by") == "code" and lane == branch:
                if release(repo, remote, name, record.sha):
                    _mark_dropped(repo)
                else:
                    failed.append((name, "it changed during this run"))
            elif "files" in record.fields:
                paths = merged() if paths is None else paths
                drop_files(repo, remote, name, holder, paths)
                _mark_dropped(repo)
        except Exception as err:
            failed.append((name, " ".join(str(err).split())))
    return failed


def branch_line(repo, remote, name):
    """The one line a take of the step lease `name` prints when the checkout is on no lane branch, else None. A lane branch
    is `lane/<x>`, the slug of this step, or the slug of another live step lease, since one lane may take several. Never
    raises: the line only tells."""
    slug = name[len(shared_names.step_lease_name("")):]
    try:
        _, branch, _ = _git(repo, ["symbolic-ref", "--short", "-q", "HEAD"])
        if branch.startswith("lane/") or branch in shared_names.lane_head_refs(slug):
            return None
        if branch and "/" not in branch:
            other = shared_names.step_lease_name(branch)
            if other in tips(repo, remote, other):
                return None
    except Exception:
        return None
    return "this checkout is on no lane branch: run `git switch -c lane/%s` (`git switch lane/%s` when it exists)" % (slug, slug)


def step_list(repo, remote, own=None, taker=None, listing=True, seen=None):
    """One line per live step lease other than `own`: slug, topic, holder, age. [] when there is none. With `taker`, the holder that has
    just taken `own`, each of its other leases that code took (`by: code`) is given back from the same read, and its line says so: a
    session that takes a step or a role hat by hand works on that one. With no `listing`, only the give back lines. A read or give back that fails gives one `unknown` line and never raises: the
    list only tells, so it must not change the caller's result. `seen` is a listing of the step leases already made."""
    prefix = shared_names.step_lease_name("")
    try:
        import mail  # lazy: only a listing needs the one home of an age's text
        now, lines = time.time(), []
        for name, record in sorted(tips(repo, remote, prefix, seen).items()):
            if name == own:
                continue
            if taker and record.fields.get("holder") == taker and record.fields.get("by") == "code":
                try:
                    if release(repo, remote, name, record.sha):
                        _mark_dropped(repo)
                        lines.append("lease %s: given back (code took it; you now hold %s)" % (name, own))
                        continue
                except Unknown as err:
                    lines.append("lease %s: unknown, the give back failed (%s)" % (name, _line(err)))
                    continue
            if not listing:
                continue
            try:
                sent = calendar.timegm(time.strptime(record.fields.get("taken", ""), "%Y-%m-%dT%H:%M:%SZ"))
            except ValueError:
                sent = None
            lines.append("live step lease: %s, topic %s, held by %s, %s%s" % (
                name[len(prefix):], _line(record.fields.get("topic", "none")), _line(record.fields.get("holder", "unknown")),
                mail.age(sent, now), "" if sent is None else " old"))
        return lines
    except Exception as err:
        return ["live step leases: unknown (%s)" % _line(err)]


def release(repo, remote, name, expected, how="give"):
    """Release lease NAME with the released record, when the ref still holds `expected` (the sha `put` returned): the give back of a
    caller that knows its own record and so needs no read first. -> True when it landed, False when the ref had moved. Raises as `put` does."""
    return put(repo, remote, name, expected, _released_message(name, how)) is not None


def give_result(repo, remote, name, holder, also=None):
    """The holder gives the lease back; `also` is a second id the caller's own session is recorded by. -> Given(status, output): `given`, `not-holder` or `free` (no live lease); the output is the push's.
    A push that reports failure after its release landed still reads `given`. A released or dead act lease reads `free`. Raises Unknown."""
    record = read(repo, remote, name)
    if record is None or not live(record, name):  # a dead act lease reads free, as `take` reads it: nothing to give back
        return Given("free", "")
    if record.fields.get("holder") not in {holder, also} - {None, ""}:
        return Given("not-holder", "")
    code, out, sent = _push_record(repo, remote, name, record.sha, _released_message(name, "give"))
    if not code:
        return Given("given", out)
    now = read(repo, remote, name)
    if now is not None and now.sha == sent:
        return Given("given", out)  # the release landed and only its reply was lost
    if now is None or now.sha != record.sha:
        return Given("not-holder", out)  # the lease changed under this give back: it is no longer this holder's to give
    raise Unknown("the remote refused the push that gives back lease %s: %s" % (name, out))


def give(repo, remote, name, holder):
    """give_result's status alone: `given`, `not-holder` or `free`. Raises Unknown."""
    return give_result(repo, remote, name, holder).status


def lift(repo, remote, name):
    """The owner lifts the lease whoever holds it, even a record whose message is junk. -> `lifted` or `free` (no ref). Raises Unknown.
    It reads only the ref's sha."""
    for _ in range(3):
        sha = _tip(repo, remote, name)
        if not sha:
            return "free"
        code, out, _ = _push_record(repo, remote, name, sha, _released_message(name, "lift"))
        if not code:
            return "lifted"
        if _tip(repo, remote, name) == sha:
            raise Unknown("the remote refused the push that lifts lease %s: %s" % (name, out))
    raise Unknown("lease %s kept changing while it was lifted" % name)


# The held-back start: this Python waits for the byte on its wait pipe, then runs CMD. A wait that ends with no byte (the run died or stopped it)
# exits 1 and CMD never runs. POSIX: it becomes CMD with the same pid (os.execvp keeps it), so its pid is CMD's. Windows has no same-pid exec: it
# starts CMD as its child, waits, and exits with CMD's code, so its pid is CMD's parent's. It ignores the CTRL_BREAK that the run forwards, because
# CMD, in the same process group, gets that event itself.
STAND_IN_CODE = (
    "import os, sys\n"
    "wait_fd = int(sys.argv[1])\n"
    "if os.name == 'nt':\n"
    "    import msvcrt\n"
    "    wait_fd = msvcrt.open_osfhandle(wait_fd, os.O_RDONLY)\n"
    "if os.read(wait_fd, 1) != b'g':\n"
    "    os._exit(1)\n"
    "os.close(wait_fd)\n"
    "try:\n"
    "    if os.name == 'nt':\n"
    "        import signal, subprocess\n"
    "        signal.signal(signal.SIGBREAK, lambda *_: None)\n"
    "        os._exit(subprocess.Popen(sys.argv[2:]).wait())\n"
    "    os.execvp(sys.argv[2], sys.argv[2:])\n"
    "except OSError as err:\n"
    "    sys.stderr.write('lease: cannot run %s: %s\\n' % (sys.argv[2], err))\n"
    "    os._exit(127)\n"
)


def _start_act(cmd):
    """Start `cmd` held back behind a stand-in. -> (child, go, stop, forward). `child` is the stand-in: its pid is `cmd`'s pid on POSIX (the stand-in
    becomes `cmd`) and `cmd`'s parent's pid on Windows (the stand-in runs `cmd` and exits with its code). The run writes that pid into the lease
    record, then `go()` lets `cmd` start. `go()` raises OSError when the stand-in is already gone. `stop()` (or this process dying) ends the
    stand-in without running `cmd`. `forward(number)` passes a SIGINT or SIGTERM on: a signal on POSIX; on Windows, where `send_signal` takes no
    SIGINT, a CTRL_BREAK to the stand-in's own process group, which `cmd` is in."""
    wait_read, wait_write = os.pipe()
    argv = [sys.executable, "-I", "-S", "-c", STAND_IN_CODE]
    try:
        if os.name == "nt":
            import msvcrt
            handle = msvcrt.get_osfhandle(wait_read)  # a C fd does not cross a Windows start: the OS handle does, when the start names it
            os.set_handle_inheritable(handle, True)
            child = _nowindow.Popen([*argv, str(handle), *cmd], creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, share_console=True,
                                    startupinfo=subprocess.STARTUPINFO(lpAttributeList={"handle_list": [handle]}))
        else:
            child = _nowindow.Popen([*argv, str(wait_read), *cmd], pass_fds=(wait_read,))
    except BaseException:
        os.close(wait_write)
        raise
    finally:
        os.close(wait_read)

    def go():
        try:
            os.write(wait_write, b"g")
        finally:
            os.close(wait_write)

    def forward(number):
        try:
            child.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else number)
        except OSError:
            pass  # the stand-in ended in between: nothing is left to signal

    return child, go, lambda: os.close(wait_write), forward


def _refresh_hat_ref(repo, remote, name):
    """Fetch a hat's or a step's lease ref from origin into its tracking ref, which local readers read (own_session.LEASE_TRACKING).
    No other name and no other remote writes one. It starts no auto maintenance, which would outlive the command. It never raises: a
    failure is one stderr line."""
    if not (name in BRAKE_HATS or reads_mail(name)) or remote != "origin":
        return
    try:
        code, out, err = _git(repo, ["fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance", "--refmap=", remote,
                                     "+%s:%s%s" % (ref_of(name), own_session.LEASE_TRACKING, name)])
        why = (err or out or "git exited %d" % code) if code else ""
    except Unknown as unknown:
        why = str(unknown)
    if why:
        print("lease: the tracking ref of %s was not refreshed: %s" % (name, _line(why)), file=sys.stderr)


def _then_refresh(act, repo, remote, name, *args, **kwargs):
    """act(repo, remote, name, ...), then the lease's tracking ref is refreshed, also when `act` raised: its push may have landed."""
    try:
        return act(repo, remote, name, *args, **kwargs)
    finally:
        _refresh_hat_ref(repo, remote, name)


def run_act(repo, remote, name, holder, cmd, roster=None):
    """Hold lease NAME for the length of one act. Take it with this process's pid, run `cmd`, and give it back when `cmd` ends, whatever its code.
    -> (exit code, message for stderr). A lease that is held refuses with 1 and never runs `cmd`, whoever holds it: a second run under the holder of a
    live act or of a standing take refuses too. Before `cmd` execs, the record also names `cmd`'s pid (`child:`), so the lease stays held while `cmd`
    lives even if this run is killed, and reads free once both are dead (see `live`). A record that cannot be updated stops `cmd` and exits 2.
    The same on every platform: `cmd` is held back behind a stand-in, whose pid is the `child:` line, and `cmd` starts only after that record lands.
    On POSIX the stand-in becomes `cmd` (same pid); on Windows it runs `cmd` as its child and exits with its code.
    A SIGINT or SIGTERM to this run goes to the act (on Windows as a CTRL_BREAK to the stand-in's process group), so the run still gives back
    and exits with the act's code. A signal that lands between the handler's install and `go()` ends the stand-in before `cmd` starts: the run
    gives the lease back, exits 128 plus the signal, and says on stderr that the command never ran. Gives back only the record it wrote itself.
    Raises Unknown."""
    got = take(repo, remote, name, holder, roster, os.getpid())
    if got.status != "taken":
        return 1, "lease %s is held by %s; ask the owner to lift it (lease lift %s)" % (name, got.holder, name)
    sha = got.sha
    try:
        child, go, stop, forward = _start_act(cmd)
    except OSError as err:
        code, note = 127, "lease: cannot run %s: %s" % (cmd[0], err)
    else:
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda number, _frame: forward(number))
        try:
            sha = put(repo, remote, name, sha, _taken_message(repo, remote, name, holder, roster, os.getpid(), child.pid))
            if sha is None:
                raise Unknown("lease %s moved before the act started" % name)
        except Unknown as err:
            stop()
            child.wait()
            code, note = 2, "lease: UNKNOWN: the act's pid was not recorded, so its command was stopped: %s" % err
            sha = got.sha
        else:
            try:
                go()
            except OSError:  # a signal ended the stand-in between the handler's install and `go`: the command never started
                code, note = child.wait(), "lease: a signal stopped the run before its command started; the command never ran"
            else:
                code, note = child.wait(), ""
            if code < 0:
                code = 128 - code  # killed by a signal: the shell's reading of it
    try:
        if not release(repo, remote, name, sha, "run"):
            note = (note + "\n" if note else "") + "lease %s moved while the act ran; not given back" % name
    except Unknown as err:
        note = (note + "\n" if note else "") + "lease: UNKNOWN: the lease %s was not given back: %s" % (name, err)
    return code, note


def role_paths(hat):
    """-> (role text file, role text label, brief file) for a hat that names a session role, else None. The role text is the
    `- **<Role>.**` bullet of the operating model; the brief is templates/brief-<hat>.md (hat names are the brief names)."""
    if hat not in HATS:
        return None
    label = "- **%s.**" % hat.replace("-", " ").capitalize()
    return (os.path.join(TEMPLATES, ROLE_TEXT_FILE), label, os.path.join(TEMPLATES, "brief-%s.md" % hat))


def _bullet(path, label):
    """The lines of the bullet that starts `label` in the file `path`: that line and each indented line after it. [] when the file cannot be
    read, is not UTF-8 or holds no such bullet: a take never fails over its role text."""
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except (OSError, UnicodeError):
        return []
    for at, line in enumerate(lines):
        if line.startswith(label):
            end = at + 1
            while end < len(lines) and lines[end].startswith("  "):
                end += 1
            return lines[at:end]
    return []


def _role_lines(hat):
    """The two lines a take of `hat` prints after its result: where the role text and the brief are. [] for a name that is no hat."""
    paths = role_paths(hat)
    if paths is None:
        return []
    text, label, brief = paths
    return ["role text: %s (the bullet that starts \"%s\")" % (text, label), "brief: %s" % brief]


def _show(record, name):
    if record is None:
        return "lease %s is free" % name
    if record.released:
        return "lease %s is free (given back or lifted)" % name
    if not live(record, name):
        return "lease %s is free (its act ended)" % name
    f = record.fields
    extra = "".join(", %s %s" % (key, f[key]) for key in ("local", "roster", "topic") if key in f)
    return "lease %s is held by %s (taken %s, repo %s%s)" % (name, f.get("holder", "unknown"), f.get("taken", "?"), f.get("repo", "?"), extra)


class OneLineParser(argparse.ArgumentParser):
    """A bad argument prints one usage line on stderr and exits 2."""

    def error(self, message):
        print("usage: lease take NAME [--holder ID] [--roster TEXT] [--topic TEXT] | give back NAME [--holder ID] | lift NAME | show NAME | run NAME [--holder ID] [--roster TEXT] [--repo-dir D] [--remote R] -- CMD; "
              + message.replace("\n", " "), file=sys.stderr)
        sys.exit(2)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:  # the act's command is everything after the first `--`: argparse never sees it
        at = argv.index("--")
        argv, cmd = argv[:at], argv[at + 1:]
    p = OneLineParser(prog="lease", description="The one lease: take, give back or lift a named lease held in git.")
    p.add_argument("words", nargs="+", metavar="VERB [back] NAME")
    p.add_argument("--holder")
    p.add_argument("--roster")
    p.add_argument("--topic")
    p.add_argument("--repo-dir", default=os.getcwd())
    p.add_argument("--remote", default="origin")
    args = p.parse_args(argv)
    words = args.words
    if words[:2] == ["give", "back"]:
        words = ["give", *words[2:]]  # `give back NAME` is `give NAME`; `give back` alone has no NAME
    if len(words) != 2 or words[0] not in ("take", "give", "lift", "show", "run"):
        p.error("say take NAME, give back NAME, lift NAME, show NAME or run NAME -- CMD")
    args.verb, args.name = words
    if (args.verb == "run") != bool(cmd):
        p.error("run NAME -- CMD takes a command after `--`, and no other verb does")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.name):
        p.error("NAME is letters, digits, dot, dash and underscore only")
    holder = args.holder or holder_id(os.environ)
    try:
        if args.verb == "show":
            print(_show(read(args.repo_dir, args.remote, args.name), args.name))
            return 0
        if args.verb == "lift":
            print("lease %s: %s" % (args.name, _then_refresh(lift, args.repo_dir, args.remote, args.name)))
            return 0
        if not holder:
            print("lease: UNKNOWN: no holder id; pass --holder, or run in a session that has CLAUDE_CODE_SESSION_ID", file=sys.stderr)
            return 2
        if args.verb == "run":
            code, note = run_act(args.repo_dir, args.remote, args.name, holder, cmd, args.roster)
            if note:
                print(note, file=sys.stderr)
            return code
        if args.verb == "give":
            # With no --holder, a desktop session recorded by its local_ id is the holder too.
            local = None if args.holder else own_session.own_body_id()
            got = _then_refresh(give_result, args.repo_dir, args.remote, args.name, holder, local)
            if got.output:
                print(got.output, file=sys.stderr)
            print("lease %s: %s" % (args.name, got.status))
            return 1 if got.status == "not-holder" else 0
        steps = {}  # a hat take lists the step leases in its own read, for the give back below
        also = (shared_names.step_lease_name(""), steps) if args.name in HATS else None
        got = _then_refresh(take, args.repo_dir, args.remote, args.name, holder, args.roster, topic=args.topic, also=also)
        if got.output:
            print(got.output, file=sys.stderr)
        if got.status == "held":
            print("lease %s is held by %s; ask the owner to lift it (lease lift %s)" % (args.name, got.holder, args.name), file=sys.stderr)
            return 1
        if got.status == "other-topic":
            print("lease %s is already held by you for topic \"%s\", not \"%s\"; nothing changed" % (args.name, got.topic, _line(args.topic)),
                  file=sys.stderr)
            return 1
        print("lease %s: %s by %s" % (args.name, got.status, got.holder))
        paths = role_paths(args.name)
        mail_lines = ["mail to this role: `~/.claude/bin/mail read`"] if reads_mail(args.name) else []
        others = []
        if args.name.startswith(shared_names.step_lease_name("")):
            others = step_list(args.repo_dir, args.remote, args.name, taker=holder)
            on_no_lane = branch_line(args.repo_dir, args.remote, args.name)
            if on_no_lane:  # advice, not a result of the take, so stdout keeps to the take's own lines
                print(on_no_lane, file=sys.stderr)
        elif args.name in HATS:
            others = step_list(args.repo_dir, args.remote, args.name, taker=holder, listing=False, seen=steps)
        for line in _role_lines(args.name) + mail_lines + (_bullet(*paths[:2]) if paths else []) + others:
            encoding = sys.stdout.encoding or "utf-8"  # a console that cannot show a character must not fail a take that landed
            print(line.encode(encoding, "replace").decode(encoding))
        if args.name in DELEGATE_HATS:
            print(DELEGATE_FIRST)
        return 0
    except Unknown as err:
        print("lease: UNKNOWN: %s" % err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
