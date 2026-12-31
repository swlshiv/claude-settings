#!/usr/bin/env python3
"""Cases for the git mailbox: bin/mail (send, read, take) and hooks/mail.py (turn_start_lines).

Run it from the repository root:

    python3 hooks/test_mail.py

Standard library only, and no test runner. Each case runs against a bare store on a file:// URL
(MAILBOX_REPO) with one scratch cache per machine (MAILBOX_CACHE). No case sleeps or reads the clock.

Contract the builder codes against. Each case asserts one named cause. Pinned choice 11 lists the cases
that pass on the base commit, and why each stays.
- bin/mail send --to <addr> --kind request|inform|reply [--re <id>] --body-file F
  The sender's address is cloud/<CLAUDE_CODE_REMOTE_SESSION_ID>. It writes mail/<addr>/<id>.md on
  refs/heads/mail with plumbing only, never a working tree. It exits 0 only when the pushed tip's tree holds
  that file and no path in the tree holds a CR. Otherwise it exits 1 with "not sent: <reason>", and the mail
  ref does not move. No git call of a send has a total time bound: only the hang stop ends one.
- bin/mail read [<id>]  prints the open messages, or one message with its body, found under mail/ or, once taken,
  under done/ (its Taken-by line prints too). With no --addr, the open messages of the session's own folder
  (CLAUDE_CODE_SESSION_ID locally) are listed too. No git call of a read has a total time bound.
- bin/mail take <id>    one commit moves mail/<addr>/<id>.md to done/<addr>/<id>.md with a
  Taken-by: line. A taker that finds the path gone prints "taken by another" and exits non-zero. No git call of
  a take has a total time bound; the turn start's remote read keeps the 10 s bound.
- hooks/mail.py git() with no timeout runs under the hang stop (decision hang-stop): a silent git is ended and
  reads as a hang, never as a timeout.
- hooks/mail.py turn_start_lines(payload, env) -> list[str]. payload carries session_id and cwd;
  env carries MAILBOX_REPO, MAILBOX_CACHE and CLAUDE_CODE_REMOTE_SESSION_ID. Failure lines start
  "mail unknown: " and never say "no mail".
- hooks/mail.py open_messages(env, tip, addrs, run=None, *, grep_bound, log_bound) -> list[dict]. The caller
  names both bounds, with no default: turn_start_lines passes GREP_BOUND and LOG_BOUND; bin/mail read and mail wait
  pass None (no total bound). The grep and the log each run through run (default git) with the bound named.
- A message file has line 1 `Msg <id> from <addr> to <addr> kind <kind> re <id|-> try <n>`, line 2
  `Reply-to: <addr>`, then the body. The fixtures write this format with plumbing.

Pinned choices (each one a departure or an open point, not settled by the spec):
1. Retry trigger. A push is retried only after a non-fast-forward, at most 5 retries, so 6 pushes
   in all. Any other refused push prints "not sent: <reason>" at once and exits 1. Item 153 on the git
   mailbox page sets this: push retry on non-fast-forward only, at most 5 retries.
2. A non-fast-forward on every try. Git forbids ref updates inside a pre-receive hook, and a
   server refusal reads "[remote rejected]", so the case pushes to a second store whose tip the
   sender never fetched. The client refuses each push itself, as "[rejected]", before it sends
   anything. Pushes are counted from the trace2 event log of the send.
3. An unchanged turn still lists open mail, from a listing the moved turn wrote. Its one git start
   is the remote check, and the turn writes no file.
4. A request stays listed after its reply lands, until take. An inform closes by take alone; that
   case asserts that take removes it from turn start and creates nothing else.
5. The pc/<host> form is covered in-process. The checkout gets an origin URL, and socket.gethostname is
   patched to a fixed host. The CLI subprocess sees the real host, so the --addr cases pass the address.
6. The sweep of old run folders is proven in hooks/test_feedback_inbox.py. Not repeated here.
7. A stand-in git (a script named git, first on the case's PATH) stands in for the git calls of one machine.
   It logs each call's env, fails a named subcommand, drops a named update-index (its stdin is read and
   dropped, exit 0), feeds an update-index --index-info CRLF lines (the "crlf" action), feeds a hash-object
   --stdin CRLF lines (the "crlf-stdin" action), drops the removal lines of an update-index --index-info (the
   "drop-removal" action), or runs an interloper once before its push, then execs the real git. Each
   intercepting action writes a marker file, and its case asserts the marker, so an unrun stub fails the case.
   ReadShowFails, PushRefusedRetry, TakeBothFromOneTip, PromptEnv, IndexUpdateDropped, CrlfIndexLines,
   CrlfBlobHashed and TakeRemovalDropped use it. The stub is an extensionless POSIX script, and Windows
   CreateProcess never runs such a file, so those cases skip on Windows with that reason.
8. Timeouts. Each git call of a turn start carries its own bound. The bounds of one moved turn sum to
   30 s: fixed per-step bounds, the worst case where every step runs its full bound. The case
   pins that shape. A shared-deadline build passes each call the time left, so its recorded bounds
   shrink and sum past 30; that build needs this case re-pointed. A build that passes no timeout= fails
   the no-None check. The case reads no clock (P5).
9. A hang is simulated. Starts raises subprocess.TimeoutExpired for a named git subcommand, the exception
   a real bound raises, so no case waits out a bound. Starts(slow_remote=SLOW_PAST_OLD) does the same for each
   ls-remote, fetch or push whose bound is under 31 s. Starts(slow_git=SLOW_PAST_OLD) does it for every git
   subcommand, grep and log included, which is what a read with no id runs.
10. Cloud ids: CLAUDE_CODE_REMOTE_SESSION_ID cse_<x> is the address cloud/session_<x>. The older cases keep
   plain ids such as sess-b, which the cse_ mapping must not change.
11. Cases that pass on the base commit. Each is a regression guard for its named claim, and each has a
   mutant check (the mutant is a copy of the built code with one change; it is not in the repo):
   PushRefusedRetry (retries set to 1: "not sent", exit 1), TakeBothFromOneTip (a lost push read as a win:
   the second taker prints taken), TakeSameSecond (the nonce removed from the Taken-by line: both takers
   print taken), SshBatchDefault (the default removed: its two default cases go red) and AgeUnknown (the
   fallback removed: the message is not listed), ReadBackFromTip (a CRLF blob from hash-object's stdin: its
   body and no-CR checks go red), IndexUpdateDropped and CrlfIndexLines (the send's read-back refuses a
   dropped or CRLF index update: the clause or check that refuses goes red) and TakeRemovalDropped (the
   removal clause of the take read-back: with it removed, the take prints taken). TakeBothFromOneTip gives
   its two machines distinct git identities. TakeSameSecond keeps one identity and one address, and pins
   the clock, so two takers build the same commit unless the Taken-by line carries a nonce.
12. Local read. `bin/mail read` with no --addr takes its session folder from CLAUDE_CODE_SESSION_ID.
   LocalSessionRead runs bin/mail's main in this process with the host set to PC_HOST, since the CLI
   subprocess sees the real host.
13. Stdin that is not UTF-8 is refused: "not sent: body is not UTF-8" and exit 1. bin/mail reads stdin as strict
   UTF-8, so a lone surrogate never reaches git(). StdinNotUtf8 pins it.
14. A git call that reports "Ignoring path" on stderr and exits 0 is an error. The stub kind warn keeps every
   index entry and writes the warning to stderr. IgnoredPathStderr pins that the send then says not sent.
   Any other stderr line is not an error: the same class's allow case pins that the send still prints sent.

Every machine gets a git identity, as a configured Mac does. A machine with no identity is not covered.
"""
import contextlib
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(REPO, "testing"))
from _transcript import MAIL_TAKEN_LINE_RE  # noqa: E402  the receipt's reader (lint/_transcript.py)
import tracked_tree  # noqa: E402  rm_tree clears the read-only bit of git objects (testing/tracked_tree.py)
sys.path.insert(0, HERE)
import limits  # noqa: E402  the one reader of hooks/limits.json (hooks/limits.py)

ROOT = _test_temp.run_folder()
MAIL_CLI = os.path.join(REPO, "bin", "mail")
MAIL_HOOK = os.path.join(REPO, "hooks", "mail.py")
REFUSED = "refs/heads/mail"
SCRUBBED = ("CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_HOST_SESSION_ID",
            "MAILBOX_REPO", "MAILBOX_CACHE",
            "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SSH", "GIT_SSH_COMMAND", "CLAUDE_CODE_EXECPATH", "AI_AGENT",
            "MAILBOX_HOLD_OFF")
IDENTITY = {"GIT_AUTHOR_NAME": "Mail Test", "GIT_AUTHOR_EMAIL": "mail-test@example.invalid",
            "GIT_COMMITTER_NAME": "Mail Test", "GIT_COMMITTER_EMAIL": "mail-test@example.invalid"}
# A second machine's identity. Two takers with one identity and one address can build byte-identical
# take commits in the same second, so a race case gives its two machines different identities.
OTHER_IDENTITY = {"GIT_AUTHOR_NAME": "Mail Other", "GIT_AUTHOR_EMAIL": "mail-other@example.invalid",
                  "GIT_COMMITTER_NAME": "Mail Other", "GIT_COMMITTER_EMAIL": "mail-other@example.invalid"}
UNKNOWN = "mail unknown: "
CLOCK = 1_800_000_000  # the synthetic now of the cases that judge a message's age
# The git calls that reach the mailbox remote. Starts(slow_remote=SLOW_PAST_OLD) times out a shorter bound at once.
REMOTE_SUBCOMMANDS = ("ls-remote", "fetch", "push")
SLOW_PAST_OLD = 31  # one git call that outlasts the old 30 s bound of send, read, take and wait
# Git's author and committer dates and the Taken-by stamp are pinned, so two takers in one case build one commit.
SAME_SECOND = {"GIT_AUTHOR_DATE": "1800000000 +0000", "GIT_COMMITTER_DATE": "1800000000 +0000"}
PINNED_STAMP = "2026-01-01T00:00:00Z"
REAL_GIT = shutil.which("git")  # resolved before any case edits PATH: the stand-in execs this
ORIGIN = "https://github.com/acme/widgets.git"  # the pc slug is acme-widgets
PC_HOST = "box-one"
PC_BASE = "pc/box-one/acme-widgets"
REPO_PAGE = "repo/acme-widgets"  # the repo's page address repo/<owner>-<repo>, for the repo whose origin is ORIGIN
WAIT_POLL_CAP = 20  # a waiter that never wakes ends after this many fake sleeps, not in a spin (P5)
FAR = 10 ** 9  # a lock deadline that no case's synthetic clock reaches
# The one skip reason of every case that needs the stand-in git. Windows CreateProcess runs no extensionless file.
NT_NO_STUB = ("the stand-in git is an extensionless script, which Windows CreateProcess never runs, "
              "so git is not intercepted on Windows")
# The stand-in git. @PYTHON@, @CONF@ and @REAL@ are filled in by Machine.install_stub.
STUB = """#!@PYTHON@
import json, os, subprocess, sys
CONF = @CONF@
REAL = @REAL@
WATCH = ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE")


def subcommand(argv):
    rest = list(argv)
    while rest and rest[0] in ("-c", "-C", "--git-dir", "--work-tree"):
        rest = rest[2:]
    return rest[0] if rest else None


with open(CONF, encoding="utf-8") as handle:
    conf = json.load(handle)
args = sys.argv[1:]
sub = subcommand(args)


def mark():
    if conf.get("marker"):
        open(conf["marker"], "w").close()


if conf.get("log"):
    with open(conf["log"], "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"sub": sub, "env": {k: os.environ.get(k) for k in WATCH}}) + "\\n")
action = (conf.get("actions") or {}).get(sub)
if action and action["kind"] == "fail":
    sys.stderr.write(action["stderr"] + "\\n")
    sys.exit(128)
if action and action["kind"] == "silent":
    # No output and no CPU, as a hung remote. The sleep ends by itself, so a build with no stop still fails on an assert.
    mark()
    import time
    time.sleep(45)
    sys.stderr.write("stand-in git woke\\n")
    sys.exit(128)
if action and action["kind"] == "drop":
    if "--index-info" in args:
        mark()
        sys.stdin.buffer.read()
    sys.exit(0)
if action and action["kind"] == "crlf" and "--index-info" in args:
    mark()
    done = subprocess.run([REAL] + args, input=sys.stdin.buffer.read().replace(b"\\n", b"\\r\\n"))
    sys.exit(done.returncode)
if action and action["kind"] == "crlf-stdin" and "--stdin" in args:
    mark()
    done = subprocess.run([REAL] + args, input=sys.stdin.buffer.read().replace(b"\\n", b"\\r\\n"))
    sys.exit(done.returncode)
if action and action["kind"] == "drop-removal" and "--index-info" in args:
    mark()
    kept = [line for line in sys.stdin.buffer.read().splitlines(True) if not line.startswith(b"0 ")]
    done = subprocess.run([REAL] + args, input=b"".join(kept))
    sys.exit(done.returncode)
if action and action["kind"] == "warn" and "--index-info" in args:
    # The real git runs on the same stdin, so every entry lands. Its stderr gets the warning, and the exit code stays.
    mark()
    data = sys.stdin.buffer.read()
    done = subprocess.run([REAL] + args, input=data, capture_output=True)
    sys.stdout.buffer.write(done.stdout)
    sys.stderr.buffer.write(done.stderr + action["stderr"].encode("utf-8"))
    sys.exit(done.returncode)
if action and action["kind"] == "before" and not os.path.exists(action["once"]):
    open(action["once"], "w").close()
    done = subprocess.run(action["argv"], env=action["env"], capture_output=True, text=True)
    with open(action["record"], "w", encoding="utf-8") as handle:
        json.dump({"code": done.returncode, "out": done.stdout + done.stderr}, handle)
os.execv(REAL, [REAL] + args)
"""


