"""The merge lock family of the merge tool (decision merge-split-by-family): the lock ref, its holder and the two backends, GitLock and GhLock.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _lk.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._lk.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

# The merge lock
# A lock is a commit that a ref points at. The commit message names the holder. The lock stays until its holder releases it or is proven gone. The ref is
# refs/heads/merge-lock/<defaultBranch>: a branch, because the cloud proxy refuses a push to any ref outside refs/heads.
# Two backends, one interface: acquire, release, unlock. A Claude Code cloud session uses GitLock (default_lock).

SESSION_MAX = 80  # characters of --session kept; the spec names no cap

def lock_ref(b):
    """The one name of the lock ref. Mac and cloud runs must share it, or each would hold a lock the other cannot see."""
    return f"refs/heads/merge-lock/{b}"

def old_lock_ref(b):
    """The lock name before c53. A Mac run of older merge.py still takes it, so a GitLock (cloud) take refuses while it is live.
    One way only: an old run never reads the new name, so it can take the old name while a cloud run holds the new one. Only the Mac's
    reinstall from main at each merge closes that. GhLock skips this read for the same reason. Delete this and its read once no install
    runs a merge.py older than c53."""
    return f"refs/merge-lock/{b}"

def refuse_old_lock(b, old, now):
    if old and old[1] > now:
        raise _m.Held(holder_text(b, old, now) + " It holds the lock under the old name: that run is on merge.py from before c53. " + _m.LOCK_CITE)

@_m.functools.lru_cache(maxsize=None)
def boot_stamp():
    """One text per boot of this machine, or "" when it cannot be read. Cloud VMs share a hostname and each has its own pid numbers, so a pid
    absent here proves a holder dead only on the machine that booted when the lock was taken. Linux: the boot id. macOS: kern.boottime
    seconds. Windows: boot time from the tick count (seconds; same_boot allows the drift). Read once per process, so every read in a run agrees."""
    try:
        if _m.sys.platform.startswith("linux"):
            with open("/proc/sys/kernel/random/boot_id", encoding="ascii") as f:
                return f.read().strip() + ":" + _m.os.readlink("/proc/self/ns/pid")  # a container's pid numbers are its own, on the same boot
        if _m.sys.platform == "darwin":
            re, sh = _m.re, _m.sh  # locals, read at call time, so a patch of merge.sh reaches the next line, which stays as it was in merge.py
            m = re.search(r"sec = (\d+)", sh(["sysctl", "-n", "kern.boottime"], timeout=10)[1])
            return m.group(1) if m else ""
        if _m.os.name == "nt":
            import ctypes
            tick = ctypes.WinDLL("kernel32").GetTickCount64
            tick.restype = ctypes.c_ulonglong  # the default c_int wraps after 24.9 days
            return str(int(_m.time.time() - tick() / 1000))
    except (OSError, ValueError, _m.subprocess.SubprocessError, AttributeError):
        pass
    return ""

def same_boot(a, b):
    """Both stamps read, and equal. Number stamps (macOS, Windows) may differ by two minutes of clock drift."""
    if not a or not b:
        return False
    if a.isdigit() and b.isdigit():
        return abs(int(a) - int(b)) <= 120
    return a == b

def lock_message(ttl, now, holder=None):
    """`holder` holds pr, branch, session. The session is untrusted text: one line, capped, so it cannot add an `expires:` or `owner:` line.
    `ttl` is not read: a lock publishes no expiry. A start time of this process that cannot be read writes no `start:` line."""
    lines = [f"merge lock\nowner: {_m.uuid.uuid4().hex}"]
    if holder:
        import compile_queue  # hooks/compile_queue.py: the one home of the machine hash and the pid-and-start-time compare
        lines += [f"pr: {holder['pr']}", "branch: " + " ".join(str(holder["branch"]).split()), f"host: {_m.socket.gethostname()}", f"platform: {_m.sys.platform}",
                  f"pid: {_m.os.getpid()}", f"started: {int(now)}", f"machine: {compile_queue.host_hash()}"]  # a hash, so no lock holds a hardware id
        try:
            start = compile_queue.start_time(_m.os.getpid())
        except (OSError, AttributeError):  # the platform read itself is missing: no start line, as for any unreadable read
            start = ""
        if start:
            lines.append("start: " + start)
        boot = boot_stamp()
        if boot:
            lines.append("boot: " + boot)
        session = " ".join(holder.get("session", "").split())[:SESSION_MAX]  # fold first, then test: a blank one writes no line
        if session:
            lines.append("session: " + session)
    return "\n".join(lines)

def expiry_of(message):
    m = _m.re.search(r"^expires: (\d+)$", message, _m.re.M)
    return int(m.group(1)) if m else float("inf")  # no line: age never frees it. Only an older merge.py and a released lock write one

def holder_text(b, held, now):
    """The one description of a lock's holder. `held` is read()'s (sha, expiry, message)."""
    f = dict(_m.re.findall(r"^(\w+): (.*)$", held[2], _m.re.M))
    who = f"PR #{f['pr']}" if "pr" in f else "an unknown holder"
    extra = [f"branch {f['branch']}"] if "branch" in f else []
    if "session" in f:
        extra.append(f'session "{f["session"]}"')
    text = f"the merge lock on {b} is held by {who}" + (f" ({', '.join(extra)})" if extra else "")
    if "pid" in f and "host" in f:
        text += f", pid {f['pid']} on {f['host']}"
    started_ok = _m.re.fullmatch(r"[0-9]{1,10}", f.get("started", ""))  # a garbled field means a forged lock: trust none of it
    if started_ok:
        text += ", started " + _m.time.strftime("%H:%M:%SZ", _m.time.gmtime(int(f["started"])))
    text += f", expires in {held[1] - now:.0f}s." if held[1] != float("inf") else ", with no expiry."
    state = holder_state(held)
    if state == "alive":
        return text + " The holder is alive. Wait for it, or ask its session."
    if state == "dead":
        return text + " The holder is dead. The next merge run takes the lock over."
    return text + f" Cannot tell if the holder is alive. Confirm that its run is gone (the session and machine above), then run: merge --unlock {b}"

def holder_state(held):
    """-> "alive", "dead" or "unknown" for the holder of a lock `held` (read()'s (sha, expiry, message)). Dead only for a holder of this machine and platform
    whose pid is gone, or is held by a process with another start time (a reused pid). A start time that cannot be read counts as alive. On a Mac the machine
    line is the hardware id, so a reboot proves death too. Elsewhere a pid from another boot reads unknown, as does a lock with no boot line."""
    f = dict(_m.re.findall(r"^(\w+): (.*)$", held[2], _m.re.M))
    started_ok = _m.re.fullmatch(r"[0-9]{1,10}", f.get("started", ""))  # a garbled field means a forged lock: trust none of it
    pid = int(f["pid"]) if _m.re.fullmatch(r"[0-9]{1,10}", f.get("pid", "")) else 0
    start = f.get("start", "")
    if not (started_ok and 0 < pid < 2 ** 31 and f.get("platform") == _m.sys.platform and _m.re.fullmatch(r"[0-9]{0,20}", start)):  # a pid from another OS reads nothing
        return "unknown"
    by_id = "machine" in f  # a lock from an older merge.py names its machine by hostname alone
    import compile_queue  # hooks/compile_queue.py: the one home of the machine hash and the pid-and-start-time compare
    if not (f["machine"] == compile_queue.host_hash() if by_id else f.get("host") == _m.socket.gethostname()):
        return "unknown"
    if _m.pid_alive(pid):
        if not start or compile_queue.alive({"pid": pid, "start": start}):
            return "alive"
    if by_id and _m.sys.platform == "darwin":
        return "dead"
    return "dead" if same_boot(f.get("boot", ""), boot_stamp()) else "unknown"  # glossary-ok: the machine's boot stamp, not a Verified line

def refuse_or_take_over(b, held, now):
    """A held lock stops the run (Held), unless its holder is proven dead: then one line says so and the take goes on, as for a released lock."""
    if holder_state(held) != "dead":
        raise _m.Held(holder_text(b, held, now) + " " + _m.LOCK_CITE)
    f = dict(_m.re.findall(r"^(\w+): (.*)$", held[2], _m.re.M))
    _m.say(f"merge: took over the merge lock on {b}: its holder, PR #{f.get('pr', '?')} (branch {f.get('branch', '?')}), pid {f['pid']} on {f['host']}, is dead.")

@_m.contextlib.contextmanager
def release_on_signals():
    """SIGTERM, SIGHUP and SIGINT end the run through its `finally`, which releases the merge lock. A second signal while it releases is ignored.
    The launcher forwards a HUP and follows it with a KILL after a grace; a run the KILL stops mid-release leaves a lock that the next run
    on this machine takes over once its pid is dead.
    Where signal handlers cannot be set (another thread), nothing changes."""
    names = [getattr(_m.signal, n) for n in ("SIGTERM", "SIGHUP", "SIGINT") if hasattr(_m.signal, n)]  # Windows has no SIGHUP
    def stop(sig, frame):
        for n in names:
            _m.signal.signal(n, _m.signal.SIG_IGN)
        raise SystemExit(128 + sig)
    try:
        before = {n: _m.signal.signal(n, stop) for n in names}
    except ValueError:
        yield
        return
    try:
        yield
    finally:
        for n, h in before.items():
            _m.signal.signal(n, h)

class Lock:
    """What both backends share: the check that the lock is still this run's, and a release that reports and never raises (it runs in a `finally`)."""
    holder = base = sha = None  # holder: set by confirm before acquire; a dict of pr, branch, session. sha: this run's lock commit, None while no lock is held

    def check_held(self):
        """NetStop unless the ref still holds this run's commit: someone may have run --unlock and another run taken the lock. No-op while no lock is held.
        A NetStop, so a claim already pushed stays."""
        if self.sha is not None and self.ref_sha(self.base) != self.sha:
            raise _m.NetStop(f"the merge lock on {self.base} is not this run's any more: someone removed it or another run took it {_m.LOCK_CITE}. Run again.")

    def release(self, b, token):
        try:
            cur = self.read(b)
            if not cur or cur[0] != token:
                _m.say(f"merge: the lock on {b} was not this run's any more. Someone removed it during the run. Left as is.")
                return
            c, why = self.delete(b, token)
            if not c:
                return
        except Exception as e:
            why = str(e)
        finally:
            self.sha = None  # no lock is held after this
        _m.say(f"merge: the lock release failed: {why}. The lock has no expiry: a later run on this machine takes it over once this process has ended. "
               f"Elsewhere, run merge --unlock {b} only if no run holds it.")

class GitLock(Lock):
    """Any git remote. Tests use a local bare origin. The create-only push is the one arbiter."""
    def __init__(self, root, now=_m.time.time, pause=_m.time.sleep):
        self.root, self.now, self.pause = root, now, pause

    def ref_sha(self, b, ref=None):
        """-> the commit the lock ref names on origin, or None."""
        ref = ref or lock_ref(b)
        c, out, _ = _m.retry_net(lambda: _m.git(self.root, "ls-remote", "origin", ref), self.pause, what=f"the lock read {ref}")
        if c:
            raise (_m.NetStop if _m.is_net(c, out) else _m.Stop)("cannot read the merge lock " + _m.LOCK_CITE + ": " + out)
        return out.split()[0] if out else None

    def read(self, b, ref=None):
        ref = ref or lock_ref(b)
        sha = self.ref_sha(b, ref)
        if not sha:
            return None
        if _m.git(self.root, "fetch", "-q", "origin", ref)[0]:
            return sha, float("inf"), ""
        msg = _m.git(self.root, "log", "-1", "--format=%B", "FETCH_HEAD")[1]
        return sha, expiry_of(msg), msg

    def acquire(self, b, ttl=None):
        ref = lock_ref(b)
        cur = self.read(b)
        if cur and cur[1] > self.now():
            refuse_or_take_over(b, cur, self.now())
        refuse_old_lock(b, self.read(b, old_lock_ref(b)), self.now())
        tree = _m.git(self.root, "mktree", input="")[1]
        msg = lock_message(None, self.now(), self.holder)
        c, sha = _m.git(self.root, "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit-tree", tree, "-m", msg)
        if c:
            raise _m.Stop("cannot make the lock commit " + _m.LOCK_CITE + ": " + sha)
        # --force-with-lease with an empty expect creates only. With a sha it swaps only that
        # freed lock. So two runs that break one freed lock cannot both win.
        lease = f"--force-with-lease={ref}:{cur[0] if cur else ''}"
        c, out = _m.git(self.root, "push", "-q", lease, "origin", f"{sha}:{ref}")
        if c:
            try:
                now_cur = self.read(b)  # a moved ref is another run's take. An unchanged ref is a push the remote refused.
            except _m.Stop as e:  # keep the refusal text the failed push printed, and the error's class
                raise type(e)(f"{e} (the lock push said: {out})") from e
            if (now_cur[0] if now_cur else None) != (cur[0] if cur else None):
                raise _m.Held("another run took the merge lock first " + _m.LOCK_CITE)
            if _m.is_net(c, out):  # the call never reached the remote: that is no refusal
                raise _m.NetStop("cannot take the merge lock " + _m.LOCK_CITE + ": " + out)
            raise _m.Stop("the remote refused the push that takes the merge lock " + _m.LOCK_CITE + ": " + out)
        self.base, self.sha = b, sha
        return sha

    def released(self, b, lease):
        """Push a lock commit that expired at 0, so any run may take it. The cloud proxy refuses every ref delete (HTTP 403, c53),
        so there a release or an unlock leaves this commit in place of no ref. `lease` is the push's lease flag. -> (code, output)."""
        ref = lock_ref(b)
        c, sha = _m.git(self.root, "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit-tree", _m.git(self.root, "mktree", input="")[1],
                     "-m", f"merge lock\nexpires: 0\nreleased: {int(self.now())}")
        return (c, sha) if c else _m.git(self.root, "push", "-q", lease, "origin", f"{sha}:{ref}")

    def delete(self, b, token):
        """A release that meets a network error is retried: no expiry backs up a lock this leaves."""
        ref = lock_ref(b)
        lease = f"--force-with-lease={ref}:{token}"  # a lock another run took is never touched
        c, out, _ = _m.retry_net(lambda: _m.git(self.root, "push", "-q", lease, "origin", f":{ref}"), self.pause, what=f"the lock release {ref}")
        if not c:
            return c, out
        c2, out2, _ = _m.retry_net(lambda: self.released(b, lease), self.pause, what=f"the lock release {ref}")
        if not c2 or self.ref_sha(b) != token:  # the second: an earlier try landed and its reply was lost
            return 0, out2
        return c, out + "\n" + out2

    def unlock(self, b):
        """-> True when it removed or expired a lock, False when no lock was there. The delete is leased to the commit read here, so a lock another run
        took since that read stays."""
        ref = lock_ref(b)
        cur = self.read(b)
        if not cur or cur[1] <= 0:  # no ref, or a lock already released to expires 0
            return False
        lease = f"--force-with-lease={ref}:{cur[0]}"
        c, out = _m.git(self.root, "push", "-q", lease, "origin", f":{ref}")
        if c and "does not exist" in out:  # gone since the read
            return False
        if c:
            c2, out2 = self.released(b, lease)
            if c2:
                raise _m.Stop("unlock failed " + _m.LOCK_CITE + ": " + out + "\n" + out2)
        return True

class GhLock(Lock):
    """Real use: the GitHub API. The API refuses a ref that exists, so one run wins."""
    def __init__(self, now=_m.time.time, pause=_m.time.sleep, cwd=None):
        self.now, self.pause = now, pause
        self.cwd = cwd  # where `gh` runs: {owner}/{repo} in a route names the repo of this directory

    def api(self, *a, once=False, idempotent=False, landed=None, resend=None):
        """The one home of every lock `gh api` call. A rate limit, or a network error on a GET, an `idempotent` call or a write whose `landed` check says it did not land, is retried NET_RETRIES times with `self.pause`
        (the ladder or GitHub's reset time on a rate limit), then the last (code, output) returns: the caller raises NetStop when is_net says so.
        Every call asks for the headers (-i), and retry_net drops the block.
        `once`: no retry and no wait at all. The delete of a freed lock uses it: a retry could land after another run's take.
        ponytail: no retry where merge.no_retry says so, as in Host.gh. A rate wait follows the ladder: 60 + 300 + 900 s = 21 minutes per call at most."""
        path = next((x for x in a if x.startswith("repos/")), " ".join(a))
        retries = 0 if once or _m.no_retry() else _m.NET_RETRIES
        c, out, _ = _m.retry_net(lambda: _m.sh(["gh", "api", "-i", *a], cwd=self.cwd, stdout_only=True), self.pause, retries, f"the lock call {path}", self.now, _m.net_method(a), idempotent, landed, None, resend)
        return c, out

    def ref_sha(self, b):
        """-> the commit the lock ref names, or None."""
        c, sha = self.api(f"repos/{{owner}}/{{repo}}/git/ref/{lock_ref(b)[5:]}", "--jq", ".object.sha")
        if c:
            if _m.is_net(c, sha):  # first: a 5xx reply whose url holds "404" is no proof the lock is gone
                raise _m.NetStop("cannot read the merge lock " + _m.LOCK_CITE + ": " + sha)
            if "404" in sha or "Not Found" in sha:
                return None
            raise _m.Stop("cannot read the merge lock " + _m.LOCK_CITE + ": " + sha)
        return sha.strip()

    def read(self, b):
        sha = self.ref_sha(b)
        if not sha:
            return None
        c, out = self.api(f"repos/{{owner}}/{{repo}}/git/commits/{sha}", "--jq", ".message")
        if _m.is_net(c, out):  # an unread expiry is no lock that never expires
            raise _m.NetStop("cannot read the merge lock commit " + _m.LOCK_CITE + ": " + out)
        return (sha, expiry_of(out), out) if not c else (sha, float("inf"), "")

    def acquire(self, b, ttl=None):
        cur = self.read(b)
        if cur and cur[1] > self.now():
            refuse_or_take_over(b, cur, self.now())
        if cur:  # ponytail: the API cannot delete "only if the ref is still X". Window: from this run's read of the freed lock (an expired one, or one whose holder is dead) to its delete. If another run breaks the lock and creates a live one inside that window, this delete removes the live lock, and the create below then succeeds, so both runs hold it. The window is a few API calls. Close it with a lock backend that has compare-and-swap.
            c, out = self.api("-X", "DELETE", f"repos/{{owner}}/{{repo}}/git/{lock_ref(b)}", once=True)  # never retried or waited: a late delete could remove another run's fresh lock
            if c and not self.gone(out):
                raise (_m.NetStop if _m.is_net(c, out) else _m.Stop)("cannot remove the expired merge lock " + _m.LOCK_CITE + ": " + out)
        c, head = self.api(f"repos/{{owner}}/{{repo}}/git/ref/heads/{b}", "--jq", ".object.sha")
        c2, tree = self.api(f"repos/{{owner}}/{{repo}}/git/commits/{head}", "--jq", ".tree.sha") if not c else (c, head)
        if c2:
            raise (_m.NetStop if _m.is_net(c2, tree) else _m.Stop)("cannot read the base branch " + _m.LOCK_CITE + ": " + tree)
        msg = lock_message(None, self.now(), self.holder)
        c, sha = self.api("-X", "POST", "repos/{owner}/{repo}/git/commits", "-f", f"message={msg}", "-f", f"tree={tree}", "--jq", ".sha", idempotent=True)  # idempotent by design: a commit object no ref names, so a resend leaves at most one orphan
        if c:
            raise (_m.NetStop if _m.is_net(c, sha) else _m.Stop)("cannot make the lock commit " + _m.LOCK_CITE + ": " + sha)
        def took():  # a lost reply may still have made the ref: it is ours when it names our commit, not made when it is missing, and no answer when the read fails or another run holds it
            c3, got = self.api(f"repos/{{owner}}/{{repo}}/git/ref/{lock_ref(b)[5:]}", "--jq", ".object.sha")
            if not c3:
                return True if got.strip() == sha.strip() else None
            return False if not _m.is_net(c3, got) and ("404" in got or "Not Found" in got) else None
        c, out = self.api("-X", "POST", "repos/{owner}/{repo}/git/refs", "-f", f"ref={lock_ref(b)}", "-f", f"sha={sha}", landed=took)
        if c:
            if _m.is_net(c, out):
                raise _m.NetStop("cannot take the merge lock " + _m.LOCK_CITE + ": " + out)
            if "already exists" not in out:  # 422 "Reference already exists" is the race; any other text is the refusal itself
                raise _m.Stop("cannot take the merge lock " + _m.LOCK_CITE + ": " + out)
            raise _m.Held("another run took the merge lock first " + _m.LOCK_CITE)
        self.base, self.sha = b, sha.strip()
        return sha

    @staticmethod
    def gone(out):
        """The ref is not there: a delete that finds this has nothing left to do.
        A network error or rate limit is never "gone", though its text may hold "404" (a user id, a request id)."""
        return not _m.is_net(1, out) and ("404" in out or "Not Found" in out or "does not exist" in out)

    def delete_ref(self, b, token, landed=None):
        """DELETE the lock ref. After each wait, a rate limit's included, the ref is read again, and the DELETE is resent only while the ref holds `token`.
        -> (code, output, what the ref held at the last such read; `token` when there was none). A failed re-read raises, with no resend."""
        held = [token]
        def resend():
            held[0] = self.ref_sha(b)
            return held[0] == token
        c, out = self.api("-X", "DELETE", f"repos/{{owner}}/{{repo}}/git/{lock_ref(b)}", landed=landed, resend=resend)
        return c, out, held[0]

    def delete(self, b, token):
        """A release that meets a network error is retried: no expiry backs up a lock this leaves."""
        def landed():  # a lost reply may have removed the ref, and another run taken the lock since: resend only while it holds this run's commit
            try:
                return self.ref_sha(b) != token
            except _m.Stop:
                return None
        c, out, held = self.delete_ref(b, token, landed)
        return (0, out) if c and (held != token or self.gone(out)) else (c, out)  # off the ref: this run's lock is released

    def unlock(self, b):
        """-> True when it removed the lock, False when no lock was there. The ref is read again just before the delete and before each resend, and a lock
        another run took since the first read stays. ponytail: a take between such a read and its DELETE is still removed; the API has no leased delete."""
        taken = "another run took the merge lock since it was read, so it is left as is " + _m.LOCK_CITE + ". Run merge --unlock again only if no run holds it."
        judged = self.ref_sha(b)
        if self.ref_sha(b) != judged:
            raise _m.Stop(taken)
        c, out, held = self.delete_ref(b, judged)
        if c and held != judged:
            if held is None:
                return False  # removed by someone else during the wait
            raise _m.Stop(taken)
        if c and _m.is_net(c, out):
            raise _m.NetStop("unlock failed " + _m.LOCK_CITE + ", still failing. Run again: " + out)
        if c and not self.gone(out):
            raise _m.Stop("unlock failed " + _m.LOCK_CITE + ": " + out)
        return not c
