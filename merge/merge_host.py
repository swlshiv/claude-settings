"""The Host class family of the merge tool (decision merge-split-by-family): the GitHub half, `gh` for the pull request, the required checks, the wait and the merge.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps the name there: `Host = _ho.Host`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A method is a method of the one class object, so a test patches it on merge.Host; merge.py's own callers read the rebound merge.Host.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

class Host:
    """The GitHub half: `gh` for the pull request, the required checks, the wait and the merge.
    Tests pass a fake with the same pr and merge, or a `gh` shim on PATH."""

    def __init__(self, required="protection", base="main", minute=60, now=_m.time.time, pause=_m.time.sleep, ignore=None, repo=None, cwd=None):
        self.required, self.base, self.minute, self.now, self.pause = required, base, minute, now, pause
        self.repo = repo  # OWNER/NAME, or None for the repo of the working directory
        self.take_base = None  # confirm sets it to the base it read under the lock; merge compares the base it reads just before the PUT with it
        self.pending_lifted = False  # confirm sets it when a lane-lint PASS on the live head lifted a pending run: merge then sends the PUT past a BLOCKED read, and GitHub refuses it or not
        self.cwd = cwd    # where `gh` runs, so it names the repo of that directory
        self.passed_head = None  # the head the ready pass checked, set by draft_step: a cloud ready() marks no other
        self.ignore = ignore or {}  # check name -> reason, from ignore_checks()
        self.warned = set()  # (check name, link) already warned about, so a poll loop prints each line once
        self.heads_fetch = None  # (code, output) of this run's one fetch_branch_heads, made by merge_state only when a commit is missing; None before it
        self.main_fetch = None  # (code, output) of this run's one fetch of main (fetch_main_once), made by the first carry that needs main's tip; None before it
        self.pull_heads_fetch = None  # (code, output) of this run's one fetch of refs/pull/*/head (fetch_pull_heads); None before it
        self.branches_fetched = {}  # branch -> (code, output) of its one fetch, which holds_head reads when `other` names a branch
        self.heads_fetched = {}  # sha -> (code, output) of the one fetch of a head the clone still lacked after the pull refs
        self.lost_work_fetch = None  # (code, output) of this run's one fetch of every branch into LOST_WORK_REFS (fetch_lost_work_refs); None before it
        self.server_time = None  # GitHub's clock, epoch seconds, from the Date header of the newest reply that had a header block; None when unread (server_now)
        self.budget = {}  # remaining, limit, reset (epoch seconds) from the newest reply that had a header block; None for each one the reply lacks or garbles, so an unknown budget never refuses
        self.app_budget = {}  # the same three from the newest reply to the App's token: the App has a budget of its own
        self.origin_name = None  # OWNER/NAME of the origin of cwd, read once by named_repo; "" when it names none
        self.memo = {}  # (route, query, flags) -> the reply of this run's GET, kept until any write (api)
        self.route_counts = {}  # (method, route template) -> gh calls made, retries included (route_template)
        self.app_calls = 0  # of those, the calls sent with the App's token
        self.phase_counts = {}  # phase name -> the owner's calls made inside that timed_phase; an owner call outside any phase is in no entry (route_cost_line reads it as none)
        _m.HOSTS_MADE.append(self)
        self.rules_read = None  # (base, the base's rules list) from the newest read of rules/branches/<base>: ruleset_names and queue_rule share it
        self.head_rows = {}  # head sha -> the check rows of head_state's newest read of it, so confirm reads whether a job ran without a second read (ran_job)

    commit_message = None  # set by confirm just before the merge: one line per reason flag that lifted a check. None leaves GitHub's default message
    merged_at = None  # the pull request's merged_at, set by merge from its read after the PUT; None when that read did not show this head merged
    branch = "<branch>"  # the head branch of the last pr() read: the remedy of a "no check ran" red names it
    before_wait = None  # lock.extend_for, set by confirm once the lock is held: runs before each rate wait. No gh call has one before
    resend_check = None  # set by merge around its PUT: runs before each resend of a write, never of a GET, and False stops it (retry_net)
    instead = None  # set by api around its own gh call: gh asks it on a rate limit, before the wait, and True means another identity takes the read, so the failed reply returns at once. Not a keyword of gh, so an override with fewer keywords keeps working

    def gh(self, args, cwd=None, idempotent=False, landed=None, token=None, app=False, once=False):
        """-> (code, output). The one home of every Host `gh` call. `token`, when given, is that one call's GH_TOKEN, set in the child's environment and nowhere else. A network error on a GET, or on a call marked `idempotent`, is retried NET_RETRIES times with
        `self.pause`; after that NetStop. Any other write is sent once on a 5xx or network error, unless the caller gives `landed` (retry_net checks it first); a rate limit retries any method. Any other failure returns at once. `self.net_retries` counts the retries
        of the last call. A call that passes `-i` gets the reply with its header block, for a caller that reads a header. ponytail: no retry where merge.no_retry says so (a hook's read has no room for a pause).
        `once`: no retry at all, a rate limit included.
        `app`: `token` is the App's, so the reply's budget is the App's, and a 401, 403, 404 or 429 returns at once, with no rate wait and no NetStop: api sends the read again as the owner."""
        instead, self.instead = self.instead, None  # taken at the start, so a gh call made inside a wait never sees it
        raw, left = [], []
        env = {**_m.os.environ, "GH_TOKEN": token} if token else None

        def call():
            c, out = _m.sh(["gh", *args], cwd=cwd, stdout_only=True, env=env)
            out = out.replace(token, "***") if token else out  # at the source, so no retry line, NetStop text or caller's output can carry the token
            raw[:] = [out, c]
            return c, out

        def app_refused():
            return app and bool(_m.APP_REFUSED.match(raw[0]))

        def final():
            body = _m.split_headers(raw[0])[1]
            if instead and _m.is_net(raw[1], body) and _m.RATE_LIMIT.search(body) and instead():
                left.append(True)
            return app_refused() or bool(left)
        c, out, self.net_retries = _m.retry_net(call, self.pause, 0 if once or _m.no_retry() else _m.NET_RETRIES, f"`gh {' '.join(args[:2])}`", self.now, self.before_wait, _m.net_method(args), idempotent, landed, final, None if _m.net_method(args) == "GET" else self.resend_check)
        self.count_call(args, 1 + self.net_retries, app)
        if "-i" in args:
            self.note_budget(_m.split_headers(raw[0])[0], app)  # the reply's own header block: no call is made to read the budget
        if _m.is_net(c, out) and not (app_refused() or left):
            raise _m.NetStop(f"network error from `gh {' '.join(args[:2])}`, still failing after {self.net_retries} retries. Nothing was reverted. Run again.\n{out}")
        return c, raw[0] if "-i" in args else out

    def count_call(self, args, calls, app=False):
        """Add `calls` to the count of the route `args` names: the audit's reader (`merge --audit-prs`) prints the counts. A `gh api` call counts under its method and route
        template, any other gh call under its first two words. `app`: the calls were the App's, counted in app_calls; the owner's go under the phase this thread is running (_PHASE), if any."""
        key = (_m.net_method(args), _m.route_template(args[1])) if args[:1] == ["api"] and len(args) > 1 else ("gh", " ".join(args[:2]))
        phase = getattr(_m._PHASE, "name", None)
        with _m._SHARED_LOCK:
            self.route_counts[key] = self.route_counts.get(key, 0) + calls
            if app:
                self.app_calls += calls
            elif phase is not None:
                self.phase_counts[phase] = self.phase_counts.get(phase, 0) + calls

    def note_budget(self, headers, app=False):
        """Keep the budget a reply's headers name. A reply with no header block (a transport error) leaves the last one in place; a header that is missing
        or not a number is None, so refuse_bulk never reads it."""
        if headers:
            budget = {k: _m._seconds(headers.get("x-ratelimit-" + k)) for k in ("remaining", "limit", "reset")}
            if app:
                self.app_budget = budget
            else:
                self.budget = budget
            try:
                # parsedate_tz keeps the offset (a `-0000` Date too), so timegm gives the UTC instant whatever the local zone
                parsed = _m.email.utils.parsedate_tz(headers["date"])
                self.server_time = None if parsed is None else _m.calendar.timegm(parsed[:9]) - (parsed[9] or 0)
            except (KeyError, TypeError, ValueError, OverflowError):
                self.server_time = None

    def server_now(self):
        """-> GitHub's clock in epoch seconds: the Date header of the newest GitHub reply this host read (no extra call), or None when none was read or its Date does not parse.
        Never the local clock: the idle red rule judges a 2 h age on this one, and an unread clock leaves the PR ready."""
        return self.server_time

    use_memo = True  # confirm turns it off: a merge under the lock reads every state fresh, and a rate wait or a rival can change it between two reads
    bulk_mode = False  # bulk_reads sets it: every GET of the block is a bulk read

    def refuse_bulk(self, rel, app=False):
        """Stop a bulk read when the newest reply to the identity that sends it (`app`: the App, else the owner) left under a tenth of the limit. A budget not read (no header, not a number) never refuses. The reset prints as Central time.
        Merge-path reads and writes never call this."""
        left, limit, reset = ((self.app_budget if app else self.budget).get(k) for k in ("remaining", "limit", "reset"))
        if left is None or not limit or limit <= 0 or left * 10 >= limit:
            return
        when = "unknown"
        if reset is not None:
            try:
                import local_time  # hooks/local_time.py, the one home of the Central clock; on sys.path from the top of merge.py
                when = local_time.central_hhmm(_m.datetime.datetime.fromtimestamp(reset, _m.datetime.timezone.utc)) or when
            except (ImportError, OverflowError, OSError, ValueError):
                pass
        raise _m.Stop(f"the GitHub API budget is {left} of {limit} calls left, under a tenth, so this bulk read of {rel} is not sent. The budget resets at {when}. "
                   f"Run it again then. {_m.BUDGET_CITE}")

    def _repo_args(self):
        return ["-R", self.repo] if self.repo else []

    def named_repo(self):
        """-> OWNER/NAME of the repo a route of this host reads: self.repo, else the origin of self.cwd (one git start a Host), or None.
        With GH_REPO set, gh fills the route from it and not from the origin, so None."""
        if self.repo:
            return self.repo
        if _m.os.environ.get("GH_REPO"):
            return None
        if self.origin_name is None:
            import git_reads  # hooks/git_reads.py: the one reader of an origin URL
            c, url = _m.sh(["git", "remote", "get-url", "origin"], cwd=self.cwd, stdout_only=True)
            self.origin_name = (None if c else git_reads.origin_slug(url)) or ""
        return self.origin_name or None

    def api(self, rel, *extra, method="GET", fields=None, body=None, idempotent=False, landed=None, bulk=False, memo=True, token=None, once=False, owner=False):
        """-> (code, output) of one REST call, through Host.gh so its retries hold. `token` is that one call's GH_TOKEN (Host.gh). The repo is Host.repo, else the repo of the working directory.
        `fields` go out as -f fields: a GET must say -X GET, or gh sends them as a POST body. A query value never goes in the route, because the
        Windows .cmd shim of gh lets cmd.exe split an argument at '&'.
        `body` (a dict) goes out as JSON through `--input <tempfile>`, for a value that can hold a newline: the same shim cuts an argument there.
        The file is in the system temp dir, never the repo, and is removed after the call, also when it raises.
        Every call goes out with `-i`, so its reply's budget headers are recorded (Host.budget); the output has no header block unless the caller passes `-i` itself.
        A GET is kept for the run, keyed on its route and query, and a repeat is no call: `memo=False` always reads (a poll that waits for a change). Any other method
        clears the memo. A bulk read (`bulk`, or inside bulk_reads) is refused below a tenth of the budget (refuse_bulk); it is always sent and never kept, so it
        reads fresh. A write is never refused.
        A GET of an App route with no `token` goes with an App's token (app_token). A 401, 403, 404 or 429 to it is sent again as the owner, with one line;
        a 401 also drops the token (drop_app_token). Any GET with no `token` that meets the owner's rate limit goes to an App in place of the wait.
        `owner`: the read stays with the owner's login, on a rate limit too, for an answer that depends on who asks."""
        route = f"repos/{self.repo}" if self.repo else "repos/{owner}/{repo}"
        wants_headers = "-i" in extra
        extra = extra if wants_headers else (*extra, "-i")
        args = ["api", f"{route}/{rel}" if rel else route, "-X", method]
        for key, value in (fields or {}).items():
            args += ["-f", f"{key}={value}"]
        keep = method == "GET" and body is None
        key = (rel, tuple((k, str(v)) for k, v in (fields or {}).items()), extra)
        bulk = bulk or self.bulk_mode
        memo = memo and self.use_memo
        if keep and memo and not bulk and key in self.memo:
            c, out = self.memo[key]
            return c, out if wants_headers else _m.split_headers(out)[1]
        app = _m.app_token(self, rel) if keep and token is None and not owner and _m.net_method([*args, *extra]) == "GET" else None
        if keep and bulk:
            self.refuse_bulk(rel or "(repo)", app=bool(app))
        spare = []  # the App token that takes over a read the owner's rate limit stopped

        def instead():
            spare[:] = filter(None, [_m.app_token(self, rel, rate_limited=True)])
            return bool(spare)

        def send():
            takes_over = instead if keep and not app and not owner and token is None and _m.net_method([*args, *extra]) == "GET" else None
            opts = {k: v for k, v in (("idempotent", idempotent), ("landed", landed), ("token", app or token), ("app", bool(app)), ("once", once)) if v}
            if body is None:
                self.instead = takes_over
                try:
                    return self.gh([*args, *extra], self.cwd, **opts)
                finally:
                    self.instead = None
            fd, tmp = _m.tempfile.mkstemp(prefix="merge-body-", suffix=".json")
            try:
                with _m.os.fdopen(fd, "w", encoding="utf-8") as f:
                    _m.json.dump(body, f)
                return self.gh([*args, "--input", tmp, *extra], self.cwd, **opts)
            finally:
                with _m.contextlib.suppress(OSError):
                    _m.os.unlink(tmp)

        c, out = send()
        if spare:
            app = spare[0]
            print(f"merge: the owner's login hit GitHub's rate limit on the read of {rel}, so an App reads it {_m.APP_CITE}.", file=_m.sys.stderr)
            c, out = send()
        refused = _m.APP_REFUSED.match(out) if app and c else None
        if refused:
            if refused.group(1) == "401":
                _m.drop_app_token(app)
            print(f"merge: GitHub refused the App's read of {rel} (HTTP {refused.group(1)}), so it is sent again with the owner's login {_m.APP_CITE}.", file=_m.sys.stderr)
            if bulk:
                self.refuse_bulk(rel)
            c, out = self.gh([*args, *extra], self.cwd)
        if not keep:
            self.memo.clear()
        elif memo and not bulk and not c:
            self.memo[key] = (c, out)
        return c, out if wants_headers else _m.split_headers(out)[1]

    def pages(self, rel, key=None, fields=None, bulk=False, memo=True):
        """-> every item of a list read, all pages. `key` names the field that holds the page in an object reply (check_runs, statuses); None is an array reply.
        Each page is asked for by number (`page=n`) with -i, and the read goes on to page n+1 only while its `Link` header has rel="next". The last page has none,
        so a read costs one call per page, each page asked for once a run (api's memo; `memo=False` reads again). `bulk` refuses a page when the budget is under a tenth (api). gh's own paging and the Link URL are not used: that URL is a numeric `repositories/<id>/...` route, which the cloud agent proxy refuses with 403.
        A failed read is a Stop: never an empty list, which would read as no checks or no pull requests. More than PAGE_CEILING pages is a Stop too."""
        items = []
        for n in range(1, _m.PAGE_CEILING + 1):
            c, out = self.api(rel, "-i", fields={**(fields or {}), "per_page": 100, "page": n}, bulk=bulk, memo=memo)
            headers, out = _m.split_headers(out)
            try:
                if c:
                    raise ValueError(out)
                page = _m.json.loads(out)
                page = page[key] if key else page
                if not isinstance(page, list):
                    raise TypeError(f"expected a list, got {type(page).__name__}")
            except (ValueError, KeyError, TypeError) as e:
                why = f" on page {n}: {e}"
                break
            items += page
            if not _m.has_next_link(headers.get("link")):
                return items
        else:
            why = f": more than {_m.PAGE_CEILING} pages of 100"
        raise _m.Stop(f"reading {rel} from GitHub failed{why}")

    def pull_files(self, n):
        """-> the changed files of pull request n, every page of pulls/N/files: dicts with `filename` and, for a text file, `patch`."""
        return self.pages(f"pulls/{n}/files")

    def failed_lines(self, run_id, jobs=None):
        """-> the failing lines (see failing_line) of the log of each failed job of run RUN_ID: the jobs read (its pages; `jobs`, when a caller holds them, saves that read), then one log read per
        failed job. Each job is accounted for on its own. The rollup job (ROLLUP_JOB) is skipped, with no log read. A job with a fine conclusion
        (FINE_CONCLUSIONS) needs no log. A failed job must give at least one case or file from its own log lines; an empty log gives none. Any other
        conclusion, a job still running included, is unread. A failed read is a Stop. A job not accounted for raises UnreadJobs once every job is
        read, carrying the lines read, so the caller can still use them and say the rest is unknown."""
        lines, unread = [], []
        for job in (jobs if jobs is not None else self.pages(f"actions/runs/{run_id}/jobs", "jobs")):
            name, conclusion = job.get("name") or job.get("id"), job.get("conclusion")
            if job.get("name") == _m.ROLLUP_JOB or conclusion in _m.FINE_CONCLUSIONS:
                continue
            if conclusion != "failure":
                unread.append(f"{name} {conclusion or 'still running'}")
                continue
            c, out = self.api(f"actions/jobs/{job['id']}/logs")
            if c:
                raise _m.Stop(f"reading the log of job {job['id']} of run {run_id} failed: {out} " + _m.UNKNOWN_CITE)
            found = _m.failing_log_lines(out)
            if not any(file or case for _t, (file, case) in found):
                unread.append(f"{name} failure, its log gave no case or file")
            elif any(not (file or case) and not _m.UNITTEST_SUMMARY.fullmatch(_m.LOG_PREFIX.sub("", t, count=1).rstrip()) for t, (file, case) in found):
                unread.append(f"{name} failure, a failing line in its log names no case or file")  # its own case may be the one the parsed lines hide
            lines += [t for t, _p in found]
        if unread:
            raise _m.UnreadJobs(f"unknown: run {run_id} has a job whose log was not read or gave no case or file ({'; '.join(unread)}) "
                             + _m.UNKNOWN_CITE, lines)
        return lines

    # The old GraphQL values the rest of the tool reads, from the REST fields.
    MERGEABLE = {True: "MERGEABLE", False: "CONFLICTING", None: "UNKNOWN"}  # mergeable is null while GitHub works it out

    def pr_number(self, selector):
        """The pull request number of a selector: a number, a .../pull/<n> URL, a branch name, or none (the current branch).
        A branch resolves through the open pull request list on head.ref; no open pull request, or two, is a Stop. A URL also names its repo."""
        s = "" if selector is None else str(selector).strip()
        if s.isdigit():
            return int(s)
        m = _m.re.search(r"github\.com/([^/\s]+/[^/\s]+)/pull/(\d+)", s)
        if m:
            self.repo = m.group(1)
            return int(m.group(2))
        m = _m.re.search(r"/pull/(\d+)", s)
        if m:
            return int(m.group(1))
        branch = s
        if not branch:
            c, out = _m.sh(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=self.cwd)
            if c or not out.strip() or out.strip() == "HEAD":
                raise _m.Stop("no pull request is named, and the branch of the working directory cannot be read: " + out)
            branch = out.strip()
        hits = [d["number"] for d in self.pages("pulls", fields={"state": "open"}) if d["head"]["ref"] == branch]
        if len(hits) != 1:
            raise _m.Stop(f"{len(hits)} open pull requests have the head {branch}: name the pull request by its number")
        return hits[0]

    def can_push(self):
        """-> permissions.push of the repository for the owner's login: True, False, or None when the read failed or holds no such boolean.
        With no Host.repo, gh fills the route, so the repository judged is the one whose pull requests open_pulls lists (a fork's parent included)."""
        try:
            c, out = self.api("", owner=True, memo=False)
            push = None if c else _m.json.loads(out)["permissions"]["push"]
        except (_m.Stop, OSError, ValueError, KeyError, TypeError):
            return None
        return push if isinstance(push, bool) else None

    def open_pulls(self):
        """-> the open pull requests (drafts too), every page, as `GET pulls` lists them. A failed read is a Stop, never an empty list."""
        return self.pages("pulls", fields={"state": "open"})

    def queued_runs(self):
        """-> the count of the repo's queued CI runs (`GET actions/runs`, status queued, one run a page, reading total_count): one call, the queue depth queue_hint prints. A failed read is a Stop."""
        c, out = self.api("actions/runs", fields={"status": "queued", "per_page": 1}, memo=False)
        if c:
            raise _m.Stop("reading the queued CI runs failed " + _m.READ_CITE + ": " + out)
        return int(_m.json.loads(out)["total_count"])

    def unfinished_runs(self):
        """-> the merge queue runs not yet completed, as queue_runs.py reads them: one list per status in UNFINISHED_STATUSES, every page, never the memo. A failed read is a Stop."""
        rows = {}
        for status in _m.UNFINISHED_STATUSES:
            for r in self.pages("actions/runs", "workflow_runs", fields={"event": _m.queue_runs_module().RUN_EVENT, "status": status}, memo=False):
                try:
                    # copy-of: hooks/test_ci_wake.py: the run row keys queue_runs.py reads, which run() there stubs
                    rows[r["id"]] = {"databaseId": r["id"], "name": r["name"], "event": r["event"], "headBranch": r["head_branch"], "status": r["status"], "headSha": r["head_sha"]}
                except (KeyError, TypeError):
                    raise _m.Stop(f"a run of the unfinished runs list cannot be read {_m.READ_CITE}: {r}") from None
        return list(rows.values())

    def queue_branches(self):
        """-> the names of the live queue branches (gh-readonly-queue/...), every page, never the memo. A failed read is a Stop. So is a list that names none: queue_runs.py asks only when a queue
        run is unfinished, and an empty answer then cannot be told from a wrong one, so a live group's run is never cancelled on it."""
        refs = self.pages("git/matching-refs/heads/gh-readonly-queue", memo=False)
        try:
            names = [r["ref"].removeprefix("refs/heads/") for r in refs if r["ref"].startswith("refs/heads/gh-readonly-queue/")]
        except (KeyError, TypeError, AttributeError):
            raise _m.Stop(f"the queue branch list cannot be read {_m.READ_CITE}: {refs}") from None
        if not names:
            raise _m.Stop("GitHub listed no gh-readonly-queue branch while a queue run is unfinished (decision run-cancel)")
        return names

    def on_base(self, base, sha):
        """True when the branch `base` contains the commit `sha` (holds_head_gh, one compare read). A failed read is a Stop."""
        return self.holds_head_gh(sha, base)

    def has_failed_job(self, run_id):
        """True when a job of the run failed (queue_runs.job_failed). Every page, never the memo. A failed read is a Stop."""
        return any(map(_m.queue_runs_module().job_failed, self.pages(f"actions/runs/{run_id}/jobs", "jobs", memo=False)))

    def cancel_run(self, run_id):
        """Cancel one workflow run. -> (True, "") or (False, why)."""
        c, out = self.api(f"actions/runs/{run_id}/cancel", method="POST")
        return (False, out) if c else (True, "")

    def read_pr(self, n):
        """-> the pr() fields of pull request n, one read, with no change to this Host. A failed read is a Stop."""
        c, out = self.api(f"pulls/{self.pr_number(n)}", memo=False)  # a poll waits for the head to move after a push, so it never reads the memo
        if c:
            raise _m.Stop("reading the pull request failed " + _m.READ_CITE + ": " + out)
        return self.info(_m.json.loads(out))

    def pr(self, n):
        """-> {head, branch, base, state, mergeable, merge_state, draft, body, created, merged_at, changed_files, head_repo, base_repo}"""
        info = self.read_pr(n)
        self.base = info["base"]  # the PR's own base drives required_names
        self.branch = info["branch"]
        return info

    @classmethod
    def info(cls, d):
        """-> the pr() fields of one REST pull request object: a single read, or a row of the list read (which has no mergeable fields: UNKNOWN)."""
        return {"head": d["head"]["sha"], "branch": d["head"]["ref"], "base": d["base"]["ref"],
                "state": "MERGED" if d.get("merged") else d["state"].upper(),
                "mergeable": cls.MERGEABLE[d.get("mergeable")], "merge_state": (d.get("mergeable_state") or "unknown").upper(),
                "draft": bool(d.get("draft")), "body": d.get("body") or "", "created": d.get("created_at"),
                "merged_at": d.get("merged_at"),  # when GitHub landed it; None until then
                "labels": [x["name"] for x in d.get("labels") or []],  # the names the REST object already holds, a list row too: no extra call
                "merge_commit": d.get("merge_commit_sha"),  # set on an open pull request too: it names the merge only when the state reads MERGED
                "changed_files": d.get("changed_files"),  # only --review-record reads the count; pr_files stops on a missing one
                "head_repo": ((d["head"].get("repo") or {}).get("full_name")), "base_repo": ((d["base"].get("repo") or {}).get("full_name"))}  # owner/name; None when the repo is gone (a deleted fork)

    def open_prs(self):
        """-> [(number, pr() fields)] of every open pull request, all pages. A failed read is a Stop, never an empty list."""
        return [(d["number"], self.info(d)) for d in self.pages("pulls", fields={"state": "open"})]

    def batch_pr(self, branch):
        """-> (number, pr() fields) of the open pull request whose head is `branch`, or None. Two of them is a Stop: the batch is not told apart."""
        hits = [row for row in self.open_prs() if row[1]["branch"] == branch]
        if len(hits) > 1:
            raise _m.Stop(f"{len(hits)} open pull requests have the head {branch}: close all but one {_m.FREEZE_CITE}")
        return hits[0] if hits else None

    def open_pr_of_head(self, sha):
        """-> the pr() fields of the open pull request whose head is commit `sha`, or None when no open one has it (a commit not pushed yet, or one only a merged or closed pull request holds). One read, `GET commits/<sha>/pulls`,
        matched on the head's sha, never on a branch name: a lane's checkout is often on a branch that is not the pushed one. A failed or unreadable read is a Stop. bin/cheap-lints reads the description of the PR it checks through it."""
        c, out = self.api(f"commits/{sha}/pulls", memo=False)
        if c:
            raise _m.Stop("reading the pull requests of commit " + sha + " failed " + _m.READ_CITE + ": " + out)
        try:
            return next((self.info(d) for d in _m.json.loads(out) if d.get("state") == "open" and d["head"]["sha"] == sha), None)
        except (ValueError, KeyError, TypeError, AttributeError):
            raise _m.Stop("the pull requests of commit " + sha + " could not be read " + _m.READ_CITE)

    def cited_run(self, url):
        """-> (conclusion, head sha) of the workflow run at `url`, one read. A failed read is a Stop, never a green run."""
        import check_debt_retire as debt  # the one home of the run read's route and reply (lint/check_debt_retire.py); the lint dir is on sys.path from the records import
        try:
            route = debt.run_route(url)
        except ValueError:
            raise _m.Stop(f"{url} is not a workflow run URL {_m.DEBT_CITE}")
        c, out = self.api(route)
        try:
            if c:
                raise ValueError(out)
            return debt.parse_run(out)
        except (ValueError, KeyError, TypeError) as e:
            raise _m.Stop(f"reading the run {url} from GitHub failed: {e} {_m.DEBT_CITE}")

    def issue_comments(self, since, status=None):
        """-> (records, lints, pointers, waits): one list read of the repo's issue comments updated since `since`. The number comes from the comment's issue_url.
        `status`, when a dict is given, gains the status pointers (sort_status_pointer's `notes`) from the same read; the return value is the same four parts.
        records is {PR number: [(body, created_at, updated_at) of each review record comment, oldest first]}: a body counts only when the review record
        marker is its whole first line. A timestamp the read did not give is None.
        lints is {PR number: [lane-lint comment bodies, oldest first]}: the lint marker is the whole first line and the author is the repo's owner.
        pointers is {PR number: [pointer comment bodies, oldest first]}: the replaced-pointer marker (REPLACED_MARKER) is the whole first line. Any author
        counts, since the tool posts as whichever account runs it; only the tool writes the marker.
        waits is {PR number: [(body, created_at) of each comment that has a line starting `Waits on:`, oldest first]}: the held PR's hold line (pr_waits_item reads it).
        A failed read is a Stop. The one home of the comment read: review_records, review_comments, the lane-lint check, reopen_dropped and the PR ledger each take their part."""
        records, lints, pointers, waits = {}, {}, {}, {}
        for c in self.pages("issues/comments", fields={"since": since, "sort": "created", "direction": "asc"}):
            _m.sort_comment(c, records, lints)
            _m.sort_pointer(c, pointers)
            _m.sort_waits(c, waits)
            if status is not None:
                _m.sort_status_pointer(c, status)
        return records, lints, pointers, waits

    def source_comments(self, m):
        """-> (records, lints) of issue `m`, in issue_comments' shapes ({m: [...]}, so each holds the list for `m`, oldest first): the comments a
        replacement pull request carries from its source (step review-carries-by-tree). Always one paged read of issues/<m>/comments, once a run per
        `m`: the repo-wide issue_comments read is windowed by `since`, so what it holds of `m` is a part of `m`'s list and never the whole. A failed
        read is a Stop: the caller reads it as unknown, never as no carry. Cost: one paged read per named source."""
        cache = self.__dict__.setdefault("source_rows", {})
        if m not in cache:
            records, lints = {}, {}
            for c in self.pages(f"issues/{m}/comments"):
                _m.sort_comment(c, records, lints, m)
            cache[m] = (records, lints)
        return cache[m]

    def review_records(self, since):
        """-> {PR number: [(body, created_at, updated_at) of each review record comment, oldest first]}: the records half of issue_comments."""
        return self.issue_comments(since)[0]

    post_as = None  # a login: the next post_comment goes out with that login's token. lane_lint sets it around the PASS post alone, so no other post carries one

    def login_token(self, login):
        """-> `login`'s token from gh's own store (`gh auth token --user <login>`), or None when it cannot be read. It is read per post and held in no file, log or printed line; the active account is never switched.
        The call's environment drops GH_TOKEN and GITHUB_TOKEN: gh reads one of them in place of its store, which would hand back the parent's token and not the login's."""
        env = {k: v for k, v in _m.os.environ.items() if k.upper() not in ("GH_TOKEN", "GITHUB_TOKEN")}
        try:
            c, out = _m.sh(["gh", "auth", "token", "--user", login], cwd=self.cwd, stdout_only=True, env=env)
        except (OSError, _m.subprocess.SubprocessError):
            return None
        tok = out.strip()
        return tok if c == 0 and tok and len(tok.split()) == 1 else None

    def active_login(self):
        """-> the login gh posts as with no token, or None when it cannot be read."""
        try:
            c, out = self.gh(["api", "user", "--jq", ".login"], self.cwd)
        except _m.Stop:
            return None
        return out.strip() if c == 0 and out.strip() and len(out.split()) == 1 else None

    def say_will_not_count(self, n, why):
        """Say a post under the active login is no lane-lint PASS, unless that login is `post_as` or one of the owner's two logins: then it counts,
        and nothing is said."""
        if self.active_login() not in (self.post_as, _m.GH_DEFAULT_LOGIN, _m.GH_FALLBACK_LOGIN):
            _m.say(f"merge: {why}, so the comment on #{n} posts under the active login. "
                f"A lane-lint PASS posted that way will not count; only {self.post_as}'s comment does.")

    def post_comment(self, n, body):
        """Post `body` as a comment on pull request n (REST POST issues/n/comments, through gh). A failed post is a Stop.
        With `post_as` set, the post carries that login's token in its own environment alone. A token that cannot be read, or that GitHub rejects (HTTP 401),
        posts once under the active login and says so: only the owner's two logins count as a lane-lint PASS (LANE_LINT_MEMBER, LANE_LINT_COLLABORATOR). A 404 under the default
        login, which cannot see an org it is not in, posts once more as the fallback login. Nothing new refuses."""
        token = None
        if self.post_as:
            token = self.login_token(self.post_as)
            if token is None:
                self.say_will_not_count(n, f"no token for {self.post_as} could be read (`gh auth token --user {self.post_as}`)")
        c, out = self.api(f"issues/{n}/comments", method="POST", body={"body": body}, token=token)
        if c and token and self.post_as == _m.GH_DEFAULT_LOGIN and _m.NOT_FOUND.search(out):
            # The default login cannot see this repo (an org it is not in), so the owner's fallback login posts instead; its comment counts.
            fallback = self.login_token(_m.GH_FALLBACK_LOGIN)
            if fallback is None:
                _m.say(f"merge: {_m.GH_DEFAULT_LOGIN} got 404 on #{n}, and no token for {_m.GH_FALLBACK_LOGIN} could be read, so no second post is made.")
            else:
                _m.say(f"merge: {_m.GH_DEFAULT_LOGIN} got 404 on #{n}, so the comment posts once more as {_m.GH_FALLBACK_LOGIN}.")
                c, out = self.api(f"issues/{n}/comments", method="POST", body={"body": body}, token=fallback)
        elif c and token and _m.AUTH_REJECTED.search(out):
            self.say_will_not_count(n, f"GitHub rejected the token of {self.post_as} for the post on #{n}")
            c, out = self.api(f"issues/{n}/comments", method="POST", body={"body": body})
        if c:
            raise _m.Stop(f"posting the comment on #{n} failed {_m.LANE_LINT_CITE}: {out}")  # Host.gh already hid the token in `out`

    def set_pr_state(self, m, state, by, merged=False):
        """Set pull request m to `state` (REST PATCH state=<state>): "closed" as replaced by pull request `by` (as merged in `by` when `merged`), or "open" as dropped from the batch of `by`.
        The branch stays. A failed call is a Stop."""
        c, out = self.api(f"pulls/{m}", method="PATCH", fields={"state": state}, idempotent=True)
        if c:
            act = (f"closing #{m} as merged in #{by}" if merged else f"closing #{m} as replaced by #{by}") if state == "closed" else f"reopening #{m}, dropped from the batch of #{by},"
            raise _m.Stop(f"{act} failed {_m.REPLACED_CITE}: {out}")

    def review_comments(self, since):
        """-> {PR number: [review record bodies, oldest first]}: review_records without the timestamps."""
        return {n: [row[0] for row in rows] for n, rows in self.review_records(since).items()}

    def pr_files(self, n, changed):
        """-> [(path, status, additions)] of the pull request's changed files, one paged read of pulls/<n>/files; a missing additions counts 0. A rename also gives its old path as removed, with 0.
        A failed read is a Stop, never an empty list, which would read as a clean diff. So is a list shorter than `changed`, the pull request's
        changed_files count: GitHub lists at most 3000 files, and a diff not read in full cannot clear a guard."""
        out = []
        for f in self.diff_files(n, changed):
            out.append((f["filename"], f["status"], int(f.get("additions") or 0)))
            if f.get("previous_filename"):
                out.append((f["previous_filename"], "removed", 0))
        return out

    def pr_paths(self, n, changed):
        """-> the new path of each changed file of pull request n (a rename gives its new path only), from the same read and the same count check as pr_files. The type labels read it."""
        return [f["filename"] for f in self.diff_files(n, changed)]

    def diff_files(self, n, changed):
        """-> the file rows of pulls/<n>/files, all pages, checked against the pull request's changed_files count `changed`: a missing count or a short list is a Stop."""
        rows = self.pages(f"pulls/{n}/files")
        if not isinstance(changed, int):
            raise _m.Stop("the pull request read gave no changed-file count, so the diff cannot be checked in full. " + _m.REVIEW_CITE)
        if len(rows) < changed:
            raise _m.Stop(f"the pull request reports {changed} changed files, but {len(rows)} were read (GitHub lists at most 3000), so the diff cannot be checked in full. " + _m.REVIEW_CITE)
        return rows

    def add_labels(self, n, names):
        """Add the labels `names` to pull request n in one write (REST POST issues/n/labels; a label that does not exist yet is created by it). A failed write is a Stop."""
        c, out = self.api(f"issues/{n}/labels", method="POST", body={"labels": list(names)})
        if c:
            raise _m.Stop(f"adding the labels {', '.join(names)} to #{n} failed {_m.TYPE_LABEL_CITE}: {out}")

    def remove_label(self, n, name):
        """Remove the label `name` from pull request n (REST DELETE issues/n/labels/<name>, the name percent-encoded). A failed write is a Stop."""
        c, out = self.api(f"issues/{n}/labels/{_m.urllib.parse.quote(name, safe='')}", method="DELETE")
        if c:
            raise _m.Stop(f"removing the label {name} from #{n} failed {_m.TYPE_LABEL_CITE}: {out}")

    def holds_head_gh(self, head, other):
        """True when the commit or branch `other` contains `head`: GitHub's compare of head...other reads ahead or identical. Any failed read raises Stop.
        One gh call per read, and it never touches the clone, so the callers that must not fetch use it: the lane Stop hook (lint/report_guard.py reads
        clean_merges_after), the join and the fix verifier. The lost-work rows read holds_head, which is local git."""
        c, out = self.api(f"compare/{head}...{other}")
        try:
            if c:
                raise ValueError(out)
            return _m.json.loads(out)["status"] in ("ahead", "identical")
        except (ValueError, KeyError, TypeError) as e:
            raise _m.Stop(f"cannot read whether {other[:9]} holds {head[:9]} {_m.READ_CITE}: {e}")

    def fetch_pull_heads(self, why):
        """One `git fetch` of refs/pull/*/head per run, the home of that fetch: holds_head and the ledger's reads of a pull request head both call it.
        A failed fetch raises Stop(`why`: ...)."""
        if self.pull_heads_fetch is None:
            self.pull_heads_fetch = _m.git(self.cwd or ".", "fetch", "-q", "origin", "+refs/pull/*/head:refs/remotes/origin/pull/*")
        if self.pull_heads_fetch[0]:
            raise _m.Stop(f"{why} {_m.READ_CITE}: git fetch of the pull request heads failed: {' '.join(self.pull_heads_fetch[1].split())[:300]}")

    def fetch_commit(self, sha):
        """-> None when the commit `sha` is in this clone, after one fetch of it from origin when it was not (kept in heads_fetched: once a run). Else what the fetch said, one line of at most 300
        characters, empty when it said nothing. The one home of a head the clone still lacks after the pull refs: holds_head and the audit's type read call it."""
        root = self.cwd or "."
        if not _m.git(root, "cat-file", "-e", f"{sha}^{{commit}}")[0]:
            return None
        if sha not in self.heads_fetched:
            self.heads_fetched[sha] = _m.git(root, "fetch", "-q", "origin", sha)
        if self.heads_fetched[sha][0] or _m.git(root, "cat-file", "-e", f"{sha}^{{commit}}")[0]:
            return " ".join(self.heads_fetched[sha][1].split())[:300]
        return None

    def fetch_lost_work_refs(self):
        """-> (code, output) of this run's one fetch of every branch of origin into LOST_WORK_REFS, pruned, so a branch deleted on origin leaves no ref. The
        branch list of lost_work_branches and the ledger's reads against the base both read those refs. Cost: one `git fetch`, no gh call, once per run."""
        if self.lost_work_fetch is None:
            self.lost_work_fetch = _m.git(self.cwd or ".", "fetch", "-q", "--prune", "origin", f"+refs/heads/*:{_m.LOST_WORK_REFS}*")
        return self.lost_work_fetch

    def holds_head(self, head, other):
        """True when the commit or branch `other` contains `head`: `git merge-base --is-ancestor head other`, so ahead or identical holds (what GitHub's
        compare of head...other reads as ahead or identical). A branch name reads as origin's. Runs in the checkout Host.cwd names (else the working
        directory). Cost: no gh call. One `git fetch` of refs/pull/*/head on the first read of a run, one fetch of each branch named as `other`, and
        one fetch of a head the clone still lacks after those; then one git process per read, where a compare was one gh call per pair.
        Any failed fetch or read, a head no remote holds and a shallow clone that cuts the history raise Stop: unknown, never clear."""
        root = self.cwd or "."
        what = f"cannot read whether {other[:9]} holds {head[:9]}"
        why = f"{what} {_m.READ_CITE}"
        try:
            self.fetch_pull_heads(what)
            refs = []
            for x in (head, other):
                if _m.re.fullmatch(r"[0-9a-f]{40}", x):
                    lacking = self.fetch_commit(x)
                    if lacking is not None:
                        raise _m.Stop(f"{why}: the commit {x[:9]} is not in this clone and no remote gave it: {lacking}")
                    refs.append(x)
                    continue
                if x not in self.branches_fetched:
                    self.branches_fetched[x] = _m.git(root, "fetch", "-q", "origin", _m.branch_refspec(x))
                if self.branches_fetched[x][0]:
                    raise _m.Stop(f"{why}: git fetch of {x} failed: {' '.join(self.branches_fetched[x][1].split())[:300]}")
                refs.append(f"refs/remotes/origin/{x}")
            got = _m.ancestor(root, refs[0], refs[1])
        except (OSError, _m.subprocess.TimeoutExpired) as e:
            raise _m.Stop(f"{why}: {e}")
        if got is None:
            raise _m.Stop(f"{why}: git could not tell (a shallow clone or a missing object)")
        return got

    def commit_read(self, sha):
        """-> (parents, tree) of the commit `sha`: its parent shas in order (first parent first) and its tree sha, None when the read names none.
        One read of commits/<sha>. Any failed read raises Stop."""
        c, out = self.api(f"commits/{sha}")
        try:
            if c:
                raise ValueError(out)
            got = _m.json.loads(out)
            return [p["sha"] for p in got["parents"]], got.get("commit", {}).get("tree", {}).get("sha")
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise _m.Stop(f"cannot read the parents of {sha[:9]} {_m.READ_CITE}: {e}")

    def commit_parents(self, sha):
        """-> the parent shas of the commit `sha`, in order (first parent first): one read of commits/<sha> (commit_read). Any failed read raises Stop."""
        return self.commit_read(sha)[0]

    def ruleset_names(self):
        """-> the check names that the base's ruleset requires: every context of every required_status_checks rule that applies to the base,
        in order, once each. None when no rule requires a check, which hands the names to the classic protection. Reads rules/branches/<base>, every page
        (pages: one call when one page holds them), which answers [] when no ruleset applies. Any failed read, of any page, raises Stop (a NetStop stays a NetStop), an HTTP 404 included:
        the classic list is no stand-in for an unread ruleset, and a check rule on a page not read would be a check not required."""
        remedy = f"cannot read the rules of {self.base} {_m.PIN_CITE}. Set merge.requiredChecks to a list of check names."
        try:
            rules = self.pages(f"rules/branches/{self.base}")
        except _m.NetStop:
            raise  # a network error is no unreadable ruleset: the pinned check and the caller stop on it
        except _m.Stop as e:
            raise _m.Stop(f"{remedy}\n{e}")
        self.rules_read = (self.base, rules)  # queue_rule reads the same list, so a run reads the base's rules once
        try:
            names = [s["context"] for r in rules if isinstance(r, dict) and r.get("type") == "required_status_checks" for s in r["parameters"]["required_status_checks"]]
        except (KeyError, TypeError):
            raise _m.Stop(f"{remedy}\n{rules}")
        return list(dict.fromkeys(names)) or None

    def queue_rule(self):
        """-> the base's merge_queue rule (the rule entry of rules/branches/<base>), or None when the base has none. Read under every merge.requiredChecks value, kept for the run
        (confirm turns the read memo off, so the list is kept here). Any failed read raises Stop: a queue that cannot be read must not fall back to the PUT."""
        if self.rules_read is None or self.rules_read[0] != self.base:
            try:
                rules = self.pages(f"rules/branches/{self.base}")
            except _m.NetStop:
                raise
            except _m.Stop as e:
                raise _m.Stop(f"cannot read the rules of {self.base}, so whether it has a merge queue is unknown {_m.QUEUE_CITE}. Nothing was claimed or pushed.\n{e}")
            self.rules_read = (self.base, rules)
        return next((r for r in self.rules_read[1] if isinstance(r, dict) and r.get("type") == "merge_queue"), None)

    def queue_order(self):
        """-> the PR numbers in the base's merge queue, every session's, in position order (GraphQL mergeQueue entries: REST has no read of them). The first 100 entries are read,
        which is GitHub's most for max_entries_to_build, so a PR past them is past every window. Any failed read raises Stop: a cloud session answers GraphQL with HTTP 403
        (route graphql-gh-api-cloud), and an unreadable queue frees nothing."""
        query = ("query($owner: String!, $name: String!, $branch: String!) { repository(owner: $owner, name: $name) { mergeQueue(branch: $branch) "
                 "{ entries(first: 100) { nodes { position pullRequest { number } } } } } }")
        owner_name = self.repo.split("/", 1) if self.repo else ["{owner}", "{repo}"]  # gh fills the two placeholders from the repo of the working directory
        flag = "-f" if self.repo else "-F"
        c, out = self.gh(["api", "graphql", "-f", f"query={query}", flag, f"owner={owner_name[0]}", flag, f"name={owner_name[1]}", "-f", f"branch={self.base}"], self.cwd)
        if c:
            raise _m.Stop(f"cannot read the merge queue of {self.base} {_m.QUEUE_CITE}: {out}")
        try:
            nodes = _m.json.loads(out)["data"]["repository"]["mergeQueue"]["entries"]["nodes"]
            return [n["pullRequest"]["number"] for n in sorted(nodes, key=lambda n: n["position"])]
        except (ValueError, KeyError, TypeError):
            raise _m.Stop(f"cannot read the merge queue of {self.base} {_m.QUEUE_CITE}: the reply holds no entries ({out[:200]})")

    def enqueue(self, n, sha):
        """Put pull request n in the base's merge queue at head `sha` (GraphQL enqueuePullRequest, expectedHeadOid: GitHub refuses a head that moved). -> (True, "") or (False, why).
        Arms nothing else. A network error raises NetStop, never a refusal: the entry may exist."""
        return self.queue_write(n, _m.ENQUEUE_MUTATION, "-f", f"oid={sha}")

    def dequeue(self, n):
        """Take pull request n out of its base's merge queue (GraphQL dequeuePullRequest). -> (True, "") or (False, why). A network error raises NetStop, never a refusal: the entry may be gone."""
        return self.queue_write(n, _m.DEQUEUE_MUTATION)

    def queue_write(self, n, mutation, *fields):
        """Send one merge-queue mutation for pull request n, whose node id is its `id` variable. -> (True, "") or (False, why)."""
        c, out = self.api(f"pulls/{n}", memo=False)
        try:
            node = _m.json.loads(out)["node_id"] if not c else None
        except (ValueError, KeyError, TypeError):
            node = None
        if not node:
            return False, f"cannot read the node id of #{n}: {out}"
        c, out = self.gh(["api", "graphql", "-f", f"query={mutation}", "-f", f"id={node}", *fields], self.cwd)
        return (False, out) if c else (True, "")

    def queue_branch_prs(self, base):
        """-> the numbers of the pull requests that have a queue branch on `base` (the name's form: queue_runs.QUEUE_BRANCH), lowest first, every page, never the memo. GitHub makes a branch only for an
        entry in the build window, so a later entry is not in the list. A failed read, or a name of another form, is a Stop."""
        refs = self.pages(f"git/matching-refs/heads/gh-readonly-queue/{base}/pr-", memo=False)
        try:
            found = [_m.queue_runs_module().QUEUE_BRANCH.match(r["ref"].removeprefix("refs/heads/")).group(1, 2) for r in refs]
            if any(b != base for b, _ in found):
                raise ValueError("a branch of another base")
            return sorted({int(m) for _, m in found})
        except (ValueError, KeyError, TypeError, AttributeError):
            raise _m.Stop(f"the queue branch list of {base} cannot be read {_m.READ_CITE}: {refs}") from None

    @staticmethod
    def queue_events(rows):
        """-> [(id, added, row)] of the merge-queue events among the issue event `rows`, oldest first. GitHub's ids grow with time. A row of another shape raises KeyError or TypeError."""
        import ci_wake  # hooks/ci_wake.py: the one home of the two event names
        return sorted(((e["id"], e["event"] == ci_wake.QUEUE_ADDED, e) for e in rows if e["event"] in (ci_wake.QUEUE_ADDED, ci_wake.QUEUE_REMOVED)), key=lambda e: e[0])

    def last_queue_event(self, n):
        """-> (id, added) of the newest merge-queue event of pull request n, or None when it has none. Every page, never the memo. A failed read is a Stop."""
        rows = self.pages(f"issues/{n}/events", memo=False)
        try:
            events = self.queue_events(rows)
        except (KeyError, TypeError) as e:
            raise _m.Stop(f"the events of #{n} cannot be read {_m.READ_CITE}: {type(e).__name__}: {e}") from None
        return events[-1][:2] if events else None

    def recently_queued(self):
        """-> the numbers of the pull requests whose newest merge-queue event, among the repo's newest 100 issue events, is an add. One read, never the memo. A failed read is a Stop."""
        c, out = self.api("issues/events", fields={"per_page": 100}, memo=False)
        try:
            if c:
                raise ValueError(out)
            newest = {e["issue"]["number"]: added for _, added, e in self.queue_events(_m.json.loads(out))}
        except (ValueError, KeyError, TypeError) as e:
            raise _m.Stop(f"the repo's newest events cannot be read, so an entry with no queue branch is unread {_m.READ_CITE}: {type(e).__name__}: {e}") from None
        return {m for m, added in newest.items() if added}

    def cloud_queue_entries(self):
        """queue_entries for a cloud session, by REST: the queue branches, then the repo's newest events, then one read of each entry's pull request for its head. The order is by number, since a branch
        tells no position. An entry has no branch while its branch lags, or past the build window: its event shows it then, and one line names it. An event is left out when its pull request is not open on this base.
        Not seen: an entry with no branch whose add is older than the newest 100 events. Only a full build window holds one that long, and queue_clash says so."""
        entries, unseen = [], []
        branches = self.queue_branch_prs(self.base)
        for m in sorted({*branches, *self.recently_queued()}):
            try:
                pr = self.read_pr(m)
            except (ValueError, KeyError, TypeError) as e:
                raise _m.Stop(f"the pull request #{m} of the merge queue of {self.base} cannot be read {_m.READ_CITE}: {type(e).__name__}: {e}") from None
            if m not in branches:
                if pr["state"] != "OPEN" or pr["base"] != self.base:
                    continue
                unseen.append(f"#{m}")
            entries.append((m, pr["head"]))
        if unseen:
            _m.say(f"merge: {', '.join(unseen)} in the merge queue of {self.base} with no queue branch yet, read from the queue events.")
        return entries

    def queue_entries(self):
        """-> [(number, head sha)] of the base's merge-queue entries in queue order, an entry GitHub marks UNMERGEABLE (QUEUE_ENTRY_GONE) left out; [] when the base has no queue. One GraphQL read.
        A cloud session has no GraphQL (HTTP 403), so it reads the entries by REST (cloud_queue_entries). A failed read, or a queue of more than 100 entries, raises Stop."""
        if _m.os.environ.get("CLAUDE_CODE_REMOTE") == "true":
            return self.cloud_queue_entries()
        owner, _, name = (self.repo or "").partition("/")
        who = ["-F", f"owner={owner}", "-F", f"name={name}"] if name else ["-F", "owner={owner}", "-F", "name={repo}"]  # gh fills {owner} and {repo} from the working directory's repository
        c, out = self.gh(["api", "graphql", *who, "-F", f"branch={self.base}", "-f", f"query={_m.QUEUE_ENTRIES_QUERY}"], self.cwd)
        try:
            queue = _m.json.loads(out)["data"]["repository"]["mergeQueue"] if not c else None
            if queue is None and not c:
                return []
            entries = queue["entries"]
            if entries["pageInfo"]["hasNextPage"]:
                raise _m.Stop(f"the merge queue of {self.base} holds more than 100 entries, and the read takes the first 100 {_m.QUEUE_CITE}")
            return [(e["pullRequest"]["number"], e["pullRequest"]["headRefOid"]) for e in sorted(entries["nodes"], key=lambda e: e["position"]) if e["state"] != _m.QUEUE_ENTRY_GONE]
        except (ValueError, KeyError, TypeError):
            raise _m.Stop(f"cannot read the merge queue of {self.base} {_m.READ_CITE}: {out}") from None

    def fast_only(self, sha):
        """True when the head's run held the fast-PR form: its QUEUE_DEFERRED_JOB marker job ran (build D skips the suite jobs then, and only a merge group runs them). Reads the check rows of
        head_state's newest read of `sha` (ran_job), so it makes no call; a head that was not read is False."""
        return _m.ran_job(self, sha, _m.QUEUE_DEFERRED_JOB)

    def protection_names(self):
        """-> the required check names of the base: its ruleset's first (ruleset_names), else its classic branch protection's. None when neither names any
        (the classic read is an HTTP 404 that is not a network error). Through api, so the guard's -R repo and its cwd name the repo. Any other failed read
        raises Stop."""
        key = ("protection_names", self.base)
        if self.use_memo and key in self.memo:  # one read of the names a run, a 404 included: the base's protection does not change inside a run, and any write clears it
            held = self.memo[key]
            return list(held) if held else held
        names = self.ruleset_names()
        if names:
            self.memo[key] = names
            return names
        c, out = self.api(f"branches/{self.base}/protection/required_status_checks", "--jq", ".contexts")
        if c and not _m.is_net(c, out) and _m.re.search(r"\bHTTP 404\b", out):
            self.memo[key] = None
            return None
        try:
            names = _m.json.loads(out) if not c else None
            if not isinstance(names, list):
                raise ValueError
        except ValueError:
            raise _m.Stop(f"cannot read the required checks of {self.base} {_m.PIN_CITE}. Set merge.requiredChecks to a list of check names.\n{out}")
        self.memo[key] = names
        return names

    def required_names(self):
        """The required check names. Never empty, except for merge.requiredChecks "none" and "first-proof", which names no check and reads neither the ruleset nor the protection:
        GitHub's own merge call refuses a check that is still required."""
        if _m.waits_on_no_check(self.required):
            return []
        if isinstance(self.required, list):
            names = self.required
        else:
            names = self.protection_names()
            if names is None:
                raise _m.Stop(f"{self.base} has no branch protection and no ruleset that requires checks, so it names no required checks. "
                           f"Set merge.requiredChecks to a list of check names. {_m.BATCH_CITE}")
        clash = [k for k in names if k in self.ignore]
        if clash:
            raise _m.Stop("merge.ignoreChecks names a required check: " + ", ".join(clash) + ". A required check is never ignored.")
        if not names:
            raise _m.Stop(f"no required checks are named for {self.base} (merge.requiredChecks, the ruleset and the branch protection all name none). "
                       f"The tool never merges with nothing to wait for. Name the checks. {_m.BATCH_CITE}")
        return names

    def refuse_pinned_mismatch(self):
        """A pinned merge.requiredChecks list must equal a non-empty ruleset or branch protection list: a copy that drifted waits on checks no run reports (#746).
        An empty or unreadable protection leaves the pinned list in force; an unreadable one says so."""
        if not isinstance(self.required, list):  # "protection" has no copy to compare, and "none" reads no protection
            return
        try:
            held = self.protection_names()
        except _m.NetStop:
            raise
        except _m.Stop:
            held = None
        if held is None:
            _m.say(f"merge: cannot read the ruleset or the branch protection of {self.base}, so the pinned merge.requiredChecks list is not compared with it.")
        elif held and set(held) != set(self.required):
            raise _m.Stop(f"merge.requiredChecks pins {', '.join(self.required)}, but the ruleset or branch protection of {self.base} requires {', '.join(held)} {_m.PIN_CITE}. "
                       'Set merge.requiredChecks to "protection" so the protection list is the one source.')

    # A check run's conclusion (clear_rule.CONCLUSION_BUCKET), and a commit status's state, to the bucket the tool judges. A run that is not completed is pending. Any other value is a fail.
    STATE_BUCKET = {"success": "pass", "pending": "pending"}

    def checks(self, n, warn=True, sha=None):
        """-> {check name: [(bucket, link), ...]}, every entry kept: the check runs of the head AND its commit statuses, all pages of each. A check that
        exists only as a status counts. The combined status is never read: its state says "pending" for a commit with no statuses.
        `sha` is the head the caller already read; with none, the head of the pull request `n` is read. The same read judges time against each job's cap (`job_caps`, from the workflow files of this checkout). This repo's workflows set no cap, so there it finds none and warns of none; the read is for a repo that sets `timeout-minutes`. With `warn`, a job over 70% of its cap prints one line.
        A read that must print nothing passes warn=False: the guard's `head_read` shares stdout with the guard's JSON, and the preview builds its lines first.
        Where a cap is set, a cancelled check that ran its full cap gets the bucket "timed out ... re-cap or split", so it reads red and apart from a test failure. A pending job has no end time and is skipped.
        Per check name the newest run of a workflow is judged: an older run's red row drops when the newest run of that workflow passed or is pending on that name (`superseded`); statuses and rows with no run link stay."""
        sha = sha or self.pr(n)["head"]
        rows = []
        for r in self.pages(f"commits/{sha}/check-runs", "check_runs"):
            rows.append(self.run_row(r, r.get("details_url")))
        for s in self.pages(f"commits/{sha}/status", "statuses"):
            rows.append({"name": s["context"], "bucket": self.STATE_BUCKET.get(s["state"], "fail"), "status": True, "link": s.get("target_url")})
        return self.buckets(rows, warn, sha)

    def failed_attempts(self, sha):
        """-> the entries "name: fail link" of every failed attempt of every job on `sha`, from the check runs read with filter=all (the older attempts of a re-run too; `checks` reads the latest attempt of each job only). Only confirm's live-head gate reads it, for a proof whose latest rows are all cancels. A failed read is a Stop, never an empty list."""
        rows = [self.run_row(r, r.get("details_url")) for r in self.pages(f"commits/{sha}/check-runs", "check_runs", fields={"filter": "all"})]
        return [f"{d['name']}: {d['bucket']} {d['link'] or ''}".strip() for d in rows if d["bucket"] == "fail"]

    DRAFT_WORKFLOW = ".github/workflows/lane-touched-tests.yml"  # the workflow whose rows the judge reads; a head without it has no draft run to wait for
    DRAFT_TOUCHED = "touched"  # the job of lane-touched-tests.yml that selects the touched tests; it runs none
    DRAFT_TEST_JOB = _m.re.compile(r"run \((windows|macos|ubuntu)")  # its test jobs, one per system: Windows, macOS and Linux
    DRAFT_OK = ("success", "skipped", "neutral")

    def draft_run_state(self, sha):
        """-> (state, lines): the verdict of the draft's lane-touched-tests run on the head `sha`, from ONE read of its check runs (no statuses).
        "fail": the `touched` job or a test job (Windows, macOS or Linux) finished with a conclusion other than success, skipped or neutral; `lines` name each job and its link.
        "wait": one of those jobs has not finished. "unknown": no `touched` job is on `sha`, so no run was judged for this head (a run of an older head is never read),
        or `touched` was skipped, as a never-drafted or ready lane's is: no touched test ran, so there is no proof.
        "pass": `touched` succeeded and every test job that ran succeeded or was skipped. Of rows that share a name (a re-run), the newest id counts: a re-run that passed clears the old failure."""
        newest = {}
        for r in self.pages(f"commits/{sha}/check-runs", "check_runs"):
            name = r.get("name") or ""
            if name == self.DRAFT_TOUCHED or self.DRAFT_TEST_JOB.match(name):
                if name not in newest or (r.get("id") or 0) > (newest[name].get("id") or 0):
                    newest[name] = r
        failed = [f"{n}: {r.get('conclusion')} {r.get('html_url') or r.get('details_url') or '(no link)'}"
                  for n, r in sorted(newest.items()) if r.get("status") == "completed" and r.get("conclusion") not in self.DRAFT_OK]
        if failed:
            return "fail", failed
        waiting = [f"{n}: not finished {r.get('html_url') or r.get('details_url') or '(no link)'}" for n, r in sorted(newest.items()) if r.get("status") != "completed"]
        if waiting:
            return "wait", waiting
        if self.DRAFT_TOUCHED not in newest:
            return "unknown", [f"no `{self.DRAFT_TOUCHED}` job (lane-touched-tests) has run on {sha[:9]}"]
        if newest[self.DRAFT_TOUCHED].get("conclusion") == "skipped":
            return "unknown", [f"the `{self.DRAFT_TOUCHED}` job (lane-touched-tests) was skipped on {sha[:9]}, so no touched test ran: {newest[self.DRAFT_TOUCHED].get('html_url') or newest[self.DRAFT_TOUCHED].get('details_url') or '(no link)'}"]
        return "pass", []

    READY_FLOW = "checks"  # the `name:` of .github/workflows/checks.yml: its lint jobs hold the ready rows, and a draft run runs them (ci-scope.sh: pr_full false on a draft)

    def draft_ready_rows(self, sha, groups):
        """-> {declared row: (verdict, link)} for the ready rows the newest checks run of the head `sha` ran, from one runs read and one jobs read, or None when that run is not finished
        (a head with no run reads {}: draft_step refuses the one and runs the rows for the other). `groups` is ready_job_groups of the
        rows asked for. A row is read when its job finished with success or failure and holds a step of the row's bare name: step success is "pass", failure is "fail", and skipped
        is "skip" only in a job that succeeded (CI's scope job skipped the step for the diff, as `ci-job --scoped` does here). Any other row is left out, so the caller runs it here:
        no run of the head, a run not finished, a job skipped, cancelled or missing, a step missing or cancelled, a skipped step in a failed job. A failed read is a Stop, never an empty answer.
        Limit: a step that exits 2 shows `failure` on GitHub, so a row read here reads `fail` where a local run reads `unknown`, and the job log holds the step's UNKNOWN line."""
        runs = [r for r in self.runs(sha) if r.get("name") == self.READY_FLOW and r.get("event") == "pull_request"]
        if not runs:
            return {}
        run = max(runs, key=lambda r: r.get("databaseId") or 0)
        if run.get("status") != "completed":
            return None
        jobs = {}
        for j in self.pages(f"actions/runs/{run['databaseId']}/jobs", "jobs"):  # a re-run's newest attempt counts, as in draft_run_state
            if j.get("name") not in jobs or (j.get("id") or 0) > (jobs[j["name"]].get("id") or 0):
                jobs[j["name"]] = j
        read, names = {}, _m.check_names(getattr(self, "cwd", None))
        for job, group in groups.items():
            j = _m.row_of(jobs, names, job)  # the ready rows name a job by its id
            if not j or j.get("conclusion") not in ("success", "failure"):
                continue
            steps = {st.get("name"): st for st in j.get("steps") or []}
            for declared, bare in group:
                got = (steps.get(bare) or {}).get("conclusion")
                verdict = "pass" if got == "success" else "fail" if got == "failure" else "skip" if got == "skipped" and j["conclusion"] == "success" else None
                if verdict:
                    read[declared] = (verdict, j.get("html_url") or run.get("url") or "")
        return read

    RECORDS_BODY_CONTEXT = "records-body"  # the commit status the body-edit workflow (.github/workflows/pr-body-records.yml) posts on the PR head: its description is `body-sha256:<hex>`
    RECORDS_BODY_CREATOR = "github-actions[bot]"  # who posts it with the job's GITHUB_TOKEN; unverified against a live reply, and a wrong login only leaves the row to run here
    RECORDS_BODY_HASH = "body-sha256:"

    def records_body_status(self, sha):
        """-> (state, description, link) of the newest commit status of context RECORDS_BODY_CONTEXT on `sha`, or None when it has none or its creator is not RECORDS_BODY_CREATOR. One read of the statuses list
        (newest first, which carries `creator`; the combined status the other reads use does not). A newer status of that context from another author hides an older one of ours: the row then runs here. A failed read is a Stop."""
        for s in self.pages(f"commits/{sha}/statuses"):
            if s.get("context") == self.RECORDS_BODY_CONTEXT:
                if (s.get("creator") or {}).get("login") != self.RECORDS_BODY_CREATOR:
                    return None
                return s.get("state"), s.get("description") or "", s.get("target_url") or ""
        return None

    def superseded(self, items, sha):
        """`items` ((row, bucket) pairs) less the rows of an older workflow run, judged per check name against the newest run (largest id) of the same workflow on `sha`.
        A red row (fail or timeout) of ANY older run drops when the newest run of that workflow has a pass row of the same check name, or a pending one (it holds the wait,
        then judges). The older run may have failed, timed out or been cancelled: a re-run or a new push that passes clears it, as the Checks tab shows. The newest run's red row
        stays red; a skipped or absent row there never clears an older red; a different workflow never clears it. A cancelled older run also drops its cancel, skip and pending
        rows, which a concurrency group leaves beside its failing always() fan-in job. A row's run is the id in its link; a status has none and stays. The runs are read only when the
        rows link more than one run. A failed runs read drops nothing: no run is known to be older, so red stays red, never green-washed."""
        run_of = [(m.group(1) if (m := _m.re.search(r"/actions/runs/(\d+)/", d.get("link") or "")) and not d.get("status") else None) for d, _ in items]
        if len(set(run_of) - {None}) < 2:
            return items
        try:
            runs = self.runs(sha)
        except _m.NetStop:
            raise
        except _m.Stop:
            return items
        runs = [r for r in runs if r.get("databaseId") and r.get("workflowDatabaseId")]
        newest = {}
        for r in runs:
            newest[r["workflowDatabaseId"]] = max(newest.get(r["workflowDatabaseId"], 0), r["databaseId"])
        flow = {str(r["databaseId"]): r["workflowDatabaseId"] for r in runs}
        gone = {str(r["databaseId"]) for r in runs if r.get("conclusion") == "cancelled" and newest[r["workflowDatabaseId"]] > r["databaseId"]}
        cleared = {(rid, d["name"]) for (d, bucket), rid in zip(items, run_of) if bucket in ("pass", "pending") and rid}
        keep = []
        for (d, bucket), rid in zip(items, run_of):
            red = bucket == "fail" or bucket.startswith("timed out")
            if rid in gone and not red and bucket != "pass":
                continue
            if red and rid in flow and newest[flow[rid]] > int(rid) and (str(newest[flow[rid]]), d["name"]) in cleared:
                continue
            keep.append((d, bucket))
        return keep

    def run_row(self, r, link):
        """A check run, or an Actions job (the same fields), as the row `buckets` judges (clear_rule.run_row, the one home)."""
        return _m.load_clear_rule().run_row(r, link)

    def cap_minutes(self):
        """-> {job id or name: timeout-minutes} from the workflow files of this checkout, for the cap a job is judged against. {} when none is readable: the cap is advice, never a stop."""
        try:
            flow = _m.workflow_dir(self.cwd)
            return _m.job_caps(p.read_text(encoding="utf-8") for p in sorted(flow.glob("*.y*ml"))) if flow else {}
        except (OSError, ValueError):
            return {}

    def buckets(self, rows, warn=True, sha=None):
        """-> {name: [(bucket, link), ...]} of check rows, a cancel that ran its full cap turned into the timeout bucket. See checks.
        With `sha`, the red rows an older run left behind are dropped after that judgment (see `superseded`), so a timeout is told from a cancel."""
        caps, clear_rule = self.cap_minutes(), _m.load_clear_rule()
        items = []
        for d in rows:
            link, cap, used = d.get("link") or "", caps.get(d["name"]), clear_rule.job_minutes(d)
            bucket = clear_rule.capped(d["bucket"], cap, used)
            if bucket == d["bucket"] and warn and cap and used is not None and used > 0.7 * cap and (d["name"], link) not in self.warned:
                self.warned.add((d["name"], link))
                _m.say(f"job {d['name']}: {round(used)} of {cap} min; raise the cap from measured runs, or split its slowest suite")
            items.append((d, bucket))
        got = {}
        for d, bucket in (self.superseded(items, sha) if sha else items):
            got.setdefault(d["name"], []).append((bucket, d.get("link") or ""))
        return got

    def required_only(self, pending, names):
        """-> (held, dropped) from the pending list of the checks read. Held: a pending check named in `names`, and every `workflow <name>` run
        not shown to be a workflow without a required job. A run is dropped only when its name is the top-level `name:` of a local workflow
        file that was read, whose line scan found jobs, and that defines none of `names`. An unknown run name, an empty or unreadable folder
        and a file whose scan finds no job all hold: a failed read never loosens the wait. Dropped: every other pending check or run."""
        runs = [x for x in pending if x.startswith("workflow ") and x not in names]
        by_name = {}
        if runs:
            try:
                flow = _m.workflow_dir(self.cwd)
                for p in sorted(flow.glob("*.y*ml")) if flow else ():
                    run_name, jobs = _m.workflow_name(p.name, p.read_text(encoding="utf-8"))
                    by_name.setdefault(run_name, []).append(jobs)
            except (OSError, ValueError):
                by_name = {}
        wanted = set(names)
        dropped = {x for x in runs if (found := by_name.get(x[len("workflow "):])) and all(jobs and not jobs & wanted for jobs in found)}
        held = [x for x in pending if x in names or (x in runs and x not in dropped)]
        return held, [x for x in pending if x not in held]

    def runs(self, sha):
        """The workflow runs of `sha`, less the ignored ones. Kept in the GET memo for the run, so superseded, head_state and run_state read a head's
        list once; any write through api clears it, and a merge under the lock (use_memo off) reads it fresh. A failed read is never kept.
        One REST read, `GET actions/runs` with head_sha and per_page 100, through api: the App's token carries it (APP_ROUTES), a refusal goes again as the owner. REST's names
        are mapped to the fields `gh run list` gave, which the callers read (a run in progress has a null conclusion in REST, and "" from gh run list); created_at and event are for the idle red rule (idle_prs.py)."""
        key = ("runs", sha)
        if self.use_memo and key in self.memo:
            return list(self.memo[key])
        c, out = self.api("actions/runs", fields={"head_sha": sha, "per_page": 100}, memo=False)
        try:
            if c:
                raise ValueError(out)
            # copy-of: merge/test_idle_prs.py: the tests build the same row shape by hand, so a change of the shape here shows red there (RunsViaApp pins it)
            runs = [{"status": r["status"], "conclusion": r["conclusion"] or "", "name": r["name"], "workflowDatabaseId": r["workflow_id"],
                     "databaseId": r["id"], "createdAt": r["created_at"], "event": r["event"]} for r in _m.json.loads(out)["workflow_runs"]]
        except (ValueError, KeyError, TypeError):
            raise _m.Stop("GET actions/runs failed " + _m.READ_CITE + ": " + out)
        runs = [r for r in runs if r["name"] not in self.ignore]
        if self.use_memo and not c:
            self.memo[key] = runs
        return list(runs)

    def run_state(self, sha):
        """-> (red, pending) from the workflow runs of `sha`. A run that is not completed holds the wait even
        when its jobs are not listed as checks yet. Success, skipped and neutral pass, but see judge_runs."""
        return self.judge_runs(self.runs(sha))

    @staticmethod
    def judge_runs(runs):
        """-> (red, pending) from a list of workflow runs, newest first. Pending: any run not completed, even an
        older one. Red: judged on the newest run per workflow name, after a skipped run is dropped when another run
        of that name is not skipped (a skip never outranks a run that ran), and after a cancelled run is dropped when another run
        of that name ran, completed or in progress (concurrency cancels one of two same-second runs; a cancelled run alone stays red). Success, skipped and neutral pass, but when
        every run is completed/skipped and none is pending, no job ran on this head: red (GitHub counts a
        skipped job as passing, so required checks miss it)."""
        pending = [f"workflow {r['name']}" for r in runs if r["status"] != "completed"]
        ran = {r["name"] for r in runs if r["conclusion"] != "skipped"}
        runs = [r for r in runs if not (r["conclusion"] == "skipped" and r["name"] in ran)]
        live = {r["name"] for r in runs if r["conclusion"] not in ("skipped", "cancelled")}
        runs = [r for r in runs if not (r["conclusion"] == "cancelled" and r["name"] in live)]
        runs = list({r["name"]: r for r in reversed(runs)}.values())[::-1]
        red = [f"workflow {r['name']}: {r['conclusion']}" for r in runs if r["status"] == "completed" and r["conclusion"] not in ("success", "skipped", "neutral")]
        if runs and not pending and all(r["conclusion"] == "skipped" for r in runs):
            red = [f"workflow {r['name']}{_m.NO_JOB_RAN}" for r in runs]
        return red, pending

    BASE_EVENTS = _m.json.loads(_m.pathlib.Path(_m.ALARM_EVENTS).read_text())  # event -> group; the runs of the base's own commits, a dispatch being the tool's own remedy. The groups judge apart, except for the cross-group clears in base_state (a failed run, a cancelled run). The CI alarm reads the same file and the failed-run clear; a cancelled run never alarms

    def base_state(self, base, flows):
        """-> (verdict, detail) for the red-main check (decision no-merge-onto-red-main): green, red, or unknown.
        The judgment is clear_rule.judge, the one home of the selection (which runs of the base decide, what clears a red run, what makes a job red, which run broke the base, what an
        empty run is); the CI alarm calls the same file. Here: the base's runs read from GitHub (base_runs: one page for each judged event; `flows` are the workflow paths on the base), the jobs and the workflow file
        at a run's head read when the judgment asks (one read each; a failed read is unknown, with GitHub's own words), and the verdict's words. One page for each event, never every page: the
        base's history is long. A run that did not succeed costs one jobs read, and a clear candidate one more; so does a cancelled run that a newer run of its group is above (superseded_run). A newest-first walk of the push group's green runs costs one jobs read each,
        down to the first that is not empty.
        A cancelled run with no red job that nothing clears keeps its line, in the unknown detail and beside a red verdict. It is named with `gh run rerun <id> --failed` (the passed jobs stay), or with the plain `gh run rerun <id>` when no job of it failed or was cancelled, only when its
        `head_sha` is the head_sha of the newest run on the page read (any status, any event in BASE_EVENTS, among the lists `base_runs` reads): runs on the base start at its head, and a re-run tests the run's own commit. Never named for a run with a red job or a re-run in flight.
        A red verdict's detail also holds breaking_line's segment for each red run judged (one per file and group), the head group's first: the first red run with a green parent, as a re-run to try (a first red) or as the breaking merge (red again on its re-run).
        A red verdict also leaves `self.base_facts` for revert_proven, as data the prose cannot carry: `blamed` (the full head shas of the breaking merges, each with the heads of the replaced runs between it and its green parent), `red` (red runs judged),
        `others` (red entries without a run, cancelled runs and re-runs in flight beside the red), `head` (the head sha of the newest run read) and `red_heads` (the head sha of each red run judged), `red_ids` (the id of each red run judged), `red_jobs` (per red run, the names of its red jobs; empty for a run that ended red with no red job) and `cancelled` (the segment of each cancelled run, with its re-run; red_base prints them on the merge line). Every other verdict leaves it None."""
        self.base_facts = None  # a red verdict sets it below; any other verdict, and any stop, leaves it None
        if _m.waits_on_no_check(self.required):  # a repo with "none" runs no CI, so the base's runs are not read, whatever they hold (decision private-repos-no-ci); "first-proof" reads no run of the base either
            return "green", ""
        failed = []  # the stop of the first failed read: the judgment sees None and ends unknown, and the detail is that stop's words
        read = {}  # run id -> its jobs, kept so a cancelled run's segment counts them without a second read

        def jobs_of(r):
            if r["id"] in read:
                return read[r["id"]]
            try:
                read[r["id"]] = self.pages(f"actions/runs/{r['id']}/jobs", "jobs")
                return read[r["id"]]
            except _m.Stop as e:
                failed.append(e)

        def ran(r):  # -> what the cancelled run's jobs did, from the read the judgment made; "" when that read is not kept
            jobs = read.get(r["id"])
            if jobs is None:
                return ""
            passed = sum(1 for j in jobs if j.get("conclusion") == "success")
            stopped = [j["name"] for j in jobs if j.get("conclusion") == "cancelled"]
            return f": {passed} {'job' if passed == 1 else 'jobs'} passed" + (f", cancelled: {', '.join(stopped)}" if stopped else "")

        def text_of(n):  # the workflow file at n's head; a failed or empty read is a stop, never a text
            path, ref = n["path"].split("@")[0], n.get("head_sha")
            try:
                c, out = self.api(f"contents/{path}", "-H", "Accept: application/vnd.github.raw+json", fields={"ref": ref})
            except _m.Stop as e:
                failed.append(e)
                return None
            if c or not out:
                failed.append(_m.Stop(f"reading {path} at {str(ref)[:9]} from GitHub failed, so the clear is unknown (decision no-merge-onto-red-main): {out}"))
                return None
            return out

        def where(r):
            return f"run {r['id']} of {r['name']} at {str(r.get('head_sha'))[:9]} ({r.get('html_url')})"

        def rerun_of(r):  # -> the sentence naming a cancelled run's re-run on the base's head (owner, 16:11 CST Dec 1, 2026, ruling 27c): failed-only only beside a red run in the same verdict and when a job of the run failed, timed out or was cancelled; else the plain re-run (a lone cancelled run, a run with no such job, a run whose jobs were not read)
            jobs = read.get(r["id"])
            if judgment.red and jobs is not None and any(j.get("conclusion") in ("cancelled", "failure", "timed_out") for j in jobs):
                return f". `{_m.RERUN_REMEDY} {r['id']} {_m.RERUN_FAILED_ONLY}` re-runs that run's failed and cancelled jobs on its own commit, which is the base's head"
            return f". `{_m.RERUN_REMEDY} {r['id']}` re-runs every job of that run on its own commit, which is the base's head (a failed-only re-run is named only for a cancelled run beside a red run in the same verdict)"
        try:
            clear_rule = _m.load_clear_rule()
            c, out = _m.base_runs(self, base)
            if c:
                raise _m.Stop(out)
            judgment = clear_rule.judge(out, flows, self.ignore, self.cap_minutes(), jobs_of, text_of)
            if failed:
                raise failed[0]
            if judgment.verdict == "unknown" and not (judgment.unknown or judgment.cancelled):  # a read gave None with no stop recorded: never a green
                raise _m.Stop("a read of the base's jobs or workflow file failed, so the verdict is unknown (decision no-merge-onto-red-main)")
            red = [f"{where(e.run)}: " + "; ".join(e.lines) if e.lines else f"{where(e.run)} ended {e.run['conclusion']} with no red job" for e in judgment.red]
            unknown = [f"run {r['id']} of {r['name']} {_m.RERUN_IN_FLIGHT} (attempt {r['run_attempt']}, {r['status']}) at {str(r.get('head_sha'))[:9]} ({r.get('html_url')})" for r in judgment.unknown]
            cancelled = [f"{where(r)} {_m.CANCELLED_NO_RED}{ran(r)}" + (rerun_of(r) if r.get("head_sha") and r["head_sha"] == judgment.base_head else "") for r in judgment.cancelled]
            blame = [s for s in (self.breaking_line(judgment.judged, r, judgment.replaced.get(r["id"], ())) for r in judgment.order) if s]
        except (_m.Stop, ValueError, KeyError, TypeError, AttributeError, ImportError) as e:
            return "unknown", " ".join(str(e).split())
        if red:
            self.base_facts = {"blamed": judgment.blamed, "red": len(red), "others": len(cancelled) + len(unknown), "head": judgment.base_head,
                               "red_heads": [e.run.get("head_sha") for e in judgment.red], "red_ids": [e.run["id"] for e in judgment.red], "red_jobs": [e.names for e in judgment.red], "cancelled": cancelled}
            return "red", " | ".join(red + blame + cancelled)
        return ("unknown", " | ".join(unknown + cancelled)) if unknown or cancelled else ("green", "")

    def red_jobs(self, job_rows):
        """-> (got, red, names) for the jobs of one finished run, as clear_rule.red_jobs judges them against this checkout's caps and ignore list: `got` is the buckets' {job: [(bucket, link)]}; `red` the lines of its red jobs; `names` the red jobs' names, sorted.
        The one home of what makes a job of a main run red is clear_rule: base_state and main_run_verdict both read it."""
        return _m.load_clear_rule().red_jobs(job_rows, self.cap_minutes(), self.ignore)

    def breaking_line(self, judged, newest_red, replaced=()):
        """The breaking merge of a red base (decision no-merge-onto-red-main, the revert route), read from the page base_state already read: -> a detail
        segment, or None. `judged` is newest first. The first red run with a green parent is clear_rule.breaking_run's walk from `newest_red`; a run not completed (a re-run in flight)
        stops the walk with a segment that says the breaking run is unknown. With no green parent on the page (a lone red run, or a page that is red to its end) nothing is named.
        A first red (`run_attempt` 1) is not blamed: its segment names `gh run rerun <id> --failed`, and red_base puts that before the reason flag, because a
        flaky run is the likelier cause. Red again on a re-run (`run_attempt` above 1), the segment names the run's commit and its pull request, read from
        the number in the head commit's first line: `Merge pull request #N` for a merge commit, `(#N)` last for a squash. A schedule run names neither, and its first-red text promises no blame: it tests the head at run time.
        `replaced` is the runs replaced inside the breaking merge's span (clear_rule.replaced_in_span, from the judgment); a blamed segment names each one's commit (replaced_note)."""
        clear_rule = _m.load_clear_rule()
        first, going = clear_rule.breaking_run(judged, newest_red)
        if going:
            return f"the run that broke the base is unknown: run {going['id']} (attempt {going.get('run_attempt')}) is still going, so the walk to the first red run after a green one stops there. Run again once it ends"
        if first is None:
            return None
        sha = str(first.get("head_sha"))[:9]
        if not clear_rule.blames(first):
            if (first.get("run_attempt") or 1) <= 1:
                return (f"run {first['id']} is the first red run after a green one, at {sha}: `{_m.RERUN_REMEDY} {first['id']} {_m.RERUN_FAILED_ONLY}` re-runs its failed jobs, "
                        + ("and as a schedule run it is never blamed on a commit, even if that re-run is red again" if first["event"] == "schedule"
                           else "and it is blamed on its pull request only if that re-run is red again"))
            return (f"run {first['id']} is a schedule run, red again on its re-run: it tested the base's head when it ran, so no commit or pull request is named for it")
        head = (first.get("head_commit") or {}).get("message") or first.get("display_title") or ""
        n = _m.pull_number_in_title(head.splitlines()[0] if head else "")
        return f"{_m.BREAKING_MERGE} commit {sha} (run {first['id']}, red again on its re-run), " + (f"pull request #{n}" if n else "no pull request number in its message") + _m.replaced_note(replaced)

    @staticmethod
    def settle(red, pending, r_red, r_pending):
        """Join the checks' and the runs' (red, pending). Anything still pending holds the wait, so a
        "no check ran" or "no job ran" red is dropped: the run the remedy just started is not refused."""
        red, pending = red + r_red, pending + r_pending
        return ([x for x in red if "no check ran" not in x and "no job ran" not in x] if pending else red), pending

    @staticmethod
    def classify(got, names, ignore=None, branch="<branch>"):
        """-> (red, pending, ignored). Every check on the head counts, required or not. Red: any bucket
        that is not pass, skipping or pending (fail, cancel, and any bucket gh adds later: closed).
        A cancel entry is dropped when another entry of that name is pass or pending (another run ran; concurrency cancels one of two
        same-head runs; a cancel beside only a skip or alone stays red; a fail or timeout is never dropped).
        Also red: a head with entries where none is pass or pending (all skipping): no check ran on it,
        unless something is pending. `branch` names the PR branch the remedy says not to dispatch on. A dispatch run skips DRAFT_SKIP_CHECK, so when it is
        required the remedy names `gh pr ready` or a new push, not a dispatch. A workflow with no `ready_for_review` trigger starts no run at ready, so the remedy says so.
        Pending: a pending entry, or a required name with no entry, or, when nothing is red, a required DRAFT_SKIP_CHECK whose
        entries are all skipping (a draft run on the same head skipped it; no run has passed it yet). Any other required
        name that only skipped reads green. `ignore` maps a name to its reason:
        those checks are left out of red and pending, and named in `ignored`."""
        ignore = ignore or {}
        live = {k: rows for k, rows in got.items() if k not in ignore or k in names}
        live = {k: ([r for r in rows if r[0] != "cancel"] if any(r[0] in ("pass", "pending") for r in rows) else rows) for k, rows in live.items()}
        red = [f"{k}: {b} {l}".strip() for k, rows in live.items() for b, l in rows if b not in ("pass", "skipping", "pending")]
        pending = sorted({k for k, rows in live.items() if any(b == "pending" for b, _ in rows)} | {k for k in names if not got.get(k)})
        if live and not red and not pending and not any(b == "pass" for rows in live.values() for b, _ in rows):
            fix = ("Mark the PR ready, or push anew if the PR is ready. If marking it ready starts no run (a workflow with no `ready_for_review` trigger), push anew, or close and reopen the PR" if _m.DRAFT_SKIP_CHECK in names
                   else f"Do not dispatch on `{branch}`. Either push anew after you mark the PR ready, or {_m.EMPTY_COMMIT_ROUTE}")
            fix += f". {_m.READY_ROUTES}"
            red = [f"{_m.NO_CHECK_RAN}. {fix}"]
        if not red and _m.DRAFT_SKIP_CHECK in names and live.get(_m.DRAFT_SKIP_CHECK) and all(b == "skipping" for b, _ in live[_m.DRAFT_SKIP_CHECK]):
            pending = sorted(set(pending) | {_m.DRAFT_SKIP_CHECK})
        ignored = [f"{k} ({ignore[k]}): " + "/".join(sorted({b for b, _ in rows})) for k, rows in got.items() if k in ignore]
        return red, pending, ignored

    def head_state(self, n, sha=None, needs_proof=False):
        """One read of the head's own checks and workflow runs, for the preview and for rule M3: green, pending: <what still holds>, or red: <name>. Reads only, never waits.
        The judgment is the wait's: any red check or run, required or not, is red; a pending check holds only when it is required, and a pending run holds
        unless `required_only` shows its workflow has no required job (so a failed run is refused, an ignored workflow does not block, and a pending run of the required
        workflow is not green). A required check with no row yet reads pending.
        `sha` is a head the caller already read (the review list has it from the pull request list); with none, the pull request is read.
        A failed read, a network fault included, is "unknown (...)": the caller never reads it as green.
        Under merge.requiredChecks "none" or "first-proof" it reads no check and no run, and is green, unless `needs_proof`: a repo with "none" runs no CI (decision private-repos-no-ci).
        `needs_proof` (confirm, the preview's head checks line and the ready pass, from needs_head_proof): the one required check is the ROLLUP_JOB rollup, and the read is made whatever the host holds."""
        if _m.waits_on_no_check(self.required) and not needs_proof:
            return "green"
        try:
            sha = sha or self.pr(n)["head"]
            got = self.checks(n, warn=False, sha=sha)
            names = [_m.ROLLUP_JOB] if needs_proof else self.required_names()
            self.head_rows[sha] = got
            red, pending, ignored = self.classify(got, names, self.ignore, self.branch)
            r_red, r_pending = self.run_state(sha)
        except _m.Stop as e:
            return f"unknown ({e})"
        held = self.required_only(pending + r_pending, names)[0]
        red = self.settle(red, held, r_red, [])[0]  # a held pending read drops "no check ran": the run the remedy just started is not refused
        s = "red: " + "; ".join(red) if red else "pending: " + ", ".join(held) if held else "green"
        return s + (" (ignored: " + "; ".join(ignored) + ")" if ignored else "")

    def batch_member_runs(self, members, heads):
        """-> (kept, left): `members` split by the runs of the queued head `heads[n]` of each one (the head the review list read; no live pull is re-read). The one home of that decision: `combine_train.py --build` (with or without a queue file) and combine_hint both call it.
        left is [(n, line, unknown)] in member order. A member whose head has a failed job leaves, named by that job's entry ("name: fail link"). A job that merge.ignoreChecks names is no failure, the reading `merge` itself makes (ignore_checks). A cancelled job is not named, and a head whose only
        red is cancels stays in, as head_check_failed reads a head. A head with green, pending or no runs stays. A failed read of a head's runs leaves it too, as unknown (`unknown` True), never green or red.
        Under merge.requiredChecks "none", read from the base's stamp in self.cwd, no run is read and no member leaves (decision private-repos-no-ci). "first-proof" has CI live on the base, so its members' runs are read (decision merge-needs-current-base). A stamp that cannot be read raises Stop.
        Cost: one fetch of the base (load_config); then per member the reads of `checks`: two gh calls (the head's check runs and its commit statuses, one page each), and one more (actions/runs) when its rows link more than one workflow run. Nothing is kept."""
        with _m.contextlib.redirect_stdout(_m.io.StringIO()):  # load_config says its defaults; only requiredChecks and ignoreChecks are read here
            cfg = _m.load_config(self.cwd, self.base, _m.DEFAULT_CONFIG, " " + _m.BATCH_CITE)
        if cfg["merge"].get("requiredChecks") == "none":  # not waits_on_no_check: "first-proof" has CI live, so its members' runs are read
            return list(members), []
        ignore = _m.ignore_checks(cfg)  # the config's own list, as the merge tool reads it: the build's Host is made with none
        kept, left = [], []
        for n in members:
            try:
                red, _pending, _ignored = self.classify(self.checks(n, warn=False, sha=heads[n]), [], ignore, self.branch)
            except (_m.Stop, _m.subprocess.TimeoutExpired, OSError) as e:
                left.append((n, f"unknown (the runs of its head {heads[n][:9]} could not be read: {' '.join(str(e).split())[:120]})", True))
                continue
            failed = [e for e in red if _m.NO_CHECK_RAN not in e and not _m.cancel_entry().fullmatch(e)]
            if failed:
                left.append((n, f"its head {heads[n][:9]} has a failed job: {'; '.join(failed)}", False))
            else:
                kept.append(n)
        return kept, left

    def check_state(self, n, sha, name):
        """-> the state of the one check `name` on head `sha`: "pass", "fail", "pending", or None when the head has no row for it that ran (absent, or skipped
        only). The per-check read: head_state is green when every row is, and a check that never runs on pull
        request heads has no row, which head_state cannot tell from a pass. A cancel beside a pass or pending row of the name is dropped, as classify drops it. A failed read is a Stop."""
        rows = self.checks(n, warn=False, sha=sha).get(name) or []
        rows = [b for b, _ in rows]
        if any(b in ("pass", "pending") for b in rows):
            rows = [b for b in rows if b != "cancel"]
        if any(b not in ("pass", "skipping", "pending") for b in rows):
            return "fail"
        if "pending" in rows:
            return "pending"
        return "pass" if "pass" in rows else None

    def head_read(self, n, nothing_is_green=False):
        """One read, no wait, of every check and workflow run on the head, required or not.
        -> (verdict, detail): green, pending, red, or unknown when any read could not run. The guard's
        home for "has this head settled", so it shares classify and runs with the wait.
        No check and no run reads as pending, not green: right after a push GitHub has not created
        them yet (the checks read settles for the same reason). `nothing_is_green` is for a repo with no workflows. Under merge.requiredChecks "none", on the base or on a setup head's own stamp, it reads no run at all: green.
        Under "first-proof" (needs_head_proof) it reads as a list does, with the ROLLUP_JOB rollup the one check that must pass: a head with no rollup row is pending, never green.
        Another ready PR's running CI holds no merge (per-lane merge), and the branch protection feeds no verdict here, so neither is read.
        Its `gh` calls (the pull request, the check runs, the commit statuses, the workflow runs; a branch name adds the open pull request list;
        a head whose check runs link more than one run adds one more workflow runs read) have no total time: in a hook each stops only on the
        silence window (enter_hook), and the first that hangs ends the read."""
        try:
            num = self.pr_number(n)  # a number: pr() of a number reads nothing more
            info = self.pr(num)
            first = _m.needs_head_proof(self.required)
            if self.required == "none" or _m.head_none_stamp(self.cwd or ".", info["head"], _m.DEFAULT_CONFIG, base=info["base"]) is not None:  # glossary-ok: the existing merge.py function that reads a head's stamp.json, not a Verified line
                return "green", ""  # no CI run is read: the base's stamp says none, or a setup head's own stamp does (decision private-repos-no-ci)
            got = self.checks(num, warn=False, sha=info["head"])
            red, pending, _ = self.classify(got, [_m.ROLLUP_JOB] if first else [], self.ignore, info["branch"])
            runs = self.runs(info["head"])
            red, pending = self.settle(red, pending, *self.judge_runs(runs))
            unseen = not got and not runs and not nothing_is_green
        except _m.subprocess.TimeoutExpired:  # its text names the resolved program path
            return "unknown", "a gh call timed out"
        except Exception as e:  # Stop, a missing gh, malformed JSON: all unread
            return "unknown", str(e)
        if red:
            return "red","; ".join(red)
        if pending:
            return "pending", ", ".join(pending)
        if unseen:
            return "pending", "no check and no workflow run is reported on the head yet"
        return "green", ""

    def block(self, pending, got):
        """Pause for something to change. A check with an Actions run pauses 30 s, else a minute. Neither makes a gh call."""
        ids = [m.group(1) for k in pending for _, l in got.get(k, []) for m in [_m.re.search(r"/actions/runs/(\d+)", l)] if m]
        if not ids:  # ponytail: a check outside Actions has no run link, so this is a plain pause. Fine while the loop exits at the deadline.
            self.pause(self.minute)
            return
        self.pause(30)  # no gh call: the next pass reads the checks (decision ci-wait-reads-run-status)

    def ready(self, n):
        """Mark a draft ready after the draft step. -> (ok, why). Locally `gh pr ready <n>`. A failed call is (False, its output). A cloud session gets HTTP 403 on
        that GraphQL call, so it goes by REST (cloud_ready)."""
        if _m.os.environ.get("CLAUDE_CODE_REMOTE") == "true":
            return self.cloud_ready(n)
        c, out = self.gh(["pr", "ready", str(n), *self._repo_args()], self.cwd, idempotent=True)
        return (False, out) if c else (True, "")

    def cloud_ready(self, n):
        """POST pulls/<n>/ccr/ready_for_review, then read the pull request back. -> (True, "") only when it reads as no draft at the head the ready pass checked.
        A cloud session has marked a pull request ready this way (route pr-ready-gh-api-cloud). A moved head is read before the POST too, since a cloud session cannot
        return a pull request to draft. A tried POST may have landed whatever its reply said, so the read-back judges every one; a moved head that is no draft,
        or a failed read-back, is a Stop: the caller's "stays a draft" would be false. No answer here names the MCP ready mark: the guard refuses it to a lane."""
        passed = self.passed_head
        if not passed:
            raise _m.Stop(f"#{n}: no head passed the ready checks in this run, so no ready mark was sent. Run `merge {n} --ready`. {_m.READY_HEAD_CITE}")
        hand = f"Hand the ready mark of #{n} to a session on the owner's computer."

        def moved(head, answer):
            return f"the head moved from {str(passed)[:9]} to {head[:9]}, which did not pass the ready checks. {answer}."

        try:
            now = self.read_pr(n)
        except _m.Stop as e:
            return False, f"the pull request could not be read, so nothing was sent: {e}. {hand}"

        def unchecked(head, answer):
            return _m.Stop(f"#{n} now reads as ready at an unchecked head: {moved(head, answer)} Have a session on the owner's computer return it to draft, then run `merge {n} --ready`. {_m.READY_HEAD_CITE}")

        if now["head"] != passed:
            if not now["draft"]:
                raise unchecked(now["head"], "nothing was sent")
            return False, f"{moved(now['head'], 'nothing was sent')} Run `merge {n} --ready` again on the new head."
        try:
            failed, out = self.api(f"pulls/{n}/ccr/ready_for_review", method="POST", idempotent=True)
            answer = f"GitHub answered: {out}"
        except _m.Stop as e:  # a network error on every try
            failed, answer = True, f"The call did not finish: {e}"
        try:
            back = self.read_pr(n)
        except _m.Stop as e:
            raise _m.Stop(f"#{n}: whether it is still a draft is unknown: the read after the REST ready mark failed: {e}. {answer}. {hand} {_m.READY_HEAD_CITE}") from None
        if back["head"] != passed:
            if not back["draft"]:
                raise unchecked(back["head"], answer)
            return False, f"{moved(back['head'], answer)} Run `merge {n} --ready` again on the new head."
        if not back["draft"]:
            return True, ""
        what = "the REST ready mark was refused or did not finish" if failed else "the pull request still reads as a draft after the REST ready mark"
        return False, f"{what}. {answer}. {hand}"

    def cloud_queue_state(self, n):
        """-> {head, merged, armed, branch, event} of pull request n, fresh. armed: auto-merge is on. branch: it has a queue branch. event: last_queue_event. The pull request is read before the
        queue: one that joins between the reads then shows in the queue, where the other order would miss both. A failed read is a Stop."""
        c, out = self.api(f"pulls/{n}", memo=False)
        try:
            if c:
                raise ValueError(out)
            d = _m.json.loads(out)
            head, base, merged, armed = d["head"]["sha"], d["base"]["ref"], bool(d.get("merged")), bool(d["auto_merge"])
        except (ValueError, KeyError, TypeError) as e:
            raise _m.Stop(f"the pull request could not be read {_m.READ_CITE}: {type(e).__name__}: {e}") from None
        return {"head": head, "merged": merged, "armed": armed, "branch": n in self.queue_branch_prs(base), "event": self.last_queue_event(n)}

    def auto_merge_call(self, n, method, once=False):
        """One write on pulls/<n>/ccr/auto_merge, a cloud session's route into and out of the merge queue. -> (GitHub accepted the call, the reply was lost, the answer's text)."""
        try:
            c, out = self.api(f"pulls/{n}/ccr/auto_merge", method=method, once=once)
        except _m.Stop as e:
            return False, True, f"The {method} call did not finish: {e}"
        return not c, False, f"GitHub answered the {method} call: {out}"

    def queue_state_after(self, n, unknown, answer):
        """cloud_queue_state after a write: a failed read leaves the write's effect unknown, so it raises the caller's `unknown`."""
        try:
            return self.cloud_queue_state(n)
        except _m.Stop as e:
            raise unknown(f"the read after the call failed: {e}. {answer}") from None

    @staticmethod
    def queue_added(s):
        """The newest queue event of state `s` is an add."""
        return bool(s["event"] and s["event"][1])

    @staticmethod
    def queue_newer(s, old):
        """The newest queue event of state `s` came after `old`, the one read before the call: by id, since a stale read can end at an older event."""
        return bool(s["event"]) and (not old or s["event"][0] > old[0])

    def cloud_enqueue(self, n, sha):
        """PUT pulls/<n>/ccr/auto_merge from a cloud session, which has no GraphQL, then read the state back. -> (ok, why).
        True: the pull request reads at the proven head `sha` and in the queue, by an added event newer than the call or by a queue branch that no removal event casts doubt on. None: armed at `sha` and not seen in the queue, after two more
        reads. False: a read proves that nothing is armed or queued, since the caller then reverts its claim. All else is an UnknownStop.
        The route takes no expected head, so the head is read before the PUT and after it. A head that moved in between is unproven: a DELETE on the route takes the call back. An empty read after it is
        no proof, since a branch or an event can lag: only a removal event newer than the call is, of a pull request that was not armed or queued before it. Whether that DELETE takes an entry with a queue branch out of the queue is unmeasured.
        The PUT is sent once, a rate limit included: its wait is minutes, and a repeat could arm a head that moved. The DELETE may repeat.
        Not covered: a push after the last read, to a pull request that is armed and not yet queued. The None text warns of it."""
        def unknown(why):
            return _m.UnknownStop(f"UNKNOWN: whether #{n} is in the merge queue is not known: {why} Nothing was reverted. Read #{n} on GitHub before you run again. {_m.UNKNOWN_CITE}")

        try:
            before = self.cloud_queue_state(n)
        except _m.Stop as e:
            raise unknown(f"the read before the call failed, so nothing was sent: {e}.") from None
        old = before["event"]
        stood = before["armed"] or before["branch"] or self.queue_added(before)  # an earlier call may stand: GitHub can queue an armed pull request at any time, and the reads can lag that
        if before["head"] != sha:
            why = f"the head moved from {sha[:9]} to {before['head'][:9]}, which this run did not prove. Nothing was sent."
            if stood:
                raise unknown(f"{why} An earlier call may still stand.")
            return False, why

        def queued(s):  # an add from before the call proves no join: the removal that ended it can lag
            if self.queue_newer(s, old):
                return self.queue_added(s)
            return s["branch"] and (self.queue_added(before) or not old or not before["branch"])  # a removal is newest and the branch is no newer: its deletion may lag

        accepted, lost, answer = self.auto_merge_call(n, "PUT", once=True)
        now = self.queue_state_after(n, unknown, answer)
        for _ in range(2):
            if now["head"] != sha or queued(now) or now["merged"] or not accepted:
                break
            self.pause(_m.NET_PAUSE)
            now = self.queue_state_after(n, unknown, answer)
        if now["head"] != sha:
            moved = f"the head moved from {sha[:9]} to {now['head'][:9]} during the call, and this run did not prove the new head."
            undone, _, undo = self.auto_merge_call(n, "DELETE")
            left = self.queue_state_after(n, unknown, f"{answer} {undo}")
            removed = self.queue_newer(left, old) and not self.queue_added(left) and not stood  # queued before the call: a late removal of that entry looks the same
            if undone and removed and not (left["armed"] or left["branch"] or left["merged"]):
                return False, f"{moved} The call was taken back: it is not armed, and a new event shows it left the queue."
            raise unknown(f"{moved} The call may still stand. {answer} {undo}")
        if now["merged"]:
            raise unknown(f"it reads MERGED after the call. {answer}")
        if lost:
            raise unknown(f"{answer}. It reads as {'queued' if queued(now) else 'armed' if now['armed'] else 'not armed and not in the queue'}.")
        if queued(now):
            return True, ""
        if now["armed"]:
            return None, (f"#{n} is armed at {sha[:9]} and not yet seen in the merge queue. GitHub queues it when its rules are met. Nobody may push to its branch: GitHub would queue the new head, "
                          f"which no check here proved. Nothing was reverted. Once it reads MERGED, run `merge {n} --confirm` again for the after-merge steps.")
        if accepted or stood or now["branch"] or self.queue_added(now):
            raise unknown(f"nothing is armed, and no read shows that this call queued it. {answer}")
        return False, answer

    def cloud_dequeue(self, n):
        """DELETE pulls/<n>/ccr/auto_merge from a cloud session: take pull request n out of the merge queue, then read the state back. -> (ok, why).
        The cloud reads no queue order, so the build window is read from the queue branches: a pull request with one is being built and stays. With none, its newest queue event
        being an add makes it a waiting entry. A pull request that is armed and not queued is disarmed by the same call. Nothing is sent for any other state.
        True: a read proves it. A waiting entry needs a removal event newer than the read before the call, with nothing armed and no queue branch, after at most two more reads.
        why is "" for that, and the line to print for a pull request that was only armed. False: nothing was taken out, or it merged. All else is an UnknownStop.
        A merge writes a removal event too, so the pull request is read once more after the events, before either True answer.
        The DELETE is sent once, a rate limit included: its wait is minutes, and the entry can enter the build window in that time.
        Not covered: a queue branch that appears between the read and the DELETE."""
        def unknown(why):
            return _m.UnknownStop(f"UNKNOWN: whether #{n} left the merge queue is not known: {why} Read #{n} on GitHub before you run again. {_m.UNKNOWN_CITE}")

        try:
            before = self.cloud_queue_state(n)
        except _m.Stop as e:
            raise unknown(f"the read before the call failed, so nothing was sent: {e}.") from None
        old, queued = before["event"], self.queue_added(before)
        if before["merged"]:
            return False, "it reads MERGED. Nothing was sent."
        if before["branch"]:
            return False, "it has a queue branch, so it is being built. Nothing was sent."
        if not (queued or before["armed"]):
            return False, f"it is not an entry of the merge queue of {self.base}, and auto-merge is off. Nothing was sent."

        def gone(s):
            if s["armed"] or s["branch"]:
                return False
            if queued:
                return self.queue_newer(s, old) and not self.queue_added(s)
            return not (self.queue_newer(s, old) and self.queue_added(s))

        accepted, lost, answer = self.auto_merge_call(n, "DELETE", once=True)
        now = self.queue_state_after(n, unknown, answer)
        for _ in range(2):
            if now["merged"] or gone(now) or lost or not accepted:
                break
            self.pause(_m.NET_PAUSE)
            now = self.queue_state_after(n, unknown, answer)
        if now["merged"]:
            return False, f"it reads MERGED after the call, so the queue merged it. {answer}"
        if lost:
            raise unknown(f"{answer}.")
        if not accepted:
            if all(now[key] == before[key] for key in ("armed", "branch", "event")):
                return False, answer
            raise unknown(f"the call was refused and the state changed. {answer}")
        if not gone(now):
            raise unknown(f"no read shows that it left. {answer}")
        try:
            merged = self.read_pr(n)["state"] == "MERGED"  # now's pull request read is older than its events read
        except (_m.Stop, ValueError, KeyError, TypeError) as e:
            raise unknown(f"the read after the call failed: {e}. {answer}") from None
        if merged:
            return False, f"it reads MERGED after the call, so the queue merged it. {answer}"
        return True, "" if queued else f"merge: auto-merge of #{n} is off. It was armed and not yet in the merge queue of {self.base}. No pull request was merged."

    def to_draft(self, n):
        """Return pull request n to draft. -> (ok, why). Locally `gh pr ready <n> --undo`. A cloud session gets HTTP 403 on that GraphQL call, so
        it sends nothing and answers (False, DRAFT_ROUTES): the caller prints the route. A failed call is (False, its output)."""
        if _m.os.environ.get("CLAUDE_CODE_REMOTE") == "true":
            return False, _m.DRAFT_ROUTES
        c, out = self.gh(["pr", "ready", str(n), "--undo", *self._repo_args()], self.cwd, idempotent=True)
        return (False, out) if c else (True, "")

    def main_merge_of(self, base, head):
        """-> the oid of the merge commit on `base` whose second parent is `head` (this run's merge landed), False when `base` holds none, None when the read failed.
        A full window with no match is None too when main holds the head (or the read cannot tell): the head's merge may lie older than the window. A lost or refused merge reply with the pull request still OPEN may have landed (the Nov 25 2026 outage: HTTP 405 and 502, merge commit on main). The one home of that read.
        A first read with no merge is read once more after one NET_PAUSE through self.pause: a merge in progress reaches main a moment after the reply, so a single read of main is no proof of a refusal.
        Cost: one `git fetch` of `base`, then one `git rev-list` of its newest MAIN_MERGE_WINDOW (50) first-parent merges, plus two git reads when the window is full with no match; a read that finds no merge repeats once after the pause. No gh call, once per call; never cached, since `base` moves. A failed fetch or read is None: unknown, never merged."""
        held = self._read_main_merge(base, head)
        if held is not False:
            return held
        self.pause(_m.NET_PAUSE)
        return self._read_main_merge(base, head)

    def _read_main_merge(self, base, head):
        """One read of `base` for main_merge_of: the same three answers."""
        root = self.cwd or "."
        ref = f"refs/remotes/origin/{base}"
        c, out = _m.git(root, "fetch", "-q", "origin", _m.branch_refspec(base))
        if c:
            return None
        c, out = _m.git(root, "rev-list", "--parents", "--merges", "--first-parent", f"--max-count={_m.MAIN_MERGE_WINDOW}", ref)
        if c:
            return None
        lines = out.splitlines()
        for line in lines:
            oid, *parents = line.split()
            if len(parents) > 1 and parents[1] == head:
                return oid
        if len(lines) < _m.MAIN_MERGE_WINDOW:
            return False
        # A full window may cut off the head's merge. Main cannot hold it when this clone lacks the head, or when the head is no ancestor of main: False. Held or unread: None.
        if _m.git(root, "cat-file", "-e", f"{head}^{{commit}}")[0] or _m.ancestor(root, head, ref) is False:
            return False
        return None

    def merge(self, n, method, sha):
        """`PUT pulls/<n>/merge` with `sha`, so GitHub refuses (409) a head that moved. `self.commit_message`, when set, is the merge commit's message. Never --admin, never --delete-branch (cut_branch does that).
        -> (merge commit oid or None, message). The reply is never trusted: after any reply the PR state is read.
        MERGED at head `sha` is this run's merge. merge_commit_sha proves nothing alone: GitHub sets it on an open pull request too. MERGED at another head is not: Stop, no revert. OPEN with a merge commit on the base whose second parent is `sha` is this run's merge too (main_merge_of). An unreadable state,
        or OPEN after a reply lost to the network, or OPEN with the base unread, is a NetStop (no revert). Only a proven refusal returns None (revert)."""
        _m.say(f"merge: merging #{n} ...")  # the merge call can block
        # The old `gh pr merge` (no --admin) refused a BLOCKED or BEHIND pull request itself. The REST PUT does not: a token that may bypass branch
        # protection merges it. So read the pull request right before the PUT; blocked or behind is a proven refusal, and no PUT is sent. Clean, unstable and the rest go on.
        taken = self.take_base or self.base  # confirm sets take_base to the base it read under the lock; with none, the last pr() read. The PUT lands on whatever base the PR has now
        def refusal(p, sent="no merge call was sent"):
            """-> why no merge call may be sent for the pull request as read, else None. `sent` says what was sent before this read."""
            if p["base"] != taken:
                return f"#{n} base changed from {taken} to {p['base']} after the take, so its checks and lock were for the old base. {sent[0].upper()}{sent[1:]}."
            state_now = p["merge_state"]
            if state_now == "BEHIND" or (state_now == "BLOCKED" and not self.pending_lifted):  # GitHub reads a pending required check as BLOCKED: that one cause goes on to the PUT, and GitHub refuses it or not
                return (f"#{n} reads {state_now}: its base rules are not met or its branch is behind the base {_m.GRANT_CITE}. gh's merge refuses it the same way, so {sent}."
                        + (" " + _m.NONE_BLOCKED if state_now == "BLOCKED" and _m.waits_on_no_check(self.required) else ""))  # under none the tool read no protection, so the text names the cause itself
            return None
        why = refusal(self.pr(n))
        if why:
            return None, why
        refused_late, unread = [], []
        after_one = "what was sent did not merge it, and no further merge call was sent"

        def unchanged():  # before a resend of the PUT, after a wait that can last 900 s: read the pull request again
            try:
                p = self.pr(n)
            except (_m.Stop, _m.NetStop, ValueError, KeyError, TypeError) as e:
                unread.append(str(e))
                return False
            if p["state"] != "OPEN":
                return False  # merged or closed: no resend, and the read after the call reports which. A closed one keeps the claim: only an open one is a refusal
            moved = None if p["head"] == sha else f"#{n} head moved to {str(p['head'])[:9]} from the proven {sha[:9]} {_m.REFUSED_CITE}: {after_one}."
            refused_late[:] = filter(None, [refusal(p, after_one) or moved])
            return not refused_late
        def merged_at_sha():  # a lost reply may still have merged: True when the PR reads merged at this run's head or reads open while main holds its merge, False when it reads open and main does not, None when unread or merged elsewhere
            c4, v = self.api(f"pulls/{n}", memo=False)
            try:
                d = _m.json.loads(v) if not c4 else None
                if d["merged"]:
                    return True if d["head"]["sha"] == sha else None  # merged at another head is not this run's merge: no resend
                if d["state"].upper() != "OPEN":
                    return None
                held = self.main_merge_of(taken, sha)  # the PR reads OPEN, yet the merge may sit on main: resend only when it does not
                return None if held is None else bool(held)
            except (ValueError, KeyError, TypeError, AttributeError):
                return None
        lost = False
        self.resend_check = unchanged
        try:
            c, out = self.api(f"pulls/{n}/merge", method="PUT", landed=merged_at_sha, body={"merge_method": method, "sha": sha, **({"commit_message": self.commit_message} if self.commit_message else {})})
        except _m.NetStop as e:
            lost, c, out = True, 1, str(e)
        finally:
            self.resend_check = None
        if unread:
            raise _m.NetStop(f"the merge of #{n} may have landed, and the read before a resend failed. Nothing was reverted. Read the pull request #{n} before a new run {_m.REFUSED_CITE}.\n{unread[0]}")
        if refused_late:
            return None, refused_late[0]  # no PUT sent has landed: a rate limit refuses it, and after a network error merged_at_sha read it as not landed
        try:
            c2, view = self.api(f"pulls/{n}", memo=False)
            d = _m.json.loads(view) if not c2 else None
            state, head, oid = "MERGED" if d["merged"] else d["state"].upper(), d["head"]["sha"], d["merged"] and d["merge_commit_sha"]
            if state == "MERGED" and not oid:
                raise ValueError("MERGED with no merge commit")
        except (_m.NetStop, ValueError, KeyError, TypeError) as e:
            raise _m.NetStop(f"the merge of #{n} may have landed, and its state cannot be read. Nothing was reverted. Check the pull request #{n} on GitHub. "
                          f"If it is merged, do the after-merge steps by hand (move the local {self.base}, run merge.afterMerge, cut the branch). If it is open, run again {_m.REFUSED_CITE}.\n{out}\n{e if isinstance(e, _m.NetStop) else view}")
        if state == "MERGED":
            if head == sha:
                self.merged_at = d.get("merged_at")
                return oid, ""
            raise _m.Stop(f"#{n} is merged at {str(head)[:9]}, not at the proven head {sha[:9]}: not this run's merge. Nothing was reverted {_m.REFUSED_CITE}.\n{out}")
        if state == "OPEN":
            held = self.main_merge_of(taken, sha)
            if held:
                return held, ""  # main holds this head's merge though the pull request still reads OPEN: merged, no claim revert
            if held is None:
                raise _m.NetStop(f"the merge call of #{n} did not merge it by the pull request's read, and main cannot be read to tell whether the merge landed. Nothing was reverted. Check {taken} for the merge of #{n}: "
                              f"if it is there, do the after-merge steps by hand; if not, run again {_m.REFUSED_CITE}.\n{out}")
        if lost:
            raise _m.NetStop(f"#{n} is closed, and was not merged. Nothing was reverted {_m.REFUSED_CITE}." if state == "CLOSED"  # no gh text: it says to run again
                             else f"network error on the merge call of #{n}, and the pull request is not merged. Nothing was reverted. Run again {_m.REFUSED_CITE}.\n{out}")
        if not c:  # exit 0 and still OPEN: not a refusal (a queued merge, or a lagging read). The claim stays.
            raise _m.NetStop(f"the merge call of #{n} exited 0, but the pull request still reads OPEN. Nothing was reverted. Check the pull request #{n} on GitHub: "
                          f"if it merged, do the after-merge steps by hand; if it is open, run again {_m.REFUSED_CITE}.\n{view}")
        # A refusal reply with the PR still OPEN is proven: gh answered and the merge did not happen. The caller reverts the claim. Only a proven refusal reverts (standing-merge-grant).
        return None, out