def load_hook():
    """hooks/mail.py when it exists. Absent, the cases see a stub that reports nothing, so each
    case fails on its own outcome assert. A file that exists but fails to import raises."""
    if not os.path.exists(MAIL_HOOK):
        return None
    spec = importlib.util.spec_from_file_location("mail_under_test", MAIL_HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MAIL_MODULE = load_hook()


def turn_start_lines(payload, env):
    fn = getattr(MAIL_MODULE, "turn_start_lines", None)
    return [] if fn is None else fn(payload, env)


def scrubbed_environ():
    env = {key: value for key, value in os.environ.items() if key not in SCRUBBED}
    env["MAILBOX_HOLD_OFF"] = "1"  # a case never depends on the host platform; MacHold removes it
    return env


def fixture_env(home, extra=None):
    """The env the fixture git calls run in: a scratch home, the identity, no prompts."""
    env = scrubbed_environ()
    env.update(IDENTITY)
    env.update({"HOME": home, "USERPROFILE": home, "XDG_CONFIG_HOME": home,
                "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1"})
    env.update(extra or {})
    return env


def git(cwd, args, env, input_text=None, binary=False):
    """binary=True returns bytes. Text mode turns a lone CR into a newline, and the CRLF cases look for that CR."""
    if isinstance(input_text, bytes):
        # Text-mode stdin on Windows turns each LF into CRLF, so a CRLF fixture would reach git as CR CR LF.
        result = subprocess.run(["git", *args], cwd=cwd, env=env, input=input_text, capture_output=True, timeout=60)
        if result.returncode:
            raise RuntimeError("fixture git %s failed: %s" % (args[0], result.stderr.decode("utf-8", "replace").strip()))
        return result.stdout if binary else result.stdout.decode("utf-8", "replace")
    mode = {} if binary else {"text": True, "encoding": "utf-8", "errors": "replace"}
    result = subprocess.run(["git", *args], cwd=cwd, env=env, input=input_text,
                            capture_output=True, timeout=60, **mode)
    if result.returncode:
        stderr = result.stderr if isinstance(result.stderr, str) else result.stderr.decode("utf-8", "replace")
        raise RuntimeError("fixture git %s failed: %s" % (args[0], stderr.strip()))
    return result.stdout


def message_id(path):
    return os.path.splitext(os.path.basename(path))[0]


class Store:
    """A bare repo on a file:// URL, the MAILBOX_REPO of every machine in one case."""

    def __init__(self, case, name="store"):
        self.path = os.path.join(case, name + ".git")
        self.env = fixture_env(os.path.join(case, "fixture-home"))
        git(case, ["init", "--bare", "-q", self.path], self.env)
        self.url = Path(self.path).as_uri()

    def tip(self):
        result = subprocess.run(["git", "rev-parse", "-q", "--verify", REFUSED], cwd=self.path,
                                env=self.env, capture_output=True, text=True, timeout=60)
        return result.stdout.strip() or None

    def files(self, prefix="", raw=False):
        """The tip's paths that start with prefix, sorted. raw=True reads them with -z: git C-quotes a path with
        a CR in text output, so only the raw listing shows that CR."""
        tip = self.tip()
        if tip is None:
            return []
        if raw:
            listing = git(self.path, ["ls-tree", "-r", "-z", "--name-only", tip], self.env, binary=True)
            paths = [path.decode("utf-8") for path in listing.split(b"\0") if path]
        else:
            paths = git(self.path, ["ls-tree", "-r", "--name-only", tip], self.env).splitlines()
        return sorted(path for path in paths if path.startswith(prefix))

    def read(self, path, raw=False):
        """The blob at path on the tip. raw=True returns bytes, so a CR in the content survives."""
        if raw:
            return git(self.path, ["cat-file", "blob", "%s:%s" % (self.tip(), path)], self.env, binary=True)
        return git(self.path, ["show", "%s:%s" % (self.tip(), path)], self.env)

    def seed(self, addr, mid, kind, sender, body, re_id="-", eol="\n", body_eol=None, when=None, folder="mail"):
        """Land one message on the mail ref with fixture plumbing, so a send bug cannot mask a read or take case.
        eol ends the header lines and the blank line after them; body_eol ends the body (default: eol). The text is
        written as bytes, so text-mode stdin on Windows does not turn each LF into CRLF. `when`, in
        epoch seconds, is the commit time that the message's age is counted from. folder="done" lands it as a taken one."""
        body_eol = eol if body_eol is None else body_eol
        text = ("Msg %s from %s to %s kind %s re %s try 1%sReply-to: %s%s%s%s%s"
                % (mid, sender, addr, kind, re_id, eol, sender, eol, eol, body, body_eol))
        index = os.path.join(self.path, "seed.index")
        env = dict(self.env, GIT_INDEX_FILE=index)
        if os.path.exists(index):
            os.remove(index)
        tip = self.tip()
        if tip is None:
            git(self.path, ["read-tree", "--empty"], env)
        else:
            git(self.path, ["read-tree", tip], env)
        data = text.encode("utf-8")
        blob = git(self.path, ["hash-object", "-w", "--stdin"], self.env, input_text=data).strip()
        git(self.path, ["update-index", "--add", "--cacheinfo",
                        "100644,%s,%s/%s/%s.md" % (blob, folder, addr, mid)], env)
        tree = git(self.path, ["write-tree"], env).strip()
        commit_args = ["commit-tree", tree, "-m", "seed %s" % mid]
        if tip is not None:
            commit_args += ["-p", tip]
        dated = self.env if when is None else dict(self.env, GIT_COMMITTER_DATE="%d +0000" % when)
        commit = git(self.path, commit_args, dated).strip()
        update = ["update-ref", REFUSED, commit] + ([tip] if tip is not None else [])
        git(self.path, update, self.env)

    def without(self, addr, mid):
        """A commit on the tip that deletes the open message, as the page's Undo does; no ref moves."""
        env = dict(self.env, GIT_INDEX_FILE=os.path.join(self.path, "drop.index"))
        tip = self.tip()
        git(self.path, ["read-tree", tip], env)
        gone = "0 %s\tmail/%s/%s.md\n" % ("0" * len(tip), addr, mid)  # mode 0 drops the path; no work tree needed
        git(self.path, ["update-index", "--index-info"], env, input_text=gone.encode("utf-8"))
        tree = git(self.path, ["write-tree"], env).strip()
        return git(self.path, ["commit-tree", tree, "-m", "page undo %s" % mid, "-p", tip], self.env).strip()

    def drop(self, addr, mid):
        git(self.path, ["update-ref", REFUSED, self.without(addr, mid)], self.env)


class Machine:
    """One machine: its own home, its own cache, and a scratch checkout as its working directory."""

    def __init__(self, case, name, repo_url, session=None, push_to=None, trace=None, origin=None,
                 stub=False, prompt_env=True, identity=None):
        self.name = name
        self.session = session
        self.case = case
        self.home = os.path.join(case, name + "-home")
        self.cache = os.path.join(case, name + "-cache.git")
        self.checkout = os.path.join(case, name + "-checkout")
        os.makedirs(self.home, exist_ok=True)
        os.makedirs(self.checkout, exist_ok=True)
        git(self.checkout, ["init", "-q"], fixture_env(self.home))
        if origin is not None:
            git(self.checkout, ["remote", "add", "origin", origin], fixture_env(self.home))
        env = scrubbed_environ()
        env.update(identity or IDENTITY)
        env.update({"HOME": self.home, "USERPROFILE": self.home, "XDG_CONFIG_HOME": self.home,
                    "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
                    "MAILBOX_REPO": repo_url, "MAILBOX_CACHE": self.cache})
        if not prompt_env:  # the product must set both itself
            for key in ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE"):
                env.pop(key, None)
        if session is not None:
            env["CLAUDE_CODE_REMOTE_SESSION_ID"] = session
        if push_to is not None:
            add_git_config(env, "url.%s.pushInsteadOf" % push_to, repo_url)
        if trace is not None:
            env["GIT_TRACE2_EVENT"] = trace
        self.env = env
        self.stub_conf = None
        self.stub_marker = None
        if stub:
            self.install_stub()

    def install_stub(self):
        """Puts the stand-in git first on this machine's PATH. Its actions come from stub_actions."""
        folder = os.path.join(self.case, self.name + "-stub")
        os.makedirs(folder)
        self.stub_conf = os.path.join(folder, "conf.json")
        self.stub_marker = os.path.join(folder, "intercepted")
        script = os.path.join(folder, "git")
        body = (STUB.replace("@PYTHON@", sys.executable).replace("@CONF@", repr(self.stub_conf))
                .replace("@REAL@", repr(REAL_GIT)))
        with open(script, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(body)
        os.chmod(script, 0o755)
        self.env["PATH"] = folder + os.pathsep + self.env.get("PATH", "")
        self.stub_actions({})

    def stub_actions(self, actions, log=None):
        """actions: {git subcommand: {"kind": "fail", "stderr": ...}
        | {"kind": "before", "once", "argv", "env", "record"}
        | {"kind": "drop" | "crlf" | "drop-removal" | "warn"} on update-index --index-info
        | {"kind": "crlf-stdin"} on hash-object --stdin
        | {"kind": "silent"}: no output and no CPU for 45 s, then exit 128}.
        log: a file that gets one line per git start (its subcommand and the two prompt variables).
        Each intercepting action writes self.stub_marker, which assert_stub_intercepted reads."""
        with open(self.stub_conf, "w", encoding="utf-8") as handle:
            json.dump({"actions": actions, "log": log, "marker": self.stub_marker}, handle)


class Starts:
    """Counts the processes started inside this block, and the timeout each git run was given. Popen covers
    subprocess.run and the no-window wrapper. `expire` names git subcommands whose run raises TimeoutExpired
    at once, the exception a hang past its bound raises, so no case waits out a bound. `slow_remote` is the seconds
    one remote read takes on the slow PC: an ls-remote, fetch or push whose bound is under it raises TimeoutExpired at
    once, and a bound at or above it runs the real git. `slow_git` is the same rule for every git subcommand, so a
    grep or log whose bound is under it raises too; slow_remote covers the remote calls only. A run that reaches the
    real git gets at least ROOMY_BOUND, so a slow runner never fails it; the recorded bound is the caller's."""

    def __init__(self, expire=(), slow_remote=None, slow_git=None):
        self.argv = []
        self.bounds = []
        self.calls = []  # (git subcommand, timeout) for each git run, in order
        self.expire = tuple(expire)
        self.slow_remote = slow_remote
        self.slow_git = slow_git

    def __enter__(self):
        starts, bounds, calls, expire = self.argv, self.bounds, self.calls, self.expire
        slow_remote, slow_git = self.slow_remote, self.slow_git
        real = subprocess.Popen
        real_run = subprocess.run

        class Counting(real):
            def __init__(self, args, *rest, **kwargs):
                starts.append(args)
                super().__init__(args, *rest, **kwargs)

        def counting_run(args, *rest, **kwargs):
            if program_name(args) == "git":
                timeout = kwargs.get("timeout")
                bounds.append(timeout)
                calls.append((git_subcommand(args), timeout))
                slow = (slow_remote is not None and git_subcommand(args) in REMOTE_SUBCOMMANDS
                        and timeout is not None and timeout < slow_remote)
                slow_any = slow_git is not None and timeout is not None and timeout < slow_git
                if git_subcommand(args) in expire or slow or slow_any:
                    raise subprocess.TimeoutExpired(args, timeout)
                if timeout is not None:
                    kwargs["timeout"] = max(timeout, ROOMY_BOUND)
            return real_run(args, *rest, **kwargs)

        self.patches = [mock.patch.object(subprocess, "Popen", Counting),
                        mock.patch.object(subprocess, "run", counting_run)]
        for patch in self.patches:
            patch.start()
        return self

    def __exit__(self, *exc):
        for patch in reversed(self.patches):
            patch.stop()
        return False

    def git_starts(self):
        return [args for args in self.argv if program_name(args) == "git"]

    def git_bounds(self):
        return list(self.bounds)

    def bounds_of(self, subcommand):
        """The timeouts given to the git runs of one subcommand, in order."""
        return [timeout for name, timeout in self.calls if name == subcommand]


def program_name(args):
    first = args[0] if isinstance(args, (list, tuple)) else str(args).split()[0]
    base = os.path.basename(str(first)).lower()
    return base[:-4] if base.endswith(".exe") else base


def snapshot(folder):
    tree = {}
    for dirpath, dirnames, filenames in os.walk(folder):
        for name in dirnames:
            tree[os.path.relpath(os.path.join(dirpath, name), folder) + os.sep] = None
        for name in filenames:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as handle:
                tree[os.path.relpath(path, folder)] = handle.read()
    return tree


def run_cli(machine, *args, stdin=None, env_extra=None, input_text=None, input_bytes=None):
    """bin/mail in a subprocess as one machine. stdin, or input_bytes (its alias, which StdinNotUtf8 passes), when given,
    is bytes piped to the CLI unchanged, and the result's stdout and stderr are then decoded as UTF-8 with replace, so
    a case reads the bytes the CLI wrote.
    input_text goes to the child's stdin, encoded as UTF-8 (the encoding argument below). env_extra overrides the
    machine's env for this run only."""
    env = dict(machine.env, **(env_extra or {}))
    if stdin is None:
        stdin = input_bytes
    if stdin is not None:
        raw = subprocess.run([sys.executable, MAIL_CLI, *args], env=env, cwd=machine.checkout, input=stdin,
                             capture_output=True, timeout=60)
        return subprocess.CompletedProcess(raw.args, raw.returncode, raw.stdout.decode("utf-8", "replace"),
                                           raw.stderr.decode("utf-8", "replace"))
    return subprocess.run([sys.executable, MAIL_CLI, *args], env=env,
                          cwd=machine.checkout, input=input_text, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)


def combined(result):
    return (result.stdout or "") + (result.stderr or "")


def read_lines(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return handle.read().splitlines()


def git_subcommand(argv):
    """The git subcommand in an argv, past the options git takes before it (-c NAME=VALUE, -C DIR, ...)."""
    rest = list(argv[1:])
    while rest and rest[0] in ("-c", "-C", "--git-dir", "--work-tree"):
        rest = rest[2:]
    return rest[0] if rest else None


def push_count(trace):
    """How many `git push` runs the trace2 event log of one send records."""
    count = 0
    for line in read_lines(trace):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        argv = event.get("argv") or []
        if event.get("event") == "start" and argv and program_name(argv) == "git" and git_subcommand(argv) == "push":
            count += 1
    return count


def add_git_config(env, key, value):
    """Append one git config pair to an env dict, after any pairs already there."""
    count = int(env.get("GIT_CONFIG_COUNT") or 0)
    env["GIT_CONFIG_KEY_%d" % count] = key
    env["GIT_CONFIG_VALUE_%d" % count] = value
    env["GIT_CONFIG_COUNT"] = str(count + 1)


def turn(machine, session_id=None):
    """One UserPromptSubmit payload. A local session has no env id, so its payload names it with session_id."""
    payload = {"session_id": machine.session if session_id is None else session_id, "cwd": machine.checkout,
               "hook_event_name": "UserPromptSubmit", "prompt": "continue"}
    with mock.patch.dict(os.environ, machine.env, clear=True):
        return turn_start_lines(payload, machine.env)


def listed_with(lines, mid):
    return [line for line in lines if mid in line]


def at_clock(now):
    """The turn start reads `now`, in epoch seconds, as the time."""
    return mock.patch("time.time", return_value=now)


def page_lines(lines):
    """The lines that tell of late page mail: they name the lease a session takes to handle it."""
    return [line for line in lines if "lease/triage" in line]


def cli_module():
    """bin/mail loaded once per run as a module, so a case can patch its clock and its push in this process."""
    name = "mail_cli_under_test"
    if name not in sys.modules:
        loader = importlib.machinery.SourceFileLoader(name, MAIL_CLI)
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
        sys.modules[name] = module
        loader.exec_module(module)
    return sys.modules[name]


@contextlib.contextmanager
def in_folder(path):
    here = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(here)


def cli_in_process(machine, *args):
    """bin/mail's main as one machine: its env, its checkout as the cwd, and PC_HOST as the host. The CLI
    subprocess sees the real host, so a case that addresses a fixed host runs here."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, machine.env, clear=True), mock.patch("socket.gethostname", return_value=PC_HOST), \
            in_folder(machine.checkout), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_module().main(list(args))
    return code, out.getvalue(), err.getvalue()


# The turn start's four bounds (hooks/mail.py) as a case outside TurnBound sees them. A case that checks what a turn
# lists must not fail on a slow runner, so each is far above any healthy git run and only stops a hang.
ROOMY_BOUND = 120
TURN_BOUND_NAMES = ("REMOTE_BOUND", "FETCH_BOUND", "GREP_BOUND", "LOG_BOUND")


class MailCase(unittest.TestCase):
    roomy_bounds = True  # False in a class that measures the bounds

    def setUp(self):
        if self.roomy_bounds:
            for name in TURN_BOUND_NAMES:
                patch = mock.patch.object(MAIL_MODULE, name, ROOMY_BOUND)
                patch.start()
                self.addCleanup(patch.stop)
        # A short name keeps git's paths under the Windows path limit. The test id is in each failure
        # message, so the folder needs only a unique name. makedirs refuses a clash.
        digest = hashlib.sha256(self.id().encode("utf-8")).hexdigest()[:10]
        self.case = os.path.join(ROOT, digest)
        os.makedirs(self.case)
        self.counter = 0

    def tearDown(self):
        tracked_tree.rm_tree(self.case)

    def store(self, name="store"):
        return Store(self.case, name)

    def machine(self, name, store, session=None, push_to=None, trace=None, origin=None, stub=False,
                prompt_env=True, identity=None):
        return Machine(self.case, name, store.url, session, push_to=push_to, trace=trace, origin=origin,
                       stub=stub, prompt_env=prompt_env, identity=identity)

    def body(self, marker):
        self.counter += 1
        path = os.path.join(self.case, "body-%d.md" % self.counter)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("Body marker: %s\n" % marker)
        return path

    def send(self, machine, to, kind, marker, re_id=None):
        args = ["send", "--to", to, "--kind", kind, "--body-file", self.body(marker)]
        if re_id is not None:
            args += ["--re", re_id]
        return run_cli(machine, *args)

    def wait_as(self, machine, args, sleep=None):
        """bin/mail's wait as this machine, in process, on a synthetic clock: time.time reads 0. `sleep` goes in as
        mail.wait's own sleep parameter, so time.sleep stays real: a subprocess waits on it, and a patched one would
        count those waits as polls. A call with no `sleep` ends at its first poll. Returns (exit code, printed text).
        argparse's own exit is read as its code, and so is Ended."""
        out, err = io.StringIO(), io.StringIO()
        code = None
        real_wait = cli_module().mail.wait

        def ended_at_once(seconds):
            raise Ended()

        def wait_with_fake_sleep(env, addrs, **kwargs):
            kwargs["sleep"] = sleep or ended_at_once
            return real_wait(env, addrs, **kwargs)

        with mock.patch.dict(os.environ, machine.env, clear=True), mock.patch("time.time", return_value=0.0), \
                mock.patch.object(cli_module().mail, "wait", side_effect=wait_with_fake_sleep), \
                in_folder(machine.checkout), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli_module().main(["wait"] + list(args))
            except SystemExit as exit_:
                code = exit_.code
            except Ended:
                code = "test-ended"
        return code, out.getvalue() + err.getvalue()

    def send_on_first_poll(self, sender, to, marker):
        """The fake sleep. Its first call sends one request to `to`, so the waiter's next poll sees it, and that send must
        exit 0. A waiter that never wakes ends after WAIT_POLL_CAP polls."""
        polls = []

        def sleep(seconds):
            polls.append(seconds)
            if len(polls) == 1:
                sent = self.send(sender, to, "request", marker)
                self.assertEqual(sent.returncode, 0, "the nested mail send to %s exited %d, expected 0: %s"
                                 % (to, sent.returncode, combined(sent)))
            if len(polls) > WAIT_POLL_CAP:
                raise Ended()
        return sleep

    def assert_send_is_honest(self, sent, store, to, before):
        """The send contract: exit 0 only when the pushed tip's tree holds mail/<to>/<id>.md, <id> from the
        'sent <id>' line, and no path in that tree holds a CR. Otherwise exit 1 with a 'not sent: ' line, and the
        mail ref stays at before (None for an empty store)."""
        if sent.returncode != 0:
            self.assertEqual(sent.returncode, 1, "a refused send exited %d, expected 1: %s"
                             % (sent.returncode, combined(sent)))
            self.assertIn("not sent: ", combined(sent), "a refused send printed no 'not sent: <reason>' line: %r"
                          % combined(sent))
            self.assertEqual(store.tip(), before, "a refused send moved the mail ref")
            return
        cr = [path for path in store.files(raw=True) if "\r" in path]
        self.assertEqual(cr, [], "a send that exited 0 pushed a path with a CR in it: %r" % cr)
        sent_lines = [line for line in sent.stdout.splitlines() if line.startswith("sent ")]
        self.assertTrue(sent_lines, "a send that exited 0 printed no 'sent <id>' line: %r" % combined(sent))
        path = "mail/%s/%s.md" % (to, sent_lines[0].split()[1])
        self.assertIn(path, store.files(raw=True), "a send that exited 0 has its message in no pushed tree: %s" % path)

    def assert_stub_intercepted(self, machine, call="update-index --index-info",
                                effect="no update was dropped or CRLF'd"):
        """The stand-in git ran the git call that its action names. Without this, a case whose stub never ran
        passes on the old code, because the real git builds the healthy tree."""
        self.assertTrue(os.path.exists(machine.stub_marker),
                        "the stand-in git never intercepted %s, so %s" % (call, effect))


class RoundTrip(MailCase):
    def test_send_lands_then_receiver_turn_start_lists_it_and_read_shows_body(self):
        store = self.store()
        self.assertEqual(store.files(), [], "control: the store should start with no mail")
        sender = self.machine("a", store, session="sess-a")
        receiver = self.machine("b", store, session="sess-b")
        sent = self.send(sender, "cloud/sess-b", "request", "round-trip-1")
        self.assertEqual(sent.returncode, 0, "mail send exited %d: %s" % (sent.returncode, combined(sent)))
        landed = store.files("mail/cloud/sess-b/")
        self.assertEqual(len(landed), 1, "one send should land one message file: %r" % landed)
        header = store.read(landed[0]).split("\n")[1]
        self.assertEqual(header, "Reply-to: cloud/sess-a",
                         "line 2 of the message file is not `Reply-to: <sender address>` (the header the reader's "
                         "contract names): %r" % header)
        mid = message_id(landed[0])
        listed = listed_with(turn(receiver), mid)
        self.assertEqual(len(listed), 1, "the receiver's turn start does not list %s once: %r" % (mid, listed))
        self.assertIn("request", listed[0], "the turn-start line does not give the kind: %r" % listed[0])
        self.assertIn("sess-a", listed[0], "the turn-start line does not give the sender: %r" % listed[0])
        first = store.read(landed[0]).split("\n")[0]
        match = MAIL_MODULE.HEADER.match(first)
        self.assertIsNotNone(match, "line 1 of the message file is not a `Msg <id> from ...` header: %r" % first)
        self.assertEqual(match.groups()[:3], (mid, "cloud/sess-a", "cloud/sess-b"),
                         "the header line does not name the id, the sender and the address: %r" % first)
        opened = MAIL_MODULE.open_messages(receiver.env, store.tip(), ["cloud/sess-b"],
                                           grep_bound=None, log_bound=None)
        self.assertEqual([row["id"] for row in opened], [mid],
                         "open_messages does not list the landed message at cloud/sess-b: %r" % opened)
        builder = getattr(MAIL_MODULE, "build_message", None)
        if builder is None:
            self.fail("mail.build_message is missing: the message text has no one home, so bin/mail send writes "
                      "it inline")
        text = builder(mid, "cloud/sess-a", "cloud/sess-b", "request", "-", 1, "Body marker: round-trip-1\n")
        self.assertEqual(store.read(landed[0]), text,
                         "the landed message file is not the text mail.build_message gives: %r" % store.read(landed[0]))
        read = run_cli(receiver, "read", mid)
        self.assertEqual(read.returncode, 0, "mail read exited %d: %s" % (read.returncode, combined(read)))
        self.assertIn("round-trip-1", read.stdout, "mail read did not show the body: %r" % read.stdout)


class PushRace(MailCase):
    def test_two_senders_on_separate_caches_all_land_when_one_cache_is_stale(self):
        store = self.store()
        sender_b = self.machine("b", store, session="sess-b1")
        sender_a = self.machine("a", store, session="sess-a1")
        first = self.send(sender_b, "cloud/sess-r", "request", "push-first-from-b")
        self.assertEqual(first.returncode, 0, "the first send exited %d: %s" % (first.returncode, combined(first)))
        self.assertEqual(len(store.files("mail/cloud/sess-r/")), 1,
                         "control: one message should land before the race")
        second = self.send(sender_a, "cloud/sess-r", "request", "push-from-a")
        self.assertEqual(second.returncode, 0, "the sender on the other cache exited %d: %s"
                         % (second.returncode, combined(second)))
        third = self.send(sender_b, "cloud/sess-r", "request", "push-second-from-b-stale")
        self.assertEqual(third.returncode, 0, "the stale-cache send exited %d: %s"
                         % (third.returncode, combined(third)))
        landed = store.files("mail/cloud/sess-r/")
        self.assertEqual(len(landed), 3, "a send lost its message in the push race: %r" % landed)
        bodies = [store.read(path) for path in landed]
        for marker in ("push-first-from-b", "push-from-a", "push-second-from-b-stale"):
            self.assertTrue(any(marker in body for body in bodies),
                            "the message %s is not on the store" % marker)


class TakeRace(MailCase):
    def test_second_taker_on_stale_cache_is_refused_and_one_done_file_remains(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e51", "request", "cloud/sess-a", "Body marker: take-race\n")
        taker_b = self.machine("b", store, session="sess-b")
        taker_a = self.machine("a", store, session="sess-b")
        listed = listed_with(turn(taker_b), "0a1b2c3d4e51")
        self.assertEqual(len(listed), 1, "control: the first taker's turn start does not list the message: %r" % listed)
        won = run_cli(taker_a, "take", "0a1b2c3d4e51")
        self.assertEqual(won.returncode, 0, "the first take exited %d: %s" % (won.returncode, combined(won)))
        lost = run_cli(taker_b, "take", "0a1b2c3d4e51")
        self.assertNotEqual(lost.returncode, 0, "the second take exited 0 after the first one won: %r" % combined(lost))
        self.assertIn("taken by another", combined(lost), "the second take did not say taken by another: %r" % combined(lost))
        self.assertEqual(store.files("mail/cloud/sess-b/"), [], "the mail path is still there after the take")
        done = store.files("done/cloud/sess-b/")
        self.assertEqual(len(done), 1, "the take race left %d done files, expected one: %r" % (len(done), done))
        self.assertIn("Taken-by:", store.read(done[0]), "the done file has no Taken-by line")


class ReadAfterTake(MailCase):
    def sent_and_taken(self, marker):
        """The shared step of these cases: one message sent to sess-b, then taken by sess-b. Returns (store, sender,
        receiver, mid). Each case adds its own assertion after it."""
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        receiver = self.machine("b", store, session="sess-b")
        sent = self.send(sender, "cloud/sess-b", "request", marker)
        self.assertEqual(sent.returncode, 0, "control: the send exited %d: %s" % (sent.returncode, combined(sent)))
        landed = store.files("mail/cloud/sess-b/")
        self.assertEqual(len(landed), 1, "control: one send should land one message file: %r" % landed)
        mid = message_id(landed[0])
        before = run_cli(receiver, "read", mid)
        self.assertIn(marker, before.stdout,
                      "control: mail read of the open message did not show its body: %r" % combined(before))
        taken = run_cli(receiver, "take", mid)
        self.assertEqual(taken.returncode, 0, "control: the take exited %d: %s" % (taken.returncode, combined(taken)))
        self.assertEqual(len(store.files("done/cloud/sess-b/")), 1, "control: the take left no done file")
        return store, sender, receiver, mid

    def test_read_by_id_after_take_prints_the_body_and_the_taken_by_line(self):
        _, _, receiver, mid = self.sent_and_taken("read-after-take")
        read = run_cli(receiver, "read", mid)
        self.assertEqual(read.returncode, 0, "mail read <id> of a taken message exited %d: %s"
                         % (read.returncode, combined(read)))
        self.assertIn("read-after-take", read.stdout, "mail read <id> of a taken message did not print its body: %r"
                      % read.stdout)
        self.assertIn("Taken-by: cloud/sess-b", read.stdout,
                      "mail read <id> of a taken message did not print its Taken-by line: %r" % read.stdout)

    def test_read_by_id_under_another_address_shows_no_taken_message(self):
        _, _, receiver, mid = self.sent_and_taken("read-other-address")
        other = run_cli(receiver, "read", "--addr", "cloud/sess-c", mid)
        self.assertEqual(other.returncode, 1, "mail read --addr of another address, by the id of a taken message, exited "
                         "%d, expected 1: %s" % (other.returncode, combined(other)))
        self.assertNotIn("read-other-address", other.stdout,
                         "mail read --addr of another address printed a taken message's body: %r" % other.stdout)

    def test_no_id_listing_does_not_list_a_taken_message(self):
        store, sender, receiver, mid = self.sent_and_taken("listing-after-take")
        sent = self.send(sender, "cloud/sess-b", "request", "listing-still-open")
        self.assertEqual(sent.returncode, 0, "control: the second send exited %d: %s" % (sent.returncode, combined(sent)))
        open_left = store.files("mail/cloud/sess-b/")
        self.assertEqual(len(open_left), 1, "control: one open message should remain beside the taken one: %r" % open_left)
        still = message_id(open_left[0])
        listing = run_cli(receiver, "read")
        self.assertEqual(listing.returncode, 0, "mail read with no id exited %d: %s" % (listing.returncode, combined(listing)))
        self.assertIn(still, listing.stdout,
                      "control: the no-id listing does not list the open message: %r" % listing.stdout)
        self.assertNotIn(mid, listing.stdout,
                         "the no-id listing names the taken message %s: %r" % (mid, listing.stdout))


class InformClose(MailCase):
    def test_take_alone_closes_an_inform_and_sends_nothing_back(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e52", "inform", "cloud/sess-a", "Body marker: inform-close\n")
        receiver = self.machine("b", store, session="sess-b")
        before = listed_with(turn(receiver), "0a1b2c3d4e52")
        self.assertEqual(len(before), 1, "control: the inform is not listed before the take: %r" % before)
        self.assertIn("inform", before[0], "the inform's turn-start line does not give its kind: %r" % before[0])
        taken = run_cli(receiver, "take", "0a1b2c3d4e52")
        self.assertEqual(taken.returncode, 0, "the take exited %d: %s" % (taken.returncode, combined(taken)))
        after = listed_with(turn(receiver), "0a1b2c3d4e52")
        self.assertEqual(after, [], "the inform is still listed after take: %r" % after)
        self.assertEqual(store.files("mail/cloud/sess-a/"), [], "a reply landed for the sender after an inform")
        self.assertEqual(len(store.files("done/cloud/sess-b/")), 1, "the take did not leave one done file")

    def taken_output(self, kind, mid, sender="cloud/sess-a"):
        store = self.store()
        store.seed("cloud/sess-b", mid, kind, sender, "Body marker: tell-back\n")
        taken = run_cli(self.machine("b", store, session="sess-b"), "take", mid)
        self.assertEqual(taken.returncode, 0, "the take exited %d: %s" % (taken.returncode, combined(taken)))
        return taken.stdout

    def test_take_of_an_inform_prints_the_reply_owed_after_an_act(self):
        out = self.taken_output("inform", "0a1b2c3d4e53")
        self.assertIn("mail send --to cloud/sess-a --kind reply --re 0a1b2c3d4e53", out)

    def test_take_of_a_request_prints_that_an_answer_is_owed(self):
        out = self.taken_output("request", "0a1b2c3d4e54")
        self.assertIn("\nrequest 0a1b2c3d4e54 is owed an answer", out)
        self.assertIn("mail send --to cloud/sess-a --kind reply --re 0a1b2c3d4e54", out)

    def test_take_of_own_mail_prints_no_tell_back(self):
        self.assertNotIn("--kind reply", self.taken_output("inform", "0a1b2c3d4e55", sender="cloud/sess-b"))
        self.assertNotIn("--kind reply", self.taken_output("request", "0a1b2c3d4e56", sender="cloud/sess-b"))

    def test_take_at_the_folder_address_of_own_mail_prints_no_tell_back(self):
        store = self.store()
        box = self.machine("pc", store, origin=ORIGIN)
        store.seed(PC_BASE, "0a1b2c3d4e57", "request", PC_BASE + "/S1", "Body marker: folder-self\n")
        with mock.patch("socket.gethostname", return_value=PC_HOST):
            taken = run_cli(box, "take", "--addr", PC_BASE, "0a1b2c3d4e57", env_extra={"CLAUDE_CODE_SESSION_ID": "S1"})
        self.assertEqual(taken.returncode, 0, combined(taken))
        self.assertNotIn("--kind reply", taken.stdout)

    def test_send_of_an_inform_says_to_use_a_request_for_a_needed_answer(self):
        sender = self.machine("a", self.store(), session="sess-a")
        inform = self.send(sender, "cloud/sess-b", "inform", "tell-back-inform")
        self.assertIn("--kind request", inform.stdout)
        request = self.send(sender, "cloud/sess-b", "request", "tell-back-request")
        self.assertNotIn("--kind request", request.stdout)


class Offline(MailCase):
    def missing_repo(self):
        return Path(os.path.join(self.case, "missing.git")).as_uri()

    def test_unreachable_repo_turn_start_prints_mail_unknown_never_no_mail(self):
        receiver = Machine(self.case, "b", self.missing_repo(), session="sess-b")
        lines = turn(receiver)
        unknown = [line for line in lines if line.startswith(UNKNOWN)]
        self.assertTrue(unknown, "an unreachable repo printed no 'mail unknown:' line: %r" % lines)
        self.assertTrue(unknown[0][len(UNKNOWN):].strip(), "the 'mail unknown:' line gives no reason: %r" % unknown[0])
        self.assertFalse(any("no mail" in line.lower() for line in lines),
                         "an unreachable repo read as an empty mailbox: %r" % lines)

    def test_unreachable_repo_read_prints_mail_unknown_never_no_mail(self):
        receiver = Machine(self.case, "b", self.missing_repo(), session="sess-b")
        read = run_cli(receiver, "read")
        text = combined(read)
        self.assertIn(UNKNOWN, text, "mail read on an unreachable repo did not print 'mail unknown:': %r" % text)
        self.assertNotIn("no mail", text.lower(), "mail read on an unreachable repo read as empty: %r" % text)

    def test_healthy_empty_store_is_read_and_is_not_unknown(self):
        store = self.store()
        receiver = self.machine("b", store, session="sess-b")
        with Starts() as starts:
            lines = turn(receiver)
        self.assertGreaterEqual(len(starts.git_starts()), 1,
                                "control: the turn never read the remote: %d git starts" % len(starts.git_starts()))
        self.assertFalse([line for line in lines if line.startswith(UNKNOWN)],
                         "a healthy empty store printed 'mail unknown:': %r" % lines)
        self.assertEqual(lines, [], "a store with no mail ref printed a line: %r" % lines)


class RefusedLogin(MailCase):
    """A cloud session reaches only the repositories attached to it. One started on another repository reads its mail as
    unknown until it attaches the mailbox, so that line names the act. git is replaced: each case gives its stderr."""
    MAILBOX = "https://github.com/swlshiv/session-mailbox.git"
    NO_LOGIN = "fatal: could not read Username for 'https://github.com': terminal prompts disabled\n"
    REFUSED = (
        ("no login", NO_LOGIN),
        ("a 403", "fatal: unable to access '%s/': The requested URL returned error: 403\n" % MAILBOX),
        ("a hidden repository", "remote: Repository not found.\nfatal: repository '%s/' not found\n" % MAILBOX),
    )

    def env(self, repo=MAILBOX, cloud=True):
        self.counter += 1
        machine = Machine(self.case, "m%d" % self.counter, repo, session="sess-b")
        machine.env.pop("CLAUDE_CODE_REMOTE", None)  # the suite may run in a cloud session itself
        if cloud:
            machine.env["CLAUDE_CODE_REMOTE"] = "true"
        return machine

    def unknown_line(self, err, **where):
        with mock.patch.object(MAIL_MODULE, "git", lambda *args, **kwargs: (128, "", err)):
            lines = turn(self.env(**where))
        self.assertEqual(len(lines), 1, "a refused read printed %d lines, not one: %r" % (len(lines), lines))
        self.assertTrue(lines[0].startswith(UNKNOWN), "a refused read is not 'mail unknown:': %r" % lines)
        return lines[0]

    def assert_names_the_attach(self, text, owner="swlshiv", repo="session-mailbox"):
        for part in ("`add_repo`", "owner `%s`" % owner, "repo `%s`" % repo, "access `push`"):
            self.assertIn(part, text, "a cloud session with no access to the mailbox is not told %s: %r" % (part, text))

    def test_a_cloud_turn_with_no_access_names_the_attach(self):
        for name, err in self.REFUSED:
            with self.subTest(name):
                self.assert_names_the_attach(self.unknown_line(err))

    def test_the_attach_names_the_repository_of_the_address(self):
        self.assert_names_the_attach(self.unknown_line(self.NO_LOGIN, repo="https://github.com/other/box"), "other", "box")

    def test_a_cloud_push_with_no_access_names_the_attach(self):
        for name, err in self.REFUSED:
            with self.subTest(name), mock.patch.object(MAIL_MODULE, "git", lambda *args, **kwargs: (128, "", err)):
                with self.assertRaises(MAIL_MODULE.MailError) as raised:
                    MAIL_MODULE.push(self.env().env, "0" * 40)
                self.assert_names_the_attach(str(raised.exception))

    def test_a_local_session_keeps_the_short_reason(self):
        self.assertEqual(self.unknown_line(self.NO_LOGIN, cloud=False), UNKNOWN + "auth")
        for name, err in self.REFUSED:
            with self.subTest(name):
                self.assertNotIn("add_repo", self.unknown_line(err, cloud=False))

    def test_a_cloud_read_that_fails_for_another_cause_names_no_attach(self):
        lost = "fatal: unable to access '%s/': Could not resolve host: github.com\n" % self.MAILBOX
        self.assertNotIn("add_repo", self.unknown_line(lost))
        self.assertNotIn("add_repo", self.unknown_line("error: cannot open mail.git/FETCH_HEAD: Permission denied\n"),
                         "a local file that git may not open is no refused repository")
        self.assertNotIn("add_repo", self.unknown_line(self.NO_LOGIN, repo="https://git.example.invalid/box.git"),
                         "add_repo attaches a GitHub repository only")


class Cost(MailCase):
    def test_unchanged_mailbox_starts_one_git_process_and_writes_no_file(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e53", "request", "cloud/sess-a", "Body marker: cost\n", when=CLOCK - 60)
        store.seed(REPO_PAGE, "0a1b2c3d4e55", "answer", "page/phone", "Body marker: cost-page\n", when=CLOCK - 45 * 60)
        receiver = self.machine("b", store, session="sess-b", origin=ORIGIN)
        with Starts() as moved, at_clock(CLOCK):
            lines = turn(receiver)
        self.assertEqual(len(listed_with(lines, "0a1b2c3d4e53")), 1,
                         "control: the moved turn does not list the open message: %r" % lines)
        self.assertEqual(page_lines(lines), [], "page mail seen for the first time printed a line: %r" % lines)
        self.assertLessEqual(len(moved.git_starts()), 4,
                             "a moved turn started %d git processes, at most 4 allowed" % len(moved.git_starts()))
        before = snapshot(self.case)
        with Starts() as unchanged, at_clock(CLOCK):
            lines = turn(receiver)
        after = snapshot(self.case)
        self.assertEqual(len(listed_with(lines, "0a1b2c3d4e53")), 1,
                         "control: the unchanged turn does not list the open message: %r" % lines)
        self.assertEqual(len(unchanged.argv), 1,
                         "an unchanged turn started %d processes, expected exactly 1" % len(unchanged.argv))
        self.assertEqual(len(unchanged.git_starts()), 1,
                         "the one process an unchanged turn starts is not git: %r" % unchanged.argv)
        added = sorted(path for path in after if path not in before)
        removed = sorted(path for path in before if path not in after)
        changed = sorted(path for path in before if path in after and before[path] != after[path])
        self.assertEqual([added, removed, changed], [[], [], []],
                         "an unchanged turn wrote files: added %r, removed %r, changed %r" % (added, removed, changed))
        self.assertEqual(len(page_lines(lines)), 1,
                         "the unchanged turn does not name the page mail it saw last turn: %r" % lines)


class NotSent(MailCase):
    def counting_hook(self, store, pushes, script_body):
        """Writes a pre-receive hook on the store. Each push appends one line to PUSHES first."""
        hook = os.path.join(store.path, "hooks", "pre-receive")
        with open(hook, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("#!/bin/sh\necho push >> '%s'\n%s" % (pushes.replace("\\", "/"), script_body))
        os.chmod(hook, 0o755)

    def test_refused_push_is_not_retried_and_prints_not_sent_with_reason(self):
        store = self.store()
        pushes = os.path.join(self.case, "pushes.txt")
        self.counting_hook(store, pushes, "echo 'refused by the test store' >&2\nexit 1\n")
        sender = self.machine("a", store, session="sess-a")
        sent = self.send(sender, "cloud/sess-b", "request", "refused-once")
        attempts = read_lines(pushes)
        self.assertTrue(attempts, "control: the send never reached the store: %r" % combined(sent))
        self.assertEqual(len(attempts), 1, "a refused push was retried: %d pushes, expected 1" % len(attempts))
        self.assertEqual(sent.returncode, 1, "a refused send exited %d, expected 1: %s"
                         % (sent.returncode, combined(sent)))
        notices = [line for line in combined(sent).splitlines() if line.startswith("not sent: ")]
        self.assertTrue(notices, "a refused send printed no 'not sent: <reason>' line: %r" % combined(sent))
        self.assertTrue(notices[0][len("not sent: "):].strip(), "the 'not sent:' line gives no reason: %r" % notices[0])
        self.assertIn("refused by the test store", notices[0],
                      "the 'not sent:' line does not hold the hook's stderr text: %r" % notices[0])
        self.assertEqual(store.files(), [], "a refused message landed on the store anyway")

    def test_non_fast_forward_on_every_try_makes_six_pushes_then_not_sent_exit_1(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e61", "request", "cloud/sess-x", "Body marker: base\n")
        base = store.tip()
        # The push goes to a second store whose tip the sender never fetched. The commit is built on the
        # fetched tip, so the client refuses each push as a non-fast-forward before it sends anything.
        ahead = self.store(name="ahead")
        ahead.seed("cloud/sess-b", "0a1b2c3d4e71", "request", "cloud/sess-y", "Body marker: ahead\n")
        ahead_tip = ahead.tip()
        trace = os.path.join(self.case, "trace2.jsonl")
        sender = self.machine("a", store, session="sess-a", push_to=ahead.url, trace=trace)
        sent = self.send(sender, "cloud/sess-b", "request", "non-ff-every-try")
        pushes = push_count(trace)
        self.assertTrue(pushes, "control: the send made no push at all: %r" % combined(sent))
        self.assertEqual(pushes, 6, "a non-fast-forward on every try made %d pushes, expected 6 "
                         "(1 try and 5 retries); the send said %r" % (pushes, combined(sent)))
        self.assertEqual(sent.returncode, 1, "a send refused on every try exited %d, expected 1: %s"
                         % (sent.returncode, combined(sent)))
        self.assertIn("not sent", combined(sent).lower(), "a refused send did not print 'not sent': %r" % combined(sent))
        self.assertEqual(store.tip(), base, "a push moved the store the sender fetched")
        self.assertEqual(ahead.tip(), ahead_tip, "a refused push landed on the store it was sent to")


class SendMovesCacheRef(MailCase):
    """`send` leaves its own commit at the cache's mail ref once the push lands, so a Stop check reads the sent mail with
    no fetch (page item 1426). The listings and `mail status` keep their verdicts."""

    def cache_ref(self, machine):
        found = subprocess.run(["git", "--git-dir", machine.cache, "rev-parse", "-q", "--verify", REFUSED],
                               env=machine.env, capture_output=True, text=True, timeout=60)
        return found.stdout.strip() or None

    def sent_id(self, sent):
        self.assertEqual(sent.returncode, 0, "scope: mail send exited %d: %s" % (sent.returncode, combined(sent)))
        return sent.stdout.split()[1]

    def test_a_send_moves_the_cache_ref_to_its_own_commit(self):
        for label, seeded in (("empty store", False), ("store with mail", True)):
            with self.subTest(state=label):
                store = self.store(name="seeded" if seeded else "empty")
                if seeded:
                    store.seed("cloud/sess-b", "0a1b2c3d4e31", "request", "cloud/sess-x", "Body marker: base\n")
                sender = self.machine("s%d" % seeded, store, session="sess-a")
                mid = self.sent_id(self.send(sender, "cloud/sess-b", "request", "moved-ref"))
                self.assertEqual(self.cache_ref(sender), store.tip(),
                                 "the send left the cache's mail ref short of the commit it pushed, so mail %s is not "
                                 "read with no fetch" % mid)

    def test_a_refused_push_leaves_the_cache_ref(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e32", "request", "cloud/sess-x", "Body marker: base\n")
        base = store.tip()
        write_hook(os.path.join(store.path, "hooks", "pre-receive"), "exit 1\n")
        sender = self.machine("a", store, session="sess-a")
        sent = self.send(sender, "cloud/sess-b", "request", "refused-ref")
        self.assertEqual(sent.returncode, 1, "scope: the push was not refused: %s" % combined(sent))
        self.assertEqual(self.cache_ref(sender), base, "a refused push moved the cache's mail ref off the store's tip")

    def test_control_status_keeps_its_verdicts_after_a_send(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        receiver = self.machine("b", store, session="sess-b")
        mid = self.sent_id(self.send(sender, "cloud/sess-b", "request", "status-after-send"))
        self.assertEqual(run_cli(sender, "status", mid).stdout.split()[:2], [mid, "open"], "an untaken mail is not open")
        taken = run_cli(receiver, "take", mid)
        self.assertEqual(taken.returncode, 0, "scope: the take failed: %s" % combined(taken))
        self.assertEqual(run_cli(sender, "status", mid).stdout.split()[:2], [mid, "taken"], "a taken mail is not taken")

    def test_control_turn_start_lists_mail_that_landed_before_an_own_send(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e33", "request", "cloud/sess-x", "Body marker: first\n")
        mine = self.machine("a", store, session="sess-b")
        other = self.machine("c", store, session="sess-c")
        self.assertEqual(len(listed_with(turn(mine), "0a1b2c3d4e33")), 1, "scope: the first turn lists no mail")
        later = self.sent_id(self.send(other, "cloud/sess-b", "request", "lands-before-own-send"))
        self.sent_id(self.send(mine, "cloud/sess-c", "request", "own-send"))
        lines = turn(mine)
        self.assertEqual(len(listed_with(lines, later)), 1,
                         "a send by this machine hid mail %s from its turn start: %r" % (later, lines))


class ReplyThenTake(MailCase):
    def test_request_stays_listed_after_its_reply_until_take(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e54", "request", "cloud/sess-a", "Body marker: request-reply\n")
        receiver = self.machine("b", store, session="sess-b")
        before = listed_with(turn(receiver), "0a1b2c3d4e54")
        self.assertEqual(len(before), 1, "control: the request is not listed before the reply: %r" % before)
        replied = self.send(receiver, "cloud/sess-a", "reply", "reply-marker", re_id="0a1b2c3d4e54")
        self.assertEqual(replied.returncode, 0, "the reply exited %d: %s" % (replied.returncode, combined(replied)))
        landed = store.files("mail/cloud/sess-a/")
        self.assertEqual(len(landed), 1, "control: the reply did not land for the sender: %r" % landed)
        self.assertIn("re 0a1b2c3d4e54", store.read(landed[0]), "the reply does not name the request it answers")
        still = listed_with(turn(receiver), "0a1b2c3d4e54")
        self.assertEqual(len(still), 1, "the request left the receiver's turn start on its reply, before take: %r" % still)
        taken = run_cli(receiver, "take", "0a1b2c3d4e54")
        self.assertEqual(taken.returncode, 0, "the take exited %d: %s" % (taken.returncode, combined(taken)))
        after = listed_with(turn(receiver), "0a1b2c3d4e54")
        self.assertEqual(after, [], "the request is still listed after take: %r" % after)


class CloudAddress(MailCase):
    def test_cloud_id_cse_maps_to_session_address_and_mail_to_it_is_listed(self):
        store = self.store()
        sender = self.machine("a", store, session="cse_SENDER")
        receiver = self.machine("b", store, session="cse_ABC")
        sent = self.send(sender, "cloud/session_ABC", "request", "cloud-address")
        self.assertEqual(sent.returncode, 0, "mail send exited %d: %s" % (sent.returncode, combined(sent)))
        landed = store.files("mail/cloud/session_ABC/")
        self.assertEqual(len(landed), 1, "control: one send should land one message at cloud/session_ABC: %r" % landed)
        listed = listed_with(turn(receiver), message_id(landed[0]))
        self.assertEqual(len(listed), 1, "the receiver with CLAUDE_CODE_REMOTE_SESSION_ID=cse_ABC does not list "
                         "mail to cloud/session_ABC: its own address is not cloud/session_ABC: %r" % listed)


class PcSessionScope(MailCase):
    def test_session_mail_reaches_only_its_session_and_repo_mail_reaches_both(self):
        store = self.store()
        box = self.machine("pc", store, origin=ORIGIN)
        store.seed(PC_BASE + "/S1", "0a1b2c3d4e91", "request", PC_BASE + "/S2", "Body marker: s1-only\n")
        store.seed(PC_BASE, "0a1b2c3d4e92", "inform", PC_BASE + "/S2", "Body marker: repo-wide\n")
        with mock.patch("socket.gethostname", return_value=PC_HOST):
            s1 = turn(box, "S1")
            s2 = turn(box, "S2")
        self.assertEqual(len(listed_with(s1, "0a1b2c3d4e91")), 1,
                         "control: session S1 does not list mail to its own address: %r" % s1)
        self.assertEqual(listed_with(s2, "0a1b2c3d4e91"), [],
                         "session S2 lists mail addressed to session S1: %r" % s2)
        self.assertEqual(len(listed_with(s1, "0a1b2c3d4e92")), 1,
                         "control: session S1 does not list repo-wide mail: %r" % s1)
        self.assertEqual(len(listed_with(s2, "0a1b2c3d4e92")), 1,
                         "session S2 does not list mail to the repo address: %r" % s2)


class PcCommands(MailCase):
    def seeded(self):
        store = self.store()
        box = self.machine("pc", store, origin=ORIGIN)
        store.seed(PC_BASE + "/S1", "0a1b2c3d4e93", "request", PC_BASE + "/S2", "Body marker: s1-commands\n")
        return store, box

    def test_turn_start_line_names_take_with_addr_for_session_mail(self):
        store, box = self.seeded()
        with mock.patch("socket.gethostname", return_value=PC_HOST):
            lines = listed_with(turn(box, "S1"), "0a1b2c3d4e93")
        self.assertEqual(len(lines), 1, "control: session S1 does not list its own mail: %r" % lines)
        command = "mail take --addr %s/S1 0a1b2c3d4e93" % PC_BASE
        self.assertIn(command, lines[0], "the turn-start line does not name the exact take command: %r" % lines[0])

    def test_cli_read_and_take_with_addr_reach_session_mail(self):
        store, box = self.seeded()
        addr = PC_BASE + "/S1"
        read = run_cli(box, "read", "--addr", addr, "0a1b2c3d4e93")
        self.assertEqual(read.returncode, 0, "mail read --addr exited %d: %s" % (read.returncode, combined(read)))
        self.assertIn("Body marker: s1-commands", read.stdout, "mail read --addr did not show the body: %r" % read.stdout)
        taken = run_cli(box, "take", "--addr", addr, "0a1b2c3d4e93")
        self.assertEqual(taken.returncode, 0, "mail take --addr exited %d: %s" % (taken.returncode, combined(taken)))
        self.assertEqual(len(store.files("done/" + addr + "/")), 1,
                         "mail take --addr left no done file for session S1: %r" % store.files("done/"))
        self.assertEqual(store.files("mail/" + addr + "/"), [], "mail take --addr left the message open")


class Ended(Exception):
    """Ends a waiter that never wakes, from inside its fake sleep."""


class WaitAlso(MailCase):
    """`bin/mail wait --also <addr>`, repeatable: each extra address joins the session's own addresses, after them. The
    wait lock stays keyed on the session's first own address, so a second wait from the session starts no waiter."""

    def hold_own_lock(self, machine):
        """A live waiter of this session: a wait lock on its own address, held by this process."""
        os.makedirs(machine.cache, exist_ok=True)
        pid = os.getpid()
        held = {"pid": pid, "ppid": os.getppid(), "session": "cse_b", "started": MAIL_MODULE._start_time(pid),
                "deadline": FAR}
        with open(os.path.join(machine.cache, "wait-cloud_session_b.lock"), "w", encoding="utf-8") as handle:
            json.dump(held, handle)

    def test_control_plain_wait_wakes_on_mail_to_its_own_address(self):
        store = self.store()
        sender = self.machine("a", store, session="cse_a")
        receiver = self.machine("b", store, session="cse_b")
        code, text = self.wait_as(receiver, [], sleep=self.send_on_first_poll(sender, "cloud/session_b", "own-wake"))
        self.assertEqual(code, 0, "control: a plain mail wait exited %r, expected 0 (new mail to its own address): %r"
                         % (code, text))
        landed = store.files("mail/cloud/session_b/")
        self.assertEqual(len(landed), 1, "control: the first poll did not land one message at cloud/session_b: %r"
                         % landed)
        self.assertIn(message_id(landed[0]), text, "control: the wake line does not name the message: %r" % text)

    def test_control_plain_wait_with_a_live_own_lock_exits_2_and_names_the_holder(self):
        store = self.store()
        receiver = self.machine("b", store, session="cse_b")
        self.hold_own_lock(receiver)
        code, text = self.wait_as(receiver, [])
        self.assertEqual(code, 2, "control: a plain mail wait under a live own lock exited %r, expected 2" % (code,))
        self.assertIn("another waiter holds the lock", text, "control: no holder line: %r" % text)

    def test_message_to_the_also_address_wakes_the_waiter_and_exits_0(self):
        store = self.store()
        sender = self.machine("a", store, session="cse_a")
        receiver = self.machine("b", store, session="cse_b")
        code, text = self.wait_as(receiver, ["--also", REPO_PAGE],
                                  sleep=self.send_on_first_poll(sender, REPO_PAGE, "page-wake"))
        self.assertEqual(code, 0, "mail wait --also %s exited %r, expected 0 (new mail): %r" % (REPO_PAGE, code, text))
        landed = store.files("mail/" + REPO_PAGE + "/")
        self.assertEqual(len(landed), 1, "control: the first poll did not land one message at %s: %r"
                         % (REPO_PAGE, landed))
        mid = message_id(landed[0])
        self.assertIn(mid, text, "the wake line does not name %s, the message to the extra address: %r" % (mid, text))

    def test_each_also_address_follows_the_session_own_addresses_in_the_order_given(self):
        store = self.store()
        receiver = self.machine("b", store, session="cse_b")
        seen = []

        def record(env, addrs, **kwargs):
            seen.append(list(addrs))
            return 0

        with mock.patch.object(cli_module().mail, "wait", side_effect=record):
            code, text = self.wait_as(receiver, ["--also", REPO_PAGE, "--also", "cloud/session_c"])
        self.assertEqual(seen, [["cloud/session_b", REPO_PAGE, "cloud/session_c"]],
                         "mail wait --also did not pass the session's own address, then each extra one in the order "
                         "given: %r (exit %r: %r)" % (seen, code, text))

    def test_second_wait_also_from_the_same_session_exits_2_and_takes_no_lock_for_the_extra_address(self):
        store = self.store()
        receiver = self.machine("b", store, session="cse_b")
        self.hold_own_lock(receiver)
        code, text = self.wait_as(receiver, ["--also", REPO_PAGE])
        self.assertEqual(code, 2, "a second mail wait --also from the session exited %r, expected 2 (not started)"
                         % (code,))
        self.assertIn("another waiter holds the lock", text,
                      "a second mail wait --also from the session did not say another waiter holds the lock: %r"
                      % text)
        self.assertFalse(os.path.exists(os.path.join(receiver.cache, "wait-repo_acme-widgets.lock")),
                         "mail wait --also took its lock on the extra address, not on the session's own address")


class RoleMail(MailCase):
    """Mail to repo/<owner>-<repo>/<hat> is read by whoever holds that hat's lease (decision session-messages, "Mail to
    a role")."""

    ROLE = "repo/swlshiv-widgets/triage"
    PAGE = "repo/swlshiv-widgets"  # the page address: the holder of lease/triage reads it
    BIN = os.path.join(REPO, "bin", "lease")

    def origin(self):
        path = os.path.join(self.case, "o", "swlshiv", "widgets.git")
        if not os.path.isdir(path):
            os.makedirs(path)
            git(path, ["init", "--bare", "-q"], fixture_env(os.path.join(self.case, "fixture-home")))
        return Path(path).as_uri()

    def session(self, name, store):
        return self.machine(name, store, session="cse_" + name, origin=self.origin())

    def lease(self, machine, *args):
        done = subprocess.run([sys.executable, self.BIN, *args], cwd=machine.checkout, env=machine.env,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, "lease %s failed: %s" % (" ".join(args), combined(done)))
        return done

    def listed(self, machine, mid):
        return listed_with(turn(machine), mid)

    def record_steps(self, steps):
        """Commit the step files {slug: status, or the file's text} to origin's record branch, over what it holds. The
        readme file keeps the branch there when `steps` is empty."""
        self.origin()
        path = os.path.join(self.case, "o", "swlshiv", "widgets.git")
        env = fixture_env(os.path.join(self.case, "fixture-home"))
        index = dict(env, GIT_INDEX_FILE=os.path.join(self.case, "record.index"))
        held = git(path, ["for-each-ref", "--format=%(objectname)", "refs/heads/roadmap"], env).strip()
        git(path, ["read-tree", held or "--empty"], index)
        files = {"readme": "record\n"}
        files.update({"roadmap/data/steps/%s.json" % slug: value if value.startswith("not ")
                      else json.dumps({"status": value}) for slug, value in steps.items()})
        for name, content in files.items():
            blob = git(path, ["hash-object", "-w", "--stdin"], env, input_text=content).strip()
            git(path, ["update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, name)], index)
        tree = git(path, ["write-tree"], index).strip()
        commit = git(path, ["commit-tree", tree, "-m", "record"] + (["-p", held] if held else []), env).strip()
        git(path, ["update-ref", "refs/heads/roadmap", commit], env)

    def assert_sent_to(self, store, sent, addr):
        self.assertEqual(sent.returncode, 0, "mail send to %s exited %d: %s" % (addr, sent.returncode, combined(sent)))
        landed = [path for path in store.files("mail/%s/" % addr) if path.rpartition("/")[0] == "mail/" + addr]
        self.assertEqual(len(landed), 1, "the message did not land at %s: %r" % (addr, store.files()))
        self.assertIn("sent %s to %s" % (message_id(landed[0]), addr), sent.stdout.splitlines(),
                      "send did not print the full address it sent to")

    def test_holder_lists_it_and_a_later_holder_gets_mail_sent_before_its_take(self):
        store = self.store()
        other = self.session("other", store)
        for name, addr, mid in (("triage", self.ROLE, "0a1b2c3d4e71"),
                                ("step-alpha", "repo/swlshiv-widgets/step-alpha", "0a1b2c3d4ea1"),
                                ("triage", self.PAGE, "0a1b2c3d4e75")):
            with self.subTest(addr=addr):
                old, new = self.session("old-" + mid, store), self.session("new-" + mid, store)
                self.lease(old, "take", name)
                store.seed(addr, mid, "request", "cloud/session_x", "Body marker: role\n")
                self.assertEqual(len(self.listed(old, mid)), 1, "the holder of %s does not list %s mail" % (name, addr))
                self.assertEqual(self.listed(other, mid), [], "a session with no lease lists %s mail" % addr)
                self.lease(old, "give", name)
                self.assertEqual(self.listed(old, mid), [], "a session that gave %s back still lists %s" % (name, addr))
                self.lease(new, "take", name)
                self.assertEqual(len(self.listed(new, mid)), 1,
                                 "the new holder of %s does not list %s mail sent before its take" % (name, addr))
                self.lease(new, "give", name)

    def test_a_lifted_holder_with_a_stale_tracking_ref_lists_nothing(self):
        store = self.store()
        for name, mid in (("triage", "0a1b2c3d4e72"), ("step-alpha", "0a1b2c3d4ea2")):
            with self.subTest(name=name):
                old, new = self.session("old-" + name, store), self.session("new-" + name, store)
                self.lease(old, "take", name)
                self.lease(new, "lift", name)
                self.lease(new, "take", name)
                store.seed("repo/swlshiv-widgets/" + name, mid, "inform", "cloud/session_x", "Body marker: stale\n")
                self.assertEqual(self.listed(old, mid), [], "a lifted holder of %s still lists its mail" % name)
                self.assertEqual(len(self.listed(new, mid)), 1, "the holder of %s does not list its mail" % name)

    def test_a_non_holder_reads_the_tracking_ref_only_for_three_steps_with_mail(self):
        store = self.store()
        holder, other = self.session("holder", store), self.session("other", store)
        mids = ("0a1b2c3d4eb1", "0a1b2c3d4eb2", "0a1b2c3d4eb3")
        for name, mid in zip(("step-a", "step-b", "step-c"), mids):
            self.lease(holder, "take", name)
            store.seed("repo/swlshiv-widgets/" + name, mid, "inform", "cloud/session_x", "Body marker: count\n")
        # Page mail asks for lease/triage, whose ref this clone does not hold: that answer starts no git process.
        store.seed(self.PAGE, "0a1b2c3d4eb4", "inform", "cloud/session_x", "Body marker: count\n")
        env = fixture_env(other.home)
        git(other.checkout, ["fetch", "-q", "origin"], env)
        refs = git(other.checkout, ["for-each-ref", "--format=%(refname)", "refs/remotes/origin/lease/"], env).split()
        self.assertEqual(len(refs), 3, "scope: the clone does not hold the three tracking refs: %r" % refs)
        turn(other)
        with Starts() as unchanged:
            lines = turn(other)
        self.assertEqual([line for mid in mids for line in listed_with(lines, mid)], [],
                         "a session that holds no step lists step mail: %r" % lines)
        names = [git_subcommand(args) for args in unchanged.git_starts()]
        self.assertEqual((names.count("ls-remote"), names.count("fetch")), (1, 0),
                         "a non-holder asked a remote more than the one mailbox read: %r" % names)
        self.assertLessEqual(len(names), 4, "a non-holder started more than one local read per step: %r" % names)

    def test_holder_reads_and_takes_with_no_addr_and_taken_by_names_the_session(self):
        store = self.store()
        other = self.session("other", store)
        step = "repo/swlshiv-widgets/step-alpha"
        for name, role, mid, flag in (("triage", self.ROLE, "0a1b2c3d4e73", ()),
                                      ("triage", self.ROLE, "0a1b2c3d4e74", ("--addr", self.ROLE)),
                                      ("step-alpha", step, "0a1b2c3d4ea3", ()),
                                      ("step-alpha", step, "0a1b2c3d4ea4", ("--addr", step)),
                                      ("triage", self.PAGE, "0a1b2c3d4e76", ())):
            with self.subTest(addr=role, flag=flag[:1]):
                holder = self.session("h-" + mid, store)
                self.lease(holder, "take", name)
                store.seed(role, mid, "request", "cloud/session_x", "Body marker: take-role\n")
                read = run_cli(holder, "read", *flag)
                self.assertIn(mid, read.stdout, "mail read does not list %s mail: %r" % (role, combined(read)))
                body = run_cli(holder, "read", *flag, mid)
                self.assertIn("take-role", body.stdout,
                              "an open %s message is not shown by its id: %r" % (role, combined(body)))
                if role == self.PAGE:
                    listing = run_cli(other, "read")
                    self.assertEqual(listing.returncode, 0, "mail read failed: %s" % combined(listing))
                    self.assertNotIn(mid, listing.stdout, "a session with no lease lists page mail")
                    self.assertNotIn("take-role", run_cli(other, "read", mid).stdout,
                                     "a session with no lease reads open page mail by id")
                # A take with no --addr finds role mail only, so a page take names its address. Its Taken-by then
                # names that address, not the session.
                take_flag = ("--addr", role) if role == self.PAGE else flag
                taken = run_cli(holder, "take", *take_flag, mid)
                self.assertEqual(taken.returncode, 0, "mail take of %s mail failed: %s" % (role, combined(taken)))
                if role != self.PAGE:
                    self.assertIn("Taken-by: cloud/session_h-%s " % mid, store.read("done/%s/%s.md" % (role, mid)),
                                  "Taken-by does not name the taker's own session")
                again = run_cli(holder, "read", *flag, mid)
                self.assertIn("take-role", again.stdout,
                              "a taken %s message is not shown by its id: %r" % (role, combined(again)))
                if role == self.PAGE:
                    self.assertNotIn("take-role", run_cli(other, "read", mid).stdout,
                                     "a session with no lease reads taken page mail by id")
                self.lease(holder, "give", name)

    def test_page_mail_wakes_the_triage_holder_and_a_waiter_told_to_read_the_page(self):
        store = self.store()
        store.seed(self.PAGE, "0a1b2c3d4e77", "request", "cloud/session_x", "Body marker: page-wake\n")
        holder, other = self.session("holder", store), self.session("other", store)
        self.lease(holder, "take", "triage")
        code, text = self.wait_as(holder, [])
        self.assertEqual(code, 0, "open page mail did not wake the triage holder: %r %r" % (code, text))
        self.assertIn("0a1b2c3d4e77", text, "the wake line does not name the page message")
        code, text = self.wait_as(other, [])
        self.assertEqual(code, "test-ended", "a session with no lease woke for page mail: %r %r" % (code, text))
        # A third session: a waiter that names the page takes what is open as a quiet baseline, so only new mail wakes it.
        named = self.session("named", store)
        polls = []

        def seed_then_poll(seconds):
            polls.append(seconds)
            if len(polls) == 1:
                store.seed(self.PAGE, "0a1b2c3d4e78", "request", "cloud/session_x", "Body marker: page-also\n")
            if len(polls) > WAIT_POLL_CAP:
                raise Ended()

        code, text = self.wait_as(named, ["--also", self.PAGE], sleep=seed_then_poll)
        self.assertEqual(code, 0, "mail wait --also <page> with no lease did not wake: %r %r" % (code, text))
        self.assertIn("0a1b2c3d4e78", text, "the wake line does not name the new page message")

    def test_send_takes_a_role_address_and_refuses_an_unknown_role(self):
        store = self.store()
        self.record_steps({"alpha": "doing"})
        sender = self.session("s", store)
        bare = self.machine("no-origin", store, session="cse_bare")
        self.assertEqual(self.send(sender, self.ROLE, "request", "to-role").returncode, 0)
        refused = self.send(sender, "repo/swlshiv-widgets/triag", "request", "typo")
        self.assertEqual(refused.returncode, 1, "a role that does not exist was accepted")
        self.assertIn("not sent: no role", combined(refused))
        # An address no session reads (page item 1415, option b, owner 15:50 CST Dec 27, 2026).
        for machine, to in ((sender, "triag"), (sender, "step-nope"), (sender, "cloud"), (sender, "cloud/cse_x"),
                            (sender, "cloud/session_x/more"), (sender, "pc/box-one"),
                            (sender, "pc/Box-One/swlshiv-widgets"), (sender, "clod/session_x"),
                            (sender, "repos/swlshiv-widgets/triage"), (sender, "page/phone"), (bare, "triage")):
            with self.subTest(to=to):
                before = store.tip()
                refused = self.send(machine, to, "request", "unread")
                self.assertEqual(refused.returncode, 1, "mail to %s, which no session reads, was accepted: %s"
                                 % (to, combined(refused)))
                self.assertIn("not sent: ", combined(refused), "the refusal of %s gives no reason" % to)
                self.assertEqual(store.tip(), before, "a refused send to %s moved the mail ref" % to)

    def test_send_accepts_each_address_a_session_reads(self):
        store = self.store()
        sender = self.session("s", store)
        for to in ("chat/label-1", "cloud/sess-b", "cloud/session_x", "pc/box-one/swlshiv-widgets",
                   "pc/box-one/swlshiv-widgets/S1", "repo/swlshiv-widgets", "repo/swlshiv-widgets/coordinator"):
            with self.subTest(to=to):
                sent = self.send(sender, to, "inform", "accepted")
                self.assert_sent_to(store, sent, to)
                self.assertNotIn("reader not checked", combined(sent), "%s needs no reader check line" % to)

    def test_a_short_name_sends_to_the_role_or_step_of_this_repo(self):
        store = self.store()
        self.record_steps({"alpha": "doing", "shut": "done"})
        sender = self.session("s", store)
        for name in ("triage", "coordinator", "consultant", "step-alpha", "step-shut"):
            with self.subTest(name=name):
                sent = self.send(sender, name, "request", "short")
                self.assert_sent_to(store, sent, "repo/swlshiv-widgets/" + name)
                self.assertNotIn("reader not checked", combined(sent), "%s was read, yet send says it was not" % name)
        with self.subTest(name="a step added on origin after the last fetch"):
            git(sender.checkout, ["fetch", "-q", "origin"], fixture_env(sender.home))
            self.record_steps({"late": "doing"})
            sent = self.send(sender, "step-late", "request", "late")
            self.assert_sent_to(store, sent, "repo/swlshiv-widgets/step-late")
            self.assertNotIn("reader not checked", combined(sent), "the late step was not read from origin")

    def test_send_says_reader_not_checked_when_it_cannot_judge(self):
        store = self.store()
        sender = self.session("s", store)
        gone = Path(self.case, "gone", "swlshiv", "widgets.git").as_uri()

        def check(cause, to, addr):
            with self.subTest(cause=cause):
                sent = self.send(sender, to, "inform", "unjudged")
                self.assert_sent_to(store, sent, addr)
                self.assertIn("reader not checked: ", combined(sent), "%s: send does not say so" % cause)

        self.record_steps({})
        check("a repo with no step files", "step-alpha", "repo/swlshiv-widgets/step-alpha")
        self.record_steps({"bad": "not json"})
        check("an unreadable step file", "step-bad", "repo/swlshiv-widgets/step-bad")
        for cause, addr in (("another repo's hat", "repo/acme-other/triage"), ("another repo", "repo/acme-other"),
                            ("another repo's step", "repo/acme-other/step-x")):
            check(cause, addr, addr)
        git(sender.checkout, ["remote", "set-url", "origin", gone], fixture_env(sender.home))
        check("a failed fetch of the record branch", "step-gamma", "repo/swlshiv-widgets/step-gamma")


class PageMailNotOwn(MailCase):
    """own_addrs is unchanged: a session with no --also never lists repo/<owner>-<repo> mail."""

    def test_plain_local_session_does_not_list_repo_page_mail(self):
        store = self.store()
        box = self.machine("pc", store, origin=ORIGIN)
        store.seed(PC_BASE + "/S1", "0a1b2c3d4e61", "request", PC_BASE + "/S2", "Body marker: own\n")
        store.seed(REPO_PAGE, "0a1b2c3d4e62", "inform", PC_BASE + "/S2", "Body marker: page\n")
        with mock.patch("socket.gethostname", return_value=PC_HOST):
            lines = turn(box, "S1")
        self.assertEqual(len(listed_with(lines, "0a1b2c3d4e61")), 1,
                         "control: session S1 does not list its own mail: %r" % lines)
        self.assertEqual(listed_with(lines, "0a1b2c3d4e62"), [],
                         "a plain local session with no --also lists repo page mail: %r" % lines)

    def test_cloud_session_does_not_list_repo_page_mail(self):
        store = self.store()
        box = self.machine("c", store, session="cse_C", origin=ORIGIN)
        store.seed("cloud/session_C", "0a1b2c3d4e63", "request", "cloud/session_A", "Body marker: own\n")
        store.seed(REPO_PAGE, "0a1b2c3d4e64", "inform", "cloud/session_A", "Body marker: page\n")
        lines = turn(box)
        self.assertEqual(len(listed_with(lines, "0a1b2c3d4e63")), 1,
                         "control: the cloud session does not list its own mail: %r" % lines)
        self.assertEqual(listed_with(lines, "0a1b2c3d4e64"), [],
                         "a cloud session with no --also lists repo page mail: %r" % lines)


class PageMailOverdue(MailCase):
    """A turn start names page mail to this repo that was already open at the session's previous turn start, and prints
    none of it."""

    def seed_at(self, store, mid, minutes, addr=REPO_PAGE, sender="page/phone"):
        store.seed(addr, mid, "answer", sender, "Body marker: %s\n" % mid, when=CLOCK - minutes * 60)

    def turn_at_clock(self, box):
        with at_clock(CLOCK):
            return turn(box)

    def assert_counts(self, lines, count, oldest):
        self.assertEqual(len(page_lines(lines)), 1,
                         "page mail open since the previous turn did not give one line with lease/triage: %r" % lines)
        self.assertEqual(lines, page_lines(lines), "a line besides the page mail line was printed: %r" % lines)
        self.assertRegex(lines[0], r"\b%d\b" % count, "the line does not count the second-sight messages alone")
        self.assertRegex(lines[0], r"\b%s\b" % oldest, "the line does not give the oldest age")

    def test_page_mail_still_open_at_the_next_turn_gives_one_line_with_count_and_oldest_age(self):
        store = self.store()
        box = self.machine("c", store, session="cse_C", origin=ORIGIN)
        self.seed_at(store, "0a1b2c3d4e81", 45)
        self.seed_at(store, "0a1b2c3d4e82", 5)
        self.seed_at(store, "0a1b2c3d4e84", 90, addr="repo/other-gadgets")  # another repo's
        self.seed_at(store, "0a1b2c3d4e85", 90, sender="pc/box/acme-widgets")  # not from the page
        first = self.turn_at_clock(box)
        self.assertEqual(first, [], "page mail seen for the first time printed a line: %r" % first)
        lines = self.turn_at_clock(box)  # the mailbox has not moved
        self.assert_counts(lines, 2, "45m")
        self.assertNotIn("30m", lines[0], "the line still names a limit")
        self.assertNotIn("over", lines[0].split(), "the line still says the mail is over a limit")
        self.assertNotIn("Body marker", lines[0], "the line prints the answer's text")
        self.assertNotIn("0a1b2c3d4e8", lines[0], "the line names a message to act on: %r" % lines[0])
        self.seed_at(store, "0a1b2c3d4e83", 120)  # new to this session, however old
        self.assert_counts(self.turn_at_clock(box), 2, "45m")  # the mailbox moved
        store.drop(REPO_PAGE, "0a1b2c3d4e81")  # taken
        self.assert_counts(self.turn_at_clock(box), 2, "2h")
        store.drop(REPO_PAGE, "0a1b2c3d4e82")
        store.drop(REPO_PAGE, "0a1b2c3d4e83")
        taken = self.turn_at_clock(box)
        self.assertEqual(taken, [], "taken page mail still gives a line: %r" % taken)

    def test_page_mail_whose_age_cannot_be_read_is_unknown(self):
        store = self.store()
        box = self.machine("c", store, session="cse_C", origin=ORIGIN)
        self.seed_at(store, "0a1b2c3d4e86", 1)
        with Starts(expire=("log",)):
            first = self.turn_at_clock(box)
        self.assertEqual(first, [], "page mail seen for the first time printed a line: %r" % first)
        lines = self.turn_at_clock(box)
        self.assertEqual(len(page_lines(lines)), 1, "page mail with no readable age gave no line: %r" % lines)
        self.assertIn("unknown", lines[0], "the line does not say the age is unknown")


# The four mail bound rows of hooks/limits.json, in the order a moved turn start runs its git calls (hooks/mail.py).
REMOTE_ROW, FETCH_ROW, GREP_ROW, LOG_ROW = "mail-remote-seconds", "mail-fetch-seconds", "mail-grep-seconds", "mail-log-seconds"
TURN_ROWS = (REMOTE_ROW, FETCH_ROW, GREP_ROW, LOG_ROW)


class TurnBound(MailCase):
    roomy_bounds = False

    def bound_row(self, row_id):
        """The value of row `row_id` in hooks/limits.json, read through hooks/limits.py. A missing row fails the case by
        name before limit() runs, so it never raises KeyError."""
        if row_id not in [row["id"] for row in limits.rows()]:
            self.fail("scope: hooks/limits.json has no %s row, so the bound is not read from a row" % row_id)
        return limits.limit(row_id)

    def seeded_receiver(self, store=None):
        store = self.store() if store is None else store
        store.seed("cloud/sess-b", "0a1b2c3d4e71", "request", "cloud/sess-a", "Body marker: bound\n")
        return self.machine("b", store, session="sess-b")

    def test_moved_turn_git_bounds_sum_to_their_rows(self):
        receiver = self.seeded_receiver()
        with Starts() as moved:
            lines = turn(receiver)
        self.assertTrue(listed_with(lines, "0a1b2c3d4e71"), "control: the moved turn does not list the message: %r" % lines)
        self.assertTrue(moved.git_starts(), "control: the moved turn started no git")
        self.assertEqual(len(moved.git_bounds()), 4, "control: the moved turn ran %d git calls, not the four of a moved turn: %r"
                         % (len(moved.git_bounds()), moved.calls))
        self.assertNotIn(None, moved.git_bounds(), "a git start in the turn has no timeout: %r" % moved.git_bounds())
        # The sum of the four rows (hooks/mail.py REMOTE_BOUND, FETCH_BOUND, GREP_BOUND, LOG_BOUND). A moved turn runs all four.
        want = sum(self.bound_row(row) for row in TURN_ROWS)
        total = sum(moved.git_bounds())
        self.assertEqual(total, want, "the moved turn's git timeouts %r sum to %s s, not the %s s of its four rows"
                         % (moved.git_bounds(), total, want))

    def test_hung_fetch_prints_mail_unknown_timeout(self):
        receiver = self.seeded_receiver()
        with Starts(expire=("fetch",)):
            lines = turn(receiver)
        self.assertIn(UNKNOWN + "timeout in fetch", lines,
                      "a hung fetch did not print 'mail unknown: timeout in fetch': %r" % lines)
        self.assertFalse(any("no mail" in line.lower() for line in lines),
                         "a hung fetch read as an empty mailbox: %r" % lines)

    def test_hung_push_during_take_prints_mail_unknown_timeout_in_push(self):
        receiver = self.seeded_receiver()
        with Starts(expire=("push",)) as taking:
            code, out, err = cli_in_process(receiver, "take", "0a1b2c3d4e71")
        self.assertTrue(taking.bounds_of("push"), "control: take made no git push, so the hung push never ran: %r"
                        % taking.calls)
        self.assertEqual(code, 1, "a hung push during take exited %d, not 1: %r" % (code, err))
        self.assertIn(UNKNOWN + "timeout in push", err.splitlines(),
                      "a hung push during take did not print 'mail unknown: timeout in push': %r" % err)

    def test_take_remote_read_gets_no_total_time_bound(self):
        receiver = self.seeded_receiver()
        with Starts() as taking:
            code, out, err = cli_in_process(receiver, "take", "0a1b2c3d4e71")
        self.assertEqual(code, 0, "control: take exited %d: %r" % (code, err))
        self.assertIn("taken 0a1b2c3d4e71", out, "control: take did not print taken: %r" % out)
        remote = taking.bounds_of("ls-remote")
        self.assertTrue(remote, "control: take made no ls-remote call, so its remote read is not measured")
        self.assertEqual(remote, [None] * len(remote), "take's ls-remote got timeouts %r, not none: a take is not a "
                         "prompt, so only the hang stop may end its git" % remote)

    # send, read and take are not prompts, so no total time ends their git. Each case runs against a 31 s remote read.
    def test_send_on_a_slow_remote_prints_sent_and_exits_0(self):
        store = self.store()
        self.seeded_receiver(store)
        sender = self.machine("a", store, session="sess-a")
        with Starts(slow_remote=SLOW_PAST_OLD) as sending:
            code, out, err = cli_in_process(sender, "send", "--to", "cloud/sess-b", "--kind", "request",
                                            "--body-file", self.body("slow-send"))
        remote = sending.bounds_of("ls-remote")
        self.assertTrue(remote, "control: send made no ls-remote call, so the slow remote was not hit: %r" % sending.calls)
        self.assertEqual(code, 0, "send on a %d s remote read exited %d, not 0: its ls-remote bound was %r: %r"
                         % (SLOW_PAST_OLD, code, remote, err))
        self.assertTrue(out.startswith("sent "), "send on a %d s remote read printed no 'sent <id>' line: %r"
                        % (SLOW_PAST_OLD, out))

    def test_read_on_a_slow_remote_shows_the_body(self):
        store = self.store()
        reader = self.seeded_receiver(store)
        with Starts(slow_remote=SLOW_PAST_OLD) as reading:
            code, out, err = cli_in_process(reader, "read", "0a1b2c3d4e71")
        remote = reading.bounds_of("ls-remote")
        self.assertTrue(remote, "control: read made no ls-remote call, so the slow remote was not hit: %r" % reading.calls)
        self.assertEqual(code, 0, "read on a %d s remote exited %d, not 0: its ls-remote bound was %r: %r"
                         % (SLOW_PAST_OLD, code, remote, err))
        self.assertIn("Body marker: bound", out, "read on a %d s remote did not show the body: %r" % (SLOW_PAST_OLD, out))

    def test_take_on_a_slow_remote_still_takes(self):
        receiver = self.seeded_receiver()
        with Starts(slow_remote=SLOW_PAST_OLD) as taking:
            code, out, err = cli_in_process(receiver, "take", "0a1b2c3d4e71")
        remote = taking.bounds_of("ls-remote")
        self.assertTrue(remote, "control: take made no ls-remote call, so the slow remote was not hit: %r" % taking.calls)
        self.assertEqual(code, 0, "take on a %d s remote exited %d, not 0: its ls-remote bound was %r: %r"
                         % (SLOW_PAST_OLD, code, remote, err))
        self.assertIn("taken 0a1b2c3d4e71", out, "take on a %d s remote did not print taken: %r" % (SLOW_PAST_OLD, out))

    def test_turn_start_remote_read_keeps_the_remote_row_bound(self):
        receiver = self.seeded_receiver()
        with Starts() as turning:
            lines = turn(receiver)
        self.assertTrue(listed_with(lines, "0a1b2c3d4e71"), "control: the turn does not list the message: %r" % lines)
        remote = turning.bounds_of("ls-remote")
        self.assertTrue(remote, "control: the turn made no ls-remote call, so its remote read is not measured")
        # The value of the REMOTE row (hooks/mail.py REMOTE_BOUND). The prompt waits on it.
        want = self.bound_row(REMOTE_ROW)
        self.assertEqual(remote, [want] * len(remote), "turn start's ls-remote got timeouts %r, not the %s s %s row"
                         % (remote, want, REMOTE_ROW))

    def test_turn_start_fetch_keeps_the_fetch_row_bound(self):
        receiver = self.seeded_receiver()
        with Starts() as turning:
            lines = turn(receiver)
        self.assertTrue(listed_with(lines, "0a1b2c3d4e71"), "control: the turn does not list the message: %r" % lines)
        fetch = turning.bounds_of("fetch")
        self.assertTrue(fetch, "control: the turn made no git fetch, so its fetch bound is not measured: %r" % turning.calls)
        # The value of the FETCH row (hooks/mail.py FETCH_BOUND). The prompt waits on it.
        want = self.bound_row(FETCH_ROW)
        self.assertEqual(fetch, [want] * len(fetch), "turn start's git fetch got timeouts %r, not the %s s %s row"
                         % (fetch, want, FETCH_ROW))

    def test_mail_read_with_no_id_lists_open_mail_on_a_31_second_git(self):
        # A read with no id runs the grep and the log of the open messages, and neither has a total time bound. A bound
        # under 31 s would fail the listing with "mail unknown", or list the message with "age unknown".
        receiver = self.seeded_receiver()
        with Starts():
            control_code, control_out, control_err = cli_in_process(receiver, "read")
        self.assertEqual(control_code, 0, "control: read with no id exited %d on a plain git: %r"
                         % (control_code, control_err))
        self.assertTrue(listed_with(control_out.splitlines(), "0a1b2c3d4e71"),
                        "control: a plain read with no id does not list the message: %r" % control_out)
        self.assertNotIn("age unknown", control_out, "control: a plain read with no id shows no age: %r" % control_out)
        with Starts(slow_git=SLOW_PAST_OLD) as reading:
            code, out, err = cli_in_process(receiver, "read")
        grep, log = reading.bounds_of("grep"), reading.bounds_of("log")
        self.assertEqual(code, 0, "read with no id on a %d s git exited %d, not 0; grep bounds %r, log bounds %r: %r"
                         % (SLOW_PAST_OLD, code, grep, log, err))
        self.assertTrue(grep, "control: read with no id made no git grep, so its grep bound is not measured: %r"
                        % reading.calls)
        self.assertTrue(listed_with(out.splitlines(), "0a1b2c3d4e71"),
                        "read with no id on a %d s git did not list the message: %r" % (SLOW_PAST_OLD, out))
        self.assertNotIn("age unknown", out, "read with no id on a %d s git listed the message with 'age unknown': "
                         "its log bounds were %r" % (SLOW_PAST_OLD, log))

    def test_open_messages_with_no_bound_raises_type_error(self):
        # open_messages takes its grep and log bounds from the caller (the contract at the top). A call that names neither
        # raises TypeError before any git runs. Head defaults both, so the call runs git with 5 s and 5 s instead.
        env = self.machine("a", self.store()).env
        addr, mid, tip = "cloud/sess-b", "0a1b2c3d4e71", "1" * 40
        calls = []

        def recording(args, env, cache=None, timeout=None, input_text=None):
            calls.append((args[0], timeout))
            if args[0] == "grep":
                return 0, "%s:mail/%s/%s.md:Msg %s from cloud/sess-a to %s kind request re - try 1\n" % (
                    tip, addr, mid, mid, addr), ""
            return 0, "@1800000000\nmail/%s/%s.md\n" % (addr, mid), ""

        try:
            found = MAIL_MODULE.open_messages(env, tip, [addr], run=recording)
        except TypeError as error:
            self.assertIn("bound", str(error), "open_messages with no bound raised a TypeError that does not name the bound: %s"
                          % error)
            self.assertEqual(calls, [], "open_messages with no bound ran git with timeouts %r before its TypeError" % calls)
        else:
            self.fail("open_messages with no bound returned %r after git ran with timeouts %r, not TypeError"
                      % (found, calls))
        # Control: a call that names both bounds lists the message, and each bound reaches its git run. The two bounds
        # differ (none, and the REMOTE row), so a call that ignores its caller shows as the wrong pair.
        calls.clear()
        named = MAIL_MODULE.open_messages(env, tip, [addr], run=recording, grep_bound=None,
                                          log_bound=MAIL_MODULE.REMOTE_BOUND)
        self.assertEqual([m["id"] for m in named], [mid], "control: a call that names both bounds did not list the message: %r"
                         % named)
        self.assertEqual(calls, [("grep", None), ("log", MAIL_MODULE.REMOTE_BOUND)],
                         "control: the named bounds did not reach git as grep then log: %r" % calls)

    def test_turn_start_grep_and_log_keep_their_row_bounds(self):
        receiver = self.seeded_receiver()
        with Starts() as turning:
            lines = turn(receiver)
        self.assertTrue(listed_with(lines, "0a1b2c3d4e71"), "control: the turn does not list the message: %r" % lines)
        grep, log = turning.bounds_of("grep"), turning.bounds_of("log")
        self.assertTrue(grep, "control: the turn made no git grep, so its grep bound is not measured: %r" % turning.calls)
        self.assertTrue(log, "control: the turn made no git log, so its log bound is not measured: %r" % turning.calls)
        # The values of the GREP and LOG rows (hooks/mail.py GREP_BOUND and LOG_BOUND). The prompt waits on both.
        want_grep, want_log = self.bound_row(GREP_ROW), self.bound_row(LOG_ROW)
        with self.subTest(git="grep"):
            self.assertEqual(grep, [want_grep] * len(grep), "turn start's git grep got timeouts %r, not the %s s %s row"
                             % (grep, want_grep, GREP_ROW))
        with self.subTest(git="log"):
            self.assertEqual(log, [want_log] * len(log), "turn start's git log got timeouts %r, not the %s s %s row"
                             % (log, want_log, LOG_ROW))

    def test_mail_bounds_are_read_through_limit_not_copied(self):
        # Distinct values, so a literal that happens to equal its row cannot pass. The module loads under a stub `limits`
        # whose rows hold 11, 12, 6 and 7: a constant still written as a literal keeps its literal and fails here.
        stub_values = {REMOTE_ROW: 11, FETCH_ROW: 12, GREP_ROW: 6, LOG_ROW: 7}
        read = []

        def limit(row_id, path=None):
            read.append(row_id)
            if row_id not in stub_values:
                raise KeyError(row_id)
            return stub_values[row_id]

        stub = types.ModuleType("limits")
        stub.limit = limit
        stub.rows = lambda path=None: [{"id": row_id, "value": value} for row_id, value in stub_values.items()]
        saved, sys.modules["limits"] = sys.modules.get("limits"), stub
        try:
            spec = importlib.util.spec_from_file_location("mail_from_rows", MAIL_HOOK)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            if saved is None:
                sys.modules.pop("limits", None)
            else:
                sys.modules["limits"] = saved
        self.assertEqual(sorted(set(read)), sorted(stub_values),
                         "scope: hooks/mail.py read %r through limit(), not the four bound rows" % sorted(set(read)))
        for name, row in (("REMOTE_BOUND", REMOTE_ROW), ("FETCH_BOUND", FETCH_ROW),
                          ("GREP_BOUND", GREP_ROW), ("LOG_BOUND", LOG_ROW)):
            with self.subTest(constant=name):
                self.assertEqual(getattr(module, name), stub_values[row],
                                 "hooks/mail.py %s is %r, not the stub row %s's %r: the constant is copied, not read"
                                 % (name, getattr(module, name), row, stub_values[row]))

    def silent_git(self, bounds):
        """A stand-in for mail.git: it records each timeout and answers an empty store, so the case runs no real git."""
        def recorded(args, env, cache=None, timeout=None, input_text=None):
            bounds.append(timeout)
            return 0, "", ""
        return recorded

    def assert_bound_is_required(self, name, bounded, unbound):
        """`bounded()` passes its bound to git: the control. `unbound()` with no bound raises a TypeError that names the bound."""
        bounds = []
        with mock.patch.object(MAIL_MODULE, "git", self.silent_git(bounds)):
            self.assertIsNone(bounded(), "control: %s with an explicit bound did not return None on an empty store" % name)
            self.assertEqual(bounds, [MAIL_MODULE.REMOTE_BOUND],
                             "control: %s's explicit bound did not reach git: %r" % (name, bounds))
            try:
                result = unbound()
            except TypeError as error:
                self.assertIn("bound", str(error), "%s with no bound raised a TypeError that does not name the bound: %s"
                              % (name, error))
                return
        self.fail("%s with no bound returned %r after git ran with timeouts %r, not TypeError" % (name, result, bounds))

    def test_remote_tip_with_no_bound_raises_type_error(self):
        env = self.machine("a", self.store()).env
        self.assert_bound_is_required("remote_tip(env)",
                                      lambda: MAIL_MODULE.remote_tip(env, bound=MAIL_MODULE.REMOTE_BOUND),
                                      lambda: MAIL_MODULE.remote_tip(env))

    def test_sync_with_no_bound_raises_type_error(self):
        env = self.machine("a", self.store()).env
        self.assert_bound_is_required("sync(env)",
                                      lambda: MAIL_MODULE.sync(env, remote_bound=MAIL_MODULE.REMOTE_BOUND),
                                      lambda: MAIL_MODULE.sync(env))


class HangStop(MailCase):
    """A git call with no bound of its own has no total time limit: the hang stop ends it (decision hang-stop)."""

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_read_on_a_silent_git_reports_a_hang(self):
        # A real subprocess and no Starts: a patched subprocess.run turns the hang stop off.
        receiver = self.machine("b", self.store(), session="sess-b", stub=True)
        receiver.stub_actions({"ls-remote": {"kind": "silent"}})
        read = run_cli(receiver, "read", env_extra={"VERDICT_HANG_SECONDS": "2"})
        self.assert_stub_intercepted(receiver, "ls-remote", "no git call was silent")
        self.assertEqual(read.returncode, 1, "a read on a silent git exited %d, not 1: %r"
                         % (read.returncode, combined(read)))
        unknown = [line for line in read.stderr.splitlines() if line.startswith(UNKNOWN)]
        self.assertTrue(unknown and "hang" in unknown[0],
                        "a read on a silent git was not ended by the hang stop: its stderr was %r" % read.stderr)

    def test_git_with_no_bound_makes_three_temp_files(self):
        # The cost of the hang stop (rule outcomes-mechanize-rules): the files one git start writes, which the turn
        # start never pays since each of its calls names a bound.
        env = self.machine("a", self.store()).env
        made = []
        real = tempfile.TemporaryFile

        def counting(*args, **kwargs):
            made.append(args)
            return real(*args, **kwargs)

        with mock.patch.object(tempfile, "TemporaryFile", counting):
            code, out, err = MAIL_MODULE.git(["--version"], env)
        self.assertEqual(code, 0, "control: git --version exited %d: %r" % (code, err))
        self.assertEqual(len(made), 3, "one git call with no bound made %d temp files, not the hang stop's 3" % len(made))


GH_SKIP = ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]  # the options a Windows start adds with gh
GH_PATH = r"C:\Program Files\GitHub CLI\gh.exe"


def started_argvs(route, windows, gh_found):
    """The argv each start makes when `route` runs `ls-remote`, with the platform flag and gh's presence set. Nothing runs:
    git starts through _nowindow.run, which records and returns."""
    started = []

    def through_seam(argv, *rest, **kwargs):
        started.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, "", "")

    real_which = shutil.which

    def which(name, *rest, **kwargs):
        if name == "gh":
            return GH_PATH if gh_found else None
        return real_which(name, *rest, **kwargs)

    env = {"PATH": os.environ.get("PATH", "")}
    with mock.patch.object(MAIL_MODULE, "WINDOWS", windows), \
            mock.patch.object(MAIL_MODULE._nowindow, "run", through_seam), \
            mock.patch("shutil.which", which):
        route(["ls-remote", "file:///nowhere", MAIL_MODULE.REF], env)
    return started


def skip_at(argv):
    """Where the two credential options sit in argv, or -1 when they are not there."""
    for at in range(len(argv) - len(GH_SKIP) + 1):
        if argv[at:at + len(GH_SKIP)] == GH_SKIP:
            return at
    return -1


def credential_args(argv):
    """The argv items that name a credential helper, in order: none when a start adds no credential option."""
    return [arg for arg in argv if "credential" in arg]


class CredentialHelperSkip(unittest.TestCase):
    """On Windows with gh found, git() skips the failing `manager` credential helper with two options
    before the git args, and nothing else changes. Elsewhere, or without gh, it adds no credential option."""

    def assert_skips_the_manager_helper(self, route, name):
        control = started_argvs(route, windows=False, gh_found=False)
        self.assertEqual(len(control), 1, "control: %s off Windows started %d git runs, not one: %r" % (name, len(control), control))
        started = started_argvs(route, windows=True, gh_found=True)
        self.assertEqual(len(started), 1, "control: %s on Windows with gh started %d git runs, not one: %r"
                         % (name, len(started), started))
        argv = started[0]
        at = skip_at(argv)
        self.assertNotEqual(at, -1, "%s on Windows with gh found did not skip the manager credential helper: its git argv is %r"
                            % (name, argv))
        self.assertLessEqual(at + len(GH_SKIP), argv.index("ls-remote"),
                             "%s put the credential options after the git subcommand: %r" % (name, argv))
        self.assertEqual(argv[:at] + argv[at + len(GH_SKIP):], control[0],
                         "%s on Windows with gh changed more than the credential options: %r against %r" % (name, argv, control[0]))

    def test_git_on_windows_with_gh_skips_the_manager_helper(self):
        self.assert_skips_the_manager_helper(MAIL_MODULE.git, "git")

    def test_git_on_windows_without_gh_adds_no_credential_option(self):
        started = started_argvs(MAIL_MODULE.git, windows=True, gh_found=False)
        self.assertEqual(len(started), 1, "control: git on Windows without gh started %d git runs, not one: %r"
                         % (len(started), started))
        self.assertEqual(credential_args(started[0]), [], "git on Windows without gh added a credential option: %r" % started[0])

    def test_no_credential_option_off_windows_even_with_gh(self):
        started = started_argvs(MAIL_MODULE.git, windows=False, gh_found=True)
        self.assertEqual(len(started), 1, "control: git off Windows started %d git runs, not one: %r"
                         % (len(started), started))
        self.assertEqual(credential_args(started[0]), [],
                         "git off Windows added a credential option with gh found: %r" % started[0])


class LocalTimeMailLines(MailCase):
    def hook_stdout(self, **patch_kwargs):
        import local_time  # hooks/local_time.py: the caller of mail.turn_start_lines
        import mail as mail_module
        raw = json.dumps({"session_id": "sess-b", "cwd": self.case}).encode("utf-8")
        out, escaped = io.StringIO(), None
        with mock.patch.object(mail_module, "turn_start_lines", **patch_kwargs), contextlib.redirect_stdout(out):
            try:
                local_time.mail_lines(raw)
            except Exception as error:  # reported by the assert below, so the cause reads as the assert
                escaped = error
        return out.getvalue().splitlines(), escaped

    def test_control_prints_the_lines_the_mail_module_returns(self):
        lines, escaped = self.hook_stdout(return_value=["mail: control-line"])
        self.assertIsNone(escaped, "control: mail_lines raised on a healthy mail module: %r" % escaped)
        self.assertEqual(lines, ["mail: control-line"], "control: mail_lines did not print the module's lines")

    def test_mail_module_error_prints_mail_unknown_line_on_stdout(self):
        lines, escaped = self.hook_stdout(side_effect=RuntimeError("boom"))
        self.assertIsNone(escaped, "mail_lines let the mail module's error out instead of printing a line: %r" % escaped)
        self.assertIn(UNKNOWN + "boom", lines, "stdout has no 'mail unknown: <reason>' line: %r" % lines)


class ReadShowFails(MailCase):
    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_read_with_git_show_failing_prints_mail_unknown_not_no_open_message(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e81", "request", "cloud/sess-a", "Body marker: show\n")
        reader = self.machine("b", store, session="sess-b", stub=True)
        ok = run_cli(reader, "read", "0a1b2c3d4e81")
        self.assertEqual(ok.returncode, 0, "control: a healthy mail read exited %d: %s" % (ok.returncode, combined(ok)))
        self.assertIn("Body marker: show", ok.stdout, "control: a healthy mail read did not show the body")
        absent = run_cli(reader, "read", "0a1b2c3d4e82")
        self.assertIn("no open message 0a1b2c3d4e82", combined(absent), "control: an absent id did not say no open message")
        reader.stub_actions({"show": {"kind": "fail", "stderr": "fatal: bad object 0a1b2c3d4e81"}})
        broken = run_cli(reader, "read", "0a1b2c3d4e81")
        self.assertIn(UNKNOWN, combined(broken), "mail read with git show failing did not print 'mail unknown:': %r"
                      % combined(broken))
        self.assertNotIn("no open message", combined(broken), "mail read with git show failing read as no open message: %r"
                         % combined(broken))


class PushRefusedRetry(MailCase):
    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_push_refused_by_an_interloper_lands_on_try_two(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e95", "request", "cloud/sess-x", "Body marker: base\n")
        interloper = self.machine("c", store, session="sess-c")
        trace = os.path.join(self.case, "trace2.jsonl")
        sender = self.machine("b", store, session="sess-b", trace=trace, stub=True)
        record = os.path.join(self.case, "interloper.json")
        sender.stub_actions({"push": {
            "kind": "before", "once": os.path.join(self.case, "once.marker"), "record": record, "env": interloper.env,
            "argv": [sys.executable, MAIL_CLI, "send", "--to", "cloud/sess-b", "--kind", "inform",
                     "--body-file", self.body("interloper")]}})
        sent = self.send(sender, "cloud/sess-b", "request", "push-race-sender")
        with open(record, encoding="utf-8") as handle:
            landed_first = json.load(handle)
        self.assertEqual(landed_first["code"], 0, "control: the interloper's send did not land: %r" % landed_first["out"])
        self.assertEqual(sent.returncode, 0, "the send that lost the push race exited %d: %s"
                         % (sent.returncode, combined(sent)))
        self.assertEqual(push_count(trace), 2, "the send made %d pushes, expected 2 (one refused, one landed)"
                         % push_count(trace))
        landed = [path for path in store.files("mail/cloud/sess-b/") if "push-race-sender" in store.read(path)]
        self.assertEqual(len(landed), 1, "the send's message did not land once on the store: %r" % landed)
        header = store.read(landed[0]).splitlines()[0]
        self.assertEqual(header.split()[-2:], ["try", "2"], "the message did not land on try 2: %r" % header)


def write_hook(path, body):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("#!/bin/sh\n" + body)
    os.chmod(path, 0o755)


class RefRaceRetried(MailCase):
    """Another writer moves the mail ref while this command holds its old value, so git answers "cannot lock ref".
    Both races are real git, not a printed text: the store's own ref update fails, or the cache's does."""

    def seeded(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4ea1", "request", "cloud/sess-x", "Body marker: base\n")
        return store

    def lose_the_push(self, store):
        """The store's pre-receive hook moves the ref once, after the push read it and before the push updates it."""
        other = git(store.path, ["commit-tree", "%s^{tree}" % store.tip(), "-p", store.tip(), "-m", "other writer"],
                    store.env).strip()
        ran = os.path.join(self.case, "push-raced")
        marker = ran.replace("\\", "/")
        write_hook(os.path.join(store.path, "hooks", "pre-receive"),
                   "cat >/dev/null\n[ -e '%s' ] && exit 0\n: > '%s'\n"
                   "env -u GIT_QUARANTINE_PATH git update-ref %s %s\n" % (marker, marker, REFUSED, other))
        return ran

    def lose_the_fetch(self, store, machine):
        """A second fetch into the machine's one cache lands while this command's fetch is downloading, as when two
        sessions of one machine read at once. The cache is filled first, so it holds an old value to lose."""
        filled = run_cli(machine, "read", "--addr", "cloud/sess-b")
        self.assertEqual(filled.returncode, 0, "control: the cache was not filled: %r" % combined(filled))
        store.seed("cloud/sess-b", "0a1b2c3d4ea2", "inform", "cloud/sess-x", "Body marker: moved\n")
        ran = os.path.join(self.case, "fetch-raced")
        hook = os.path.join(self.case, "pack-hook")
        write_hook(hook, "if [ ! -e '%s' ]; then\n: > '%s'\n"
                   "env -u GIT_DIR git --git-dir='%s' fetch -q '%s' '+%s:%s' >&2\nfi\nexec \"$@\"\n"
                   % (ran.replace("\\", "/"), ran.replace("\\", "/"), machine.cache.replace("\\", "/"), store.url,
                      REFUSED, REFUSED))
        config = os.path.join(self.case, "race.gitconfig")
        with open(config, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("[uploadpack]\n\tpackObjectsHook = %s\n" % hook.replace("\\", "/"))
        machine.env["GIT_CONFIG_GLOBAL"] = config  # git reads this hook key only from protected config
        return ran

    def assert_sent_once(self, store, sent, ran):
        self.assertTrue(os.path.exists(ran), "control: the other writer never ran: %r" % combined(sent))
        self.assertEqual(sent.returncode, 0, "the send that lost the ref race exited %d: %s"
                         % (sent.returncode, combined(sent)))
        landed = [path for path in store.files("mail/cloud/sess-r/")]
        self.assertEqual(len(landed), 1, "the send's message did not land once: %r" % landed)
        self.assertIn("sent %s " % message_id(landed[0]), sent.stdout, "the landed id is not the printed one")

    def assert_taken(self, store, taken, ran):
        mid = "0a1b2c3d4ea1"
        self.assertTrue(os.path.exists(ran), "control: the other writer never ran: %r" % combined(taken))
        self.assertEqual(taken.returncode, 0, "the take that lost the ref race exited %d: %s"
                         % (taken.returncode, combined(taken)))
        self.assertIn("taken %s" % mid, taken.stdout)
        self.assertIn("done/cloud/sess-b/%s.md" % mid, store.files("done/"), "the taken message is not under done/")

    def test_send_whose_push_loses_the_ref_lock_is_retried(self):
        store = self.seeded()
        sender = self.machine("a", store, session="sess-a")
        ran = self.lose_the_push(store)
        self.assert_sent_once(store, self.send(sender, "cloud/sess-r", "request", "push-lock"), ran)

    def test_take_whose_push_loses_the_ref_lock_is_retried(self):
        store = self.seeded()
        taker = self.machine("b", store, session="sess-b")
        ran = self.lose_the_push(store)
        self.assert_taken(store, run_cli(taker, "take", "0a1b2c3d4ea1"), ran)

    def test_send_whose_fetch_loses_the_cache_ref_lock_is_retried(self):
        store = self.seeded()
        sender = self.machine("a", store, session="sess-a")
        ran = self.lose_the_fetch(store, sender)
        self.assert_sent_once(store, self.send(sender, "cloud/sess-r", "request", "fetch-lock"), ran)

    def test_take_whose_fetch_loses_the_cache_ref_lock_is_retried(self):
        store = self.seeded()
        taker = self.machine("b", store, session="sess-b")
        ran = self.lose_the_fetch(store, taker)
        self.assert_taken(store, run_cli(taker, "take", "0a1b2c3d4ea1"), ran)


class TakeBothFromOneTip(MailCase):
    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_two_takers_from_one_tip_one_takes_and_the_other_is_taken_by_another(self):
        store = self.store()
        mid = "0a1b2c3d4e96"
        store.seed("cloud/sess-b", mid, "request", "cloud/sess-a", "Body marker: both-takers\n")
        first = self.machine("a", store, session="sess-b", identity=OTHER_IDENTITY)
        second = self.machine("b", store, session="sess-b", stub=True)
        record = os.path.join(self.case, "first-taker.json")
        second.stub_actions({"push": {
            "kind": "before", "once": os.path.join(self.case, "once.marker"), "record": record, "env": first.env,
            "argv": [sys.executable, MAIL_CLI, "take", mid]}})
        lost = run_cli(second, "take", mid)
        with open(record, encoding="utf-8") as handle:
            won = json.load(handle)
        self.assertEqual(won["code"], 0, "control: the first taker did not take: %r" % won["out"])
        self.assertIn("taken %s" % mid, won["out"], "control: the first taker did not print taken: %r" % won["out"])
        self.assertNotEqual(lost.returncode, 0, "the second taker exited 0 after the first one took: %r" % combined(lost))
        self.assertIn("taken by another", combined(lost), "the second taker did not say taken by another: %r"
                      % combined(lost))
        self.assertNotIn("taken %s" % mid, combined(lost), "both takers printed taken: %r" % combined(lost))
        self.assertEqual(len(store.files("done/cloud/sess-b/")), 1, "the take race left %r done files, expected one"
                         % store.files("done/cloud/sess-b/"))


class PromptEnv(MailCase):
    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_every_git_start_sets_no_prompt_and_no_credential_prompt(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e97", "request", "cloud/sess-a", "Body marker: prompt\n")
        log = os.path.join(self.case, "git-starts.jsonl")
        receiver = self.machine("b", store, session="sess-b", stub=True, prompt_env=False)
        receiver.stub_actions({}, log=log)
        turn(receiver)
        sent = self.send(receiver, "cloud/sess-a", "reply", "prompt-reply", re_id="0a1b2c3d4e97")
        self.assertEqual(sent.returncode, 0, "control: the reply exited %d: %s" % (sent.returncode, combined(sent)))
        starts = [json.loads(line) for line in read_lines(log)]
        self.assertTrue(starts, "control: no git start was logged")
        self.assertEqual([s["sub"] for s in starts if s["env"].get("GIT_TERMINAL_PROMPT") != "0"], [],
                         "git starts ran without GIT_TERMINAL_PROMPT=0")
        self.assertEqual([s["sub"] for s in starts if s["env"].get("GCM_INTERACTIVE") != "never"], [],
                         "git starts ran without GCM_INTERACTIVE=never")


class LocalSessionRead(MailCase):
    def test_read_without_addr_lists_the_local_sessions_own_folder(self):
        store = self.store()
        box = self.machine("pc", store, origin=ORIGIN)
        box.env["CLAUDE_CODE_SESSION_ID"] = "sessA"
        mid = "0a1b2c3d4e98"
        store.seed(PC_BASE + "/sessA", mid, "request", PC_BASE + "/sessB", "Body marker: local-read\n")
        self.assertEqual(len(store.files("mail/" + PC_BASE + "/sessA/")), 1,
                         "control: the message did not land in the session folder")
        named = cli_in_process(box, "read", "--addr", PC_BASE + "/sessA")
        self.assertIn(mid, named[1], "control: mail read --addr does not list the session folder's message: %r"
                      % named[1])
        code, out, err = cli_in_process(box, "read")
        self.assertEqual(code, 0, "mail read with no --addr exited %d: %r" % (code, err))
        self.assertIn(mid, out, "mail read with no --addr did not list the open message in the local session's "
                      "own folder: %r" % out)


class TakeSameSecond(MailCase):
    def test_two_caches_taking_one_message_in_one_second_print_taken_once(self):
        store = self.store()
        mid = "0a1b2c3d4e61"
        store.seed("cloud/sess-b", mid, "request", "cloud/sess-a", "Body marker: same-second\n")
        first = self.machine("t1", store, session="sess-b")
        second = self.machine("t2", store, session="sess-b")
        first.env.update(SAME_SECOND)
        second.env.update(SAME_SECOND)
        self.assertEqual(len(store.files("mail/cloud/sess-b/")), 1, "control: the message did not land")
        cli = cli_module()
        results, interleaved = {}, []
        real_push = cli.mail.push

        def take_as(name, machine):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cli.take(machine.env, ["cloud/sess-b"], mid)
            results[name] = (code, out.getvalue(), err.getvalue())

        def push_after_the_second_take(env, commit):
            # The second taker syncs and pushes between the first taker's build and its push, so both build on one tip.
            if env is first.env and not interleaved:
                interleaved.append(True)
                take_as("second", second)
            return real_push(env, commit)

        with mock.patch.object(cli, "stamp", return_value=PINNED_STAMP), \
                mock.patch.object(cli.mail, "push", new=push_after_the_second_take):
            take_as("first", first)
        self.assertTrue(interleaved, "control: the second taker never ran inside the first taker's take: %r" % results)
        printed = [name for name in ("first", "second") if "taken %s" % mid in results[name][1].splitlines()]
        self.assertEqual(len(printed), 1, "two takers of one message in one second both printed taken: %r" % results)
        self.assertEqual(len(store.files("done/cloud/sess-b/")), 1, "the take race left %r done files, expected one"
                         % store.files("done/cloud/sess-b/"))


class SshBatchDefault(MailCase):
    def git_ssh_command(self, extra=None):
        """The GIT_SSH_COMMAND that one git start of the hook carries, read from the env it is started with."""
        env = fixture_env(self.case, extra)
        done = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(MAIL_MODULE._nowindow, "run", return_value=done) as run:
            MAIL_MODULE.git(["ls-remote", self.case, REFUSED], env)
        return run.call_args.kwargs["env"].get("GIT_SSH_COMMAND")

    def test_default_ssh_command_runs_in_batch_mode(self):
        command = self.git_ssh_command()
        self.assertIn("BatchMode=yes", command or "", "the default ssh command is not batch mode: %r" % command)

    def test_default_ssh_command_bounds_the_connect_time(self):
        command = self.git_ssh_command()
        self.assertIn("ConnectTimeout=3", command or "", "the default ssh command has no 3 s connect bound: %r"
                      % command)

    def test_caller_set_ssh_command_is_kept(self):
        command = self.git_ssh_command({"GIT_SSH_COMMAND": "my-ssh -i key"})
        self.assertEqual(command, "my-ssh -i key", "git's ssh command was replaced although the caller set one: %r"
                         % command)


class MacNotHeld(MailCase):
    """No platform is held by default (step mail-mac-unhold)."""

    def test_no_platform_is_held(self):
        self.assertEqual(MAIL_MODULE.HELD_PLATFORMS, (), "a platform is held by default: %r" % (MAIL_MODULE.HELD_PLATFORMS,))

    def test_mac_turn_start_lists_the_message_with_no_hold_off(self):
        store = self.store()
        mid = "0a1b2c3d4ebb"
        store.seed("cloud/sess-b", mid, "request", "cloud/sess-a", "Body marker: mac-open\n")
        reader = self.machine("b", store, session="sess-b")
        reader.env.pop("MAILBOX_HOLD_OFF")
        with mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
            lines = turn(reader)
        self.assertEqual(len(listed_with(lines, mid)), 1, "a Mac turn start is still held: %r" % lines)


class MacHold(MailCase):
    """Step mail-mac-unhold: the hold mechanism for a platform in HELD_PLATFORMS. The cases below patch the tuple to
    ("darwin",) and prove the turn-start line and the `mail` command are both held there, and that MAILBOX_HOLD_OFF=1 lifts
    the hold. The default tuple is empty; `MacNotHeld` pins that."""

    def setUp(self):
        super().setUp()
        for module in (MAIL_MODULE, cli_module().mail):  # bin/mail holds its own copy of hooks/mail.py
            patch = mock.patch.object(module, "HELD_PLATFORMS", ("darwin",))
            patch.start()
            self.addCleanup(patch.stop)

    def seeded_reader(self, hold_off=False):
        store = self.store()
        mid = "0a1b2c3d4eaa"
        store.seed("cloud/sess-b", mid, "request", "cloud/sess-a", "Body marker: mac-hold\n")
        reader = self.machine("b", store, session="sess-b")
        if hold_off:
            reader.env["MAILBOX_HOLD_OFF"] = "1"
        else:
            reader.env.pop("MAILBOX_HOLD_OFF")
        return mid, store, reader

    def test_linux_turn_start_lists_the_message(self):
        mid, _, reader = self.seeded_reader()
        with mock.patch.object(MAIL_MODULE.sys, "platform", "linux"):
            lines = turn(reader)
        self.assertEqual(len(listed_with(lines, mid)), 1, "control: a Linux turn does not list the message: %r" % lines)

    def test_mac_turn_start_prints_nothing_for_an_open_message(self):
        mid, _, reader = self.seeded_reader()
        with mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
            lines = turn(reader)
        self.assertEqual(lines, [], "a Mac turn start read the mailbox before its check passed: %r" % lines)

    def test_mac_turn_start_lists_the_message_with_the_hold_off(self):
        mid, _, reader = self.seeded_reader(hold_off=True)
        with mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
            lines = turn(reader)
        self.assertEqual(len(listed_with(lines, mid)), 1, "MAILBOX_HOLD_OFF=1 on a Mac did not lift the hold: %r" % lines)

    def test_mac_send_is_refused_and_stores_nothing(self):
        mid, store, reader = self.seeded_reader()
        tip = store.tip()
        with mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
            code, out, err = cli_in_process(reader, "send", "--to", "cloud/sess-a", "--kind", "inform",
                                            "--body-file", self.body("held-send"))
        self.assertEqual(code, 2, "a held Mac send exited %r, not 2: %r %r" % (code, out, err))
        self.assertIn("held", err, "the refusal does not say the mailbox is held: %r" % err)
        self.assertNotIn("sent", out, "a held Mac send printed sent: %r" % out)
        self.assertEqual(store.tip(), tip, "a held Mac send moved the mail ref")

    def test_mac_read_is_refused(self):
        mid, _, reader = self.seeded_reader()
        with mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
            code, out, err = cli_in_process(reader, "read", "--addr", "cloud/sess-b")
        self.assertEqual(code, 2, "a held Mac read exited %r, not 2: %r %r" % (code, out, err))
        self.assertNotIn(mid, out, "a held Mac read listed the message: %r" % out)
        self.assertIn("held", err, "the held read printed no refusal: %r" % err)
        self.assertNotIn("MAILBOX_HOLD_OFF", err, "the held refusal names the variable that lifts the hold: %r" % err)

    def test_only_one_lifts_the_hold(self):
        for value in ("0", "false", ""):
            with self.subTest(value=value), mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
                self.assertTrue(MAIL_MODULE.held({"MAILBOX_HOLD_OFF": value}), "MAILBOX_HOLD_OFF=%r lifted the hold" % value)
        with mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
            self.assertFalse(MAIL_MODULE.held({"MAILBOX_HOLD_OFF": "1"}), "MAILBOX_HOLD_OFF=1 did not lift the hold")

    def test_mac_send_runs_with_the_hold_off(self):
        mid, store, reader = self.seeded_reader(hold_off=True)
        tip = store.tip()
        with mock.patch.object(MAIL_MODULE.sys, "platform", "darwin"):
            code, out, err = cli_in_process(reader, "send", "--to", "cloud/sess-a", "--kind", "inform",
                                            "--body-file", self.body("open-send"))
        self.assertEqual(code, 0, "the Mac check send exited %r with the hold off: %r %r" % (code, out, err))
        self.assertNotEqual(store.tip(), tip, "the Mac check send stored nothing")


class AgeUnknown(MailCase):
    def healthy_line(self, store, mid):
        """The turn-start line of a machine whose git log works, so each failing case has a line to compare."""
        lines = listed_with(turn(self.machine("c", store, session="sess-b")), mid)
        self.assertEqual(len(lines), 1, "control: a healthy turn does not list the message: %r" % lines)
        self.assertNotIn("age unknown", lines[0], "control: a healthy turn says age unknown: %r" % lines[0])
        return lines[0]

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_failing_git_log_still_lists_the_message_as_age_unknown(self):
        store = self.store()
        mid = "0a1b2c3d4e99"
        store.seed("cloud/sess-b", mid, "request", "cloud/sess-a", "Body marker: age-fail\n")
        self.healthy_line(store, mid)
        reader = self.machine("b", store, session="sess-b", stub=True)
        reader.stub_actions({"log": {"kind": "fail", "stderr": "fatal: bad revision"}})
        lines = turn(reader)
        listed = listed_with(lines, mid)
        self.assertEqual(len(listed), 1, "a failing git log hid the message from the turn start: %r" % lines)
        self.assertIn("age unknown", listed[0], "a failing git log did not print age unknown: %r" % listed[0])

    def test_timed_out_git_log_still_lists_the_message_as_age_unknown(self):
        store = self.store()
        mid = "0a1b2c3d4e9a"
        store.seed("cloud/sess-b", mid, "request", "cloud/sess-a", "Body marker: age-timeout\n")
        self.healthy_line(store, mid)
        reader = self.machine("b", store, session="sess-b")
        with Starts(expire=("log",)):
            lines = turn(reader)
        listed = listed_with(lines, mid)
        self.assertEqual(len(listed), 1, "a timed-out git log hid the message from the turn start: %r" % lines)
        self.assertIn("age unknown", listed[0], "a timed-out git log did not print age unknown: %r" % listed[0])


class IndexUpdateDropped(MailCase):
    """A git helper drops the update-index stdin and does nothing, exiting 0. The tree write-tree then builds is the
    parent's, so the send must not report success. Stub action: drop, on update-index."""

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_dropped_index_update_on_a_seeded_store_is_not_sent_and_keeps_the_tip(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e51", "request", "cloud/sess-x", "Body marker: base\n")
        sender = self.machine("a", store, session="sess-a", stub=True)
        control = self.send(sender, "cloud/sess-b", "request", "dropped-control")
        self.assertEqual(control.returncode, 0, "control: a healthy send exited %d: %s"
                         % (control.returncode, combined(control)))
        before = store.tip()
        sender.stub_actions({"update-index": {"kind": "drop"}})
        sent = self.send(sender, "cloud/sess-b", "request", "dropped-send")
        self.assert_stub_intercepted(sender)
        self.assert_send_is_honest(sent, store, "cloud/sess-b", before)

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_dropped_index_update_on_an_empty_store_is_not_sent_and_creates_no_ref(self):
        store = self.store()
        self.assertIsNone(store.tip(), "control: the store should start with no mail ref")
        sender = self.machine("a", store, session="sess-a", stub=True)
        sender.stub_actions({"update-index": {"kind": "drop"}})
        sent = self.send(sender, "cloud/sess-b", "request", "dropped-empty")
        self.assert_stub_intercepted(sender)
        self.assert_send_is_honest(sent, store, "cloud/sess-b", None)


class CrlfIndexLines(MailCase):
    """update-index reads each index line with a CR before its LF, as a text-mode pipe on Windows writes it. Git keeps
    that CR in the path. Stub action: crlf, on update-index --index-info."""

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_crlf_index_lines_never_push_a_path_with_a_cr(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e61", "request", "cloud/sess-x", "Body marker: base\n")
        sender = self.machine("a", store, session="sess-a", stub=True)
        control = self.send(sender, "cloud/sess-b", "request", "crlf-control")
        self.assertEqual(control.returncode, 0, "control: a healthy send exited %d: %s"
                         % (control.returncode, combined(control)))
        before = store.tip()
        sender.stub_actions({"update-index": {"kind": "crlf"}})
        sent = self.send(sender, "cloud/sess-b", "request", "crlf-send")
        self.assert_stub_intercepted(sender)
        self.assert_send_is_honest(sent, store, "cloud/sess-b", before)


class ReadBackFromTip(MailCase):
    """A good send, read back from the pushed tip: mail/<to>/<id>.md holds the body file's bytes, and no path or
    content in the tip's tree holds a CR. Linux writes LF, so this case holds on any correct send; it guards the
    read-back, and the CR defects are simulated in CrlfIndexLines and IndexUpdateDropped."""

    def send_and_read_back(self, store, sender, marker):
        body_path = self.body(marker)
        sent = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", body_path)
        self.assertEqual(sent.returncode, 0, "a good send exited %d: %s" % (sent.returncode, combined(sent)))
        self.assertTrue(sent.stdout.startswith("sent "), "a good send printed no 'sent <id>' line: %r" % combined(sent))
        path = "mail/cloud/sess-b/%s.md" % sent.stdout.split()[1]
        tree = store.files(raw=True)
        self.assertIn(path, tree, "the pushed tip's tree holds no %s" % path)
        cr = [entry for entry in tree if "\r" in entry]
        self.assertEqual(cr, [], "the pushed tip's tree holds a path with a CR in it: %r" % cr)
        with open(body_path, "rb") as handle:
            body = handle.read()
        content = store.read(path, raw=True)
        self.assertNotIn(b"\r", content, "the pushed message holds a CR: %r" % content)
        self.assertIn(b"\n\n", content, "the pushed message has no body after its header: %r" % content)
        self.assertEqual(content.split(b"\n\n", 1)[1], body,
                         "the pushed body is not the body file's bytes: %r" % content)

    def test_good_send_into_an_empty_store_reads_back_its_body_bytes(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        self.send_and_read_back(store, sender, "read-back-empty")

    def test_good_send_into_a_store_with_mail_reads_back_its_body_bytes(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e71", "request", "cloud/sess-x", "Body marker: base\n")
        sender = self.machine("a", store, session="sess-a")
        self.send_and_read_back(store, sender, "read-back-full")


class TakeRemovalDropped(MailCase):
    """A take whose index update keeps the add line and drops the removal line. The take read-back must see the message
    still on the tip, so the take prints no "taken" line and fails. Stub action: drop-removal, on update-index."""

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_take_whose_removal_line_is_dropped_prints_no_taken_and_keeps_the_message_open(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e83", "request", "cloud/sess-x", "Body marker: take-control\n")
        store.seed("cloud/sess-b", "0a1b2c3d4e84", "request", "cloud/sess-x", "Body marker: take-dropped\n")
        taker = self.machine("b", store, session="sess-b", stub=True)
        control = run_cli(taker, "take", "0a1b2c3d4e83")
        self.assertEqual(control.returncode, 0, "control: a healthy take exited %d: %s"
                         % (control.returncode, combined(control)))
        self.assertIn("taken 0a1b2c3d4e83", control.stdout.splitlines(),
                      "control: a healthy take printed no taken line: %r" % control.stdout)
        before = store.tip()
        taker.stub_actions({"update-index": {"kind": "drop-removal"}})
        taken = run_cli(taker, "take", "0a1b2c3d4e84")
        self.assert_stub_intercepted(taker)
        printed = [line for line in taken.stdout.splitlines() if line.startswith("taken ")]
        self.assertEqual(printed, [], "a take whose removal line was dropped printed taken, "
                         "with the old file still open: %r" % taken.stdout)
        self.assertEqual(taken.returncode, 1, "a take whose removal line was dropped exited %d, expected 1: %s"
                         % (taken.returncode, combined(taken)))
        self.assertIn("message file missing from the commit", taken.stderr,
                      "a take whose removal line was dropped failed for another cause: %r" % taken.stderr)
        self.assertEqual(store.tip(), before, "a take whose removal line was dropped moved the mail ref")
        self.assertIn("mail/cloud/sess-b/0a1b2c3d4e84.md", store.files("mail/cloud/sess-b/"),
                      "the message left its open folder although the take did not finish")
        self.assertEqual(store.files("done/cloud/sess-b/0a1b2c3d4e84"), [],
                         "a take that did not finish left a done file behind")


class StdinAsciiBody(MailCase):
    """An ASCII body piped on stdin is pushed as its own bytes. A body that is not UTF-8 is StdinNotUtf8's case."""

    def send_stdin(self, machine, body):
        return run_cli(machine, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", "-", stdin=body)

    def test_control_ascii_body_on_stdin_sends_and_pushes_its_bytes(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        body = b"Body marker: stdin-control\n"
        sent = self.send_stdin(sender, body)
        self.assertEqual(sent.returncode, 0, "control: an ASCII body on stdin exited %d: %s"
                         % (sent.returncode, combined(sent)))
        self.assertTrue(sent.stdout.startswith("sent "), "control: an ASCII body on stdin printed no sent line: %r"
                        % sent.stdout)
        path = "mail/cloud/sess-b/%s.md" % sent.stdout.split()[1]
        self.assertIn(path, store.files(), "control: the pushed tip holds no %s" % path)
        self.assertTrue(store.read(path, raw=True).endswith(body), "control: the pushed message lost its body bytes")


class IgnoredPathStderr(MailCase):
    """Git prints "Ignoring path" on stderr and still exits 0. The entries land in this stand-in, so only the stderr
    shows the skip. A git call that reports an ignored path is an error, and the send must say not sent."""

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_send_whose_git_reports_an_ignored_path_is_not_sent(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a", stub=True)
        control = self.send(sender, "cloud/sess-b", "request", "control")
        self.assertEqual(control.returncode, 0, "control: a healthy send exited %d: %s"
                         % (control.returncode, combined(control)))
        self.assertEqual(len(store.files("mail/cloud/sess-b/")), 1, "control: a healthy send did not land its message")
        sender.stub_actions({"update-index": {"kind": "warn",
                                              "stderr": "Ignoring path mail/cloud/sess-b/ignored.md\n"}})
        landed_before = len(store.files("mail/cloud/sess-b/"))
        sent = self.send(sender, "cloud/sess-b", "request", "warned")
        self.assert_stub_intercepted(sender)
        self.assertNotEqual(sent.returncode, 0, "git printed 'Ignoring path' and the send exited 0: %r" % combined(sent))
        self.assertIn("not sent: ", sent.stderr, "a failed send printed no 'not sent:' line: %r" % sent.stderr)
        self.assertEqual(len(store.files("mail/cloud/sess-b/")), landed_before,
                         "the send landed a message after git printed 'Ignoring path'")

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_benign_stderr_line_from_git_still_lets_the_send_print_sent(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a", stub=True)
        sender.stub_actions({"update-index": {"kind": "warn",
                                              "stderr": "hint: a benign git note, not an ignored path\n"}})
        sent = self.send(sender, "cloud/sess-b", "request", "benign")
        self.assert_stub_intercepted(sender)
        self.assertEqual(sent.returncode, 0, "git printed a benign stderr line and the send exited %d: %s"
                         % (sent.returncode, combined(sent)))
        self.assert_send_is_honest(sent, store, "cloud/sess-b", None)


class CrlfBlobHashed(MailCase):
    """hash-object reads its stdin with a CR before each LF, as a text-mode pipe on Windows writes it. The blob
    it stores is not the blob of the text, so the tree holds other bytes than the body the send was given. The send
    refuses it, and the mail ref does not move. Stub action: crlf-stdin, on hash-object --stdin."""

    def assert_refused(self, machine, store, before, sent):
        self.assert_stub_intercepted(machine, "hash-object --stdin", "no blob was made from CRLF stdin")
        self.assertEqual(sent.returncode, 1, "a send whose blob came from CRLF stdin exited %d, expected 1: %s"
                         % (sent.returncode, combined(sent)))
        self.assertIn("not sent: message file missing from the commit", sent.stderr,
                      "a send whose blob came from CRLF stdin was refused for another cause: %r" % sent.stderr)
        self.assertEqual(store.tip(), before, "a send whose blob came from CRLF stdin moved the mail ref")

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_blob_from_crlf_stdin_is_not_sent_on_a_seeded_store_and_keeps_the_tip(self):
        store = self.store()
        store.seed("cloud/sess-b", "0a1b2c3d4e91", "request", "cloud/sess-x", "Body marker: base\n")
        sender = self.machine("a", store, session="sess-a", stub=True)
        control = self.send(sender, "cloud/sess-b", "request", "crlf-blob-control")
        self.assertEqual(control.returncode, 0, "control: a healthy send exited %d: %s"
                         % (control.returncode, combined(control)))
        before = store.tip()
        sender.stub_actions({"hash-object": {"kind": "crlf-stdin"}})
        sent = self.send(sender, "cloud/sess-b", "request", "crlf-blob-send")
        self.assert_refused(sender, store, before, sent)

    @unittest.skipIf(os.name == "nt", NT_NO_STUB)
    def test_blob_from_crlf_stdin_is_not_sent_on_an_empty_store_and_creates_no_ref(self):
        store = self.store()
        self.assertIsNone(store.tip(), "control: the store should start with no mail ref")
        sender = self.machine("a", store, session="sess-a", stub=True)
        sender.stub_actions({"hash-object": {"kind": "crlf-stdin"}})
        sent = self.send(sender, "cloud/sess-b", "request", "crlf-blob-empty")
        self.assert_refused(sender, store, None, sent)


MARKER = "ascii-ok: flow → kept"  # U+2192 has no cp1252 code point
ARROW = "→"
BODY = "Body marker: %s\n" % MARKER  # the text MailCase.body writes for this marker


class Cp1252Pipe(MailCase):
    """Windows runs bin/mail on a cp1252 pipe (PYTHONIOENCODING=cp1252). A body with an arrow must be stored as
    UTF-8 intact, and `mail read` must return it unchanged."""

    def pair(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        receiver = self.machine("b", store, session="sess-b")
        for machine in (sender, receiver):
            machine.env["PYTHONIOENCODING"] = "cp1252"
            self.assert_cp1252_pipe(machine)
        return store, sender, receiver

    def assert_cp1252_pipe(self, machine):
        """Scope before subject: the child runs on a cp1252 stdin, stdout and stderr, so the cases test that pipe."""
        probe = subprocess.run([sys.executable, "-c",
                                "import sys; print(sys.stdin.encoding, sys.stdout.encoding, sys.stderr.encoding)"],
                               env=machine.env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(probe.stdout.split(), ["cp1252", "cp1252", "cp1252"],
                         "control: the child does not run on a cp1252 pipe: %r" % probe.stdout)

    def test_stdin_body_with_arrow_is_stored_intact_and_reads_back_unchanged(self):
        store, sender, receiver = self.pair()
        sent = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", "-",
                       input_text=BODY)
        self.assertEqual(sent.returncode, 0,
                         "send from stdin under cp1252 exited %d: %s" % (sent.returncode, combined(sent)))
        landed = store.files("mail/cloud/sess-b/")
        self.assertEqual(len(landed), 1, "one send should land one message file: %r" % landed)
        mid = message_id(landed[0])
        stored = store.read(landed[0])
        self.assertIn("ascii-ok", stored, "control: the stored message lacks the ASCII marker: %r" % stored)
        self.assertIn(ARROW, stored, "send from stdin under cp1252 stored the body garbled, not as UTF-8: %r" % stored)
        read = run_cli(receiver, "read", mid)
        self.assertEqual(read.returncode, 0, "mail read under cp1252 exited %d: %s" % (read.returncode, combined(read)))
        self.assertIn(BODY, read.stdout, "mail read under cp1252 did not return the body unchanged: %r" % read.stdout)

    def test_body_file_with_arrow_reads_back_unchanged_under_cp1252(self):
        store, sender, receiver = self.pair()
        sent = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", self.body(MARKER))
        self.assertEqual(sent.returncode, 0,
                         "send from --body-file under cp1252 exited %d: %s" % (sent.returncode, combined(sent)))
        landed = store.files("mail/cloud/sess-b/")
        self.assertEqual(len(landed), 1, "one send should land one message file: %r" % landed)
        mid = message_id(landed[0])
        stored = store.read(landed[0])
        self.assertIn(ARROW, stored, "control: the --body-file send did not store the arrow: %r" % stored)
        read = run_cli(receiver, "read", mid)
        self.assertEqual(read.returncode, 0,
                         "mail read under cp1252 of a --body-file message exited %d, not 0: %s"
                         % (read.returncode, combined(read)))
        self.assertIn(BODY, read.stdout, "mail read under cp1252 did not return the body unchanged: %r" % read.stdout)

    def test_stderr_arrow_under_cp1252_reaches_stderr_as_utf8(self):
        """Stderr is reconfigured with stdin and stdout. A bad-use error that echoes an arrow must reach stderr as
        UTF-8: no UnicodeEncodeError, and no backslash escape in place of the arrow."""
        _, sender, _ = self.pair()
        bad = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", ARROW, "--body-file", "-")
        self.assertEqual(bad.returncode, 2, "an unknown --kind exited %d, not 2: %s" % (bad.returncode, combined(bad)))
        self.assertNotIn("UnicodeEncodeError", bad.stderr,
                         "the arrow in a bad-use error raised UnicodeEncodeError on stderr: %r" % bad.stderr)
        self.assertIn(ARROW, bad.stderr,
                      "the arrow in a bad-use error did not reach stderr as UTF-8: %r" % bad.stderr)


class StdinNotUtf8(MailCase):
    """`bin/mail send -` reads its body as UTF-8. Stdin that is not UTF-8 must end in "not sent:" with exit 1, never
    in an uncaught traceback, and must land no message."""

    def test_non_utf8_stdin_exits_1_with_not_sent_line_and_no_traceback(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        # Strict, so the case reads the same stdin on any host locale. Scope before subject: a valid send first.
        sender.env["PYTHONIOENCODING"] = "utf-8:strict"
        control = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", "-",
                          input_text=BODY)
        self.assertEqual(control.returncode, 0,
                         "control: a valid UTF-8 send from stdin exited %d: %s" % (control.returncode, combined(control)))
        landed = store.files("mail/cloud/sess-b/")
        self.assertEqual(len(landed), 1, "control: one valid send should land one message file: %r" % landed)
        bad = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", "-",
                      input_bytes=b"\xff\xfe")
        self.assertEqual(bad.returncode, 1, "stdin bytes that are not UTF-8 exited %d, not 1: %s"
                         % (bad.returncode, combined(bad)))
        self.assertNotIn("Traceback", bad.stderr,
                         "stdin bytes that are not UTF-8 raised an uncaught traceback: %r" % bad.stderr)
        self.assertTrue([line for line in bad.stderr.splitlines() if line.startswith("not sent:")],
                        "stdin bytes that are not UTF-8 printed no 'not sent:' line on stderr: %r" % bad.stderr)
        self.assertEqual(store.files("mail/cloud/sess-b/"), landed,
                         "stdin bytes that are not UTF-8 landed a message on the mail ref")


class MailboxOff(MailCase):
    """With MAILBOX_REPO unset the mailbox is off: a turn prints nothing, and `mail read` exits 2 rather than
    reading the store as empty."""

    def test_unset_mailbox_repo_gives_no_turn_lines_and_read_exits_2(self):
        store = self.store()
        store.seed("cloud/sess-b", "0123456789ab", "request", "cloud/sess-a", "Body marker: off-switch")
        receiver = self.machine("b", store, session="sess-b")
        control = turn(receiver)
        self.assertEqual(len(listed_with(control, "0123456789ab")), 1,
                         "control: with MAILBOX_REPO set the turn does not list the seeded message: %r" % control)
        del receiver.env["MAILBOX_REPO"]
        lines = turn(receiver)
        self.assertEqual(lines, [], "MAILBOX_REPO unset: a turn start printed lines: %r" % lines)
        read = run_cli(receiver, "read", "0123456789ab")
        self.assertEqual(read.returncode, 2,
                         "MAILBOX_REPO unset: mail read exited %d, not 2: %s" % (read.returncode, combined(read)))


# The clock the send cases pin is a winter instant: 15:33 UTC is 09:33 CST, so each mark fills to a fixed string.
MAIL_CLOCK = {"LOCAL_TIME_NOW": "2026-12-02T15:33:00+00:00"}
MAIL_MARKS = "Shipped @@NOW@@; full @@NOW:full@@; iso @@NOW:iso@@.\n"
MAIL_FILLED = "Shipped 09:33 CST; full 2026-12-02 09:33 CST; iso 2026-12-02T09:33:00-06:00."


class SendFill(MailCase):
    """bin/mail send fills the clock marks in the body before it builds the message, from --body-file and from stdin alike."""

    def assert_filled_in_store(self, sent, store):
        self.assertEqual(sent.returncode, 0, "mail send exited %d: %s" % (sent.returncode, combined(sent)))
        landed = store.files("mail/cloud/sess-b/")
        self.assertEqual(len(landed), 1, "one send should land one message file: %r" % landed)
        text = store.read(landed[0])
        self.assertIn(MAIL_FILLED, text, "bin/mail send did not fill the body's marks: the landed message holds %r" % text)
        self.assertNotIn("@@NOW", text, "bin/mail send left a clock mark in the landed message: %r" % text)

    def test_body_file_marks_are_filled_in_the_landed_message(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        path = os.path.join(self.case, "marks-body.md")
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(MAIL_MARKS)
        sent = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", path, env_extra=MAIL_CLOCK)
        self.assert_filled_in_store(sent, store)

    def test_stdin_marks_are_filled_in_the_landed_message(self):
        store = self.store()
        sender = self.machine("a", store, session="sess-a")
        sent = run_cli(sender, "send", "--to", "cloud/sess-b", "--kind", "request", "--body-file", "-",
                       input_bytes=MAIL_MARKS.encode("utf-8"), env_extra=MAIL_CLOCK)
        self.assert_filled_in_store(sent, store)


class SettingsDefault(unittest.TestCase):
    """The mailbox store is a default of every session: settings.json `env` names it, so no session sets it by hand."""

    def test_settings_env_names_the_mailbox_store(self):
        with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
            env = json.load(handle).get("env", {})
        self.assertEqual(env.get("MAILBOX_REPO"), "https://github.com/swlshiv/session-mailbox.git",
                         "settings.json env has no MAILBOX_REPO default, so a session reads no mail: %r" % env.get("MAILBOX_REPO"))


class ReceiptStatus(MailCase):
    """`mail status <id>` is the receipt: only a take moves a message out of mail/, and a read writes nothing."""

    def one_send(self, to="cloud/sess-b", origin=None, name=""):
        store = self.store("store" + name)
        sender = self.machine("a" + name, store, session="sess-a", origin=origin)
        sent = self.send(sender, to, "request", "receipt")
        self.assertEqual(sent.returncode, 0, combined(sent))
        mid = message_id(store.files("mail/%s/" % to)[0])
        return store, sender, sent, mid

    def test_send_says_the_message_is_not_received(self):
        _, _, sent, mid = self.one_send()
        self.assertEqual(sent.stdout.splitlines(),
                         ["sent %s to cloud/sess-b" % mid, "not received until taken: `mail status %s`" % mid])

    def test_open_after_a_read_and_taken_after_a_take(self):
        store, sender, _, mid = self.one_send()
        taker = self.machine("b", store, session="sess-b")
        run_cli(taker, "read", mid)
        self.assertEqual(run_cli(sender, "status", mid).stdout.strip(), "%s open" % mid)
        self.assertEqual(run_cli(taker, "take", mid).returncode, 0)
        status = run_cli(sender, "status", mid)
        self.assertRegex(status.stdout.strip(), r"^%s taken \S+ by cloud/sess-b$" % mid)
        self.assertEqual(status.returncode, 0, combined(status))

    def test_a_take_by_the_sender_is_no_receipt(self):
        # The receipt's reader is the pick check (lint/_transcript.py MAIL_TAKEN_LINE_RE). The page's skill reads the
        # state from message_status (skills/waiting-page/stale_pages.py), which stays `taken` either way.
        role = "repo/acme-widgets/consultant"
        for taker, receipt in (("sess-c", True), ("sess-a", False)):
            with self.subTest(taken_by=taker):
                origin = "https://github.com/acme/widgets.git"
                store, sender, _, mid = self.one_send(to=role, origin=origin, name=taker)
                took = run_cli(self.machine("b" + taker, store, session=taker, origin=origin) if receipt else sender,
                               "take", "--addr", role, mid)
                self.assertEqual(took.returncode, 0, "scope: the take failed: %s" % combined(took))
                self.assertIn("Taken-by: cloud/%s " % taker, store.read("done/%s/%s.md" % (role, mid)),
                              "scope: the take does not name its taker")
                status = run_cli(sender, "status", mid)
                self.assertIn(mid, status.stdout, "scope: mail status does not name the mail: %r" % combined(status))
                if receipt:
                    self.assertRegex(status.stdout, MAIL_TAKEN_LINE_RE, "another session's take is no receipt")
                else:
                    self.assertNotRegex(status.stdout, MAIL_TAKEN_LINE_RE, "the sender's own take reads as a receipt")
                self.assertEqual(MAIL_MODULE.message_status(sender.env, mid)[0], "taken",
                                 "message_status no longer says the mail is taken")

    def test_an_unknown_id_is_never_open(self):
        _, sender, _, mid = self.one_send()
        status = run_cli(sender, "status", mid[:-1])
        self.assertEqual(status.stdout.strip(), "%s unknown" % mid[:-1])
        self.assertEqual(status.returncode, 1)

    def test_a_bad_id_is_refused(self):
        sender = self.machine("a", self.store(), session="sess-a")
        for bad in ("", "a/b"):
            with self.subTest(bad=bad):
                status = run_cli(sender, "status", bad)
                self.assertIn("bad address or id", combined(status))
                self.assertEqual(status.returncode, 2)


if __name__ == "__main__":
    try:
        program = unittest.main(exit=False)
    finally:
        tracked_tree.rm_tree(ROOT)  # test-temp-standard: teardown removes the run folder
    sys.exit(0 if program.result.wasSuccessful() else 1)
