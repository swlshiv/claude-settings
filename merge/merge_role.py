"""The merge role family of the merge tool (decision merge-split-by-family): the role a session holds, the proof of it, and the refusals of a merge that its role does not allow.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _ro.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._ro.<name>; merge.py's own callers read the rebound merge.<name>.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

LANE_ROLE = "lane"  # a lane's merge role: its role record also names its step, which bounds its ready mark and take-out (lane_own_pr_refusal); a confirm off that step owes standing_refusal (lane_on_another_head)
STANDING_ROLE = "standing"  # ruling own-tiny-fixes-b: a coordinator, triage or the consultant merges through the tool (decision session-tiers)
MERGE_ROLES = {LANE_ROLE, STANDING_ROLE}  # the session roles that may run `merge <pr> --confirm` in a cloud session; the standing one only past standing_refusal, the lane one only past lane_own_pr_refusal, and past standing_refusal on another head (lane_on_another_head)
LANE_MERGE_REPO = _m.SETTINGS_REPO  # the settings repo: the lane role covers it with no child list, and confirms any of its pull requests
LOCAL_LEASE_REMOTE = "origin"  # the remote a hat lease lives on (hooks/lease.py)

def role_path():
    from shared_names import merge_role_file  # hooks/shared_names.py, the one home of the path, on sys.path from the top of merge.py
    return _m.pathlib.Path(merge_role_file())

def read_merge_record(repo_dir=None):
    """This session's merge record, a dict with "role" (and "step" for a lane), or None. A standing session's role is the hat lease it holds
    (hat_lease_record, ruling 992a), read once per run. The role file proves a lane only, and only in a session with a cloud id: a file that names another
    role, another session's file, an unreadable or malformed file and a lane with no step each prove none, and the checkout's `lane/<slug>` branch then does (lane_record). A cloud session with no id has no role, whatever is on disk.
    Every failure is None, so the check fails closed. An absent id never equals an absent record. `repo_dir` is the checkout the lease is read in."""
    sid = _m.os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID")
    if not sid and _m.is_cloud():
        return None
    if _m._lease_reads is None:
        record = _m.hat_lease_record(repo_dir)
    else:
        where = _m.os.path.realpath(repo_dir or _m.os.getcwd())  # -C and the process directory name one checkout, so they share one read
        if where not in _m._lease_reads:
            _m._lease_reads[where] = _m.hat_lease_record(repo_dir)
        record = _m._lease_reads[where]
    return record or lane_record(repo_dir)

def lane_role_record():
    """This cloud session's lane role file as {"role": "lane", "step": <step>}, or None: the one reader of that file.
    No session id, another session's file, another role, an unreadable or malformed file and a lane with no step are each None."""
    sid = _m.os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID")
    if not sid:
        return None
    try:
        data = _m.json.loads(role_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):  # UnicodeDecodeError and JSONDecodeError are ValueErrors
        return None
    if not isinstance(data, dict) or data.get("session") != sid or data.get("role") != LANE_ROLE:
        return None
    step = data.get("step")
    return {"role": LANE_ROLE, "step": step} if isinstance(step, str) and step else None

