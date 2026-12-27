"""The merge lock family of the merge tool (decision merge-split-by-family): the lock ref, its holder and the two backends, GitLock and GhLock.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _lk.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._lk.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

# The merge lock
# A lock is a commit that a ref points at. The commit message holds the expiry. The ref is
# refs/heads/merge-lock/<defaultBranch>: a branch, because the cloud proxy refuses a push to any ref outside refs/heads.
# Two backends, one interface: acquire, release, unlock. A Claude Code cloud session uses GitLock (default_lock).

SESSION_MAX = 80  # characters of --session kept; the spec names no cap
LOCK_MARGIN = 300  # seconds: before a rate wait of W s the lock's expiry moves to now + W + this
LOCK_MAX_HOLD = 6 * 3600  # seconds: the bound on how far a rate wait extends the lock, counted from the take. It does not cap the take's own expiry (decision standing-merge-grant)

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
    """`holder` holds pr, branch, session. The session is untrusted text: one line, capped, so it cannot add an `expires:` or `owner:` line."""
    lines = [f"merge lock\nexpires: {int(now + ttl)}\nowner: {_m.uuid.uuid4().hex}"]
    if holder:
        lines += [f"pr: {holder['pr']}", "branch: " + " ".join(str(holder["branch"]).split()), f"host: {_m.socket.gethostname()}", f"platform: {_m.sys.platform}",
                  f"pid: {_m.os.getpid()}", f"started: {int(now)}"]
        if _m.sys.platform == "darwin":
            import compile_queue  # hooks/compile_queue.py: the one home of the machine hash and the pid-and-start-time compare
            lines.append(f"machine: {compile_queue.host_hash()}")  # a hash, so no lock holds a hardware id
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
    return int(m.group(1)) if m else float("inf")  # not ours: never expires, only --unlock removes it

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
    text += f", expires in {held[1] - now:.0f}s." if held[1] != float("inf") else ", never expires."
    state = holder_state(held)
    if state == "alive":
        return text + " The holder is alive. Wait for it, or ask its session."
    if state == "dead":
        return text + " The holder is dead. The next merge run takes the lock over."
    return text + " Cannot tell if the holder is alive. Ask its owner before: merge --unlock"

def holder_state(held):
    """-> "alive", "dead" or "unknown" for the holder of a lock `held` (read()'s (sha, expiry, message)). Dead only for a pid on this host, platform and boot:
    a lock with no boot line, or one from another boot, reads unknown. A Mac lock with a `machine` line differs: that hardware id names the host, so a reboot
    proves death too, and a live pid with another start time (a reused pid) is dead. A start time that cannot be read counts as alive."""
    f = dict(_m.re.findall(r"^(\w+): (.*)$", held[2], _m.re.M))
    started_ok = _m.re.fullmatch(r"[0-9]{1,10}", f.get("started", ""))  # a garbled field means a forged lock: trust none of it
    pid = int(f["pid"]) if _m.re.fullmatch(r"[0-9]{1,10}", f.get("pid", "")) else 0
    mac = _m.sys.platform == "darwin" and "machine" in f  # a lock from an older merge.py names its Mac by hostname alone
    start = f.get("start", "") if mac else ""
    if mac:
        import compile_queue  # hooks/compile_queue.py: the one home of the machine hash and the pid-and-start-time compare
        here = f["machine"] == compile_queue.host_hash() and bool(_m.re.fullmatch(r"[0-9]{0,20}", start))
    else:
        here = f.get("host") == _m.socket.gethostname()
    if here and f.get("platform") == _m.sys.platform and started_ok and 0 < pid < 2 ** 31:  # a pid from another OS reads nothing
        if _m.pid_alive(pid) and (not start or compile_queue.alive({"pid": pid, "start": start})):
            return "alive"
        if mac:
            return "dead"
        return "dead" if same_boot(f.get("boot", ""), boot_stamp()) else "unknown"
    return "unknown"

def refuse_or_take_over(b, held, now):
    """A live lock stops the run (Held), unless its holder's pid is dead on this host: then one line says so and the take goes on, as for an expired lock."""
    if holder_state(held) != "dead":
        raise _m.Held(holder_text(b, held, now) + " " + _m.LOCK_CITE)
    f = dict(_m.re.findall(r"^(\w+): (.*)$", held[2], _m.re.M))
    _m.say(f"merge: took over the merge lock on {b}: its holder, PR #{f.get('pr', '?')} (branch {f.get('branch', '?')}), pid {f['pid']} on {f['host']}, is dead.")

@_m.contextlib.contextmanager
def release_on_signals():
    """SIGTERM, SIGHUP and SIGINT end the run through its `finally`, which releases the merge lock. A second signal while it releases is ignored.
    The launcher forwards a HUP and follows it with a KILL after a grace; a run the KILL stops mid-release leaves a lock that expires at its
    published time and that the next run takes over once its pid is dead, so the lock never stays live.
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
    until = holder = began = tree = message = None  # holder: set by confirm before acquire; a dict of pr, branch, session. until: the published expiry, set once the lock is held
    mine = frozenset()  # the lock commits this run made: the take, then one per extension, added before its push or PATCH

    def _take(self, b, sha, tree, message, now):
        """The one place a take is recorded. The expiry is read back from the published text, so `until` and the text cannot differ."""
        self.base, self.sha, self.tree, self.message, self.began = b, sha, tree, message, now
        self.mine, self.until = frozenset({sha}), expiry_of(message)

    def extend_for(self, wait):
        """Before a rate wait, or a debt or undo check, of `wait` s: publish an expiry that covers now + wait + LOCK_MARGIN, then return. NetStop when the lock cannot be
        extended (rate limit, the ref moved) or the hard bound LOCK_MAX_HOLD would pass: the run never waits on a lock that could expire.
        No-op while no lock is held."""
        if self.until is None:
            return
        now = self.now()
        if self.until <= now:  # expired: acquire frees a lock at expiry <= now, so a rival may hold it already. Never extend it
            raise _m.NetStop(f"the merge lock on {self.base} expired before a wait or check of {wait} s, so another run may hold it now {_m.LOCK_CITE}. Run again.")
        need = int(now + wait + LOCK_MARGIN)
        if need <= self.until:
            return
        if need > self.began + LOCK_MAX_HOLD:
            raise _m.NetStop(f"the merge lock on {self.base} cannot be held past {LOCK_MAX_HOLD} s from the take {_m.LOCK_CITE}. Run again.")
        msg = _m.re.sub(r"^expires: \d+$", f"expires: {need}", self.message, flags=_m.re.M)
        try:
            sha = self.swap(self.base, msg)
        except _m.Stop as e:
            raise _m.NetStop(f"cannot extend the merge lock on {self.base} for a wait of {wait} s, so the run stops in place of waiting on a lock that could expire {_m.LOCK_CITE}. Run again. {e}") from e
        self.sha, self.message, self.until = sha, msg, expiry_of(msg)

    def check_held(self):
        """NetStop unless the ref still holds this run's last commit: someone may have run --unlock and another run taken the lock. No-op while no lock is held.
        A NetStop, so a claim already pushed stays."""
        if self.until is not None and self.ref_sha(self.base) != self.sha:
            raise _m.NetStop(f"the merge lock on {self.base} is not this run's any more: someone removed it or another run took it {_m.LOCK_CITE}. Run again.")

    def release(self, b, token):
        left = f" It expires in {max(0, self.until - self.now()):.0f}s." if self.until else ""
        try:
            cur = self.read(b)
            if not cur or (cur[0] != token and not {token, cur[0]} <= self.mine):  # owned: the ref holds the token, or a later commit of this run (an extension) and the token is this run's too
                _m.say(f"merge: the lock on {b} was not this run's any more. Someone removed it during the run. Left as is.")
                return
            c, why = self.delete(b, cur[0])
            if not c:
                return
        except Exception as e:
            why = str(e)
        finally:
            self.until = None  # no lock is held after this: a later rate wait extends nothing
        _m.say(f"merge: the lock release failed: {why}.{left} Run merge --unlock only if no run holds it.")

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

    def acquire(self, b, ttl):
        ref = lock_ref(b)
        cur = self.read(b)
        if cur and cur[1] > self.now():
            refuse_or_take_over(b, cur, self.now())
        refuse_old_lock(b, self.read(b, old_lock_ref(b)), self.now())
        tree = _m.git(self.root, "mktree", input="")[1]
        now = self.now()  # read once: the text and `until` come from this one value
        msg = lock_message(ttl, now, self.holder)
        c, sha = _m.git(self.root, "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit-tree", tree, "-m", msg)
        if c:
            raise _m.Stop("cannot make the lock commit " + _m.LOCK_CITE + ": " + sha)
        # --force-with-lease with an empty expect creates only. With a sha it swaps only that
        # expired lock. So two runs that break one expired lock cannot both win.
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
        self._take(b, sha, tree, msg, now)
        return sha

    def swap(self, b, msg):
        """A new lock commit with the text `msg`, swapped in only while the ref still holds this run's last commit. -> its sha, or Stop."""
        ref = lock_ref(b)
        c, sha = _m.git(self.root, "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit-tree", self.tree, "-m", msg)
        if c:
            raise _m.Stop("cannot make the lock commit " + _m.LOCK_CITE + ": " + sha)
        self.mine |= {sha}  # this run's before the push: a push that lands with a lost reply still leaves a lock release can delete
        c, out = _m.git(self.root, "push", "-q", f"--force-with-lease={ref}:{self.sha}", "origin", f"{sha}:{ref}")
        if c:
            raise _m.Stop("the lock ref moved, or the push failed " + _m.LOCK_CITE + ": " + out)
        return sha

    def released(self, b, lease):
        """Push a lock commit that expired at 0, so any run may take it. The cloud proxy refuses every ref delete (HTTP 403, c53),
        so there a release or an unlock leaves this commit in place of no ref. `lease` is the push's lease flag. -> (code, output)."""
        ref = lock_ref(b)
        c, sha = _m.git(self.root, "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit-tree", _m.git(self.root, "mktree", input="")[1],
                     "-m", f"merge lock\nexpires: 0\nreleased: {int(self.now())}")
        return (c, sha) if c else _m.git(self.root, "push", "-q", lease, "origin", f"{sha}:{ref}")

    def delete(self, b, token):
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
        Every call asks for the headers (-i), and retry_net drops the block. Once this run holds the lock, extend_for pushes the expiry past each rate wait.
        `once`: no retry and no wait at all. The extension calls and the delete of an expired lock use it: a retry could land after another run's take.
        ponytail: no retry where merge.no_retry says so, as in Host.gh. Before the lock is held, a rate wait follows the ladder: 60 + 300 + 900 s = 21 minutes per call at most, and the lock is not yet ours to extend."""
        path = next((x for x in a if x.startswith("repos/")), " ".join(a))
        retries = 0 if once or _m.no_retry() else _m.NET_RETRIES
        c, out, _ = _m.retry_net(lambda: _m.sh(["gh", "api", "-i", *a], cwd=self.cwd, stdout_only=True), self.pause, retries, f"the lock call {path}", self.now, self.extend_for, _m.net_method(a), idempotent, landed, None, resend)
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

    def acquire(self, b, ttl):
        cur = self.read(b)
        if cur and cur[1] > self.now():
            refuse_or_take_over(b, cur, self.now())
        if cur:  # ponytail: the API cannot delete "only if the ref is still X". Window: from this run's read of the expired lock (or of a live lock whose holder is dead) to its delete. If another run breaks the lock and creates a live one inside that window, this delete removes the live lock, and the create below then succeeds, so both runs hold it. The window is a few API calls. Close it with a lock backend that has compare-and-swap.
            c, out = self.api("-X", "DELETE", f"repos/{{owner}}/{{repo}}/git/{lock_ref(b)}", once=True)  # never retried or waited: a late delete could remove another run's fresh lock
            if c and not self.gone(out):
                raise (_m.NetStop if _m.is_net(c, out) else _m.Stop)("cannot remove the expired merge lock " + _m.LOCK_CITE + ": " + out)
        c, head = self.api(f"repos/{{owner}}/{{repo}}/git/ref/heads/{b}", "--jq", ".object.sha")
        c2, tree = self.api(f"repos/{{owner}}/{{repo}}/git/commits/{head}", "--jq", ".tree.sha") if not c else (c, head)
        if c2:
            raise (_m.NetStop if _m.is_net(c2, tree) else _m.Stop)("cannot read the base branch " + _m.LOCK_CITE + ": " + tree)
        now = self.now()  # read once: the text and `until` come from this one value
        msg = lock_message(ttl, now, self.holder)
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
        self._take(b, sha, tree, msg, now)
        return sha

    def swap(self, b, msg):
        """A new lock commit with the text `msg`, then the ref moved to it. -> its sha, or Stop. No retry, no wait (api once).
        ponytail: the ref update is not compare-and-swap. Window: the read of the ref to the PATCH. The API has no lease; a backend with compare-and-swap closes it."""
        ref = f"repos/{{owner}}/{{repo}}/git/{lock_ref(b)}"
        c, cur = self.api(f"repos/{{owner}}/{{repo}}/git/ref/{lock_ref(b)[5:]}", "--jq", ".object.sha", once=True)
        if c or cur.strip() != self.sha:
            raise _m.Stop("the lock is not this run's any more " + _m.LOCK_CITE if not c else "cannot read the lock " + _m.LOCK_CITE + ": " + cur)
        c, sha = self.api("-X", "POST", "repos/{owner}/{repo}/git/commits", "-f", f"message={msg}", "-f", f"tree={self.tree}", "--jq", ".sha", once=True)
        if c:
            raise _m.Stop("cannot make the lock commit " + _m.LOCK_CITE + ": " + sha)
        self.mine |= {sha.strip()}  # this run's before the PATCH: a PATCH that lands with a lost reply still leaves a lock release can delete
        c, out = self.api("-X", "PATCH", ref, "-f", f"sha={sha.strip()}", "-F", "force=true", once=True)
        if c:
            raise _m.Stop("cannot move the lock " + _m.LOCK_CITE + ": " + out)
        return sha.strip()

    @staticmethod
    def gone(out):
        """The ref is not there: a delete that finds this has nothing left to do.
        A network error or rate limit is never "gone", though its text may hold "404" (a user id, a request id)."""
        return not _m.is_net(1, out) and ("404" in out or "Not Found" in out or "does not exist" in out)

    def delete_ref(self, b, ours, landed=None):
        """DELETE the lock ref. After each wait, a rate limit's included, the ref is read again, and the DELETE is resent only while `ours` takes what it holds.
        -> (code, output, whether the last such read found the ref still ours, what it held). A failed re-read raises, with no resend."""
        seen = [True, None]
        def resend():
            seen[1] = self.ref_sha(b)
            seen[0] = ours(seen[1])
            return seen[0]
        c, out = self.api("-X", "DELETE", f"repos/{{owner}}/{{repo}}/git/{lock_ref(b)}", landed=landed, resend=resend)
        return c, out, seen[0], seen[1]

    def delete(self, b, token):
        """A release that meets a network error is retried."""
        def ours(sha):  # an extension before a rate wait moves the ref to a later commit of this run
            return sha == token or sha in self.mine
        def landed():  # a lost reply may have removed the ref, and another run taken the lock since: resend only while it is this run's
            try:
                return not ours(self.ref_sha(b))
            except _m.Stop:
                return None
        c, out, kept, _ = self.delete_ref(b, ours, landed)
        return (0, out) if c and (not kept or self.gone(out)) else (c, out)  # off the ref: this run's lock is released

    def unlock(self, b):
        """-> True when it removed the lock, False when no lock was there. The ref is read again just before the delete and before each resend, and a lock
        another run took since the first read stays. ponytail: a take between such a read and its DELETE is still removed; the API has no leased delete."""
        taken = "another run took the merge lock since it was read, so it is left as is " + _m.LOCK_CITE + ". Run merge --unlock again only if no run holds it."
        judged = self.ref_sha(b)
        again = self.ref_sha(b)
        if again is None:
            return False  # no ref: released since the first read, or never there
        if again != judged:
            raise _m.Stop(taken)
        c, out, kept, held = self.delete_ref(b, lambda sha: sha == judged)
        if c and not kept:
            if held is None:
                return False  # someone else removed it during the wait
            raise _m.Stop(taken)
        if c and _m.is_net(c, out):
            raise _m.NetStop("unlock failed " + _m.LOCK_CITE + ", still failing. Run again: " + out)
        if c and not self.gone(out):
            raise _m.Stop("unlock failed " + _m.LOCK_CITE + ": " + out)
        return not c