def lane_record(repo_dir=None):
    """The lane this cloud session acts as, which read_merge_record and the guard share: its role file (lane_role_record), else the slug of the
    `lane/<slug>` branch of the checkout at `repo_dir`, so a lane that recorded no step still merges (ruling own-998-b-lane-branch-proof, a lane
    proves itself by its branch). No session id, a computer, a bare-slug branch and a failed read are each None. Cost with no role file: one origin read and one `symbolic-ref`."""
    record = lane_role_record()
    if record or not (_m.is_cloud() and _m.os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID")):
        return record
    from shared_names import lane_head_refs  # hooks/shared_names.py, the one home of a lane's head refs, on sys.path from the top of merge.py
    prefix = lane_head_refs("")[1]
    branch = checkout_of(repo_dir)[1]
    step = branch[len(prefix):] if branch.startswith(prefix) else ""
    return {"role": LANE_ROLE, "step": step} if step else None

def read_merge_role(repo_dir=None):
    """This session's recorded merge role (read_merge_record), or None."""
    record = read_merge_record(repo_dir)
    return record["role"] if record else None

def own_lane_head(info, record):
    """-> whether the pull request is the lane's own: its head ref is one of lane_head_refs of the step the lane's role record names."""
    from shared_names import lane_head_refs  # hooks/shared_names.py, the one home of a lane's head refs, on sys.path from the top of merge.py
    return info["branch"] in lane_head_refs(record["step"])

def lane_on_another_head(info, repo_dir=None):
    """-> whether this session is a lane and the pull request is not its own (own_lane_head), so its confirm owes standing_refusal."""
    record = read_merge_record(repo_dir)
    return bool(record) and record["role"] == LANE_ROLE and not own_lane_head(info, record)

def lane_merge_repos():
    """The repos a lane merges in (lint/children.py merge_repos, the one reader of the child list), casefolded. Imported at call time: only a
    lane's confirm, ready mark or take-out needs it. An import that fails leaves LANE_MERGE_REPO alone."""
    lint = _m.os.path.join(_m.os.path.dirname(_m.os.path.dirname(_m.os.path.realpath(__file__))), "lint")
    before = list(_m.sys.path)
    try:
        _m.sys.path.insert(0, lint)
        import children
        return children.merge_repos()
    except Exception:
        return frozenset({LANE_MERGE_REPO.casefold()})
    finally:
        _m.sys.path[:] = before  # the import adds its own hooks folder, which must not redirect a later import

def checkout_of(repo_dir):
    """-> (owner/name of the origin, casefolded, or "", and the branch, or "") of the checkout at `repo_dir` (None: the process directory).
    A failed read and a detached HEAD are "", so each comparison with a pull request refuses."""
    import git_reads  # hooks/git_reads.py, the one reader of git and of an origin URL, on sys.path from the top of merge.py
    root = repo_dir or _m.os.getcwd()
    origin = (git_reads.github_repo(root, extras=None) or "").casefold()  # no layout extras: a file in a checkout must not name its repo
    done = git_reads._git(root, "symbolic-ref", "-q", "--short", "HEAD")
    return origin, done.stdout.strip() if done is not None and done.returncode == 0 else ""

def lane_own_pr_refusal(info, h, marking_ready=False, repo_dir=None):
    """A lane's confirm or ready mark is refused unless the pull request is in one of lane_merge_repos (the repo read from `h`, repo_full_name; a read that fails refuses).
    Outside LANE_MERGE_REPO, confirm and ready alike also need the pull request to be the lane's own (own_lane_head), the checkout at `repo_dir` to be
    on its head branch with that repo as its origin, and its head and base to sit in that repo (decision merge-confirm-repo).
    In LANE_MERGE_REPO, a confirm (`marking_ready` False) reads no head ref, so another session's pull request passes it (owner, 13:01 CST Dec 17, 2026, "any PR, correct."); main() then holds that one to standing_refusal. The checkout may not be another listed repo's.
    A confirm also needs the pull request ready, because a draft would take the draft step, which marks it ready.
    With `marking_ready` (the ready mark, and the take-out) the draft test is skipped, and the pull request must be the lane's own (own_lane_head).
    -> the refusal text without its cite (the raise adds it), or None (not a lane, or nothing refuses). The text names neither flag it refuses."""
    record = read_merge_record(repo_dir)
    if not record or record["role"] != LANE_ROLE:
        return None
    repos = lane_merge_repos()
    try:
        repo = _m.repo_full_name(h).casefold()
    except Exception:  # an unread repo is no proof of a repo of the owner's: fail closed
        repo = ""
    if repo not in repos:
        return "a session with this merge role does not merge pull requests in this repo. " + _m.LEAVE_THE_MERGE + " Nothing was claimed or pushed."
    origin, branch = checkout_of(repo_dir)
    elsewhere = repo != LANE_MERGE_REPO.casefold()
    # A tool told to act in the settings repo from another listed repo's checkout is refused too.
    if (origin != repo) if elsewhere else (origin in repos and origin != repo):
        return "the checkout this command acts in is another repo than the pull request's. " + _m.LEAVE_THE_MERGE + " Nothing was claimed or pushed."
    if elsewhere and not (branch == info["branch"] and (info.get("head_repo") or "").casefold() == repo == (info.get("base_repo") or "").casefold()):
        return "in this repo the checkout must be on the pull request's own head branch, and that branch must be in this repo. " + _m.LEAVE_THE_MERGE + " Nothing was claimed or pushed."
    if (marking_ready or elsewhere) and not own_lane_head(info, record):
        return "this session may act only on the pull request its own step carries, and this one has another head. " + _m.LEAVE_THE_MERGE + " Nothing was claimed or pushed."
    if info["draft"] and not marking_ready:
        return "this session may merge only a ready pull request, and this one is a draft. Its own lane marks it ready, with the ready flag of this tool. Nothing was claimed or pushed."
    return None

def write_merge_role(role, step=None):
    """Record `role` as this cloud session's merge role: the lane role only (ruling 992a: a standing session's role is the hat lease it holds, so no file records it).
    Refuses outside the cloud, with no session id, for any role but the lane and for a lane with no step (with one hint-free text); nothing is written then.
    A lane's record names its step, which the guard proves by the lane branch of the checkout the call acts in."""
    sid = _m.os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID")
    if not _m.is_cloud():
        raise _m.Stop("--role records a merge role in a cloud session only. " + _m.ROLE_CITE)
    if not sid:
        raise _m.Stop("--role needs CLAUDE_CODE_REMOTE_SESSION_ID, and it is not set. " + _m.ROLE_CITE)
    if role != LANE_ROLE or not step:  # a bare lane and any other role get the same hint-free refusal
        raise _m.Stop("this session may not record a merge role. " + _m.PROOF_WAYS.format(n="<pr>") + " Then post the review record on the pull request. Once the review passes: " + _m.LEAVE_THE_MERGE + " " + _m.ROLE_CITE)  # names no valid session role: a lane must not learn which to claim
    path = role_path()
    tmp = path.with_name(f"{path.name}.{_m.os.getpid()}.tmp")  # replace, so a reader never sees half a file
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(_m.json.dumps({"session": sid, "role": role, **({"step": step} if step else {})}), encoding="utf-8")
        _m.os.replace(tmp, path)
    except OSError as e:
        with _m.contextlib.suppress(OSError):
            tmp.unlink()
        raise _m.Stop(f"cannot write the merge role to {path} {_m.ROLE_CITE}: {e}.")

def standing_draft_refusal(info):
    """-> why a standing session may not run the draft step on `info`'s draft, or "". That step marks the pull request ready, so only the session's own draft passes (own_session_link)."""
    if info["draft"] and not _m.own_session_link(info.get("body")):
        return "this session did not open this pull request, so it may not merge it while it is a draft."
    return ""

def draft_records_refusal(info, h, repo_dir=None):
    """-> why this cloud session may not run the draft step on a draft that a confirm meets after its first read, or None. It is the first read's draft rule,
    judged on the later read: a lane never may (lane_own_pr_refusal), a standing session only on its own (standing_draft_refusal). A computer may."""
    if not _m.is_cloud():
        return None
    if read_merge_role(repo_dir) == STANDING_ROLE:
        why = standing_draft_refusal(info)
        return why and why + " Nothing was claimed or pushed."
    return lane_own_pr_refusal(info, h, repo_dir=repo_dir)

def standing_refusal(h, n, info, head, main=None, claims=None):
    """-> why a standing session, or a lane on a pull request not its own (lane_on_another_head), may not merge pull request `n`, or "" when it may (ruling own-tiny-fixes-b). A ready pull request may be any session's
    (owner, 13:01 CST Dec 17, 2026, "any PR, correct."). A draft must be the session's own (standing_draft_refusal), because its confirm is the draft step,
    which marks it ready. The head's own checks must be green. A pull request past docs needs one passing reviewer record, of any model, on the relayed head `head`,
    read as `merge --reviewed` reads it (live_review_state): a record carries across a clean merge of `main` (the default branch; None reads the host's base) and, with `claims`
    (the stamp config path), a claim commit, never across a conflicted or edited merge (decision pr-review-record).
    No size bound (decision session-tiers). A docs-only one needs no record.
    The text names no tier and no flag, so a lane learns nothing from it (git-remedy-never-names-target)."""
    why = standing_draft_refusal(info)
    if why:
        return why
    files = h.pr_files(n, info.get("changed_files"))
    paths = [p for p, _, _ in files]
    if not paths:
        return "this pull request changes no file."
    not_green = _m.head_not_green(h.head_state(n, info["head"]))
    if not_green:
        return f"the head's own checks are not green: {not_green}."
    if _m.kind_misfits("docs-only", files):  # any file past docs: one passing reviewer record on the live head (decision session-tiers)
        bodies = h.review_comments(info.get("created") or "1970-01-01T00:00:00Z").get(n, [])
        if bodies and _m.parse_review(bodies[-1]) is None:  # the newest record counts: an older pass stands behind a newer one that cannot be read
            return f"this pull request's newest review record cannot be read, so its head has no passing review record ({_m.unparsed_note(bodies[-1])})."
        recs = [r for r in map(_m.parse_review, bodies) if r and r["n"] == n]
        rec = recs[-1] if recs else None
        # the pass that ends review, of any model (ruling own-review-any-model): the fix verifier's when the record has one, else the last reviewer round's
        last = (rec["fix"][2], rec["fix"][3]) if rec and rec["fix"] else next(((m, v) for _, role, m, v in reversed(rec["rounds"] if rec else []) if role == _m.REVIEW_ROLES[0]), (None, None))
        passer = last[0] if last[1] == "PASS" else None  # a final round that failed reads done when no net value is owed, but it is no pass
        state, why = _m.live_review_state(h, rec, head, main, claims, recs[:-1]) if passer else ("none", "")  # `head` is the relayed head, which relayed_head_holds ties to the live one: only this tool's own commits may sit above it (a claim, its revert, and under requiredChecks none a clean merge of the base)
        if state != "done":
            if _m.REVIEW_SURVIVAL_UNKNOWN in why:  # the record passes and only the clean-merge read failed: say so, since a new record would not mend it
                return f"this pull request changes code, rule text or a guard path, and {why}."
            return "this pull request changes code, rule text or a guard path, and its head has no passing review record."
    return ""

def pr_lease(root, n):
    """-> (name, record or None, mine) of the lease that says who holds pull request `n` (decision lease). The record is None when the lease is free: absent,
    given back, or an act's whose pids are dead. Raises lease.Unknown when it cannot be read. Cost: one ls-remote, three git starts for a lease that exists."""
    import lease  # hooks/lease.py and hooks/own_session.py, on sys.path from the top of merge.py
    import own_session
    name = "pr-%s" % n
    record = lease.read(root, LOCAL_LEASE_REMOTE, name)
    if record is not None and not lease.live(record, name):
        record = None
    # A computer session is `holder:` by its bare uuid, or by its local_ id in `holder:` or `local:`. An empty id never matches an empty line.
    own = {lease.holder_id(_m.os.environ), own_session.own_body_id()} - {None, ""}
    return name, record, record is not None and bool(own & {record.fields.get("holder"), record.fields.get("local")})

def pr_owner_refusal(root, n, info):
    """-> why pull request `n` (`info`) may not be marked ready or merged: another session holds its lease, or that of a lane it carries, whatever this
    session's role. None when each is free or this session's, which the run then keeps for give_back_pr_lease. A lease that cannot be read raises UnknownStop."""
    import lease
    import own_session
    held, unread = [], []
    for m in [n, *_m.members_of(info, n)]:
        lift = f"ask the owner to lift it (`~/.claude/bin/lease lift pr-{m}`)."
        try:
            name, record, mine = pr_lease(root, m)
        except lease.Unknown as e:
            unread.append(f"#{m}: UNKNOWN: the lease lease/pr-{m} could not be read, so whether another session holds it is unknown. Run it again. "
                          f"If it stays unread, {lift} {' '.join(str(e).split())}")
            continue
        if _m._lease_reads is not None:
            _m._lease_reads[name] = record if mine else None
        if record is None or mine:
            continue
        holder = record.fields.get("holder", "")
        # A local_ id in `holder:` is an id a send names too, which record_send_id reads from a `local:` line only.
        send = own_session.record_send_id(record.fields) or own_session.record_send_id({"local": holder})
        reach = f"Send {send} a message to ask it" if send else f"Its record holds no id that a message can name, so ask the session with holder id {holder or 'unknown'}"
        held.append(f"#{m}: another session holds lease/{name}. {reach} to merge it or to give the lease back. If that session is gone, {lift}")
    said = " ".join(held + unread + ["Nothing was claimed or pushed."])
    if unread:
        raise _m.UnknownStop(f"{said} (decision lease, a pull request has one holder)")
    return said if held else None

def give_back_pr_lease(root, n, info, commit, sha):
    """Give back each lease this session holds of merged pull request `n` (`info`, merged as `commit` from head `sha`) and of the lanes
    it carries, and update this session's step leases (lease.after_merge). A run that made no holder check (a pull
    request already merged) reads them here. A failure is one printed line and never a stop, because the merge has landed."""
    if _m._lease_reads is None:
        return
    for m in [n, *_m.members_of(info, n)]:
        try:
            import lease
            name = "pr-%s" % m
            if name in _m._lease_reads:
                record = _m._lease_reads[name]
            else:
                name, record, mine = pr_lease(root, m)
                record = record if mine else None
            if record is None or lease.release(root, LOCAL_LEASE_REMOTE, name, record.sha):
                continue
            why = "it changed during this run"
        except Exception as e:
            why = " ".join(str(e).split())  # git's push output spans lines
        _m.say(f"merge: the merge landed. The lease lease/pr-{m} was not given back: {why}")
    def merged():
        # The paths that any commit of head `sha` touched and the base did not hold before the merge. A file changed and then changed back
        # counts: the pull request is merged, so it has no edit of it left.
        base = info["base"]
        c, out = _m.git(root, "fetch", "-q", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}")
        if c == 0:
            c, out = _m.git(root, "log", "--format=", "--name-only", "--no-renames", "-z", f"{commit}^1..{sha}")
        if c:
            raise _m.Stop(f"the merged files could not be read: {out} {_m.UNKNOWN_CITE}")
        return sorted({path.strip("\n") for path in out.split("\0")} - {""})
    try:
        import lease
        failed = lease.after_merge(root, LOCAL_LEASE_REMOTE, lease.holder_id(_m.os.environ), info["branch"], merged)
    except Exception as e:
        _m.say(f"merge: the merge landed. The step leases could not be read, so none was updated: {' '.join(str(e).split())}")
        return
    for name, why in failed:
        _m.say(f"merge: the merge landed. The lease lease/{name} was not updated: {why}")
